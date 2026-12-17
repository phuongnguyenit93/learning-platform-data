# Đọc state bằng Observable hoặc Signal theo API phiên bản hỗ trợ

Một màn hình Angular dùng NgRx Store để giữ danh sách sản phẩm, trạng thái tải và ID đang chọn. Hai component có thể đọc **cùng một state** theo hai cách:

~~~typescript
// Cách A: đọc dưới dạng RxJS Observable.
readonly products$ = this.store.select(catalogFeature.selectItems);

// Cách B: NgRx Store từ v16 có API Signal.
readonly products = this.store.selectSignal(catalogFeature.selectItems);
~~~

Cách A trả `Observable<readonly Product[]>`; cách B trả `Signal<readonly Product[]>`. Hai cách **không tạo hai Store** và không khác nhau về quyền cập nhật: nguồn dữ liệu vẫn là state của NgRx, do **reducer xử lý action**. Khác nhau ở **giao diện đọc**, cách kết hợp dữ liệu, cách dùng template và vòng đời subscription. Đặc biệt, **không phải phiên bản `@ngrx/store` nào cũng có `Store.selectSignal`**.

Bài thuộc chương **NgRx Store** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi mô-đun là tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm trực tiếp: **“Đọc state bằng Observable hoặc Signal theo API phiên bản hỗ trợ”**. Nội dung áp dụng cả ứng dụng duy trì NgRx cũ và ứng dụng mới có hỗ trợ Signals.

**Kết quả mong đợi:** sau bài này, bạn có thể chọn API đọc state đúng phiên bản, viết cùng tính năng với `AsyncPipe` hoặc `selectSignal`, tránh tạo subscription thừa, biết khi nào cần `toSignal`, không nhầm `Store.selectSignal` với NgRx SignalStore, và kiểm thử rằng hai consumer nhìn thấy cùng các transition của reducer.

> **Mốc phiên bản cần nhớ:** `Store.selectSignal` được giới thiệu trong **NgRx v16**, cùng thời kỳ Angular Signals (Angular 16). `Store.select` trả Observable đã có từ các thế hệ NgRx trước và vẫn là cách đọc hợp lệ ở những phiên bản mới hỗ trợ nó. Bài sử dụng chữ ký thực tế từ NgRx v16 trở lên và các API Angular hiện đại. Dự án đang dùng NgRx 15 hoặc cũ hơn **không được sao chép `store.selectSignal(...)`**; cần đọc qua `Store.select`/`AsyncPipe` hoặc nâng cấp bộ thư viện tương thích. Hãy kiểm tra phiên bản **đang được cài trong dự án**, không suy ra chỉ từ ví dụ này.

## 1. Nguồn state không thay đổi theo cách đọc

Trước khi so sánh hai API, hãy phân biệt **nguồn dữ liệu** và **cơ chế quan sát**:

~~~mermaid
flowchart LR
    U["Người dùng"] --> A["store.dispatch(action)"]
    A --> R["Reducer: state mới bất biến"]
    R --> S["NgRx Store"]
    S --> SE["Memoized selector"]
    SE --> O["store.select(...)"]
    SE --> SI["store.selectSignal(...)"]
    O --> AP["AsyncPipe / RxJS pipeline"]
    SI --> TM["Template đọc signal() / computed"]
    AP --> V["Angular view"]
    TM --> V
~~~

Giả sử Store chứa:

~~~typescript
interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
}

interface CatalogState {
  readonly items: readonly Product[];
  readonly selectedId: string | null;
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly error: string | null;
}
~~~

Khi action `ProductsLoaded` làm reducer thay `items`, cả consumer Observable lẫn consumer Signal **đều quan sát cùng snapshot đã thay đổi**. Việc lấy state qua Signal không cho component quyền `set` vào Store, và việc dùng Observable không tự phát HTTP. Dữ liệu từ server vẫn phải được owner/Effects điều phối và reducer áp dụng theo action phù hợp.

**Ba quy tắc nền tảng:**

1. **NgRx Store là nguồn state phía client**, còn dữ liệu nghiệp vụ backend có thể vẫn là nguồn xác nhận cuối cùng. `select` và `selectSignal` chỉ đọc; thay đổi phải đi qua `dispatch(action)` và reducer.
2. **Selector là mô tả phần state cần đọc**. Dùng một selector chung cho cả hai cơ chế sẽ tránh viết hai định nghĩa mâu thuẫn.
3. **Cách đọc không quyết định concurrency của HTTP**. `switchMap` trong Effect điều phối request; việc dùng Signal trong component không tự hủy request cũ.

## 2. Ma trận phiên bản và lựa chọn API

| Môi trường dự án | Cách đọc Store | Nhận xét |
|---|---|---|
| NgRx trước v16 | `store.select(selector)` → Observable | Cách tương thích an toàn cho dự án cũ |
| NgRx v16 trở lên, có `Store.selectSignal` | `store.selectSignal(selector)` → Signal | Đọc đồng bộ `value()`; thuận tiện cho template/computed |
| NgRx v16 trở lên, cần toán tử RxJS | `store.select(selector)` → Observable | Vẫn là lựa chọn tự nhiên cho stream, time/cancellation |
| Angular có `toSignal` nhưng NgRx Store chưa có `selectSignal` | `toSignal(store.select(selector), options)` | Bridge tùy điều kiện Angular/NgRx; tạo subscription |
| Ứng dụng đã chọn `@ngrx/signals` SignalStore | Đọc các state/computed signals của instance SignalStore | Đây là **một API/quản lý state khác**, không phải cú pháp thay thế `Store.select` tự động |
| Ứng dụng dùng `@ngrx/component-store` | `ComponentStore.select(...)` và `selectSignal(...)` tùy phiên bản | Không nhầm với `Store` toàn cục trong `@ngrx/store` |

Mốc NgRx v16 cho `Store.selectSignal` được công bố trong thông báo phát hành NgRx v16 năm 2023. Ở các phiên bản mới hơn, API có thể thay đổi phần tùy chọn hoặc ràng buộc tương thích; **đọc tài liệu đúng major version mà dự án đã cài**.

### Kiểm tra phiên bản trước khi dùng code

Một số câu lệnh có ích trong terminal dự án (đây là ví dụ cho người học, không phải bước bắt buộc của bài):

~~~bash
npm ls @ngrx/store @angular/core rxjs
npm ls @ngrx/effects @ngrx/signals
~~~

Hoặc quan sát dependencies đã được cài bằng công cụ quản lý gói tương ứng (`pnpm why`, `yarn why`). Phân biệt **một dependency khai báo** với **bản thực sự được resolve**; với monorepo, peer dependencies và lockfile có thể khiến kết luận chỉ nhìn một nơi bị sai.

Khi TypeScript báo `Property 'selectSignal' does not exist on type 'Store<...>'`, việc đầu tiên là xác minh `@ngrx/store` đang dùng. **Không vá bằng ép kiểu `as any`**, vì nếu method thật sự không có ở runtime thì code vẫn lỗi. Hãy dùng `select` hoặc nâng cấp một cách có kiểm soát.

### Không yêu cầu chuyển đổi ồ ạt

Nếu dự án có hàng trăm component đang dùng `AsyncPipe` và `store.select` ổn định, **không có yêu cầu kiến trúc bắt buộc chuyển tất cả sang `selectSignal`**. Có thể chọn API theo từng consumer, miễn là không nhân bản writable state và các selector còn đúng ngữ nghĩa.

## 3. Dựng một feature NgRx Store làm nền tảng chung

Để so sánh cùng một kết quả, ta xây feature `catalog` với action, reducer và selector. Giả sử API server trả sản phẩm `{id,name,priceVnd}`; lúc khởi động feature không tự fetch. Mục tiêu phần này là cho cả hai cách đọc sử dụng **chính một source state**.

### 3.1. Kiểu dữ liệu và action

~~~typescript
// catalog.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
}

export const CatalogActions = createActionGroup({
  source: 'Catalog',
  events: {
    'Load Requested': emptyProps(),
    'Load Succeeded': props<{ items: readonly Product[] }>(),
    'Load Failed': props<{ message: string }>(),
    'Product Selected': props<{ id: string | null }>(),
  },
});
~~~

Tên action phân biệt **ý định tải**, **phản hồi thành công**, **lỗi** và **chọn UI item**. Ở đây chưa làm HTTP; trong ứng dụng thực `Load Requested` thường được một NgRx Effect xử lý. Reducer không trực tiếp gọi API.

### 3.2. Reducer tạo state bất biến

~~~typescript
// catalog.reducer.ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';
import { CatalogActions, Product } from './catalog.actions';

export interface CatalogState {
  readonly items: readonly Product[];
  readonly selectedId: string | null;
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly error: string | null;
}

const initialState: CatalogState = {
  items: [],
  selectedId: null,
  status: 'idle',
  error: null,
};

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: createReducer(
    initialState,

    on(CatalogActions.loadRequested, (state) => ({
      ...state,
      status: 'loading' as const,
      error: null,
    })),

    on(CatalogActions.loadSucceeded, (state, { items }) => ({
      ...state,
      items,
      status: 'ready' as const,
      error: null,
    })),

    on(CatalogActions.loadFailed, (state, { message }) => ({
      ...state,
      status: 'error' as const,
      error: message,
    })),

    on(CatalogActions.productSelected, (state, { id }) => ({
      ...state,
      selectedId: id,
    }))
  ),
});
~~~

`createFeature` cung cấp những selector tiện lợi theo tên feature/field, ví dụ `catalogFeature.selectItems`, `catalogFeature.selectStatus`, `catalogFeature.selectSelectedId`. Các selector này được dùng chung cho `Store.select` và `Store.selectSignal`.

**Lưu ý về ví dụ:** khi tải lại thất bại, reducer hiện giữ `items` cũ cùng `status='error'`. Đây là một chính sách có chủ ý (có thể hiển thị dữ liệu cũ kèm cảnh báo). Nếu sản phẩm không cho phép hiển thị kết quả cũ, cần xóa `items` hoặc gắn chúng với `requestId/scope` rõ ràng. Không kết luận rằng `items=[]` luôn nghĩa là đã tải và không có kết quả; phải xem `status`.

