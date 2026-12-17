# So sánh SignalStore với service dùng Signals và NgRx Store

Một màn hình Angular cho phép người dùng nhập từ khóa để tìm sản phẩm, xem danh sách trả về, trạng thái đang tải và lỗi. Người dùng có thể gõ **“angular”** rồi rất nhanh đổi sang **“rxjs”**; kết quả của request đầu không được ghi đè request sau. Khi người dùng đăng xuất hoặc chuyển tenant, dữ liệu tìm kiếm thuộc phiên cũ cũng không được hiện dưới tài khoản mới.

Cùng một yêu cầu ấy có thể triển khai theo ba cách:

1. **Service Angular dùng Signals thuần:** một `@Injectable()` tự sở hữu `signal()`, cung cấp `computed()` và các phương thức cập nhật.
2. **NgRx SignalStore:** khai báo `signalStore()` bằng các feature `withState`, `withComputed`, `withMethods`; dùng `patchState` và tùy chọn `rxMethod` để tổ chức logic RxJS.
3. **NgRx Store truyền thống:** tạo action, reducer, selector và Effect; component dispatch event, quan sát state qua `selectSignal` hoặc Observable.

Cả ba đều có thể quản lý state, kết hợp RxJS/HTTP và render tối ưu bằng Angular Signals. Không có lựa chọn mặc định “luôn tốt nhất”: điểm khác nhau nằm ở **hợp đồng cập nhật state, tính tường minh của sự kiện, khả năng ghép tính năng, công cụ debug và phạm vi chia sẻ/lifecycle**. Một service Signals được thiết kế tốt có thể thích hợp hơn một Store toàn cục cho một form nhỏ; một hệ thống nhiều nguồn phát lệnh cần audit action tập trung lại có thể phù hợp NgRx Store hơn.

Bài thuộc chương **NgRx SignalStore** của module **ANGULAR_REACTIVE_PROGRAMMING**, được xây dựng để tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm không phải học thuộc ba bộ API, mà là **so sánh chúng trên cùng một yêu cầu**, phân tích trade-off, điều kiện chọn và cách chuyển đổi mà không tạo hai nguồn sự thật.

> **Ngữ cảnh phiên bản:** ví dụ dựa trên Angular standalone và API NgRx Signals/Store hiện đại. Ở các phiên bản NgRx hiện hành, các thành phần cơ sở của SignalStore được import từ `@ngrx/signals`, `rxMethod` từ `@ngrx/signals/rxjs-interop`, `tapResponse` từ `@ngrx/operators`. Các feature nâng cao như Events plugin, `withEntities`, `withProps` hoặc `withLinkedState` tùy phiên bản; kiểm tra version thực cài trước khi copy vào dự án. Dữ liệu giá/ID trong bài chỉ là ví dụ, không phải catalog thật.

## 1. Mục tiêu học tập

Kết thúc bài, bạn có thể:

1. Phân biệt ba kiểu quản lý state theo **owner, API ghi, API đọc và ranh giới side effect**.
2. Giải thích `signal()`/`computed()` trong service, `withState`/`withComputed`/`withMethods` trong SignalStore và action/reducer/selector/Effect trong NgRx Store.
3. Nhận biết SignalStore **không mặc định là NgRx Store với reducer** và NgRx Store **không buộc template dùng RxJS** vì có `Store.selectSignal`.
4. Chọn `providers` ở component, route hoặc root theo **lifetime của state**, không theo việc framework nào “toàn cục hơn”.
5. Xây cùng một ví dụ tìm kiếm sản phẩm có `idle/loading/success/error` bằng ba phương án.
6. Dùng `switchMap`, `rxMethod` hoặc explicit subscription management để hủy HTTP GET cũ khi có query mới.
7. Bảo vệ kết quả bằng `requestId`, `scopeKey` và `generation`, kể cả khi một nguồn khác phát outcome muộn.
8. Phân biệt Signal readonly, `patchState` và cập nhật bằng reducer thuần; hiểu giới hạn bảo vệ immutability.
9. Quyết định khi nào cần action log, replay, time-travel debug, kiểm soát quyền ghi và sự kiện liên tính năng.
10. Kết hợp SignalStore với RxJS mà không tạo vòng `effect()` hoặc writable copy của cùng state.
11. Kiểm thử mỗi kiến trúc theo **đúng điểm mở rộng**: public service method, SignalStore method/Signal, reducer/selector/Effect.
12. Lập kế hoạch migrate theo từng feature mà không nhân đôi owner state hoặc nhầm client cache với dữ liệu authoritative từ backend.

## 2. So sánh kiến trúc ngay từ đầu

| Tiêu chí | Service dùng Angular Signals | NgRx SignalStore | NgRx Store (+ Effects) |
| --- | --- | --- | --- |
| Đơn vị tổ chức | `@Injectable()` tự định nghĩa state/method | `signalStore(...)` kết hợp store features | Global/feature reducer + actions/selectors/Effects |
| Dữ liệu nguồn | `private signal<State>()` hoặc nhiều `signal()` | `withState(initialState)`; property Signals | State từ reducer |
| Đọc từ component | Public readonly `Signal<T>`/`computed` | Signals thành viên như `store.items()`, `store.status()` | `Store.selectSignal(selector)` hoặc `store.select(selector)` |
| Ghi/cập nhật | Private `.set()`/`.update()` trong service | `patchState(store, patch/updater)` trong methods | `store.dispatch(action)` → pure reducer |
| Tổ chức derived state | `computed(...)` | `withComputed(...)` | `createSelector(...)`, memoized selectors |
| Async/HTTP | RxJS/Promise trong service, tự thiết kế teardown | `withMethods` và tùy chọn `rxMethod`, RxJS | `createEffect` với `Actions`/`ofType`/flattening |
| Event log là thành phần lõi? | Không | Core API thiên về methods; có plugin events tùy version | **Có**: action có type, payload, reducer nhận action |
| DevTools/time travel cho action | Không tự có | Không mặc nhiên giống Store DevTools; tùy plugin/instrumentation | NgRx Store DevTools hỗ trợ action/state time-travel |
| Tái sử dụng kiến trúc | Service/base class/function tùy team | `signalStoreFeature`, composition các feature | Action/reducer/selector/Effect theo feature |
| Quản lý entity | Tự thiết kế hoặc helper riêng | Tùy plugin `@ngrx/signals/entities` | `@ngrx/entity` cho reducers/selectors |
| Phạm vi DI | Root/route/component tùy provider | Root/route/component tùy provider | Thường global/feature Store, providers theo route/root |
| Độ ceremony cho local feature | Thấp | Vừa phải, có conventions | Thường cao hơn do action/reducer/effect |
| Khả năng trace “ai đã đổi field?” | Do team tự cài | Qua methods/instrumentation tùy cấu hình | Action log và reducer rõ ràng |
| Phù hợp điển hình | Tương tác nhỏ, owner rõ, ít mutation | Feature vừa/lớn muốn Signal-first + reusable patterns | Quy trình liên module, nhiều nguồn event, replay/debug tập trung |

**Đừng biến bảng này thành khẩu hiệu:** service Signals không phải “không kiểm thử được”; SignalStore không tự cài cache, entity, event log hay security; NgRx Store không phải “quá chậm” chỉ vì nhiều action. Sự khác biệt lớn nhất nằm ở **mô hình phối hợp thay đổi và khả năng quan sát lịch sử**, không phải chỉ số dòng code.

## 3. Ba mô hình luồng dữ liệu

```mermaid
flowchart LR
  subgraph SIMPLE["Service dùng Signals"]
    U1["Component"] --> M1["Method của service"]
    M1 --> S1["Private writable signal"]
    S1 --> C1["computed/read-only Signal"]
    C1 --> U1
  end
  subgraph SS["NgRx SignalStore"]
    U2["Component"] --> M2["withMethods / rxMethod"]
    M2 --> P2["patchState"]
    P2 --> ST2["withState"]
    ST2 --> C2["withComputed"]
    C2 --> U2
  end
  subgraph NS["NgRx Store"]
    U3["Component"] --> A3["dispatch Action"]
    A3 --> R3["Reducer thuần"]
    R3 --> ST3["Store state"]
    ST3 --> C3["Selector / selectSignal"]
    C3 --> U3
    A3 --> E3["Effect + RxJS"]
    E3 --> A3
  end
```

Trong cả ba luồng, **nguồn HTTP là bên ngoài**. Khi GET trả dữ kiện, state phải được cập nhật có chủ đích; khi GET bị thay thế hoặc user đổi phiên, kết quả cũ phải bị hủy hoặc bị guard. Không framework nào biến một response từ server thành “luôn mới nhất” chỉ bởi tên API.

### 3.1. “Global state” khác “class được provide root”

Một `@Injectable({providedIn:'root'})` là **singleton theo root injector**, nên cũng có thể chia sẻ state toàn ứng dụng. `signalStore({providedIn:'root'}, ...)` cũng vậy. Ngược lại, một service hoặc SignalStore được đặt trong `@Component({providers:[...]})` có **instance riêng cho component và subtree DI của nó**. Vì vậy, không thể chọn giữa service/SignalStore/Store chỉ bằng câu hỏi “state này local hay global”; phải xét **ngôn ngữ tổ chức state** và **cơ chế event** nữa.

### 3.2. “Reactive” không có nghĩa mọi operation là computed

`computed` và selector nên là **phép tính thuần** trên state. Không gọi HTTP, dispatch hoặc ghi signal bên trong chúng. HTTP tải dữ liệu thuộc method/service/Effect hoặc API resource có lifecycle rõ; kết quả sau đó cập nhật state nguồn. Nếu computed chỉ dùng để phản chiếu dữ liệu hiện có, đừng lưu lại kết quả vào một writable state khác.

## 4. Bài toán dùng chung để đối chiếu công bằng

Một trang tìm kiếm sản phẩm có ba thao tác: đăng nhập/đổi phiên, nhập truy vấn, xem kết quả. Để code và test tương đương, cả ba phiên bản tuân một hợp đồng.

### 4.1. Dữ liệu giả lập

| ID | Sản phẩm | Đơn giá (VND) | Tồn kho | Query khớp |
| --- | --- | ---: | ---: | --- |
| P-1 | Angular Signals | 180.000 | 5 | `angular` |
| P-2 | NgRx Store | 260.000 | 0 | `ngrx` |
| P-3 | RxJS Patterns | 140.000 | 3 | `rxjs` |

- User A thuộc scope `ACCOUNT-A/TENANT-1`, `generation=3`.
- Query `angular` trả P-1; `rxjs` trả P-3; `ngrx` trả P-2.
- GET `angular` gọi là request **A**. User nhanh chóng đổi `rxjs` để tạo request **B**.
- B trả trước với P-3, còn A có thể tới muộn hoặc bị unsubscribe.
- Sau logout, session trở thành `scopeKey=null`, `generation=4`. Bất kỳ kết quả A/B cũ đều không được xuất hiện.
- `priceVnd` và `stock` từ backend chỉ là snapshot; khi checkout backend phải xác minh lại.

### 4.2. State và invariant

