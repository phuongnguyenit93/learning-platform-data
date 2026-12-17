# Khởi tạo store và chọn phạm vi provider

Một ứng dụng Angular có màn hình tìm sản phẩm. Thanh bộ lọc và danh sách kết quả cần dùng chung `query`, bộ lọc tồn kho và trạng thái tải; nhưng hai cửa sổ chỉnh sửa sản phẩm mở độc lập **không được** chia sẻ bản nháp. Trong khi đó, thông tin phiên đăng nhập hoặc giỏ hàng có thể cần hiện ở nhiều route.

Nếu tạo NgRx SignalStore đúng về mặt TypeScript nhưng **đặt provider sai phạm vi**, ứng dụng vẫn có thể mắc các lỗi khó phát hiện: hai màn hình vô tình sửa state của nhau, state bị mất khi một component bị hủy, bộ lọc của user/tenant cũ tồn tại trong singleton, hoặc một service route tiếp tục chạy tác vụ khi trang đã rời đi.

**Ý chính của bài:** `signalStore(...)` khai báo **mô hình state và các API của store**; Angular Dependency Injection (DI) quyết định **ai nhận cùng một instance, instance được tạo lúc nào và sống đến khi nào**. Việc chọn `providedIn: 'root'`, `providers` của component hoặc `Route.providers` là một quyết định **ownership và lifecycle**, không chỉ là cú pháp.

Bài thuộc chương **NgRx SignalStore** của module `ANGULAR_REACTIVE_PROGRAMMING`, tập trung tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**: kết hợp dữ liệu đồng bộ/bất đồng bộ, hủy request cũ, kiểm soát đăng ký và kiểm thử chuyển đổi trạng thái. Bài này đi sâu **khởi tạo SignalStore và chọn phạm vi provider**; các ví dụ về HTTP/`rxMethod` đóng vai trò làm rõ hệ quả vòng đời, không thay một bài chuyên biệt về mọi API SignalStore.

**Kết quả mong đợi:** bạn có thể tạo SignalStore với `withState`, `withComputed`, `withMethods`, `withHooks`; chọn scope local/feature/root; giải thích instance và injector; tránh chia sẻ sai dữ liệu; tích hợp OnPush và RxJS; và chứng minh scope bằng Jasmine/TestBed.

## 1. Bắt đầu bằng câu hỏi: state thuộc về ai?

Không nên mặc định "dự án lớn thì mọi store đều root". Trước tiên, phân loại:

| Trạng thái | Ai cần đọc/ghi? | Vòng đời mong muốn | Phạm vi thử trước |
|---|---|---|---|
| `isExpanded` của một panel | Chính panel | Một lần mở panel | Local `signal` hoặc component |
| Draft form chưa lưu | Một dialog/editor | Đến khi dialog đóng | Component-scoped SignalStore/service |
| Bộ lọc và kết quả một trang | Toolbar, list, summary trong cùng feature | Một lần mở feature hoặc một nhóm route | Provider ở parent component/route |
| Wizard nhiều bước | Nhiều step trong cùng luồng | Xuyên bước, reset khi wizard kết thúc | Wizard shell hoặc route parent |
| Giỏ hàng client dùng nhiều route | Header, cart page, checkout | Phiên ứng dụng, có thể cần persistence khác | Root SignalStore với policy |
| Thông tin user/tenant hiện hành | Toàn app | Theo auth/session | Root owner; reset khi đổi phiên |
| Dữ liệu server dùng chung | Nhiều feature | Theo cache key/freshness | Query/data layer hoặc shared store có quy tắc cache |
| Audit ai phê duyệt đơn | Nhiều máy và nhiều người | Bền vững theo nghiệp vụ | **Backend audit**, không phải SignalStore |

**Quy tắc lựa chọn:** đặt state ở **owner nhỏ nhất** có thể phục vụ tất cả consumer hợp lệ trong vòng đời cần thiết. Nâng scope khi yêu cầu chia sẻ thật sự xuất hiện, không nâng chỉ để tiện `inject`.

### 1.1. Ba câu hỏi quyết định

1. **Ownership:** component, feature route hay toàn ứng dụng là nguồn có thẩm quyền của state này?
2. **Sharing:** bao nhiêu consumer cần dùng **cùng một instance**, không chỉ cùng kiểu dữ liệu?
3. **Lifetime:** khi user rời component/route, state cần mất, giữ lại hay lưu bền vững ở chỗ khác?

Nếu chưa trả lời được, tạo SignalStore mới chỉ chuyển vấn đề từ một biến component sang một class/service có DI.

## 2. SignalStore là gì, khác với NgRx Store action-based ở đâu?

Trong NgRx Signals, `signalStore` là factory tạo một **injectable store type** từ các tính năng (*features*), ví dụ:

- `withState`: định nghĩa state nguồn và các signals đọc.
- `withComputed`: định nghĩa giá trị dẫn xuất từ signals.
- `withMethods`: định nghĩa các lệnh có ý nghĩa dùng `patchState` hoặc I/O có kiểm soát.
- `withHooks`: các hook khởi tạo/teardown theo **vòng đời instance**.
- Các feature bổ sung như `withEntities`, `rxMethod`, custom features có thể dùng khi cần.

```mermaid
flowchart TD
  A["signalStore(...) tạo store type"] --> B["Angular DI provider đăng ký type"]
  B --> C["Injector tạo store instance khi cần"]
  C --> S["withState: source signals"]
  C --> M["withMethods: update / commands"]
  S --> D["withComputed: derived signals"]
  S --> U["Component / template OnPush"]
  D --> U
  U --> M
  M --> S
```

NgRx SignalStore **không mặc định** là một slice của global `@ngrx/store`:

| Vấn đề | SignalStore | NgRx Store action-based |
|---|---|---|
| Cách cập nhật | Store methods/`patchState` theo API | Dispatch actions; reducer xử lý |
| Đọc | Signals và computed state | Selectors qua `select`/`selectSignal` |
| Đăng ký | Injectable type qua Angular DI | `provideStore/provideState` trong NgRx |
| Scope | Root, route, component tùy provider | Root container với feature registration |
| Side effects | Methods/`rxMethod`/services/hooks | Effects và middleware workflow |
| Action history mặc định | Không mặc nhiên có action log kiểu Store | Actions tạo luồng có thể quan sát với tooling |
| Audit bền vững | Không | **Cũng không**; backend chịu trách nhiệm |

Không cần gọi `provideStore()` để sử dụng **một SignalStore độc lập**. Nếu ứng dụng dùng cả hai mô hình, hãy thiết kế ranh giới dữ liệu và tránh hai owner cùng ghi một nguồn.

## 3. Ví dụ tối thiểu: khởi tạo một SignalStore chưa cung cấp ở root

Ta tạo state cho bộ lọc sản phẩm. Đầu tiên là **mô hình dữ liệu**:

```ts
// product-filter.model.ts
export type ProductCategory =
  | 'all'
  | 'accessory'
  | 'display';

export interface ProductFilterState {
  query: string;
  category: ProductCategory;
  onlyAvailable: boolean;
}

export const initialProductFilterState: ProductFilterState = {
  query: '',
  category: 'all',
  onlyAvailable: false
};
```

### 3.1. Định nghĩa bằng `signalStore` và `withState`

```ts
// product-filter.store.ts
import { computed } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';
import {
  ProductCategory, initialProductFilterState
} from './product-filter.model';

export const ProductFilterStore = signalStore(
  withState(initialProductFilterState),

  withComputed(({ query, category, onlyAvailable }) => ({
    normalizedQuery: computed(() => query().trim().toLowerCase()),
    activeFilterCount: computed(() =>
      Number(category() !== 'all') + Number(onlyAvailable())
    )
  })),

  withMethods(store => ({
    setQuery(query: string): void {
      patchState(store, { query });
    },

    selectCategory(category: ProductCategory): void {
      patchState(store, { category });
    },

    toggleAvailable(): void {
      patchState(store, state => ({
        onlyAvailable: !state.onlyAvailable
      }));
    },

    reset(): void {
      patchState(store, { ...initialProductFilterState });
    }
  }))
);
```

Đoạn này **không** đặt `{ providedIn: 'root' }`. Do đó, **chỉ định nghĩa type không khiến mọi component tự inject được**; muốn inject cần có một provider ở injector phù hợp.

### 3.2. Ghi chú về từng phần

- `withState(initialProductFilterState)` định nghĩa `query`, `category` và `onlyAvailable`. Chúng có API đọc kiểu Signal: `store.query()`, `store.category()`.
- `withComputed` lấy những Signal đầu vào và tạo giá trị **readonly dẫn xuất**. `normalizedQuery` không cần giữ một bản writable riêng.
- `withMethods` tập trung các thao tác có nghĩa: `setQuery`, `selectCategory`, `toggleAvailable`, `reset`.
- `patchState` nhận một phần state hoặc updater và phát cập nhật qua cơ chế Signals của store.
- Không dùng `store.query.set(...)` như cách làm public của SignalStore. State từ `withState` được đóng gói để **đọc**, còn quyền ghi được quản lý qua methods/`patchState` bên trong owner.
- `reset` dùng spread để trả về trạng thái khởi tạo; nếu state chứa array/object mutable lồng nhau, phải thiết kế copy riêng, không coi spread một tầng là deep clone.

### 3.3. Đọc và ghi từ consumer