### 3.3. Đăng ký Store trong ứng dụng standalone

~~~typescript
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import {
  provideState,
  provideStore,
} from '@ngrx/store';
import { catalogFeature } from './catalog.reducer';

export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(),
    provideState(catalogFeature),
  ],
};
~~~

Ví dụ là cấu hình tối thiểu cho Store feature; app thật có thể đã đăng ký `provideStore()` ở nơi khác và chỉ thêm `provideState(catalogFeature)` tại route hoặc feature. **Không đăng ký `provideStore()` một cách trùng lặp** khi root đã được cấu hình. Nếu dùng Angular modules, dự án có thể đang dùng `StoreModule.forRoot/forFeature` tương ứng. Cách đọc `Store.select`/`Store.selectSignal` không phụ thuộc quyết định bootstrapping đó, miễn feature đã được đăng ký tại đúng scope.

### 3.4. Selector dẫn xuất dùng chung

~~~typescript
// catalog.selectors.ts
import { createSelector } from '@ngrx/store';
import { catalogFeature } from './catalog.reducer';

export const selectSelectedProduct = createSelector(
  catalogFeature.selectItems,
  catalogFeature.selectSelectedId,
  (items, selectedId) =>
    selectedId === null
      ? null
      : items.find((item) => item.id === selectedId) ?? null
);

export const selectCatalogVm = createSelector(
  catalogFeature.selectStatus,
  catalogFeature.selectItems,
  catalogFeature.selectError,
  (status, items, error) => ({
    status,
    items,
    error,
    isLoading: status === 'loading',
    isEmpty: status === 'ready' && items.length === 0,
  })
);
~~~

`selectCatalogVm` là **derived read model**. Nó không thuộc một `WritableSignal` riêng, không có method `set`. Tất cả consumer dùng cùng selector để quyết định trạng thái UI, tránh một component cho rằng `[]` nghĩa là loading, component khác cho rằng là empty.

## 4. Đọc Observable: Store.select(selector)

`Store.select(selector)` trả `Observable<T>`. Với Angular template, `AsyncPipe` là công cụ tự subscribe và unsubscribe theo vòng đời view.

~~~typescript
// catalog-observable.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';
import { CatalogActions } from './catalog.actions';
import { selectCatalogVm } from './catalog.selectors';

@Component({
  selector: 'app-catalog-observable',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      @if (vm.isLoading) {
        <p role="status">Đang tải danh mục...</p>
      } @else if (vm.status === 'error') {
        <p role="alert">{{ vm.error }}</p>
      } @else if (vm.isEmpty) {
        <p>Danh mục hiện chưa có sản phẩm.</p>
      } @else if (vm.status === 'ready') {
        <ul>
          @for (item of vm.items; track item.id) {
            <li>{{ item.name }} — {{ item.priceVnd }} VND</li>
          }
        </ul>
      } @else {
        <p>Chưa bắt đầu tải dữ liệu.</p>
      }
    }
    <button type="button" (click)="load()">Tải dữ liệu</button>
  `,
})
export class CatalogObservableComponent {
  private readonly store = inject(Store);

  readonly vm$ = this.store.select(selectCatalogVm);

  load(): void {
    this.store.dispatch(CatalogActions.loadRequested());
  }
}
~~~

Ở đây:

- `vm$` là **Observable**, được template truyền cho `AsyncPipe`. Nếu viết `vm$()`, TypeScript sẽ báo lỗi vì Observable không phải một Signal callable.
- `AsyncPipe` tạo subscription và dọn nó khi view/component không còn dùng Observable.
- `OnPush` hoạt động tốt với `AsyncPipe`: emission mới làm view được đánh dấu cập nhật.
- Component **không** gọi `subscribe` chỉ để copy state sang `signal(...)` khác.
- `load()` chỉ dispatch action; reducer đổi `status='loading'`. Request HTTP thực tế cần Effect hoặc command loader được đăng ký ở phần sau.

### Lợi thế của Observable khi cần xử lý theo thời gian

Vì `vm$` là Observable, ta có thể kết hợp với những Observable khác bằng RxJS:

~~~typescript
import {
  combineLatest,
  map,
  debounceTime,
  distinctUntilChanged,
  startWith,
} from 'rxjs';

const filtered$ = combineLatest({
  products: store.select(catalogFeature.selectItems),
  query: searchControl.valueChanges.pipe(
    startWith(searchControl.value),
    map((v: string) => v.trim().toLowerCase()),
    debounceTime(250),
    distinctUntilChanged()
  ),
}).pipe(
  map(({ products, query }) =>
    products.filter((p) =>
      p.name.toLowerCase().includes(query)
    )
  )
);
~~~

Đoạn ngắn giả định `store` đã inject, `searchControl` là `FormControl<string>` nonNullable và `catalogFeature` đã import như ví dụ. Khi chỉ lọc danh sách **đã tải** ở client, không cần HTTP mới. Nếu search phải gọi server, đưa truy vấn vào action/Effect có `switchMap` và bảo vệ kết quả cũ, không biến việc đọc Store thành nhiều `subscribe` tạo request độc lập.

## 5. Đọc Signal: Store.selectSignal(selector) ở NgRx v16+

Từ NgRx v16, `Store` có `selectSignal(selector)` trả một **Angular Signal chỉ đọc**. Trong component/template, đọc bằng cách **gọi Signal như một hàm**:

~~~typescript
// catalog-signal.component.ts — chỉ với NgRx có Store.selectSignal.
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { CatalogActions } from './catalog.actions';
import { selectCatalogVm } from './catalog.selectors';

@Component({
  selector: 'app-catalog-signal',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm(); as view) {
      @if (view.isLoading) {
        <p role="status">Đang tải danh mục...</p>
      } @else if (view.status === 'error') {
        <p role="alert">{{ view.error }}</p>
      } @else if (view.isEmpty) {
        <p>Danh mục hiện chưa có sản phẩm.</p>
      } @else if (view.status === 'ready') {
        <ul>
          @for (item of view.items; track item.id) {
            <li>{{ item.name }} — {{ item.priceVnd }} VND</li>
          }
        </ul>
      } @else {
        <p>Chưa bắt đầu tải dữ liệu.</p>
      }
    }
    <button type="button" (click)="load()">Tải dữ liệu</button>
  `,
})
export class CatalogSignalComponent {
  private readonly store = inject(Store);

  readonly vm = this.store.selectSignal(selectCatalogVm);

  load(): void {
    this.store.dispatch(CatalogActions.loadRequested());
  }
}
~~~

**Điểm cần nhớ:**

- `vm` có dạng `Signal<ViewModel>`, nên template đọc `vm()`, không dùng `| async`.
- `Store.selectSignal` lấy state từ **cùng Store**, không phải tạo một Signal writable bên ngoài rồi tự cập nhật.
- `vm` không có `vm.set(...)` hoặc `vm.update(...)`. Muốn thay trạng thái, dispatch action như trước.
- Không cần `subscribe` và không cần `AsyncPipe` chỉ để đọc Signal trong template.
- Signal trong Angular được tích hợp với theo dõi dependency khi template `OnPush` đọc giá trị; khi state liên quan thay đổi, Angular có thể đánh dấu view cập nhật.

**Cảnh báo phiên bản:** `selectSignal` là method của `Store` trong `@ngrx/store` v16 trở lên. Nếu NgRx 15 không có method này, đừng import ngẫu nhiên một hàm `selectSignal` từ `@ngrx/signals` rồi mong nó hoạt động với NgRx Store. Khi cần hỗ trợ dự án cũ, đọc Observable (mục 4) là lựa chọn đơn giản, hoặc dùng `toSignal` nếu Angular version tương thích (mục 9).

## 6. So sánh trực tiếp: cùng selector, khác cú pháp đọc

| Tiêu chí | `store.select(...)` | `store.selectSignal(...)` |
|---|---|---|
| Kiểu trả về | `Observable<T>` | `Signal<T>` |
| NgRx yêu cầu | Có trong các version cũ và mới | Từ **NgRx 16** |
| Cách đọc template | `observable$ | async` | `signal()` |
| Đọc trong TypeScript | Qua emission / subscribe / operators | `signal()` trả giá trị hiện hành |
| Giá trị ngay lúc đọc | Observable không có API getter trực tiếp | Signal luôn có giá trị hiện hành |
| Cần `AsyncPipe`? | Nên dùng cho template | Không |
| Cần unsubscribe thủ công? | Không nếu dùng `AsyncPipe`; có nếu subscribe thủ công | Không có subscription component do bạn tạo cho việc đọc Signal |
| Kết hợp RxJS | `pipe(map, switchMap, debounceTime, ...)` | Nếu cần RxJS, dùng `toObservable` hoặc chọn `select` |
| Dẫn xuất | `createSelector`, RxJS `map/combineLatest` | `createSelector` hoặc Angular `computed` |
| Cập nhật Store | `store.dispatch(action)` | `store.dispatch(action)` |
| Có thể thay thế backend/Effects? | Không | Không |
| Tạo một Store khác? | Không | Không |

### Ví dụ hai field của cùng một feature

~~~typescript
import { Store } from '@ngrx/store';
import { inject } from '@angular/core';
import { catalogFeature } from './catalog.reducer';

// Trong một component NgRx v16+:
const store = inject(Store);

const items$ = store.select(catalogFeature.selectItems);
const loading$ = store.select(catalogFeature.selectStatus);

// Cùng các selector đó, nhưng đọc bằng Signals:
const items = store.selectSignal(catalogFeature.selectItems);
const status = store.selectSignal(catalogFeature.selectStatus);

// Với Signals, truy cập:
const numberOfItems = items().length;
const isLoading = status() === 'loading';
~~~

Tránh lưu `numberOfItems` và `isLoading` vào biến thường khi chúng cần **tiếp tục phản ứng** với thay đổi Store: hai hằng số trên chỉ là snapshot tính **tại thời điểm lệnh chạy**. Nếu UI cần cập nhật, dùng `computed` hoặc selector:

~~~typescript
import { computed } from '@angular/core';

const numberOfItems = computed(() => items().length);
const isLoading = computed(() => status() === 'loading');
~~~

`computed` thuần phản ứng với nguồn Signal; không dispatch action và không tạo request HTTP.

## 7. Đọc nhiều phần state bằng một selector ViewModel

Một component thường cần `items`, `status`, `error` và `selectedProduct`. Có hai hướng:

- Nhiều selector/Signal riêng, phù hợp dữ liệu độc lập.
- Một memoized `createSelector` tổng hợp **view model** có ngữ nghĩa rõ, dễ tái sử dụng cho cả Observable và Signal.

~~~typescript
// catalog.selectors.ts
import { createSelector } from '@ngrx/store';
import { catalogFeature } from './catalog.reducer';

export const selectCatalogSummary = createSelector(
  catalogFeature.selectItems,
  catalogFeature.selectStatus,
  catalogFeature.selectSelectedId,
  (items, status, selectedId) => ({
    count: items.length,
    isLoading: status === 'loading',
    selectedItem: selectedId === null
      ? null
      : items.find((item) => item.id === selectedId) ?? null,
  })
);
~~~

NgRx selector **memoize kết quả projector** theo dependency: nếu các input đã chọn không đổi, projector có thể không tính lại. Điều này giúp tránh tạo object mới không cần thiết mỗi khi Store nhận action không liên quan. Cả hai API đọc đều có thể dùng:

~~~typescript
// Trong component NgRx mới:
readonly summary = this.store.selectSignal(selectCatalogSummary);

// Trong component dùng Observable:
readonly summary$ = this.store.select(selectCatalogSummary);
~~~

Nếu `status` đổi nhưng `items` không đổi, selector có thể tính lại summary đúng theo input. Nếu một action hoàn toàn không liên quan đến ba trường này, selector có thể tái sử dụng kết quả trước đó. **Đừng mutate một object array tại chỗ trong reducer** vì memoization và phát hiện thay đổi theo identity có thể không nhận ra thay đổi như mong đợi.

### Derived state nào ở selector, derived nào ở computed?

| Derived state | Nên đặt ở đâu? | Lý do |
|---|---|---|
| Tổng số sản phẩm Store | Selector | Dùng chung nhiều consumer |
| Sản phẩm được chọn theo selectedId | Selector | Phụ thuộc state dùng chung |
| Trạng thái tải + lỗi dùng khắp feature | Selector ViewModel | Một định nghĩa cho nhiều màn hình |
| Lọc hiển thị theo ô tìm cục bộ của một component | `computed` trên `selectSignal` hoặc Observable kết hợp form stream | Không cần đẩy từng ký tự local UI lên Store |
| Giá trị chỉ dùng trong một template | `computed` đơn giản | Giữ gần consumer |
| Query server có paging/tenant | Selector cho query state; Effect/HTTP xử lý | Không làm side effect trong selector/computed |

**Quy tắc:** selector và `computed` là công cụ **đọc/tính**, không phải nơi gửi HTTP, gọi `dispatch` hay ghi ngược state.

## 8. Giao diện public và giới hạn của read-only Signal

`Store.selectSignal(selector)` trả `Signal<T>`, không phải `WritableSignal<T>`. Consumer có thể **đọc** nhưng không được gọi `set` hoặc `update` lên kết quả.

~~~typescript
import { Signal } from '@angular/core';
import { Store } from '@ngrx/store';
import { inject } from '@angular/core';
import { CatalogActions, Product } from './catalog.actions';
import { catalogFeature } from './catalog.reducer';

const store = inject(Store);

const items: Signal<readonly Product[]> =
  store.selectSignal(catalogFeature.selectItems);

// Không hợp lệ:
// items.set([]);
// items.update(() => []);
~~~

Thao tác cập nhật vẫn đi qua action/reducer:

~~~typescript
store.dispatch(
  CatalogActions.productSelected({ id: 'p1' })
);
~~~

**Đọc qua Signal không biến reducer thành component state.** Khi reducer chọn một ID mới, selector `selectSelectedProduct` và consumer `selectSignal` phản ánh ID đó theo cùng Store. Nếu bạn lại viết `selectedProduct = signal(...)` rồi effect sao chép mọi emission của Store sang nó, bạn tạo thêm một nguồn writable cạnh tranh mà thường không cần thiết.

### Read-only Signal không deep-freeze dữ liệu

`Signal<readonly Product[]>` chặn thao tác ghi thông qua API Signal và giúp TypeScript ngăn mutation hiển nhiên, nhưng không tự đóng băng sâu mọi object. Nếu lấy array rồi ép kiểu để `push` hoặc sửa `product.name` tại chỗ, bạn có thể làm sai dữ liệu Store mà reducer không phát state mới. NgRx dựa vào **cập nhật bất biến** và reference identity ở reducer/selector.

~~~typescript
// Không được làm, kể cả khi có thể ép kiểu:
const current = store.selectSignal(catalogFeature.selectItems)();

// (current as Product[]).push({
//   id: 'p2', name: 'Bị thêm từ template', priceVnd: 1
// });
//
// Không có action/reducer, state bị mutate ngoài owner.
~~~

Khi cần thêm item, dispatch action có payload thích hợp rồi để reducer tạo array mới. Với dữ liệu backend, action success chỉ nên đến từ đường xác nhận có scope/request đúng.

## 9. toSignal: cầu nối Observable → Signal khi không có Store.selectSignal

Angular cung cấp `toSignal` trong `@angular/core/rxjs-interop`. Nếu dự án dùng Angular có hỗ trợ `toSignal` nhưng phiên bản NgRx Store chưa có `selectSignal`, bạn có thể lấy Observable từ `store.select` rồi chuyển thành Signal.

~~~typescript
// catalog-bridge.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import { selectCatalogVm } from './catalog.selectors';

