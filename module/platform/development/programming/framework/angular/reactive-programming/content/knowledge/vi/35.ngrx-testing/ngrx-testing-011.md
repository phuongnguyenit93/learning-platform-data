# Kiểm tra reset khi đăng xuất hoặc feature bị hủy

Một ứng dụng Angular sử dụng **NgRx Store** lưu danh mục sản phẩm riêng theo tài khoản. Người dùng A đang xem `/catalog` và đã tải một số sản phẩm. Khi họ **đăng xuất**, UI biến mất khỏi màn hình, nhưng một HTTP GET cũ có thể còn pending. Sau đó người dùng B đăng nhập trên cùng trình duyệt. Nếu reducer cho phép response cũ của A ghi dữ liệu lại, B có thể nhìn thấy thông tin không thuộc phiên của mình.

Một lỗi khác xảy ra khi người dùng chỉ **đóng màn hình catalog**: component bị hủy, nhưng reducer catalog được đăng ký ở **root Store**, nên state và Effect cũng có thể tiếp tục tồn tại. Lệnh đóng view không phải là logout; toàn bộ phiên vẫn hợp lệ, nhưng dữ liệu tạm và request thuộc view phải được giải phóng đúng policy. Với route có cơ chế reuse/detach, **rời route còn chưa chắc làm component hoặc route injector bị destroy**.

Vì thế không thể kiểm bài toán này bằng một assertion `component.ngOnDestroy()` đã chạy, hoặc một test chỉ thấy màn hình trống. Cần kiểm đồng thời ba điều:

1. **Xóa dữ liệu:** reducer/reset policy đưa state private về đúng giá trị cho chủ sở hữu hiện hành.
2. **Hủy producer:** Effect/HTTP/subscription của view hoặc phiên cũ không còn làm công việc không cần thiết.
3. **Chặn kết quả muộn:** response cũ từ Effect khác, cache, Promise hay WebSocket vẫn không được ghi vào Store sau reset.

Bài học thuộc chương **Kiểm thử NgRx**, module **ANGULAR_REACTIVE_PROGRAMMING** — tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **kiểm tra reset khi đăng xuất hoặc feature bị hủy**, tập trung vào test reducer thuần, selectors, Effects, HTTP, lifecycle của component/route và các ranh giới riêng tư.

> **Giả định của ví dụ:** Angular standalone, TypeScript, Angular HttpClient, NgRx Store/Effects và RxJS hiện đại; các mã sản phẩm, tiền VND, tài khoản và generation là **dữ liệu học tập tự tạo**, không phải hệ thống production. `SPECIAL_NOTE` không có yêu cầu bổ sung; không có `PRACTICE_CONTEXT` riêng. Code ở các mục được chia thành những file minh họa có tên để bạn có thể ghép thành một feature mẫu. Tùy NgRx/Angular version, kiểm lại import và Router feature availability trước khi tích hợp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **logout/session reset** với **view/feature teardown**, và giải thích tại sao hai sự kiện không thể dùng chung một điều kiện sai phạm vi.
2. Xác định chủ sở hữu state: root Store, route-provided feature, component SignalStore hay cache ngoài Store.
3. Xây state machine có `scopeKey`, `generation`, `viewId` và `requestId` để ngăn kết quả thuộc owner cũ.
4. Viết reducer thuần xóa rows, query, error, active request khi session đổi hoặc view đang active bị đóng.
5. Bảo vệ reducer khỏi `Succeeded/Failed` đến muộn, kể cả sau logout rồi login lại cùng account.
6. Viết Effect với `switchMap` hủy GET khi query mới, logout, view đóng hoặc view mới thay thế.
7. Tránh trường hợp **event stale/không được reducer chấp nhận** lại vô tình hủy một GET hợp lệ ở Effect.
8. Test reducer/session transitions bằng pure tests, không cần TestBed, HTTP hay đồng hồ thật.
9. Test Effect + Store thật với `provideStore`, `provideEffects` và `HttpTestingController`.
10. Chứng minh `fixture.destroy()` kích hoạt `DestroyRef` và view-close action, thay vì kiểm số lượt gọi nội bộ.
11. Phân biệt `Store` feature registration/unregistration với **xóa dữ liệu riêng tư**; không mặc định route navigation sẽ destroy injector.
12. Biết caveat của `RouteReuseStrategy`, detached handles và route-level Providers.
13. Kiểm `@ngrx/entity` collection xóa sạch khi logout, không chỉ đặt `loading=false`.
14. Phân biệt test `provideMockStore/provideMockActions` với integration có reducers/Effects chạy thật.
15. Xác định khi nào cần kiểm cache, localStorage, SignalStore, SSR và những producer không chịu unsubscribe.
16. Viết bài thực hành có timeline A/B, dự đoán rows/requests bị hủy và tự đối chiếu đáp án.

## 2. Một tình huống thống nhất để kiểm thử

### 2.1. Dữ kiện sản phẩm

| ID | Sản phẩm | Giá hiển thị | Tồn kho | Query minh họa |
| --- | --- | ---: | ---: | --- |
| P-101 | Angular Signals | 180.000 VND | 5 | `angular` |
| P-202 | RxJS Operators | 230.000 VND | 0 | `rxjs` |
| P-303 | NgRx Patterns | 260.000 VND | 2 | `ngrx` |

Các mức giá là **snapshot để luyện kiểm state**, không phải giá chốt đơn hàng. Bài không cộng các kết quả **của những truy vấn thay thế nhau** như thể chúng cùng thuộc một giỏ hàng.

### 2.2. Danh tính, view và request

- User A có `scopeKey='ACCOUNT-A/TENANT-1'`, `generation=3`.
- User B có `scopeKey='ACCOUNT-B/TENANT-1'`, `generation=5`.
- Logout A đưa session về `scopeKey=null`, `generation=4`.
- View đầu tiên `viewId='VIEW-1'`; view sau đó `viewId='VIEW-2'`.
- Request A-1 cho `angular` có `requestId='REQ-1'`.
- Request A-2 cho `rxjs` có `requestId='REQ-2'`.
- Request của B sau login có `requestId='REQ-3'`.
- Một GET khác của view có thể là `REQ-4` khi user đóng màn hình.

`scopeKey` và `generation` chỉ là metadata client dùng để phân vùng và từ chối kết quả cũ. **Backend authorization mới có quyền xác nhận người dùng được xem dữ liệu gì**. Không cho query params, action payload tự nhập hoặc localStorage làm nguồn cấp quyền.

### 2.3. Timeline kiểm thử chính

```text
T0   Auth A/T1, generation 3.
T1   Mở VIEW-1; Search angular, REQ-1.
T2   HTTP REQ-1 trả [P-101] -> success.
T3   Search rxjs, REQ-2 pending (rows đã clear).
T4   Logout -> signedOut/gen4; REQ-2 bị unsubscribe.
T5   Nguồn ngoài cố dispatch Succeeded(REQ-2,A/gen3).
T6   Login B/T1, generation 5; mở VIEW-2.
T7   Search rxjs, REQ-3 -> API trả [P-202].
T8   Search ngrx, REQ-4 pending; đóng VIEW-2.
T9   Nguồn ngoài dispatch Succeeded(REQ-4,B/gen5).
T10  Một ViewClosed(VIEW-1) cũ đến sau khi VIEW mới active.
```

Điểm khác nhau cần nhớ: **logout** clear toàn bộ dữ liệu riêng tư của phiên; **đóng view** chỉ clear dữ liệu view được chọn, còn auth session B vẫn hợp lệ. Nếu dữ liệu có owner root được các màn hình khác dùng, đóng một view không được tùy tiện clear toàn bộ shared domain. Bài chọn **catalog search results là dữ liệu theo view**, không phải cart global.

## 3. Hai loại lifecycle và ba lớp bảo vệ

| Sự kiện | Những thứ phải thay đổi | Những thứ không nên suy ra |
| --- | --- | --- |
| Logout/switch account | Reset mọi private state phù hợp; cancel pending operations; invalidate cache/auth generation | Không nhất thiết destroy root Store hoặc app |
| View đóng thật | Clear view-scoped result; cancel request thuộc view; dọn listeners | Không phải logout; cart/global auth có thể giữ nguyên |
| View bị detach để reuse | Policy có thể giữ state; cần sự kiện deactivate nếu muốn clear | `ngOnDestroy` không nhất thiết chạy |
| Route EnvironmentInjector bị destroy | Providers theo injector có thể teardown | Không tự bảo đảm root reducer/cache đã xóa |
| `provideState` được đăng ký ở route | State feature được đăng ký theo cấu hình/owner của injector | Không thể suy mọi navigation lập tức unregister/clear |
| HTTP `unsubscribe` | Client subscriber đóng và backend request có thể bị abort ở client | Không bảo đảm server chưa xử lý hoặc rollback |
| Reducer bỏ stale response | State owner không chấp nhận dữ liệu cũ | Không tự cancel network làm việc |

**Ba lớp cần kiểm riêng:** reducer reset, Effect cancellation và outcome correlation guard. Có thể chứng minh từng lớp bằng test độc lập; integration test phải xác minh chúng phối hợp đúng khi dispatch cùng những action.

### 3.1. Data ownership quyết định reset policy

`catalog.rows` trong bài là **result của view hiện hành** → close view reset. Nhưng cart đã thêm sản phẩm vào trước đó có thể là **shared account state** → vẫn tồn tại qua navigation, reset khi logout. Ngược lại, một filter draft local chỉ cần component destroy. Không dùng một “Clear Everything On Navigate” vô điều kiện cho cả ứng dụng.

### 3.2. Vì sao thêm `viewId` bên cạnh `requestId`?

Hai phiên mở màn hình có thể cùng query `rxjs`. `requestId` phân biệt lệnh HTTP; `viewId` phân biệt **owner UI** có quyền ghi. Nếu VIEW-1 bị đóng, VIEW-2 mở và một late close của VIEW-1 đến sau, reducer phải bỏ close cũ; nếu không, VIEW-2 bị xóa dù vẫn active.

### 3.3. Vì sao `generation` bên cạnh `scopeKey`?

Một người A logout rồi login lại chính A. `scopeKey` có thể giống hệt trước, nhưng phiên mới có `generation` lớn hơn. Response thuộc phiên cũ phải bị loại ngay cả khi tên account/tenant không đổi. Trong hệ thống thật, coordinator tạo session epoch và cần quản lý monotonicity theo chính sách auth.

## 4. Kiến trúc bài học: Action → Reducer → Effect → Selector

```mermaid
flowchart LR
  AUTH["Auth coordinator"] -->|Session Changed| ACTIONS["NgRx Actions"]
  VIEW["Catalog View"] -->|View Opened / Search Requested / View Closed| ACTIONS
  ACTIONS --> REDUCER["Pure catalogReducer"]
  ACTIONS --> EFFECT["CatalogEffects"]
  REDUCER --> STORE["Root catalog state"]
  STORE --> VM["selectCatalogVm / selectSignal"]
  VM --> UI["Angular template"]
  EFFECT --> HTTP["HttpClient GET"]
  HTTP -->|Succeeded / Failed with stamps| ACTIONS
  REDUCER -->|reject stale outcome| STORE
  VIEW -. "DestroyRef cleanup" .-> ACTIONS
```

Trong demo, Store catalog và Effect **được đăng ký tại root** để chứng minh rằng `fixture.destroy()` **không tự** hủy root owner. Component phải dispatch một `ViewClosed` có viewId; reducer và Effect xử lý action ấy. Sau khi chứng minh pattern này, bài mới so sánh phương án route-provided feature.

Không thiết kế Effect gọi `store.dispatch` thủ công trong `tap` để phát success/failure: `createEffect` dạng dispatching trả Observable Actions để Effects runner dispatch. Reducer phải thuần, không gọi HTTP hoặc truy cập Router.

## 5. Model và Actions có correlation metadata

### 5.1. TypeScript model

```ts
// catalog.model.ts
export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
  readonly stock: number;
}

export type CatalogStatus =
  | 'signedOut'
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

export type CatalogError =
  | 'network'
  | 'forbidden'
  | 'invalid-response';

export interface CatalogState {
  readonly scopeKey: string | null;
  readonly generation: number;
  readonly activeViewId: string | null;
  readonly activeRequestId: string | null;
  readonly query: string;
  readonly rows: readonly Product[];
  readonly status: CatalogStatus;
  readonly error: CatalogError | null;
}

export const initialCatalogState: CatalogState = {
  scopeKey: null,
  generation: 0,
  activeViewId: null,
  activeRequestId: null,
  query: '',
  rows: [],
  status: 'signedOut',
  error: null
};

export function clearedForCurrentScope(
  state: CatalogState
): CatalogState {
  return {
    ...initialCatalogState,
    scopeKey: state.scopeKey,
    generation: state.generation,
    status: state.scopeKey === null ? 'signedOut' : 'idle'
  };
}

export interface RequestStamp {
  readonly viewId: string;
  readonly requestId: string;
  readonly scopeKey: string;
  readonly generation: number;
}
```

### 5.2. Actions phân biệt event nguồn