```ts
const query = store.query();              // string
const normalized = store.normalizedQuery();
const count = store.activeFilterCount();

store.setQuery('  bàn phím  ');
store.toggleAvailable();
// normalizedQuery / activeFilterCount được dẫn xuất khi input đổi.
```

`store` ở đây là **instance đã được Angular DI cấp**, không phải type `ProductFilterStore` trong file khai báo.

## 4. Cấu hình provider ở component: mỗi instance là một phiên riêng

Nếu bộ lọc chỉ thuộc một trang có toolbar/list con, cấp `ProductFilterStore` trong `providers` của **component cha**.

```ts
// products-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { ProductFilterStore } from './product-filter.store';

@Component({
  selector: 'app-products-page',
  standalone: true,
  providers: [ProductFilterStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Sản phẩm</h1>

    <label for="q">Tìm kiếm</label>
    <input id="q"
           [value]="filter.query()"
           (input)="onQueryInput($event)" />

    <button type="button" (click)="filter.toggleAvailable()">
      {{ filter.onlyAvailable() ? 'Bỏ lọc tồn kho' : 'Chỉ còn hàng' }}
    </button>

    <p>Số bộ lọc đang bật: {{ filter.activeFilterCount() }}</p>
    <p>Query chuẩn hóa: {{ filter.normalizedQuery() }}</p>

    <button type="button" (click)="filter.reset()">
      Đặt lại
    </button>
  `
})
export class ProductsPageComponent {
  readonly filter = inject(ProductFilterStore);

  onQueryInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this.filter.setQuery(value);
  }
}
```

Khi Angular tạo một instance `ProductsPageComponent`, provider ở component injector có thể tạo **một instance `ProductFilterStore` riêng cho cây đó**. Khi một trang khác cùng component được tạo độc lập, nó thường nhận store khác.

### 4.1. Parent và children chia sẻ một instance

```text
<ProductsPageComponent>  providers: [ProductFilterStore]
          |
          +-- ProductToolbarComponent --inject--> same store
          |
          +-- ProductResultsComponent --inject--> same store
          |
          +-- ProductCountComponent   --inject--> same store
```

Các child nhận cùng instance từ **ancestor injector** nếu không có provider gần hơn cho cùng token.

**Đừng** lặp `providers: [ProductFilterStore]` ở mỗi child nếu muốn chia sẻ: mỗi child provider có thể tạo instance khác và tạo hiện tượng “toolbar đang lọc nhưng danh sách không đổi”.

### 4.2. Component riêng biệt thực sự có dữ liệu riêng

Giả sử một trang hiển thị hai editor độc lập:

```ts
@Component({
  selector: 'app-product-editor',
  standalone: true,
  providers: [ProductDraftStore],
  template: `
    <!-- Mỗi editor có một ProductDraftStore riêng. -->
  `
})
export class ProductEditorComponent {
  readonly draft = inject(ProductDraftStore);
}
```

`ProductDraftStore` là một SignalStore riêng được định nghĩa ở feature editor. Hai `<app-product-editor>` tạo hai instance và **không chia sẻ draft**. Điều này phù hợp hơn đặt form draft `providedIn: 'root'` làm mọi editor cùng sửa một object.

### 4.3. Đặt provider ở đâu trong component tree?

Chọn đúng node thấp nhất vẫn bao phủ tất cả consumer:

- Provider trong **page shell**: toolbar, list, summary cùng dùng.
- Provider trong **editor**: mỗi editor một draft.
- Provider trong **app shell**: dùng chung toàn subtree app, nhưng cần cân nhắc nếu thực tế chỉ một feature cần.
- Provider trong **mỗi row** của một bảng dài: có thể tạo hàng trăm instance; chỉ hợp lý nếu từng row thật sự cần state owner riêng.

Một instance có vòng đời nhỏ hơn thường dễ cleanup hơn, nhưng cũng khiến state mất đi khi owner bị destroy — đúng hay sai phụ thuộc UX.

## 5. Cấp ở root: `{ providedIn: 'root' }`

Nếu nhiều route thực sự phải dùng chung **một instance** của state trong ứng dụng, có thể chọn root:

```ts
// session-ui.store.ts
import {
  patchState, signalStore, withMethods, withState
} from '@ngrx/signals';

type SessionUiState = {
  activeWorkspaceId: string | null;
  notificationsMuted: boolean;
};

const initialSessionUiState: SessionUiState = {
  activeWorkspaceId: null,
  notificationsMuted: false
};

export const SessionUiStore = signalStore(
  { providedIn: 'root' },

  withState(initialSessionUiState),

  withMethods(store => ({
    selectWorkspace(id: string | null): void {
      patchState(store, { activeWorkspaceId: id });
    },

    setMuted(value: boolean): void {
      patchState(store, { notificationsMuted: value });
    },

    clearForLogout(): void {
      patchState(store, { ...initialSessionUiState });
    }
  }))
);
```

Một component ở header và một component ở settings có thể:

```ts
private readonly session = inject(SessionUiStore);
```

và nhận cùng root instance (nếu không có provider con override cùng token). Không cần thêm `providers: [SessionUiStore]` ở component để “bật” store; làm vậy có thể tạo **một instance local mới che root instance**.

### 5.1. Root không phải vĩnh viễn

`providedIn: 'root'` có nghĩa instance được sở hữu bởi root injector tương ứng, thường sống tới khi app/root injector bị hủy. Nó **không** tự tồn tại qua:

- Browser reload.
- Tab hoặc window khác.
- Thiết bị khác.
- Quá trình đóng ứng dụng.
- Đăng nhập bằng tài khoản khác nếu app không reset.

Persistence hoặc đồng bộ xuyên tab phải có cơ chế riêng. Backend vẫn là nguồn có thẩm quyền cho quyền truy cập, giao dịch và dữ liệu dùng chung nhiều người.

### 5.2. Root có thể giữ state của user cũ

Nếu user A đang chọn workspace A rồi chuyển sang user B mà SPA không reload, `SessionUiStore` vẫn có thể giữ giá trị cũ. Vì vậy cần **session boundary**:

```ts
// Khi logout / account switch đã được xác nhận:
sessionUi.clearForLogout();
```

Ứng dụng còn phải xóa/invalidate server cache, dừng job không thuộc phiên mới và bỏ phản hồi HTTP muộn. Reset một SignalStore **không thay thế** kiểm quyền backend.

### 5.3. SSR: đừng biến state thành biến module global

Với server-side rendering, root injector thường được tạo theo lượt render/application context; không nên viết module-level mutable singleton rồi giả định nó an toàn giữa request của các user.

```ts
// Nguy hiểm nếu dùng làm shared mutable state ở process SSR:
let globalCurrentUserId: string | null = null;
```

Dùng DI scope, bảo đảm data thuộc đúng request/session và cân nhắc hydration. Không diễn giải `providedIn: 'root'` thành “một singleton vĩnh viễn chia sẻ mọi request phía server” hay “một singleton dùng chung các tab”.

## 6. Cấp provider ở route: chia sẻ state trong một feature nhiều màn hình

Một nhóm route `/products`, `/products/:id` và `/products/:id/edit` có thể cần dùng chung bộ lọc hoặc selection khi di chuyển trong feature.

### 6.1. Componentless parent route làm owner

```ts
// products.routes.ts
import { Routes } from '@angular/router';
import { ProductFilterStore } from './product-filter.store';

