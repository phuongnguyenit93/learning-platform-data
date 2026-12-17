# Đánh giá NgRx Store, SignalStore, ComponentStore và service theo nhu cầu

Một ứng dụng Angular có thể giữ trạng thái bằng vài `signal()` trong component, một service dùng `BehaviorSubject`, một `ComponentStore` cho từng màn hình, một `SignalStore` cho feature, hoặc một `NgRx Store` với action, reducer, selector và effect. Những lựa chọn này đều có thể làm ứng dụng hoạt động đúng. Vấn đề kiến trúc không phải **công nghệ nào “mạnh nhất”**, mà là **ai sở hữu trạng thái, ai có thể thay đổi nó, cần chia sẻ tới đâu, luồng bất đồng bộ phức tạp thế nào, và chi phí vận hành có xứng đáng không**.

Bài thuộc chương **Di trú và kiến trúc** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi chúng ta tổ chức trạng thái và luồng sự kiện bằng **Angular Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Mục tiêu là có một quy trình đánh giá có thể kiểm chứng trước khi chọn công cụ, đồng thời có cách chuyển dần mà vẫn giữ hành vi đúng.

> **Nguyên tắc:** Trước khi chọn Store, hãy xác định *trạng thái nào thật sự cần lưu* và *vòng đời của nó*. Không nên đưa mọi biến trong component vào global state chỉ vì dự án đã cài NgRx, cũng không nên thay tất cả RxJS bằng Signals khi luồng vẫn cần debounce, cancellation, retry hoặc kết hợp nhiều nguồn bất đồng bộ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **state cục bộ, feature state, shared application state, server state và derived state**.
2. So sánh Angular service, NgRx ComponentStore, NgRx SignalStore và NgRx Store trên các tiêu chí cụ thể: phạm vi, vòng đời, quyền ghi, bất đồng bộ, tổ chức code và khả năng quan sát.
3. Chọn mô hình phù hợp cho những ca điển hình như form nhập nháp, danh sách phân trang, giỏ hàng nhiều trang và quy trình nghiệp vụ nhiều bước.
4. Hiểu cách Signals cùng RxJS hoạt động trong từng lựa chọn, đặc biệt với `HttpClient`, `switchMap`, `toSignal` và `rxMethod`.
5. Thiết kế thí nghiệm và test để bảo đảm không mất trạng thái, gửi HTTP trùng, nhận response cũ hoặc hủy sai request trong quá trình di trú.
6. Lập quyết định kiến trúc có tiêu chí, đánh đổi, phạm vi triển khai và điều kiện quay lại rõ ràng.

## 1. Phân loại trạng thái trước khi so sánh thư viện

Không phải dữ liệu nào xuất hiện trong ứng dụng cũng nên được đưa vào store.

| Loại trạng thái | Ví dụ | Phạm vi thường hợp lý | Lưu ý |
| --- | --- | --- | --- |
| **UI local** | Dialog đang mở, tab đang chọn, input nháp | Component hoặc feature | Thường đơn giản với `signal`/`computed` |
| **Derived** | Tổng tiền từ giỏ hàng, số đơn đã lọc | Không lưu bản sao nếu tính được từ nguồn chuẩn | Dùng `computed` hoặc selector |
| **Feature state** | Bộ lọc, phân trang, loading/error của catalog | Một route, một vùng tính năng | Có thể dùng service, ComponentStore hoặc SignalStore |
| **Shared application state** | Session, quyền truy cập đã chuẩn hóa, giỏ hàng nhiều màn hình | Nhiều feature, cần quy tắc sở hữu | Có thể là NgRx Store hoặc store/service dùng chung |
| **Server state** | Dữ liệu trả từ API, phiên bản, thời gian tải gần nhất | Cache/feature store theo nhu cầu | Backend thường là nguồn sự thật cuối cùng |
| **Workflow state** | Duyệt đơn: draft → submitted → approved | Nhiều bước/sự kiện có quy tắc chuyển | Cần test trạng thái và audit phù hợp |
| **URL state** | `?q=angular&page=2` | Router, có thể đồng bộ với feature | Phải quyết định URL hay feature state là nguồn chuẩn |

Ví dụ, `totalPrice` có thể được suy ra bằng một `computed`. Nếu lưu cả `cartItems` lẫn `totalPrice` dưới dạng writable state, hai nơi sẽ có nguy cơ lệch nhau khi một nhánh quên cập nhật.

```ts
import { computed, signal } from '@angular/core';

interface CartLine {
  productId: string;
  quantity: number;
  unitPrice: number;
}

const lines = signal<CartLine[]>([]);
const total = computed(() =>
  lines().reduce(
    (sum, line) => sum + line.quantity * line.unitPrice,
    0,
  ),
);
```

Ngược lại, kết quả HTTP chứa giá bán mới, phiên bản bản ghi và quyền sửa không thể chỉ được “tính lại” từ UI. Cần một luồng cập nhật dữ liệu phía server và chính sách cache/invalidation rõ ràng.

### Năm câu hỏi cần trả lời trước tiên

1. **Ownership:** Ai là người có quyền ghi? Component, feature facade, reducer, effect hay backend?
2. **Scope:** Ai phải đọc được? Một component, một route, nhiều feature hay toàn ứng dụng?
3. **Lifetime:** State tồn tại đến khi nào? Destroy component, rời route, logout hay reload trang?
4. **Transition:** Có bao nhiêu sự kiện, điều kiện, trạng thái bất hợp lệ hoặc request cạnh tranh?
5. **Observability:** Có cần ghi lịch sử action, trace quy trình và điều tra lỗi xảy ra trên nhiều feature không?

Nếu chưa trả lời các câu này, việc chọn thư viện thường là quyết định theo sở thích cá nhân hơn là theo kiến trúc.

## 2. Nhìn nhanh bốn lựa chọn

