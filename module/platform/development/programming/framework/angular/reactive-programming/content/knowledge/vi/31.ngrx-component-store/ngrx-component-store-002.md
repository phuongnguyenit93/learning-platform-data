# Thiết kế state ban đầu và vòng đời provider

Một ứng dụng Angular hiển thị chi tiết đơn hàng theo URL `/orders/:id`. Mỗi trang cần biết đơn hiện tại, trạng thái đang tải, lỗi HTTP và ghi chú đang chỉnh sửa. Khi người dùng mở đơn A rồi chuyển nhanh sang B, kết quả A không được ghi đè B; khi mở hai editor độc lập, bản nháp của editor này không được rò sang editor kia. Nếu state được đặt ở một singleton quá rộng, những phiên làm việc có thể vô tình chia sẻ dữ liệu. Nếu provider bị đặt quá hẹp, state lại biến mất khi một child component được tạo lại.

**NgRx ComponentStore** là một công cụ quản lý **state cục bộ hoặc theo feature có owner rõ ràng**. Nó kế thừa `ComponentStore<State>`, chứa một state source, expose selectors/Signals, cung cấp `updater` cho cập nhật thuần và `effect` cho công việc phản ứng với Observable. **Hai quyết định có ảnh hưởng nhất ngay từ đầu là hình dạng state khởi tạo và phạm vi provider của instance.**

Bài thuộc chương **NgRx ComponentStore** trong module `ANGULAR_REACTIVE_PROGRAMMING`. Module học cách tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Nội dung này tập trung vào **thiết kế state ban đầu và vòng đời provider**; các ví dụ về HTTP giúp nhìn ra hậu quả của scope và cleanup chứ không biến bài thành cẩm nang mọi toán tử RxJS.

**Sau bài học, bạn sẽ có thể:**

- Xác định nguồn dữ liệu và xây state khởi tạo có kiểu, tránh trạng thái bất khả thi và shared mutable references.
- Tạo `ComponentStore<T>` với `super(initialState)`; phân biệt `setState`, `patchState` và `updater`.
- Expose `select`/`selectSignal`/selectors dẫn xuất cho Angular OnPush.
- Dùng đúng `provideComponentStore(MyStore)` để kích hoạt `ngrxOnStoreInit` và `ngrxOnStateInit`, phân biệt với cung cấp class trực tiếp.
- Chọn provider cấp component, ancestor shell, route hoặc root theo yêu cầu chia sẻ và lifetime.
- Hiểu sự khác nhau giữa **component destruction**, **route injector lifetime**, **effect subscription** và **request HTTP đang chạy**.
- Kiểm thử instance isolation/sharing, lifecycle hooks, A→B cancellation, lỗi HTTP rồi retry và trả lời được khi nào nên dùng SignalStore hay NgRx Store.

## 1. Hai câu hỏi phải trả lời trước khi viết store

Mỗi state cần một **nguồn có thẩm quyền** và một **owner**.

| Loại state | Nguồn có thẩm quyền | Owner/lifetime thường hợp lý |
|---|---|---|
| Tab đang mở của một panel | Tương tác UI hiện tại | Một instance panel |
| Bản nháp ghi chú chưa lưu | Editor hiện tại | Một instance editor/dialog |
| ID đơn đang xem | URL `/orders/:id` | Router; ComponentStore phản ánh ID và kết quả |
| Dữ liệu chi tiết đơn vừa GET | Backend | Detail page/feature cache có freshness policy |
| Bộ lọc list dùng chung trong route con | Toolbar + list + summary | Page shell hoặc parent route |
| Giỏ hàng xuất hiện xuyên route | Session/app | Root store hoặc shared owner với reset policy |
| Pending payment job xuyên điều hướng | Backend/job workflow | Operation owner lâu hơn trang |
| Nhật ký ai duyệt đơn | Backend audit | Không phải bộ nhớ ComponentStore |

Nếu một thông tin **có thể tính lại** từ state hiện có, thường không nên giữ thêm một writable copy. Ví dụ `isLoading` nên là selector của trạng thái tải, không là cờ writable độc lập nếu đã có `load.kind`.

Nếu một dữ liệu là kết quả HTTP, Store chỉ giữ **snapshot client và trạng thái yêu cầu**; backend vẫn quyết định tính hợp lệ và quyền truy cập. Một state cục bộ không phải cơ sở dữ liệu bền vững.

### 1.1. Câu hỏi phạm vi (scope)

1. Có bao nhiêu consumer cần **cùng một instance**?
2. Các consumer có nằm dưới cùng một component/route ancestor không?
3. Khi rời trang, state có nên **mất**, **được giữ** hay **được phục hồi từ URL/cache**?
4. Một lần logout/đổi tenant có phải xóa state dù Angular không reload không?
5. Có tác vụ polling/HTTP nào phải dừng sớm hơn vòng đời injector?

Câu trả lời sẽ quyết định provider và lifecycle; **không chọn root chỉ vì nó dễ inject**.

## 2. ComponentStore nằm ở đâu trong hệ quản lý state?

`@ngrx/component-store` cung cấp một **store instance** theo Angular DI, không tự đăng ký một feature slice vào global `@ngrx/store`.

| Tiêu chí | Local `signal()/computed()` | `ComponentStore<T>` | NgRx SignalStore | NgRx Store action-based |
|---|---|---|---|---|
| Đơn vị sở hữu | Component/service | DI instance | DI instance | Root Store + registered features |
| Cập nhật | `set/update` | `updater/patchState/setState` | `withMethods/patchState` | `dispatch → reducer` |
| Đọc | Signal | `select`, `selectSignal` | Signals/computed | `select`, `selectSignal` |
| Async | RxJS/service/resource | `effect` + RxJS | `rxMethod`/methods | NgRx Effects |
| Action log chuẩn | Không | Không bắt buộc | Không bắt buộc | Có Actions stream |
| Scope | Theo owner đặt Signal | Component/route/root | Component/route/root | Shared Store; feature registration |
| Khi nào hợp lý? | UI đơn giản | Local state phức tạp, code RxJS nhiều | Signal-centric local state | Workflow/action đa feature |

**Không cần `provideStore()` hay `provideEffects()` của NgRx Store action-based để dùng riêng `ComponentStore`.** Chúng là hai mô hình khác nhau dù có thể tồn tại trong cùng ứng dụng.

Sơ đồ một detail page:

```mermaid
flowchart TD
  R["ActivatedRoute.paramMap"] --> C["OrdersDetailPage"]
  C --> M["OrdersDetailStore.loadById(id)"]
  M --> E["ComponentStore effect / RxJS"]
  E --> API["OrdersApi / HttpClient"]
  API --> E
  E --> P["patchState / updater"]
  P --> S["ComponentStore source state"]
  S --> SEL["select / selectSignal / computed"]
  SEL --> UI["Angular OnPush template"]
  UI --> M
```

Không có action/reducer global bắt buộc trong luồng này. Nhưng tất cả đường ghi state nên đi qua các methods có ý nghĩa và một owner xác định.

## 3. Thiết kế state ban đầu: rõ, tối thiểu và hợp lệ

Xét detail page có thể ở năm trạng thái:

- Chưa có ID để xem.
- Đang tải ID X.
- Đã tải thành công X.
- X không tồn tại (HTTP 404 theo contract).
- Tải X thất bại do lỗi khác.

Tránh thiết kế này:

```ts
// Khó giữ invariant khi các cờ biến đổi riêng:
interface FragileState {
  order: Order | null;
  isLoading: boolean;
  hasError: boolean;
  errorMessage: string | null;
  isNotFound: boolean;
}
```

Mọi tổ hợp cờ có thể xuất hiện, kể cả `isLoading=true` và `isNotFound=true` dù nghiệp vụ không cho phép.

### 3.1. Dùng discriminated union cho trạng thái tải

```ts
// order-detail.model.ts
export interface Order {
  id: string;
  status: 'draft' | 'submitted' | 'confirmed';
  total: number;
  note: string;
}

export type LoadPhase =
  | { kind: 'idle' }
  | { kind: 'loading'; orderId: string; requestId: number }
  | {
      kind: 'ready';
      orderId: string;
      requestId: number;
      order: Order;
    }
  | { kind: 'not-found'; orderId: string; requestId: number }
  | {
      kind: 'error';
      orderId: string;
      requestId: number;
      message: string;
    };

export interface OrderDraft {
  note: string;
  dirty: boolean;
}

export interface OrderDetailState {
  selectedId: string | null;
  load: LoadPhase;
  draft: OrderDraft;
}
```

`selectedId` là lựa chọn UI hiện hành; `load` biểu diễn kết quả của một **lượt HTTP có requestId**. `draft` lưu ghi chú đang sửa trước khi lưu lên backend. Dữ liệu đã tải và dữ liệu chưa commit không được dùng chung một object writable.

### 3.2. Tạo factory initial state để tránh chia sẻ object mutable

```ts
export function createInitialOrderDetailState(): OrderDetailState {
  return {
    selectedId: null,
    load: { kind: 'idle' },
    draft: { note: '', dirty: false }
  };
}
```

Tại sao dùng hàm thay cho một object dùng chung?

```ts
// Dễ nhầm là mọi instance sẽ được deep clone:
const INITIAL = {
  selectedId: null,
  load: { kind: 'idle' },
  draft: { note: '', dirty: false }
};

// Nếu dùng trực tiếp INITIAL.draft rồi mutation, instance khác có
// thể thấy dữ liệu đã thay đổi ngoài ý muốn.
```

`ComponentStore` có thể tạo state object mới khi cập nhật, nhưng **không tự deep-clone mọi nested object** được truyền vào constructor. Factory làm rõ rằng mỗi instance nhận object lồng riêng. Nếu chứa arrays/Maps, tạo mới chúng tại factory và giữ kỷ luật bất biến sau đó.