```ts
// catalog.models.ts — dùng chung cho ba phương án
export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
  readonly stock: number;
}

export type SearchStatus =
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

export type SearchErrorCode =
  | 'network'
  | 'forbidden'
  | 'invalid_response';

export interface SearchState {
  readonly scopeKey: string | null;
  readonly generation: number;
  readonly query: string;
  readonly status: SearchStatus;
  readonly items: readonly Product[];
  readonly errorCode: SearchErrorCode | null;
  readonly activeRequestId: string | null;
}

export const initialSearchState: SearchState = {
  scopeKey: null,
  generation: 0,
  query: '',
  status: 'idle',
  items: [],
  errorCode: null,
  activeRequestId: null
};

export function normalizeQuery(raw: string): string {
  return raw.trim().slice(0, 80).toLocaleLowerCase('vi');
}

export function isActiveRequest(
  state: SearchState,
  meta: {
    scopeKey: string;
    generation: number;
    requestId: string;
  }
): boolean {
  return state.status === 'loading' &&
    state.scopeKey === meta.scopeKey &&
    state.generation === meta.generation &&
    state.activeRequestId === meta.requestId;
}
```

**Invariant của demo:**

1. Khi `scopeKey===null`, không được hiển thị data private và không mở GET.
2. Mỗi lần search có một `activeRequestId` mới; A không ghi đè B.
3. `status='loading'` thì `activeRequestId` khác null; khi success/error/reset thì clear ID.
4. Khi search query đổi, demo **xóa items cũ** để tránh hiển thị kết quả `angular` dưới nhãn `rxjs`. Một sản phẩm khác có thể giữ stale results nếu UI hiển thị nhãn rõ.
5. Khi session đổi, clear query/items/error/request và thay `generation`; phải cancel GET đang chạy.
6. Dữ liệu HTTP qua adapter runtime validation trước khi được đưa vào Store.
7. Dùng method/event để thay state; không mutate array/object trong signal/reducer.
8. State từ phiên khác không được dùng lại chỉ vì query hoặc URL giống.

### 4.3. Những gì được dẫn xuất, không cần lưu riêng

```ts
export interface SearchVm {
  readonly status: SearchStatus | 'signedOut';
  readonly query: string;
  readonly rows: readonly Product[];
  readonly count: number;
  readonly isLoading: boolean;
  readonly showEmpty: boolean;
  readonly canSearch: boolean;
}

export function buildSearchVm(state: SearchState): SearchVm {
  const signedOut = state.scopeKey === null;

  return {
    status: signedOut ? 'signedOut' : state.status,
    query: state.query,
    rows: signedOut ? [] : state.items,
    count: signedOut ? 0 : state.items.length,
    isLoading: !signedOut && state.status === 'loading',
    showEmpty:
      !signedOut &&
      state.status === 'success' &&
      state.items.length === 0,
    canSearch: !signedOut
  };
}
```

Hàm `buildSearchVm` thuần cho mọi kiến trúc. Với ví dụ thực tế, component chỉ render data khi `status==='success'`; ở đây `items` được reset khi loading nên không có view-data cũ. `showEmpty` chỉ đúng nếu GET **thành công** nhưng kết quả rỗng, không đúng khi idle/loading/error.

## 5. HTTP adapter chung: đừng nhầm generic TypeScript với validation

Mọi implementation dưới đây dùng cùng API; sự khác biệt là **cách điều phối và ghi state**, không phải cách HTTP hoạt động. API endpoint trong bài là giả định.

```ts
// catalog.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse
} from '@angular/common/http';
import { map, Observable } from 'rxjs';
import {
  Product,
  SearchErrorCode
} from './catalog.models';

function parseProducts(raw: unknown): readonly Product[] {
  if (!Array.isArray(raw)) {
    throw new Error('invalid_response');
  }

  const result: Product[] = [];
  const seen = new Set<string>();

  for (const candidate of raw as unknown[]) {
    if (
      candidate === null ||
      typeof candidate !== 'object'
    ) {
      throw new Error('invalid_response');
    }

    const r = candidate as Record<string, unknown>;

    if (
      typeof r['id'] !== 'string' ||
      r['id'].length === 0 ||
      seen.has(r['id']) ||
      typeof r['name'] !== 'string' ||
      r['name'].length === 0 ||
      typeof r['priceVnd'] !== 'number' ||
      !Number.isSafeInteger(r['priceVnd']) ||
      r['priceVnd'] < 0 ||
      typeof r['stock'] !== 'number' ||
      !Number.isSafeInteger(r['stock']) ||
      r['stock'] < 0
    ) {
      throw new Error('invalid_response');
    }

    seen.add(r['id']);
    result.push({
      id: r['id'],
      name: r['name'],
      priceVnd: r['priceVnd'],
      stock: r['stock']
    });
  }

  return result;
}

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<unknown>('/api/catalog/search', {
      params: { q: query }
    }).pipe(
      map(parseProducts)
    );
  }
}

export function classifySearchError(
  error: unknown
): SearchErrorCode {
  if (
    error instanceof Error &&
    error.message === 'invalid_response'
  ) {
    return 'invalid_response';
  }

  if (
    error instanceof HttpErrorResponse &&
    error.status === 403
  ) {
    return 'forbidden';
  }

  return 'network';
}
```

`HttpClient.get<unknown>` giúp nhấn mạnh dữ liệu qua network **chưa đáng tin**. Chỉ khi `parseProducts` thành công, ta mới có `readonly Product[]` để đưa vào state.

`scopeKey` **không** được gửi như bằng chứng quyền truy cập. HttpClient/interceptor dùng authentication đúng runtime và backend vẫn kiểm tra session/authorization; state guard trên frontend chỉ chống hiển thị nhầm, không thay server security.

## 6. Phương án A — Service Angular dùng Signals thuần

### 6.1. Kiến trúc state private, derived public, method là cổng ghi

Một service Signals có thể rất nhỏ nhưng vẫn đáp ứng đầy đủ nguyên tắc reactive programming:

```ts
// catalog-signals.service.ts
import {
  Injectable,
  OnDestroy,
  computed,
  inject,
  signal
} from '@angular/core';
import { Subscription } from 'rxjs';
import {
  SearchState,
  initialSearchState,
  buildSearchVm,
  isActiveRequest,
  normalizeQuery
} from './catalog.models';
import {
  CatalogApi,
  classifySearchError
} from './catalog.api';

@Injectable()
export class CatalogSignalsService implements OnDestroy {
  private readonly api = inject(CatalogApi);
  private readonly writableState =
    signal<SearchState>(initialSearchState);

  private currentSubscription: Subscription | null = null;
  private requestCounter = 0;

  // Không để consumer gọi writableState.set/update trực tiếp.
  readonly state = this.writableState.asReadonly();

  readonly vm = computed(() =>
    buildSearchVm(this.writableState())
  );

  setSession(
    scopeKey: string | null,
    generation: number
  ): void {
    this.currentSubscription?.unsubscribe();

    this.writableState.set({
      ...initialSearchState,
      scopeKey,
      generation
    });
  }

  search(rawQuery: string): void {
    const current = this.writableState();
    if (current.scopeKey === null) return;

    // Hủy GET A nếu người dùng đã yêu cầu B.
    this.currentSubscription?.unsubscribe();

    const query = normalizeQuery(rawQuery);
    const requestId = 'service-' + (++this.requestCounter);

    const meta = {
      scopeKey: current.scopeKey,
      generation: current.generation,
      requestId
    };

    this.writableState.update(state => ({
      ...state,
      query,
      status: 'loading',
      items: [],
      errorCode: null,
      activeRequestId: requestId
    }));

    this.currentSubscription = this.api.search(query).subscribe({
      next: items => {
        if (
          !isActiveRequest(this.writableState(), meta)
        ) return;

        this.writableState.update(state => ({
          ...state,
          status: 'success',
          items,
          errorCode: null,
          activeRequestId: null
        }));
      },
      error: error => {
        if (
          !isActiveRequest(this.writableState(), meta)
        ) return;

        this.writableState.update(state => ({
          ...state,
          status: 'error',
          items: [],
          errorCode: classifySearchError(error),
          activeRequestId: null
        }));
      }
    });
  }

  ngOnDestroy(): void {
    this.currentSubscription?.unsubscribe();
  }
}
```

**Import cần có:** `buildSearchVm` từ `./catalog.models` trong file service; các import model ở ví dụ rút gọn chia dòng theo chủ đề. Ở runtime, service được inject vào owner, và `ngOnDestroy` được Angular gọi khi injector tạo service ấy bị destroy.

### 6.2. Tại sao dùng một `signal<SearchState>` chứ không phải bảy signals?

Có thể dùng `query=signal('')`, `items=signal([])`, `loading=signal(false)`… Tuy nhiên một transition như “đổi query → loading mới → clear items → gắn requestId mới” có liên hệ chặt. Giữ **một writable state record** giúp update chúng cùng một lần bằng `.update`, tránh các trạng thái trung gian tự tạo.

Nếu các nhóm field hoàn toàn độc lập và tốc độ update khác nhau, nhiều Signals riêng vẫn hợp lý. Không có quy tắc “một state object luôn nhanh hơn” — chọn theo invariant, độ tách biệt và cách consumer đọc.

### 6.3. Những điểm phải tự làm trong service Signals

Đoạn code trên cần tự chịu trách nhiệm:

- Đóng previous subscription khi có request mới và khi session/service destroy.
- Phát request ID, giữ correlation metadata từ lúc mở request.
- Guard kết quả cũ trong callback, ngay cả nếu một nguồn không tuân cancellation.
- Reset state private khi đổi phiên.
- Chuẩn hóa lỗi và validate response.
- Giữ phương thức update làm cửa ghi; không phơi writable state cho component.
- Cân nhắc test state transition, timing, race và lifecycle.

Service này **không có action/reducer timeline tự động**. Nhưng nó hoàn toàn có thể có logging, instrumentation và unit tests do nhóm tự thiết kế. Điểm mạnh là **không phải dùng một framework state bổ sung** nếu nhu cầu nhỏ.

### 6.4. Khi nào không nên subscribe tay?

Trong các ứng dụng có pipeline tìm kiếm liên tục phức tạp, `switchMap` trên một command `Subject` hoặc `toObservable(signal)` thường rõ hơn tự giữ `Subscription`. Bài dùng manual subscribe để thấy **chi phí lifecycle** của service thuần. Không đồng nhất “service dùng Signals” với “phải subscribe tay” — RxJS, `takeUntilDestroyed` và `toSignal` vẫn dùng được trong service.

**Lưu ý:** `takeUntilDestroyed` hủy theo injector lifetime, không tự hủy HTTP A khi B tới nếu cả hai đều được subscribe độc lập. Muốn latest-only phải dùng `switchMap` hoặc tự quản lý subscription như ví dụ.

## 7. Provider scope và component cho service Signals

`@Injectable()` không khai báo `providedIn:'root'`, nên cần provide ở nơi có owner. Với state tìm kiếm chỉ thuộc một trang:

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { CatalogSignalsService } from './catalog-signals.service';