```ts
// catalog.actions.ts
import { createActionGroup, props } from '@ngrx/store';
import { Product, CatalogError } from './catalog.model';

export const SessionActions = createActionGroup({
  source: 'Auth Coordinator',
  events: {
    'Changed': props<{
      scopeKey: string | null;
      generation: number;
    }>()
  }
});

export const CatalogViewActions = createActionGroup({
  source: 'Catalog View',
  events: {
    'Opened': props<{
      viewId: string;
      scopeKey: string;
      generation: number;
    }>(),
    'Closed': props<{ viewId: string }>()
  }
});

export const CatalogPageActions = createActionGroup({
  source: 'Catalog Page',
  events: {
    'Search Requested': props<{
      query: string;
      viewId: string;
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
      rows: readonly Product[];
      viewId: string;
      requestId: string;
      scopeKey: string;
      generation: number;
    }>(),
    'Search Failed': props<{
      error: CatalogError;
      viewId: string;
      requestId: string;
      scopeKey: string;
      generation: number;
    }>()
  }
});
```

- `SessionActions.changed`: chỉ do **auth coordinator đã xác thực** phát; không dùng route query hoặc user-typed string như quyền truy cập.
- `CatalogViewActions.opened/closed`: đánh dấu owner UI, cần unique viewId trong một app lifetime.
- `Search Requested`: intent của UI; reducer kiểm quyền theo state hiện hành trước khi ghi loading.
- `Succeeded/Failed`: outcome chứa **metadata đã chụp lúc request bắt đầu**, không đọc “current viewId” lúc response tới rồi dán lên dữ liệu cũ.

NgRx Store DevTools/action logging có thể lưu payload: **không chứa access token, password hoặc dữ liệu private không được phép log**. `scopeKey` trong ví dụ là một nhãn minh họa, không phải secret.

## 6. Pure reducer: reset và bảo vệ outcome muộn

### 6.1. Guard ở điểm ghi state

```ts
// catalog.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  CatalogState,
  initialCatalogState,
  clearedForCurrentScope,
  RequestStamp
} from './catalog.model';
import {
  SessionActions,
  CatalogViewActions,
  CatalogPageActions,
  CatalogApiActions
} from './catalog.actions';

export function isActiveRequest(
  state: CatalogState,
  meta: RequestStamp
): boolean {
  return state.status === 'loading' &&
    state.scopeKey !== null &&
    state.scopeKey === meta.scopeKey &&
    state.generation === meta.generation &&
    state.activeViewId === meta.viewId &&
    state.activeRequestId === meta.requestId;
}

export const catalogReducer = createReducer(
  initialCatalogState,

  on(SessionActions.changed, (
    state,
    { scopeKey, generation }
  ): CatalogState => {
    // Auth coordinator giữ generation tăng theo phiên.
    // Bỏ event auth quá cũ, không rollback session mới.
    if (generation < state.generation) return state;

    const newSession: CatalogState = {
      ...initialCatalogState,
      scopeKey,
      generation,
      status: scopeKey === null ? 'signedOut' : 'idle'
    };

    return newSession;
  }),

  on(CatalogViewActions.opened, (
    state,
    { viewId, scopeKey, generation }
  ): CatalogState => {
    if (
      state.scopeKey === null ||
      state.scopeKey !== scopeKey ||
      state.generation !== generation ||
      viewId.length === 0
    ) return state;

    if (state.activeViewId === viewId) return state;

    return {
      ...clearedForCurrentScope(state),
      activeViewId: viewId
    };
  }),

  on(CatalogViewActions.closed, (
    state,
    { viewId }
  ): CatalogState => {
    // Late close của VIEW-1 KHÔNG được xóa VIEW-2.
    if (state.activeViewId !== viewId) return state;
    return clearedForCurrentScope(state);
  }),

  on(CatalogPageActions.searchRequested, (
    state,
    action
  ): CatalogState => {
    if (
      state.scopeKey === null ||
      state.scopeKey !== action.scopeKey ||
      state.generation !== action.generation ||
      state.activeViewId !== action.viewId ||
      action.requestId.length === 0
    ) return state;

    return {
      ...state,
      query: action.query.trim(),
      rows: [],
      error: null,
      status: 'loading',
      activeRequestId: action.requestId
    };
  }),

  on(CatalogApiActions.searchSucceeded, (
    state,
    action
  ): CatalogState => {
    if (!isActiveRequest(state, action)) return state;

    return {
      ...state,
      rows: action.rows,
      status: 'success',
      error: null,
      activeRequestId: null
    };
  }),

  on(CatalogApiActions.searchFailed, (
    state,
    action
  ): CatalogState => {
    if (!isActiveRequest(state, action)) return state;

    return {
      ...state,
      rows: [],
      status: 'error',
      error: action.error,
      activeRequestId: null
    };
  })
);
```

### 6.2. Bốn invariant reducer phải giữ

1. **Logout:** `scopeKey=null` → `status='signedOut'`, `rows=[]`, query/error/activeView/activeRequest đều được reset; generation đổi.
2. **Đóng đúng view:** clear dữ liệu view, giữ scope/generation hiện hành; không xóa auth session.
3. **Đóng sai view:** trả lại chính state cũ; không làm mất dữ liệu/request của view mới.
4. **Kết quả không còn active:** bỏ cả success **lẫn failure** có view/request/scope/generation không khớp.

Reducer là hàm thuần. Test không cần inject Router, HTTP hay TestBed; chỉ gọi `catalogReducer(previous, action)`.

### 6.3. Generation và các reset trùng lặp

Trong demo, `generation < state.generation` bị từ chối, còn `generation === state.generation` có thể reset lại như một **event auth explicit**. Auth coordinator phải sở hữu chính sách monotonic; không dùng generator ID tăng bằng client để thay authz server. Nếu product muốn `Session Changed` hoàn toàn idempotent trong cùng generation, có thể thêm equality guard khi scope/generation giống nhau, **nhưng phải bảo đảm logic Effect cũng lọc sự kiện bị reducer bỏ** để không hủy request hợp lệ.

## 7. Selector: chỉ render dữ liệu của owner còn active

```ts
// catalog.selectors.ts
import { createFeature, createSelector } from '@ngrx/store';
import { catalogReducer } from './catalog.reducer';
import { CatalogState } from './catalog.model';

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: catalogReducer
});

export interface CatalogVm {
  readonly status: CatalogState['status'];
  readonly query: string;
  readonly rows: CatalogState['rows'];
  readonly count: number;
  readonly canSearch: boolean;
  readonly error: CatalogState['error'];
}

export const selectCatalogVm = createSelector(
  catalogFeature.selectCatalogState,
  (state): CatalogVm => ({
    status: state.status,
    query: state.query,
    rows: state.rows,
    count: state.rows.length,
    canSearch: state.scopeKey !== null &&
      state.activeViewId !== null,
    error: state.error
  })
);
```

Selector không tự xóa dữ liệu; nó phản ánh reducer. **Đừng chỉ ẩn rows bằng `@if (signedOut)` rồi giữ P-101 trong root state**: một component khác, DevTools, cache hoặc selector chưa guard có thể vẫn thấy dữ liệu. Khi logout, reducer phải thực sự clear state private.

Với dữ liệu bảo mật, backend vẫn phải kiểm tra quyền; selector không phải authorization boundary. Selector nên thuần và không xóa localStorage, navigate hoặc gửi HTTP.

## 8. Effect: cancel GET trên search mới, logout và view lifecycle

### 8.1. API adapter có runtime validation

```ts
// catalog.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse
} from '@angular/common/http';
import { Observable, map } from 'rxjs';
import { CatalogError, Product } from './catalog.model';

function parseProducts(value: unknown): readonly Product[] {
  if (!Array.isArray(value)) {
    throw new Error('invalid-response');
  }

  return value.map((item: unknown): Product => {
    if (!item || typeof item !== 'object') {
      throw new Error('invalid-response');
    }

    const r = item as Record<string, unknown>;
    if (
      typeof r['id'] !== 'string' ||
      r['id'].length === 0 ||
      typeof r['name'] !== 'string' ||
      typeof r['priceVnd'] !== 'number' ||
      !Number.isSafeInteger(r['priceVnd']) ||
      r['priceVnd'] < 0 ||
      typeof r['stock'] !== 'number' ||
      !Number.isSafeInteger(r['stock']) ||
      r['stock'] < 0
    ) {
      throw new Error('invalid-response');
    }

    return {
      id: r['id'],
      name: r['name'],
      priceVnd: r['priceVnd'],
      stock: r['stock']
    };
  });
}

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<unknown>('/api/catalog/search', {
      params: { q: query }
    }).pipe(map(parseProducts));
  }
}

export function classifyCatalogError(
  error: unknown
): CatalogError {
  if (
    error instanceof Error &&
    error.message === 'invalid-response'
  ) return 'invalid-response';

  if (
    error instanceof HttpErrorResponse &&
    error.status === 403
  ) return 'forbidden';

  return 'network';
}
```

TypeScript generic của HttpClient không kiểm JSON ở runtime; `parseProducts` mới là kiểm boundary. Trong backend thật, auth token/scope được gắn qua auth infrastructure, không lấy quyền từ `query`.

### 8.2. Tránh “stale action không được reducer nhận vẫn cancel GET B”

Giả sử GET B đang chạy cho VIEW-2. Một `ViewClosed(VIEW-1)` cũ tới. Reducer ở mục 6 **bỏ** close ấy, nhưng một Effect ngây thơ dùng:

```ts
// PHẢN VÍ DỤ: mọi ViewClosed đi qua switchMap sẽ
// unsubscribe GET hợp lệ, kể cả close stale!
actions$.pipe(
  ofType(
    CatalogPageActions.searchRequested,
    CatalogViewActions.closed
  ),
  switchMap(action =>
    action.type === CatalogViewActions.closed.type
      ? EMPTY
      : api.search(action.query)
  )
);
```

Effect phải kiểm **sự kiện có còn phù hợp với Store sau reducer không** **trước khi** nó đi vào `switchMap`. Điều này quan trọng vì một emission sai đi qua `switchMap` sẽ unsubscribe inner cũ, ngay cả khi callback trả `EMPTY`.

### 8.3. Effect đầy đủ, lọc command trước khi làm cancellation

```ts
// catalog.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store } from '@ngrx/store';
import {
  EMPTY,
  catchError,
  filter,
  map,
  of,
  switchMap
} from 'rxjs';
import { CatalogApi, classifyCatalogError } from './catalog.api';
import {
  SessionActions,
  CatalogViewActions,
  CatalogPageActions,
  CatalogApiActions
} from './catalog.actions';
import { isActiveRequest } from './catalog.reducer';
import { catalogFeature } from './catalog.selectors';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(CatalogApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(
        SessionActions.changed,
        CatalogViewActions.opened,
        CatalogViewActions.closed,
        CatalogPageActions.searchRequested
      ),

      // Action đã đi qua reducer, đọc state mới nhất.
      concatLatestFrom(() =>
        this.store.select(catalogFeature.selectCatalogState)
      ),

      // Lọc event không hợp lệ TRƯỚC switchMap.
      filter(([event, state]) => {
        if (
          event.type === CatalogPageActions.searchRequested.type
        ) return isActiveRequest(state, event);

        if (
          event.type === CatalogViewActions.opened.type
        ) return state.activeViewId === event.viewId &&
          state.scopeKey === event.scopeKey &&
          state.generation === event.generation &&
          state.status === 'idle';

        if (
          event.type === CatalogViewActions.closed.type
        ) return state.activeViewId === null;

        // Session.changed luôn là explicit lifecycle reset;
        // reducer bỏ những generation quá cũ.
        return event.generation === state.generation &&
          event.scopeKey === state.scopeKey;
      }),

      switchMap(([event]) => {
        // Session change, ViewOpened và ViewClosed hợp lệ
        // chủ động hủy request trước đó.
        if (
          event.type !== CatalogPageActions.searchRequested.type
        ) return EMPTY;

        const meta = {
          viewId: event.viewId,
          requestId: event.requestId,
          scopeKey: event.scopeKey,
          generation: event.generation
        };

        return this.api.search(event.query).pipe(
          map(rows =>
            CatalogApiActions.searchSucceeded({
              ...meta,
              rows
            })
          ),
          catchError(error =>
            of(CatalogApiActions.searchFailed({
              ...meta,
              error: classifyCatalogError(error)
            }))
          )
        );
      })
    )
  );
}
```

**Lưu ý TypeScript:** `ofType` tạo union action có `type` phân biệt, `concatLatestFrom` ghép state thành tuple; cứ để TypeScript **tự suy kiểu `[event,state]`** trong `filter`. Các nhánh guard nằm **trước `switchMap`**, để một action không được reducer chấp nhận không hủy GET của owner hợp lệ. Với NgRx version khác, import `concatLatestFrom` từ package được version ấy hỗ trợ (ví dụ `@ngrx/operators`).

### 8.4. Vì sao cần cả cancellation lẫn reducer guard?

- NgRx Effects pipeline `switchMap` unsubscribe GET cũ khi có **command hợp lệ mới** hoặc **reset hợp lệ**. Điều này giúp tiết kiệm tài nguyên.
- Reducer từ chối `Succeeded/Failed` đến muộn từ **producer ngoài pipeline**, hoặc callback chưa hủy kịp ở tầng khác. Điều này bảo vệ tính đúng của state.
- Backend authz vẫn quyết định truy cập dữ liệu có được phép; client `scopeKey` không đủ làm bảo mật.

### 8.5. `catchError` ở HTTP inner

Nếu GET A trả 503, inner `catchError` tạo `Search Failed` và hoàn tất inner, nhưng Effects listener vẫn sống để nhận `Search Requested(B)`. Đặt `catchError` ở ngoài cả action stream mà trả `of(failure)` có thể khiến Effect không nhận action sau lỗi. Test phải có ca **error rồi retry/new search thành công**.