@Component({
  selector: 'app-catalog-bridge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm(); as view) {
      <p>Trạng thái: {{ view.status }}</p>
      <p>Sản phẩm: {{ view.items.length }}</p>
    }
  `,
})
export class CatalogBridgeComponent {
  private readonly store = inject(Store);

  // Bắt buộc biết stream phát giá trị đồng bộ trước khi dùng requireSync.
  readonly vm = toSignal(
    this.store.select(selectCatalogVm),
    { requireSync: true }
  );
}
~~~

Trong NgRx Store được khởi tạo đúng, `Store.select(selector)` thường phát **snapshot hiện hành ngay lúc subscribe**, nên `requireSync:true` có thể phù hợp với selector trực tiếp của Store. Tuy nhiên, đây là **điều kiện runtime** mà `toSignal` sẽ kiểm tra. Nếu stream đã qua `debounceTime`, `delay`, `switchMap` HTTP hoặc một nguồn không phát ngay, `requireSync:true` có thể khiến khởi tạo thất bại. Khi không chắc, dùng `initialValue` hoặc xử lý `undefined`.

~~~typescript
import { toSignal } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import { inject } from '@angular/core';
import { catalogFeature } from './catalog.reducer';

const store = inject(Store);

// Phương án cho nguồn có thể phát muộn:
const status = toSignal(
  store.select(catalogFeature.selectStatus),
  { initialValue: 'idle' as const }
);

// status() có type gồm union status từ Store,
// cộng giá trị initialValue hợp lệ.
~~~

**Chọn giá trị khởi tạo có ý nghĩa.** Một `initialValue: []` có thể làm UI tưởng “API đã trả mảng rỗng” khi thực tế feature chưa có dữ liệu; state chứa `idle/loading/ready/error` rõ ràng đáng tin hơn. Nếu dùng `toSignal(observable)` mà không có initialValue/requireSync, kết quả thường có dạng `Signal<T | undefined>` trước emission đầu tiên.

### toSignal tạo subscription ngay

`toSignal` không phải một công thức `computed` miễn phí. Nó **subscribe vào Observable ngay khi được gọi**, có thể tạo side effect nếu Observable nguồn có tính cold HTTP. Với `Store.select`, subscription quan sát Store; không có HTTP mới chỉ vì đọc selector. Nhưng nếu Observable còn `switchMap(http.get(...))` thì mỗi lần gọi `toSignal` mới có thể thêm subscription/request.

**Không viết trong getter:**

~~~typescript
// PHẢN VÍ DỤ:
get productSignal() {
  return toSignal(this.store.select(catalogFeature.selectItems));
}
// Mỗi lần getter được đọc có thể tạo subscription mới,
// đồng thời toSignal cần injection context hợp lệ.
~~~

**Đúng:** khởi tạo một lần trong field initializer hoặc constructor thuộc injection context và tái sử dụng Signal. Mặc định `toSignal` dọn subscription khi owner injection context bị hủy; có thể truyền `injector` khi gọi ngoài context phù hợp. `manualCleanup` chỉ nên dùng khi thật sự muốn subscription sống tới lúc Observable complete và đã hiểu vòng đời.

### So sánh selectSignal và toSignal(store.select)

| Khía cạnh | `store.selectSignal(selector)` | `toSignal(store.select(selector))` |
|---|---|---|
| Điều kiện | NgRx có method, từ v16 | Angular có RxJS interop và Store.select |
| Nguồn | Trực tiếp từ NgRx Store | Observable selector từ NgRx Store |
| Cách cập nhật | Selector phản ánh state Store qua cơ chế Signal NgRx | RxJS emission cập nhật Signal cầu nối |
| Subscription do code component tạo | Không cần tạo `toSignal` subscription | `toSignal` subscribe và quản lý teardown |
| Giá trị ban đầu | State hiện hành từ Store | `undefined`, `initialValue` hoặc `requireSync` theo nguồn |
| Khi nên ưu tiên | NgRx hỗ trợ; chỉ cần đọc Signals | Tương thích API cũ hoặc đã có pipeline RxJS |

**Không gọi cả hai API cho cùng selector chỉ để “đảm bảo cập nhật”**. Chọn một giao diện cho mỗi consumer hoặc chia sẻ một read-only abstraction của feature.

## 10. Giá trị hiện hành và thời gian: Signal không thay RxJS stream

Một `Signal<T>` luôn cho phép đọc **giá trị hiện hành** bằng `signal()`. Observable mô tả **luồng emission theo thời gian**, có thể dùng toán tử chuyển đổi, đệm, lấy mẫu, debounce và cancellation.

Ví dụ use case:

| Nhu cầu | Cách tiếp cận tự nhiên |
|---|---|
| Template hiển thị số lượng hiện tại | `store.selectSignal(selectCount)()` |
| Template legacy dùng `AsyncPipe` | `store.select(selectCount) | async` |
| Kết hợp Store với `FormControl.valueChanges` | Observable + `combineLatest`, `debounceTime` |
| Hiển thị một view model từ nhiều Signal | `computed` + `selectSignal` |
| Dispatch action khi người dùng click | Event handler gọi `store.dispatch` |
| Gọi HTTP khi `LoadRequested` xuất hiện | NgRx Effect / RxJS flattening policy |
| Xử lý mỗi action theo đúng thứ tự | `Actions`/Effect/command stream, không dùng Signal làm event log |
| Biết snapshot hiện hành trong một method | `selectSignal(selector)()` hoặc lấy state ở boundary phù hợp |

### Không nhầm một value được đọc với subscription vào toàn bộ lịch sử

~~~typescript
// Đặt trong component có store:
readonly selectedId = this.store.selectSignal(
  catalogFeature.selectSelectedId
);

saveSelection(): void {
  const idAtClick = this.selectedId();

  if (idAtClick !== null) {
    this.store.dispatch(
      CatalogActions.productSelected({ id: idAtClick })
    );
  }
}
~~~

`idAtClick` là snapshot tại thời điểm click. Nếu state thay đổi sau đó, biến thường không tự cập nhật; điều này **đúng** nếu cần chụp command theo thời điểm tương tác. Khi muốn UI luôn phản ứng, dùng Signal/Observable trực tiếp.

Trong thực tế `saveSelection` phải phát command có ý nghĩa hơn là lại dispatch cùng ID; đoạn ngắn chỉ minh họa **snapshot vs reactive state**. Không tự đọc Signal nhiều lần bên trong một mutation callback kéo dài rồi vô tình dùng ID đã thay đổi; chụp identity ngay lúc bắt đầu command và đối chiếu khi response trả về.

## 11. Selector memoization, identity và equality

NgRx `createSelector` ghi nhớ kết quả projector theo input selector. Đây là cơ chế giúp cả Observable và Signal tránh tính toán lại không cần thiết khi state không liên quan thay đổi.

~~~typescript
import { createSelector } from '@ngrx/store';
import { catalogFeature } from './catalog.reducer';

// Derived dùng chung.
export const selectPriceSum = createSelector(
  catalogFeature.selectItems,
  (items) => items.reduce(
    (total, item) => total + item.priceVnd,
    0
  )
);
~~~

Giả sử có một action đổi `selectedId` mà `items` giữ cùng reference bất biến. Projector `selectPriceSum` không cần chạy lại vì input của nó không đổi. Nếu reducer mutate `items` tại chỗ thay vì tạo array mới, cache có thể **không nhận ra thay đổi**, khiến cả hai cơ chế đọc trông như “không cập nhật”.

### Hai tầng cần phân biệt

1. **Selector memoization:** tối ưu tính toán theo input; `createSelector` là API chung cho cả Observable/Signal.
2. **Equality ở đầu ra:** xác định khi nào hai giá trị được coi như không đổi để hạn chế phát emission/cập nhật graph. `Store.select` có cơ chế bỏ qua giá trị liên tiếp không đổi theo ngữ nghĩa chọn state; `Store.selectSignal` sử dụng Angular Signals và tùy chọn equality theo phiên bản hỗ trợ.

Không nên tạo một projector trả object mới liên tục dù input thực sự không đổi. Nếu chỉ cần `count`, chọn đúng field/selector; nếu cần object ViewModel, `createSelector` với dependencies cụ thể thường phù hợp hơn một hàm map ngẫu nhiên tạo object mới trong nhiều component.

### Equality tùy biến không thay thế immutable reducer

Khi dữ liệu lớn, có thể cân nhắc comparator tùy biến ở nơi API hỗ trợ. Nhưng **so sánh sai** (ví dụ chỉ so `items.length`) sẽ che mất thay đổi giá hoặc tên khi số item giữ nguyên.

~~~typescript
// PHẢN VÍ DỤ về điều kiện equality:
const sameIfCountMatches = (
  a: readonly Product[],
  b: readonly Product[]
) => a.length === b.length;

// Nếu cùng 10 sản phẩm nhưng tên/giá đổi, comparator trả true!
// UI có thể không thấy dữ liệu mới.
~~~

Ưu tiên đầu tiên là **reducer bất biến + selector đúng dependency**. Chỉ thêm custom equality khi có đo lường cụ thể và hiểu toàn bộ trường phải ảnh hưởng kết quả. Với một số version NgRx, `selectSignal` nhận tùy chọn `equal`; nên đối chiếu kiểu `SelectSignalOptions` trong bản cài trước khi copy công thức cho equality.

## 12. RxJS kết hợp Store state và local UI input

Trong một màn hình tìm kiếm, **Store** có danh sách sản phẩm đã được xác nhận; **FormControl** giữ từ khóa người dùng đang gõ. Hai nguồn này khác nhau về owner nhưng có thể kết hợp để tạo read model.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import {
  ReactiveFormsModule,
  FormControl,
} from '@angular/forms';
import { Store } from '@ngrx/store';
import {
  combineLatest,
  debounceTime,
  distinctUntilChanged,
  map,
  startWith,
} from 'rxjs';
import { catalogFeature } from './catalog.reducer';

@Component({
  selector: 'app-product-filter',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="filter">Lọc sản phẩm đã tải</label>
    <input id="filter" [formControl]="query" />

    @if (filtered$ | async; as items) {
      <p>Có {{ items.length }} sản phẩm khớp.</p>

      <ul>
        @for (item of items; track item.id) {
          <li>{{ item.name }}</li>
        }
      </ul>
    }
  `,
})
export class ProductFilterComponent {
  private readonly store = inject(Store);

  readonly query = new FormControl('', {
    nonNullable: true,
  });

  readonly filtered$ = combineLatest({
    items: this.store.select(catalogFeature.selectItems),
    q: this.query.valueChanges.pipe(
      startWith(this.query.value),
      map((text) => text.trim().toLowerCase()),
      debounceTime(200),
      distinctUntilChanged()
    ),
  }).pipe(
    map(({ items, q }) =>
      items.filter((item) =>
        item.name.toLowerCase().includes(q)
      )
    )
  );
}
~~~

**Lưu ý:** ví dụ lọc **dữ liệu đã tải**, không tạo GET cho mỗi ký tự. Nếu server phân trang, `filtered$.length` chỉ đại diện số item trên trang đã nhận, không phải tổng số sản phẩm toàn bộ backend.

### Có thể dùng Signals cho cùng nhu cầu

Ở NgRx có `Store.selectSignal`:

~~~typescript
import { computed, signal } from '@angular/core';
import { Store } from '@ngrx/store';
import { inject } from '@angular/core';
import { catalogFeature } from './catalog.reducer';

// Một component sử dụng input Signal làm owner cục bộ:
const store = inject(Store);

const items = store.selectSignal(catalogFeature.selectItems);
const query = signal('');

const filtered = computed(() => {
  const q = query().trim().toLowerCase();

  return items().filter((item) =>
    item.name.toLowerCase().includes(q)
  );
});

// (input)="query.set(($event.target as HTMLInputElement).value)"
// trong class method hoặc template có event handler thích hợp.
~~~

Mã Signals này **không debounce** vì nó chỉ lọc array đã nằm trong bộ nhớ. Nếu danh sách rất lớn, có thể dùng memoized selector, worker, virtualization hoặc debounce/lấy mẫu theo yêu cầu UX; không mặc định cần RxJS chỉ vì có một `input`.

### Chọn đường đi theo owner

- Store chứa **dữ liệu đã được tải/chia sẻ**.
- FormControl hoặc Signal local chứa **input/bộ lọc UI**.
- Observable `combineLatest` hoặc Signal `computed` tạo view model.
- HTTP/Effects chỉ chạy nếu yêu cầu sản phẩm cần **search trên server**, không chạy khi chỉ lọc local state.

Tránh đưa cả `FormControl.valueChanges` và một writable Signal vào Store rồi lại có effect đồng bộ ngược form, vì sẽ hình thành hai owner cạnh tranh.

## 13. Khi nào chuyển Signal → Observable bằng toObservable?

Giả sử component đang dùng `selectSignal` cho state và có một workflow RxJS cần kết hợp trạng thái với event stream. Angular cung cấp `toObservable(signal)`:

~~~typescript
import { inject, signal } from '@angular/core';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import {
  debounceTime,
  distinctUntilChanged,
  switchMap,
} from 'rxjs';
import { catalogFeature } from './catalog.reducer';

const store = inject(Store);

// Đây chỉ là ví dụ bridge. Nếu nguồn cuối cùng là Store,
// có thể lấy trực tiếp store.select(...) thay vì vòng qua Signal.
const selectedId = store.selectSignal(
  catalogFeature.selectSelectedId
);

const selectedId$ = toObservable(selectedId);

// Nếu đã có selectedId$ là Observable:
// selectedId$.pipe(
//   distinctUntilChanged(),
//   switchMap((id) => id === null ? of(null) : api.fetchDetail(id))
// );
~~~

**Đặc biệt quan trọng:** `toObservable` không phải *event log* ghi lại mọi `signal.set`. Cơ chế ổn định hóa Signals có thể **gộp nhiều cập nhật đồng bộ** và chỉ phát giá trị cuối trong một chu kỳ. Điều này thường đúng cho **state hiện hành**, nhưng không phù hợp nếu nghiệp vụ phải lưu mọi command độc lập.