@Component({
  selector: 'app-search-signals',
  standalone: true,
  providers: [CatalogSignalsService],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (store.vm(); as vm) {
      <h2>Tìm kiếm bằng service Signals</h2>
      <input #query [value]="vm.query" />
      <button
        [disabled]="!vm.canSearch"
        (click)="store.search(query.value)"
      >Tìm</button>
      @if (vm.status === 'signedOut') {
        <p>Chưa đăng nhập.</p>
      } @else if (vm.isLoading) {
        <p>Đang tải...</p>
      } @else if (vm.showEmpty) {
        <p>Không có sản phẩm.</p>
      } @else if (vm.status === 'error') {
        <p role="alert">Tìm kiếm thất bại.</p>
      } @else if (vm.status === 'success') {
        <p>{{ vm.count }} kết quả</p>
        @for (item of vm.rows; track item.id) {
          <p>{{ item.name }} — {{ item.priceVnd }} VND</p>
        }
      }
    }
  `
})
export class SearchWithSignalsComponent {
  readonly store = inject(CatalogSignalsService);
}
```

Ở đây `setSession` phải được **auth coordinator** gọi theo phiên đã xác thực trước khi user search; ví dụ không tự giả lập login trong component. Component-scoped service bị destroy cùng component injector, nên subscription được cleanup. Nếu hai component cần **cùng một state catalog**, provide ở common ancestor/route/root thay vì mỗi component có instance riêng.

**Không nhầm `.asReadonly()` với deep freeze:** readonly Signal chỉ ngăn caller gọi `set/update` trên Signal đã export, không tự chặn mutation lồng sâu của object/array. Nếu component sửa `store.state().items[0].name` bằng cast, nó vẫn phá invariant; dùng immutable update, readonly types và runtime checks phù hợp.

## 8. Phương án B — NgRx SignalStore: convention và composition

SignalStore cũng sinh một **injectable service**, nhưng shape state/method/derived fields được lắp bằng các feature chuẩn:

```ts
import {
  signalStore,
  withState,
  withComputed,
  withMethods,
  withHooks,
  patchState
} from '@ngrx/signals';
```

| Feature | Vai trò |
| --- | --- |
| `withState(initialState)` | Tạo state source dưới dạng các Signals |
| `withComputed(store => ({...}))` | Dẫn xuất readonly computed values |
| `withMethods(store => ({...}))` | Expose các thao tác cập nhật state/IO có tên rõ |
| `patchState(store, partial/updater)` | Cập nhật state bất biến từ methods/logic |
| `withHooks({onInit,onDestroy})` | Hành vi gắn vòng đời injectable store theo owner |
| `signalStoreFeature(...)` | Tái sử dụng các feature patterns có typed input/output |
| `rxMethod` | Kết nối input method với một RxJS pipeline, cleanup theo injection context |
| `withEntities` (plugin) | State collection/entity helpers, không tự thêm network policy |

**Điểm then chốt:** core SignalStore là **method-centric**; nó không ép bạn định nghĩa action/reducer cho mọi mutation. NgRx Signals hiện đại còn có Events plugin cho event-oriented patterns, nhưng đó là **lựa chọn mở rộng**, không biến mọi SignalStore thành NgRx Store DevTools/action log theo mặc định.

### 8.1. Không hiểu nhầm “store” là singleton toàn app

`signalStore(...)` trả một loại injectable. Nếu chỉ viết:

```ts
export const ProductSearchStore = signalStore(
  withState(initialSearchState)
);
```

store **chưa tự được đăng ký trong DI**; phải có `providers:[ProductSearchStore]` tại component/route/root. Nếu muốn singleton root, cấu hình `signalStore({providedIn:'root'},...)`. Chọn scope trước để tránh leak dữ liệu/HTTP giữa user và giữa các trang.

### 8.2. State không lộ writable Signal trực tiếp cho component

Khi dùng `withState`, các Signals state như `store.query()` và `store.status()` được đọc từ component; component **không nên viết `store.query.set(...)`**. Cổng ghi chuẩn là method gọi `patchState`. Điều này giúp thống nhất validation và transition, gần với public readonly methods của service Signals nhưng ít boilerplate property hơn.

### 8.3. Dẫn xuất bằng `withComputed`

```ts
import { computed } from '@angular/core';
import {
  signalStore,
  withState,
  withComputed
} from '@ngrx/signals';

export const SearchSummaryStore = signalStore(
  withState(initialSearchState),
  withComputed(({ items, status, scopeKey }) => ({
    resultCount: computed(() => items().length),
    isLoading: computed(() =>
      scopeKey() !== null && status() === 'loading'
    ),
    showEmpty: computed(() =>
      scopeKey() !== null &&
      status() === 'success' &&
      items().length === 0
    )
  }))
);
```

Đây là store minh họa **riêng** để giới thiệu `withComputed`; implementation hoàn chỉnh ở mục sau sẽ tạo `CatalogSignalStore` khác. Các computed không ghi ngược state và không tự gọi HTTP. Cũng như Angular `computed()`, chúng dựa vào dependencies được đọc và được memoize; không coi chúng là HTTP cache TTL.

## 9. SignalStore hoàn chỉnh: `rxMethod` + latest-only GET + session reset

Ví dụ dưới đây biểu diễn cùng semantics với service ở mục 6 nhưng có **RxJS pipeline dùng `switchMap`**. Input là command thuộc một discriminated union: `search` hoặc `session`. Khi một command `session` đến, outer `switchMap` unsubscribe GET đang chạy rồi reset private state. Điều này quan trọng: chỉ `patchState(...initialState)` mà không phát sự kiện vào pipeline thì request có thể tiếp tục hoạt động.

### 9.1. Implementation

```ts
// catalog-signal-store.ts
import { computed, inject } from '@angular/core';
import {
  getState,
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import {
  EMPTY,
  pipe,
  switchMap
} from 'rxjs';
import {
  SearchState,
  initialSearchState,
  isActiveRequest,
  normalizeQuery
} from './catalog.models';
import {
  CatalogApi,
  classifySearchError
} from './catalog.api';

type SearchCommand =
  | {
      kind: 'session';
      scopeKey: string | null;
      generation: number;
    }
  | {
      kind: 'search';
      query: string;
    };

export const CatalogSignalStore = signalStore(
  withState<SearchState>(initialSearchState),

  withComputed(({ items, status, scopeKey }) => ({
    resultCount: computed(() => items().length),
    isLoading: computed(() =>
      scopeKey() !== null && status() === 'loading'
    ),
    showEmpty: computed(() =>
      scopeKey() !== null &&
      status() === 'success' &&
      items().length === 0
    ),
    canSearch: computed(() => scopeKey() !== null)
  })),

  withMethods((store, api = inject(CatalogApi)) => {
    let sequence = 0;

    // rxMethod được tạo trong injection context của SignalStore.
    const run = rxMethod<SearchCommand>(
      pipe(
        switchMap(command => {
          if (command.kind === 'session') {
            // switchMap đã unsubscribe GET trước đó.
            patchState(store, {
              ...initialSearchState,
              scopeKey: command.scopeKey,
              generation: command.generation
            });
            return EMPTY;
          }

          const snapshot = getState(store);
          if (snapshot.scopeKey === null) return EMPTY;

          const query = normalizeQuery(command.query);
          const requestId =
            'signal-store-' + (++sequence);

          const meta = {
            scopeKey: snapshot.scopeKey,
            generation: snapshot.generation,
            requestId
          };

          patchState(store, {
            query,
            status: 'loading',
            items: [],
            errorCode: null,
            activeRequestId: requestId
          });

          return api.search(query).pipe(
            tapResponse({
              next: items => {
                const current = getState(store);
                if (!isActiveRequest(current, meta)) return;

                patchState(store, {
                  status: 'success',
                  items,
                  errorCode: null,
                  activeRequestId: null
                });
              },
              error: (error: unknown) => {
                const current = getState(store);
                if (!isActiveRequest(current, meta)) return;

                patchState(store, {
                  status: 'error',
                  items: [],
                  errorCode: classifySearchError(error),
                  activeRequestId: null
                });
              }
            })
          );
        })
      )
    );

    return {
      setSession(
        scopeKey: string | null,
        generation: number
      ): void {
        run({ kind: 'session', scopeKey, generation });
      },

      search(query: string): void {
        run({ kind: 'search', query });
      }
    };
  })
);
```

### 9.2. Phân tích một lượt search

Khi user gọi `store.search('angular')`:

1. Method phát command `{kind:'search',query:'angular'}` vào `rxMethod`.
2. `switchMap` nhận command, lấy snapshot `getState(store)`.
3. Nếu scope đã null, không mở GET.
4. Nếu có session, tăng request ID, dùng `patchState` để đặt `loading` và clear items.
5. `CatalogApi.search` tạo HTTP Observable; `switchMap` quản lý inner subscription.
6. Khi response hợp lệ, `tapResponse.next` kiểm tra metadata captured rồi cập nhật `items/status`.
7. Nếu API lỗi, `tapResponse.error` ghi lỗi có mã an toàn; pipeline tiếp tục nhận lệnh sau.
8. Khi `store.search('rxjs')` tới, `switchMap` unsubscribe HTTP `angular` trước khi mở GET `rxjs`.

Nếu user gọi `store.setSession(null,4)` trong khi GET pending, command `session` cũng đi qua `switchMap`, nên inner GET bị unsubscribe và state được reset. Một lớp guard metadata vẫn cần thiết trong trường hợp callback ngoại lai/adapter không tuân đúng cancellation.

### 9.3. Vì sao không cần `takeUntilDestroyed` thủ công ở đây?

`rxMethod` được tạo trong injection context và quản lý subscription pipeline theo lifecycle của injector sở hữu store. Khi store component-scoped bị destroy, subscription đó được cleanup. Nhưng **destroy scope** và **user đổi query trong lúc scope vẫn sống** là hai sự kiện khác nhau: `switchMap` mới đảm nhiệm latest-only trong lúc store đang tồn tại.

Nếu bạn tạo `subscribe()` tùy ý bên ngoài `rxMethod` hoặc dùng API không quản lý lifecycle, vẫn phải tự teardown. Không suy rằng “dùng SignalStore là không thể có memory leak”.

### 9.4. `tapResponse` không giống `catchError` ở outer Effect

`tapResponse` hỗ trợ tách `next` và `error` cho RxJS method, xử lý lỗi trong pipeline theo API tương ứng để method tiếp tục hoạt động. Ở ví dụ, lỗi HTTP 503 không làm toàn bộ `rxMethod` vĩnh viễn ngừng nhận search mới. Nếu dùng `catchError` thủ công, đặt nó **trong inner** để cùng ngữ nghĩa.

### 9.5. Vì sao dùng một command union?

Để **logout thực sự cắt HTTP**, ta đưa `session` vào chính pipeline điều phối search. Nếu tạo một method `reset()` chỉ `patchState` mà không hủy inner, HTTP cũ vẫn chạy tới hết, dù guard có thể không cho nó ghi state. Trong app thật có thể dùng một `Subject` notifier, `takeUntil` hoặc event plugin; command union ở đây chỉ là **một lựa chọn để minh họa latest-only và reset cùng owner**, không phải pattern bắt buộc của mọi SignalStore.

### 9.6. Debounce có thể làm thay đổi thời điểm reset

Không đặt `debounceTime(300)` lên **toàn bộ** command union nếu `session` phải hủy request **ngay lập tức**: logout khi đó có thể bị trì hoãn. Nếu search gõ liên tục cần debounce, debounce **riêng query intents** trước khi gọi `store.search(query)`, hoặc phân nhánh theo kind để logout/reset bypass debounce. Khi tìm kiếm bằng nút “Tìm” trong demo, không cần debounce.

### 9.7. Những gì `rxMethod` không tự cung cấp

`rxMethod` không mặc nhiên cung cấp action log theo Redux, không tự tạo entity cache, không tự đảm bảo request mới luôn có dữ liệu server tươi, và không thay backend authorization. Nó là **cách kết nối SignalStore method với RxJS stream**; ngữ nghĩa concurrency vẫn do `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` và các guards của bạn xác định.

## 10. SignalStore: provider, hooks và khả năng mở rộng

### 10.1. Một instance cho một component

SignalStore là một **injectable** có thể được provide local:

```ts
// catalog-signal-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { CatalogSignalStore } from './catalog-signal-store';

@Component({
  selector: 'app-catalog-signal-page',
  standalone: true,
  providers: [CatalogSignalStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Tìm kiếm bằng SignalStore</h2>
    <input #input [value]="store.query()" />
    <button
      [disabled]="!store.canSearch()"
      (click)="store.search(input.value)"
    >Tìm</button>

    @if (!store.canSearch()) {
      <p>Chưa đăng nhập.</p>
    } @else if (store.isLoading()) {
      <p>Đang tìm...</p>
    } @else if (store.status() === 'error') {
      <p role="alert">Tìm kiếm thất bại.</p>
    } @else if (store.showEmpty()) {
      <p>Không có kết quả.</p>
    } @else if (store.status() === 'success') {
      <p>{{ store.resultCount() }} sản phẩm</p>
      @for (item of store.items(); track item.id) {
        <p>{{ item.name }} — {{ item.priceVnd }} VND</p>
      }
    }
  `
})
export class CatalogSignalPageComponent {
  readonly store = inject(CatalogSignalStore);
}
```

Mỗi component có provider riêng sở hữu một state riêng. Cần một **auth coordinator** xác thực session rồi gọi `setSession(scopeKey,generation)` trên instance phù hợp; đừng để component lấy scope từ query param và giả là quyền truy cập. Nếu nhiều component cần chia sẻ đúng một catalog, provide ở route/ancestor/root thay vì lặp providers trong từng child.

### 10.2. Root-provided store không tự xóa khi logout

```ts
// Phác thảo phương án root, KHÔNG chèn trực tiếp thay cho mục 9:
export const RootCatalogSignalStore = signalStore(
  { providedIn: 'root' },
  withState<SearchState>(initialSearchState),
  withComputed(/* các computed */),
  withMethods(/* các phương thức */)
);
```

Đây là ví dụ **về cú pháp provider**, không phải source code độc lập để compile ngay. Root SignalStore sống theo root injector; component destroy không xóa data trong nó. Khi logout hoặc tenant switch, phải có **explicit reset, cancel in-flight request và invalidate private cache**. Service Signals root cũng có vấn đề tương tự.

### 10.3. `withHooks` theo lifecycle injectable

`withHooks` hỗ trợ `onInit`/`onDestroy`; có thể dùng để khởi tạo dữ liệu theo owner hoặc dọn những subscription do custom feature tạo:

```ts
import {
  signalStore,
  withState,
  withHooks
} from '@ngrx/signals';