| Tiêu chí | Angular service quản lý state | NgRx ComponentStore | NgRx SignalStore | NgRx Store |
| --- | --- | --- | --- | --- |
| Cấu trúc chính | Class service, `signal`/`computed` hoặc `Subject`/Observable | Class store, `state`, `updater`, `selector`, `effect` | Store ghép feature bằng `withState`, `withComputed`, `withMethods`, ... | Action, reducer, selector, effect, state tree |
| Cơ chế đọc phổ biến | Signal hoặc Observable | Observable selectors; có API interop Signal theo phiên bản | Signal và computed Signal | Selectors, Observable và các API Signal interop theo phiên bản |
| Cơ chế cập nhật | Phương thức tự định nghĩa gọi `set/update/next` | `updater` và `effect` | Method + `patchState`; `rxMethod` cho RxJS | Dispatch action → reducer/effect |
| Phạm vi | Theo nơi provide service | Theo nơi provide store | Theo cấu hình provide/store scope | Theo root/feature registration |
| Bất đồng bộ | Tự thiết kế pipeline RxJS và vòng đời | Có `effect` để điều phối Observable | Có thể dùng `rxMethod` cùng RxJS | Effects tách side effects khỏi reducer |
| Debug sự kiện | Tự log/test | Trace theo phương thức, cần instrumentation | Trace theo method/state và tooling phù hợp | Rõ action/reducer/effect; hệ sinh thái DevTools mạnh |
| Mẫu code/quy ước | Linh hoạt nhất | Có quy ước state/updater/effect | Có quy ước feature composable, Signal-first | Quy ước chặt nhất với action/reducer |
| Chi phí ban đầu | Thấp cho ca đơn giản | Vừa | Vừa | Cao hơn với feature nhỏ |
| Phù hợp tiêu biểu | UI local, feature nhỏ | Feature có nhiều luồng RxJS cần class store | Feature muốn state Signal và tổ chức method/feature | Nhiều feature cần shared workflow, action trace và quy tắc nhất quán |

**Không có cột nào tự động tốt nhất cho mọi ca.** NgRx Store có thể quản lý một state rất nhỏ nhưng tốn thêm cấu trúc; service có thể quản lý quy trình lớn nhưng khi nhiều người được quyền ghi, việc truy vết trở nên khó. ComponentStore và SignalStore có nhiều vùng sử dụng giao nhau, nhưng cách tổ chức API và đường đọc state khác nhau.

Tên “service” trong bảng có nghĩa là **service có trạng thái**, không phải service API đơn thuần. Trong tất cả giải pháp vẫn có thể dùng một `ProductApi` chỉ đảm trách `HttpClient` và không sở hữu state.

## 3. Phạm vi DI quan trọng không kém tên công nghệ

Một service hoặc store chỉ có tính “toàn cục” nếu được tạo và giữ ở phạm vi dùng chung tương ứng. Angular DI cho phép provide ở nhiều vị trí.

```ts
// Service co the duoc share trong root injector.
@Injectable({ providedIn: 'root' })
export class SessionService {
  readonly userId = signal<string | null>(null);
}

// Store/service nay chi song trong pham vi instance component.
@Component({
  selector: 'app-catalog-page',
  standalone: true,
  providers: [CatalogComponentStore],
  template: '<p>Catalog</p>',
})
export class CatalogPageComponent {}
```

Nếu hai component cùng khai báo `providers: [CatalogComponentStore]` thì mỗi component có thể có **store instance khác nhau**. Với SignalStore, bạn cũng có thể cung cấp một store ở phạm vi root hoặc component tùy cấu hình. NgRx Store tổ chức state tree ở các root/feature đã đăng ký, nhưng quyền truy cập và vòng đời feature vẫn cần được định nghĩa.

Hệ quả của việc chọn sai scope:

- State local bị provide ở root nên giữ dữ liệu lâu hơn vòng đời màn hình.
- Hai component mong muốn chung filter nhưng mỗi nơi có store riêng.
- Hai store instance cùng tải một endpoint, tạo HTTP trùng.
- Cache chứa dữ liệu user cũ vẫn sống sau khi logout.
- Dialog dùng state global và ảnh hưởng một dialog khác mở đồng thời.

Do đó, trước khi chọn công nghệ, hãy ghi rõ: **“Một state instance cho mỗi thứ gì?”** — mỗi component, mỗi route, mỗi feature hay mỗi phiên người dùng?

## 4. Angular service: bắt đầu đơn giản, giữ quyền ghi rõ ràng

Angular service kết hợp Signals và RxJS thường phù hợp khi logic nhỏ, ít người ghi và không có yêu cầu audit action phức tạp. Một API service lấy dữ liệu, còn state service giữ trạng thái UI.

Giả sử một trang catalog có ô tìm kiếm và danh sách sản phẩm; chỉ một request mới nhất được phép cập nhật UI.

### Service minh họa

```ts
// product-api.ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

export interface Product {
  id: number;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products', {
      params: new HttpParams().set('q', query),
    });
  }
}
```

Phần quản lý state có thể dùng Signal cho dữ liệu đồng bộ và RxJS để xử lý cancellation:

```ts
// catalog-state.service.ts
import {
  computed,
  inject,
  Injectable,
  OnDestroy,
  signal,
} from '@angular/core';
import { Subscription } from 'rxjs';
import { Product, ProductApi } from './product-api';

type Status = 'idle' | 'loading' | 'success' | 'error';

@Injectable()
export class CatalogStateService implements OnDestroy {
  private readonly api = inject(ProductApi);
  private active?: Subscription;
  private generation = 0;

  private readonly _items = signal<Product[]>([]);
  private readonly _status = signal<Status>('idle');
  private readonly _error = signal<string | null>(null);

  readonly items = this._items.asReadonly();
  readonly status = this._status.asReadonly();
  readonly error = this._error.asReadonly();
  readonly loading = computed(() => this._status() === 'loading');
  readonly count = computed(() => this._items().length);

  search(query: string): void {
    const id = ++this.generation;
    this.active?.unsubscribe();

    if (!query.trim()) {
      this._items.set([]);
      this._status.set('idle');
      this._error.set(null);
      return;
    }

    this._status.set('loading');
    this._error.set(null);

    this.active = this.api.search(query.trim()).subscribe({
      next: items => {
        if (id !== this.generation) return;
        this._items.set(items);
        this._status.set('success');
      },
      error: () => {
        if (id !== this.generation) return;
        this._status.set('error');
        this._error.set('Không tải được sản phẩm');
      },
    });
  }

  ngOnDestroy(): void {
    ++this.generation;
    this.active?.unsubscribe();
  }
}
```

Component dùng:

```ts
@Component({
  selector: 'app-catalog',
  standalone: true,
  providers: [CatalogStateService],
  template: `
    @if (state.loading()) { <p>Đang tải...</p> }
    <p>Có {{ state.count() }} sản phẩm</p>
  `,
})
export class CatalogComponent {
  readonly state = inject(CatalogStateService);
}
```

Ở ví dụ này, service được tạo cho **mỗi instance CatalogComponent**, nên `ngOnDestroy` dọn request khi component mất. `generation` ngăn callback của yêu cầu cũ ghi vào state của yêu cầu mới. Nếu chọn provide service ở root, phải thiết kế **chính sách dọn state theo phiên và logout**; không thể dựa vào component destroy để gọi `ngOnDestroy` của root service.