Nếu mục tiêu là đọc từ NgRx Store theo luồng RxJS, **đơn giản hơn là `store.select(selector)`**; không cần `selectSignal → toObservable` chỉ để quay về Observable. Nếu mục tiêu là có Signal trên template, **`store.selectSignal`** thường không cần `toSignal` nữa.

### Một phản ví dụ vòng bridge

~~~text
Store.select(selector)
      |
      v
toSignal(...)
      |
      v
toObservable(...)
      |
      v
toSignal(...)
      |
      v
Template

Ba tầng bridge đều có thể hiểu được,
nhưng thường là dư thừa và khó trace hơn một API đọc đúng nhu cầu.
~~~

Hãy dùng mỗi bridge khi dữ liệu **thật sự đổi môi trường xử lý**, không vì muốn “phản ứng mạnh hơn”.

## 14. Vòng đời đọc state: AsyncPipe, toSignal và selectSignal

Phân biệt rõ trách nhiệm teardown:

| Cách đọc | Tài nguyên đang được quản lý | Vòng đời phổ biến |
|---|---|---|
| `store.select(selector) | async` | Subscription của `AsyncPipe` | Khi view/pipe bị hủy hoặc Observable binding đổi |
| `store.select(selector).subscribe(...)` | Subscription thủ công | Tự `unsubscribe` hoặc `takeUntilDestroyed` |
| `toSignal(store.select(selector))` | Subscription do `toSignal` tạo | Mặc định theo injection context/`DestroyRef` |
| `store.selectSignal(selector)` | Signal trỏ vào Store state qua API NgRx | Không tạo `Subscription` để component tự hủy |
| NgRx `Store` root | Global state container | Vòng đời đăng ký Store ở ứng dụng, không biến mất khi component hủy |

Khi một component gọi `AsyncPipe` hoặc `toSignal`, điều đang được dọn là **subscription đọc stream**, **không phải Store root**. Khi consumer cuối rời màn hình, state của Store có thể vẫn còn và được component khác đọc. Nếu dữ liệu cần reset khi logout, phải có action/reset policy riêng; teardown subscription không tự xóa thông tin người dùng khỏi state.

### Khi cần subscribe thủ công

~~~typescript
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';

const destroyRef = inject(DestroyRef);
const store = inject(Store);

store.select(catalogFeature.selectSelectedId).pipe(
  takeUntilDestroyed(destroyRef)
).subscribe((id) => {
  // Ví dụ: đồng bộ với một thư viện widget bên ngoài Angular.
  thirdPartyWidget.setSelection(id);
});
~~~

Mã giả định `thirdPartyWidget` thuộc thư viện bên ngoài và `catalogFeature` được import. `takeUntilDestroyed` hợp lý vì cần consumer imperative. Nếu chỉ hiển thị `id` trong template, dùng `AsyncPipe` hoặc `selectSignal` ngắn và ít side effect hơn.

**Không lạm dụng subscribe để dispatch ngược Store:** một subscription đọc `selectedId` rồi dispatch `ProductSelected` với cùng ID mỗi lần emission có thể tạo vòng phản hồi. Nếu cần derived state, selector; nếu cần side effect thực tế, định nghĩa boundary/idempotency rõ.

## 15. Làm rõ ba API có tên gần giống: Store, ComponentStore và SignalStore

Trong hệ sinh thái NgRx, ba loại quản lý state thường bị gộp nhầm:

| Loại | Package | API đọc liên quan | Mục đích phổ biến |
|---|---|---|---|
| Global NgRx Store | `@ngrx/store` | `store.select(...)` và `store.selectSignal(...)` từ v16 | State chia sẻ, actions/reducers/selectors |
| NgRx ComponentStore | `@ngrx/component-store` | `componentStore.select(...)` và `componentStore.selectSignal(...)` ở bản hỗ trợ | Local/component-scoped state với updater/effect riêng |
| NgRx SignalStore | `@ngrx/signals` | Các state/computed signals trên instance SignalStore | Quản lý state theo Signals với `withState/withComputed/withMethods` |

**Không dùng một API của package này thay cho package kia theo tên gọi.** Ví dụ SignalStore là một mô hình quản lý state của `@ngrx/signals`, không phải tên mới của `Store.selectSignal`.

### Ví dụ SignalStore để phân biệt cú pháp

~~~typescript
import { computed, inject } from '@angular/core';
import {
  signalStore,
  withComputed,
  withMethods,
  withState,
  patchState,
} from '@ngrx/signals';

interface LocalFilterState {
  readonly query: string;
  readonly onlyAvailable: boolean;
}

export const LocalFilterStore = signalStore(
  withState<LocalFilterState>({
    query: '',
    onlyAvailable: false,
  }),
  withComputed(({ query, onlyAvailable }) => ({
    isActive: computed(() =>
      query().length > 0 || onlyAvailable()
    ),
  })),
  withMethods((state) => ({
    setQuery(query: string): void {
      patchState(state, { query });
    },
    setOnlyAvailable(value: boolean): void {
      patchState(state, { onlyAvailable: value });
    },
  }))
);

// Trong component có providers: [LocalFilterStore]:
// readonly filter = inject(LocalFilterStore);
// template: filter.query(), filter.isActive()
~~~

Đây là **state cục bộ riêng** dùng SignalStore. Nó không đọc feature `catalog` trong global NgRx Store trừ khi code chủ động inject Store hoặc bridge. Ngược lại, `Store.selectSignal(catalogFeature.selectItems)` đọc trực tiếp global Store; không cần tạo SignalStore chỉ để lấy một selector.

### Chọn công cụ theo phạm vi state, không theo trào lưu

- Popup, tab, form draft ngắn: local Signal/FormControl hoặc component-scoped owner.
- State chia sẻ qua nhiều route, cần action/reducer/DevTools: NgRx Store.
- Component state có nhiều method/derived riêng: ComponentStore hoặc SignalStore có thể hợp lý.
- API async phức tạp: RxJS/Effects xử lý luồng; Signals là cách đọc state hiện hành.

**NgRx Store v16+ vẫn là RxJS-powered Store** dù có API Signal. Việc dùng `selectSignal` không có nghĩa mọi Effect phải được đổi sang Signal.

## 16. HTTP, loading/error và kết quả trả muộn: cách đọc không quyết định tính đúng

Một tính năng có thể dùng `selectSignal` để hiển thị danh sách nhưng vẫn dùng RxJS `switchMap` trong Effect để tải dữ liệu. Điều đó không mâu thuẫn. **Store giữ trạng thái; Effect quản lý công việc; component chọn API đọc phù hợp.**

### 16.1. Thêm Effect đọc danh mục

Giả sử API `GET /api/catalog` trả `Product[]`. Với action/reducer ở mục 3, Effect có thể viết:

~~~typescript
// catalog.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  exhaustMap,
  map,
  of,
} from 'rxjs';
import { CatalogActions, Product } from './catalog.actions';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogActions.loadRequested),
      exhaustMap(() =>
        this.http.get<Product[]>('/api/catalog').pipe(
          map((items) =>
            CatalogActions.loadSucceeded({ items })
          ),
          catchError(() =>
            of(CatalogActions.loadFailed({
              message: 'Không tải được danh mục.',
            }))
          )
        )
      )
    )
  );
}
~~~

Ở đây dùng `exhaustMap` để **bỏ các yêu cầu tải lặp** khi một GET đang pending; phù hợp nút “Tải” không cần hủy request cũ. Với autocomplete/search mà query mới phải thay query cũ, dùng `switchMap` theo query identity (kèm guard scope/request) thường hợp lý hơn. **Không chọn `switchMap` cho mọi tác vụ chỉ vì UI dùng Signals.**

Cấu hình root cho ứng dụng ví dụ:

~~~typescript
// app.config.ts — bản có HTTP + Effects.
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  provideState,
  provideStore,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { catalogFeature } from './catalog.reducer';
import { CatalogEffects } from './catalog.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(catalogFeature),
    provideEffects(CatalogEffects),
  ],
};
~~~

Ví dụ này là cấu hình thay thế cho `app.config.ts` ở mục 3, **không phải yêu cầu thêm `provideStore` lần hai**. Trong dự án lớn, Effects và feature có thể đăng ký ở route/feature scope tương ứng, miễn dependency injection và reducer được cấu hình đúng.

### 16.2. Cùng một trạng thái lỗi ở hai kiểu đọc

~~~typescript
// Observable consumer:
readonly vm$ = this.store.select(selectCatalogVm);

// Signal consumer:
readonly vm = this.store.selectSignal(selectCatalogVm);
~~~

Nếu Effect dispatch `loadFailed({message})`, reducer chuyển `status='error'` và lưu `error`; cả hai consumer đọc cùng `selectCatalogVm` sẽ cho kết quả nhất quán. **Không cần chủ động throw error trong Observable selector** để thể hiện lỗi API. Lỗi HTTP đã được chuyển thành **action và state nghiệp vụ** trong Effect. Nếu để HTTP error không được catch, Effect có thể gặp vấn đề luồng và UI không có state lỗi để hiển thị.

### 16.3. Tính mới nhất của response không được bảo đảm chỉ bằng selectSignal

Giả sử một danh sách thay đổi theo `projectId`:

~~~text
t=0   chọn Alpha, GET Alpha bắt đầu
t=50  chọn Beta, GET Beta bắt đầu
t=130 GET Beta trả, Store hiển thị Beta
t=200 GET Alpha trả muộn
~~~

Nếu không có chính sách cancellation/identity, reducer có thể nhận action success Alpha rồi ghi đè kết quả Beta. Dù component đọc bằng `store.selectSignal` hay `AsyncPipe`, **cả hai đều có thể thấy state sai** vì nguồn đã bị ghi sai.

Nên có ít nhất một trong các chính sách phù hợp:

1. `switchMap` khi query mới phát đến Effect để unsubscribe HTTP cũ.
2. Action success có `requestId`, `projectId`, `sessionEpoch` và reducer **từ chối** kết quả không khớp lượt hiện hành.
3. Key/cache riêng theo project/user/tenant, và component chọn scope đúng.
4. Reset dữ liệu riêng tư khi logout, không chỉ unsubscribe consumer.