### 3.3. Initial state là dữ liệu có ý nghĩa, không phải thứ gì cũng `null`

Đặt `load: {kind:'idle'}` khi chưa có request. Không dùng một `Order` giả với `id: ''`, `total: 0` để lách nullable; UI có thể hiểu nhầm là một đơn hợp lệ.

Không để initial state mang dữ liệu phiên trước qua biến module global. Nếu có initial selection lấy từ URL hoặc server data, hãy quyết định rõ **nguồn** và **thời điểm đưa vào store**; không gọi HTTP hoặc đọc Router bằng các phép biến đổi ngầm bên trong object initial state.

## 4. Khởi tạo ComponentStore với `super(initialState)`

### 4.1. Class store tối thiểu

```ts
// order-detail.store.ts
import { Injectable } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import {
  OrderDetailState, createInitialOrderDetailState
} from './order-detail.model';

@Injectable()
export class OrderDetailStore extends ComponentStore<OrderDetailState> {
  constructor() {
    super(createInitialOrderDetailState());
  }
}
```

- `@Injectable()` cho Angular DI biết đây là class có thể cung cấp.
- `ComponentStore<OrderDetailState>` xác định kiểu state source.
- `super(createInitialOrderDetailState())` khởi tạo giá trị trước khi selectors/consumers đọc.
- Mỗi **instance được tạo** chạy constructor một lần; `super(...)` không chạy lại chỉ vì URL đổi nếu instance vẫn được giữ.

**Cẩn thận:** một ComponentStore có thể được tạo mà chưa có state nếu không truyền initial state rồi không gọi `setState`. Khi đọc state/`selectSignal` trước khi initialize, có thể gặp lỗi về state chưa được thiết lập. Với page state có giá trị mặc định rõ, **truyền initial state qua `super(...)`** là lựa chọn đơn giản và dễ kiểm nhất.

### 4.2. Khi nào dùng `setState`?

`setState(fullState)` đặt **toàn bộ state** mới; `patchState(partial)` cập nhật một phần, còn `updater` định nghĩa transition theo input nghiệp vụ.

```ts
// Bên trong OrderDetailStore:
this.setState(createInitialOrderDetailState());

this.patchState({
  selectedId: 'A'
});
```

Hai dòng chỉ minh họa khác biệt API, không phải lời khuyên chạy cả hai trong constructor. Với store đã có `super(initialState)`, tránh `setState` một lần nữa chỉ để cùng giá trị.

| API | Ý nghĩa | Lưu ý |
|---|---|---|
| `super(initialState)` | Thiết lập state khi instance được tạo | Nên có initial state rõ |
| `setState(fullState)` | Thay **toàn bộ** state | Dễ làm mất metadata nếu payload không đủ |
| `patchState(partial)` | Vá một số field | Không deep-merge nested state |
| `updater(projector)` | Định nghĩa chuyển trạng thái theo input | Dễ dùng lại và unit test |

Một lần cập nhật không tự “lưu dữ liệu lên server”. `setState/patchState/updater` là phép ghi **state client**; I/O thuộc effect/service.

## 5. Thiết kế transitions với `updater`

Trong ComponentStore, `updater` tạo một method nhận payload và áp dụng hàm dựa trên state hiện tại. Giữ phép chuyển đổi **thuần** và bất biến:

```ts
// Thêm vào class OrderDetailStore:
readonly changeDraftNote = this.updater(
  (state, note: string): OrderDetailState => ({
    ...state,
    draft: {
      note,
      dirty: true
    }
  })
);

readonly markDraftSaved = this.updater(
  (state): OrderDetailState => ({
    ...state,
    draft: {
      ...state.draft,
      dirty: false
    }
  })
);

readonly resetDraft = this.updater(
  (state): OrderDetailState => ({
    ...state,
    draft: { note: '', dirty: false }
  })
);
```

Không cần người gọi biết cấu trúc state:

```ts
store.changeDraftNote('Giao sau 17h');
store.markDraftSaved();
```

Thay vì cấp một `setRawState` public và yêu cầu mỗi component tự nhớ cập nhật `dirty`.

### 5.1. Vì sao phải copy nested state?

Sai:

```ts
readonly badChangeNote = this.updater(
  (state, note: string) => {
    state.draft.note = note; // Mutation!
    state.draft.dirty = true;
    return state;
  }
);
```

Đúng: tạo `draft` object mới, giữ những field khác không đổi. Nếu state chứa một array `items`, thêm item bằng `[...state.items, newItem]`, không `push` trên array cũ.

### 5.2. Tách draft local khỏi committed entity

`load.kind='ready'` có `order.note` do backend trả. `draft.note` có thể khác trong lúc user đang sửa. Nếu component sửa trực tiếp `order.note`, có thể hiển thị dữ liệu chưa commit như thể đã được backend xác nhận.

Một method chuẩn bị draft khi GET thành công có thể dùng:

```ts
// Minh họa trong transition nhận kết quả từ backend:
const nextState: OrderDetailState = {
  ...state,
  load: {
    kind: 'ready', orderId, requestId, order
  },
  draft: {
    note: order.note,
    dirty: false
  }
};
```

Chỉ áp dụng khi response còn thuộc request hiện hành, nếu không user đang sửa đơn mới có thể bị response cũ thay draft.

## 6. Selectors: từ source state đến read model

ComponentStore có `select` trả Observable, và các phiên bản NgRx hiện đại có `selectSignal` trả Angular Signal.

```ts
// Bên trong OrderDetailStore:
import { computed } from '@angular/core';

readonly selectedId$ = this.select(state => state.selectedId);
readonly load$ = this.select(state => state.load);
readonly draft$ = this.select(state => state.draft);

readonly load = this.selectSignal(state => state.load);
readonly draft = this.selectSignal(state => state.draft);

readonly isLoading = computed(
  () => this.load().kind === 'loading'
);

readonly readyOrder = computed(() => {
  const load = this.load();
  return load.kind === 'ready' ? load.order : null;
});

readonly hasUnsavedChanges = computed(
  () => this.draft().dirty
);
```

Với `load.kind` là union, component có thể dùng `@switch` trong template để render đúng từng phase. Không cần lưu thêm `isLoading` hoặc `readyOrder` thành state writable.

### 6.1. Observable selectors dùng khi nào?

`readonly load$ = this.select(state => state.load)` thích hợp khi consumer muốn RxJS operators, combine streams hoặc `AsyncPipe`. ComponentStore selectors thường tránh phát khi giá trị không đổi theo cơ chế so sánh của chúng; không nên dựa vào một mutation cùng reference rồi mong Observable phát.

### 6.2. Signals có ưu thế nào?

`load = this.selectSignal(...)` cho Angular template OnPush đọc đồng bộ bằng `load()` và nhận notification khi state liên quan đổi. Dùng `computed` cho phép dẫn xuất đồng bộ. Không cần:

```ts
// Mẫu thừa dễ sinh hai nguồn state:
this.store.load$.subscribe(load => this.localLoad.set(load));
```

trừ khi local copy là một **draft độc lập có ranh giới rõ**. Không đọc `selectSignal` khi ComponentStore chưa có initial state.

### 6.3. View model selector

```ts
readonly vm$ = this.select({
  selectedId: this.selectedId$,
  load: this.load$,
  draft: this.draft$
});

// Trong OnPush template nếu dùng Observable:
// @if (store.vm$ | async; as vm) { ... }
```

API `select({ ... })` tổ hợp các selectors thành một view model Observable trên NgRx ComponentStore hiện đại. Với phiên bản cũ, có thể dùng `combineLatest`/`map` theo RxJS. Không tạo view model object mới trên mỗi lần change detection bằng getter thiếu memoization khi không cần.

## 7. Provider ở component: đúng owner cho một detail page

Một store class không có `providedIn:'root'` cần provider để Angular tạo instance. Đối với ComponentStore có lifecycle hooks, dùng **`provideComponentStore`**:

```ts
// orders-detail.page.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import {
  provideComponentStore
} from '@ngrx/component-store';
import { OrderDetailStore } from './order-detail.store';

@Component({
  selector: 'app-orders-detail',
  standalone: true,
  providers: [provideComponentStore(OrderDetailStore)],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @switch (store.load().kind) {
      @case ('idle') {
        <p>Chưa chọn đơn hàng.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải đơn hàng...</p>
      }
      @case ('ready') {
        @if (store.readyOrder(); as order) {
          <h2>Đơn {{ order.id }}</h2>
          <p>Tổng: {{ order.total }}</p>
        }
      }
      @case ('not-found') {
        <p>Không tìm thấy đơn hàng.</p>
      }
      @case ('error') {
        <p role="alert">Không tải được đơn hàng.</p>
      }
    }
  `
})
export class OrdersDetailPage {
  readonly store = inject(OrderDetailStore);
}
```

Ở đây mỗi instance `OrdersDetailPage` được Angular tạo từ cùng component definition có **provider riêng**. Do đó hai detail page/editor độc lập có thể nhận hai state instances độc lập, nếu chúng thật sự được tạo thành hai component instances.

**Không đặt cả `@Injectable({ providedIn: 'root' })` lẫn provider local tùy tiện** rồi nghĩ mọi consumer nhận cùng store: injector gần nhất quyết định instance.

### 7.1. Child components chia sẻ instance từ parent

```text
OrdersDetailPage
  providers: [provideComponentStore(OrderDetailStore)]
  |
  +-- OrderHeader   -> inject(OrderDetailStore) -> instance D
  +-- OrderNoteForm -> inject(OrderDetailStore) -> instance D
  +-- OrderHistory  -> inject(OrderDetailStore) -> instance D