export const CounterDemoStore = signalStore(
  withState({ count: 0 }),
  withHooks({
    onInit(store) {
      console.debug('Counter store ready', store.count());
    },
    onDestroy() {
      console.debug('Counter store destroyed');
    }
  })
);
```

Log ở trên chỉ minh họa thời điểm hooks, không nên ghi state/private content vào telemetry production. `rxMethod` tự cleanup subscription pipeline theo injection context, nhưng **không tự chọn latest-only**: `switchMap` trong mục 9 mới chịu trách nhiệm cancel A khi B tới. Với subscription do bạn tạo thủ công ngoài `rxMethod`, vẫn cần teardown.

### 10.4. Tái sử dụng với `signalStoreFeature`

Một nhóm có nhiều màn hình cùng cần metadata `loading/error/retry` có thể tạo custom feature, ví dụ `withRequestStatus`. Tên `withRequestStatus` dưới đây là **feature giả định do nhóm viết**, không phải API export mặc định:

```text
CatalogSignalStore
  withState({ query, scopeKey, ... })
  withRequestStatus()       <- custom signalStoreFeature
  withComputed({ resultsCount, ... })
  withMethods({ search, ... })
  withHooks({ onInit, onDestroy })
```

Đây là điểm mạnh của SignalStore: **composition và convention typed** mà không phải dựng action/reducer cho mọi tương tác local. Tuy nhiên, abstraction chỉ đáng tạo khi đã có ít nhất một contract lặp rõ ràng; không làm một DSL phức tạp cho hai field.

### 10.5. Entity plugins là hai bộ API khác nhau

| Bối cảnh | Package | Ví dụ |
| --- | --- | --- |
| SignalStore | `@ngrx/signals/entities` | `withEntities`, `upsertEntity`/`setAllEntities` theo version |
| NgRx Store | `@ngrx/entity` | `createEntityAdapter`, `adapter.upsertOne`/`getSelectors` |

Cả hai hỗ trợ collections nhưng không tự định nghĩa TTL, lỗi HTTP theo ID, permission hay cancellation. Không copy method của `@ngrx/entity` sang `patchState` của SignalStore mà không đổi API/kiểu state tương ứng.

## 11. Phương án C — NgRx Store: Action → Reducer → Selector

Ở NgRx Store truyền thống, component **dispatch action**, reducer thuần xử lý state, selector đọc derived data và Effect điều phối HTTP. Với hệ thống nhiều nguồn sự kiện liên feature, đây là một hợp đồng được chuẩn hóa và dễ trace.

### 11.1. Actions có nguồn phát và correlation ID

```ts
// catalog-store.actions.ts
import { createActionGroup, props } from '@ngrx/store';
import {
  Product,
  SearchErrorCode
} from './catalog.models';

export const CatalogSessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Changed': props<{
      scopeKey: string | null;
      generation: number;
    }>()
  }
});

export const CatalogPageActions = createActionGroup({
  source: 'Catalog Page',
  events: {
    'Search Requested': props<{
      query: string;
      requestId: string;
      scopeKey: string;
      generation: number;
    }>()
  }
});

export const CatalogApiActions = createActionGroup({
  source: 'Catalog API',
  events: {
    'Search Succeeded': props<{
      items: readonly Product[];
      requestId: string;
      scopeKey: string;
      generation: number;
    }>(),
    'Search Failed': props<{
      errorCode: SearchErrorCode;
      requestId: string;
      scopeKey: string;
      generation: number;
    }>()
  }
});
```

NgRx action không phải “method có syntax khác”: nó là một **event có type/payload rõ ràng**, có thể được nhiều reducer/effect xử lý theo quy ước. Request ID, session scope và generation giúp kết quả bất đồng bộ có đủ dữ kiện để kiểm tra trước khi ghi state. Không đưa password/token/raw HTTP headers vào action vì DevTools/log có thể lưu lại.

### 11.2. Reducer thuần và guard response muộn

```ts
// catalog-store.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  CatalogApiActions,
  CatalogPageActions,
  CatalogSessionActions
} from './catalog-store.actions';
import {
  SearchState,
  initialSearchState,
  isActiveRequest,
  normalizeQuery
} from './catalog.models';

export const catalogReducer = createReducer(
  initialSearchState,

  on(
    CatalogSessionActions.changed,
    (_state, { scopeKey, generation }): SearchState => ({
      ...initialSearchState,
      scopeKey,
      generation
    })
  ),

  on(
    CatalogPageActions.searchRequested,
    (state, action): SearchState => {
      if (
        state.scopeKey === null ||
        state.scopeKey !== action.scopeKey ||
        state.generation !== action.generation ||
        action.requestId.length === 0
      ) return state;

      return {
        ...state,
        query: normalizeQuery(action.query),
        status: 'loading',
        items: [],
        errorCode: null,
        activeRequestId: action.requestId
      };
    }
  ),

  on(
    CatalogApiActions.searchSucceeded,
    (state, action): SearchState => {
      if (!isActiveRequest(state, action)) return state;

      return {
        ...state,
        status: 'success',
        items: action.items,
        errorCode: null,
        activeRequestId: null
      };
    }
  ),

  on(
    CatalogApiActions.searchFailed,
    (state, action): SearchState => {
      if (!isActiveRequest(state, action)) return state;

      return {
        ...state,
        status: 'error',
        items: [],
        errorCode: action.errorCode,
        activeRequestId: null
      };
    }
  )
);
```

Reducer **không** gọi HTTP, `Date.now()`, Router, random hoặc inject service. Cùng previous state + action sẽ cho cùng next state. `Search Succeeded(A)` đến khi `activeRequestId=B` bị bỏ. Kết quả từ user A khi session đã chuyển sang B cũng bị bỏ do `scopeKey/generation` không khớp.

### 11.3. Vì sao action có scope mà `service.search(query)` không?

Service/SignalStore đọc scope từ instance state lúc method chạy. Với Store toàn cục, action có thể được dispatch từ nhiều nguồn ở nhiều thời điểm; thêm scope/generation cho phép reducer và Effect biết action có còn thuộc session hiện hành. Dù khác shape API, ba cách vẫn đáp ứng **cùng invariant**: đúng request, đúng session, đúng dữ liệu.

## 12. NgRx Effect: GET latest-only và hủy khi logout

Effect lắng nghe **search mới** và **session changed** trong cùng outer stream. `switchMap` hủy GET A khi B tới, cũng hủy mọi GET khi logout.

```ts
// catalog-store.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store } from '@ngrx/store';
import {
  EMPTY,
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';
import {
  CatalogApiActions,
  CatalogPageActions,
  CatalogSessionActions
} from './catalog-store.actions';
import { catalogFeature } from './catalog-store.selectors';
import {
  CatalogApi,
  classifySearchError
} from './catalog.api';
import { isActiveRequest } from './catalog.models';

@Injectable()
export class CatalogStoreEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(CatalogApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(
        CatalogPageActions.searchRequested,
        CatalogSessionActions.changed
      ),
      switchMap(action => {
        if (action.type === CatalogSessionActions.changed.type) {
          return EMPTY;
        }

        return of(action).pipe(
          // Reducer đã xử lý Search Requested.
          concatLatestFrom(() =>
            this.store.select(catalogFeature.selectCatalogState)
          ),
          switchMap(([request, state]) => {
            if (!isActiveRequest(state, request)) {
              return EMPTY;
            }

            const meta = {
              requestId: request.requestId,
              scopeKey: request.scopeKey,
              generation: request.generation
            };

            return this.api.search(state.query).pipe(
              map(items =>
                CatalogApiActions.searchSucceeded({
                  ...meta,
                  items
                })
              ),
              catchError(error =>
                of(CatalogApiActions.searchFailed({
                  ...meta,
                  errorCode: classifySearchError(error)
                }))
              )
            );
          })
        );
      })
    )
  );
}
```

**Luồng đầy đủ:** UI dispatch → reducer ghi loading/requestId → Effect đọc state sau reducer bằng `concatLatestFrom` → GET → action success/failure → reducer guard → selector cập nhật UI. `concatLatestFrom` chỉ ghép action với **Store Observable có latest value đồng bộ**, không có nhiệm vụ chờ cold HTTP; `switchMap` quản lý I/O.

`catchError` nằm **trong HTTP inner**, nên GET lỗi không làm outer Actions stream dừng. `switchMap` ngoài nghe session changed để cancel HTTP private. Nếu outcome A vẫn bị dispatch bởi nguồn khác, reducer guard vẫn bảo vệ state. Không dùng logic GET latest-only này nguyên xi cho POST/PATCH/booking vì unsubscribe client **không đảm bảo backend rollback**.

## 13. Selector, DI và component NgRx Store

### 13.1. Feature selector trả screen VM

```ts
// catalog-store.selectors.ts
import { createFeature, createSelector } from '@ngrx/store';
import { catalogReducer } from './catalog-store.reducer';
import { buildSearchVm } from './catalog.models';

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: catalogReducer
});