Nếu backend đã nhận request Alpha, unsubscribe không tự hủy xử lý phía server. Với thao tác ghi (POST/PATCH), càng không được coi cancellation client là rollback nghiệp vụ.

### 16.4. Ví dụ reducer có requestId guard

Đây là một **mẫu độc lập** với feature `catalog` ban đầu, dùng để minh họa cách chống late success khi hai GET cùng identity:

~~~typescript
interface ScopedItemsState {
  readonly requestId: string | null;
  readonly projectId: string | null;
  readonly ids: readonly string[];
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
}

interface RequestStarted {
  readonly projectId: string;
  readonly requestId: string;
}

interface RequestSucceeded extends RequestStarted {
  readonly ids: readonly string[];
}

function requestStarted(
  state: ScopedItemsState,
  action: RequestStarted,
): ScopedItemsState {
  return {
    ...state,
    projectId: action.projectId,
    requestId: action.requestId,
    ids: [],
    status: 'loading',
  };
}

function requestSucceeded(
  state: ScopedItemsState,
  action: RequestSucceeded,
): ScopedItemsState {
  if (
    state.projectId !== action.projectId
    || state.requestId !== action.requestId
  ) {
    return state; // Callback cũ không có quyền commit.
  }

  return {
    ...state,
    ids: action.ids,
    status: 'ready',
  };
}
~~~

Trong một feature NgRx thật, các hàm chuyển trạng thái này có thể được đặt bên trong `on(...)` của `createReducer`. Cần tạo `requestId` ở nơi phát request, chuyển theo action request/success, và kiểm tra scope user/tenant khi dữ liệu riêng tư phụ thuộc phiên. Mục tiêu ở đây là khẳng định **tính đúng nằm ở luồng action/reducer**, không ở công cụ đọc Store.

## 17. Nâng cấp dự án theo phiên bản: chiến lược chuyển dần

Khi dự án NgRx cũ muốn dùng Signals, đừng bắt đầu bằng việc thay tất cả `products$` thành `products` trong một commit lớn. Nên tách hai loại thay đổi:

- **Nâng thư viện:** đảm bảo Angular, NgRx, RxJS, TypeScript và các peer dependencies hỗ trợ phiên bản mục tiêu.
- **Đổi giao diện đọc:** chỉ thay ở component chọn Signal, giữ selector/action/reducer đúng.

### Lộ trình đề xuất

1. **Xác minh version đã cài:** nếu `@ngrx/store` cũ hơn 16, không dùng `Store.selectSignal`. Nếu Angular không hỗ trợ Signals, ưu tiên `Store.select + AsyncPipe` cho tới khi có kế hoạch nâng Angular.
2. **Giữ selector chung:** tạo `selectCatalogVm` rõ ràng, loại bỏ logic lọc trùng trong nhiều component trước khi đổi cú pháp tiêu thụ.
3. **Chọn một component ít rủi ro:** đổi `readonly vm$ = store.select(selectVm)` thành `readonly vm = store.selectSignal(selectVm)` và đổi template từ `vm$ | async` sang `vm()`.
4. **Không sửa reducer/Effects chỉ vì đổi cách đọc:** action và state transition phải giữ behavior cũ; refactor async là quyết định riêng.
5. **Kiểm tra SSR/OnPush/change detection:** view đọc Signal trong template phải cập nhật đúng khi action phát, kể cả khi dữ liệu rỗng/lỗi.
6. **Kiểm tra test và subscriptions:** các test cũ dùng Observable emission có thể tiếp tục; test mới có thể assert trực tiếp `signal()` sau dispatch.
7. **Không nhân bridge:** nếu đã chọn `selectSignal`, đừng giữ thêm một `toSignal(store.select(...))` cùng selector chỉ vì copy code.
8. **Chuyển dần và đo:** so hiệu năng render, số subscription và độ phức tạp; không coi Signal là “luôn nhanh hơn” trong mọi trường hợp.

### Diff tư duy khi đổi component

~~~typescript
// TRƯỚC (phù hợp với NgRx Store cũ/mới):
readonly vm$ = this.store.select(selectCatalogVm);

// Template:
// @if (vm$ | async; as view) { ... }

// SAU (chỉ khi NgRx Store có selectSignal):
readonly vm = this.store.selectSignal(selectCatalogVm);

// Template:
// @if (vm(); as view) { ... }
~~~

**Không chuyển nhầm:**

~~~typescript
// Sai nếu vm đã là Signal:
// readonly copied = toSignal(this.vm);

// Sai nếu vm$ vẫn là Observable:
// <p>{{ vm$().status }}</p>

// Sai nếu thư viện chưa hỗ trợ selectSignal:
// this.store.selectSignal(selectCatalogVm);
~~~

### Nếu codebase dùng Angular NgModule thay standalone

Không cần chuyển toàn bộ ứng dụng sang standalone để đọc `store.selectSignal`. Component trong NgModule có thể inject Store và đọc Signal nếu các phiên bản Angular/NgRx hỗ trợ; phần cấu hình Store root/feature có thể vẫn dùng `StoreModule.forRoot/forFeature`. `AsyncPipe` cần khả dụng trong module cho phương án Observable, còn phương án Signal đọc trực tiếp không cần pipe này chỉ để đọc Signal.

### Rủi ro tương thích cần tránh

- Không chỉ đổi `@ngrx/store` mà quên phiên bản `@ngrx/effects`, `@ngrx/entity` hoặc các package NgRx khác đang dùng.
- Không dùng `as any` để ẩn compile error về method thiếu.
- Không gán `WritableSignal` cho selector read-only rồi để consumer gọi `set`.
- Không bật `requireSync:true` trên Observable có timer/network.
- Không nâng package chỉ vì một màn hình muốn dùng `vm()` khi toàn bộ dự án còn phụ thuộc API cũ chưa tương thích.

## 18. Kiểm thử: Observable và Signal đọc cùng reducer

Các test tốt nên chứng minh hai giao diện đọc **cùng transition**, không chỉ “compile được”. Để tránh mock không phản ánh NgRx Store thật, ví dụ đầu dùng **Store thật trong TestBed** với feature tối thiểu đã xây ở mục 3.

### 18.1. TestBed với provideStore và feature reducer

~~~typescript
import { TestBed } from '@angular/core/testing';
import {
  provideState,
  provideStore,
  Store,
} from '@ngrx/store';
import {
  CatalogActions,
} from './catalog.actions';
import { catalogFeature } from './catalog.reducer';
import {
  selectCatalogVm,
  selectSelectedProduct,
} from './catalog.selectors';

describe('NgRx Store readers', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(catalogFeature),
      ],
    });
  });

  // Các it(...) bên dưới đặt trong describe này.
});
~~~

### 18.2. Cả Observable và Signal thấy cùng items

~~~typescript
it('đọc cùng dữ liệu qua Observable và Signal', () => {
  const store = TestBed.inject(Store);
  const seen: number[] = [];

  const items$ = store.select(catalogFeature.selectItems);
  const items = store.selectSignal(catalogFeature.selectItems);

  const subscription = items$.subscribe((value) => {
    seen.push(value.length);
  });

  expect(items()).toEqual([]);
  expect(seen).toEqual([0]);

  store.dispatch(CatalogActions.loadRequested());

  store.dispatch(CatalogActions.loadSucceeded({
    items: [
      { id: 'p1', name: 'Sổ tay', priceVnd: 45000 },
      { id: 'p2', name: 'Bút', priceVnd: 12000 },
    ],
  }));

  expect(items().map((item) => item.id)).toEqual([
    'p1',
    'p2',
  ]);
  expect(seen[seen.length - 1]).toBe(2);

  subscription.unsubscribe();
});
~~~

Dạng test này dùng API `selectSignal` nên chỉ chạy khi `@ngrx/store` có hỗ trợ (từ v16). Với NgRx cũ, test chỉ nhánh Observable; không giả vờ rằng method tồn tại. Trong ứng dụng có scheduling test đặc thù, có thể cần flush/detection tương ứng; logic cần bảo đảm là **cùng reducer, cùng selector, cùng dữ liệu**.

### 18.3. Đọc trạng thái lỗi từ cùng selector ViewModel

~~~typescript
it('cùng đọc status/error từ selector VM', () => {
  const store = TestBed.inject(Store);

  const vm = store.selectSignal(selectCatalogVm);
  const snapshots: Array<{
    status: string;
    error: string | null;
  }> = [];

  const sub = store.select(selectCatalogVm).subscribe((value) => {
    snapshots.push({
      status: value.status,
      error: value.error,
    });
  });

  store.dispatch(CatalogActions.loadRequested());
  expect(vm().status).toBe('loading');

  store.dispatch(CatalogActions.loadFailed({
    message: 'Mất kết nối',
  }));

  expect(vm().status).toBe('error');
  expect(vm().error).toBe('Mất kết nối');
  expect(snapshots[snapshots.length - 1]).toEqual({
    status: 'error',
    error: 'Mất kết nối',
  });

  sub.unsubscribe();
});
~~~

`selectCatalogVm` được import từ `catalog.selectors.ts`, `CatalogActions` từ action file ở phần setup. `error` là state bình thường được reducer sinh ra, không phải exception phát ra từ Observable selector.

### 18.4. Test derived selector không cần writable duplicate

~~~typescript
it('selected product được suy ra từ Store', () => {
  const store = TestBed.inject(Store);
  const selected = store.selectSignal(selectSelectedProduct);

  store.dispatch(CatalogActions.loadSucceeded({
    items: [
      { id: 'p1', name: 'Sổ tay', priceVnd: 45000 },
      { id: 'p2', name: 'Bút', priceVnd: 12000 },
    ],
  }));

  expect(selected()).toBeNull();

  store.dispatch(CatalogActions.productSelected({ id: 'p2' }));

  expect(selected()?.name).toBe('Bút');
});
~~~

Test không tạo `selectedProductSignal.set`. Nó chứng minh selector kết hợp `items` và `selectedId` giữ đúng ý nghĩa dữ liệu dẫn xuất.