```

Không thêm `providers: [provideComponentStore(OrderDetailStore)]` vào từng child nếu muốn chúng **chia sẻ D**. Child có provider riêng sẽ tạo instance mới và dễ dẫn đến hiện tượng “form chỉnh sửa mà summary không đổi”.

### 7.2. Mỗi dialog một draft riêng

```ts
@Component({
  selector: 'app-order-edit-dialog',
  standalone: true,
  providers: [provideComponentStore(OrderEditDraftStore)],
  template: `<p>Biên tập đơn hàng</p>`
})
export class OrderEditDialog {
  readonly draft = inject(OrderEditDraftStore);
}
```

`OrderEditDraftStore` là ComponentStore riêng định nghĩa cho form; ví dụ minh họa phạm vi DI. Hai dialog được tạo độc lập có hai drafts. Chỉ sau submit success, một shared data owner mới cập nhật entity/cache có thẩm quyền.

## 8. Phân biệt `providers: [MyStore]` với `provideComponentStore(MyStore)`

Cả hai có thể cho phép inject một class ComponentStore:

```ts
@Component({
  providers: [OrderDetailStore]
})
class PlainProviderPage {}
```

và:

```ts
@Component({
  providers: [provideComponentStore(OrderDetailStore)]
})
class HookAwareProviderPage {}
```

**Nhưng chúng không tương đương khi bạn dùng NgRx ComponentStore lifecycle hooks.**

- `providers: [OrderDetailStore]` tạo instance class theo DI thông thường.
- `provideComponentStore(OrderDetailStore)` là helper của NgRx, được thiết kế để gọi đúng các hooks `ngrxOnStoreInit` và `ngrxOnStateInit` cho instance.
- Nếu store không implements lifecycle hooks, provider trực tiếp có thể đủ cho state/effect cơ bản. Tuy nhiên dùng `provideComponentStore` nhất quán sẽ giúp tránh quên cấu hình khi sau này thêm hooks.
- **Không mặc định rằng chỉ cần implements `OnStoreInit` rồi cấp plain provider là hook sẽ chạy.** Test lifecycle trên provider thực tế của dự án.

### 8.1. OnStoreInit và OnStateInit trả lời hai câu hỏi khác nhau

| Hook | Ý nghĩa | Lưu ý |
|---|---|---|
| `ngrxOnStoreInit()` | Store instance đã được tạo/khởi tạo theo lifecycle helper | Không có nghĩa trang đã hiển thị |
| `ngrxOnStateInit()` | State source đã được khởi tạo lần đầu | Có thể cùng đợt khởi tạo nếu `super(initialState)` |
| Angular `ngOnDestroy()` của ComponentStore | Owner DI hủy store | Là điểm teardown subscriptions của ComponentStore |
| Navigation `pageEntered/pageLeft` | View thật sự active/inactive theo hợp đồng | Không tự trùng với các hooks trên |

`ngrxOnStateInit` đặc biệt quan trọng khi code chọn **khởi tạo state sau** bằng `setState`. Trong bài này `super(initialState)` khởi tạo ngay, nên không cần thiết kế luồng khởi tạo bất đồng bộ chỉ để chờ state source.

## 9. Viết lifecycle hooks an toàn

Một ví dụ ghi nhận vòng đời:

```ts
// order-detail-lifecycle.store.ts
import { Injectable } from '@angular/core';
import {
  ComponentStore, OnStoreInit, OnStateInit
} from '@ngrx/component-store';

export interface ProbeState {
  initialized: boolean;
}

@Injectable()
export class LifecycleProbeStore
  extends ComponentStore<ProbeState>
  implements OnStoreInit, OnStateInit {

  readonly events: string[] = [];

  constructor() {
    super({ initialized: false });
  }

  ngrxOnStoreInit(): void {
    this.events.push('store-init');
  }

  ngrxOnStateInit(): void {
    this.events.push('state-init');
  }
}
```

Khi dùng:

```ts
@Component({
  providers: [provideComponentStore(LifecycleProbeStore)],
  // ...
})
class ProbeHost {
  readonly store = inject(LifecycleProbeStore);
}
```

Hai hooks được gọi trong vòng đời instance do `provideComponentStore` quản lý; nếu state đã khởi tạo bởi `super(...)`, chúng có thể xảy ra trong cùng lần cấu hình provider.

**Không dùng `ngrxOnStoreInit` để đánh dấu “user mở route mới” khi injector/store có thể sống lâu hơn route activation.** Hook là sự kiện **tạo instance**, không phải event navigation.

### 9.1. Có nên gọi HTTP ở hook?

Có thể kích hoạt một effect từ `ngrxOnStateInit` khi mỗi instance cần load ban đầu, nhưng phải biết nguồn ID/permission đã sẵn sàng. Với detail page theo `/orders/:id`, ID thường đến từ `ActivatedRoute.paramMap` và có thể đổi khi component được reuse. Do đó thiết kế tốt hơn là để component/route coordinator gọi `store.loadById(id)` khi ID thực sự có giá trị.

### 9.2. Vì sao tránh override `ngOnDestroy` khi không cần?

Base `ComponentStore` thực hiện teardown cho các effects/subscriptions do nó quản lý. Nếu override `ngOnDestroy` để dọn tài nguyên riêng, phải bảo toàn teardown của base class:

```ts
override ngOnDestroy(): void {
  this.externalSocket.close();
  super.ngOnDestroy();
}
```

Đoạn này chỉ minh họa; `externalSocket` phải là dependency/resource có thật trong class. Đừng override chỉ để gọi `unsubscribe()` cho từng `ComponentStore.effect` — chính ComponentStore đã gắn effect vào vòng đời store. Với resources ngoài hệ thống đó, chọn owner/teardown rõ và test.

## 10. Phạm vi provider: component, ancestor, route, root

| Scope | Cách cấp | Ai được inject cùng instance? | Thường mất khi nào? |
|---|---|---|---|
| Component | `providers:[provideComponentStore(MyStore)]` | Component và descendants không override | Component injector thật sự destroy |
| Parent shell | Cấp ở ancestor component | Các child cùng subtree | Parent shell destroy |
| Route | `Route.providers:[provideComponentStore(MyStore)]` | Guard/resolver/route children phù hợp | Khi route injector bị destroy |
| Root | Cấp tại root DI | Các consumer root/subtree không override | Root injector/app destroy |

**Lưu ý route:** Angular Router có thể giữ route `EnvironmentInjector` sau khi người dùng rời trang, tùy phiên bản/config/reuse strategy. **Rời URL không tự bảo đảm route provider được destroy ngay.** Với state cần dừng HTTP ngay khi view không active, phải có method/event rời view hoặc owner có vòng đời đúng.

### 10.1. Route child dùng state chung

```ts
// orders.routes.ts
import { Routes } from '@angular/router';
import { provideComponentStore } from '@ngrx/component-store';
import { OrdersFeatureStore } from './orders-feature.store';

export const ORDER_ROUTES: Routes = [
  {
    path: '',
    providers: [provideComponentStore(OrdersFeatureStore)],
    children: [
      {
        path: '',
        loadComponent: () =>
          import('./orders-list.page')
            .then(m => m.OrdersListPage)
      },
      {
        path: ':id',
        loadComponent: () =>
          import('./orders-detail.page')
            .then(m => m.OrdersDetailPage)
      }
    ]
  }
];
```

Trong ví dụ này, `OrdersFeatureStore` là một ComponentStore feature-level riêng, dùng chung bởi list/detail; không nhất thiết trùng với `OrderDetailStore` local của phần trước. Guard/resolver chạy trước khi page component tạo có thể dùng **route provider**, nhưng không thể mặc nhiên inject provider chỉ nằm trong một page component chưa được tạo.

### 10.2. Root: dùng khi thật sự cần state toàn app

Nếu header và checkout cùng cần giỏ hàng, có thể cấp một ComponentStore ở root:

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideComponentStore } from '@ngrx/component-store';
import { CartStore } from './cart.store';

export const appConfig: ApplicationConfig = {
  providers: [
    provideComponentStore(CartStore)
  ]
};
```

`CartStore` là một class ComponentStore cấp root; có thể được định nghĩa `@Injectable()` để tránh hai cơ chế root/local ngoài ý muốn. Cấp root **không** đồng nghĩa persistence qua reload hoặc chia sẻ state giữa tabs. Khi logout/chuyển tenant, cần reset/invalidate theo security context và xử lý kết quả HTTP đến muộn.

### 10.3. Shadowing: provider gần hơn thắng

```text
Root injector: CartStore instance ROOT
    |
    +-- ProductsRoute
           |
           +-- CheckoutPage
                  providers: [provideComponentStore(CartStore)]
                  |
                  +-- inject(CartStore) -> instance LOCAL
```

Nếu bạn thêm provider lại ở CheckoutPage, nơi đó có thể nhận cart **khác** header. Tránh “fix NullInjectorError” bằng cách thêm provider ở mọi component mà không vẽ cây DI trước.

## 11. Thời điểm khởi tạo khác thời điểm đăng ký provider

Khi Angular thấy `providers`, điều đó nói **token có thể được cung cấp** trong scope tương ứng. Instance thường được tạo **khi injector có consumer cần nó**, không nhất thiết ngay khi route config JS được tải.

Tách bốn thời điểm:

1. Lazy chunk/config được tải bởi Router.
2. Route/component injector và provider definitions hiện diện.
3. Consumer inject `MyStore`, instance được tạo và `super(initialState)` chạy.
4. Component thực sự active, người dùng phát event hoặc route params mới.

Các bước có thể gần nhau nhưng không phải một sự kiện. Một unit test có thể tạo page mà không inject store — và lúc đó không thể kết luận store đã được khởi tạo chỉ vì `providers` có tên.

### 11.1. Route params thay đổi nhưng store không tạo lại

Với `/orders/A` → `/orders/B` trên cùng route config, Angular mặc định thường tái sử dụng component. Constructor, `super(initialState)` và `ngrxOnStateInit` không nhất thiết chạy lần hai. Nếu chỉ đọc `route.snapshot.paramMap` trong constructor, B có thể không được tải.