## 9. Đăng ký root Store và component sở hữu view

### 9.1. Root Store/Effects của phương án thực hành

```ts
// app.config.ts — phương án root dùng xuyên bài
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { catalogReducer } from './catalog.reducer';
import { CatalogEffects } from './catalog.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ catalog: catalogReducer }),
    provideEffects(CatalogEffects)
  ]
};
```

**Đây là lựa chọn có chủ đích:** root reducer không bị Angular destroy chỉ vì component catalog đóng. Để xóa state view, chúng ta cần `ViewClosed` action do view owner phát và reducer xử lý. Để logout, auth coordinator phát `SessionActions.changed` làm state private reset.

### 9.2. Sinh ID theo lifetime của một runtime

```ts
// catalog-ids.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class CatalogIds {
  private counter = 0;

  next(prefix: string): string {
    this.counter += 1;
    return prefix + '-' + this.counter;
  }
}
```

ID được tạo ở **command/view boundary**, không trong reducer. Bộ đếm root chỉ bảo đảm không trùng trong một app runtime cùng instance. Không coi nó là ID toàn cầu giữa tabs/thiết bị hoặc idempotency key thanh toán server.

### 9.3. Component phát opened/closed theo lifecycle thật

```ts
// catalog-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  CatalogPageActions,
  CatalogViewActions
} from './catalog.actions';
import { CatalogIds } from './catalog-ids';
import {
  catalogFeature,
  selectCatalogVm
} from './catalog.selectors';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Catalog</h2>
    <label for="query">Tìm sản phẩm</label>
    <input id="query" #query />
    <button
      type="button"
      [disabled]="!vm().canSearch"
      (click)="search(query.value)"
    >Tìm</button>

    @if (vm().status === 'signedOut') {
      <p>Đăng nhập để xem catalog.</p>
    } @else if (vm().status === 'loading') {
      <p>Đang tải...</p>
    } @else if (vm().status === 'error') {
      <p role="alert">Không thể tải sản phẩm.</p>
    } @else if (vm().status === 'success') {
      <p id="count">{{ vm().count }} sản phẩm</p>
      @for (item of vm().rows; track item.id) {
        <p class="row" [attr.data-id]="item.id">
          {{ item.name }} — {{ item.priceVnd }} VND
        </p>
      }
    }
  `
})
export class CatalogPageComponent implements OnInit {
  private readonly store = inject(Store);
  private readonly ids = inject(CatalogIds);
  private readonly destroyRef = inject(DestroyRef);

  readonly viewId = this.ids.next('VIEW');
  readonly state = this.store.selectSignal(
    catalogFeature.selectCatalogState
  );
  readonly vm = this.store.selectSignal(selectCatalogVm);

  constructor() {
    // View close rõ ràng, KHÔNG trông chờ root Store destroy.
    this.destroyRef.onDestroy(() => {
      this.store.dispatch(CatalogViewActions.closed({
        viewId: this.viewId
      }));
    });
  }

  ngOnInit(): void {
    const { scopeKey, generation } = this.state();

    // Ở demo auth được xác nhận trước khi tạo component.
    if (scopeKey !== null) {
      this.store.dispatch(CatalogViewActions.opened({
        viewId: this.viewId,
        scopeKey,
        generation
      }));
    }
  }

  search(query: string): void {
    const state = this.state();

    if (
      state.scopeKey === null ||
      state.activeViewId !== this.viewId
    ) return;

    this.store.dispatch(CatalogPageActions.searchRequested({
      query,
      viewId: this.viewId,
      requestId: this.ids.next('REQ'),
      scopeKey: state.scopeKey,
      generation: state.generation
    }));
  }
}
```

Nếu auth chuyển từ `signedOut` sang authenticated **trong khi component vẫn mounted**, code `ngOnInit` một lần **không** tự mở lại view. Ứng dụng thật cần coordinator có hành vi `ViewOpened` sau auth mới, hoặc rebuild view tại auth boundary; các test trong bài login **trước** khi tạo view mới. Điểm này phải được kiểm như một contract, không cho rằng constructor chạy lại khi cùng component tồn tại.

### 9.4. Vì sao late close không phá view mới?

VIEW-1 destroy có thể dispatch `Closed(VIEW-1)` sau khi VIEW-2 đã mở. Reducer bỏ close sai ID. Effect cũng kiểm **state sau reducer** trước khi `switchMap`, nên không unsubscribe GET của VIEW-2. Test integration sẽ mô phỏng trực tiếp action close cũ khi request của VIEW-2 pending.

### 9.5. Lifecycle root, component và auth là các trục khác nhau

- Root `CatalogEffects` sống theo root injector/Effects runner; không chết khi chỉ `fixture.destroy()`.
- Component `DestroyRef` chạy khi **component thật sự bị destroy**, dispatch action close.
- Auth coordinator phát `Session Changed` độc lập với route lifetime; không chờ người dùng điều hướng để xóa private state.
- Nếu route được **detach/reuse**, `DestroyRef.onDestroy` có thể chưa chạy; cần lifecycle event theo policy khác (mục 16).
- Với nhiều catalog views đồng thời, demo **chọn một active view duy nhất** trong root state. Nếu thật sự cần hai view cùng tồn tại, thiết kế `Record<viewId,ViewState>` và cancel từng view, không dùng một `activeViewId` toàn cục.

## 10. Test reducer thuần: reset khi logout

NgRx reducer là hàm thuần: một `previousState` + một `action` → một `nextState`. Đây là tầng **nhanh nhất, rõ nhất** để kiểm chính xác rows/query/error/active request đã được xóa.

### 10.1. Helpers dựng state theo chuỗi action

```ts
// catalog.reducer.spec.ts
import {
  SessionActions,
  CatalogViewActions,
  CatalogPageActions,
  CatalogApiActions
} from './catalog.actions';
import {
  CatalogState,
  Product,
  initialCatalogState
} from './catalog.model';
import { catalogReducer } from './catalog.reducer';

const SCOPE_A = 'ACCOUNT-A/TENANT-1';
const SCOPE_B = 'ACCOUNT-B/TENANT-1';

const P_101: Product = {
  id: 'P-101',
  name: 'Angular Signals',
  priceVnd: 180_000,
  stock: 5
};

const P_202: Product = {
  id: 'P-202',
  name: 'RxJS Operators',
  priceVnd: 230_000,
  stock: 0
};

function sessionA(): CatalogState {
  return catalogReducer(
    initialCatalogState,
    SessionActions.changed({
      scopeKey: SCOPE_A,
      generation: 3
    })
  );
}

function openedView1(): CatalogState {
  return catalogReducer(
    sessionA(),
    CatalogViewActions.opened({
      viewId: 'VIEW-1',
      scopeKey: SCOPE_A,
      generation: 3
    })
  );
}

function loadingReq1(): CatalogState {
  return catalogReducer(
    openedView1(),
    CatalogPageActions.searchRequested({
      query: 'angular',
      viewId: 'VIEW-1',
      requestId: 'REQ-1',
      scopeKey: SCOPE_A,
      generation: 3
    })
  );
}