export const PRODUCT_ROUTES: Routes = [
  {
    path: '',
    providers: [ProductFilterStore],
    children: [
      {
        path: '',
        loadComponent: () =>
          import('./products-list.page')
            .then(m => m.ProductsListPage)
      },
      {
        path: ':id',
        loadComponent: () =>
          import('./products-detail.page')
            .then(m => m.ProductsDetailPage)
      },
      {
        path: ':id/edit',
        loadComponent: () =>
          import('./products-edit.page')
            .then(m => m.ProductsEditPage)
      }
    ]
  }
];
```

Root router có thể lazy load cấu hình feature:

```ts
// app.routes.ts
import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'products',
    loadChildren: () =>
      import('./products/products.routes')
        .then(m => m.PRODUCT_ROUTES)
  },
  {
    path: 'home',
    loadComponent: () =>
      import('./home.page')
        .then(m => m.HomePage)
  }
];
```

**Giả định:** ba page standalone trong `PRODUCT_ROUTES` đã được định nghĩa ở các file tương ứng. Chúng có thể inject `ProductFilterStore` từ route ancestor mà **không** khai báo provider riêng. Nếu một page thêm `providers: [ProductFilterStore]`, instance ở page sẽ che instance route, gây chia sẻ không như mong muốn.

### 6.2. Cấp ở route cha hay route con?

| Nơi cấp provider | Phạm vi consumer | Tình huống |
|---|---|---|
| Route cha `products` | Danh sách, chi tiết, edit con | Filter hoặc feature state dùng chung |
| Route con `products/:id/edit` | Editor và descendants | Draft chỉ thuộc lượt edit |
| Component editor | Một instance editor | Bản nháp biến mất khi editor destroy |
| Root | Mọi route | Cart/session state cần dùng khi chưa vào products |

Cấp ở route cha tránh tạo ba owner rời rạc khi người dùng chuyển giữa children. Nhưng **nó không có nghĩa** route injector sẽ bị hủy ngay khi user rời toàn bộ `/products`; phần tiếp theo quan trọng hơn vị trí trong file routes.

## 7. Vòng đời route provider: không đồng nhất với điều hướng rời trang

Angular Router có thể giữ `EnvironmentInjector` của route sau khi navigation rời trang, tùy framework version, cache/reuse strategy và cấu hình dọn injector. Vì vậy:

> **Đặt SignalStore trong `Route.providers` không bảo đảm `withHooks.onDestroy` chạy mỗi lần rời URL.**

Cần tách:

| Sự kiện | Component instance | Route injector | Store route-scoped |
|---|---|---|---|
| Lần đầu vào lazy route | Có thể được tạo | Có thể được tạo | Có thể được khởi tạo khi inject |
| Đổi `:id` cùng route config | Có thể được reuse | Thường không cần tạo lại | Có thể là instance cũ |
| Rời feature tới Home | Có thể destroy | **Có thể vẫn được giữ** | Có thể vẫn còn |
| Trở lại feature | Có thể là view mới | Có thể dùng injector cũ hoặc mới | Phụ thuộc injector đã dọn |
| Custom detach/attach | Component có thể không destroy | Strategy có thể giữ route resources | Cần policy active/inactive riêng |

### 7.1. Lazy loading khác khởi tạo store

`loadChildren` tải mã cấu hình khi cần. `providers` đăng ký token tại injector; **store instance thường chỉ khởi tạo khi có consumer inject**. Việc tải JS chunk không đồng nghĩa đã tạo store; việc rời route không đồng nghĩa JS chunk được unload.

### 7.2. Lifecycle của component và route có thể lệch

Khi route `/products/A` → `/products/B` dùng cùng cấu hình route, Angular có thể **reuse** component. `ngOnInit` không chạy lại nhưng `ActivatedRoute.paramMap` phát ID mới. Nếu store thuộc route, nó cũng có thể tiếp tục sống; đừng dựa vào việc tạo instance mới để tự reset selection khi ID đổi.

Với custom `RouteReuseStrategy`, component có thể được **detach** mà không destroy. Nếu một store dừng polling trong `onDestroy`, nhưng component/injector chưa destroy, polling có thể vẫn chạy khi view ẩn.

### 7.3. Có thể dọn route injector tự động không?

Một số phiên bản Angular hỗ trợ cơ chế opt-in dọn route injectors không còn được dùng, ví dụ API `withAutoCleanupInjectors`. **Hãy kiểm phiên bản Angular và tài liệu API của dự án** trước khi dùng; custom reuse strategy cần tuân thủ hợp đồng giữ/dọn route handles. Không gọi `EnvironmentInjector.destroy()` thủ công từ guard để ép dọn resource do Router sở hữu.

Ngay cả khi injector được dọn, đừng dùng điều đó làm **cơ chế nghiệp vụ duy nhất** để xóa dữ liệu nhạy cảm khi user đổi tenant. Session reset nên là hành động rõ ràng do owner auth/data thực hiện.

### 7.4. Lựa chọn an toàn với route-scoped state

Nếu yêu cầu là "**rời màn hình chi tiết thì ngừng GET hiện tại**", chủ động phát một sự kiện dừng hoặc dùng component owner + cancellation, không mặc định route injector bị destroy đúng lúc.

Nếu yêu cầu là "**quay lại feature giữ bộ lọc**", có thể lưu query ở URL hoặc ở owner dài hơn theo UX. **Không** chỉ dựa vào việc một route injector tình cờ được cache: hành vi này có thể đổi theo phiên bản/config và không bảo đảm persistence qua reload.

## 8. Quy tắc DI: instance được tìm theo injector gần nhất

Angular DI tìm provider theo cây injector. Với cùng token `ProductFilterStore`:

```text
Root injector
  |
  +-- SessionUiStore (root instance)
  |
  +-- /products Route EnvironmentInjector
      |
      +-- ProductFilterStore (route instance R)
          |
          +-- ProductsListPage -> inject => R
          +-- ProductsDetailPage -> inject => R
          |
          +-- EditorComponent providers: [ProductFilterStore]
              |
              +-- inject => instance E, khác R