Hãy nghe `paramMap` và gọi method cập nhật request của **cùng instance**.

### 11.2. Component bị detach không giống destroy

Custom `RouteReuseStrategy` có thể detach một route và giữ component tree để attach lại. Khi đó:

- Component `ngOnDestroy` chưa chắc chạy.
- Component-scoped ComponentStore cũng có thể chưa destroy.
- `ComponentStore.effect`/subscription có thể tiếp tục sống.
- Nếu cần pause polling khi inactive, phải có activation/deactivation owner riêng; đừng dùng duy nhất `ngOnDestroy` để biểu diễn “đã rời UI”.

### 11.3. Không tự destroy route injector

`Route.providers` tạo route-scoped environment injector thuộc Router. Không gọi `inject(EnvironmentInjector).destroy()` trong guard chỉ để ép ComponentStore `ngOnDestroy`: Router/reuse strategy có thể còn giữ references, gây lỗi lần trở lại. Nếu framework có cấu hình cleanup route injector, dùng API chính thức theo version và test.

## 12. Một ComponentStore đầy đủ cho trang chi tiết đơn hàng

Giờ ghép state ban đầu, selectors, updaters và effect HTTP với owner component. Ta dùng class `OrderDetailStore`, data model và factory từ phần 3.

### 12.1. Gateway HTTP không tự subscribe

```ts
// orders.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Order } from './order-detail.model';

@Injectable({ providedIn: 'root' })
export class OrdersApi {
  private readonly http = inject(HttpClient);

  getById(orderId: string): Observable<Order> {
    return this.http.get<Order>(
      '/api/orders/' + encodeURIComponent(orderId)
    );
  }
}
```

`HttpClient.get` là cold Observable. Gateway trả stream để ComponentStore effect quản lý subscription và hủy khi không còn phù hợp. Không gọi `subscribe` bên trong gateway rồi trả `void` nếu owner cần `switchMap`/`takeUntil` để cancel.

### 12.2. Store hoàn chỉnh

```ts
// order-detail.store.ts
import { computed, inject, Injectable } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { ComponentStore } from '@ngrx/component-store';
import {
  EMPTY, Subject, catchError, switchMap, takeUntil, tap
} from 'rxjs';
import {
  OrderDetailState, createInitialOrderDetailState
} from './order-detail.model';
import { OrdersApi } from './orders.api';

@Injectable()
export class OrderDetailStore extends ComponentStore<OrderDetailState> {
  private readonly api = inject(OrdersApi);
  private readonly stopCurrentRequest$ = new Subject<void>();
  private generation = 0;

  readonly load = this.selectSignal(state => state.load);
  readonly draft = this.selectSignal(state => state.draft);
  readonly selectedId = this.selectSignal(state => state.selectedId);

  readonly isLoading = computed(
    () => this.load().kind === 'loading'
  );

  readonly readyOrder = computed(() => {
    const load = this.load();
    return load.kind === 'ready' ? load.order : null;
  });

  readonly hasUnsavedChanges = computed(
    () => this.draft().dirty
  );

  readonly changeDraftNote = this.updater(
    (state, note: string): OrderDetailState => ({
      ...state,
      draft: { note, dirty: true }
    })
  );

  constructor() {
    super(createInitialOrderDetailState());
  }

  // effect() tạo reactive command, không tự gọi API
  // cho tới khi loadById(...) được kích hoạt.
  readonly loadById = this.effect<string>(orderIds$ =>
    orderIds$.pipe(
      switchMap(orderId => {
        const requestId = ++this.generation;

        this.patchState({
          selectedId: orderId,
          load: { kind: 'loading', orderId, requestId },
          draft: { note: '', dirty: false }
        });

        return this.api.getById(orderId).pipe(
          tap(order => {
            if (requestId !== this.generation) return;

            this.patchState({
              load: {
                kind: 'ready', orderId, requestId, order
              },
              draft: {
                note: order.note,
                dirty: false
              }
            });
          }),

          catchError((error: unknown) => {
            if (requestId !== this.generation) return EMPTY;

            const load =
              error instanceof HttpErrorResponse &&
              error.status === 404
                ? { kind: 'not-found' as const, orderId, requestId }
                : {
                    kind: 'error' as const,
                    orderId,
                    requestId,
                    message: 'Không tải được đơn hàng'
                  };

            this.patchState({ load });
            // Không làm chết effect stream sau một HTTP failure.
            return EMPTY;
          }),

          // Cancel theo view owner, kể cả khi store instance còn sống.
          takeUntil(this.stopCurrentRequest$)
        );
      })
    )
  );

  leaveView(): void {
    ++this.generation;
    this.stopCurrentRequest$.next();
    this.setState(createInitialOrderDetailState());
  }
}
```

**Lý do một store này vẫn cần các lớp bảo vệ:**

- `super(initialState)` làm state sẵn sàng từ khi instance tạo.
- `loadById` là một `ComponentStore.effect` nhận trigger ID, không tự chạy mỗi lần selector đọc.
- `switchMap` unsubscribe GET ID cũ khi ID mới đến.
- `generation` phân biệt **lượt tải**, kể cả trường hợp user quay lại cùng ID; phản hồi cũ không được patch state mới nếu không khớp.
- `stopCurrentRequest$.next()` hủy GET đang chạy khi `leaveView()` được gọi mà instance vẫn có thể còn sống.
- `catchError` nằm **trong inner HTTP**, giúp một lần lỗi không kết thúc outer effect.
- `draft` được khởi tạo lại từ **order canonical của response thành công**, không mutate trực tiếp `order.note`.
- `setState(createInitialOrderDetailState())` trong `leaveView` reset toàn bộ **state theo phiên detail**. Nếu muốn giữ cache/draft xuyên route, tách owner và chính sách thay vì áp dụng reset này máy móc.

### 12.3. Có nhất thiết dùng cả `switchMap` và `generation`?

Với đúng một stream HTTP được `switchMap` quản lý, unsubscribe đã giúp chặn emissions cũ. `generation` thêm một **invariant tại nơi commit**, có ích nếu code tiến hóa sang cache/nguồn thứ hai hoặc request không thật sự hủy được. Nó không biến GET thành một transaction; kết quả từ server chỉ có giá trị sau khi đã kiểm đúng phiên/tenant.

### 12.4. `Subject` notifier có cần `complete()` khi leave?

`takeUntil(notifier$)` phản ứng với **`next`**, không phải complete đơn độc. `leaveView` dùng `next()` để hủy inner. `ComponentStore` tự teardown các effects do nó quản lý khi instance bị destroy, nên không nhất thiết override `ngOnDestroy` chỉ để complete một Subject riêng tư không còn owner bên ngoài; nếu có resources/subscriptions độc lập do bạn tạo, hãy dọn chúng đúng owner.

### 12.5. Tại sao không dùng `exhaustMap` ở đây?

Vì người dùng xem B sau A thì **B phải có hiệu lực**, không phải bị bỏ qua cho tới khi A tải xong. `exhaustMap` sẽ giữ A và bỏ B nếu A pending. Với một nút lưu chống double-submit, `exhaustMap` có thể phù hợp, nhưng với tải detail mới nhất thì `switchMap` là lựa chọn tự nhiên.

## 13. Component nhận route params và đọc OnPush Signal

Đặt provider tại **đúng component owner** và để Router cung cấp ID theo thời gian:

```ts
// orders-detail.page.ts
import {
  ChangeDetectionStrategy, Component, DestroyRef, inject
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { provideComponentStore } from '@ngrx/component-store';
import { distinctUntilChanged, map } from 'rxjs';
import { OrderDetailStore } from './order-detail.store';

function parseOrderId(raw: string | null): string | null {
  if (raw === null) return null;
  return /^[A-Za-z0-9-]+$/.test(raw) ? raw : null;
}

@Component({
  selector: 'app-orders-detail',
  standalone: true,
  providers: [provideComponentStore(OrderDetailStore)],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (store.load(); as phase) {
      @switch (phase.kind) {
        @case ('idle') {
          <p>Chọn đơn hàng.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải {{ phase.orderId }}...</p>
        }
        @case ('ready') {
          <h1>Đơn {{ phase.order.id }}</h1>
          <p>Tổng: {{ phase.order.total }}</p>
          <label for="note">Ghi chú</label>
          <input id="note"
                 [value]="store.draft().note"
                 (input)="editNote($event)" />
          @if (store.hasUnsavedChanges()) {
            <p>Bạn có thay đổi chưa lưu.</p>
          }
        }
        @case ('not-found') {
          <p>Đơn không tồn tại.</p>
        }
        @case ('error') {
          <p role="alert">{{ phase.message }}</p>
          <button type="button" (click)="retry()">Thử lại</button>
        }
      }
    }
  `
})
export class OrdersDetailPage {
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  readonly store = inject(OrderDetailStore);
  private currentId: string | null = null;