**Ưu điểm:** ít lớp, dễ đọc, có thể trích xuất phương thức nghiệp vụ rõ ràng và test bằng `HttpTestingController`.

**Hạn chế:** khi số lượng lệnh và các luồng cạnh tranh tăng, việc quản lý `Subscription`, identity, log trạng thái và thứ tự side effect hoàn toàn do đội phát triển tự đặt quy ước. Một vài service lớn chứa hàng chục `Subject` và nhiều `subscribe` thủ công có thể khiến quyền ghi thiếu minh bạch.

### Khi nào nên giữ service?

Giữ service khi state có một hoặc rất ít người ghi, vòng đời ngắn, không cần action log hay coordination giữa nhiều feature, và các chuyển đổi trạng thái có thể diễn giải bằng vài phương thức. **Không phải có HTTP là buộc phải dùng NgRx.**

## 5. NgRx ComponentStore: feature state với RxJS có cấu trúc

`@ngrx/component-store` cung cấp một cách tổ chức state theo **class**. Cơ chế thường gặp gồm:

- `ComponentStore<State>` giữ state của một instance.
- `updater` tạo điểm cập nhật đồng bộ có tên.
- `select` và, ở phiên bản hỗ trợ, `selectSignal` tạo dữ liệu đọc/suy ra.
- `effect` kết nối event/Observable với công việc bất đồng bộ.

Một ví dụ tương đương cho catalog:

```ts
// catalog.component-store.ts
import { inject, Injectable } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import {
  catchError,
  EMPTY,
  Observable,
  switchMap,
  tap,
} from 'rxjs';
import { Product, ProductApi } from './product-api';

interface CatalogState {
  query: string;
  items: Product[];
  status: 'idle' | 'loading' | 'success' | 'error';
  error: string | null;
}

const initialState: CatalogState = {
  query: '',
  items: [],
  status: 'idle',
  error: null,
};

@Injectable()
export class CatalogComponentStore
  extends ComponentStore<CatalogState> {
  private readonly api = inject(ProductApi);

  readonly items = this.selectSignal(state => state.items);
  readonly loading = this.selectSignal(
    state => state.status === 'loading',
  );

  readonly begin = this.updater((state, query: string) => ({
    ...state,
    query,
    status: 'loading' as const,
    error: null,
  }));

  readonly succeed = this.updater((state, items: Product[]) => ({
    ...state,
    items,
    status: 'success' as const,
  }));

  readonly fail = this.updater((state, message: string) => ({
    ...state,
    status: 'error' as const,
    error: message,
  }));

  readonly search = this.effect((queries$: Observable<string>) =>
    queries$.pipe(
      switchMap(query => {
        this.begin(query);
        return this.api.search(query).pipe(
          tap(items => this.succeed(items)),
          catchError(() => {
            this.fail('Không tải được sản phẩm');
            return EMPTY;
          }),
        );
      }),
    ),
  );

  constructor() {
    super(initialState);
  }
}
```

Component có thể `providers: [CatalogComponentStore]` và gọi `store.search('angular')` cho yêu cầu mới. `switchMap` hủy subscription HTTP cũ trước khi chạy nhánh mới; `begin(query)` nằm **bên trong projection** để loading của nhánh mới không bị teardown của nhánh cũ ghi sai. Trong ví dụ không có `finalize` nào tắt Boolean chung.

ComponentStore phù hợp khi feature có nhiều stream RxJS, nhiều updater và muốn gom logic vào một class với state rõ ràng. Nó **không bắt buộc** dùng cho một state chỉ có `isOpen` và vài phép tính từ `computed`.

> **Lưu ý phiên bản:** API `selectSignal` thuộc các phiên bản ComponentStore hiện đại; dự án đang dùng phiên bản cũ có thể sử dụng `select(...)` trả Observable và `AsyncPipe`. Khi di trú, xác minh package version được hỗ trợ trước khi sao chép ví dụ.

## 6. NgRx SignalStore: Signal-first, ghép state và hành vi theo feature

`@ngrx/signals` cung cấp mô hình store dựa trên Signals với các feature như `withState`, `withComputed` và `withMethods`. Nó phù hợp khi muốn component đọc state qua Signal, có quy ước patch/method rõ ràng, và vẫn dùng RxJS ở ranh giới bất đồng bộ.

Ví dụ dùng `rxMethod` để xử lý chuỗi truy vấn và hủy request cũ. `rxMethod` nằm ở `@ngrx/signals/rxjs-interop`.

```ts
// catalog.signal-store.ts
import { computed, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  EMPTY,
  pipe,
  switchMap,
  tap,
} from 'rxjs';
import { Product, ProductApi } from './product-api';

interface CatalogState {
  query: string;
  items: Product[];
  status: 'idle' | 'loading' | 'success' | 'error';
  error: string | null;
}

const initialState: CatalogState = {
  query: '',
  items: [],
  status: 'idle',
  error: null,
};

export const CatalogSignalStore = signalStore(
  withState(initialState),

  withComputed(({ items, status }) => ({
    count: computed(() => items().length),
    loading: computed(() => status() === 'loading'),
  })),

  withMethods(store => {
    const api = inject(ProductApi);

    return {
      clear() {
        patchState(store, {
          query: '',
          items: [],
          status: 'idle',
          error: null,
        });
      },

      search: rxMethod<string>(
        pipe(
          distinctUntilChanged(),
          switchMap(query => {
            patchState(store, {
              query,
              status: 'loading',
              error: null,
            });

            return api.search(query).pipe(
              tap(items =>
                patchState(store, {
                  items,
                  status: 'success',
                }),
              ),
              catchError(() => {
                patchState(store, {
                  status: 'error',
                  error: 'Không tải được sản phẩm',
                });
                return EMPTY;
              }),
            );
          }),
        ),
      ),
    };
  }),
);
```

Khi provide ở component, mỗi component có một instance:

```ts
import { Component, inject } from '@angular/core';
import { CatalogSignalStore } from './catalog.signal-store';

@Component({
  selector: 'app-catalog-signals',
  standalone: true,
  providers: [CatalogSignalStore],
  template: `
    <button (click)="catalog.search('angular')">Tải</button>
    @if (catalog.loading()) { <p>Đang tải...</p> }
    <p>Có {{ catalog.count() }} sản phẩm.</p>
  `,
})
export class CatalogSignalsComponent {
  readonly catalog = inject(CatalogSignalStore);
}
```

Điểm cần nắm:

- Component đọc `items()`, `count()`, `loading()` như Signals. Derived state không cần thêm bản sao writable.
- `patchState` cung cấp một điểm cập nhật theo store; tránh mutate array/object tại chỗ.
- `rxMethod` tạo cầu nối đến RxJS để xử lý nguồn input có thể phát nhiều lần.
- `switchMap` vẫn quyết định cancellation; **SignalStore tự nó không thay mọi toán tử RxJS**.
- Cùng một store có thể có nhiều phương thức độc lập; cần quyết định hành vi khi chúng cùng cập nhật state.
- Phạm vi provide ảnh hưởng khả năng chia sẻ dữ liệu tương tự service/ComponentStore.

**Điểm cần làm rõ trong code sản phẩm:** `distinctUntilChanged` trong ví dụ hoạt động trên chuỗi lần gọi `search` của cùng một `rxMethod`. Nếu vừa `clear()` rồi gọi lại query cũ và nghiệp vụ phải bắt buộc tải lại, cần có hành vi refresh riêng hoặc điều chỉnh cơ chế lọc trùng. Không để một toán tử lọc trùng trở thành quy tắc cache ngầm.

SignalStore phù hợp khi nhóm đã dùng Signals rộng rãi, thích tổ chức logic thành các feature store có method và state rõ ràng, và cần mở rộng tính năng như entity management, hooks hoặc custom features. Với các API mở rộng, hãy đối chiếu phiên bản NgRx đang cài thay vì giả định mọi bản đều có cùng feature/kiểu.

## 7. NgRx Store: action, reducer, selector và effect khi cần phối hợp rộng

`@ngrx/store` mô hình hóa những thay đổi được phát qua **action**, state thay đổi qua **reducer thuần**, dữ liệu đọc qua **selector**, và side effect bên ngoài reducer được tổ chức qua **NgRx Effects**.

Một use case có nhiều feature cùng quan tâm tới cùng một sự kiện có thể hưởng lợi từ action trace: ví dụ người dùng xác nhận đơn hàng, giỏ hàng được xóa, tồn kho được tải lại và màn hình thanh toán chuyển trạng thái. Việc có tên action và reducer giúp giải thích *sự kiện nào gây thay đổi gì*.

### Action và reducer mẫu

```ts
// catalog.store.ts
import {
  createActionGroup,
  createFeature,
  createReducer,
  on,
  props,
} from '@ngrx/store';
import { Product } from './product-api';

export const CatalogActions = createActionGroup({
  source: 'Catalog',
  events: {
    Search: props<{ query: string }>(),
    'Search Succeeded': props<{
      query: string;
      items: Product[];
    }>(),
    'Search Failed': props<{
      query: string;
      message: string;
    }>(),
  },
});

export interface CatalogState {
  query: string;
  items: Product[];
  status: 'idle' | 'loading' | 'success' | 'error';
  error: string | null;
}

const initialState: CatalogState = {
  query: '',
  items: [],
  status: 'idle',
  error: null,
};

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: createReducer(
    initialState,

    on(CatalogActions.search, (state, { query }) => ({
      ...state,
      query,
      status: 'loading' as const,
      error: null,
    })),

    on(CatalogActions.searchSucceeded, (state, { query, items }) =>
      state.query === query
        ? { ...state, items, status: 'success' as const }
        : state,
    ),

    on(CatalogActions.searchFailed, (state, { query, message }) =>
      state.query === query
        ? {
            ...state,
            status: 'error' as const,
            error: message,
          }
        : state,
    ),
  ),
});
```

Các nhánh success/failure trong ví dụ có kiểm tra `query` để tránh response của query khác ghi nhầm. Trong hệ thống thật, **hai request cùng query nhưng thuộc hai lượt refresh khác nhau** vẫn cần phân biệt; lúc đó nên truyền `requestId`/generation token qua action hoặc đảm bảo pipeline chỉ phát kết quả từ request hiện hành. So sánh query **không** thay thế hoàn toàn request identity.

### Effect mẫu cho luồng latest wins

```ts
// catalog.effects.ts
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import { CatalogActions } from './catalog.store';
import { ProductApi } from './product-api';

export const searchCatalog = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(ProductApi),
  ) =>
    actions$.pipe(
      ofType(CatalogActions.search),
      switchMap(({ query }) =>
        api.search(query).pipe(
          map(items =>
            CatalogActions.searchSucceeded({ query, items }),
          ),
          catchError(() =>
            of(CatalogActions.searchFailed({
              query,
              message: 'Không tải được sản phẩm',
            })),
          ),
        ),
      ),
    ),
  { functional: true },
);
```

Trên ứng dụng standalone, feature cần được đăng ký với NgRx Store/Effects ở nơi phù hợp; ví dụ sử dụng `provideStore`, `provideState` và `provideEffects` theo cấu trúc dự án. Các snippet trên tập trung vào **mô hình action/reducer/effect**, không phải toàn bộ cấu hình app.

Trong effect, `catchError` nằm **bên trong `switchMap`**, nên lỗi của một request không kết thúc luồng nhận action mới. Khi action Search B tới, `switchMap` unsubscribe inner A; request A có thể đã tới server nhưng response không còn được phát thành success action qua subscription đó.

### NgRx Store có ưu điểm gì trong ca phức tạp?

- Các sự kiện được đặt tên và có thể quan sát theo chuỗi.
- Reducer là phép biến đổi trạng thái thuần; dễ kiểm thử các quy tắc nghiệp vụ.
- Selector giúp nhiều feature đọc dữ liệu mà không phải sở hữu quyền ghi.
- Effects tách xử lý async khỏi reducer.
- DevTools và quy ước action có ích cho điều tra lỗi xuyên qua màn hình và nhiều đội.

Đổi lại, feature rất nhỏ có thể phải tạo thêm action/reducer/effect mà lợi ích điều tra không đáng kể. Hơn nữa, **NgRx không tự làm dữ liệu đúng**: vẫn phải chọn flattening operator phù hợp, thiết kế cache/invalidation, tránh dispatch load trùng và xử lý request identity khi cần.

## 8. Không nhầm hình thức API với khả năng xử lý bất đồng bộ

Cả bốn cách đều có thể dùng RxJS cho luồng HTTP và Signals cho trạng thái hiển thị. Công nghệ lưu state **không quyết định hộ** chính sách cạnh tranh:

| Chính sách nghiệp vụ | RxJS thường dùng | Hệ quả phải kiểm tra |
| --- | --- | --- |
| Tìm kiếm mới thay thế cũ | `switchMap` | Cancel subscription cũ, không hiển thị response cũ |
| Lưu mọi thao tác độc lập | `mergeMap` | Nhiều request song song; loading cần đếm/định danh |
| Gửi thao tác theo thứ tự | `concatMap` | Request xếp hàng; có thể chờ lâu |
| Bỏ click mới khi đang gửi | `exhaustMap` | Click mới bị bỏ trong lúc request chạy |
| Giảm HTTP khi gõ nhanh | `debounceTime` + `distinctUntilChanged` | Thời điểm hủy request tùy vị trí debounce |
| Dùng chung một request cold | `shareReplay` trên cùng Observable instance | Chia sẻ vòng đời, cache có thể cũ |
| Giới hạn stream dài hạn | `bufferTime`/sampling/giới hạn lịch sử | Tránh giữ mọi emission trong memory |

Ví dụ thường gặp: `tap(() => loading.set(true))` đặt **trước `switchMap`**, rồi `finalize(() => loading.set(false))` trong inner. Khi B xuất hiện, `tap` đặt true cho B, `switchMap` hủy A, `finalize A` đặt false — spinner tắt trong khi B còn pending. Chuyển state sang SignalStore, ComponentStore hoặc NgRx Store mà giữ cùng logic cũng **vẫn sai**.

Do đó, khi đánh giá công cụ, luôn tách hai câu hỏi:

1. **State ở đâu và ai được phép cập nhật?**
2. **Event nào được chấp nhận, hủy, xếp hàng, xử lý lỗi hay retry?**

Câu đầu nghiêng về service/store; câu sau cần sơ đồ luồng và test của RxJS/effects.

## 9. Tình huống 1: dialog hoặc form nháp cục bộ

**Bối cảnh:** Dialog đổi tên sản phẩm mở trong một component. Trạng thái gồm `isOpen`, `draftName` và `validationMessage`. Nó không cần dùng chung giữa các route.

Lựa chọn đơn giản:

```ts
import { computed, signal } from '@angular/core';

const isOpen = signal(false);
const draftName = signal('');
const canSave = computed(() =>
  isOpen() && draftName().trim().length >= 3,
);
```

Nếu chỉ có ba trạng thái đồng bộ và một thao tác lưu, `signal` trong component hoặc một service scoped theo component thường đủ. Khi lưu lên server, vẫn dùng API service/RxJS để quản lý request; nếu dialog đóng trước khi response tới, cần quyết định có hủy request được không. Với thay đổi dữ liệu, “hủy HTTP phía client” không đảm bảo server chưa áp dụng thao tác.

**Chưa cần NgRx Store** trừ khi dialog là một phần của workflow liên feature cần quan sát sự kiện hoặc trạng thái nháp phải sống lâu hơn component theo hợp đồng.

## 10. Tình huống 2: catalog có tìm kiếm, lọc, phân trang và nhiều widget

**Bối cảnh:** Trang catalog có danh sách, tổng số kết quả, thanh filter và danh sách mục được chọn; query có thể đồng bộ với URL. Hai widget dùng cùng dữ liệu HTTP.

Điều cần khảo sát:

- Bộ lọc có là source of truth ở URL hay trong feature?
- Dữ liệu đã tải có cần dùng lại khi quay trang không?
- Mỗi lần thay query, request cũ bị hủy ngay hay chờ debounce?
- Hai consumer có tạo hai HTTP cold không?
- Có cần giữ kết quả cũ trong khi refresh không?

**Khả năng phù hợp:** ComponentStore hoặc SignalStore với phạm vi feature. Cả hai giúp tập trung state loading/error/data, tổ chức phương thức cập nhật, và tránh nhiều component tự tạo pipeline. Chọn giữa chúng dựa trên việc nhóm muốn API Observable/class store hay Signal-first/composable features; xem xét các package đang sử dụng.

Nếu dự án đã có NgRx Store để quản lý entity catalog dùng rộng rãi, có thể giữ entity trong NgRx Store và chỉ giữ **filter UI tạm thời** ở Signal/ComponentStore của màn hình. Không cần nhân bản toàn bộ entity vào một store thứ hai rồi đồng bộ hai chiều.

## 11. Tình huống 3: giỏ hàng dùng ở nhiều route

**Bối cảnh:** Header, product detail, cart page và checkout cùng đọc/ghi giỏ hàng; giá và tồn kho có thể được server xác nhận. Khi checkout thành công, nhiều feature cần phản ứng.

Các tiêu chí nghiêng về store có quy ước mạnh:

- Có nhiều nơi dispatch/thực hiện thao tác `add/remove/changeQuantity`.
- Cần business invariants như quantity không âm, tồn kho và trạng thái checkout.
- Cần debug thứ tự sự kiện “thêm hàng → đồng bộ giỏ → thanh toán”.
- State và side effects chia sẻ qua nhiều feature có vòng đời khác nhau.

**NgRx Store** là lựa chọn đáng cân nhắc khi cần action trace và reducer nhất quán. Một **SignalStore root-scoped** cũng có thể phù hợp nếu quyền ghi tập trung và workflow không cần action log rộng. Nếu giỏ hàng chỉ có vài thao tác, một service root có API rõ ràng vẫn có thể đủ.

Điều quan trọng hơn tên store là phân tách **client cart state** với **giá/tồn kho xác thực ở server**. Không dùng derived total ở client như bằng chứng đơn hàng đã được chấp nhận.

## 12. Tình huống 4: workflow nhiều bước và nhiều tác nhân

**Bối cảnh:** Duyệt đơn hàng có quy tắc `draft → submitted → approved/rejected`; người dùng khác có thể thay đổi trạng thái ở backend. Cần biết tại sao một đơn bị từ chối hoặc gửi hai lần.

Nên đánh giá yêu cầu:

- Có các chuyển đổi bất hợp lệ cần từ chối không?
- Có nhiều nguồn phát action (UI, timer, WebSocket, background sync) không?
- Có cần tái hiện chuỗi sự kiện để điều tra sự cố không?
- Có thao tác idempotency hoặc concurrency token ở server không?
- Có muốn nhiều team dùng chung một cách đặt tên sự kiện và reducer không?

Trong bối cảnh này, NgRx Store cùng Effects và selector có thể giúp tổ chức luồng sự kiện rõ hơn. Nhưng server vẫn là nơi thực thi quyền và trạng thái nghiệp vụ cuối cùng; store client không thay thế kiểm soát cạnh tranh, audit log hay transaction phía backend.

## 13. Ma trận quyết định theo tiêu chí thay vì “thích thư viện nào”