export const selectCatalogVm = createSelector(
  catalogFeature.selectCatalogState,
  buildSearchVm
);
```

NgRx Store có cả `store.select(selectCatalogVm)` và `store.selectSignal(selectCatalogVm)`. Do đó dùng Angular template Signals **không buộc migrate từ Store sang SignalStore**.

### 13.2. Root providers cho phiên bản NgRx Store

```ts
// app.config.ts — CHỈ dùng cho kiến trúc NgRx Store
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { catalogReducer } from './catalog-store.reducer';
import { CatalogStoreEffects } from './catalog-store.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ catalog: catalogReducer }),
    provideEffects(CatalogStoreEffects)
  ]
};
```

Không đăng ký trùng reducer `catalog` vào cả root map và `provideState(catalogFeature)` khi chưa chọn owner. Nếu dùng route-level `provideState` thì root `provideStore()` vẫn cần, và phải xét route injector lifecycle/feature registration.

### 13.3. Request ID được tạo bên ngoài reducer

```ts
// catalog-request-ids.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class CatalogRequestIds {
  private counter = 0;

  next(): string {
    this.counter += 1;
    return 'catalog-' + this.counter;
  }
}
```

Bộ đếm này chỉ phân biệt request **trong cùng một runtime dùng root instance**. Không đủ làm idempotency ID toàn cầu giữa tab/thiết bị. Reducer không tự sinh random/clock để tạo action metadata.

### 13.4. Component chỉ đọc VM và phát intent

```ts
// catalog-store-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import { CatalogPageActions } from './catalog-store.actions';
import {
  catalogFeature,
  selectCatalogVm
} from './catalog-store.selectors';
import { CatalogRequestIds } from './catalog-request-ids';