### 18.5. Test component Angular với hai template

Khi thực sự kiểm tra render, có thể tạo `CatalogObservableComponent` và `CatalogSignalComponent` ở hai test fixture khác nhau. Sau `fixture.detectChanges()`, dispatch `LoadSucceeded` rồi chạy change detection/`whenStable()` theo chế độ test; cả hai template cần hiển thị cùng tên sản phẩm.

| Điều kiện | Observable + AsyncPipe | Signal + selectSignal |
|---|---|---|
| Store `idle` | Hiện thông báo chưa tải | Hiện thông báo chưa tải |
| `Load Requested` | Loading | Loading |
| `Load Succeeded` với `[]` | Empty | Empty |
| `Load Succeeded` có sản phẩm | Danh sách mới | Danh sách mới |
| `Load Failed` | Message lỗi | Message lỗi |
| Component bị hủy | AsyncPipe dọn subscription | Không có subscription component do `selectSignal` tạo |
| Đổi selectedId | Selector derived cập nhật | Selector derived cập nhật |

**Không test “Signal tốt hơn vì ít request” khi cả hai chỉ đọc Store:** request được tạo bởi Effects/HTTP, không phải bởi cú pháp selector trong template. Muốn chứng minh một request bị cancel do search mới, phải test Effect hoặc HTTP pipeline riêng.

### 18.6. Với phiên bản cũ: test Observable mà không gọi selectSignal

~~~typescript
it('Observable còn dùng được trên nhánh API cũ', () => {
  const store = TestBed.inject(Store);
  const seen: number[] = [];

  const sub = store.select(catalogFeature.selectItems)
    .subscribe((items) => seen.push(items.length));

  store.dispatch(CatalogActions.loadSucceeded({
    items: [{ id: 'a', name: 'A', priceVnd: 10000 }],
  }));

  expect(seen[seen.length - 1]).toBe(1);
  sub.unsubscribe();
});
~~~

Mẫu test trên dùng cấu trúc feature mới trong phần setup; nếu dự án NgRx rất cũ không có `createFeature` hay `provideState` cùng chữ ký, cần dùng action/reducer/module setup mà **version đang cài hỗ trợ**. Điều bất biến vẫn là `Store.select(selector)` trả Observable để consumer nhận emission state.

## 19. Lỗi thường gặp khi đọc NgRx Store bằng Observable hoặc Signal

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| TypeScript báo `Store.selectSignal` không tồn tại | `@ngrx/store` dưới v16 hoặc dependency không đúng | Dùng `Store.select`; đối chiếu phiên bản cài trước khi nâng |
| Template viết `products()` nhưng IDE báo không callable | `products` là Observable, không phải Signal | Dùng `products$ | async` hoặc chọn `selectSignal` |
| Template viết `products | async` nhưng không có emissions | `products` là Signal, `AsyncPipe` cần Observable/Promise | Đọc `products()` trực tiếp |
| `toSignal` trả `undefined` khi component vừa tạo | Nguồn Observable chưa phát và thiếu initialValue | Chọn `initialValue` có nghĩa hoặc kiểm tra `undefined` |
| `toSignal(..., {requireSync:true})` throw | Observable không phát đồng bộ khi subscribe | Bỏ `requireSync`; dùng initialValue hoặc xử lý trạng thái loading |
| Một màn hình đọc Store bị render nhiều lần | Projector tạo object mới/inputs thay đổi quá rộng | Memoized selectors, chia dependency đúng, kiểm tra reducer |
| State Store thay mà selector không đổi | Mutate array/object cũ tại chỗ; selector memoization không thấy identity mới | Reducer bất biến, tạo reference mới khi dữ liệu đổi |
| Signal lúc đầu đúng nhưng không thay theo action | Feature reducer không đăng ký hoặc action/reducer sai | Kiểm tra `provideState`/`StoreModule.forFeature` và tên feature |
| Hai component render khác nhau | Mỗi component tự giữ writable copy từ Store hoặc selector khác nhau | Một selector/view model chung, không copy sang writable vô cớ |
| NgRx Effect không chạy | Chưa `provideEffects` hoặc action type không khớp | Đăng ký Effect và kiểm tra `ofType` |
| HTTP lỗi làm UI không có message | Effect không biến lỗi thành `LoadFailed` action | `catchError` ở inner HTTP và reducer error state |
| GET Alpha ghi đè Beta | Không cancel hoặc guard scope/request identity | `switchMap` cho GET mới nhất và reducer guard |
| Logout nhưng root Store còn dữ liệu user trước | Tưởng unsubscribe consumer là xóa Store | Dispatch reset state theo phiên/cache invalidation |
| Hai subscription tạo xử lý lặp | Nhiều `toSignal`/`AsyncPipe` vào cold pipeline custom | Chỉ tạo một consumer hoặc chia sẻ stream đúng scope |
| `computed` dispatch action rồi gây loop | Derived state mang side effect | Selector/computed thuần; command/event handler làm writer |
| Người dùng gõ input rồi Store cập nhật liên tục | Đưa local UI state lên global Store không cần thiết | FormControl/Signal local, chỉ dispatch intent có nghĩa |
| Tên `selectSignal` của ComponentStore bị nhầm | Import/chữ ký từ `@ngrx/component-store` | Kiểm tra package, owner và signatures |
| SignalStore không thể dùng selector NgRx trực tiếp | Nó là model state khác | Inject NgRx Store riêng hoặc định nghĩa adapter có chủ đích |
| Cùng API bị gọi hai lần dù chỉ đọc selector | Logic HTTP đặt nhầm trong Observable được subscribe hai lần | Tách I/O vào Effect/service owner; đọc Store chỉ phát state |
| Test đọc Signal không cập nhật DOM | Fixture chưa detect/settle, OnPush lifecycle khác setup | Dùng `fixture.detectChanges`/`whenStable` đúng test environment |
| Khác hành vi sau khi nâng phiên bản | Chỉ nâng một package NgRx hoặc phá peer dependency | Kiểm tra tương thích Angular/NgRx/RxJS, chạy migration và test |

### Chẩn đoán từng bước

Khi UI không phản ánh reducer:

1. Kiểm tra action thực tế đã được dispatch hay chưa (NgRx DevTools/log dev có lọc PII).
2. Kiểm tra reducer của feature nhận đúng action và **trả object mới** khi state đổi.
3. Kiểm tra feature key khớp `provideState` hoặc `StoreModule.forFeature`.
4. Kiểm tra selector đã chọn **đúng field**, đặc biệt khi feature lồng nhiều cấp.
5. Kiểm tra projector `createSelector` có mutate dữ liệu hoặc tạo điều kiện equality sai không.
6. Kiểm tra kiểu đọc: `Observable` dùng `AsyncPipe`; `Signal` dùng lời gọi `()`.
7. Kiểm tra consumer còn sống và có subscription đúng scope hay chưa.
8. Nếu có `toSignal`, kiểm tra initialValue/requireSync/injection context và lỗi trong Observable.
9. Nếu có HTTP, kiểm tra Effect đã dispatch success/error, và request cũ đã được hủy hoặc bị reducer bỏ qua.
10. Kiểm tra reset/logout và cache theo scope user/tenant; không kết luận UI đúng chỉ vì action cuối cùng giống tên dự kiến.

**Chẩn đoán cụ thể sẽ hiệu quả hơn “đổi cả ứng dụng sang Signals”**. Đọc Store bằng Observable hay Signal không sửa được reducer sai hoặc response cũ cập nhật nhầm state.

## 20. Bài thực hành: hai màn hình đọc cùng feature theo hai API

Một ứng dụng quản lý sản phẩm nội bộ có dữ liệu học tập:

- Feature NgRx tên `catalog` giữ `items`, `selectedId`, `status` và `error`.
- Khi click “Tải”, dispatch `Load Requested`; Effect gọi `GET /api/catalog`, reducer nhận `Load Succeeded` hoặc `Load Failed`.
- Dữ liệu thành công mẫu:

~~~json
[
  { "id": "p1", "name": "Bút xanh", "priceVnd": 12000 },
  { "id": "p2", "name": "Sổ ghi chép", "priceVnd": 45000 },
  { "id": "p3", "name": "Bìa hồ sơ", "priceVnd": 8000 }
]
~~~

- Màn hình A đang dùng `Store.select + AsyncPipe`, thích hợp dự án có NgRx cũ.
- Màn hình B dùng `Store.selectSignal` trên bản NgRx hỗ trợ API (từ v16).
- `selectedId` ban đầu là `null`, người dùng có thể chọn `p2`.
- Một modal có ô tìm kiếm cục bộ `query`, không bắt buộc ghi từng ký tự vào global Store.
- Dữ liệu thuộc workspace hiện hành; khi đổi workspace hoặc logout phải reset/cô lập cache, không hiển thị kết quả của phiên cũ.

### Phần A: so sánh cách đọc

1. Viết `selectCatalogVm` từ `status`, `items` và `error`, có `isEmpty` chỉ đúng khi `status='ready'` và `items.length===0`.
2. Viết `readonly vm$ = store.select(selectCatalogVm)` và template dùng `@if (vm$ | async; as vm)`.
3. Viết `readonly vm = store.selectSignal(selectCatalogVm)` và template dùng `@if (vm(); as vm)`.
4. Giải thích vì sao cùng một `LoadSucceeded` cập nhật cả hai consumer, không tạo hai Store.
5. Nếu `@ngrx/store` là v15, cách đọc nào hợp lệ? Có thể dùng `selectSignal` bằng ép kiểu `any` không?
6. Nếu Angular đã hỗ trợ `toSignal`, viết phương án fallback từ `store.select(selectCatalogVm)` và xác định khi nào `requireSync:true` hợp lệ.

### Phần B: chọn nơi xử lý derived state