function succeededReq1(): CatalogState {
  return catalogReducer(
    loadingReq1(),
    CatalogApiActions.searchSucceeded({
      rows: [P_101],
      viewId: 'VIEW-1',
      requestId: 'REQ-1',
      scopeKey: SCOPE_A,
      generation: 3
    })
  );
}
```

Các helper ở đây **chỉ tạo state bằng reducer thực**, không gán object private fields tùy ý. Chúng không gửi HTTP. Để test filter/error độc lập, có thể dựng từ `loadingReq1()` theo action tương ứng.

### 10.2. Logout xóa dữ liệu sau một lần success

```ts
it('logout reset hoàn toàn catalog private', () => {
  const before = succeededReq1();

  expect(before.status).toBe('success');
  expect(before.rows).toEqual([P_101]);

  const after = catalogReducer(
    before,
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  expect(after).toEqual({
    ...initialCatalogState,
    scopeKey: null,
    generation: 4,
    status: 'signedOut'
  });
  expect(after.rows).toEqual([]);
  expect(after.activeViewId).toBeNull();
  expect(after.activeRequestId).toBeNull();
  expect(after.query).toBe('');
  expect(after.error).toBeNull();
});
```

Chỉ `status='signedOut'` không đủ: test trên kiểm **rows thật sự rỗng**, thay vì chỉ ẩn DOM bằng `@if`. Không dựa vào một selector che dữ liệu khi user logout.

### 10.3. Logout khi request đang pending

```ts
it('logout clear loading state và chặn success muộn', () => {
  const pending = loadingReq1();

  expect(pending.status).toBe('loading');
  expect(pending.activeRequestId).toBe('REQ-1');

  const signedOut = catalogReducer(
    pending,
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  const late = catalogReducer(
    signedOut,
    CatalogApiActions.searchSucceeded({
      rows: [P_101],
      viewId: 'VIEW-1',
      requestId: 'REQ-1',
      scopeKey: SCOPE_A,
      generation: 3
    })
  );

  expect(late).toBe(signedOut);
  expect(late.status).toBe('signedOut');
  expect(late.rows).toEqual([]);
  expect(late.scopeKey).toBeNull();
});
```

**Quan trọng:** Cần test **late success** sau reset, không chỉ trạng thái reset ngay sau logout. Một producer khác (cache, WebSocket, Promise) vẫn có thể dispatch outcome nếu không cùng Effect bị hủy. Reducer phải phòng vệ ở điểm ghi.

### 10.4. Failure muộn cũng phải bị bỏ

```ts
it('failure của request cũ không tạo error sau logout', () => {
  const pending = loadingReq1();
  const signedOut = catalogReducer(
    pending,
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  const lateFailure = catalogReducer(
    signedOut,
    CatalogApiActions.searchFailed({
      error: 'network',
      viewId: 'VIEW-1',
      requestId: 'REQ-1',
      scopeKey: SCOPE_A,
      generation: 3
    })
  );

  expect(lateFailure).toBe(signedOut);
  expect(lateFailure.error).toBeNull();
  expect(lateFailure.status).toBe('signedOut');
});
```

Nếu quên guard ở nhánh failed, UI của user B có thể hiển thị lỗi từ user A, dù rows đã được bảo vệ. Các outcome đều phải dùng cùng correlation policy.

## 11. Test reducer: đóng đúng view, bỏ close cũ, đổi phiên

### 11.1. Đóng view reset nhưng giữ auth

```ts
it('VIEW-1 đóng: clear data nhưng session A vẫn hợp lệ', () => {
  const loaded = succeededReq1();

  const closed = catalogReducer(
    loaded,
    CatalogViewActions.closed({ viewId: 'VIEW-1' })
  );

  expect(closed).toEqual({
    ...initialCatalogState,
    scopeKey: SCOPE_A,
    generation: 3,
    status: 'idle'
  });
  expect(closed.activeViewId).toBeNull();
  expect(closed.rows).toEqual([]);
  expect(closed.scopeKey).toBe(SCOPE_A);
});
```

Khác logout: `scopeKey` vẫn là A và `generation` giữ nguyên. User có thể mở lại catalog, nhưng sẽ nhận một `VIEW-2` và tải dữ liệu mới theo policy.

### 11.2. Late view close không xóa view mới

```ts
it('VIEW-1 close cũ không reset VIEW-2', () => {
  const old = openedView1();

  const newer = catalogReducer(
    old,
    CatalogViewActions.opened({
      viewId: 'VIEW-2',
      scopeKey: SCOPE_A,
      generation: 3
    })
  );

  const pendingV2 = catalogReducer(
    newer,
    CatalogPageActions.searchRequested({
      query: 'rxjs',
      viewId: 'VIEW-2',
      requestId: 'REQ-2',
      scopeKey: SCOPE_A,
      generation: 3
    })
  );

  const ignored = catalogReducer(
    pendingV2,
    CatalogViewActions.closed({ viewId: 'VIEW-1' })
  );

  expect(ignored).toBe(pendingV2);
  expect(ignored.activeViewId).toBe('VIEW-2');
  expect(ignored.activeRequestId).toBe('REQ-2');
  expect(ignored.status).toBe('loading');
});
```

Test thuần chứng minh reducer không thay state. Nhưng **nó chưa chứng minh Effect không vô tình cancel GET V2** khi nhận action close stale. Vấn đề Effect cần test integration riêng ở mục 14.

### 11.3. Logout rồi login user khác không nhận outcome A

```ts
it('response A không được ghi vào state B sau login', () => {
  const pendingA = loadingReq1();

  const loggedOut = catalogReducer(
    pendingA,
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  const loggedInB = catalogReducer(
    loggedOut,
    SessionActions.changed({
      scopeKey: SCOPE_B,
      generation: 5
    })
  );

  const viewB = catalogReducer(
    loggedInB,
    CatalogViewActions.opened({
      viewId: 'VIEW-2',
      scopeKey: SCOPE_B,
      generation: 5
    })
  );

  const reqB = catalogReducer(
    viewB,
    CatalogPageActions.searchRequested({
      query: 'rxjs',
      viewId: 'VIEW-2',
      requestId: 'REQ-3',
      scopeKey: SCOPE_B,
      generation: 5
    })
  );

  const stale = catalogReducer(
    reqB,
    CatalogApiActions.searchSucceeded({
      rows: [P_101],
      viewId: 'VIEW-1',
      requestId: 'REQ-1',
      scopeKey: SCOPE_A,
      generation: 3
    })
  );

  expect(stale).toBe(reqB);
  expect(stale.rows).toEqual([]);
  expect(stale.activeRequestId).toBe('REQ-3');
});
```

### 11.4. Login lại A vẫn cần generation mới

```ts
it('cùng scopeKey nhưng generation cũ bị bỏ', () => {
  const afterLogout = catalogReducer(
    loadingReq1(),
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  const reloginA = catalogReducer(
    afterLogout,
    SessionActions.changed({
      scopeKey: SCOPE_A,
      generation: 5
    })
  );

  const view2 = catalogReducer(
    reloginA,
    CatalogViewActions.opened({
      viewId: 'VIEW-2',
      scopeKey: SCOPE_A,
      generation: 5
    })
  );

  const pending2 = catalogReducer(
    view2,
    CatalogPageActions.searchRequested({
      query: 'angular',
      viewId: 'VIEW-2',
      requestId: 'REQ-3',
      scopeKey: SCOPE_A,
      generation: 5
    })
  );

  const stale = catalogReducer(
    pending2,
    CatalogApiActions.searchSucceeded({
      rows: [P_101],
      viewId: 'VIEW-1',
      requestId: 'REQ-1',
      scopeKey: SCOPE_A,
      generation: 3
    })
  );

  expect(stale).toBe(pending2);
  expect(stale.rows).toEqual([]);
});
```

### 11.5. Stale auth event không rollback session generation

```ts
it('auth event từ generation cũ không rollback state B', () => {
  const loggedInB = catalogReducer(
    sessionA(),
    SessionActions.changed({
      scopeKey: SCOPE_B,
      generation: 5
    })
  );

  const ignored = catalogReducer(
    loggedInB,
    SessionActions.changed({
      scopeKey: SCOPE_A,
      generation: 3
    })
  );

  expect(ignored).toBe(loggedInB);
  expect(ignored.scopeKey).toBe(SCOPE_B);
  expect(ignored.generation).toBe(5);
});
```

Lưu ý các tests này xác minh logic client; **auth thật không phải do action tự khai báo**. Backend cần kiểm quyền và session token độc lập với mọi payload có thể bị giả mạo.

## 12. Test selector: phân biệt idle, signedOut và success rỗng

```ts
// catalog.selectors.spec.ts
import { selectCatalogVm } from './catalog.selectors';
import {
  CatalogState,
  initialCatalogState
} from './catalog.model';

it('logout VM không trả rows hoặc quyền search', () => {
  const vm = selectCatalogVm.projector({
    ...initialCatalogState,
    generation: 4,
    status: 'signedOut'
  });

  expect(vm.count).toBe(0);
  expect(vm.rows).toEqual([]);
  expect(vm.canSearch).toBeFalse();
});

it('success rỗng khác signedOut', () => {
  const noRows: CatalogState = {
    ...initialCatalogState,
    scopeKey: SCOPE_A,
    generation: 3,
    activeViewId: 'VIEW-1',
    status: 'success',
    rows: []
  };

  const vm = selectCatalogVm.projector(noRows);

  expect(vm.status).toBe('success');
  expect(vm.count).toBe(0);
  expect(vm.canSearch).toBeTrue();
});
```

Vì selector `selectCatalogVm` là hàm thuần, `.projector` có thể test mà không bootstrapping Store. Nhưng **đừng chỉ test selector che dữ liệu**: reducer tests mục 10–11 mới chứng minh private rows thực sự bị xóa. Với NgRx signal selectors, có thể dùng `store.selectSignal(selectCatalogVm)` trong component mà vẫn giữ Store là owner.

## 13. Integration với Store + Effects thật + `HttpTestingController`

Đây là tầng cần thiết để chứng minh **dispatch action → reducer → Effect → HttpClient cancellation → selector** cùng hoạt động. Dùng Store thật, **không** dùng `provideMockStore` ở những ca muốn assert reducer reset.

### 13.1. Setup đúng providers

```ts
// catalog.integration.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  SessionActions,
  CatalogViewActions,
  CatalogPageActions,
  CatalogApiActions
} from './catalog.actions';
import { CatalogEffects } from './catalog.effects';
import { catalogReducer } from './catalog.reducer';
import { catalogFeature } from './catalog.selectors';
import { Product } from './catalog.model';

describe('Catalog root Store + Effects integration', () => {
  let store: Store;
  let http: HttpTestingController;

  const scopeA = 'ACCOUNT-A/TENANT-1';
  const scopeB = 'ACCOUNT-B/TENANT-1';

  const angularProduct: Product = {
    id: 'P-101', name: 'Angular Signals',
    priceVnd: 180_000, stock: 5
  };

  const rxjsProduct: Product = {
    id: 'P-202', name: 'RxJS Operators',
    priceVnd: 230_000, stock: 0
  };

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({ catalog: catalogReducer }),
        provideEffects(CatalogEffects)
      ]
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  function state() {
    return store.selectSignal(
      catalogFeature.selectCatalogState
    )();
  }

  function loginAAndOpenView1(): void {
    store.dispatch(SessionActions.changed({
      scopeKey: scopeA,
      generation: 3
    }));

    store.dispatch(CatalogViewActions.opened({
      viewId: 'VIEW-1',
      scopeKey: scopeA,
      generation: 3
    }));
  }

  // Các tests ở mục 13–14 nằm cùng describe này.
});
```

`provideHttpClient()` phải đi **trước** `provideHttpClientTesting()`. `http.expectOne` quan sát request; `req.flush` quyết định response. `http.verify()` kiểm không còn unmatched requests, không chỉ làm đẹp teardown.

### 13.2. GET hoàn tất trước logout, sau đó state được clear

```ts
it('loaded rows được clear ngay khi logout', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'angular',
    viewId: 'VIEW-1',
    requestId: 'REQ-1',
    scopeKey: scopeA,
    generation: 3
  }));

  http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'angular'
  ).flush([angularProduct]);

  expect(state().status).toBe('success');
  expect(state().rows.map(row => row.id)).toEqual(['P-101']);

  store.dispatch(SessionActions.changed({
    scopeKey: null,
    generation: 4
  }));

  expect(state().status).toBe('signedOut');
  expect(state().rows).toEqual([]);
  expect(state().activeViewId).toBeNull();
  expect(state().activeRequestId).toBeNull();
  expect(state().scopeKey).toBeNull();
});
```

Test **không** dừng ở “UI không render khi signedOut”. Nó đọc **root state** và chứng minh rows private bị clear.

### 13.3. Logout hủy request pending và chặn outcome khác

```ts
it('logout cancel GET pending; manual stale outcome không ghi', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'rxjs',
    viewId: 'VIEW-1',
    requestId: 'REQ-2',
    scopeKey: scopeA,
    generation: 3
  }));

  const request = http.expectOne(req =>
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'rxjs'
  );

  expect(state().status).toBe('loading');

  store.dispatch(SessionActions.changed({
    scopeKey: null,
    generation: 4
  }));

  expect(request.cancelled).toBeTrue();
  expect(state().rows).toEqual([]);
  expect(state().status).toBe('signedOut');

  // Đây là outcome từ producer KHÁC, không flush
  // một TestRequest đã bị cancel.
  store.dispatch(CatalogApiActions.searchSucceeded({
    rows: [angularProduct],
    viewId: 'VIEW-1',
    requestId: 'REQ-2',
    scopeKey: scopeA,
    generation: 3
  }));

  expect(state().status).toBe('signedOut');
  expect(state().rows).toEqual([]);
});
```

Đây là test hai lớp: `request.cancelled` chứng minh unsubscribe client GET, còn dispatch outcome A sau logout chứng minh **reducer guard**. `HttpTestingController` không cho phép bạn suy server đã dừng transaction.

### 13.4. User B có request mới sau login, không reuse rows của A

```ts
it('user B nhận kết quả B, bỏ response A đến muộn', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'angular',
    viewId: 'VIEW-1',
    requestId: 'REQ-1',
    scopeKey: scopeA,
    generation: 3
  }));

  const old = http.expectOne(req =>
    req.params.get('q') === 'angular'
  );

  store.dispatch(SessionActions.changed({
    scopeKey: null,
    generation: 4
  }));
  expect(old.cancelled).toBeTrue();

  store.dispatch(SessionActions.changed({
    scopeKey: scopeB,
    generation: 5
  }));

  store.dispatch(CatalogViewActions.opened({
    viewId: 'VIEW-2',
    scopeKey: scopeB,
    generation: 5
  }));

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'rxjs',
    viewId: 'VIEW-2',
    requestId: 'REQ-3',
    scopeKey: scopeB,
    generation: 5
  }));

  const newRequest = http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  store.dispatch(CatalogApiActions.searchSucceeded({
    rows: [angularProduct],
    viewId: 'VIEW-1',
    requestId: 'REQ-1',
    scopeKey: scopeA,
    generation: 3
  }));

  expect(state().status).toBe('loading');
  expect(state().rows).toEqual([]);

  newRequest.flush([rxjsProduct]);

  expect(state().status).toBe('success');
  expect(state().rows.map(row => row.id)).toEqual(['P-202']);
  expect(state().scopeKey).toBe(scopeB);
  expect(state().generation).toBe(5);
});
```

Điều quan trọng không phải B chọn query nào, mà là **metadata B** và response được Store chấp nhận; A/gen3 không được dùng lại dữ liệu private cho B/gen5.

## 14. Test Effect cancel khi view đóng và bỏ stale lifecycle action

### 14.1. Đóng đúng VIEW-1 khi GET đang chạy

```ts
it('đóng VIEW-1 cancel GET, clear feature nhưng giữ session', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'ngrx',
    viewId: 'VIEW-1',
    requestId: 'REQ-4',
    scopeKey: scopeA,
    generation: 3
  }));

  const request = http.expectOne(req =>
    req.params.get('q') === 'ngrx'
  );

  store.dispatch(CatalogViewActions.closed({
    viewId: 'VIEW-1'
  }));

  expect(request.cancelled).toBeTrue();
  expect(state().rows).toEqual([]);
  expect(state().activeViewId).toBeNull();
  expect(state().activeRequestId).toBeNull();
  expect(state().status).toBe('idle');
  expect(state().scopeKey).toBe(scopeA);
  expect(state().generation).toBe(3);
});
```

Không gọi `Session Changed` để mô phỏng view-close: nếu làm vậy, test sẽ chứng minh **logout** chứ không chứng minh feature teardown.

### 14.2. Close VIEW-1 cũ không được cancel request của VIEW-2

```ts
it('stale ViewClosed không cancel GET của view mới', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogViewActions.opened({
    viewId: 'VIEW-2',
    scopeKey: scopeA,
    generation: 3
  }));

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'rxjs',
    viewId: 'VIEW-2',
    requestId: 'REQ-3',
    scopeKey: scopeA,
    generation: 3
  }));

  const requestB = http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  store.dispatch(CatalogViewActions.closed({
    viewId: 'VIEW-1'
  }));

  // Filter trước switchMap bỏ close stale.
  expect(requestB.cancelled).toBeFalse();
  expect(state().activeViewId).toBe('VIEW-2');
  expect(state().status).toBe('loading');

  requestB.flush([rxjsProduct]);

  expect(state().status).toBe('success');
  expect(state().rows.map(row => row.id)).toEqual(['P-202']);
});
```

Test này đặc biệt có giá trị: reducer test `Close(VIEW-1)` không sửa state vẫn có thể pass trong khi **Effect bug** hủy nhầm HTTP. Chỉ full integration mới chứng minh cả hai cùng giữ VIEW-2 đúng.

### 14.3. Search action không hợp lệ cũng không hủy request mới

```ts
it('stale Search Requested không cancel GET hợp lệ', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'rxjs',
    viewId: 'VIEW-1',
    requestId: 'REQ-2',
    scopeKey: scopeA,
    generation: 3
  }));

  const current = http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  // Command cũ của một view không active.
  store.dispatch(CatalogPageActions.searchRequested({
    query: 'angular',
    viewId: 'VIEW-OLD',
    requestId: 'REQ-OLD',
    scopeKey: scopeA,
    generation: 3
  }));

  expect(current.cancelled).toBeFalse();
  expect(state().activeRequestId).toBe('REQ-2');

  current.flush([rxjsProduct]);
  expect(state().rows.map(p => p.id)).toEqual(['P-202']);
});
```

**Đây là lý do `filter` nằm trước `switchMap`** trong Effect ở mục 8: không cho một command bị reducer từ chối gây side effect hủy request hợp lệ.

### 14.4. HTTP lỗi rồi request mới vẫn hoạt động

```ts
it('GET 503 tạo error nhưng Effect không chết', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'angular',
    viewId: 'VIEW-1',
    requestId: 'REQ-1',
    scopeKey: scopeA,
    generation: 3
  }));

  http.expectOne(req =>
    req.params.get('q') === 'angular'
  ).flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(state().status).toBe('error');
  expect(state().error).toBe('network');

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'rxjs',
    viewId: 'VIEW-1',
    requestId: 'REQ-2',
    scopeKey: scopeA,
    generation: 3
  }));

  http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  ).flush([rxjsProduct]);

  expect(state().status).toBe('success');
  expect(state().error).toBeNull();
  expect(state().rows.map(p => p.id)).toEqual(['P-202']);
});
```

Một HTTP error phải kết thúc **inner request**, không kết thúc subscription lắng nghe toàn bộ Actions. Vì thế `catchError` ở trong HTTP inner là quyết định có thể kiểm được.

### 14.5. Không cố `flush` một TestRequest đã hủy

`HttpTestingController.expectOne` trả `TestRequest`; sau khi đã unsubscribe, `request.cancelled===true`. Đừng dùng `request.flush(data)` lên request đã cancel để giả “server vẫn trả response”: Angular testing backend có thể từ chối flush request đã canceled, và đó **không** mô hình hóa producer khác. Với stale result, hãy dispatch `CatalogApiActions.searchSucceeded` trực tiếp vào Store như test mục 13.3.


### 14.6. Mở VIEW-2 hủy request đang chạy của VIEW-1

```ts
it('ViewOpened mới hủy GET của view cũ', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'angular',
    viewId: 'VIEW-1',
    requestId: 'REQ-1',
    scopeKey: scopeA,
    generation: 3
  }));

  const oldRequest = http.expectOne(req =>
    req.params.get('q') === 'angular'
  );

  store.dispatch(CatalogViewActions.opened({
    viewId: 'VIEW-2',
    scopeKey: scopeA,
    generation: 3
  }));

  expect(oldRequest.cancelled).toBeTrue();
  expect(state().activeViewId).toBe('VIEW-2');
  expect(state().activeRequestId).toBeNull();
  expect(state().rows).toEqual([]);
  expect(state().status).toBe('idle');
});
```

Nếu chỉ reset state ở reducer mà không cancel, stale guard vẫn bảo vệ rows nhưng request cũ tiếp tục tiêu thụ tài nguyên. Test này kiểm riêng cancellation khi **view mới được chấp nhận**.

### 14.7. Auth event cũ không hủy GET của session mới

```ts
it('Session Changed từ gen3 không cancel GET B/gen5', () => {
  store.dispatch(SessionActions.changed({
    scopeKey: scopeB,
    generation: 5
  }));

  store.dispatch(CatalogViewActions.opened({
    viewId: 'VIEW-2',
    scopeKey: scopeB,
    generation: 5
  }));

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'rxjs',
    viewId: 'VIEW-2',
    requestId: 'REQ-3',
    scopeKey: scopeB,
    generation: 5
  }));

  const requestB = http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  store.dispatch(SessionActions.changed({
    scopeKey: scopeA,
    generation: 3
  }));

  expect(requestB.cancelled).toBeFalse();
  expect(state().scopeKey).toBe(scopeB);
  expect(state().generation).toBe(5);

  requestB.flush([rxjsProduct]);
  expect(state().status).toBe('success');
});
```

Reducer bỏ auth event có generation cũ. Effect cũng phải lọc event ấy **trước** `switchMap`, nếu không GET B có thể bị hủy dù reducer vẫn giữ state B.

### 14.8. ViewOpened lặp trong lúc loading không hủy request

```ts
it('Opened cùng viewId không hủy GET khi đang loading', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'rxjs',
    viewId: 'VIEW-1',
    requestId: 'REQ-2',
    scopeKey: scopeA,
    generation: 3
  }));

  const request = http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  store.dispatch(CatalogViewActions.opened({
    viewId: 'VIEW-1',
    scopeKey: scopeA,
    generation: 3
  }));

  expect(request.cancelled).toBeFalse();
  expect(state().status).toBe('loading');
  expect(state().activeRequestId).toBe('REQ-2');

  request.flush([rxjsProduct]);
  expect(state().rows.map(row => row.id)).toEqual(['P-202']);
});
```

`Opened` có cùng viewId khi view đang loading **không phải một lifecycle transition mới** theo contract demo: reducer trả state cũ, Effect lọc theo `state.status==='idle'` nên không cancel request. Nếu sản phẩm muốn re-open đồng nghĩa refresh, nên định nghĩa action `RefreshRequested` với transition rõ ràng, không lạm dụng lifecycle event.
## 15. Component lifecycle test: `fixture.destroy()` phải đóng view thật

Các test mục 13–14 dispatch `ViewClosed` thủ công. Bây giờ ta kiểm **wiring giữa Angular DestroyRef và NgRx**: component được tạo, `ngOnInit` dispatch `ViewOpened`, user search, rồi `fixture.destroy()` phải phát close để root reducer/Effect cleanup.

### 15.1. Setup fixture có Store và Effects thật

```ts
// catalog-page.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { SessionActions } from './catalog.actions';
import { catalogReducer } from './catalog.reducer';
import { CatalogEffects } from './catalog.effects';
import { CatalogPageComponent } from './catalog-page.component';
import { catalogFeature } from './catalog.selectors';