Hãy dùng một phiếu đánh giá. Với mỗi tiêu chí, ghi bằng chứng và mức độ quan trọng. Ví dụ:

| Tiêu chí | Điểm thấp (1) | Điểm cao (5) |
| --- | --- | --- |
| Phạm vi chia sẻ | Một component | Nhiều feature và route |
| Số nơi được phép ghi | Một method | Nhiều tác nhân/event source |
| Độ phức tạp transition | Vài phép gán | State machine nhiều điều kiện |
| Bất đồng bộ | Một HTTP đơn | Search, polling, retry, hủy, queue |
| Cần observability | Test cục bộ đủ | Cần action trace xuyên feature |
| Độ dài vòng đời | Gắn component | Giữ theo phiên/ứng dụng |
| Khối lượng derived state | Vài computed | Nhiều selector liên phụ thuộc |
| Năng lực và quy ước đội | Chưa dùng store | Đã có chuẩn action/store/test |

**Điểm không tự động ánh xạ tới một công cụ.** Chúng giúp nhận ra bài toán đang nhỏ hay phức tạp và tiêu chí nào có trọng số lớn. Ví dụ:

- **Form cục bộ:** phạm vi 1, quyền ghi 1, transition 1, observability 1 → Signals/service.
- **Feature catalog:** phạm vi 3, quyền ghi 3, async 4, nhiều derived state → SignalStore hoặc ComponentStore; NgRx Store nếu đã có feature entity và action workflow tập trung.
- **Checkout liên feature:** phạm vi 5, nhiều action, audit/debug cao → cân nhắc NgRx Store và Effects.

### Một mẫu Architecture Decision Record (ADR)

```md
# ADR: Lựa chọn quản lý state cho Catalog

## Bối cảnh
- Consumer: CatalogPage, FilterBar, ResultCounter.
- Source of truth: URL (query/page), backend (products).
- Vòng đời: một route; không cần giữ dữ liệu qua logout.
- Async: debounce, cancel request cũ, refresh, error.
- Baseline: 2 HTTP trùng khi hai widget subscribe nguồn cold.

## Tiêu chí
- Một quyền ghi state rõ ràng.
- Hai consumer dùng chung một lần tải khi thích hợp.
- Có thể test cancellation và error recovery.
- Không tăng độ phức tạp ngoài nhu cầu feature.

## Lựa chọn
- [Ví dụ] SignalStore scoped theo CatalogPage.
- ProductApi chỉ thực hiện HTTP.
- rxMethod điều phối latest-wins bằng switchMap.
- URL giữ query/page, store giữ dữ liệu tải và trạng thái UI.

## Đánh đổi
- Cần quy ước đồng bộ URL → store.
- Không có action trace toàn cục như NgRx Store.
- Phải thiết kế refresh/invalidation rõ ràng.

## Chấp nhận khi
- Test số HTTP, loading, error, cancellation, Back/Forward pass.
- Không có state lệch khi rời trang và quay lại.
- Có thể đảo về implementation cũ theo feature flag.
```

Đây là **ADR minh họa**, không phải lựa chọn bắt buộc cho mọi catalog. Một quyết định tốt cần ghi rõ những điều kiện có thể khiến nó phải xem lại.

## 14. Đánh giá chi phí của việc đổi công nghệ

Đổi thư viện có những chi phí không hiển thị trong số dòng code.

**Chi phí kỹ thuật:** chuyển đổi selector/computed, di chuyển side effect, thay API component, test, kiểm tra vòng đời subscription, update cache và liên kết router.

**Chi phí vận hành:** khả năng quan sát khi lỗi xảy ra, tài liệu hướng dẫn nhóm, convention cho action/method, cách debug, code review và onboarding.

**Chi phí dữ liệu:** giữ tương đương hành vi với state đang cache, điều kiện refresh, tính đúng của request identity và quyền truy cập.

**Chi phí tương thích:** phiên bản Angular/NgRx/RxJS, provider setup, API của SignalStore/ComponentStore và thư viện mở rộng. Ví dụ, một snippet dùng `selectSignal` hay một feature SignalStore mới có thể không tồn tại ở phiên bản dự án đang chạy.

Nếu code hiện tại ổn định, test rõ ràng và số use case ít, việc chuyển sang công nghệ mới chỉ vì xu hướng có thể không mang lại lợi ích. Ngược lại, một service chứa hàng chục `Subject`, callback ghi state từ nhiều nơi và không có test chuyển trạng thái là dấu hiệu nên cân nhắc cách tổ chức chặt hơn.

## 15. Di trú từng bước, giữ song song có kiểm soát

Một lộ trình thực dụng:

1. **Chọn một luồng** có hành vi đo được, ví dụ tìm kiếm catalog; tránh thay tất cả feature cùng lúc.
2. **Ghi hợp đồng hiện tại**: event đầu vào, source of truth, state, consumer, HTTP, loading/error và cancellation.
3. **Viết characterization tests** cho luồng đang chạy, rồi chốt test mong muốn cho bug được phép sửa.
4. **Đặt ranh giới API**: component chỉ gọi một facade hoặc store method có tên; API service chỉ làm nhiệm vụ HTTP.
5. **Tạo store mới trong phạm vi nhỏ** và dùng một consumer thử nghiệm. Tránh hai hướng ghi state song song.
6. **Chuyển từng consumer** từ nguồn cũ sang nguồn mới, đối chiếu giá trị, số HTTP và vòng đời.
7. **Loại bỏ đường ghi cũ** khi không còn consumer phụ thuộc; nếu vẫn cần adapter tạm thời, xác định rõ chiều dữ liệu một chiều.
8. **So sánh bằng test và quan sát thật**: từ khóa A/B, lỗi, retry, navigation, cache, logout, memory/Network.
9. **Đóng migration** khi không còn hai source of truth và có rollback theo ranh giới feature.

### Kiến trúc chuyển tiếp: một chiều dữ liệu

```mermaid
flowchart LR
    E["UI / URL events"] --> F["Facade / public methods"]
    F --> N["Feature state mới"]
    N --> V["Component mới / adapter đọc cũ"]
    N --> D["Derived selectors/computed"]
    D --> V
    F --> A["API / RxJS effect"]
    A --> N
```

Trong giai đoạn chuyển tiếp, adapter có thể đưa dữ liệu từ store mới về API mà consumer cũ cần. Nhưng **chỉ một nơi sở hữu quyền ghi**. Nếu cả `BehaviorSubject.next` cũ và `patchState` mới cùng là nguồn sự thật, cần cơ chế hòa giải sẽ làm migration phức tạp hơn.