@Component({
  selector: 'app-catalog-store-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm(); as m) {
      <h2>Tìm bằng NgRx Store</h2>
      <input #q [value]="m.query" />
      <button
        [disabled]="!m.canSearch"
        (click)="search(q.value)"
      >Tìm</button>

      @if (m.status === 'signedOut') {
        <p>Chưa đăng nhập.</p>
      } @else if (m.isLoading) {
        <p>Đang tải...</p>
      } @else if (m.status === 'error') {
        <p role="alert">Không thể tìm sản phẩm.</p>
      } @else if (m.showEmpty) {
        <p>Không có kết quả.</p>
      } @else if (m.status === 'success') {
        <p>{{ m.count }} kết quả</p>
        @for (product of m.rows; track product.id) {
          <p>{{ product.name }} — {{ product.priceVnd }} VND</p>
        }
      }
    }
  `
})
export class CatalogStorePageComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(CatalogRequestIds);

  readonly vm = this.store.selectSignal(selectCatalogVm);
  private readonly current =
    this.store.selectSignal(catalogFeature.selectCatalogState);

  search(query: string): void {
    const { scopeKey, generation } = this.current();
    if (!scopeKey) return;

    this.store.dispatch(CatalogPageActions.searchRequested({
      query,
      requestId: this.ids.next(),
      scopeKey,
      generation
    }));
  }
}
```

Auth coordinator xử lý `CatalogSessionActions.changed` từ **nguồn xác thực đáng tin**, không cho user nhập scopeKey rồi tự set quyền. Component không tạo thêm writable copy của `items/status`. Với codebase thiên Observable, `store.select(selectCatalogVm)` + `AsyncPipe` cũng là giải pháp đúng và có teardown tự động theo view.

## 14. So ba phương án trên cùng timeline

```text
T0  Auth: scope=A/T1, generation=3.
T1  Search("angular") → GET A.
T2  User đổi Search("rxjs") → GET B; A phải unsubscribe.
T3  API B trả [P-3 RxJS Patterns, 140000 VND, stock 3].
T4  Nguồn ngoài vẫn phát callback/outcome của A muộn.
T5  Logout: scope=null, generation=4.
T6  Một response session A cũ xuất hiện sau logout.
```

| Mốc | Service Signals | SignalStore | NgRx Store | Kết quả VM |
| --- | --- | --- | --- | --- |
| T0 | `setSession(A,3)` | `setSession(A,3)` | `Session Changed(A,3)` | idle, no rows |
| T1 | `search('angular')` | `search('angular')` qua `rxMethod` | `Search Requested(A)` | loading angular |
| T2 | Unsubscribe A, mở B | `switchMap` cancel A, mở B | `switchMap` Effect cancel A | loading rxjs |
| T3 | Handler B cập nhật Signal | `tapResponse.next` patch state | `Succeeded(B)` vào reducer | success, P-3, count=1 |
| T4 | Guard metadata bỏ A | Guard request/scope bỏ A | Reducer bỏ Succeeded(A) | P-3 vẫn hiển thị |
| T5 | Unsubscribe B, reset signal | Command session reset + cancel | Session action reset + cancel | signedOut, empty |
| T6 | Bỏ callback scope cũ | Bỏ callback scope cũ | Bỏ outcome scope cũ | Vẫn signedOut |

Mỗi implementation tạo request ID theo cách riêng, nhưng đều có cùng invariant. **Hủy HTTP** ở producer và **không chấp nhận outcome cũ** ở state là hai lớp bảo vệ bổ sung, không được đánh đồng.

## 15. RxJS và HTTP: framework nào cũng cần chọn policy

| Yêu cầu | RxJS operator thường phù hợp | Lý do |
| --- | --- | --- |
| Search GET, chỉ kết quả mới nhất còn liên quan | `switchMap` | Query B cancel subscription của A |
| Các lệnh ghi phải xử lý tuần tự | `concatMap` | Giữ thứ tự, không bỏ lệnh |
| Upload nhiều phần độc lập | `mergeMap` với concurrency limit | Chạy song song có giới hạn |
| Submit single-flight bỏ click khi đang pending | `exhaustMap` | Chấp nhận bỏ sự kiện theo policy |
| GET nhiều entity song song, latest-only mỗi ID | `mergeMap + takeUntil` theo ID hoặc group có cleanup | Global `switchMap` sẽ hủy nhầm ID khác |

- Service Signals có thể dùng `Subject` + RxJS hoặc subscription có owner.
- SignalStore có thể dùng `rxMethod`.
- NgRx Store thường đặt logic trong `createEffect`.

**Operator được chọn theo nghiệp vụ, không theo tên công nghệ.** `switchMap` không làm rollback POST đã commit ở server. `concatLatestFrom` chỉ đọc snapshot từ Store và không chờ cold HTTP trả về.

### 15.1. Lỗi phải được xử lý ở đúng inner

Trong service Signals, subscription có `error` callback. Trong SignalStore, `tapResponse`/inner `catchError` xử lý lỗi. Trong NgRx Effect, `catchError` đặt trong HTTP inner để lần search sau vẫn chạy. Nếu một lỗi HTTP làm subscription lắng nghe toàn bộ query/action stream chấm dứt, user không thể retry như mong đợi.

### 15.2. Latest client request không phải latest server state

`requestId` biết request nào client muốn ưu tiên; nó **không chứng minh** giá và tồn kho server vẫn mới. Cache HTTP cần key gồm query, scope, TTL/invalidation; backend có thể cung cấp revision/ETag để revalidate. Khi checkout, backend vẫn quyết định giá/tồn kho/quyền cuối cùng. Memoization của `computed` hoặc `createSelector` **không thay HTTP cache**.

### 15.3. Đọc state lúc action hay lúc thực thi?

Service và SignalStore chụp scope/generation khi method bắt đầu GET. NgRx Effect đọc state sau reducer trong pipeline. Nếu một operation được xếp hàng vài giây rồi **mới đọc state**, giá trị đọc có thể khác lúc user bấm. Phải quyết định rõ “snapshot at intent” hay “latest at execution”; không di chuyển vị trí đọc selector qua `concatMap`/delay rồi giả rằng semantics không đổi.

## 16. Provider scope, auth và SSR: so theo vòng đời

| Scope | Service Signals | SignalStore | NgRx Store |
| --- | --- | --- | --- |
| Component | `providers:[Service]` | `providers:[SignalStore]` | Thường dùng local Signal/service cho state ngắn hạn |
| Route | Provide tại route/ancestor | Provide tại route/ancestor | `provideState`/`provideEffects` theo route |
| Root | `providedIn:'root'` | `signalStore({providedIn:'root'},...)` | `provideStore` + reducers/Effects |

**Route injector không nhất thiết destroy đúng khi component destroy** (tùy Router strategy/version). Với state private, đừng chỉ trông vào navigation. Session change phải reset state và dừng producer HTTP.

### 16.1. Scope giống nhưng generation khác

Một user A logout rồi đăng nhập lại A: `scopeKey` có thể vẫn bằng `ACCOUNT-A/TENANT-1`, nhưng generation phải tăng. Nếu response thuộc generation 3 tới khi generation 5 đã active, cần reject. Trong ba implementation, metadata captured khi GET bắt đầu phải được so với state hiện hành trước khi ghi.

### 16.2. Không coi readonly Signal là bảo mật

`asReadonly()`/`withState`/selectors bảo vệ API cập nhật trong code, không phải ranh giới authorization. Browser code/devtools có thể bị người dùng sửa; backend phải xác thực và phân quyền. Không lưu token, password, raw HTTP headers vào SignalStore hoặc NgRx action log.

### 16.3. SSR phải cô lập private state theo request

Trong Angular SSR, tránh module-level mutable cache dùng chung tất cả HTTP requests server. Root DI của browser khác biến toàn cục ở server process. Store/service/cache private cần isolation theo SSR request, session và tenant; browser-only globals như `window`/`localStorage` phải guard hoặc dùng adapter.

## 17. Debug, action history và khả năng kiểm thử

### 17.1. Service Signals

Có thể đặt breakpoint vào `search()`/`setSession()`, xem Signal graph bằng Angular DevTools khi hỗ trợ, log các state transitions an toàn và unit test methods. Nhưng một **chuỗi action có type + replay reducer** không tự xuất hiện. Muốn trace “ai sửa field nào?”, nhóm phải đặt convention instrumentation riêng.

### 17.2. SignalStore

Methods rõ tên và reusable features hỗ trợ maintainability; Angular Signal graph có thể hỗ trợ quan sát. NgRx Signals còn có plugin Events và các giải pháp instrumentation tùy version. **Core SignalStore không mặc nhiên tương đương NgRx Store DevTools/time-travel với action log**; nếu nhu cầu bắt buộc là event history, hãy kiểm tra plugin cụ thể hoặc dùng NgRx Store cho event backbone.

### 17.3. NgRx Store

Action/reducer/selector chuẩn hóa đường đi của transition. `@ngrx/store-devtools` hỗ trợ xem action/state và time-travel debug. Đây là lợi thế thực tế khi nhiều nguồn event liên feature và team cần kiểm soát ai dispatch cái gì. Đổi lại, action schema, reducer/effect wiring và test cho nhiều lớp tạo thêm ceremony.

**Không nhầm Redux DevTools với audit log nghiệp vụ bền vững**; replay reducer khác hoàn toàn re-run Effects có POST/PUT thật. Audit pháp lý cần backend receipts/events, versioning, retention và tính toàn vẹn dữ liệu.

### 17.4. Cả ba đều test được

| Câu hỏi kiểm thử | Service Signals | SignalStore | NgRx Store |
| --- | --- | --- | --- |
| State sau thao tác? | Gọi method, đọc Signal | Gọi method, đọc Signal | Gửi action, đọc reducer/selector |
| Query B cancel A? | Fake API + subscription teardown | `rxMethod` + fake API/HttpTestingController | Effect + HttpTestingController |
| Response muộn không ghi? | Guard trong callback | Guard trong `tapResponse` | Guard pure reducer |
| Logout xóa dữ liệu? | `setSession(null,...)` | `setSession(null,...)` | Session action vào reducer |
| Một chuyển đổi state thuần? | Test function/VM nếu tách | Test computed/method có TestBed | Test reducer trực tiếp không cần DI |
| Action history/time travel? | Tự thiết kế | Plugin/instrumentation nếu cần | Store DevTools là luồng tiêu chuẩn |

## 18. Chọn theo nhu cầu chứ không theo số dòng code

| Bối cảnh | Lựa chọn thường cân nhắc | Vì sao |
| --- | --- | --- |
| Popover/accordion/filter cục bộ đơn giản | Local `signal()` hoặc service Signals | Ít ceremony, owner rõ |
| Wizard nhiều bước có derived flags và GET/RxJS | SignalStore theo route | State/method/async có convention |
| Feature search reuse nhiều màn hình/team | SignalStore + reusable features | Composition/typed contracts |
| Checkout có nhiều nguồn action và trace cross-feature | NgRx Store/Effects | Event lineage và pure reducers |
| App NgRx Store lớn đang ổn định | Tiếp tục Store; thêm SignalStore cho feature local khi hợp lý | Tránh rewrite toàn bộ |
| Component OnPush chỉ muốn đọc Signal | Cả ba đều đáp ứng | NgRx Store có `selectSignal` |
| Entity CRUD lớn | `@ngrx/entity` hoặc `@ngrx/signals/entities` đúng kiến trúc | Không tự có cache/auth policy |
| Audit giao dịch thật | Backend event/receipt + frontend state manager tùy nhu cầu | Frontend action log không đủ |

### 18.1. Bộ câu hỏi quyết định

1. **Ai sở hữu state?** Component, route, root hay nhiều route chia sẻ?
2. **Ai ghi?** Một owner, nhiều features methods, hay nhiều producers cần action log?
3. **Cần replay/DevTools đến mức nào?** Có nhu cầu debug theo từng event thực tế không?
4. **Async phức tạp đến đâu?** Search latest-only hay mutation có queue, retry, dedup, auth?
5. **Nhóm đã có convention nào?** Di chuyển sang framework mới có giải quyết vấn đề đo được không?

Nếu một service Signals đang có nhiều writable state, subscriptions và update logic rải rác, SignalStore có thể chuẩn hóa cấu trúc. Nếu cần event flow liên tính năng và time-travel, NgRx Store là ứng viên mạnh. Nếu chỉ một bộ lọc local 10 dòng, cả hai loại Store có thể là overengineering.

## 19. Lộ trình chuyển đổi và cách cùng tồn tại

### 19.1. Service Signals → SignalStore

Đừng bắt đầu bằng việc thay mọi `signal()` thành `withState` rồi quên logic. Trình tự nên là:

1. **Chốt owner:** instance component, route hay root? Giữ nguyên scope khi chuyển đổi nếu không có yêu cầu thay đổi.
2. **Ghi lại state contract:** `query/status/items/errorCode/activeRequestId/scopeKey/generation`, những thứ computed và những invariant không được vi phạm.
3. **Phân loại methods:** đồng bộ như `setSession`, thay state; bất đồng bộ như `search`, điều phối GET.
4. **Chuyển state:** private `signal<SearchState>` sang `withState`; derived VM sang `withComputed`.
5. **Chuyển updater:** `writableState.update` sang `patchState(store, ...)`; không để component tự ghi state.
6. **Chuyển async:** manual subscription hoặc Subject pipeline sang `rxMethod` với flattening/cancellation tương đương.
7. **Giữ session boundary:** logout phải cancel HTTP và clear state private, không chỉ set một field `signedOut`.
8. **Chạy lại behavior tests:** query A/B, lỗi, retry, cancel, logout, dữ liệu tới muộn và destroy.
9. **Xóa owner cũ:** khi SignalStore đã thay thế service, không giữ đồng thời hai writable collections cùng thông tin rồi tự sync vòng.
10. **Đo trước/sau:** thời gian implement một feature, lỗi race, khả năng debug/maintain, không chỉ số dòng code.

### 19.2. SignalStore → NgRx Store khi cần event lineage

Khi nhiều nguồn phát thay đổi cùng một global domain hoặc cần action timeline, có thể chuyển:

| Thành phần SignalStore | Mapping sang NgRx Store |
| --- | --- |
| `withState` | `initialState` + reducer state |
| `patchState` trong method | Action biểu đạt ý định/kết quả → pure reducer |
| `withComputed` | `createSelector` |
| `rxMethod` HTTP | NgRx Effect nghe action |
| Method `search(query)` | `Search Requested({query,requestId,...})` |
| Method `setSession` | `Session Changed(...)` |
| Component gọi method | Component dispatch action |
| Component đọc SignalStore signals | `Store.selectSignal`/`AsyncPipe` |

**Không chuyển 1:1 mọi setter thành một action `Set State` mơ hồ.** Hãy đặt tên event có ngữ nghĩa và chuyển nội dung IO sang Effect. Outcome HTTP phải mang correlation metadata từ lúc request bắt đầu, không lấy ID mới nhất gắn lên response cũ.

### 19.3. Giữ global Store và local SignalStore song song đúng cách

Một hệ thống có thể giữ **NgRx Store cho sản phẩm/session/cart global** và dùng **Signal hoặc SignalStore cho filter/modal local**. Điều kiện là không có **hai owner writable cùng một dữ liệu**.

```ts
// Global NgRx Store sở hữu dữ liệu kết quả;
// component chỉ sở hữu filter UI riêng, không sao chép products.
import {
  Component,
  computed,
  inject,
  signal
} from '@angular/core';
import { Store } from '@ngrx/store';
import { selectCatalogVm } from './catalog-store.selectors';

@Component({
  selector: 'app-local-catalog-filter',
  standalone: true,
  template: `
    <input #filter placeholder="Lọc trong các kết quả hiện có" />
    <button (click)="setQuery(filter.value)">Lọc cục bộ</button>
    @for (product of visibleProducts(); track product.id) {
      <p>{{ product.name }} — {{ product.priceVnd }} VND</p>
    }
  `
})
export class CatalogFilterComponent {
  private readonly globalStore = inject(Store);

  // Dữ liệu sản phẩm là projection readonly từ NgRx Store.
  readonly globalVm =
    this.globalStore.selectSignal(selectCatalogVm);

  // Filter là state UI local, không gửi ngược vào global Store.
  readonly localQuery = signal('');

  readonly visibleProducts = computed(() => {
    const query =
      this.localQuery().trim().toLocaleLowerCase('vi');

    return this.globalVm().rows.filter(product =>
      product.name.toLocaleLowerCase('vi').includes(query)
    );
  });

  setQuery(query: string): void {
    this.localQuery.set(query);
  }
}
```

`selectCatalogVm` ở mục 13 đọc và kiểm tra session từ state chủ sở hữu; component chỉ bổ sung một điều kiện lọc trên các kết quả đã có. Với dữ liệu private, global Store vẫn phải reset và backend vẫn phải authz khi logout. Nếu UI phức tạp hơn, `localQuery` có thể chuyển thành một SignalStore local có methods/computed riêng, **không** copy sản phẩm global vào một writable entity state khác để đồng bộ hai chiều. Tránh vòng `Store → SignalStore → Store`.

### 19.4. Phần nào không nên migrate?

Những nguồn sự thật liên tài khoản đã có action history, reducer tests, selectors và Effects ổn định có thể được **giữ nguyên**. Với mỗi feature, chỉ migrate nếu có lợi ích rõ: giảm logic vòng đời phân tán, reuse request metadata, đơn giản hóa local feature hoặc cải thiện trace. Một kế hoạch “migrate tất cả từ Store sang SignalStore vì Signals mới” thường tạo rủi ro cao mà chưa chỉ ra vấn đề được giải quyết.

## 20. Test phương án A — Service Signals với HTTP thật giả lập

Test này dùng Angular `HttpTestingController` để kiểm tra **HTTP A bị hủy khi B bắt đầu**, B trả đúng data, session reset xóa dữ liệu. Không cần backend hoặc subscription thủ công trong component.

### 20.1. Setup

```ts
// catalog-signals.service.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { CatalogSignalsService } from './catalog-signals.service';

describe('CatalogSignalsService', () => {
  let service: CatalogSignalsService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CatalogSignalsService,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    service = TestBed.inject(CatalogSignalsService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các tests dưới đây nằm trong describe này.
});
```

`provideHttpClient()` phải đứng **trước** `provideHttpClientTesting()`, để test backend override đúng các providers của HttpClient.

### 20.2. A bị unsubscribe, B thắng

```ts
it('search B hủy A và hiển thị sản phẩm B', () => {
  service.setSession('ACCOUNT-A/TENANT-1', 3);

  service.search('angular');
  const reqA = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'angular'
  );
  expect(service.state().status).toBe('loading');

  service.search('rxjs');

  expect(reqA.cancelled).toBeTrue();

  const reqB = http.expectOne(req =>
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'rxjs'
  );

  reqB.flush([
    { id: 'P-3', name: 'RxJS Patterns',
      priceVnd: 140_000, stock: 3 }
  ]);

  expect(service.state().status).toBe('success');
  expect(service.state().query).toBe('rxjs');
  expect(service.vm().count).toBe(1);
  expect(service.vm().rows[0].id).toBe('P-3');
  expect(service.state().activeRequestId).toBeNull();
});
```

### 20.3. Logout hủy GET và xóa data

```ts
it('logout hủy in-flight GET và reset private state', () => {
  service.setSession('ACCOUNT-A/TENANT-1', 3);
  service.search('angular');

  const request = http.expectOne(req =>
    req.url === '/api/catalog/search'
  );

  service.setSession(null, 4);

  expect(request.cancelled).toBeTrue();
  expect(service.state().items).toEqual([]);
  expect(service.vm().status).toBe('signedOut');
  expect(service.vm().count).toBe(0);
});
```

### 20.4. API dữ liệu sai contract không được ghi vào state

```ts
it('invalid JSON sản phẩm thành invalid_response', () => {
  service.setSession('ACCOUNT-A/TENANT-1', 3);
  service.search('angular');

  http.expectOne(req =>
    req.url === '/api/catalog/search'
  ).flush([
    { id: 'P-1', name: 'Angular Signals',
      priceVnd: -500, stock: 5 }
  ]);

  expect(service.state().status).toBe('error');
  expect(service.state().errorCode).toBe('invalid_response');
  expect(service.state().items).toEqual([]);
});
```

### 20.5. Lifetime của instance

Service được provide trong component có `ngOnDestroy()` sẽ unsubscribe khi DI owner destroy. Trong test, nếu gọi `TestBed.resetTestingModule()` khi request còn pending, instance được destroy và phải có client teardown. Nhưng đừng chỉ test teardown lúc destroy: test `search B hủy A` chứng minh **latest-only khi service vẫn sống**, hai behavior khác nhau.

## 21. Test phương án B — SignalStore bằng public methods và Signals

Với SignalStore, ta gọi `setSession`/`search` rồi đọc `store.status()`, `store.items()` và `store.resultCount()`. Mục tiêu là kiểm tra behavior giống service nhưng thông qua `rxMethod` và `patchState`.

### 21.1. Setup TestBed

```ts
// catalog-signal-store.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { CatalogSignalStore } from './catalog-signal-store';

describe('CatalogSignalStore', () => {
  let store: InstanceType<typeof CatalogSignalStore>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CatalogSignalStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(CatalogSignalStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });
});
```

`InstanceType<typeof CatalogSignalStore>` thể hiện kiểu instance của injectable class được `signalStore` tạo; dự án có thể để TypeScript suy kiểu ở dòng `const store = TestBed.inject(...)`, không cần ép kiểu `any`.

### 21.2. Search A/B và computed

```ts
it('rxMethod cancel A; withComputed cập nhật count', () => {
  store.setSession('ACCOUNT-A/TENANT-1', 3);

  store.search('angular');
  const reqA = http.expectOne(req =>
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'angular'
  );

  expect(store.status()).toBe('loading');
  expect(store.isLoading()).toBeTrue();

  store.search('rxjs');
  expect(reqA.cancelled).toBeTrue();

  const reqB = http.expectOne(req =>
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'rxjs'
  );

  reqB.flush([
    { id: 'P-3', name: 'RxJS Patterns',
      priceVnd: 140_000, stock: 3 }
  ]);

  expect(store.status()).toBe('success');
  expect(store.query()).toBe('rxjs');
  expect(store.items().map(item => item.id)).toEqual(['P-3']);
  expect(store.resultCount()).toBe(1);
  expect(store.isLoading()).toBeFalse();
});
```

### 21.3. Reset cắt request ngay

```ts
it('setSession(null,4) cancel GET và clear state', () => {
  store.setSession('ACCOUNT-A/TENANT-1', 3);
  store.search('angular');

  const req = http.expectOne(req =>
    req.url === '/api/catalog/search'
  );

  store.setSession(null, 4);

  expect(req.cancelled).toBeTrue();
  expect(store.scopeKey()).toBeNull();
  expect(store.generation()).toBe(4);
  expect(store.items()).toEqual([]);
  expect(store.activeRequestId()).toBeNull();
  expect(store.canSearch()).toBeFalse();
});
```

### 21.4. Failure và retry

```ts
it('HTTP 503 ghi error; lần search sau vẫn hoạt động', () => {
  store.setSession('ACCOUNT-A/TENANT-1', 3);
  store.search('angular');

  http.expectOne(req =>
    req.url === '/api/catalog/search'
  ).flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(store.status()).toBe('error');
  expect(store.errorCode()).toBe('network');

  store.search('rxjs');
  http.expectOne(req =>
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'rxjs'
  ).flush([
    { id: 'P-3', name: 'RxJS Patterns',
      priceVnd: 140_000, stock: 3 }
  ]);

  expect(store.status()).toBe('success');
  expect(store.resultCount()).toBe(1);
});
```

Ở `classifySearchError` của bài, HTTP 503 được chuẩn hóa thành `network`. Trong ứng dụng thật có thể tách thêm `server`; test phải khớp đúng enum contract được định nghĩa, không tự suy mã lỗi từ status text.

### 21.5. Kiểm tra teardown khi injector destroy

Một `rxMethod` được tạo trong injection context dùng cleanup khi owner injector bị destroy. Unit test có thể mở GET, giữ `TestRequest`, gọi `TestBed.resetTestingModule()` rồi xác nhận `cancelled`, với điều kiện môi trường TestBed thực hủy providers. Đây là **lifecycle test**, độc lập với test A/B latest-only.

## 22. Test phương án C — NgRx reducer, selector và Effect

Một ưu điểm của NgRx Store là có thể test **reducer transition thuần** mà không cần Angular DI, rồi test riêng Effect và Store integration.

### 22.1. Pure reducer test: nhận B, bỏ A

```ts
// catalog-store.reducer.spec.ts
import {
  CatalogApiActions,
  CatalogPageActions,
  CatalogSessionActions
} from './catalog-store.actions';
import { catalogReducer } from './catalog-store.reducer';
import { initialSearchState } from './catalog.models';

const scopeA = 'ACCOUNT-A/TENANT-1';

const sessionA = CatalogSessionActions.changed({
  scopeKey: scopeA,
  generation: 3
});

const searchA = CatalogPageActions.searchRequested({
  query: 'angular',
  requestId: 'A',
  scopeKey: scopeA,
  generation: 3
});

const searchB = CatalogPageActions.searchRequested({
  query: 'rxjs',
  requestId: 'B',
  scopeKey: scopeA,
  generation: 3
});

it('succeeded(A) muộn không ghi đè loading(B)', () => {
  const ready = catalogReducer(initialSearchState, sessionA);
  const loadingA = catalogReducer(ready, searchA);
  const loadingB = catalogReducer(loadingA, searchB);

  const lateA = catalogReducer(
    loadingB,
    CatalogApiActions.searchSucceeded({
      items: [
        { id: 'P-1', name: 'Angular Signals',
          priceVnd: 180_000, stock: 5 }
      ],
      requestId: 'A',
      scopeKey: scopeA,
      generation: 3
    })
  );

  expect(lateA).toBe(loadingB);
  expect(lateA.query).toBe('rxjs');
  expect(lateA.activeRequestId).toBe('B');
});

it('session mới xóa item và chặn outcome session cũ', () => {
  const loadingA = catalogReducer(
    catalogReducer(initialSearchState, sessionA),
    searchA
  );

  const logout = catalogReducer(
    loadingA,
    CatalogSessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  const stale = catalogReducer(
    logout,
    CatalogApiActions.searchSucceeded({
      items: [
        { id: 'P-1', name: 'Angular Signals',
          priceVnd: 180_000, stock: 5 }
      ],
      requestId: 'A',
      scopeKey: scopeA,
      generation: 3
    })
  );

  expect(stale).toBe(logout);
  expect(stale.items).toEqual([]);
  expect(stale.scopeKey).toBeNull();
});
```

### 22.2. Selector test: empty khác loading

```ts
// catalog-store.selectors.spec.ts
import { selectCatalogVm } from './catalog-store.selectors';

it('showEmpty chỉ true khi search thành công rỗng', () => {
  const loading = {
    ...initialSearchState,
    scopeKey: scopeA,
    generation: 3,
    status: 'loading' as const,
    activeRequestId: 'A'
  };

  const successEmpty = {
    ...loading,
    status: 'success' as const,
    activeRequestId: null,
    items: []
  };

  expect(selectCatalogVm.projector(loading).showEmpty)
    .toBeFalse();
  expect(selectCatalogVm.projector(successEmpty).showEmpty)
    .toBeTrue();
});
```

### 22.3. Test Effect với Store thật và fake Actions

`provideMockActions` cung cấp action stream cho Effect nhưng **không tự dispatch** vào Store. Nếu Effect đọc post-reducer Store bằng `concatLatestFrom`, test phải **dispatch vào Store trước**, rồi phát action vào mock Actions, hoặc dùng full integration provider cho Effects.

```ts
// catalog-store.effects.spec.ts — setup
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Action, provideStore, Store } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';

import { CatalogStoreEffects } from './catalog-store.effects';
import { catalogReducer } from './catalog-store.reducer';

describe('CatalogStoreEffects', () => {
  let actions$: Subject<Action>;
  let store: Store;
  let effects: CatalogStoreEffects;
  let http: HttpTestingController;

  beforeEach(() => {
    actions$ = new Subject<Action>();

    TestBed.configureTestingModule({
      providers: [
        provideStore({ catalog: catalogReducer }),
        CatalogStoreEffects,
        provideMockActions(() => actions$),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    effects = TestBed.inject(CatalogStoreEffects);
    http = TestBed.inject(HttpTestingController);
  });

  function send(action: Action): void {
    store.dispatch(action);
    actions$.next(action); // mô phỏng post-reducer Actions
  }

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các it(...) sau nằm trong describe và dùng send().
});
```

### 22.4. Effect GET B cancel A và phát outcome đúng ID

```ts
it('Effect hủy A, trả success B có correlation metadata', () => {
  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action)
  );

  send(sessionA);
  send(searchA);

  const reqA = http.expectOne(req =>
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'angular'
  );

  send(searchB);

  expect(reqA.cancelled).toBeTrue();

  const reqB = http.expectOne(req =>
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'rxjs'
  );

  reqB.flush([
    { id: 'P-3', name: 'RxJS Patterns',
      priceVnd: 140_000, stock: 3 }
  ]);

  expect(emitted).toEqual([
    CatalogApiActions.searchSucceeded({
      requestId: 'B',
      scopeKey: scopeA,
      generation: 3,
      items: [
        { id: 'P-3', name: 'RxJS Patterns',
          priceVnd: 140_000, stock: 3 }
      ]
    })
  ]);

  sub.unsubscribe();
});
```

### 22.5. Logout hủy in-flight GET

```ts
it('Session Changed(null,4) hủy GET của A', () => {
  const sub = effects.search$.subscribe();

  send(sessionA);
  send(searchA);

  const reqA = http.expectOne(req =>
    req.url === '/api/catalog/search'
  );

  send(CatalogSessionActions.changed({
    scopeKey: null,
    generation: 4
  }));

  expect(reqA.cancelled).toBeTrue();

  sub.unsubscribe();
});
```

Vì test trên **chỉ subscribe output Effect**, action `Search Succeeded(B)` không được auto-dispatch trở lại Store. Đó là lý do ta có **reducer tests riêng**. Nếu muốn kiểm thử full end-to-end, đăng ký Effects thật với `provideEffects(CatalogStoreEffects)` và dispatch input actions, không đồng thời tự subscribe `effects.search$` để tránh hai HTTP requests.

## 23. Bài thực hành: chọn kiến trúc, bảo toàn behavior

Đề: một feature tìm kiếm sản phẩm có status `idle/loading/success/error`, nhận query và session. Ba phương án service Signals, SignalStore và NgRx Store đều phải cho **cùng behavior người dùng thấy**. Dùng dữ kiện mục 4; nếu tự viết code, chọn đúng một kiến trúc trước rồi dùng bảng tương đương để chuyển sang hai kiến trúc còn lại.

### 23.1. Timeline

| Mốc | Sự kiện |
| --- | --- |
| T0 | Auth A/T1 generation3, chưa tìm |
| T1 | Search angular → GET A pending |
| T2 | User search rxjs → GET B pending |
| T3 | API B trả P-3 RxJS Patterns giá140.000 VND, stock3 |
| T4 | Một nguồn khác trả result của A gồm P-1 đến muộn |
| T5 | Search `ngrx` → GET C pending |
| T6 | HTTP C lỗi 503 |
| T7 | User retry `ngrx` → GET D |
| T8 | HTTP D thành công: P-2 NgRx Store, giá260.000 VND, stock0 |
| T9 | Logout A → null/generation4 |
| T10 | Login B/T1 generation5; response cũ của A có thể tới muộn |

### 23.2. Câu hỏi

1. Phân loại `query/items/status/requestId/scope/generation` thành source state và `count/showEmpty/isLoading` thành derived state. Vì sao không lưu tất cả flags dưới dạng writable?
2. Với service Signals, những method nào cần public và field nào phải private? Khi component destroy, HTTP nào phải unsubscribe?
3. Với SignalStore, chuyển các field thành `withState`, derived thành `withComputed`, side effect thành `withMethods + rxMethod` như thế nào?
4. Vì sao `rxMethod` dùng `switchMap` cho search và vì sao action reset session phải đi qua cùng cancellation controller?
5. Với NgRx Store, chọn action names, reducer transitions và Effect outcome payload nào để bỏ stale A ở T4?
6. Ở T3, `rows/count/showEmpty` là bao nhiêu? Tại sao P-1 không được xuất hiện dù GET A đã từng bắt đầu?
7. T6, UI hiển thị gì? `showEmpty` có true không? Lần retry D còn hoạt động không?
8. T8, P-2 có stock0; có thể hiển thị kết quả tìm kiếm này không? Có đồng nghĩa user được mua không?
9. T9–T10, `scopeKey/generation` phải bảo vệ điều gì? Backend vẫn có trách nhiệm gì?
10. So sánh `providers:[LocalService]`, `providers:[LocalSignalStore]` và `provideStore(...)` về lifetime.
11. Khi nào nên dùng `Store.selectSignal` để **giữ nguyên NgRx Store** thay vì migrate vì template muốn Signals?
12. Một nhóm cần action history/time-travel debug cho tất cả nghiệp vụ checkout: chọn kiến trúc nào, và dữ liệu nào vẫn phải lưu phía backend?
13. Một wizard 3 bước chỉ dùng trong route, không cần action log: phương án nào ít ceremony mà vẫn có structure reusable?
14. Nếu có hai page cùng cần products global nhưng filter UI riêng, làm sao tránh hai writable owners cùng dữ liệu?
15. Đổi search GET thành POST thanh toán: vì sao không được copy `switchMap` latest-only?
16. Viết tối thiểu một test cancellation A/B và một test reject session A sau logout cho kiến trúc bạn chọn.

## 24. Lời giải và tiêu chí tự đối chiếu

| Mốc | State/VM kỳ vọng |
| --- | --- |
| T0 | `status=idle`, query rỗng, count0, không có error |
| T1 | `status=loading`, query angular, items rỗng, active A |
| T2 | `status=loading`, query rxjs, A unsubscribe, active B |
| T3 | `status=success`, items [P-3], count1, showEmpty=false |
| T4 | Outcome A cũ bị ignore; vẫn là [P-3] |
| T5 | loading C, query ngrx, items clear |
| T6 | error, mã `network` theo demo, showEmpty=false, không có items |
| T7 | loading D (ngrx), lỗi trước clear, cho retry |
| T8 | success, [P-2], count1, stock0; hiển thị được nhưng không nên cho đặt hàng nếu backend hết hàng |
| T9 | signedOut, scope null, generation4, items=[], query reset |
| T10 | Login B generation5 → idle, chưa reuse kết quả A; outcome A bị guard loại |

**T3:** P-3 giá **140.000 VND**, tồn kho 3. Đây là dữ liệu để hiển thị từ GET, **không phải giá chính thức đã chốt**. **T8:** P-2 giá **260.000 VND**, tồn kho 0; search vẫn có thể trả kết quả nhưng nút thêm vào giỏ nên disabled; backend vẫn xác thực tồn kho khi mua.

**Mục 1:** source state là `query/status/items/errorCode/activeRequestId/scopeKey/generation`. `count` = `items.length`, `isLoading` = `status==='loading'` với session hợp lệ; `showEmpty` chỉ đúng khi success nhưng items rỗng. Tính từ computed/selector thay vì lưu flags writable để không lệch nhau.

**Mục 2:** service giữ `private writableState`, `private currentSubscription`, các phương thức `search`/`setSession` public; `vm/state` public readonly. Component destroy cleanup subscription nếu service có component provider. Search B hủy A trong **cùng lifetime**, không chỉ tại destroy.

**Mục 3–4:** SignalStore với `withState` cho nguồn, `withComputed` cho flags, `withMethods` cho API update; `rxMethod` xử lý command stream. `switchMap` latest-only; session change đi qua pipeline để cancel HTTP ngay. Nếu dùng debounce, không delay sự kiện logout/reset.

**Mục 5:** `Search Requested(query,requestId,scope,generation)` → reducer loading; Effect GET → `Search Succeeded/Failed` mang metadata captured; reducer so current active request/scope/generation. T4 A bị từ chối ngay cả khi callback của nguồn ngoài vẫn cố dispatch.

**Mục 6–9:** response 503 là lỗi network/server theo contract, **không phải kết quả success rỗng**. Logout xóa private cache/Store và cancel in-flight GET; session B không được nhận data A. Backend vẫn cần authz.

**Mục 10–14:** scope theo owner; nếu nhiều page đọc products global, giữ một data owner (NgRx Store hoặc một shared service/SignalStore), còn filter cục bộ là Signal/SignalStore riêng. NgRx Store với `selectSignal` đáp ứng template Signals. Event lineage mạnh là lý do cân nhắc NgRx Store; frontend DevTools không thay backend event/receipt storage.

**Mục 15–16:** `switchMap` chỉ phù hợp với request đọc không còn giá trị khi query mới tới. Với POST thanh toán, cancel subscription không bảo đảm rollback; phải có operator và server idempotency phù hợp. Test tối thiểu kiểm tra `reqA.cancelled===true` khi B bắt đầu và action outcome A bị guard sau reset generation.

## 25. Những sai lầm dễ gặp khi so sánh ba kiến trúc

### 25.1. “Dùng Signals thì không cần RxJS”

Signals xử lý phản ứng đồng bộ; HTTP, debounce, cancel, retry và streams bất đồng bộ vẫn cần giải pháp. Có thể dùng RxJS, resources hoặc abstractions khác, nhưng không tự biến HTTP thành computed đồng bộ.

### 25.2. “SignalStore là NgRx Store có API Signals”

SignalStore core chủ yếu method/feature-centric, không bắt action/reducer cho mọi update. NgRx Store có action timeline, pure reducers và selectors. Cả hai đều tích hợp Angular Signals, nhưng đường ghi state khác nhau.

### 25.3. “NgRx Store không dùng được Signals”

`Store.selectSignal` đã hỗ trợ component đọc selector như Angular Signal; không migrate chỉ để loại `AsyncPipe` khi Store vẫn đáp ứng tốt.

### 25.4. “SignalStore chỉ dành cho component local”

SignalStore có thể provide root hoặc route; state có thể shared. Quy mô owner và chính sách event là hai chiều khác nhau.

### 25.5. “Service Signals không test được”

Có thể inject fake API, gọi public method, đọc Signals và kiểm tra subscription teardown như mọi Angular service. Lợi ích của SignalStore là conventions/composition, không phải phép màu testability.

### 25.6. “Dùng rxMethod là tự hủy mọi request cũ”

`rxMethod` kết nối method với RxJS; muốn latest-only phải dùng `switchMap` hoặc policy tương đương. Nếu dùng `mergeMap`, requests vẫn có thể chạy song song theo ngữ nghĩa.

### 25.7. “Chỉ hủy request là không thể có stale data”

Outcome cũ có thể đến từ cache, Effect khác hoặc async callback không tuân hủy. Cần correlation guard ở điểm ghi state, session reset và cache invalidation.

### 25.8. “Chỉ có requestId là đủ cho bảo mật”

Cùng requestId hoặc entity ID có thể xuất hiện qua account/tenant khác. Giữ `scopeKey/generation` từ auth coordinator, reset private data và backend enforce authorization.

### 25.9. “Computed/selector là HTTP cache”

Memoization của derived state không có TTL, ETag, auth-scope key, freshness hay invalidation server. Tách HTTP cache policy riêng.

### 25.10. “Service root hoặc SignalStore root tự reset khi đóng route”

Root instance sống xuyên route. Nếu private state cần clear khi logout, phải reset ngay cả khi component bị destroy.

### 25.11. “Migrate bằng hai writable bản sao và effect sync hai chiều”

`Store → SignalStore → Store` có thể tạo vòng feedback, cập nhật sai thứ tự và hai nguồn sự thật. Chọn một owner; source thứ hai chỉ đọc projection hoặc nắm state khác.

### 25.12. “Muốn time-travel thì replay cả Effects”

Phát lại action có thể gửi lại HTTP POST/PATCH. Replay reducer thuần là một việc, replay side effects có thật là việc khác. Debugging history không tự thành audit log.

### 25.13. “Có cùng một quy tắc RxJS cho mọi request”

Search GET latest-only thường dùng `switchMap`; đặt hàng/mutation có contract xử lý và idempotency khác. Chọn theo nghiệp vụ, không theo framework.

### 25.14. “Một error có nghĩa kết quả rỗng”

HTTP failure phải có `status='error'`; `showEmpty` chỉ đúng khi GET thành công với items rỗng. Cả ba kiến trúc cần cùng state machine rõ.

## 26. Checklist code review và tài liệu đối chiếu

- Bài toán là state local, route-scoped hay global? Provider scope có phù hợp?
- Đã xác định **một owner writable** cho từng nguồn data?
- Derived data có nằm trong `computed`/`withComputed`/`createSelector` thay vì state copy?
- API cập nhật có rõ ý định: service method, SignalStore method hay NgRx action?
- Nếu cần action history, có giải thích vì sao NgRx Store tốt hơn một method-only owner?
- Nếu dùng SignalStore, các feature `withState/withComputed/withMethods` có tách trách nhiệm rõ?
- `rxMethod` có đúng injection context và flattening/cancellation policy?
- Có dùng `withHooks` đúng lifecycle, không tạo subscription bị bỏ quên?
- NgRx Store có reducer thuần và Effect xử lý HTTP, `catchError` ở inner?
- NgRx Store component có thể đọc `selectSignal` thay vì tạo writable copy?
- Service Signals có giới hạn API ghi bằng private signal + readonly public?
- Search mới có cancel GET cũ, và logout có cancel tất cả GET private?
- Outcome có guard theo `requestId`, `scopeKey`, `generation` khi cần?
- Nếu requestId là chỉ số local, đã hiểu phạm vi duy nhất của nó?
- HttpClient response có runtime validation, không tin generic TypeScript?
- Cache có key theo query + auth context, TTL/invalidation sau mutation?
- Không lưu token/PII vào action log, SignalStore hoặc telemetry?
- Backend có tiếp tục authz và xác minh giá/stock authoritative?
- Root/route/component provider lifecycle có được kiểm thử đúng trong SSR/navigation?
- Có test sự khác biệt giữa success empty, error và loading?
- Có test GET A/B, cancel, response muộn, retry và session switch cho từng phương án?
- Với migration, owner cũ có được xóa và test behavior contract giữ nguyên?
- Chưa nhầm SignalStore events plugin với action log mặc định của NgRx Store?
- Chưa nhầm Store DevTools/time travel với event sourcing/audit server?

### Tài liệu chính thức

- [NgRx Signals — Tổng quan](https://ngrx.io/guide/signals).
- [NgRx SignalStore — Creating a store, DI, features](https://ngrx.io/guide/signals/signal-store).
- [NgRx Signals — RxJS integration/rxMethod](https://ngrx.io/guide/signals/rxjs-integration).
- [NgRx Signals — Entity plugin](https://ngrx.io/guide/signals/signal-store/entity-management).
- [NgRx Signals — Events plugin, xem version đang dùng](https://ngrx.io/guide/signals/events).
- [NgRx Store — Tổng quan](https://ngrx.io/guide/store).
- [NgRx Store — Actions](https://ngrx.io/guide/store/actions).
- [NgRx Store — Reducers](https://ngrx.io/guide/store/reducers).
- [NgRx Store — Selectors](https://ngrx.io/guide/store/selectors).
- [NgRx Effects](https://ngrx.io/guide/effects).
- [NgRx Store DevTools](https://ngrx.io/guide/store-devtools).
- [Angular — Signals và readonly/computed](https://angular.dev/guide/signals).
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop).
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).

**Ghi nhớ:** **service Signals, NgRx SignalStore và NgRx Store đều có thể làm đúng cùng một bài toán**. Service Signals có ít ceremony và phù hợp owner nhỏ; SignalStore thêm convention, feature composition và `rxMethod` cho logic Signal-first; NgRx Store mang event/action lineage, reducers/Effects tường minh và Store DevTools mạnh cho flow liên tính năng. Hãy chọn dựa trên **scope, số nguồn phát sự kiện, mức độ async, nhu cầu debug và kiến trúc sẵn có**. Dù chọn phương án nào, vẫn phải kiểm soát **lifecycle, cancellation, guard request/session, runtime API validation và backend authority**, và tránh hai writable owners cho cùng dữ liệu.