  constructor() {
    this.route.paramMap.pipe(
      map(params => parseOrderId(params.get('id'))),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(id => {
      this.currentId = id;

      if (id === null) {
        this.store.leaveView();
      } else {
        this.store.loadById(id);
      }
    });
  }

  retry(): void {
    if (this.currentId !== null) {
      this.store.loadById(this.currentId);
    }
  }

  editNote(event: Event): void {
    this.store.changeDraftNote(
      (event.target as HTMLInputElement).value
    );
  }
}
```

**Điểm đáng chú ý:**

- `paramMap` phát lại khi cùng route config được reuse với ID mới; không dựa vào constructor chạy lại.
- `takeUntilDestroyed` gắn subscription vào `DestroyRef` của **component**, không phải route injector.
- `provideComponentStore` tại component giúp state/effect được dọn khi component **thật sự** destroy.
- `loadById(id)` gọi command với ID; component không tự subscribe HTTP và mutate state.
- `retry()` gọi lại cùng ID nhưng effect vẫn tạo lượt `generation` mới, không bị operator `distinctUntilChanged` trong command stream chặn.
- Đoạn code không gửi PUT/PATCH để lưu ghi chú; đây là **draft local**. Nếu thêm save, thiết kế state command và backend confirmation riêng.
- Khi route ID invalid, ví dụ reset về `idle`; production nên có guard/validation/hiển thị lỗi URL theo UX.
- **Custom detach/reuse** có thể giữ component không destroy khi view ẩn. Nếu yêu cầu dừng GET ngay lúc detach, cần active/inactive contract riêng chứ không chỉ dựa vào `DestroyRef`.

### 13.1. Điều hướng bị guard từ chối

Không reset state ở mọi `NavigationStart`. Một `CanDeactivate` có thể từ chối rời editor chưa lưu, khiến trang tiếp tục hiển thị. Nếu đã xóa draft ở `NavigationStart`, người dùng mất dữ liệu dù vẫn ở cùng URL. Chỉ gọi `leaveView` khi owner thật sự kết thúc hoặc route deactivation được xác nhận theo policy.

### 13.2. URL và state chọn đơn không nên mâu thuẫn

`selectedId` trong store có ý nghĩa “ID mà GET/đang hiển thị tương ứng”. Với màn hình detail, Router là nguồn định danh chính; khi `paramMap` đổi, store nhận ID mới. Đừng tự cập nhật `selectedId` mà không đưa Router đi theo nếu app cho user bookmark/share URL.

## 14. ComponentStore effect: nguồn trigger và lifetime

`this.effect((origin$: Observable<T>) => origin$.pipe(...))` đăng ký một pipeline theo lifetime của ComponentStore instance. Method trả về có thể được gọi bằng một giá trị hoặc một Observable trigger tùy contract API.

### 14.1. Trigger bằng một giá trị

```ts
store.loadById('A');
store.loadById('B');
```

Cả hai đi vào cùng effect pipeline; `switchMap` quyết định request nào có hiệu lực.

### 14.2. Trigger bằng một Observable

Ví dụ nếu sở hữu một Observable các ID:

```ts
// Ý tưởng với một Observable<string> được định nghĩa trước:
store.loadById(routeId$);
```

Khi kết hợp Observable nguồn với effect, cần kiểm lifetime của subscription nguồn và điều kiện hủy theo owner store. Nếu nguồn đến từ Router/component, một cách khác rõ ràng là component dùng `takeUntilDestroyed` và gọi `loadById(id)` từng emission như phần 13.

### 14.3. Lỗi HTTP không nên làm chết command stream

Sai:

```ts
// DỄ SAI: catchError ngoài switchMap làm complete pipeline
// sau lỗi đầu tiên nếu trả of(...) / EMPTY.
readonly brokenLoad = this.effect<string>(id$ =>
  id$.pipe(
    switchMap(id => this.api.getById(id)),
    catchError(() => EMPTY)
  )
);
```

Đúng: xử lý lỗi **trong** inner `getById(id).pipe(catchError(...))`, để outer effect tiếp tục nhận ID mới. Đây là lỗi dễ gặp ở cả NgRx Effects action-based lẫn ComponentStore effects.

### 14.4. Không nested subscribe

```ts
// SAI: request được subscribe thủ công bên trong tap,
// nên switchMap outer không quản lý nó.
readonly broken = this.effect<string>(id$ =>
  id$.pipe(
    tap(id => this.api.getById(id).subscribe(order => {
      this.patchState({ /* ... */ });
    }))
  )
);
```

Mẫu đúng **return Observable HTTP** từ `switchMap`, đặt logic patch trong `tap`/`tapResponse` và giữ teardown trong cùng inner.

### 14.5. `tapResponse` là lựa chọn khác

NgRx cung cấp `tapResponse` trong `@ngrx/operators` (vị trí import có thể khác ở codebase cũ) giúp khai báo next/error rõ và giữ effect stream không chết khi error được xử lý. Không bắt buộc dùng `tapResponse`: `tap` + `catchError` inner như ví dụ hoàn chỉnh cũng hợp lệ. Chọn một cách nhất quán, test lỗi → retry.

## 15. Phân biệt các vòng đời để chọn đúng provider

```text
Người dùng vào /orders/A
     |
Angular lazy-load code (nếu cần)
     |
Route injector có thể được tạo
     |
Page component instance được tạo
     |
Component provider tạo OrderDetailStore khi inject
     |
super(initialState), OnStoreInit/OnStateInit theo provider
     |
route.paramMap phát A; loadById(A); HTTP GET
     |
Đổi /orders/B cùng route config
     |
Component/store có thể giữ nguyên; paramMap phát B
     |
switchMap hủy GET A, tạo GET B
     |
Rời sang Home
     |
Component destroy? / custom detach giữ lại?
     |                |
    Có               Không
     |                |
ComponentStore      Store có thể tiếp tục sống;
ngOnDestroy          cần policy stop/leave riêng
     |
Destroy effects/subscriptions thuộc store
```

**Bốn lifetime độc lập:**

1. JavaScript code lazy load không tự bị “un-download” khi rời route.
2. Component instance có thể reuse hoặc detach.
3. Route `EnvironmentInjector` có thể còn sau khi view rời tùy Router behavior.
4. Một inner HTTP request có thể kết thúc/hủy trước khi ComponentStore instance destroy.

Điểm 4 chính là lý do có `switchMap` và `leaveView`, ngay cả khi scope provider đã chọn đúng.

### 15.1. Với provider cấp route

Nếu `OrdersFeatureStore` được cấp ở parent route:

```ts
{
  path: 'orders',
  providers: [provideComponentStore(OrdersFeatureStore)],
  loadChildren: () =>
    import('./orders.routes').then(m => m.ORDER_ROUTES)
}
```

thì lifetime của store bám theo **route injector**, không phải component con. Một version/config Router có thể giữ injector sau khi rời, nghĩa là `ngOnDestroy` và teardown tự động **chưa chắc** xảy ra ngay. Khi scope dài hơn view, cần method kích hoạt/dừng workflow theo view session.

### 15.2. Root provider và dữ liệu nhạy cảm

Một ComponentStore root có thể tồn tại qua nhiều lần login/logout trong SPA. Nếu nó giữ đơn của user A mà user B đăng nhập mà không reload, dữ liệu cũ có nguy cơ xuất hiện. Cần reset + invalidate + request identity/tenant guard. **Đổi provider root sang component** không thay được backend authorization; phải bảo vệ cả phía server.

### 15.3. Ngừng theo view khác với destroy provider

Một method `leaveView()` có thể reset state và hủy GET, trong khi store instance **vẫn còn** để sử dụng khi user quay lại feature. Đây là chiến lược đúng khi app muốn giữ provider lâu nhưng tách các phiên view.

Ngược lại, destroy provider chỉ tự dọn subscriptions/resources thuộc injector; nó không tự thực hiện audit, backend rollback hay xóa dữ liệu ở các cache ngoài owner.

## 16. Router reuse và chính sách bảo tồn state

Với `/orders/A` → `/orders/B`, một component có thể được reuse. Vì vậy:

- `ngrxOnStoreInit` không nhất thiết chạy lại.
- `ngrxOnStateInit` không nhất thiết chạy lại.
- `super(initialState)` không nhất thiết chạy lại.
- `route.paramMap` vẫn có thể phát ID mới.
- `loadById` dùng `switchMap` để hủy GET cũ.

Nếu cần giữ bản nháp khi đổi ID, thay policy reset draft trong `loadById` bằng keyed drafts theo ID và clear theo session/tenant có chủ đích. Đừng vô tình giữ draft A trong editor B.

### 16.1. Custom detach/attach

Nếu app có custom `RouteReuseStrategy` và giữ detached handle, component/store có thể được giữ để attach lại. Một request/polling không tự pause khi view ẩn nếu owner chưa destroy. Đặt contract về `activateView`/`deactivateView` trong coordinator phù hợp; test thực tế với strategy đó.

### 16.2. Angular route injector cleanup

Một số phiên bản Angular có cấu hình tự dọn unused route injectors (ví dụ `withAutoCleanupInjectors` ở phiên bản hỗ trợ). Đây là **quyết định framework/Router và version-dependent**, không phải API của ComponentStore. Không mô tả nó như bảo đảm chung rằng cứ rời route là mọi store/provider sẽ bị xóa.

Nếu cleanup là acceptance criterion, test với đúng Angular version và custom route reuse. Đồng thời test **state reset khi logout** riêng với injector lifecycle.

## 17. Các chính sách reset initial state thường gặp

| Tình huống | Nên reset gì? | Không mặc định làm gì? |
|---|---|---|
| User bấm “Đặt lại form” | Draft và dirty flag | Không cần xóa cache server |
| Route ID đổi A→B | Selection/load/part của draft theo policy | Không tự destroy provider |
| User rời detail view | Cancel GET, reset session state nếu không giữ | Không tự rollback POST trên backend |
| Quay lại detail sau leave | Mở session mới, requestId mới | Không mặc định dùng response cũ |
| Logout/chuyển tenant | State/cache có dữ liệu thuộc user cũ | Không dựa vào component destroy tình cờ |
| HTTP 404 | `not-found` đúng ID | Không hiện như “danh sách rỗng” |
| HTTP 503 | `error` và retry | Không tự đổi thành fake ready |
| Component destroy | Effect cleanup theo owner | Không bảo đảm cache root ngoài owner bị xóa |

### 17.1. `reset` không phải “khởi tạo lại DI instance”

```ts
this.setState(createInitialOrderDetailState());
```

Dòng này chỉ thay state **trong instance hiện tại**. Constructor, DI resolution và `ngrxOnStoreInit` không chạy lại; một instance route/root vẫn là cùng một object. Không gọi `ngrxOnStateInit` thủ công để mô phỏng tạo instance.

### 17.2. Reset sau lỗi không giải phóng subscription nếu hiệu ứng còn sống

Nếu bạn chỉ `setState(initial)` trong `leaveView` nhưng không hủy HTTP/operation, response đến sau vẫn có thể patch thành `ready`. Kết hợp **cancel notification** với **correlation guard** khi nguồn kết quả có thể đến muộn; không dựa duy nhất vào reset UI.

## 18. Bảo vệ dữ liệu của nhiều user, tenant và tab

Một ComponentStore cấp root hoặc route retained có thể mang state từ người dùng trước. Chọn ba lớp bảo vệ:

1. **Identity:** entity/request keys có `tenantId`, `userId` khi domain cần; không key cache bằng mỗi orderId nếu các tenant trùng mã.
2. **Invalidation:** khi auth context đổi, clear state/cache và ngừng in-flight requests của phiên cũ.
3. **Backend authorization:** API kiểm quyền độc lập, không tin rằng client đã giấu UI là đủ.

Một ComponentStore trong root injector không tự đồng bộ giữa các browser tabs. Nếu cần cross-tab/device, dùng data layer/persistence/transport phù hợp và policy version; không suy “root singleton” là một singleton trên toàn máy hoặc toàn tổ chức.

### 18.1. Dữ liệu nhạy cảm không nên sống trong log

Không đưa raw token, full HTTP error body hoặc PII nhạy cảm vào trạng thái chỉ để debug. Dù ComponentStore không bắt buộc có global action log, dev tooling/console có thể vẫn in state nếu code chủ động log. Chuẩn hóa lỗi thành state/message an toàn; logging nghiệp vụ bền vững thuộc backend.

## 19. Unit test initial state và updaters không cần HTTP

Với class ComponentStore đơn giản, có thể test ngay bằng TestBed. Ví dụ một store bộ lọc độc lập đủ nhỏ để assertions rõ ràng.

### 19.1. Bộ lọc có initial state riêng

```ts
// filter.store.ts
import { Injectable } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';

export interface FilterState {
  query: string;
  onlyAvailable: boolean;
}

export function initialFilterState(): FilterState {
  return { query: '', onlyAvailable: false };
}

@Injectable()
export class FilterStore extends ComponentStore<FilterState> {
  readonly query = this.selectSignal(state => state.query);
  readonly onlyAvailable = this.selectSignal(
    state => state.onlyAvailable
  );