### Bẫy vòng lặp khi chuyển giữa Observable và Signal

`toSignal` subscribe Observable khi được tạo; tạo nhiều instance trên `HttpClient` cold có thể tạo HTTP trùng. `toObservable(signal)` cho phép xử lý Signal bằng RxJS nhưng emission phụ thuộc lịch ổn định của Signals, không mặc định một `signal.set` luôn bằng một HTTP. Không tạo `toSignal` trong `computed` hay trong mỗi lần render template.

Ví dụ thiết kế an toàn là **một lần chuyển đổi ở feature boundary**, rồi đọc Signal ở nhiều component hoặc chia sẻ một Observable upstream.

## 16. Kiểm thử xuyên công nghệ: ưu tiên hợp đồng quan sát được

Một bài test tốt không cần biết bên trong dùng service, ComponentStore, SignalStore hay NgRx Store. Nó kiểm tra điều người dùng và hệ thống quan tâm.

| Tình huống | Assertion quan trọng |
| --- | --- |
| Mở màn hình, một consumer | Số HTTP đúng nhu cầu, trạng thái loading → success |
| Hai consumer đọc cùng dữ liệu | Không có HTTP trùng ngoài hợp đồng |
| Gõ A rồi B rất nhanh | Không hiển thị kết quả A sau khi B được chấp nhận |
| A bị hủy khi B pending | Loading vẫn thuộc B |
| HTTP B lỗi | Error được hiển thị; request sau vẫn hoạt động |
| Quay lại cùng trang/filter | State được giữ/đặt lại đúng chính sách vòng đời |
| Thay đổi entity | Derived count/total cập nhật, cache được invalidated |
| Logout/đổi phiên | Không phát lại dữ liệu riêng của phiên cũ |
| Hủy component | Subscription/timer được dọn hoặc tiếp tục theo đúng scope |
| Action không hợp lệ | Không chuyển state sang giai đoạn sai |

### Ví dụ test hành vi HTTP với một facade đơn giản

Để không gắn test vào công nghệ state, định nghĩa một hợp đồng nhỏ:

```ts
interface CatalogPort {
  search(query: string): void;
  readonly loading: () => boolean;
  readonly items: () => Product[];
}
```

Với mỗi implementation, một adapter test có thể bọc phương thức dispatch/method/updater của store thành `CatalogPort`. Test bên dưới minh họa logic kỳ vọng và **giả định** adapter được tạo trong `beforeEach` cùng `HttpTestingController`.

```ts
it('khong tat loading B va khong nhan ket qua A', () => {
  port.search('an');
  const reqA = httpMock.expectOne(request =>
    request.url === '/api/products' &&
    request.params.get('q') === 'an',
  );
  expect(port.loading()).toBeTrue();

  port.search('angular');
  const reqB = httpMock.expectOne(request =>
    request.url === '/api/products' &&
    request.params.get('q') === 'angular',
  );

  expect(reqA.cancelled).toBeTrue();
  expect(port.loading()).toBeTrue();

  reqB.flush([{ id: 2, name: 'Signals' }]);

  expect(port.loading()).toBeFalse();
  expect(port.items()).toEqual([
    { id: 2, name: 'Signals' },
  ]);
});
```

**Giới hạn của test mẫu:** Nó giả định chính sách **hủy ngay** khi query mới đến và state đọc được đồng bộ. Nếu implementation có debounce hoặc scheduling theo Signal effects, test cần `fakeAsync/tick` hoặc cơ chế ổn định của `TestBed`; nếu chính sách ứng dụng chỉ hủy sau debounce, cần assert đúng thời điểm đó. Không sửa test để che chênh lệch hành vi chưa được chấp thuận.

### Test reducer thuần cho NgRx Store

Reducer có thể được kiểm thử trực tiếp để khẳng định request cũ không ghi đè query mới:

```ts
import { catalogFeature, CatalogActions } from './catalog.store';

it('bo qua success cua query khac query hien hanh', () => {
  const state0 = {
    query: '',
    items: [],
    status: 'idle' as const,
    error: null,
  };
  const stateA = catalogFeature.reducer(
    state0,
    CatalogActions.search({ query: 'an' }),
  );
  const stateB = catalogFeature.reducer(
    stateA,
    CatalogActions.search({ query: 'angular' }),
  );
  const afterOldResponse = catalogFeature.reducer(
    stateB,
    CatalogActions.searchSucceeded({
      query: 'an',
      items: [{ id: 1, name: 'Old' }],
    }),
  );

  expect(afterOldResponse).toEqual(stateB);
});
```

Test này kiểm tra **một phần** bất biến bằng query. Trong hệ thống có hai lượt tải cùng query, hãy bổ sung request ID để ngăn kết quả cũ ghi đè một refresh mới. Test integration cần kiểm tra cả hủy subscription ở effect và kết quả UI.

## 17. Những lỗi kiến trúc thường gặp khi chọn công cụ

### Lỗi 1: Đưa mọi state vào NgRx Store vì muốn “thống nhất”

Khi một dialog có ba biến local mà cần action/reducer/selector toàn cục để mở/đóng, chi phí điều hướng code và bộ nhớ lâu dài có thể lớn hơn lợi ích. Chỉ nên nâng scope khi có consumer và vòng đời thật sự cần.

### Lỗi 2: Giữ ba source of truth sau migration

Ví dụ filter tồn tại đồng thời ở `FormControl`, writable Signal và NgRx Store; ba nơi đều có thể tự cập nhật. Khi navigation và user event đến gần nhau, không biết giá trị nào thắng. Chọn một nguồn chuẩn, còn nơi khác đọc/chiếu dữ liệu theo một chiều có quy tắc.

### Lỗi 3: Nghĩ SignalStore tự xử lý mọi request cạnh tranh

SignalStore quản lý state, nhưng `rxMethod` vẫn cần `switchMap`, `mergeMap` hoặc chính sách thích hợp. Một callback cũ `finalize` đặt loading false vẫn có thể làm UI sai.

### Lỗi 4: Dùng global service để chia sẻ nhưng quên vòng đời phiên

`providedIn: 'root'` giúp các consumer dùng chung instance; nó cũng khiến cache/state có thể sống sau khi route bị hủy. Phải định nghĩa reset khi logout, đổi tenant và invalidation sau mutation.

### Lỗi 5: Tin rằng selector/computed loại bỏ mọi re-render

Derived state giúp tránh bản sao ghi thủ công. Tuy nhiên, mutation tại chỗ của object/array có thể khiến Signals hoặc selector dựa trên tham chiếu không phát hiện thay đổi. Cập nhật immutable và kiểm thử snapshot cũ là yêu cầu chung.