describe('Catalog view destroy + root Store', () => {
  let store: Store;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({ catalog: catalogReducer }),
        provideEffects(CatalogEffects)
      ]
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);

    store.dispatch(SessionActions.changed({
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 3
    }));
  });

  afterEach(() => http.verify());

  function current() {
    return store.selectSignal(
      catalogFeature.selectCatalogState
    )();
  }

  // Các tests sau dùng fixture thật.
});
```

### 15.2. Destroy đóng view, cancel HTTP, clear rows

```ts
it('destroy component hủy GET và reset view-scoped state', async () => {
  const fixture = TestBed.createComponent(
    CatalogPageComponent
  );

  fixture.detectChanges(); // Gọi ngOnInit -> ViewOpened.
  await fixture.whenStable();

  const page = fixture.componentInstance;
  expect(current().activeViewId).toBe(page.viewId);

  page.search('ngrx');

  const request = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'ngrx'
  );

  expect(current().status).toBe('loading');

  fixture.destroy();

  expect(request.cancelled).toBeTrue();
  expect(current().activeViewId).toBeNull();
  expect(current().activeRequestId).toBeNull();
  expect(current().rows).toEqual([]);
  expect(current().status).toBe('idle');

  // Component mất, auth root vẫn hợp lệ.
  expect(current().scopeKey).toBe('ACCOUNT-A/TENANT-1');
  expect(current().generation).toBe(3);
});
```

**Test chứng minh gì?** Một owner component đã destroy → action close đúng view → root reducer clear và root Effect hủy HTTP. Nó không chứng minh mọi navigation đều destroy component: custom `RouteReuseStrategy` có thể giữ view sống.

### 15.3. Close cũ từ fixture thứ nhất không phá fixture thứ hai

```ts
it('destroy VIEW-1 sau khi VIEW-2 mở không hủy B', async () => {
  const oldFixture = TestBed.createComponent(
    CatalogPageComponent
  );
  oldFixture.detectChanges();

  const newFixture = TestBed.createComponent(
    CatalogPageComponent
  );
  newFixture.detectChanges();
  await newFixture.whenStable();

  const view2 = newFixture.componentInstance;
  expect(current().activeViewId).toBe(view2.viewId);

  view2.search('rxjs');

  const reqB = http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  // Old fixture destroy làm Closed(oldViewId) phát muộn.
  oldFixture.destroy();

  expect(reqB.cancelled).toBeFalse();
  expect(current().activeViewId).toBe(view2.viewId);
  expect(current().status).toBe('loading');

  reqB.flush([{
    id: 'P-202',
    name: 'RxJS Operators',
    priceVnd: 230_000,
    stock: 0
  }]);

  await newFixture.whenStable();

  expect(current().status).toBe('success');
  expect(current().rows[0].id).toBe('P-202');

  newFixture.destroy();
});
```

Trong một app thực, hai component catalog có thể không cùng xuất hiện. Test này **cố ý tạo điều kiện out-of-order lifecycle** để chứng minh stale close không phá owner hiện hành — phù hợp với detached views, Router reuse, transition animation hoặc callbacks bất đồng bộ.

### 15.4. Component giữ nguyên sau logout rồi login cần mở view lại

Component demo chỉ dispatch `ViewOpened` trong `ngOnInit`. Khi auth logout mà component vẫn mounted, reducer reset activeView. Nếu auth login user B trong cùng component instance, `ngOnInit` **không tự chạy lại**.

```ts
// Phép kiểm state, không đòi component phải tự re-open:
store.dispatch(SessionActions.changed({
  scopeKey: null,
  generation: 4
}));

store.dispatch(SessionActions.changed({
  scopeKey: 'ACCOUNT-B/TENANT-1',
  generation: 5
}));

expect(current().activeViewId).toBeNull();
expect(current().status).toBe('idle');
```

Đây là **policy an toàn mặc định**: không tự dùng lại view owner trước auth change. Nếu UX cần giữ màn hình catalog trong khi login B, auth coordinator/router component phải phát `ViewOpened` mới với identity B và viewId phù hợp. Test phải verify hành vi được chọn, không ngầm mong Signal/Effect cũ tự phục hồi.

## 16. Feature bị hủy: component, route injector và NgRx registration khác nhau

Đây là nguồn nhầm lẫn phổ biến nhất: `provideState(catalogFeature)` không phải là một phép lệnh “xóa mọi private state ngay khi người dùng nhìn sang trang khác”.

### 16.1. Phương án route-provided feature

```ts
// app.config.ts — PHƯƠNG ÁN KHÁC với root demo mục 9
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter, Routes } from '@angular/router';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideState } from '@ngrx/store';
import { catalogFeature } from './catalog.selectors';
import { CatalogEffects } from './catalog.effects';
import { CatalogPageComponent } from './catalog-page.component';

const routes: Routes = [
  {
    path: 'catalog',
    component: CatalogPageComponent,
    providers: [
      provideState(catalogFeature),
      provideEffects(CatalogEffects)
    ]
  }
];

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideRouter(routes),
    provideStore(),
    provideEffects()
  ]
};
```

**Chú ý:** Đây là **phương án thay thế**, không đăng ký cùng feature `catalog` lần nữa ở root nếu đã chọn route-level. Những tác vụ auth reset cần được dispatch khi feature được đăng ký; khi feature chưa active, reducer có thể không xử lý event đó. Chẳng hạn, nếu user **đã đăng nhập trước khi lazy feature được đăng ký**, action login trước đó không được replay tự động vào reducer mới; cần một **feature activation coordinator** lấy session đã xác thực hiện hành và khởi tạo state theo contract, sau đó mới mở view/tải dữ liệu. Nếu dữ liệu private được cache ở root ngoài feature, logout vẫn phải xóa cache ấy.

### 16.2. Vòng đời route và component không hoàn toàn trùng nhau

Angular Router có thể tạo EnvironmentInjector cho route providers. Trong nhiều cấu hình, **injector route tiếp tục tồn tại sau navigation**, khác với component view đã destroy. Với `RouteReuseStrategy` tùy biến, **cả component và subtree có thể bị detach để dùng lại**, không chạy `ngOnDestroy` lúc detach. Các behavior này phụ thuộc version, strategy và tính năng cleanup đã bật.

Từ Angular v22.2 có `withAutoCleanupInjectors()` (opt-in) để dọn route injectors không còn active/được reuse khi policy `RouteReuseStrategy.shouldDestroyInjector` cho phép. Ở một số version cũ tên API là experimental, hoặc không có. **Không viết test kỳ vọng tự destroy injector khi chưa cấu hình và xác nhận version.**

### 16.3. Test đúng owner mà bạn thực sự muốn giải phóng

| Muốn kiểm | Test cần điều khiển | Assertion |
| --- | --- | --- |
| Component destroy | `fixture.destroy()` | `DestroyRef` cleanup/`ViewClosed` dispatch |
| Router navigate khỏi route (không reuse) | `RouterTestingHarness` hoặc Router navigation | Component inactive, view result cleared theo policy |
| Route detach để reuse | Custom RouteReuseStrategy/harness | Có/không phát deactivate theo thiết kế |
| Route injector destroy | Thực sự destroy EnvironmentInjector/route cấu hình cleanup | Route-level services/effects teardown theo chính sách |
| Root Store reset khi logout | `Store.dispatch(SessionChanged)` | Root private rows/entities/cache cleared |
| Feature reducer unregister | Owner injector lifecycle + registration test | Feature key/selector behavior theo NgRx version |
| Stale outcome không ghi | Dispatch outcome muộn | Reducer trả state giữ nguyên |

Đừng gộp “feature đã bị hủy” thành một boolean mơ hồ. Hãy định nghĩa: component view? route provider? reducer registration? Effect subscription? entity cache? Vòng đời của mỗi thứ có thể khác.

### 16.4. Với route reuse, có thể cần explicit `ViewDeactivated`

Nếu product yêu cầu xóa dữ liệu ngay khi người dùng **rời màn hình**, kể cả component bị **detach** chứ không destroy, phải nối **deactivate/detach** từ Router outlet/host vào view lifecycle:

```text
Router outlet deactivation hoặc detach
    ↓
ViewLifecycleCoordinator.deactivate(viewId)
    ↓
CatalogViewActions.closed({viewId})
    ↓
Reducer clear dữ liệu view + Effect cancel GET
```

Đây là **sơ đồ hợp đồng**, không phải API NgRx tự phát. Trong Angular, `RouterOutlet` có các output như `activate`, `deactivate`, `attach`, `detach` để host tự quyết policy. Nếu dùng reuse, view reattach cần event `ViewOpened` mới hoặc contract khôi phục state rõ ràng; không được vừa giữ cached view vừa assume nó đã bị destroy.

### 16.5. Trang có route params thay đổi mà component không destroy

Ví dụ `/catalog/tenant-a` → `/catalog/tenant-b` có thể tái sử dụng component theo cấu hình Router. `ngOnInit` không nhất thiết chạy lại, nên phải **subscribe route params** và phát command scope/view transition hợp lệ. Quyền tenant phải do backend/auth coordinator xác nhận; route param thay đổi không tự cấp quyền. Test route param transition độc lập với `fixture.destroy()`.

## 17. NgRx Entity: logout phải clear cả `ids` và `entities`

Một feature dùng `@ngrx/entity` lưu sản phẩm normalized. Nếu chỉ reset `loading=false` mà không clear entity adapter, selector `selectAll` vẫn có thể trả sản phẩm private của user A sau logout.

### 17.1. Entity reducer minh họa riêng

```ts
// private-products.reducer.ts
import {
  EntityState,
  createEntityAdapter
} from '@ngrx/entity';
import { createReducer, on } from '@ngrx/store';
import { Product } from './catalog.model';
import { SessionActions } from './catalog.actions';