  readonly setQuery = this.updater(
    (state, query: string): FilterState => ({
      ...state, query
    })
  );

  readonly toggleAvailable = this.updater(
    (state): FilterState => ({
      ...state,
      onlyAvailable: !state.onlyAvailable
    })
  );

  reset(): void {
    this.setState(initialFilterState());
  }

  constructor() {
    super(initialFilterState());
  }
}
```

### 19.2. Test khởi tạo, update và reset

```ts
// filter.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideComponentStore } from '@ngrx/component-store';
import { FilterStore } from './filter.store';

describe('FilterStore', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideComponentStore(FilterStore)]
    });
  });

  it('có state ban đầu hợp lệ', () => {
    const store = TestBed.inject(FilterStore);

    expect(store.query()).toBe('');
    expect(store.onlyAvailable()).toBeFalse();
  });

  it('updater thay đổi giá trị cần thiết', () => {
    const store = TestBed.inject(FilterStore);

    store.setQuery('mouse');
    store.toggleAvailable();

    expect(store.query()).toBe('mouse');
    expect(store.onlyAvailable()).toBeTrue();
  });

  it('reset về initial nhưng không tạo DI instance mới', () => {
    const store = TestBed.inject(FilterStore);

    store.setQuery('monitor');
    store.reset();

    expect(store.query()).toBe('');
    expect(TestBed.inject(FilterStore)).toBe(store);
  });
});
```

Những test này không cần `provideStore()`, `createReducer` hay NgRx Effects action-based. Store hoạt động theo injector và `ComponentStore` APIs riêng.

### 19.3. Test tính bất biến của nested data

```ts
it('không mutate nested draft object', () => {
  // Giả sử OrderDetailStore đã được cung cấp với fake OrdersApi.
  const store = TestBed.inject(OrderDetailStore);
  const before = store.draft();

  store.changeDraftNote('Ghi chú mới');

  expect(store.draft().note).toBe('Ghi chú mới');
  expect(store.draft().dirty).toBeTrue();
  expect(before.note).toBe('');
  expect(store.draft()).not.toBe(before);
});
```

Đặt test này trong spec của `OrderDetailStore` có providers riêng, không trộn vào spec `FilterStore` không khai báo token `OrderDetailStore`. Nếu object có nested arrays, assert cả references bên trong khi cập nhật sâu.

## 20. Test DI scope: local instances không được rò state sang nhau

### 20.1. Hai component instances, hai FilterStores

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideComponentStore } from '@ngrx/component-store';
import { FilterStore } from './filter.store';

@Component({
  standalone: true,
  template: '',
  providers: [provideComponentStore(FilterStore)]
})
class LocalFilterHost {
  readonly filter = inject(FilterStore);
}

it('hai hosts có store riêng', () => {
  TestBed.configureTestingModule({
    imports: [LocalFilterHost]
  });

  const first = TestBed.createComponent(LocalFilterHost);
  const second = TestBed.createComponent(LocalFilterHost);

  const a = first.componentInstance.filter;
  const b = second.componentInstance.filter;

  expect(a).not.toBe(b);
  a.setQuery('A');
  expect(a.query()).toBe('A');
  expect(b.query()).toBe('');

  first.destroy();
  second.destroy();
});
```

### 20.2. Hai children, một ancestor provider

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideComponentStore } from '@ngrx/component-store';
import { FilterStore } from './filter.store';

@Component({ selector: 'app-filter-bar', standalone: true, template: '' })
class FilterBar {
  readonly filter = inject(FilterStore);
}

@Component({ selector: 'app-filter-list', standalone: true, template: '' })
class FilterList {
  readonly filter = inject(FilterStore);
}

@Component({
  standalone: true,
  imports: [FilterBar, FilterList],
  providers: [provideComponentStore(FilterStore)],
  template: `<app-filter-bar /><app-filter-list />`
})
class FilterShell {}

it('bar và list dùng cùng store từ shell', () => {
  TestBed.configureTestingModule({
    imports: [FilterShell]
  });

  const fixture = TestBed.createComponent(FilterShell);
  fixture.detectChanges();

  const bar = fixture.debugElement
    .query(By.directive(FilterBar)).componentInstance as FilterBar;
  const list = fixture.debugElement
    .query(By.directive(FilterList)).componentInstance as FilterList;

  expect(bar.filter).toBe(list.filter);
  bar.filter.setQuery('keyboard');
  expect(list.filter.query()).toBe('keyboard');

  fixture.destroy();
});
```

Test hai hướng giúp phát hiện **over-providing** ở children và **under-providing** ở ancestor. Cây injector, không phải tên class, quyết định sharing.

## 21. Test lifecycle hooks: `provideComponentStore` có vai trò thực

Để test hooks, ta dùng `LifecycleProbeStore` ở phần 9 và một host component.

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideComponentStore } from '@ngrx/component-store';
import { LifecycleProbeStore } from './order-detail-lifecycle.store';

@Component({
  standalone: true,
  providers: [provideComponentStore(LifecycleProbeStore)],
  template: ''
})
class HookHost {
  readonly store = inject(LifecycleProbeStore);
}

it('NgRx hooks chạy một lần khi store instance được tạo', () => {
  TestBed.configureTestingModule({
    imports: [HookHost]
  });

  const fixture = TestBed.createComponent(HookHost);
  const store = fixture.componentInstance.store;

  expect(store.events).toEqual(['store-init', 'state-init']);

  // Đọc state không làm constructor/hook init chạy lại.
  expect(store.selectSignal(state => state.initialized)()).toBeFalse();
  expect(store.events).toEqual(['store-init', 'state-init']);

  fixture.destroy();
});
```

**Đây là hành vi cần đối chiếu trên NgRx version của dự án.** Đặc biệt, test phân biệt **provider helper** với plain `providers: [LifecycleProbeStore]`. Plain provider có thể inject được nhưng không có cơ chế NgRx lifecycle helper gọi các interface hooks theo cùng cách.

### 21.1. Test teardown khác test reset

`store.reset()` hoặc `store.setState(initialState)` không destroy instance và không chạy lại initialization hooks. Ngược lại, `fixture.destroy()` làm component owner bị hủy; NgRx ComponentStore được cung cấp ở component được dọn theo lifecycle Angular/DI.

Nếu muốn test subscriptions thực sự bị hủy, dùng một stream có teardown hoặc HTTP mock theo phần 22, không chỉ assert state về initial.

## 22. Integration test HTTP: A → B, lỗi → retry và destroy

### 22.1. Cấu hình TestBed với HTTP backend giả

```ts
// order-detail.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideComponentStore } from '@ngrx/component-store';
import { OrderDetailStore } from './order-detail.store';

describe('OrderDetailStore HTTP', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideComponentStore(OrderDetailStore),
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

  // Các test sau thuộc describe này.
});
```

`provideHttpClientTesting()` phải đứng sau `provideHttpClient()` để thay HTTP backend trong tests. Không có server thật được gọi.

### 22.2. GET thành công cập nhật state và draft