```

**Đặt provider lại là tạo một ranh giới instance mới**, không phải “cho phép dùng instance cũ”.

### 8.1. Một store có `providedIn: 'root'` vẫn có thể bị shadow

```ts
export const AppPreferencesStore = signalStore(
  { providedIn: 'root' },
  withState({ density: 'comfortable' as 'comfortable' | 'compact' })
);
```

Nếu một component khai báo:

```ts
@Component({
  providers: [AppPreferencesStore],
  // ...
})
export class SomePage {}
```

thì component đó có thể nhận **local instance**, khác header đang dùng root instance. Đây là lý do bug “header lưu compact nhưng trang hiển thị comfortable”. Khi cần root sharing, **không** thêm `providers` cùng token ở subtree trừ khi có ý định isolation.

### 8.2. Provider không tự sinh ra instance “global” khi import

```ts
import { ProductFilterStore } from './product-filter.store';
```

Import chỉ cho code biết token/type. Để inject:

- `providedIn: 'root'`, hoặc
- `providers: [ProductFilterStore]` trên component, route hay injector thích hợp.

Không cung cấp ở bất cứ đâu mà inject từ component sẽ gặp `NullInjectorError`. Không sửa bằng cách thêm root provider theo phản xạ khi vấn đề chỉ là provider đặt sai subtree.

### 8.3. Component-scoped store dùng được ở đâu?

Một service dùng trong route guard/resolver được chạy từ **route injection context**, không tự inject được provider chỉ có trong component chưa được tạo. Nếu guard cần cùng state với view, cân nhắc **route provider** hoặc chuyển logic guard sang data/auth service thích hợp. Đừng cấp lại store cho guard và component ở hai scope khác nhau rồi kỳ vọng chúng chia sẻ một object.

## 9. Chọn scope theo lifetime của nghiệp vụ, không theo mức “tiện inject”

Một phiếu đánh giá đủ ngắn có thể ngăn lỗi kiến trúc:

```text
State: productSearchFilter
Owner: /products feature shell
Readers: filter toolbar, product list, search summary
Writers: filter toolbar
Lifetime: khi ở feature; có thể phục hồi từ query params
Cross-route sharing: các route con /products/*
Needs persistence on reload: chỉ qua URL
Needs SSR/server authority: không
Store scope: route parent hoặc component shell
Reset triggers: mở feature mới nếu URL không có filter
```

Tình huống khác:

```text
State: cartDraft
Owner: shopping session
Readers: header, cart page, checkout
Writers: add-to-cart service/actions
Lifetime: xuyên nhiều route; xử lý logout và refresh
Cross-tab/device: cần giải pháp bổ sung
Store scope: root, có reset theo auth/session
Server authority: xác nhận giá/số lượng cuối khi checkout
```

Cùng tên `Store` nhưng hai contract về lifetime rất khác.

### 9.1. Khi một dialog cần dữ liệu từ root nhưng draft local

Tách:

- `ProductsCatalogStore` root/feature: dữ liệu catalog đọc.
- `ProductEditDraftStore` component-scoped: form và dirty state.
- Khi submit thành công: gọi gateway/update owner của catalog một lần có contract rõ.

Không để dialog ghi trực tiếp vào entity object của shared store trước khi user bấm Lưu — làm như vậy mất ranh giới giữa draft và committed state.

### 9.2. Khi nhiều tab cùng duyệt dữ liệu

Root SignalStore là **singleton trong một Angular app instance**, không tự đồng bộ browser tabs. Nếu cần sync giữa tabs, phải có `BroadcastChannel`, storage events, backend subscription hoặc chiến lược cache phù hợp; đồng thời xử lý thứ tự/version và quyền truy cập. Không lấy “chọn root provider” làm đáp án cho cross-tab syncing.

## 10. Tránh giữ state dẫn xuất thành hai writable sources

Trong SignalStore, state đầu vào ở `withState`, phép tính nên ở `withComputed`.

```ts
import { computed } from '@angular/core';
import {
  patchState, signalStore,
  withComputed, withMethods, withState
} from '@ngrx/signals';

type CartItem = {
  productId: string;
  quantity: number;
  unitPrice: number;
};

export const CartPreviewStore = signalStore(
  withState({ items: [] as readonly CartItem[] }),

  withComputed(({ items }) => ({
    total: computed(() =>
      items().reduce(
        (sum, item) => sum + item.quantity * item.unitPrice,
        0
      )
    ),
    lineCount: computed(() => items().length)
  })),

  withMethods(store => ({
    replaceItems(items: readonly CartItem[]): void {
      patchState(store, { items: [...items] });
    }
  }))
);
```

Không thêm `total` writable rồi dùng Angular `effect` để tự copy lại sau mỗi thay đổi. Một nguồn dữ liệu và một phép dẫn xuất thuần giúp state nhất quán hơn.

### 10.1. `patchState` không deep-clone mọi thứ

```ts
// SAI: mảng cũ có thể vẫn được Store/selector chia sẻ.
const items = store.items();
(items as CartItem[]).push(newItem);

// Đúng: tạo array mới.
patchState(store, {
  items: [...store.items(), newItem]
});
```

Đoạn `patchState` này thuộc code **bên trong `withMethods`** có quyền cập nhật store; component không nên được thiết kế để gọi `patchState` tùy ý. Nếu `CartItem` chứa object lồng nhau, cần copy phần nested bị sửa theo đúng ranh giới.

### 10.2. Computed không làm I/O

```ts
// Sai về mặt thiết kế:
withComputed(store => ({
  products: computed(() => http.get('/api/products')) 
  // Trả Observable chứ không tạo một state dữ liệu đã tải.
}))
```

`computed` là phép dẫn xuất **đồng bộ, lazy/memoized** từ Signals. Lời gọi mạng cần một owner với lifecycle/request policy rõ, ví dụ `withMethods + rxMethod` hoặc một API service. Không giả định đọc `products()` sẽ tự làm HTTP GET.

## 11. `withMethods`: API thay đổi state có ý nghĩa

Trong ví dụ `ProductFilterStore`, method `setQuery` mô tả đúng ý định. Nếu public methods chỉ gồm `setState(rawObject)`, mọi component lại tự quyết định invariant.

### 11.1. Đặt tên theo nghiệp vụ

```ts
withMethods(store => ({
  chooseCategory(category: ProductCategory): void {
    patchState(store, { category });
  },

  clearAllFilters(): void {
    patchState(store, { ...initialProductFilterState });
  }
}))
```

Hai methods này dễ test và review hơn việc để consumer sửa ba fields riêng rồi tự nhớ cập nhật các giá trị dẫn xuất.

### 11.2. Có thể trả về methods bất đồng bộ?

Có thể, nhưng cần quản lý **lỗi, hủy, request identity và owner**. SignalStore không tự biến mọi method async thành hàng đợi có cancel. Trả Promise từ method không đồng nghĩa có cancellation và cũng không tự tạo DevTools action history.

Khi nguồn là Observable, `rxMethod` từ `@ngrx/signals/rxjs-interop` là một cách tổ chức stream vào method của SignalStore. Cần chọn operator theo bài toán, không áp dụng mọi request chung một `switchMap`.

### 11.3. Phân biệt store methods với reducers

`patchState` thay đổi state của **SignalStore instance**. Nó **không** dispatch action vào global `@ngrx/store` trừ khi bạn chủ động thiết kế một bridge. Nếu ứng dụng dùng song song NgRx Store action-based, chọn một owner cho dữ liệu và giao tiếp qua facade/adapters có chiều rõ.

## 12. `withHooks`: khi nào store được init và destroy?

SignalStore hỗ trợ lifecycle hooks gắn với **instance được Angular DI tạo**.

```ts
// lifecycle-probe.store.ts
import { Injectable, inject } from '@angular/core';
import {
  signalStore, withHooks, withState
} from '@ngrx/signals';

@Injectable({ providedIn: 'root' })
export class LifecycleCounter {
  started = 0;
  destroyed = 0;
}

export const LifecycleProbeStore = signalStore(
  withState({ ready: true }),

  withHooks(() => {
    const counter = inject(LifecycleCounter);

    return {
      onInit(): void {
        counter.started += 1;
      },
      onDestroy(): void {
        counter.destroyed += 1;
      }
    };
  })
);
```

Đây là probe dành cho **học tập/kiểm thử**, không phải telemetry production. Với provider ở component, có thể assert `onDestroy` khi component được destroy. Với root, destroy thường xảy ra khi root injector/app destroy; với route, phụ thuộc **route EnvironmentInjector lifetime**.

### 12.1. `onInit` không đồng nghĩa “user vừa vào route”

`onInit` chạy khi instance store được khởi tạo. Nếu route injector và store vẫn còn sau khi rời feature, quay lại không nhất thiết tạo instance mới; do đó hook không chạy lại chỉ vì một `NavigationEnd`.

Nếu cần sự kiện **view entered**, phát riêng một method có ý nghĩa:

```ts
store.enterView(productId);
store.leaveView();
```

Owner gọi chúng theo lifecycle view/route **được xác nhận**, không dùng `withHooks.onInit` như event navigation khi scope dài hơn view.

### 12.2. `onDestroy` và subscriptions

- Được gọi khi owner injector thực sự dọn instance.
- Không tự chạy chỉ vì một Observable complete.
- Không chứng minh backend đã rollback một command khi request bị hủy.
- Với custom route detach, component/store có thể chưa bị destroy dù đang ẩn.

Nếu tự subscribe `interval`/WebSocket trong hooks, phải có teardown rõ và tránh giấu subscriptions ở root khi chỉ cần chạy trong feature. Với `rxMethod`, cơ chế subscription có lifecycle gắn với injection context, nhưng **nếu owner là root**, stream vẫn có thể sống lâu như root — đúng hay sai phụ thuộc yêu cầu.

## 13. Cấp đúng scope cho store có HTTP bất đồng bộ

Ta xây một SignalStore riêng cho **kết quả tìm kiếm** để minh họa ảnh hưởng của owner lên việc hủy GET. Đây là ví dụ đầy đủ hơn phần filter đồng bộ.

### 13.1. Dữ liệu và gateway

```ts
// products-search.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export interface ProductSummary {
  id: string;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductsSearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly ProductSummary[]> {
    return this.http.get<ProductSummary[]>(
      '/api/products',
      { params: { q: query } }
    );
  }
}
```

Gateway chỉ làm HTTP. **Không subscribe bên trong gateway** để `rxMethod`/consumer giữ được quyền kiểm soát request. Dữ liệu từ API có thể cần validate/normalize ở boundary trong ứng dụng thật.

### 13.2. State machine rõ ràng

```ts
// products-search.state.ts
import { ProductSummary } from './products-search.api';

export type SearchPhase =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string }
  | { kind: 'error'; query: string; message: string };

export interface ProductsSearchState {
  query: string;
  products: readonly ProductSummary[];
  phase: SearchPhase;
}

export const initialSearchState: ProductsSearchState = {
  query: '',
  products: [],
  phase: { kind: 'idle' }
};
```

Dùng discriminated union `phase` tránh nhiều boolean như `isLoading` và `isError` đồng thời không có policy. `products` là dữ liệu snapshot của query hiện hành; khi query thay, ta có thể xóa snapshot cũ để không hiển thị sản phẩm của query trước như thể thuộc query mới.

### 13.3. `rxMethod` nhận query, `switchMap` giữ “mới nhất thắng”

```ts
// products-search.store.ts
import { computed, inject } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import {
  EMPTY, catchError, pipe, switchMap, tap
} from 'rxjs';
import {
  ProductsSearchApi
} from './products-search.api';
import {
  initialSearchState, ProductsSearchState
} from './products-search.state';

export const ProductsSearchStore = signalStore(
  withState<ProductsSearchState>(initialSearchState),

  withComputed(({ products, phase }) => ({
    resultCount: computed(() => products().length),
    isLoading: computed(() => phase().kind === 'loading')
  })),

  withMethods((store, api = inject(ProductsSearchApi)) => {
    const runSearch = rxMethod<string>(
      pipe(
        switchMap(rawQuery => {
          const query = rawQuery.trim();

          if (!query) {
            patchState(store, {
              products: [],
              phase: { kind: 'idle' }
            });
            return EMPTY;
          }

          // Chỉ có một search-result slot hiện hành.
          patchState(store, {
            products: [],
            phase: { kind: 'loading', query }
          });

          return api.search(query).pipe(
            tap(products => {
              patchState(store, {
                products: [...products],
                phase: { kind: 'ready', query }
              });
            }),
            catchError(() => {
              patchState(store, {
                products: [],
                phase: {
                  kind: 'error',
                  query,
                  message: 'Không thể tìm sản phẩm'
                }
              });

              // Bắt lỗi ở inner, giữ runSearch sống cho query mới.
              return EMPTY;
            })
          );
        })
      )
    );

    return {
      search(rawQuery: string): void {
        patchState(store, { query: rawQuery });
        runSearch(rawQuery);
      },

      retry(): void {
        // Retry cùng query luôn được phép chạy lại HTTP.
        runSearch(store.query());
      },

      clear(): void {
        patchState(store, { query: '' });
        runSearch('');
      }
    };
  })
);
```

**Vì sao đoạn code chính không dùng `distinctUntilChanged()`?** `search()` và `retry()` cùng gọi `runSearch`. Nếu đặt `distinctUntilChanged()` trên toàn bộ command stream, lần retry **cùng query** sẽ bị bỏ qua dù người dùng chủ động yêu cầu tải lại. Nếu muốn tránh GET trùng do gõ phím nhưng vẫn cho phép retry, tách input events khỏi retry command, hoặc dùng trigger có `{ query, force }` và chính sách dedup rõ ràng. **Khử giá trị đầu vào lặp** không giống **bỏ lệnh người dùng lặp**.

### 13.4. Cấu hình theo component

```ts
// products-search.page.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { ProductsSearchStore } from './products-search.store';

@Component({
  selector: 'app-products-search',
  standalone: true,
  providers: [ProductsSearchStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search">Tìm sản phẩm</label>
    <input id="search" [value]="search.query()"
           (input)="onInput($event)" />

    <button type="button" (click)="search.retry()">
      Thử lại
    </button>

    @if (search.phase(); as phase) {
      @switch (phase.kind) {
        @case ('idle') {
          <p>Nhập từ khóa.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm {{ phase.query }}...</p>
        }
        @case ('error') {
          <p role="alert">{{ phase.message }}</p>
        }
        @case ('ready') {
          <p>{{ search.resultCount() }} sản phẩm.</p>
          <ul>
            @for (product of search.products(); track product.id) {
              <li>{{ product.name }}</li>
            }
          </ul>
        }
      }
    }
  `
})
export class ProductsSearchPage {
  readonly search = inject(ProductsSearchStore);

  onInput(event: Event): void {
    this.search.search(
      (event.target as HTMLInputElement).value
    );
  }
}
```

Store được cấp tại component, do đó mỗi instance page có **search session riêng**. Khi component bị destroy thật sự, subscription resources do `rxMethod` sở hữu ở injection context đó được dọn theo vòng đời tương ứng.

### 13.5. Nếu cần debounce input HTTP?

```ts
import { timer } from 'rxjs';

switchMap(rawQuery => {
  const query = rawQuery.trim();
  if (!query) {
    patchState(store, {
      products: [],
      phase: { kind: 'idle' }
    });
    return EMPTY;
  }

  patchState(store, {
    products: [],
    phase: { kind: 'loading', query }
  });

  // Timer nằm trong inner để query mới hủy cả delay/GET cũ ngay.
  return timer(250).pipe(
    switchMap(() => api.search(query)),
    tap(products => patchState(store, {
      products: [...products],
      phase: { kind: 'ready', query }
    })),
    catchError(() => {
      patchState(store, {
        products: [],
        phase: { kind: 'error', query, message: 'Lỗi tìm kiếm' }
      });
      return EMPTY;
    })
  );
})
```

Nếu dùng `debounceTime(250)` **trước** outer `switchMap`, request cũ chỉ được unsubscribe khi giá trị đã debounce đi tới `switchMap` — không phải ngay khi keypress mới xảy ra. Hãy chọn theo trải nghiệm và yêu cầu cancellation, không theo thói quen.

## 14. Điểm chốt: phân biệt provider lifetime với request lifetime

Một HTTP request có thể kết thúc **trước khi** store instance bị destroy. Ngược lại, store có thể sống lâu hơn view đang hiển thị. Vì vậy một workflow cần ít nhất hai policy:

1. **Instance ownership:** root, route hay component?
2. **Request cancellation:** query mới, user cancel, rời view, logout hoặc request timeout?

| Chủ sở hữu store | Khi nào request có thể tự bị dọn nhờ owner destroy? | Khi nào vẫn cần cancel chủ động? |
|---|---|---|
| Component | Component instance bị destroy | Đổi input khi component vẫn sống; route detach |
| Route | Route injector thật sự bị destroy | Rời view khi injector còn cache |
| Root | Root injector/app bị destroy | Hầu hết view/route-level events, logout |
| Dialog-local | Dialog component/injector bị destroy | Form reset/hủy operation khi dialog vẫn mở |

### 14.1. Ví dụ sai khi chuyển store cục bộ thành root

```ts
// Trước đây đúng vì mỗi page có một store:
@Component({ providers: [ProductsSearchStore] })
class SearchPage {}

// Sau đó người khác đổi Store thành providedIn:'root' và bỏ providers,
// nhưng không thêm policy 'pageLeft' hoặc 'clear' khi navigation đổi.
```

Hậu quả: query, result và request có thể tiếp tục tồn tại khi rời page. Điều này có thể là **chủ đích** nếu app muốn cache search xuyên route, nhưng không nên xảy ra tình cờ.

### 14.2. Reset state chưa đủ nếu request cũ còn chạy

Giả sử:

```text
t0: GET "mouse" đang chạy
t1: user rời route -> store.clear()
t2: GET "mouse" trả muộn -> patchState(products, "mouse" result)
```

Nếu `clear()` chỉ `patchState({query:'', products:[]})` mà không hủy inner, result cũ có thể được commit lại. Với code `runSearch('')` dùng `switchMap`, query rỗng vẫn đi qua operator để **unsubscribe GET cũ**. Với store root hoặc route giữ lâu, chính sách clear/cancel là đặc biệt quan trọng.

### 14.3. Request ID khi một nguồn có nhiều đường phát kết quả

`switchMap` bảo vệ một pipeline. Nếu response còn có thể phát từ cache, WebSocket hoặc service khác, state update nên có `requestId`, generation hoặc server version:

```ts
type RequestContext = {
  query: string;
  requestId: string;
  tenantId: string;
};
```

Khi result tới, kiểm đúng context trước `patchState`. Đừng để bản ghi tenant A ghi vào root store sau khi app chuyển sang tenant B. `providedIn:'root'` khiến cleanup policy còn quan trọng hơn, không kém đi.

## 15. `withHooks` và `rxMethod`: hai tầng teardown khác nhau

`rxMethod` giúp tạo một reactive method theo injection context; `withHooks` quản lý hoạt động **khởi tạo/hủy của instance**. Chúng bổ sung nhau, nhưng không đồng nghĩa với event navigation.

### 15.1. Ví dụ load ban đầu khi store khởi tạo

```ts
import {
  patchState, signalStore, withHooks, withMethods, withState
} from '@ngrx/signals';

export const InitialLoadStore = signalStore(
  withState({ initialized: false }),

  withMethods(store => ({
    initialize(): void {
      patchState(store, { initialized: true });
    }
  })),

  withHooks({
    onInit(store): void {
      store.initialize();
    }
  })
);
```

Nếu provider là component, khởi tạo instance component mới có thể chạy hook lần mới. Nếu provider là root, hook thường chỉ chạy ở lần instance root được tạo; nếu là route, không mặc định chạy mỗi lần route active trở lại.

### 15.2. Không đặt polling ngầm ở root khi chỉ cần một màn hình

Một `withHooks.onInit` của root store có thể bật timer/stream chạy lâu. Với polling danh sách chỉ cần khi một trang đang mở, ưu tiên **start/stop theo view active** hoặc component owner. Nếu buộc route-scoped, thêm activation gate và teardown ở `onDestroy`, hiểu rằng route injector có thể giữ lâu hơn view.

### 15.3. Không biến hooks thành event log nghiệp vụ

`onInit` và `onDestroy` trả lời câu hỏi "instance này sống khi nào". Chúng không có nghĩa:

- User đã nhìn thấy dữ liệu.
- Router đã điều hướng thành công.
- POST đã commit trên server.
- User đã thực sự đóng feature (có thể custom detach).
- Store đã được persist.

Những việc đó cần events/commands và hợp đồng riêng.

## 16. Chọn scope khi tích hợp router params và deep link

Nếu route là `/products/P01`, **URL** là nơi phù hợp lưu ID đang xem. Có thể đọc `ActivatedRoute.paramMap` rồi gọi method store khi ID đổi:

```ts
// products-detail.page.ts (minh họa)
import { ChangeDetectionStrategy, Component, DestroyRef, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';
import { ProductDetailStore } from './product-detail.store';

@Component({
  selector: 'app-products-detail',
  standalone: true,
  providers: [ProductDetailStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (detail.product(); as item) {
      <h1>{{ item.name }}</h1>
    }
  `
})
export class ProductsDetailPage {
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  readonly detail = inject(ProductDetailStore);

  constructor() {
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(id => {
      if (id !== null) {
        this.detail.selectId(id);
      } else {
        this.detail.clear();
      }
    });
  }
}
```

**Giả định:** `ProductDetailStore` là một SignalStore đã định nghĩa với `product()`, `selectId()` và `clear()`; ví dụ chỉ minh họa **đặt provider/lắng nghe route**. Không cần copy ID vào hai writable sources nếu URL đã là nguồn có thẩm quyền và store chỉ dẫn xuất view theo ID.

### 16.1. Vì sao không đọc snapshot một lần?

`/products/P01` → `/products/P02` có thể reuse cùng component instance. `route.snapshot.paramMap.get('id')` trong constructor chỉ chụp ID ban đầu. Lắng nghe `paramMap` bảo đảm method được gọi theo route params mới mà không chờ component destroy/recreate.

### 16.2. Route guard từ chối navigation

Đừng gọi `store.clear()` ngay lúc `NavigationStart`. Một `CanDeactivate` có thể trả false; trang vẫn hiển thị nhưng state đã bị xóa. Hãy gắn reset với owner destroyed hoặc event rời trang **đã được xác nhận** theo policy.

### 16.3. Query params và sharing

Filter cần bookmark qua URL: `/products?category=display&q=monitor`. Nếu app đưa filter vào SignalStore, hãy xác định chiều đồng bộ:

- URL là nguồn, SignalStore derive/patch theo `queryParamMap`.
- Khi user đổi filter, Router navigate cập nhật URL (có chủ đích).
- Tránh cả URL lẫn store cùng tự ý ghi qua hai effect lặp lại vô tận.

Nếu filter không cần deep link, một component-scoped store là đủ.

## 17. Provider scope khi dùng overlay, dialog và lazy components

Một dialog tạo qua overlay có thể có injector owner khác với component gọi nó. Khi mở dialog cần dùng chung SignalStore:

- Đừng mặc định dialog thấy provider của một component khác chỉ vì nó được mở từ component đó.
- Xem cấu hình injector/viewContainerRef của dialog/overlay API dự án, truyền state đã được phép chia sẻ hoặc cấp provider đúng nơi.
- Nếu dialog cần **draft riêng**, cấp store tại dialog content; không dùng singleton root chỉ để tránh truyền dữ liệu.
- Nếu dialog cần ghi kết quả vào feature store, làm điều đó qua method có nghĩa sau khi thao tác được xác nhận.

### 17.1. Hai editor được mở cùng lúc

```text
Editor A -> ProductDraftStore instance A -> draft A
Editor B -> ProductDraftStore instance B -> draft B
                    |
                Submit success
                    |
           Shared CatalogStore updated
```

Nên tách **draft local** và **committed entities shared**; nếu cả hai dialog inject cùng root draft store, sửa A có thể hiện trong B.

### 17.2. Route child cần state chung qua componentless parent

Khi componentless route cấp provider, guard/resolver và các route con có thể dùng chung route injector phù hợp. Nếu đặt provider lại ở từng child, mỗi child có thể nhận state riêng. Khi đọc code, luôn lần theo **cây injector** thay vì chỉ tên file hoặc module.

## 18. Kiểm thử SignalStore không cần NgRx root Store

Một SignalStore chỉ dùng `withState/withMethods` có thể unit test bằng TestBed đăng ký **chính token store**.

### 18.1. Test state và methods

```ts
// product-filter.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { ProductFilterStore } from './product-filter.store';

describe('ProductFilterStore', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [ProductFilterStore]
    });
  });

  it('có giá trị khởi tạo đúng', () => {
    const store = TestBed.inject(ProductFilterStore);

    expect(store.query()).toBe('');
    expect(store.category()).toBe('all');
    expect(store.onlyAvailable()).toBeFalse();
    expect(store.activeFilterCount()).toBe(0);
  });

  it('cập nhật query, giữ computed đồng bộ', () => {
    const store = TestBed.inject(ProductFilterStore);

    store.setQuery('  Bàn Phím  ');
    expect(store.query()).toBe('  Bàn Phím  ');
    expect(store.normalizedQuery()).toBe('bàn phím');

    store.selectCategory('accessory');
    store.toggleAvailable();

    expect(store.activeFilterCount()).toBe(2);
  });

  it('reset các filter về trạng thái ban đầu', () => {
    const store = TestBed.inject(ProductFilterStore);

    store.setQuery('abc');
    store.selectCategory('display');
    store.toggleAvailable();
    store.reset();

    expect(store.query()).toBe('');
    expect(store.category()).toBe('all');
    expect(store.onlyAvailable()).toBeFalse();
    expect(store.activeFilterCount()).toBe(0);
  });
});
```

Không có `provideStore()`, `provideState()`, `Actions` hay Reducer ở test này vì **SignalStore hoạt động độc lập**. Ta test methods làm thay đổi instance, sau đó computed phản ánh kết quả.

### 18.2. Unit test root store vẫn cần DI

```ts
import { SessionUiStore } from './session-ui.store';

it('root store có thể inject mà không khai báo provider cục bộ', () => {
  const session = TestBed.inject(SessionUiStore);
  session.selectWorkspace('workspace-A');

  expect(session.activeWorkspaceId()).toBe('workspace-A');
});
```

Ví dụ này đặt trong TestBed mới hoặc test suite đã reset cấu hình, vì `SessionUiStore` có `providedIn:'root'`. Trong một TestBed còn tồn tại qua nhiều assertions, state sẽ giữ theo instance; **mỗi `it` cần môi trường/fresh instance hoặc reset rõ** để test không phụ thuộc thứ tự.

## 19. Kiểm thử scope: hai component phải có hai instance khác nhau

Đây là một test quan trọng hơn việc chỉ assert `setQuery` chạy.

### 19.1. Hai component local-scoped

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ProductFilterStore } from './product-filter.store';

@Component({
  selector: 'app-filter-probe',
  standalone: true,
  providers: [ProductFilterStore],
  template: ''
})
class FilterProbeComponent {
  readonly filter = inject(ProductFilterStore);
}

it('mỗi component instance có một FilterStore riêng', () => {
  TestBed.configureTestingModule({
    imports: [FilterProbeComponent]
  });

  const first = TestBed.createComponent(FilterProbeComponent);
  const second = TestBed.createComponent(FilterProbeComponent);

  const one = first.componentInstance.filter;
  const two = second.componentInstance.filter;

  expect(one).not.toBe(two);

  one.setQuery('P01');
  expect(one.query()).toBe('P01');
  expect(two.query()).toBe('');

  first.destroy();
  second.destroy();
});
```

Nếu test bất ngờ cho ra **cùng instance**, kiểm xem provider đã bị đưa lên root/parent hay local provider bị bỏ. Nếu test component dùng một route shell parent có provider, hai descendants trong **cùng parent** mới là trường hợp cần chia sẻ.

### 19.2. Cùng parent chia sẻ cho hai children

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { ProductFilterStore } from './product-filter.store';

@Component({
  selector: 'app-left-pane',
  standalone: true,
  template: ''
})
class LeftPane {
  readonly filter = inject(ProductFilterStore);
}

@Component({
  selector: 'app-right-pane',
  standalone: true,
  template: ''
})
class RightPane {
  readonly filter = inject(ProductFilterStore);
}

@Component({
  selector: 'app-filter-shell',
  standalone: true,
  imports: [LeftPane, RightPane],
  providers: [ProductFilterStore],
  template: `
    <app-left-pane />
    <app-right-pane />
  `
})
class FilterShell {}

it('hai child trong một shell chia sẻ một instance', () => {
  TestBed.configureTestingModule({
    imports: [FilterShell]
  });

  const fixture = TestBed.createComponent(FilterShell);
  fixture.detectChanges();

  const left = fixture.debugElement
    .query(By.directive(LeftPane))
    .componentInstance as LeftPane;
  const right = fixture.debugElement
    .query(By.directive(RightPane))
    .componentInstance as RightPane;

  expect(left.filter).toBe(right.filter);

  left.filter.setQuery('monitor');
  expect(right.filter.query()).toBe('monitor');

  fixture.destroy();
});
```

Test cho thấy **scope là quan hệ injector ancestor–descendant**, không phụ thuộc hai component có được import từ cùng một file hay không.

### 19.3. Không gọi `TestBed.inject(ProductFilterStore)` khi store chỉ cấp trong component

```ts
// Không mong TestBed root injector tìm được local component provider:
TestBed.inject(ProductFilterStore);
```

Nếu `ProductFilterStore` chỉ nằm trong `FilterProbeComponent.providers`, root TestBed injector không có token ấy. Lấy instance từ `fixture.componentInstance.filter` hoặc injector của component/child cần kiểm.

## 20. Kiểm thử vòng đời với `withHooks`

Test này chứng minh teardown bám theo **actual owner destroy**, không phải hành động gọi `reset()`.

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  LifecycleCounter, LifecycleProbeStore
} from './lifecycle-probe.store';

@Component({
  standalone: true,
  template: '',
  providers: [LifecycleProbeStore]
})
class LifecycleOwnerComponent {
  readonly state = inject(LifecycleProbeStore);
}

it('onDestroy chạy khi component owner bị destroy', () => {
  TestBed.configureTestingModule({
    imports: [LifecycleOwnerComponent]
  });

  const counter = TestBed.inject(LifecycleCounter);
  const fixture = TestBed.createComponent(LifecycleOwnerComponent);

  // Injection trong component khởi tạo store instance.
  expect(fixture.componentInstance.state.ready()).toBeTrue();
  expect(counter.started).toBe(1);
  expect(counter.destroyed).toBe(0);

  fixture.destroy();

  expect(counter.destroyed).toBe(1);
});
```

Nếu store được cấp tại **route injector còn cache**, test component destroy **không chứng minh** store cũng đã destroy. Để xác nhận route lifecycle, dùng `RouterTestingHarness` và một probe được cấp ngay ở route, xác minh theo Angular version/reuse policy.

### 20.1. Test route provider không cần đọc private Router internals

Một integration test có thể cấu hình:

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Routes, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { ProductFilterStore } from './product-filter.store';

@Component({
  standalone: true,
  template: 'Query: {{ filter.query() }}'
})
class ProductsRouteProbePage {
  readonly filter = inject(ProductFilterStore);
}

@Component({ standalone: true, template: 'Home' })
class HomeProbePage {}

const routes: Routes = [
  {
    path: 'products',
    providers: [ProductFilterStore],
    component: ProductsRouteProbePage
  },
  {
    path: 'home',
    component: HomeProbePage
  }
];

it('route injector cấp store cho component của route', async () => {
  TestBed.configureTestingModule({
    providers: [provideRouter(routes)]
  });

  const harness = await RouterTestingHarness.create();
  const page = await harness.navigateByUrl(
    '/products',
    ProductsRouteProbePage
  );

  expect(page.filter.query()).toBe('');
  page.filter.setQuery('monitor');
  harness.detectChanges();
  expect(harness.routeNativeElement?.textContent)
    .toContain('Query: monitor');

  await harness.navigateByUrl('/home', HomeProbePage);
  // Không assert route store đã bị destroy chỉ vì navigation xong.
});
```

Trong ví dụ này, `ProductsRouteProbePage` inject `ProductFilterStore` từ route provider, còn `HomeProbePage` là component standalone tối thiểu. Test chứng minh **route injector cấp token cho component** mà không cần cung cấp tại root; nó chưa chứng minh thời điểm injector bị dọn.

Không khẳng định `onDestroy` của route store đã chạy chỉ vì vừa `navigateByUrl('/home')` thành công. Nếu cleanup là acceptance criterion, thêm probe đúng route injection context và kiểm cơ chế cleanup/reuse được framework hỗ trợ.

## 21. HTTP test `rxMethod`: request cũ bị hủy, lỗi không giết stream

Dùng `HttpTestingController` để xác minh **request lifecycle** của `ProductsSearchStore`. Phần 13 đã giữ `runSearch` không có `distinctUntilChanged()` để cho phép retry cùng query.

### 21.1. Cấu hình TestBed

```ts
// products-search.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { ProductsSearchStore } from './products-search.store';

describe('ProductsSearchStore', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ProductsSearchStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  afterEach(() => {
    TestBed.inject(HttpTestingController).verify({
      ignoreCancelled: true
    });
  });

  // Các test dưới thuộc describe này.
});
```

### 21.2. Chỉ request mới nhất được commit

```ts
it('query B hủy GET A, chỉ hiển thị B', () => {
  const store = TestBed.inject(ProductsSearchStore);
  const http = TestBed.inject(HttpTestingController);

  store.search('A');
  const reqA = http.expectOne(
    request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'A'
  );

  store.search('B');
  expect(reqA.cancelled).toBeTrue();

  const reqB = http.expectOne(
    request =>
      request.params.get('q') === 'B'
  );

  reqB.flush([{ id: 'B01', name: 'Bàn phím' }]);

  expect(store.phase()).toEqual({
    kind: 'ready', query: 'B'
  });
  expect(store.products().map(p => p.id)).toEqual(['B01']);
});
```

Đây là test về **subscription phía HTTP client**, không chứng minh backend đã hủy một transaction. Với GET search, người dùng chỉ quan tâm kết quả mới nhất nên `switchMap` phù hợp.

### 21.3. Query rỗng cũng phải dừng request cũ

```ts
it('clear hủy request đang chạy và đưa UI về idle', () => {
  const store = TestBed.inject(ProductsSearchStore);
  const http = TestBed.inject(HttpTestingController);

  store.search('mouse');
  const pending = http.expectOne('/api/products?q=mouse');

  store.clear();

  expect(pending.cancelled).toBeTrue();
  expect(store.phase()).toEqual({ kind: 'idle' });
  expect(store.products()).toEqual([]);
});
```

Nếu code dùng `filter(query => query !== '')` **trước `switchMap`**, query rỗng có thể bị bỏ mà không hủy GET cũ. Trong ví dụ, nhánh `if (!query) return EMPTY` **nằm trong `switchMap`**, nên outer nhận query mới và hủy inner cũ trước.

### 21.4. Error rồi retry cùng query

```ts
it('HTTP lỗi rồi retry cùng query vẫn tạo GET mới', () => {
  const store = TestBed.inject(ProductsSearchStore);
  const http = TestBed.inject(HttpTestingController);

  store.search('keyboard');
  http.expectOne('/api/products?q=keyboard').flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(store.phase().kind).toBe('error');

  store.retry();

  const retry = http.expectOne(
    '/api/products?q=keyboard'
  );
  retry.flush([{ id: 'P01', name: 'Keyboard' }]);

  expect(store.phase().kind).toBe('ready');
});
```

**Test này sẽ thất bại nếu ai đó thêm `distinctUntilChanged()` vào `runSearch`** mà không tách lệnh retry riêng. Nếu muốn dedup khi nhập nhưng vẫn retry, có thể tạo hai loại trigger hoặc `force` flag thay vì chặn mọi lệnh lặp.

### 21.5. Nếu component bị destroy thì HTTP có bị hủy?

Test với component thật cấp `ProductsSearchStore`, gọi `search('A')` và giữ `TestRequest`, rồi `fixture.destroy()`; assert `req.cancelled` sau khi owner được dọn. Đây là **test lifecycle theo component provider**.

Nếu bạn cấp store ở **root**, destroy component không destroy root store; request sẽ không bị hủy bởi owner destruction. Cần method `clear/cancel` hoặc activation policy theo view.

## 22. Lỗi thường gặp khi chọn provider scope

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm/sửa |
|---|---|---|
| `NullInjectorError` khi inject store | Chỉ khai báo `signalStore`, chưa cấp provider trong injector | Thêm provider ở owner đúng hoặc root config |
| Hai component cần chia sẻ nhưng state khác nhau | Mỗi component đều khai báo `providers:[Store]` | Cấp ở parent chung |
| Hai editor cần độc lập nhưng draft trùng nhau | DraftStore `providedIn:'root'` | Cấp ở từng editor/dialog |
| Header và page đọc khác preference | Page shadow root store bằng local provider | Bỏ provider trùng khi muốn cùng root instance |
| Rời route mà data vẫn còn | Route injector/store có thể được cache | Reset session có chủ đích hoặc scope theo component |
| Quay lại route mất filter | Provider/component đã destroy và không có persistence | URL hoặc owner cao hơn theo UX |
| `withHooks.onInit` không chạy lại | Instance store không được tạo lại | Dùng explicit enterView method |
| `onDestroy` không chạy sau navigation | Route injector/custom detach còn giữ instance | Kiểm actual owner/reuse/cleanup |
| Root store giữ dữ liệu tenant cũ | Không reset khi auth đổi | Auth boundary reset + invalidation |
| Guard không inject được store của component | Component injector chưa tồn tại trong guard | Route provider hoặc dedicated auth/data service |
| Hai component chỉ import cùng store file nhưng không share | Import không quy định DI scope | Kiểm cây injector và provider |
| Component test `TestBed.inject` không tìm được store | Provider chỉ nằm ở component | Lấy từ fixture.componentInstance/injector |
| State đổi nhưng computed không đúng | Mutation object nested hoặc hai nguồn writable | `patchState` immutable, chỉ một source |
| Lỗi HTTP khiến search không chạy nữa | `catchError` ở outer rxMethod pipeline | Catch inner HTTP, return `EMPTY` |
| Retry cùng query không phát request | `distinctUntilChanged` chặn command lặp | Tách retry/force hoặc bỏ dedup |
| Query rỗng không hủy GET trước | `filter` bỏ giá trị trước `switchMap` | Cho rỗng đi tới switchMap và `EMPTY` |
| Một store root khiến nhiều GET chồng lấn | Không có concurrency policy/ownership | `switchMap`, request ID, keyed state |
| Tưởng `rxMethod` tự persist/cancel server mutation | Client subscriptions khác backend commit | Policy retry/idempotency/backend status |
| Coi SignalStore là NgRx Store global action log | Khác API và semantics | Chọn observability theo yêu cầu |
| Copy state sang local `signal` thứ hai | Hai nguồn sự thật | Đọc Signal trực tiếp, dùng draft local có chủ đích |
| UI root cần feature trước khi route load | Store chỉ có provider ở lazy route | Đưa shared owner lên root nếu cần |
| Tưởng root chia sẻ giữa tabs/thiết bị | DI chỉ thuộc app runtime | Đồng bộ qua backend/transport khác |
| Polling còn chạy khi view ẩn | Root/route store còn sống, không gate active | Start/stop rõ theo session/view |

## 23. Bài tập thực hành

### Bài A — Chọn owner cho bốn loại state

Một ứng dụng có:

1. Hai dialog chỉnh sửa sản phẩm mở cùng lúc, mỗi dialog có draft chưa lưu.
2. Thanh header và giỏ hàng ở nhiều route cần tổng số món.
3. Toolbar/filter/list trong cùng subtree trang sản phẩm dùng chung filter.
4. Một danh sách sản phẩm HTTP dùng ở hai route, cần cache theo query và tenant.

Hãy chọn provider scope và nêu phần nào không thể giải quyết chỉ bằng `signalStore`.

<details>
<summary>Đáp án bài A</summary>

1. Mỗi dialog/editor cấp `DraftStore` tại component/dialog injector; hai instance độc lập, tránh draft A ghi vào B.
2. `CartStore` ở root hoặc một owner đủ bao phủ nhiều route; nếu cần persistence qua reload/tab/thiết bị, phải thêm data/persistence layer và backend contract.
3. `ProductFilterStore` ở parent component hoặc parent route; child toolbar/list inject cùng instance. Không đặt provider lặp ở mỗi child.
4. Chọn shared owner/query cache có key đầy đủ `tenantId + filter/page`, freshness/invalidation và cancellation. SignalStore root/feature có thể quản lý UI/cache metadata, nhưng **không tự tạo cache TTL hay phân quyền**, backend phải xác thực.

</details>

### Bài B — Tìm lỗi DI shadowing

Cho:

```ts
export const PreferencesStore = signalStore(
  { providedIn: 'root' },
  withState({ theme: 'light' as 'light' | 'dark' }),
  withMethods(store => ({
    setTheme(theme: 'light' | 'dark') {
      patchState(store, { theme });
    }
  }))
);

@Component({
  selector: 'app-page',
  standalone: true,
  providers: [PreferencesStore],
  template: ''
})
class Page {
  readonly prefs = inject(PreferencesStore);
}
```

Root header inject `PreferencesStore` và gọi `setTheme('dark')`. Tại sao `Page.prefs.theme()` vẫn là `'light'`? Sửa code thế nào khi page cần đúng theme của header?

<details>
<summary>Đáp án bài B</summary>

`Page.providers: [PreferencesStore]` tạo provider gần hơn và có thể tạo **một instance local khác**. Header đọc root instance; Page đọc local instance vẫn có initial theme `light`.

Khi muốn chia sẻ root instance, **bỏ `providers: [PreferencesStore]` khỏi Page** và giữ store `providedIn: 'root'`. Nếu page thật sự cần preview theme độc lập, dùng một **DraftThemeStore** khác cấp tại page thay vì shadow `PreferencesStore` của app.

</details>

### Bài C — `onDestroy` khác `pageLeft`

Một SignalStore được cấp trong `Route.providers` của `/products`, và có `withHooks({onInit, onDestroy})` dừng polling khi destroy. Người dùng rời Products sang Home, nhưng polling vẫn chạy.

1. Có kết luận đây là lỗi Angular/NgRx không?
2. Điều gì quyết định lúc `onDestroy` chạy?
3. Nếu UX muốn polling dừng ngay khi feature không active, làm sao thiết kế?
4. Nếu dùng custom detach/attach, cần chú ý gì?

<details>
<summary>Đáp án bài C</summary>

1. **Không thể kết luận**: route injector có thể được giữ sau navigation; destroy của component và route injector không đồng nhất.
2. `onDestroy` chạy khi **instance store/owner injector thực sự bị destroy**, phụ thuộc provider scope, Router config và reuse/cleanup behavior.
3. Có method `startPolling()/stopPolling()` hoặc activation gate theo **view session đã xác nhận**. Component/feature coordinator gọi stop khi rời hợp lệ; tránh reset ngay `NavigationStart` vì navigation có thể bị guard từ chối. Nếu muốn teardown theo component, cân nhắc cấp store tại component nếu chia sẻ không cần kéo dài.
4. Detached component có thể chưa destroy, đồng thời vẫn được attach lại. Test đúng Router strategy và không tự hủy injector mà handle đang cần dùng.

</details>

### Bài D — HTTP search và vòng đời store

Một SignalStore tìm kiếm dùng `rxMethod<string>` nhận input query, `switchMap` gọi GET, `catchError` bên trong HTTP. Component cấp store tại `providers`. Timeline:

```text
t0 store.search('mouse') -> GET mouse
t1 store.search('keyboard') -> GET mouse unsubscribe; GET keyboard
t2 store.clear() -> query '', products=[], idle
t3 user retry() cùng query mới
t4 component destroy
```

Hãy trả lời:

1. Tại sao input rỗng vẫn phải đi tới `switchMap`?
2. Nếu `runSearch` có `distinctUntilChanged`, điều gì có thể xảy ra khi retry cùng query?
3. Khi component destroy, subscription do store sở hữu cần có hành vi gì?
4. Nếu chuyển store sang root, điều gì phải thiết kế thêm?

<details>
<summary>Đáp án bài D</summary>

1. Query rỗng là **một thay đổi có ý nghĩa**: outer `switchMap` cần nhận emission để hủy GET cũ; sau đó nhánh `EMPTY` dừng ở trạng thái idle. Nếu `filter(Boolean)` trước `switchMap`, GET cũ có thể tiếp tục.
2. Khi user retry **cùng string**, `distinctUntilChanged` có thể bỏ trigger và không gọi GET nữa. Bỏ dedup khỏi command stream hoặc dùng `{query,force}` và tách retry.
3. Với store cấp ở component, các subscriptions/tác vụ do `rxMethod` quản lý theo injection context cần dừng khi component owner bị destroy; nên có integration test `HttpTestingController.cancelled` và không giả định backend rollback.
4. Root instance sống lâu hơn view: cần `enter/leave` hoặc `clear/cancel` khi navigation, reset khi logout/đổi tenant, policies về request ID, cache freshness và security. Dữ liệu không tự persist sang tab khác hoặc qua reload.

</details>

## 24. Checklist khởi tạo và chọn scope SignalStore

**Xác định owner**

- [ ] Đã phân loại state UI cục bộ, feature, session, server cache và command?
- [ ] Có bao nhiêu consumer cần **cùng một instance**?
- [ ] State nên mất khi component destroy, khi rời feature hay khi logout?
- [ ] Nếu cần URL/deep link, đã xem Router/query params là nguồn tự nhiên chưa?
- [ ] Khi cần cross-tab/device/persistence, đã có giải pháp ngoài DI chưa?

**Khai báo store**

- [ ] `signalStore(...)` được tạo từ `withState` và các features cần thiết, không nhầm với global NgRx Store?
- [ ] `withComputed` chỉ dùng cho phép dẫn xuất đồng bộ, không HTTP?
- [ ] `withMethods` expose commands có nghĩa thay vì mở writable state cho consumer?
- [ ] `patchState` cập nhật immutable, không mutate array/object cũ?
- [ ] Có tránh trùng tên state, computed và methods trong cùng store không?
- [ ] Nếu store cần I/O, có rõ RxJS policy và error/cancellation?

**Provider và DI**

- [ ] Store **không có `providedIn:'root'`** đã được cấp trong injector mong muốn?
- [ ] Store **có `providedIn:'root'`** không bị local provider vô tình shadow?
- [ ] Hai children cần chia sẻ có đúng một provider tại parent/route ancestor?
- [ ] Hai dialogs/editors cần độc lập có provider riêng?
- [ ] Guard/resolver có inject được từ scope mà nó thực sự chạy?
- [ ] Provider đặt trong route cha/con phù hợp với các consumer của feature?
- [ ] Không cấp provider cho từng hàng trong danh sách dài nếu không cần mỗi hàng một store?

**Lifecycle và reset**

- [ ] Có phân biệt code lazy loaded, component activation, route injector và store instance?
- [ ] `withHooks.onInit/onDestroy` gắn với actual instance lifetime, không giả định là page entered/left?
- [ ] Nếu Router reuse component hoặc cache injector, có policy xử lý data stale?
- [ ] Nếu custom route detach, có test hành vi khi view ẩn nhưng component còn sống?
- [ ] Auth/tenant switch có reset data, invalidation và bỏ response cũ?
- [ ] Store root không giữ form draft giữa các user/instance ngoài ý muốn?

**Async và performance**

- [ ] `rxMethod`/HTTP được cấp tại owner có lifetime phù hợp?
- [ ] `catchError` nằm trong inner request để lỗi không kết thúc command stream?
- [ ] `switchMap/exhaustMap/concatMap/mergeMap` được chọn theo nghiệp vụ?
- [ ] Query rỗng/clear có **thực sự hủy** request cũ?
- [ ] Retry cùng query không bị `distinctUntilChanged` chặn nhầm?
- [ ] Có tách client unsubscribe khỏi backend transaction cancellation?
- [ ] Nếu nhiều query/tenant cùng tồn tại, có key/request ID và cache policy rõ?

**Kiểm thử**

- [ ] Unit test store local với `TestBed.providers` mà không thêm `provideStore` vô cớ?
- [ ] Test initial state, methods và computed khi state thay đổi?
- [ ] Test hai component local có **hai instance khác nhau**?
- [ ] Test hai children cùng parent nhận **cùng instance**?
- [ ] Test `withHooks.onDestroy` khi owner thật sự destroy?
- [ ] Test HTTP A→B, clear/rỗng, error→retry và teardown với `HttpTestingController`?
- [ ] Với route provider, có test trên Angular/Router config thật trước khi kết luận injector bị dọn?
- [ ] Có kiểm NgRx SignalStore không tự tạo action history/audit bền vững?

**Ghi nhớ:** `signalStore(...)` mô tả **state và hành vi**, còn Angular DI quyết định **bao nhiêu instance tồn tại và ai sở hữu chúng**. Component provider phù hợp với bản nháp/UI session độc lập; parent component/route provider phù hợp với state chia sẻ trong feature; `{ providedIn:'root' }` phù hợp với state dùng xuyên nhiều route **khi có reset/session policy**. `withHooks` theo **actual injector lifetime**, không tự tương đương navigation event. Với HTTP, `rxMethod` cần chính sách hủy/retry rõ và không được dựa chỉ vào provider scope để bảo vệ khỏi kết quả lỗi thời. Chọn đúng ranh giới ngay từ đầu sẽ giúp Angular Signals, RxJS và NgRx phối hợp mà không tạo các nguồn trạng thái mâu thuẫn.

---

### Tài liệu tham khảo

- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `signalStore`, `withState`, `withComputed`, `withMethods`, `withHooks`.
- [NgRx — Signals overview](https://ngrx.io/guide/signals): kiến trúc quản lý state theo Angular Signals.
- [NgRx — RxJS integration](https://ngrx.io/guide/signals/rxjs-integration): `rxMethod`, stream và side effects.
- [NgRx — SignalStore API](https://ngrx.io/api/signals/signalStore): khai báo store type và config provider.
- [Angular — Dependency injection](https://angular.dev/guide/di): cách Angular tìm providers/injectors.
- [Angular — Hierarchical DI](https://angular.dev/guide/di/hierarchical-dependency-injection): root, environment và component providers.
- [Angular — Route providers](https://angular.dev/api/router/Route): route-scoped injector và descendants.
- [Angular — Customizing route behavior](https://angular.dev/guide/routing/customizing-route-behavior): reuse và vòng đời của route.
- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, OnPush và reactivity.
- [Angular — Testing HTTP](https://angular.dev/guide/http/testing): `provideHttpClientTesting`, `HttpTestingController`.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `takeUntil`, `catchError` và cancel subscriptions.