export interface PrivateProductsState
  extends EntityState<Product> {
  readonly scopeKey: string | null;
  readonly generation: number;
}

export const adapter = createEntityAdapter<Product>();

export const initialPrivateProductsState =
  adapter.getInitialState({
    scopeKey: null as string | null,
    generation: 0
  });

export const privateProductsReducer = createReducer(
  initialPrivateProductsState,
  on(SessionActions.changed, (
    _state,
    { scopeKey, generation }
  ) =>
    adapter.removeAll({
      ...initialPrivateProductsState,
      scopeKey,
      generation
    })
  )
);
```

Đây là **một reducer phụ, độc lập** với catalog view reducer ở mục 6. Nếu entity collection thực sự là account-scoped root cache, reset nó trên logout/session change; nếu collection owned by view, có thể thêm action view close tương ứng. Không dùng cả hai reducer như hai writable owners của cùng một collection trừ khi phân chia rõ trách nhiệm.

### 17.2. Test `removeAll` có xóa entity thực hay không

```ts
// private-products.reducer.spec.ts
import {
  adapter,
  initialPrivateProductsState,
  privateProductsReducer
} from './private-products.reducer';
import { SessionActions } from './catalog.actions';

it('logout xóa normalized entity cache', () => {
  const populated = adapter.setAll([
    {
      id: 'P-101',
      name: 'Angular Signals',
      priceVnd: 180_000,
      stock: 5
    }
  ], {
    ...initialPrivateProductsState,
    scopeKey: 'ACCOUNT-A/TENANT-1',
    generation: 3
  });

  expect(adapter.getSelectors().selectAll(populated).length)
    .toBe(1);

  const cleared = privateProductsReducer(
    populated,
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  expect(cleared.ids).toEqual([]);
  expect(cleared.entities).toEqual({});
  expect(adapter.getSelectors().selectAll(cleared)).toEqual([]);
  expect(cleared.scopeKey).toBeNull();
  expect(cleared.generation).toBe(4);
});
```

**Không chỉ kiểm `selectAll` đã lọc dữ liệu theo auth flag** mà bỏ qua bản thân `ids/entities` vẫn còn. Khi sản phẩm private thuộc nhiều tài khoản/tenant, clear/invalidate chính xác theo scope và storage cache; backend vẫn phải authz.

### 17.3. Entity metadata khác HTTP request state

`ids/entities` lưu dữ liệu normalized. Metadata như `loading`, `error`, `activeRequestId`, `sessionEpoch` vẫn cần owner riêng hoặc chung trong feature state. `adapter.removeAll` **không tự** cancel HTTP, reset unrelated feature flags hoặc kiểm stale outcome: kết hợp với reducer guard/Effect lifecycle như các mục trước.

## 18. `provideMockStore` và `provideMockActions`: khi nào dùng?

### 18.1. MockStore thích hợp kiểm consumer, không kiểm reducer

Nếu test một component chỉ cần “Store selector trả canSearch=false thì button disabled”, `provideMockStore` phù hợp:

```ts
// catalog-page.presenter.spec.ts — selector-driven view test
import { TestBed } from '@angular/core/testing';
import { provideMockStore } from '@ngrx/store/testing';
import { CatalogVm, selectCatalogVm } from './catalog.selectors';

const disabledVm: CatalogVm = {
  status: 'signedOut',
  query: '',
  rows: [],
  count: 0,
  canSearch: false,
  error: null
};

TestBed.configureTestingModule({
  providers: [
    provideMockStore({
      selectors: [
        { selector: selectCatalogVm, value: disabledVm }
      ]
    })
  ]
});
```

Đây chỉ là setup minh họa để test consumer. **MockStore không chạy reducer thật** khi `dispatch(SessionActions.changed)`. Nếu bạn assert “logout đã clear state” trên một MockStore không tự cập nhật selector, test có thể vô nghĩa. Dùng pure reducer test hoặc real Store integration cho reset.

### 18.2. MockActions thích hợp kiểm Effect mapping một cách cô lập

NgRx `provideMockActions` cấp stream Actions giả. Khi không dùng Effects runner để auto-dispatch, bạn subscribe output của Effect trực tiếp. Nếu Effect đọc Store state bằng `concatLatestFrom`, **phải cung cấp state sau reducer một cách nhất quán** trong MockStore trước khi phát action.

```ts
// catalog.effects.mapping.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockStore } from '@ngrx/store/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject, of } from 'rxjs';
import { CatalogEffects } from './catalog.effects';
import { CatalogApi } from './catalog.api';
import {
  CatalogApiActions,
  CatalogPageActions
} from './catalog.actions';
import { catalogFeature } from './catalog.selectors';
import { initialCatalogState } from './catalog.model';

it('isolated Effect map API rows thành Success action', () => {
  const actions$ = new Subject<Action>();
  const stateAfterReducer = {
    ...initialCatalogState,
    scopeKey: 'ACCOUNT-A/TENANT-1',
    generation: 3,
    activeViewId: 'VIEW-1',
    activeRequestId: 'REQ-1',
    query: 'angular',
    status: 'loading' as const
  };

  TestBed.configureTestingModule({
    providers: [
      CatalogEffects,
      provideMockActions(() => actions$),
      provideMockStore({
        selectors: [{
          selector: catalogFeature.selectCatalogState,
          value: stateAfterReducer
        }]
      }),
      {
        provide: CatalogApi,
        useValue: {
          search: () => of([{
            id: 'P-101',
            name: 'Angular Signals',
            priceVnd: 180_000,
            stock: 5
          }])
        }
      }
    ]
  });

  const effect = TestBed.inject(CatalogEffects);
  const output: Action[] = [];
  const sub = effect.load$.subscribe(event =>
    output.push(event)
  );

  actions$.next(CatalogPageActions.searchRequested({
    query: 'angular',
    viewId: 'VIEW-1',
    requestId: 'REQ-1',
    scopeKey: 'ACCOUNT-A/TENANT-1',
    generation: 3
  }));

  expect(output).toEqual([
    CatalogApiActions.searchSucceeded({
      rows: [{
        id: 'P-101',
        name: 'Angular Signals',
        priceVnd: 180_000,
        stock: 5
      }],
      viewId: 'VIEW-1',
      requestId: 'REQ-1',
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 3
    })
  ]);

  sub.unsubscribe();
  actions$.complete();
});
```

**Bẫy thường gặp:** `provideMockActions` phát action vào Effect nhưng **không dispatch action qua reducer thật**. Với Effect dùng `concatLatestFrom(selectCatalogState)`, nếu mock state chưa được đặt thành `status='loading'` và active request phù hợp, filter sẽ bỏ action. Dùng `MockStore.setState/overrideSelector + refreshState` theo API/version nếu cần thay đổi snapshots giữa các actions; không giả reducer chạy khi dùng MockStore.

### 18.3. Không subscribe một Effect đang chạy full integration hai lần

Ở integration test dùng `provideEffects(CatalogEffects)`, Effects runner đã subscribe output và dispatch actions. Nếu bạn lại tự `effect.load$.subscribe()`, có thể khởi động **hai HTTP requests** cho một action vì Observable effect là cold theo subscription. Khi test isolated effect, không đăng ký runner; khi test full integration, chỉ dispatch action qua Store và quan sát state/HTTP.

### 18.4. Test reducers và effects không thay thế nhau

Một Effect test pass “gửi Success(B)” không có nghĩa reducer đã bỏ Success(A) muộn. Một reducer test pass “logout reset” không có nghĩa Effect đã unsubscribe HTTP. Và một component test pass “không render rows” không có nghĩa root cache đã được xóa. Cần ma trận các tầng, không chọn một test đại diện tất cả.

## 19. Nguồn async ngoài Effect vẫn có thể phát sau cleanup

### 19.1. `from(Promise)` có thể bỏ emission nhưng không hủy Promise

`switchMap` unsubscribe `from(promise)` làm observer cũ không nhận `next`, nhưng Promise tự nó không có primitive cancel chung; network/CPU của `async function` có thể tiếp tục. Khi gọi fetch, adapter có thể dùng `AbortController`, nhưng điều này chỉ yêu cầu abort ở client, **không bảo đảm backend rollback**.

Để kiểm bằng unit test, dùng deferred Promise có `resolve` theo ý test, không dùng `sleep(100)`. Sau khi logout hoặc đóng view, resolve A và dispatch một **late action** theo đúng dữ liệu cũ để test reducer guard.

### 19.2. WebSocket, SDK callbacks và cache bên ngoài Store

Các nguồn khác có thể dispatch `CatalogApiActions.searchSucceeded` ngay cả khi Effect GET đã cancel:

- WebSocket hoặc Server-Sent Events cập nhật sản phẩm.
- IndexedDB/localStorage cache/hydration.
- Callback từ SDK không hỗ trợ unsubscribe.
- Background sync, Service Worker hoặc timer.
- NgRx Effect khác đang theo dõi cùng domain.

Đừng chỉ test `HttpTestingController.cancelled`; test riêng **mọi đường ghi vào owner state** hoặc dồn chúng vào một reducer guard chung. Với account switch, cache key tối thiểu phải mang auth scope, tenant, version và query/context; reset/invalidation không thể giao hết cho view.

### 19.3. Không phát lại mutation khi logout

GET search latest-only có thể cancel. Nhưng POST/PATCH thanh toán có thể đã commit server. Nếu logout xảy ra khi mutation đang pending, yêu cầu có thể là **không hiển thị receipt trong session mới**, đồng thời **đối chiếu kết quả từ backend** khi cần; không nên tin `unsubscribe` là transaction rollback. Test backend idempotency/revision ở tầng server, còn reducer guard bảo vệ client state.

## 20. Privacy, cache, SSR và đa tab

### 20.1. Store root không phải nơi an toàn tuyệt đối

Root Store là JavaScript memory trong một tab; DevTools có thể lưu action/state history. Không đưa secrets vào action payload; với private search results, logout phải clear theo policy và DevTools không được coi là audit vault bảo mật. Nếu product yêu cầu xóa dữ liệu khỏi log/telemetry, đó là một control riêng ngoài reducer reset.

### 20.2. LocalStorage/indexedDB không tự clear khi Store reset

`SessionActions.changed(null,...)` xóa NgRx state qua reducer nhưng **không tự xóa** persisted cache, `localStorage` hoặc IndexedDB. Có thể dùng logout coordinator hoặc Effect listen session change để gọi cache port có scope; test fake port xác nhận key private bị invalidate. Không đọc/ghi browser storage trong reducer vì reducer phải thuần và SSR có thể không có `window`.

### 20.3. SSR cần isolate private state theo request

Không dùng một module-level mutable object hoặc singleton cache process-wide cho nhiều SSR requests của những user khác nhau. Angular/Ngrx state per-request phải có DI/request context phù hợp; test SSR auth A/B riêng và không chia data. User A ở browser này cũng không được dùng snapshot từ user B chỉ vì URL/query giống.

### 20.4. Multi-tab logout cần explicit coordination

Logout trong tab A không tự dispatch action vào Store của tab B. Nếu sản phẩm cần logout đồng bộ, dùng cơ chế cross-tab phù hợp (ví dụ storage event hoặc BroadcastChannel) để auth coordinator tab B phát **session reset**, rồi clear Store/cache của B. Server vẫn phải invalidate session/credentials; browser event không phải security boundary hay exactly-once message bus.

### 20.5. Session generation chỉ là correlation, không phải authz

Một attacker có thể tự dispatch JavaScript actions có `scopeKey='ADMIN'`. Vì vậy backend phải kiểm auth token/permissions; frontend generation chỉ ngăn **race và nhầm phiên trong local state**. Không cho test guard này thay thế integration tests cho server authorization.

## 21. Bảng chọn tầng kiểm thử theo mục tiêu

| Câu hỏi | Test ưu tiên | Bằng chứng |
| --- | --- | --- |
| Logout xóa rows/query/error | Pure reducer | State sau Session Changed là reset |
| Logout khi loading chặn late success/error | Pure reducer | Outcome cũ trả same state |
| ViewClosed giữ session | Pure reducer | scope/generation không đổi |
| Close VIEW-1 không xóa VIEW-2 | Pure reducer | activeViewId mới giữ nguyên |
| Effect hủy GET trên logout | Full Store + Effects + HttpTestingController | `TestRequest.cancelled` |
| Close stale không hủy GET B | Full integration | GET B vẫn active rồi thành công |
| Rejected SearchRequested không hủy request đang chạy | Full integration | request hiện hành không canceled |
| HTTP 503 rồi retry thành công | Full integration | Effect vẫn lắng nghe actions |
| Component destroy thật dispatch close | TestBed fixture | state reset + HTTP cancel |
| Route detach/reuse | Router harness hoặc browser E2E | Lifecycle event policy đúng |
| Injector route bị destroy | Route injector/Router config test | Provider teardown đúng version |
| NgRx normalized entities cleared | Pure entity reducer | ids=[], entities={} |
| Component render đúng empty/signedOut | MockStore + fixture hoặc Store thật | DOM/ARIA đúng contract |
| Effect mapping output action đúng | MockActions + MockStore | Output Action metadata đúng |
| External cache bị clear | Fake cache port + logout integration | Keys/data private invalidated |
| Promise/callback outcome sau logout bị bỏ | Deferred fake + reducer | State vẫn thuộc session hiện hành |
| SSR không rò rỉ A sang B | SSR integration | Request-scoped state isolation |
| Backend access của user B | API integration security | Authorization server thực |
| POST idempotency khi logout | Backend transaction tests | Server receipts/revisions |

Không có một test duy nhất đủ chứng minh mọi hàng. Nguyên tắc là **xác định owner rồi kiểm đúng boundary**.

## 22. Timeline chi tiết: session A, view V1, session B, view V2

Ta quay lại dữ kiện mục 2 và làm rõ **những state trung gian** trước bài tập.

| Mốc | Intent/Outcome | Owner hiện hành | Catalog state kỳ vọng |
| --- | --- | --- | --- |
| T0 | Auth A/T1 gen3 | Session A, chưa có view | idle, rows=[], activeView=null |
| T1 | ViewOpened(V1), Search angular R1 | A/gen3, V1, R1 | loading angular, rows=[] |
| T2 | Succeeded(R1,[P-101]) | A/gen3, V1 | success angular, rows=[P-101] |
| T3 | Search rxjs R2 | A/gen3, V1, R2 | loading rxjs, rows=[], active=R2 |
| T4 | Logout, gen4 | signedOut, no view | signedOut, rows=[], active=null; R2 cancelled |
| T5 | External Succeeded(R2,A/gen3) | signedOut | Ignored; still signedOut, rows=[] |
| T6 | Login B/gen5, ViewOpened(V2) | B/gen5, V2 | idle, rows=[], activeView=V2 |
| T7 | Search rxjs R3; Succeeded(R3,[P-202]) | B/gen5, V2 | success rxjs, rows=[P-202] |
| T8 | Search ngrx R4 pending, Closed(V2) | B/gen5, no active view | idle, rows=[], active=null; R4 cancelled |
| T9 | External Succeeded(R4,B/gen5) | B/gen5, no view | Ignored; still idle, rows=[] |
| T10 | Late Closed(V1) | B/gen5, no view | Ignored; still idle, rows=[] |

**Chú ý:** T10 trong bảng có no view active, nên late close không làm thay state và không còn HTTP nào để hủy. Để kiểm **khả năng bảo toàn GET B đang active**, cần một **kịch bản riêng**: VIEW-1 → VIEW-2 mở và R3 pending → late Closed(V1) → R3 vẫn chạy, như integration test mục 14.2. Không ghép hai lịch khác nhau rồi kết luận “T10 request B vẫn pending” khi T8 đã đóng view.

### 22.1. Mỗi outcome thuộc một stamp cố định

```text
REQ-1 = {view: V1, account:A/T1, gen:3, q:'angular'}
REQ-2 = {view: V1, account:A/T1, gen:3, q:'rxjs'}
REQ-3 = {view: V2, account:B/T1, gen:5, q:'rxjs'}
REQ-4 = {view: V2, account:B/T1, gen:5, q:'ngrx'}
```

Khi API trả REQ-2 tại T5, **không** đọc `currentScopeKey=B` rồi gắn metadata B vào rows của A. Metadata phải được capture trước GET. Outcome có thể mang cùng query `rxjs` với R3 nhưng **không** có cùng session/view/request ID.

### 22.2. Những tập dữ liệu không được cộng lẫn

T2 có một kết quả P-101 giá **180.000 VND**. T7 có một kết quả khác P-202 giá **230.000 VND**. Chúng thuộc **hai người dùng/phiên và hai truy vấn độc lập**, không phải hai dòng một đơn hàng. Không cộng thành một hóa đơn 410.000 VND. Nếu cần test phép tính tiền giỏ hàng riêng, thiết kế dữ kiện giỏ hàng và backend authoritative, không dùng search result snapshots.

## 23. Bài thực hành — kiểm tra logout và feature teardown

Bài có **sáu ca độc lập**, dựa trên mã minh họa đã có và không yêu cầu truy cập source module nào khác. Hãy dự đoán state, action, HTTP và test thích hợp **trước khi xem đáp án ở mục 24**.

### 23.1. Ca A: Logout sau khi dữ liệu đã tải

Dữ kiện:

- Session A/T1, generation3.
- VIEW-1 đã `Opened`.
- `Search Requested(angular,REQ-1)` đã `Succeeded` với `[P-101]`.
- P-101 là Angular Signals, giá **180.000 VND**, stock5.
- Logout phát `SessionActions.changed({scopeKey:null,generation:4})`.

Câu hỏi:

1. Trước logout, `status/rows/query/activeViewId/activeRequestId` là gì?
2. Sau logout, hãy viết object state chính xác cho `scopeKey/generation/status/rows/query/error/activeViewId/activeRequestId`.
3. Nếu UI có `@if (signedOut)` nên không hiện P-101 nhưng `state.rows` vẫn còn P-101, test có được coi là đạt không?
4. Viết một pure reducer test, không dùng TestBed hoặc HttpTestingController.
5. Nếu P-101 đã nằm trong NgRx Entity cache khác, phải kiểm thêm field nào?

### 23.2. Ca B: Logout trong lúc GET chưa hoàn thành

Dữ kiện:

- A/gen3, V1.
- R2 tìm `rxjs` đang pending.
- Logout A/gen4 trong lúc R2 chưa có response.
- Một producer khác vẫn dispatch `Search Succeeded(R2,A/gen3,[P-202])` sau logout.

Câu hỏi:

6. Bằng test nào chứng minh client HTTP R2 bị unsubscribe?
7. Bằng test nào chứng minh late outcome R2 **không** làm Store trở lại success?
8. Có được gọi `reqR2.flush([P-202])` sau khi `reqR2.cancelled===true` để giả producer khác không?
9. Nếu `catchError` của HTTP đặt ngoài toàn bộ Effect Actions stream, rủi ro gì khi request sau cần chạy?
10. Nếu logout chỉ set `loading=false` mà không clear `rows` và active IDs, còn lỗi gì?

### 23.3. Ca C: Đóng feature nhưng không logout

Dữ kiện:

- Session A/gen3 vẫn hợp lệ.
- VIEW-1 đang tải R4 tìm `ngrx`.
- Component thật bị destroy, tạo `ViewClosed(VIEW-1)`.
- Một request result R4 từ nguồn ngoài tới muộn.
- Sau đó người dùng có thể mở VIEW-2.

Câu hỏi:

11. Sau close, `scopeKey/generation` phải còn gì? `status/rows/activeViewId/activeRequestId` ra sao?
12. Test `fixture.destroy()` cần chứng minh những side effects nào?
13. Nếu chỉ test `catalogReducer(state, ViewClosed)`, đã đủ chứng minh `DestroyRef.onDestroy` thực sự dispatch action chưa?
14. Khi mở VIEW-2, nếu VIEW-1 gửi close muộn, reducer phải làm gì?
15. Đóng view có nên xóa cart global không? Vì sao?

### 23.4. Ca D: ViewClosed cũ và request của view mới

Dữ kiện:

- A/gen3.
- VIEW-1 từng mở; giờ VIEW-2 active.
- GET R3 của VIEW-2 cho `rxjs` pending.
- Một `CatalogViewActions.closed({viewId:'VIEW-1'})` đến muộn.

Câu hỏi:

16. Vì sao reducer có thể bỏ close đúng, nhưng Effect vẫn hủy nhầm GET R3?
17. Operator `filter` phải đứng **trước hay sau `switchMap`** để một event rejected không cancel inner?
18. Nếu `reqR3.cancelled===true` sau close cũ, assertion nào fail?
19. Nếu close cũ bị bỏ, kết quả P-202 từ R3 sau đó có được chấp nhận không?
20. Làm sao test bằng real Store/Effects/HttpTestingController mà không phụ thuộc thời gian thật?

### 23.5. Ca E: Đổi account và cùng account login lại

Dữ kiện:

- A/T1 gen3 có R1 pending.
- Logout → gen4.
- B/T1 login gen5, VIEW-2 mở, R3 pending.
- Một late Succeeded(R1,A/gen3) tới.
- Một kịch bản khác: A/T1 login lại ở gen5 (scopeKey vẫn bằng A/T1).

Câu hỏi:

21. Metadata nào bắt buộc phải so ở reducer để kết quả A không ghi vào B?
22. Vì sao chỉ so `scopeKey` là chưa đủ cho login lại A?
23. Dữ liệu HTTP/cache cùng query `rxjs` nhưng khác session có thể reuse không?
24. Sau logout, có cần clear localStorage/IndexedDB/cache ngoài Store không? Tầng nào chịu trách nhiệm?
25. Có thể coi một `scopeKey` do browser tự dispatch là backend authorization không?

### 23.6. Ca F: Kiến trúc route, MockStore và Signals

Dữ kiện:

- Một route dùng `provideState(catalogFeature)` và `provideEffects(CatalogEffects)`.
- `RouteReuseStrategy` có thể detach component.
- Test team dùng `provideMockStore` cho component.
- Một feature khác dùng component-provided SignalStore.
- Màn hình dùng `store.selectSignal(selectCatalogVm)`.

Câu hỏi:

26. Ngay khi navigate away, có được mặc định route injector bị destroy không? Vì sao?
27. Nếu route detach để reuse, callback `DestroyRef.onDestroy` có chạy ngay không? Cần policy lifecycle nào?
28. MockStore có tự chạy reducer khi dispatch logout không?
29. Khi nào dùng `provideMockStore` là hợp lý, và khi nào nên dùng `provideStore` thật?
30. Component-provided SignalStore destroy theo component có chứng minh **root NgRx catalog** đã reset chưa?
31. Nếu `selectSignal` trả UI signedOut, vậy root private `rows` đã chắc chắn xóa chưa?
32. Muốn kiểm Angular navigation thực, bạn dùng component TestBed riêng hay RouterTestingHarness/E2E?
33. Vì sao replay action trong Store DevTools không thể được coi là backend audit log hoặc transaction rollback?

### 23.7. Yêu cầu bài nộp

Bài giải tối thiểu cần:

- Một **pure reducer test** cho logout sau success và logout khi loading.
- Một **pure reducer test** cho stale success/failure sau session đổi.
- Một test **close view đúng ID giữ session** và **close sai ID không làm thay Store**.
- Một **full integration** kiểm HTTP cancel trên logout.
- Một **full integration** kiểm stale ViewClosed **không** cancel GET đang active của view mới.
- Một **component fixture** test `destroy` dispatch close và hủy GET.
- Một test `@ngrx/entity` clear `ids/entities` nếu feature dùng entity adapter.
- Một test auth A/gen3 → B/gen5 không reuse private result.
- Một bảng giải thích rõ sự khác nhau của `provideMockStore` và Store thật.
- Một quy tắc cụ thể cho route detach/reuse và cache reset.

**Không** dùng `sleep(100)` làm bằng chứng cancellation hoặc stale result: dùng `HttpTestingController` và dispatch outcome test chủ động.

## 24. Đáp án — reset, cancellation và stale guard

### 24.1. Ca A: Logout sau success

Trước logout:

```text
scopeKey = ACCOUNT-A/TENANT-1
generation = 3
activeViewId = VIEW-1
activeRequestId = null
query = angular
status = success
rows = [P-101]
error = null
```

Sau logout:

```text
scopeKey = null
generation = 4
activeViewId = null
activeRequestId = null
query = ''
status = signedOut
rows = []
error = null
```

Chỉ ẩn P-101 trong template **không đạt**: root Store vẫn có dữ liệu riêng tư nếu `rows` không clear. Entity feature khác cần kiểm `ids=[]` và `entities={}`, cùng các cache khác theo policy. Pure reducer test mục 10.2 là lời giải đầy đủ.

### 24.2. Ca B: Logout khi R2 pending

Phải có **hai bằng chứng độc lập**:

1. Dispatch `Session Changed(null,4)` khi R2 active, `HttpTestingController.expectOne` giữ request rồi assert `request.cancelled===true`.
2. Dispatch thủ công `CatalogApiActions.searchSucceeded`/`searchFailed` mang metadata A/gen3/R2 **sau reset**, assert `signedOut,rows=[]` và same state khi appropriate.

Không `flush` TestRequest đã canceled để giả outcome từ producer khác. `catchError` đặt trong HTTP inner để Effect còn sống với search mới. Nếu chỉ tắt loading mà giữ active request/rows, B có thể nhận dữ liệu cũ hoặc trạng thái error không hợp lệ.

### 24.3. Ca C: View close giữ session

Sau close đúng VIEW-1:

```text
scopeKey = ACCOUNT-A/TENANT-1
generation = 3
status = idle
query = ''
rows = []
activeViewId = null
activeRequestId = null
error = null
```

`fixture.destroy()` cần chứng minh view-close event thực sự được dispatch (qua state change), HTTP pending bị unsubscribe, và kết quả cũ không còn. Pure reducer test **không** kiểm wiring `DestroyRef` trong component; đó là test riêng mục 15. Cart global không reset chỉ vì view catalog đóng, trừ khi product có policy khác.

### 24.4. Ca D: Close cũ không cancel request mới

NgRx Effect naïve có `switchMap` nhận mọi ViewClosed; dù reducer bỏ close cũ, outer event vẫn khiến `switchMap` unsubscribe GET của VIEW-2. Do đó **filter event dựa state sau reducer trước khi switchMap**. Test mục 14.2 cần `expect(reqR3.cancelled).toBeFalse()`, rồi `reqR3.flush([P-202])`, expect rows P-202 và status success. Không sleep.

### 24.5. Ca E: Session switch

Reducer so `requestId/viewId/scopeKey/generation`. Cùng query không đủ; cùng scope nhưng generation khác cũng không đủ. Cache private phải partition theo auth/session/tenant và invalidate khi logout, có thể cần xóa localStorage/IndexedDB theo policy. `Session Changed` client chỉ phục vụ state consistency; backend độc lập kiểm authz.

### 24.6. Ca F: Route, mock và Signals

- Route injector có thể sống sau navigation; Angular v22.2 có `withAutoCleanupInjectors()` opt-in, phụ thuộc reuse strategy/config.
- Detached component có thể không destroy, nên cần deactivation/detach event nếu policy muốn clear ngay khi rời màn hình.
- `provideMockStore` chỉ stub selectors/state, không thực thi reducer theo dispatch; dùng cho consumer tests.
- Dùng Store thật cho reset/action→reducer→Effect→HTTP integration.
- Component-provided SignalStore destroy không chứng minh root NgRx feature/cache bị clear.
- `selectSignal` chỉ là cách đọc Store; UI signedOut không tự bảo đảm raw root rows đã rỗng.
- RouterTestingHarness/E2E cho navigation/reuse; TestBed fixture trực tiếp cho component destroy.
- DevTools time-travel/replay reducers không chứng minh server POST rollback, và action log frontend không phải audit log.

### 24.7. Test ngắn tự đối chiếu invariant

```ts
// Mọi snippet test chi tiết đã có trong mục 10–15.
// Đây là checklist assertions, không phải file test đầy đủ.

// Logout:
expect(state().status).toBe('signedOut');
expect(state().rows).toEqual([]);
expect(state().activeRequestId).toBeNull();

// View close:
expect(state().status).toBe('idle');
expect(state().scopeKey).toBe(scopeA);
expect(state().activeViewId).toBeNull();

// Pending HTTP:
expect(reqA.cancelled).toBeTrue();

// Late view close:
expect(reqB.cancelled).toBeFalse();
expect(state().activeViewId).toBe('VIEW-2');

// Late outcome:
expect(staleReducerResult).toBe(beforeStaleAction);
```

Các biến `state/reqA/reqB/staleReducerResult` trong bảng phải được dựng từ test tương ứng — **đây không phải một test duy nhất** với các assertions có thể chạy liên tiếp. Cố dồn logout, đóng view, mở view và late outcome vào một test lớn dễ che lỗi thứ tự và gây khó debug.

### 24.8. Tiêu chí tự chấm

Bài làm đạt khi mỗi invariant có ít nhất một test đúng tầng, đặc biệt:

- Clear cả rows và active metadata khi logout.
- Cancel HTTP khi logout/close **hợp lệ**.
- Không cancel GET mới khi close/search cũ **bị reducer từ chối**.
- Không accept late success **hoặc late failure**.
- Giữ auth khi chỉ close view.
- Không reuse data của A cho B hoặc phiên A mới.
- Không nhầm MockStore dispatch với real reducer.
- Không dựa vào route injector destroy không được config.
- Không nhầm client cancellation với server rollback.

## 25. Những anti-pattern cần tránh

### 25.1. “Logout chỉ cần ẩn UI là đủ”

State private vẫn có thể còn trong Store/cache/DevTools. **Sửa:** reducer reset thật + cache invalidation + backend session handling.

### 25.2. “Hủy HTTP là không còn stale response”

Một producer khác có thể dispatch outcome muộn. **Sửa:** correlation guard tại reducer.

### 25.3. “Reducer guard đủ, không cần cancel GET”

State vẫn đúng nhưng request stale có thể tiếp tục tiêu tài nguyên và log dữ liệu. **Sửa:** cancel producer theo policy, test bằng `TestRequest.cancelled`.

### 25.4. “Mọi ViewClosed đều cancel current request”

Close cũ từ VIEW-1 có thể hủy GET của VIEW-2. **Sửa:** lọc lifecycle event hợp lệ **trước** `switchMap`.

### 25.5. “RequestId là đủ, không cần session”

RequestID có thể trùng qua runtime/tab; cùng query vẫn thuộc user khác. **Sửa:** viewId + requestId + scopeKey + generation.

### 25.6. “Cùng user login lại thì có thể dùng cache cũ vô điều kiện”

Generation mới có thể đi kèm permissions/tenant/session khác. **Sửa:** clear/revalidate theo auth epoch và backend.

### 25.7. “Component destroy sẽ xóa root reducer”

Root Store sống theo application lifetime. **Sửa:** explicit ViewClosed reset hoặc chọn owner khác.

### 25.8. “Navigation away = route injector destroy”

Route injectors có thể được giữ; reuse/detach có thể giữ component. **Sửa:** kiểm version/RouteReuseStrategy/cleanup configuration và test thực.

### 25.9. “provideState ở route tự giải quyết privacy”

Ngay cả khi feature unregistered, private cache/root Store khác vẫn có thể giữ data; auth logout cần policy rộng hơn. **Sửa:** kiểm mọi owner, không trông vào một provider.

### 25.10. “MockStore dispatch chạy reducer”

MockStore chỉ hỗ trợ stub state/selectors, không tự test real reducer transitions. **Sửa:** pure reducer hoặc full integration.

### 25.11. “subscribe Effect trực tiếp trong provideEffects integration”

Có thể tạo hai subscriptions và hai HTTP requests. **Sửa:** chọn isolated Effects test **hoặc** runner full integration.

### 25.12. “CatchError ngoài toàn bộ Actions stream cũng retry bình thường”

Effect có thể complete sau lỗi và bỏ actions tương lai. **Sửa:** catchError trong HTTP inner và test error→new request.

### 25.13. “Reset status nhưng giữ entity IDs”

`selectAll` vẫn đọc dữ liệu cũ nếu cache chưa clear. **Sửa:** adapter.removeAll, test ids/entities.

### 25.14. “Replay DevTools chứng minh backend đã hoàn tác”

Redux replay reducer thuần không rollback server POST. **Sửa:** backend transaction/idempotency/receipts.

### 25.15. “scopeKey trong action là security authorization”

Bất kỳ JavaScript client nào cũng có thể dispatch action giả. **Sửa:** backend authz, token/session validation.

### 25.16. “NgRx Selector che rows thì raw Store sạch”

Selector có thể lọc/ẩn trong khi underlying state vẫn có data. **Sửa:** kiểm reducer raw state và entity cache.

### 25.17. “HTTP TestRequest.cancelled chứng minh server ngừng”

Chỉ chứng minh client unsubscribe. **Sửa:** backend integration cho server behavior, client guard cho UI.

### 25.18. “Dùng sleep để biết request đã xong hoặc không còn gì tới”

Sleep chỉ là thời gian máy; không chứng minh stale event không thể xảy ra. **Sửa:** `req.flush`/deferred Promise/manual dispatch after reset.

### 25.19. “Test tất cả lifecycle chỉ bằng ngOnDestroy”

Custom reuse/detach có thể không destroy. **Sửa:** test Router deactivation và injector cleanup riêng.

### 25.20. “Clear mọi feature khi user rời một page”

Có thể xóa cart/global preferences không thuộc owner view. **Sửa:** data ownership matrix, reset đúng scope.

### 25.21. “Dùng một root SignalStore và NgRx Store ghi cùng catalog”

Hai writable sources tạo split-brain và cache stale. **Sửa:** một owner canonical, nơi khác đọc projection; clear đúng owner.

### 25.22. “Đặt token/PII vào action để debug”

Action log/DevTools có thể lưu lại. **Sửa:** tối giản payload, không chứa secrets; logging/retention/privacy controls.

## 26. Checklist review và tài liệu chính thức

### 26.1. Checklist code review

- **Ownership:** Dữ liệu này root-scoped, route-scoped, view-scoped hay account-scoped?
- **Logout:** Root reducer có xóa rows/entities/query/error/active request?
- **Auth generation:** Thay session có tăng epoch và clear private data?
- **ViewClose:** Close view có giữ auth nhưng clear view-local state?
- **Stale close:** Old VIEW-1 close có được bỏ khi VIEW-2 active?
- **Effect filter:** Event rejected có bị filter **trước** `switchMap`?
- **HTTP:** Logout/close cancel GET pending; `HttpTestingController` xác nhận?
- **Outcomes:** Success **và failure** muộn đều bị từ chối?
- **Metadata:** Request capture view/request/scope/generation lúc bắt đầu?
- **Reducer:** Có thuần, không HTTP/Router/localStorage?
- **Selectors:** Có chỉ derived data, không ẩn bug raw state còn private rows?
- **Entity:** Adapter.removeAll có clear `ids/entities`?
- **Root cache:** Có invalidation ngoài Store, cả persisted cache khi logout?
- **Component:** DestroyRef được test bằng `fixture.destroy()` thật?
- **Router:** Reuse/detach/route injector có policy và tests đúng version?
- **Standalone providers:** Không đăng ký cùng feature vừa root vừa route ngoài kế hoạch?
- **Effect lifetime:** Root versus feature injector được phân biệt?
- **MockStore:** Không dùng nó để giả reducer đã thực thi?
- **MockActions:** Nếu Effect đọc state, test cung cấp post-reducer snapshot?
- **Integration:** Không subscribe Effect hai lần?
- **Errors:** HTTP 503 không làm chết Effect Actions stream?
- **Cross-account:** A/gen3 outcome không ghi vào B/gen5 hoặc relogin A/gen5?
- **Multi-tab:** Logout tab khác được auth coordinator xử lý khi cần?
- **SSR:** Không chia private mutable cache giữa requests server?
- **Security:** Backend luôn authz; action metadata không là authority?
- **Mutations:** Client unsubscribe không được coi là rollback POST?
- **Tests:** Đã có pure reducer, selector, HTTP effect, component teardown và router tests?
- **No sleep:** Tests điều khiển source/outcome thay vì chờ thời gian máy?

### 26.2. Tài liệu NgRx

- [NgRx Store — Tổng quan về actions/reducers/selectors](https://ngrx.io/guide/store).
- [NgRx Store — Actions](https://ngrx.io/guide/store/actions).
- [NgRx Store — Reducers](https://ngrx.io/guide/store/reducers).
- [NgRx Store — Selectors](https://ngrx.io/guide/store/selectors).
- [NgRx Store — Testing](https://ngrx.io/guide/store/testing).
- [NgRx Effects — Khái niệm và registration](https://ngrx.io/guide/effects).
- [NgRx Effects — Testing](https://ngrx.io/guide/effects/testing).
- [NgRx provideEffects API](https://ngrx.io/api/effects/provideEffects).
- [NgRx provideMockStore API](https://ngrx.io/api/store/testing/provideMockStore).
- [NgRx provideMockActions API](https://ngrx.io/api/effects/testing/provideMockActions).
- [NgRx Operators — concatLatestFrom](https://ngrx.io/api/operators/concatLatestFrom).
- [NgRx Entity — Adapter](https://ngrx.io/guide/entity/adapter).
- [NgRx SignalStore — Lifecycle/provider scope](https://ngrx.io/guide/signals/signal-store).
- [NgRx Router Store](https://ngrx.io/guide/router-store).
- [NgRx Store DevTools](https://ngrx.io/guide/store-devtools).

### 26.3. Tài liệu Angular/RxJS

- [Angular — Route reuse và route injector cleanup](https://angular.dev/guide/routing/customizing-route-behavior).
- [Angular — withAutoCleanupInjectors, v22.2+](https://angular.dev/api/router/withAutoCleanupInjectors).
- [Angular — RouterOutlet](https://angular.dev/api/router/RouterOutlet).
- [Angular — RouteReuseStrategy](https://angular.dev/api/router/RouteReuseStrategy).
- [Angular — Dependency injection và route scope](https://angular.dev/guide/di/debugging-and-troubleshooting-di).
- [Angular — Component testing](https://angular.dev/guide/testing/components-scenarios).
- [Angular — RouterTestingHarness](https://angular.dev/api/router/testing/RouterTestingHarness).
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).
- [Angular — Signals](https://angular.dev/guide/signals).
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError).
- [RxJS — TestScheduler / marble testing](https://rxjs.dev/guide/testing/marble-testing).

**Ghi nhớ:** Kiểm tra reset NgRx phải đo được **dữ liệu thực sự bị xóa**, **producer bất đồng bộ bị hủy đúng lúc**, và **outcome cũ bị guard từ chối**. Logout và view-close là hai lifecycle khác nhau; root Store/Effects không tự destroy khi một component biến mất, và route injector có thể sống lâu hơn view theo Router strategy. Dùng **pure reducer tests** cho reset và stale guards, **Store+Effects+HttpTestingController** cho client cancellation, **fixture/Router harness** cho vòng đời thật. Không nhầm hidden UI với cleared Store, không nhầm MockStore với reducer thật, và không nhầm client unsubscribe với backend rollback.