```ts
it('load thành công cho đúng ID', () => {
  const store = TestBed.inject(OrderDetailStore);
  const http = TestBed.inject(HttpTestingController);

  store.loadById('A');

  expect(store.load().kind).toBe('loading');
  expect(store.selectedId()).toBe('A');

  const req = http.expectOne('/api/orders/A');
  expect(req.request.method).toBe('GET');

  req.flush({
    id: 'A',
    status: 'submitted',
    total: 150,
    note: 'Giao buổi chiều'
  });

  const load = store.load();
  expect(load.kind).toBe('ready');
  if (load.kind === 'ready') {
    expect(load.order.id).toBe('A');
    expect(load.order.total).toBe(150);
  }

  expect(store.draft()).toEqual({
    note: 'Giao buổi chiều',
    dirty: false
  });
});
```

### 22.3. A đang tải, chuyển B → hủy A

```ts
it('ID B mới hủy GET A và chỉ commit B', () => {
  const store = TestBed.inject(OrderDetailStore);
  const http = TestBed.inject(HttpTestingController);

  store.loadById('A');
  const requestA = http.expectOne('/api/orders/A');

  store.loadById('B');
  expect(requestA.cancelled).toBeTrue();

  const requestB = http.expectOne('/api/orders/B');
  requestB.flush({
    id: 'B',
    status: 'confirmed',
    total: 250,
    note: 'Đã xác nhận'
  });

  const load = store.load();
  expect(load.kind).toBe('ready');

  if (load.kind === 'ready') {
    expect(load.orderId).toBe('B');
    expect(load.order.id).toBe('B');
  }
  expect(store.selectedId()).toBe('B');
});
```

`requestA.cancelled` chứng minh subscription HTTP **trên client** đã bị hủy, không chứng minh backend đã rollback một mutation. Với GET detail, hủy GET không còn cần thiết là policy hợp lý.

### 22.4. 404, 503 và retry

```ts
it('404 thành not-found, HTTP tiếp theo vẫn chạy', () => {
  const store = TestBed.inject(OrderDetailStore);
  const http = TestBed.inject(HttpTestingController);

  store.loadById('missing');
  http.expectOne('/api/orders/missing').flush(
    { message: 'Not found' },
    { status: 404, statusText: 'Not Found' }
  );

  expect(store.load().kind).toBe('not-found');

  store.loadById('B');
  http.expectOne('/api/orders/B').flush({
    id: 'B', status: 'draft', total: 20, note: ''
  });

  expect(store.load().kind).toBe('ready');
});

it('503 thành error; retry cùng ID được phép', () => {
  const store = TestBed.inject(OrderDetailStore);
  const http = TestBed.inject(HttpTestingController);

  store.loadById('A');
  http.expectOne('/api/orders/A').flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(store.load().kind).toBe('error');

  store.loadById('A'); // Không bị distinctUntilChanged chặn.
  http.expectOne('/api/orders/A').flush({
    id: 'A', status: 'confirmed', total: 100, note: ''
  });

  expect(store.load().kind).toBe('ready');
});
```

Nếu `catchError` bị đặt ngoài `switchMap`, outer effect có thể complete sau 503 và test retry thất bại. Ví dụ cố ý đặt `catchError` trong inner.

### 22.5. Leave hủy request và giữ store instance

```ts
it('leaveView reset state và dừng GET đang pending', () => {
  const store = TestBed.inject(OrderDetailStore);
  const http = TestBed.inject(HttpTestingController);

  store.loadById('A');
  const req = http.expectOne('/api/orders/A');

  store.leaveView();

  expect(req.cancelled).toBeTrue();
  expect(store.load()).toEqual({ kind: 'idle' });
  expect(store.selectedId()).toBeNull();
  expect(store.draft()).toEqual({ note: '', dirty: false });

  // Cùng instance vẫn có thể dùng ở một phiên view mới.
  store.loadById('B');
  http.expectOne('/api/orders/B').flush({
    id: 'B', status: 'submitted', total: 90, note: ''
  });

  expect(store.load().kind).toBe('ready');
  expect(TestBed.inject(OrderDetailStore)).toBe(store);
});
```

### 22.6. Component owner destroy hủy GET mà không cần leave

Để test **provider lifetime thật**, tạo host có provider tại component, thay vì cấp store ở TestBed root:

```ts
import { Component, inject } from '@angular/core';
import { provideComponentStore } from '@ngrx/component-store';

@Component({
  standalone: true,
  providers: [provideComponentStore(OrderDetailStore)],
  template: ''
})
class DetailHost {
  readonly store = inject(OrderDetailStore);
}

describe('component owner teardown', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [DetailHost],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('destroy component kéo theo hủy inner HTTP', () => {
    const fixture = TestBed.createComponent(DetailHost);
    const http = TestBed.inject(HttpTestingController);
    const store = fixture.componentInstance.store;

    store.loadById('A');
    const req = http.expectOne('/api/orders/A');

    fixture.destroy();

    expect(req.cancelled).toBeTrue();
    http.verify({ ignoreCancelled: true });
  });
});
```

Test nằm trong một `describe` **cấu hình riêng** với component-scoped provider; không cấu hình lại `TestBed` sau khi services của suite khác đã được inject và TestBed đã freeze. Đáng chú ý, suite này **không cấp `OrderDetailStore` ở root**; chính `DetailHost` sở hữu store cần kiểm teardown.

Test chứng minh owner cleanup phía Angular/NgRx ở **component**. Nó không chứng minh route injector bị destroy khi rời URL nếu store cấp ở `Route.providers`.

## 23. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| `NullInjectorError: MyStore` | Chưa có provider ở subtree đúng | Cấp `provideComponentStore` ở owner phù hợp |
| Hai editor sửa chung một draft | Store ở root hoặc parent quá rộng | Cấp riêng mỗi editor |
| Toolbar đổi query, list không đổi | Mỗi child có provider store riêng | Cấp một provider ở parent chung |
| Hook `ngrxOnStoreInit` không chạy | Dùng plain provider thay vì helper | Dùng `provideComponentStore` và test |
| Hook init không chạy lại khi URL đổi | Instance còn sống, hook không phải route event | Theo dõi `paramMap` và gọi method |
| `selectSignal` lỗi khi đọc | State chưa được initialize | Dùng `super(initialState)` hoặc init trước khi đọc |
| Store quay lại route còn dữ liệu cũ | Injector/store được giữ hoặc root scope | Reset/session policy có chủ đích |
| Rời route nhưng GET vẫn chạy | Route injector/component detach chưa destroy | Explicit leave/cancel hoặc owner phù hợp |
| GET A ghi đè B | Không switch/correlation guard | `switchMap` và check generation/requestId |
| Bấm retry sau HTTP 500 không chạy | `catchError` ngoài outer effect | Catch lỗi ở inner |
| Retry cùng ID bị bỏ | Dedup trigger không phân biệt retry | Bỏ `distinctUntilChanged` trên command hoặc force flag |
| Data hiển thị sau `leaveView` | Reset state nhưng không cancel/guard request cũ | Notifier emission + generation |
| `takeUntil` không hủy khi chỉ complete notifier | `takeUntil` cần `next` | Phát `next` ở leave event |
| Tự `subscribe` HTTP trong `tap` | Inner không do outer quản lý | Return Observable từ `switchMap` |
| Component-scoped test dùng `TestBed.inject` không thấy store | TestBed root không phải component injector | Lấy store từ fixture.componentInstance |
| Root store còn dữ liệu user A sau login B | Không reset theo auth context | Session reset/invalidate + authorization |
| Component destroy nhưng root store còn | Root injector có vòng đời rộng hơn | Không nhầm component vs root lifetime |
| Route provider dùng trong guard không thấy | Provider đặt ở component chưa được tạo | Dời shared owner tới route/data service |
| `setState` thiếu field làm mất dữ liệu | Thay full state bằng partial | Dùng `patchState`/updater đúng mục đích |
| Mutation nested object làm selector stale | Không copy nested state | Updater immutable và test references |
| Coi ComponentStore là global NgRx Store | Không có action/reducer registration bắt buộc | Chọn mô hình theo workflow/observability |
| Coi client HTTP abort là server rollback | Hiểu sai cancellation | API idempotency/trạng thái backend |
| Dùng root provider để đồng bộ browser tabs | DI scope chỉ trong app runtime | Có transport/persistence riêng |
| Chỉ test state, không test provider scope | Không bắt được sharing/isolation bug | Test two hosts vs two children |

### 23.1. Trình tự điều tra một bug “quay lại mà state sai”

```text
User trở lại /orders/B, UI hiển thị A
               |
        Cùng store instance cũ?
           /           \
         Có            Không
         |               |
  Route injector      Initial state có sai?
  còn được giữ?
         |
  paramMap đã phát B?
         |
  loadById(B) đã được trigger?
         |
  switchMap hủy GET A?
         |
  generation/ID guard còn hiệu lực?
         |
  load/draft bị mutation hay response muộn?
         |
  Template đọc đúng Signal/selector?
```

Đừng thêm `setTimeout`, ép `detectChanges()` hoặc reload toàn trang trước khi xác định **state source, provider owner và request nào đã cập nhật dữ liệu**.

## 24. Bài tập thực hành

### Bài A — Thiết kế state ban đầu

Màn hình chi tiết phiếu hỗ trợ có các trạng thái: chưa chọn, đang tải, đã tải, không tìm thấy và lỗi. Ngoài ra có ô ghi chú đang chỉnh sửa. Hãy tạo một `TicketDetailState` type và initial state, bảo đảm không có hai cờ `isLoading` và `hasError` mâu thuẫn. Giải thích vì sao initial state nên là factory.

<details>
<summary>Đáp án bài A</summary>

```ts
interface Ticket {
  id: string;
  title: string;
  note: string;
}

type TicketLoad =
  | { kind: 'idle' }
  | { kind: 'loading'; id: string; requestId: number }
  | { kind: 'ready'; id: string; requestId: number; ticket: Ticket }
  | { kind: 'not-found'; id: string; requestId: number }
  | { kind: 'error'; id: string; requestId: number; message: string };

interface TicketDetailState {
  load: TicketLoad;
  draft: { note: string; dirty: boolean };
}

function createInitialTicketDetailState(): TicketDetailState {
  return {
    load: { kind: 'idle' },
    draft: { note: '', dirty: false }
  };
}
```