### Lỗi 6: Chuyển sang store rồi bỏ mất error/cancel behavior

Nếu service cũ dùng `switchMap` để hủy request, việc chuyển sang effect `mergeMap` có thể khiến response A đến sau B. Nếu chuyển `catchError` từ trong inner ra ngoài outer, một lỗi HTTP có thể làm ngừng cả stream tìm kiếm.

### Lỗi 7: Chỉ đo số dòng code

Một phương án ngắn hơn nhưng tạo hai HTTP thay vì một, không thể debug luồng lỗi hoặc giữ dữ liệu user cũ sau logout không phải phương án tốt hơn. Đo **hành vi**, **bộ nhớ**, **số request**, **khả năng kiểm thử** và **chi phí bảo trì**.

## 18. Bài tập tình huống: chọn phạm vi kiến trúc

Một ứng dụng thương mại điện tử Angular có bốn khu vực **độc lập**. Đừng cộng dồn dữ kiện giữa các ca:

**Ca A — Form đánh giá sản phẩm.** Một component giữ rating 1–5, nội dung nháp và trạng thái dialog. Không component khác đọc state nháp. Khi submit, một HTTP POST được gửi.

**Ca B — Catalog phân trang.** Một route có danh sách, toolbar filter và số kết quả. Query đồng bộ với URL; HTTP GET cần hủy request cũ khi người dùng đổi filter. Hai widget phải dùng chung kết quả. Dữ liệu được reset khi rời feature.

**Ca C — Giỏ hàng.** Header, cart page và checkout đều dùng giỏ hàng; nhiều thao tác add/remove/changeQuantity. Cần trace sự kiện để điều tra khi tính tổng sai; checkout liên quan đến inventory và payment ở các feature khác.

**Ca D — Dashboard realtime.** WebSocket phát hàng trăm event mỗi giây; UI chỉ cần số đo mới nhất và 50 sự kiện gần nhất. Dashboard có thể bị mở/đóng nhiều lần trong một phiên.

Hãy trả lời cho từng ca:

1. State nào cần lưu và derived state nào không nên lưu độc lập?
2. Scope nên là component, feature hay application/session?
3. Lựa chọn nào hợp lý nhất giữa service, ComponentStore, SignalStore, NgRx Store? Có cần phối hợp RxJS không?
4. Một rủi ro migration cần đo và một test cần viết là gì?
5. Điều kiện nào khiến bạn đổi quyết định?

### Gợi ý tự đối chiếu

| Ca | Một lựa chọn có cơ sở | Lý do | Test tối thiểu |
| --- | --- | --- | --- |
| A | Component Signals + API service | State local, ít lệnh, vòng đời ngắn | Validate input, POST đúng một lần, đóng dialog đúng |
| B | SignalStore **hoặc** ComponentStore scoped feature | Nhiều consumer/derived state, async cancel, không cần global | Hai widget chia sẻ dữ liệu, A bị B thay thế, URL Back/Forward |
| C | NgRx Store + Effects là ứng viên mạnh | Nhiều feature ghi/đọc, action trace, invariants | Reducer giữ quantity/tổng, effect lỗi, checkout action sequence |
| D | Service RxJS hoặc feature store + Signal cho view | Stream dài hạn cần multicast, sampling, buffer và cleanup | Unsubscribe khi đóng, dữ liệu gần nhất đúng, lịch sử tối đa 50 |

Đây là **đáp án minh họa**, không phải bảng chấm “mỗi ca chỉ có một công nghệ đúng”.

**Điều kiện đổi lựa chọn:** Nếu A trở thành wizard nhiều bước qua route, state nháp có thể cần feature scope; nếu B được nhiều route chia sẻ entity, nên cân nhắc store/cache dùng chung; nếu C chỉ tồn tại trong một trang không có workflow khác, một service/SignalStore có thể đủ; nếu D phải giữ lịch sử bền vững để audit, cần backend/database thay vì chỉ một mảng trong browser.

## 19. Checklist ra quyết định

- [ ] Đã phân biệt local, feature, shared, server, workflow và derived state.
- [ ] Đã xác định **một source of truth** cho mỗi phần state có quyền ghi.
- [ ] Đã ghi rõ **scope/lifetime** của instance khi dùng Angular DI.
- [ ] Đã liệt kê consumer, side effect, cache, nguồn HTTP cold và subscription.
- [ ] Đã xác minh nhu cầu action tracing, audit nghiệp vụ và debug xuyên feature.
- [ ] Đã chọn toán tử concurrency theo nghiệp vụ, không phụ thuộc store type.
- [ ] Đã định nghĩa loading/error/cancellation và stale response policy.
- [ ] Đã có baseline trước migration: số HTTP, UI state, error recovery, navigation.
- [ ] Đã kiểm tra tương thích phiên bản Angular, NgRx, RxJS và API muốn sử dụng.
- [ ] Có test bảo vệ behavior và kế hoạch chuyển dần theo một luồng.
- [ ] Có tiêu chí rollback và thời điểm loại bỏ state cũ.
- [ ] ADR ghi rõ tiêu chí, đánh đổi và điều kiện xem xét lại quyết định.

## Kết luận

**Angular service** phù hợp khi quyền ghi ít, trạng thái đơn giản và đội có thể kiểm soát vòng đời rõ ràng. **ComponentStore** đem cấu trúc class/updater/effect hữu ích cho feature có nhiều luồng RxJS. **SignalStore** phù hợp khi muốn API Signal-first, derived state và methods được tổ chức thành store có thể mở rộng. **NgRx Store** phát huy lợi thế khi nhiều feature chia sẻ quy trình, cần action/reducer/effect rõ ràng và khả năng điều tra chuỗi sự kiện.

Việc lựa chọn nên xuất phát từ **ownership, scope, lifetime, transition và observability**. Dù dùng công nghệ nào, tính đúng đắn vẫn cần RxJS cancellation phù hợp, cập nhật state không mutate, cache/invalidation rõ ràng và test kiểm chứng trạng thái qua từng sự kiện. Một bản di trú thành công là bản giữ nguyên hoặc cải thiện **hợp đồng hành vi đã được xác nhận**, chứ không chỉ thay đổi API.

**Tài liệu tham khảo:**

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Dependency injection](https://angular.dev/guide/di)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — ComponentStore](https://ngrx.io/guide/component-store)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — rxMethod](https://ngrx.io/guide/signals/rxjs-integration)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)