1. Tổng số sản phẩm trong Store nên dùng selector hay `computed`, khi cả danh sách và header đều cần đọc?
2. Từ khóa tìm trong một modal duy nhất nên thuộc FormControl/Signal local hay global Store?
3. Giá trị được chọn từ `selectedId` và `items` có cần một writable `selectedProduct` thứ hai không?
4. Nếu user đổi `p1` thành `p2`, ai có quyền thay `selectedId` trong Store?
5. Khi reducer chỉ đổi `selectedId`, selector tính tổng tiền toàn catalog có cần recompute nếu input `items` giữ reference cũ?
6. Nếu array `items` bị mutate bằng `push` mà không tạo reference mới, hai kiểu đọc có thể mắc lỗi gì?

### Phần C: timeline HTTP trả muộn

Giả sử feature phát triển thêm query theo workspace:

| Mốc | Sự kiện |
|---|---|
| t=0 ms | Chọn workspace A, gửi GET A với `requestId='a-1'` |
| t=30 ms | Chọn workspace B, gửi GET B với `requestId='b-1'` |
| t=100 ms | GET B trả danh sách B |
| t=150 ms | Một callback GET A cũ vẫn hoàn tất |
| t=200 ms | User B đăng xuất; phiên mới B2 đăng nhập |
| t=260 ms | Một response thuộc phiên cũ trả muộn |

**Câu hỏi:**

1. Dùng `store.selectSignal` có tự ngăn action `LoadSucceeded` của A ghi vào Store B không?
2. `switchMap` trong Effect có thể giúp gì khi request B đến?
3. Vì sao chỉ so `workspaceId` chưa chắc đủ nếu cùng workspace được tải lại hai lần hoặc user đổi phiên?
4. Reducer nên so những trường nào để chỉ nhận response của lượt hiện hành?
5. Nếu consumer Observable unsubscribe khi component destroy, dữ liệu trong Store root có được xóa không?
6. Có nên gọi `set` lên Signal đã được `selectSignal` trả về để reset private data không?

### Phần D: kiểm thử và nâng cấp

1. Tạo unit test với reducer thật, subscribe `store.select(selectItems)` và tạo `store.selectSignal(selectItems)`; dispatch action success và assert cùng độ dài mảng.
2. Test `LoadFailed` tạo cùng lỗi trong hai view model.
3. Test selector `selectSelectedProduct` trả `null` khi chưa chọn và trả `p2` sau action chọn.
4. Test reducer từ chối `requestId='a-1'` sau khi state đã thuộc `'b-1'`.
5. Test logout reset confirmed cache, query private và optimistic state.
6. Nêu ba bước kiểm tra trước khi đổi một màn hình Observable sang Signals trong dự án cũ.

### Gợi ý tự đối chiếu

- **A:** cả hai cách đọc dùng chung `selectCatalogVm`. NgRx v15 chỉ có `Store.select` theo các API đang xét; ép `any` không tạo method runtime. Có thể dùng bridge `toSignal` nếu phiên bản Angular hỗ trợ và cấu hình initialValue/requireSync đúng.
- **B:** dữ liệu derived dùng chung nên ở selector; query modal ngắn hạn có thể local; selected product được tính bằng selector từ `items + selectedId`; component dispatch action và reducer mới được quyền cập nhật Store. Memoization phụ thuộc immutable identity, không mutate tại chỗ.
- **C:** cách đọc Signal không chống stale action. `switchMap` giúp cancel subscription GET cũ khi params mới đến, nhưng vẫn cần guard `workspaceId/requestId/sessionEpoch` trong reducer cho các đường callback khác; consumer unsubscribe không tự xóa root Store. Reset bằng action/reducer của feature, không `selectedSignal.set(...)`.
- **D:** test cả Observable emission và Signal snapshot, render/OnPush, error, empty, identity, auth reset. Kiểm tra version/peer dependencies, giữ selector/action/reducer ổn định rồi đổi template ở một component nhỏ trước khi chuyển rộng.

**Tự đánh giá:** nếu sau khi hoàn thành bài, bạn có thể chỉ ra chính xác *ai ghi Store*, *ai đọc selector*, *khi nào có subscription*, *chính sách loại response cũ nằm ở đâu* và *vì sao v15 không thể gọi Store.selectSignal*, bạn đã hiểu phần trọng tâm.

## 21. Bảng quyết định ngắn: chọn Observable hay Signal trong dự án thực?

| Điều kiện | Ưu tiên | Lý do |
|---|---|---|
| NgRx Store trước v16 | `Store.select` + `AsyncPipe` | Không phụ thuộc method chưa có |
| NgRx v16+ và template đọc current state đơn giản | `Store.selectSignal` | Cú pháp trực tiếp, hợp `computed` |
| NgRx v16+ nhưng stream cần `debounceTime/combineLatest/switchMap` | `Store.select` → RxJS | Native Observable operators thuận tiện |
| NgRx cũ nhưng Angular có `toSignal` tương thích | `toSignal(store.select(selector))` nếu cần Signal | Bridge có lifecycle và initialValue cần quản lý |
| Nhiều component đọc derived state chung | Memoized `createSelector` | Một nguồn định nghĩa, dùng được cả hai API |
| Một form đang gõ/local UI ngắn hạn | FormControl/Signal local | Không cần đẩy từng trạng thái tạm lên global Store |
| Lấy data backend có loading/retry/cancel | Effect/HTTP stream + Store state | Giao diện đọc không xử lý concurrency thay Effect |
| Dữ liệu riêng tư theo user/tenant | Selector/query key có scope, reset state | Không có API đọc nào tự giải quyết isolation |
| Đã có NgRx SignalStore cho component state | Đọc state SignalStore theo API của nó | Không nhầm với `Store.selectSignal` toàn cục |
| Cần kiểm thử kế thừa dự án cũ | Giữ Observable trước, thêm test Signal sau | Tránh phá API và peer dependencies khi nâng |

**Kết luận lựa chọn:** Không có một cách đọc duy nhất “chuẩn” cho mọi Angular project. `Store.select` vẫn hợp lệ; `Store.selectSignal` là API thuận tiện từ NgRx v16; `toSignal` là bridge khi thực sự cần. Hãy ưu tiên tính tương thích và rõ ràng hơn việc chuyển đổi chỉ để thay cú pháp.

## 22. Checklist trước khi áp dụng Store.select hoặc Store.selectSignal

- [ ] Đã xác minh chính xác phiên bản `@ngrx/store` đang cài, không dựa vào bài hướng dẫn ngẫu nhiên?
- [ ] Nếu dùng `Store.selectSignal`, dự án có NgRx **v16 trở lên** và Angular Signals tương thích?
- [ ] Với phiên bản không có `selectSignal`, đã dùng `Store.select` hoặc bridge hợp lệ thay vì ép `any`?
- [ ] Có dùng cùng memoized selector cho hai cách đọc, tránh sao chép logic ViewModel?
- [ ] Observable được template đọc bằng `AsyncPipe` và Signal được gọi bằng `()`, không đảo hai cú pháp?
- [ ] Nếu dùng `toSignal`, đã chọn initialValue/requireSync theo **khả năng phát đồng bộ thực tế** của nguồn?
- [ ] `toSignal` được tạo đúng injection context và **chỉ một lần** cho mỗi stream cần bridge?
- [ ] Không dựng một writable Signal sao chép state Store mà không có lý do/owner?
- [ ] Tất cả thao tác ghi vào Store đi qua `dispatch(action)` và reducer bất biến?
- [ ] Selectors/computed thuần, không gọi HTTP hay dispatch trong phép tính?
- [ ] Selector đúng dependencies và không dựa vào mutating array/object tại chỗ?
- [ ] Loading, empty, ready và error được phân biệt rõ, không chỉ kiểm tra `items.length`?
- [ ] Effect có chính sách concurrency phù hợp với GET, không áp dụng bừa cho mutation?
- [ ] Kết quả HTTP trễ có guard `requestId/projectId/sessionEpoch` nếu cần?
- [ ] Logout/đổi tenant có action reset hoặc cache invalidation, không chỉ unsubscribe view?
- [ ] Những subscription imperative có `takeUntilDestroyed` hoặc teardown rõ ràng?
- [ ] Nếu dùng ComponentStore/SignalStore, đã kiểm tra đúng package và chữ ký method?
- [ ] Unit test đã chứng minh Observable và Signal đọc cùng reducer transition?
- [ ] Migration đã kiểm tra Angular/NgRx/RxJS/TypeScript cùng peer dependencies?
- [ ] Không coi Signal là một event log hoặc công cụ tự động chữa race của async action?

**Ghi nhớ:** **Chọn API đọc theo phiên bản và nhu cầu consumer**, không theo sở thích nhất thời. `Store.select(selector)` cho Observable và `Store.selectSignal(selector)` cho Signal (từ NgRx v16) đều đọc **một NgRx Store**. Selector thống nhất ý nghĩa dữ liệu; reducer quyết định thay đổi; Effects quản lý HTTP và cancellation; Angular template chọn `AsyncPipe` hoặc lời gọi `signal()`. Khi giữ đúng vai trò, bạn có thể chuyển dần giữa Observable và Signal mà không biến ứng dụng thành hai nguồn trạng thái cạnh tranh.

### Tài liệu tham khảo

- [NgRx — Store overview](https://ngrx.io/guide/store)
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx — Actions](https://ngrx.io/guide/store/actions)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Testing Store](https://ngrx.io/guide/store/testing)
- [NgRx — Store API](https://ngrx.io/api/store/Store)
- [NgRx — v16 Migration](https://ngrx.io/guide/migration/v16)
- [NgRx — Announcing v16 / Store.selectSignal](https://dev.to/ngrx/announcing-ngrx-v16-integration-with-angular-signals-functional-effects-standalone-schematics-and-more-5gk6)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — ComponentStore](https://ngrx.io/guide/component-store)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop](https://angular.dev/guide/signals/rxjs-interop)
- [Angular — toSignal](https://angular.dev/api/core/rxjs-interop/toSignal)
- [Angular — AsyncPipe](https://angular.dev/api/common/AsyncPipe)
- [Angular — Change detection and OnPush](https://angular.dev/guide/components/advanced-configuration)
- [RxJS — combineLatest](https://rxjs.dev/api/index/function/combineLatest)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)