Một union bảo đảm `ready` có `ticket`, `error` có `message`, và `idle` không phải mang các cờ mâu thuẫn. Factory tạo object `load/draft` mới cho mỗi instance và mỗi lần reset; ComponentStore/updater vẫn phải dùng immutable updates.

</details>

### Bài B — Chọn provider cho ba nhu cầu

Ứng dụng có hai dialog sửa đơn mở cùng lúc, một bộ lọc chia sẻ giữa list và toolbar cùng một route, và một giỏ hàng cần xuất hiện ở header/checkout. Hãy chọn provider owner cho từng state. Điều gì xảy ra nếu mỗi child list/toolbar đều có `providers:[provideComponentStore(FilterStore)]`?

<details>
<summary>Đáp án bài B</summary>

- Draft mỗi dialog: cấp `DraftStore` tại **mỗi dialog component**, để hai instances không ghi chồng nhau.
- Filter list/toolbar: cấp **một** `FilterStore` tại parent shell hoặc parent route, để hai child inject cùng instance.
- Giỏ hàng header/checkout: root hoặc shared owner bao phủ nhiều route, có logout/reset/persistence policy theo yêu cầu.

Nếu list và toolbar đều cấp provider của cùng `FilterStore`, mỗi child có thể nhận **instance riêng**. Bấm lọc ở toolbar không thay được filter mà list đang đọc. Giải pháp là chuyển provider lên ancestor chung và xóa providers trùng ở children.

</details>

### Bài C — Vì sao lifecycle hook không chạy?

Một `TicketStore extends ComponentStore<TicketState> implements OnStoreInit`, có `ngrxOnStoreInit()` gọi `load()`. Component khai báo `providers: [TicketStore]`. Test thấy class inject được nhưng hook không được gọi theo mong đợi. Hãy giải thích, sửa provider, và nêu khi nào hook chạy lại.

<details>
<summary>Đáp án bài C</summary>

`providers: [TicketStore]` chỉ cung cấp class token theo Angular DI thông thường. NgRx ComponentStore dùng helper `provideComponentStore(TicketStore)` để wiring lifecycle hooks `ngrxOnStoreInit/ngrxOnStateInit`.

```ts
@Component({
  providers: [provideComponentStore(TicketStore)]
})
class TicketPage {}
```

Hook chạy theo **lượt khởi tạo instance từ provider/helper**, không tự chạy mỗi lần Router đổi URL trong cùng component/injector. Nếu ID route có thể đổi, nghe `paramMap` và gọi `store.loadById(id)`; không dựa vào hook để xử lý mọi route activation. Test actual provider bằng TestBed thay vì giả định.

</details>

### Bài D — Race, rời view và retry

Cho store giữ `load.kind` và `generation`, effect dùng `switchMap`. Timeline:

```text
t0 loadById('A') -> GET A (g1)
t1 loadById('B') -> A unsubscribe, GET B (g2)
t2 leaveView() -> B unsubscribe, state về idle (g3)
t3 một result B/g2 bị đẩy vào từ nguồn bên ngoài
t4 loadById('B') -> GET B mới (g4)
t5 HTTP 503, user bấm Retry B
```

Hãy mô tả state đúng sau t2/t3 và vị trí `catchError` cần đặt. Nếu component được custom Router strategy detach mà không destroy, làm sao dừng GET ở t2?

<details>
<summary>Đáp án bài D</summary>

Sau t2 state là `idle`, selection null và draft được reset theo policy. Một result B/g2 ở t3 phải bị bỏ vì thế hệ hiện hành là g3 (và state không còn pending B). Ở t4 phải tạo g4; nếu sau đó 503, state chuyển sang `error` và một lần Retry mới dùng generation tiếp theo.

`catchError` đặt **bên trong Observable HTTP thuộc `switchMap`** để một lần lỗi không complete outer effect. `leaveView` phát `stopCurrentRequest$.next()` và tăng generation; chỉ reset state mà không cancel/guard thì result cũ có thể được commit lại.

Nếu component bị **detach** nhưng không destroy, không phụ thuộc `ngOnDestroy` để dừng GET. Một coordinator/route activation contract phải gọi `leaveView` khi view không còn active theo policy, đồng thời kiểm navigation thành công để không xóa dữ liệu khi guard từ chối.

</details>

## 25. Checklist trước khi chọn initial state và provider

**Định nghĩa state**

- [ ] State source có type rõ, tránh nhiều boolean mâu thuẫn?
- [ ] Initial state biểu diễn “chưa tải” bằng `idle` chứ không dùng entity giả?
- [ ] Có initial-state factory cho nested objects/arrays cần tách instance?
- [ ] URL là nguồn ID thì store có nhận thay đổi `paramMap`?
- [ ] Draft chưa lưu được tách khỏi dữ liệu backend đã commit?
- [ ] State dẫn xuất được tạo bằng selectors/Signals thay vì writable copy?

**ComponentStore API**

- [ ] Constructor gọi `super(initialState)` hoặc có kế hoạch `setState` trước khi đọc?
- [ ] `setState` chỉ dùng cho full replacement; `patchState` cho partial?
- [ ] `updater` là phép chuyển đổi thuần, không mutate state cũ?
- [ ] `select`/`selectSignal` dùng đúng consumer RxJS/OnPush?
- [ ] Effect dùng HTTP Observable do gateway trả, không nested subscribe?
- [ ] `catchError` đặt trong inner để stream còn nhận command sau lỗi?

**Provider và sharing**

- [ ] Có một owner nhỏ nhất phục vụ đủ consumer?
- [ ] Component local dùng `providers:[provideComponentStore(Store)]` nếu cần hooks?
- [ ] Hai dialogs cần độc lập có mỗi dialog một provider?
- [ ] Toolbar/list cần chia sẻ có một provider tại ancestor chung?
- [ ] Root provider chỉ được chọn khi thật sự cần dùng xuyên route?
- [ ] Không vô tình shadow root store ở component con?
- [ ] Guard/resolver có thấy store theo injector nơi nó chạy?
- [ ] Có phân biệt NgRx ComponentStore với global NgRx Store action/reducer?

**Lifecycle và request**

- [ ] `ngrxOnStoreInit` và `ngrxOnStateInit` được wiring qua `provideComponentStore`?
- [ ] Không coi lifecycle hook là sự kiện page entered/left?
- [ ] Có phân biệt component destroy, route injector cache và request lifetime?
- [ ] Nếu custom reuse/detach, có active/inactive policy riêng?
- [ ] Khi ID A→B, `switchMap` hủy HTTP cũ?
- [ ] Khi leave, notifier thực sự `next` và generation/requestId bị invalidate?
- [ ] Retry cùng ID có thể tạo một request mới và không bị dedup chặn?
- [ ] Khi logout/chuyển tenant, state và cache cũ được reset/invalidate?
- [ ] Hiểu client HTTP abort không chứng minh backend rollback command?

**Kiểm thử**

- [ ] Unit test initial state/updater và nested immutability?
- [ ] Test hai component instances có **hai store riêng**?
- [ ] Test hai children của một shell có **cùng store**?
- [ ] Test NgRx hooks bằng `provideComponentStore` đúng scope?
- [ ] Test A→B cancellation bằng `HttpTestingController.cancelled`?
- [ ] Test HTTP 404/503 → retry và stream tiếp tục hoạt động?
- [ ] Test `leaveView` reset và re-enter **cùng store instance**?
- [ ] Test component owner destroy dừng GET?
- [ ] Nếu cần route cleanup, có integration test đúng Router version và reuse policy?

**Ghi nhớ:** một ComponentStore được thiết kế tốt bắt đầu từ **state ban đầu hợp lệ**, phân biệt source/derived/draft và định nghĩa **owner của instance**. `super(initialState)` làm state sẵn sàng; `updater` đảm bảo cập nhật có nghĩa; `select`/`selectSignal` đưa read model tới OnPush; `effect` điều phối Observable theo vòng đời store. `provideComponentStore` đặc biệt quan trọng khi muốn dùng `ngrxOnStoreInit` và `ngrxOnStateInit`. Cuối cùng, **provider lifetime không tự đồng nghĩa với view active lifetime**: ngay cả khi một store còn sống, request có thể phải hủy và state theo phiên phải reset có chủ đích.

---

### Tài liệu tham khảo

- [NgRx — ComponentStore](https://ngrx.io/guide/component-store): khái niệm, API quản lý state cục bộ.
- [NgRx — ComponentStore initialization](https://ngrx.io/guide/component-store/initialization): initial state, `provideComponentStore` và hooks.
- [NgRx — ComponentStore lifecycle](https://ngrx.io/guide/component-store/lifecycle): `OnStoreInit`, `OnStateInit` và teardown.
- [NgRx — ComponentStore effect](https://ngrx.io/guide/component-store/effect): effect, RxJS pipeline và hủy khi store destroy.
- [NgRx — ComponentStore selection](https://ngrx.io/guide/component-store/read): `select` và dữ liệu dẫn xuất.
- [Angular — Dependency injection](https://angular.dev/guide/di): providers, injection context, scopes.
- [Angular — Hierarchical DI](https://angular.dev/guide/di/hierarchical-dependency-injection): element/environment injectors.
- [Angular — Route API](https://angular.dev/api/router/Route): route providers và injector scope.
- [Angular — Customizing route behavior](https://angular.dev/guide/routing/customizing-route-behavior): reuse, detach và lifetime.
- [Angular — Signals](https://angular.dev/guide/signals): computed signals và OnPush.
- [Angular — Testing HTTP](https://angular.dev/guide/http/testing): `HttpTestingController`, hủy request phía client.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `catchError`, `takeUntil`.
