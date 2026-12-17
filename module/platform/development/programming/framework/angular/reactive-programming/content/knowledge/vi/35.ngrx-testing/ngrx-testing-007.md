# Xác nhận effect tiếp tục hoạt động sau lỗi yêu cầu

Một trang Angular tìm kiếm thiết bị cho thuê theo từ khóa và workspace. Lần tìm kiếm đầu tiên gọi API nhưng server trả HTTP 503. Giao diện phải thông báo lỗi, đồng thời **vẫn xử lý được lần tìm kiếm tiếp theo**. Nếu effect chỉ phát một action thất bại rồi kết thúc subscription, người dùng có thể bấm “Thử lại” nhưng không còn HTTP request nào được gửi đi. Đây là lỗi đặc biệt nguy hiểm vì test chỉ kiểm tra action lỗi đầu tiên vẫn có thể **pass**.

Trong NgRx, Effects lắng nghe luồng `Actions` và biến command thành side effects rồi phát **outcome actions**. Một request có thể complete, error hoặc bị unsubscribe; nhưng **một request lỗi không nên mặc nhiên chấm dứt Effect đang phục vụ nhiều command tương lai**. Cách đặt `catchError`, giới hạn của error handler, lựa chọn flattening operator, xử lý lỗi đồng bộ trong adapter và chiến lược kiểm thử sẽ quyết định điều này.

Bài thuộc chương **Kiểm thử NgRx** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ, bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp: **xác nhận Effect tiếp tục hoạt động sau lỗi yêu cầu**, không chỉ kiểm tra error action riêng lẻ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **lỗi của một HTTP request** với **lỗi kết thúc toàn bộ Effect Observable**.
2. Giải thích vị trí của `catchError` trước/sau `switchMap`, `concatMap`, `mergeMap` và `exhaustMap`.
3. Chuyển lỗi thành action có nghĩa và bảo toàn luồng nghe action mới.
4. Nhận diện hạn chế của NgRx Effects error handler mặc định: không thay thế xử lý lỗi từng request.
5. Xử lý cả Observable `error`, lỗi adapter `throw` đồng bộ và HTTP 200 với JSON không hợp lệ.
6. Thiết kế action `searchRequested`/`searchSucceeded`/`searchFailed` cùng reducer có `requestId` để chống stale outcome.
7. Viết unit test thuần cho response mapper, error classifier và reducer.
8. Test Effect độc lập với `provideMockActions`, fake gateway điều khiển được và API spy.
9. Kiểm tra **hai yêu cầu liên tiếp trên cùng một Effect subscription**: A lỗi, B vẫn success.
10. Dùng `TestScheduler.run` để kiểm chứng thứ tự lỗi, command mới, emission và vòng đời subscription.
11. Dùng `HttpTestingController` với NgRx Store/Effects thật để xác minh HTTP 503 rồi retry/success.
12. Kiểm tra lỗi lặp liên tiếp, response rỗng hợp lệ, lỗi 401/403, hủy request và lỗi response malformed.
13. Tách policy concurrency khỏi error recovery: `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` khác nhau.
14. Kiểm chứng loader/error UI qua Store/Signals mà không coi kết quả HTTP là dữ liệu đáng tin mặc định.
15. Viết checklist để phát hiện “Effect chết sau lỗi” trước khi thay đổi API hoặc refactor pipeline.

## 2. Điều phải chứng minh: một error action là chưa đủ

Giả sử người dùng:

1. Phát `SEARCH_REQUESTED(A, requestId=1)`.
2. HTTP A trả lỗi 503.
3. Effect phát `SEARCH_FAILED(1, 'network')`.
4. Người dùng phát `SEARCH_REQUESTED(B, requestId=2)`.
5. HTTP B trả danh sách thành công.
6. Effect phát `SEARCH_SUCCEEDED(2, items)`.

Test chỉ assert bước 3 chưa chứng minh được bước 6. Một Effect bị kết thúc ở bước 2 **vẫn có thể phát failure action đúng** trước khi dừng vĩnh viễn.

### 2.1. Success criteria

| Điều kiện | Bằng chứng kiểm thử |
| --- | --- |
| HTTP A đã được subscribe | Gateway spy/fake hoặc `HttpTestingController` thấy request A |
| A error | Fake phát `error`/Angular HTTP trả 503 |
| Effect biến lỗi thành outcome | Quan sát `searchFailed({requestId:1,...})` |
| Outer Effect **vẫn đang sống** | Sau A error, phát action B **trên cùng subscription** |
| B mở HTTP mới | Gateway gọi lần 2 hoặc có request B tại HTTP controller |
| B success được chuyển thành outcome | Có `searchSucceeded({requestId:2,...})` |
| Reducer chấp nhận B, không giữ lỗi A | State `ready(requestId=2)` |
| Sau B vẫn tiếp tục nghe lệnh khác | Tùy policy, thêm C để test nhiều vòng lỗi/khôi phục |

**Tiêu chí mạnh nhất:** không dựng lại TestBed, không tạo instance Effect thứ hai, không unsubscribe/resubscribe thủ công giữa A và B. Chính **Effect stream ban đầu** phải xử lý cả hai.

### 2.2. Phân biệt các lớp kết quả

```mermaid
flowchart TD
    USER[UI / Store.dispatch Search Requested] --> EFFECT[NgRx Effect]
    EFFECT --> HTTP[Async API adapter]
    HTTP -->|HTTP thành công, payload hợp lệ| SUCCESS[Search Succeeded]
    HTTP -->|HTTP lỗi| FAIL[Search Failed]
    HTTP -->|HTTP 200, payload sai contract| INVALID[Search Failed: invalid-response]
    SUCCESS --> REDUCER[Reducer]
    FAIL --> REDUCER
    INVALID --> REDUCER
    REDUCER --> SIGNAL[Selector / selectSignal / UI]
    EFFECT -->|tiếp tục nghe| NEXT[Search Requested tiếp theo]
```

Reducer cập nhật trạng thái theo action nhưng không gọi HTTP. Effect mở HTTP nhưng không trực tiếp mutate Store. Selector/Signal cung cấp trạng thái đã chấp nhận cho giao diện.

## 3. Anti-pattern: bắt lỗi ở ngoài toàn bộ luồng action

Đây là dạng thường gây lỗi “Effect không hoạt động sau 503”:

```ts
// SAI nếu muốn phục vụ các lần search tiếp theo.
readonly brokenSearch$ = createEffect(() =>
  this.actions$.pipe(
    ofType(SearchActions.searchRequested),
    switchMap(({ query, requestId }) =>
      this.api.search(query).pipe(
        map(items =>
          SearchActions.searchSucceeded({ requestId, items }),
        ),
      ),
    ),
    catchError(() => of(
      SearchActions.searchFailed({
        requestId: -1,
        kind: 'network',
      }),
    )),
  ),
);
```

Mặc dù `catchError` tạo một giá trị `searchFailed`, nó đang bắt lỗi **sau `switchMap`** trên luồng Effect tổng thể. Khi có lỗi:

1. `catchError` nhận error của pipeline.
2. Nó thay **cả pipeline** bằng `of(failureAction)`.
3. `of(...)` phát action và complete.
4. Subscription của Effect vào `Actions` đã kết thúc; command B tới sau không còn được xử lý qua subscription ấy.

Mã còn mất `requestId` đúng khi error vì handler ngoài không có context request đang lỗi. Đây là dấu hiệu error boundary đặt sai.

### 3.1. Cách đúng: bắt lỗi trong Observable của từng request

```ts
readonly search$ = createEffect(() => this.actions$.pipe(
  ofType(SearchActions.searchRequested),

  switchMap(({ query, requestId }) =>
    this.api.search(query).pipe(
      map(items =>
        SearchActions.searchSucceeded({ requestId, items }),
      ),
      catchError(() => of(
        SearchActions.searchFailed({
          requestId,
          kind: 'network',
        }),
      )),
    ),
  ),
));
```

Ở cấu trúc này, inner A error được biến thành một **next notification chứa failure action**, sau đó inner A complete. `switchMap` vẫn được subscribe vào outer `Actions`, nên action B có thể mở inner B.

Hai đoạn chỉ là minh họa vị trí `catchError`; ví dụ tích hợp bên dưới bổ sung **validation runtime, cancellation và guard theo request ID**.

### 3.2. Bảng vị trí catchError

| Vị trí | Khi request A lỗi | Hệ quả nếu handler trả `of(failure)` |
| --- | --- | --- |
| Bên **trong** `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` | Chỉ inner A được thay bằng failure outcome | Outer vẫn có thể nhận command B |
| Bên **ngoài** flattening operator | Toàn bộ chuỗi outer bị thay bằng `of(...)` | Luồng lắng nghe command có thể complete |
| Không catch | Error nổi lên Effect stream | Có thể kích hoạt NgRx error handler; không có domain failure action đáng tin |
| Catch ở service API và trả dữ liệu mặc định `[]` | Error bị biến thành success rỗng | UI không phân biệt “không có kết quả” với “mạng lỗi” |

**Không phải catch ngoài luôn sai**: có những luồng được thiết kế để kết thúc sau lỗi toàn cục. Nhưng đối với một Effect nghe nhiều action trong suốt vòng đời feature, một lỗi HTTP thường cần xử lý **trong từng inner**.

## 4. Lỗi request và lỗi của Effect không phải một khái niệm

### 4.1. HTTP 503

Server trả 503, `HttpClient` phát `HttpErrorResponse` dưới dạng Observable `error`. Đây là error transport/service, phù hợp để map sang action `searchFailed(kind:'network')`. Không giữ một boolean lỗi ở service rồi hy vọng reducer tự biết.

### 4.2. HTTP 200 với payload sai cấu trúc

`HttpClient.get<T>` **không xác minh kiểu JSON ở runtime**. Một response có thể là `null`, object không có `id`, hoặc array chứa phần tử sai scope. Đây là **response không hợp lệ**, không phải “danh sách rỗng”, và cần outcome `invalid-response` theo contract.

### 4.3. Adapter ném lỗi đồng bộ

Một implementation sai hoặc một validator có thể `throw` **ngay khi hàm `gateway.search(query)` được gọi**, trước khi trả Observable. Nếu gọi trực tiếp method trong projector, lỗi synchronous có thể làm error **outer Effect stream**, dù bên trong HTTP pipeline có `catchError`.

Trong ví dụ tích hợp, dùng:

```ts
defer(() => this.gateway.search(query)).pipe(
  // map, catchError ở trong.
);
```

`defer` chuyển cả việc **gọi gateway method** thành một phần của inner subscription. Nếu method throw ngay, lỗi đó đi vào inner error channel và được `catchError` xử lý. Không biến cách này thành lý do bỏ qua bug logic: lỗi ngoài dự kiến cần logging và test riêng, không nên im lặng coi mọi programmer error là “mạng hỏng”.

### 4.4. NgRx error handler mặc định không thay thế recovery

NgRx Effects có cơ chế error handling/resubscription với các lỗi Effect không được xử lý, tùy phiên bản và cấu hình. Tuy nhiên:

- Nó không phải retry policy cho **một HTTP request** theo nghiệp vụ.
- Nó không tự tạo `searchFailed(requestId)` đúng nội dung cho UI.
- Có thể có giới hạn số lần subscribe lại và khoảng mất action khi stream không lắng nghe.
- Không đảm bảo command bị mất sẽ được replay.
- Nếu toàn bộ pipeline complete **bình thường** do `catchError(() => of(...))` ở ngoài, error handler cũng không có error chưa xử lý để “cứu” nó.

**Mục tiêu bài này** là Effect xử lý lỗi từng request và **duy trì outer subscription**, không dựa vào error handler để hồi sinh một stream đã hỏng.

## 5. Domain và dữ kiện dùng chung

Ví dụ giả định endpoint tìm kiếm danh mục thiết bị theo workspace:

```text
GET /api/inventory/search?workspaceId=W1&q=camera
→ Trả JSON array các thiết bị được quyền đọc trong W1.
```

Đây là hợp đồng học tập, không khẳng định endpoint của một sản phẩm cụ thể.

### 5.1. Model dữ liệu

```ts
export type InventoryItem = Readonly<{
  id: string;
  name: string;
  workspaceId: string;
  available: boolean;
}>;

export type SearchQuery = Readonly<{
  workspaceId: string;
  text: string;
}>;

export const QUERY_A: SearchQuery = {
  workspaceId: 'W1',
  text: 'camera',
};

export const QUERY_B: SearchQuery = {
  workspaceId: 'W1',
  text: 'lens',
};

export const CAMERA_A: InventoryItem = {
  id: 'CAM-A',
  name: 'Máy ảnh A',
  workspaceId: 'W1',
  available: true,
};

export const LENS_B: InventoryItem = {
  id: 'LENS-B',
  name: 'Ống kính B',
  workspaceId: 'W1',
  available: false,
};

export const W1_ITEMS: readonly InventoryItem[] = [
  CAMERA_A,
  LENS_B,
];
```

Không có giá tiền hay thời gian thuê vì chúng không cần thiết để chứng minh recovery. Khi bài tập nói request A rồi B, đây là **hai thao tác độc lập trong một workflow**, không tự cộng dồn số lần HTTP của các test khác.

### 5.2. Phân biệt trạng thái của yêu cầu

```ts
export type SearchFailureKind =
  | 'network'
  | 'unauthorized'
  | 'invalid-response';

export type SearchState =
  | Readonly<{ tag: 'idle' }>
  | Readonly<{
      tag: 'loading';
      requestId: number;
      query: SearchQuery;
    }>
  | Readonly<{
      tag: 'ready';
      requestId: number;
      query: SearchQuery;
      items: readonly InventoryItem[];
    }>
  | Readonly<{
      tag: 'failure';
      requestId: number;
      query: SearchQuery;
      kind: SearchFailureKind;
    }>;

export const initialSearchState: SearchState = {
  tag: 'idle',
};
```

Một request thành công với `items: []` sẽ chuyển sang `ready`, không phải `failure`. Request lỗi phải phát failure action rõ ràng; việc reducer đang ở `failure` sau A **không cấm** action B bắt đầu request mới.

### 5.3. Query key và ID

`requestId` là correlation ID của một ý định tìm kiếm. Nếu dùng một feature state slice chung, ID phải duy nhất trong phạm vi đó, không phải bộ đếm tự tạo ở nhiều component instance có thể trùng nhau. Với nhiều workspace, có thể dùng key bao gồm workspace/session/generation. **Request ID phía client không phải authorization token**; backend vẫn xác thực quyền với workspace.

## 6. Action contract: command và outcome

```ts
import {
  createActionGroup,
  props,
} from '@ngrx/store';

export const SearchActions = createActionGroup({
  source: 'Inventory Search',
  events: {
    'Search Requested': props<{
      query: SearchQuery;
      requestId: number;
    }>(),
    'Search Succeeded': props<{
      requestId: number;
      items: readonly InventoryItem[];
    }>(),
    'Search Failed': props<{
      requestId: number;
      kind: SearchFailureKind;
    }>(),
    'Search Cancelled': props<{
      requestId: number;
    }>(),
  },
});
```

| Action | Ai phát? | Chức năng |
| --- | --- | --- |
| `searchRequested` | UI/facade | Một ý định tìm kiếm mới |
| `searchSucceeded` | Effect | Server trả thành công với dữ liệu hợp lệ |
| `searchFailed` | Effect | Một request gặp lỗi xác định |
| `searchCancelled` | UI/facade hoặc owner | Hủy một request hiện hành có ID cụ thể |

Đừng dùng cùng một action `failed` cho mọi tình huống nếu UI cần phân biệt `unauthorized`, `network` và `invalid-response`. Nhưng cũng không cần ném nguyên `HttpErrorResponse` với headers/payload nhạy cảm vào Store chỉ để render thông báo.

## 7. Reducer: lỗi A không chặn yêu cầu B

```ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';

export const inventorySearchReducer = createReducer(
  initialSearchState,

  on(SearchActions.searchRequested, (
    _state,
    { query, requestId },
  ): SearchState => ({
    tag: 'loading',
    requestId,
    query: { ...query },
  })),

  on(SearchActions.searchSucceeded, (
    state,
    { requestId, items },
  ): SearchState => {
    if (state.tag !== 'loading' ||
        state.requestId !== requestId) {
      return state;
    }

    return {
      tag: 'ready',
      requestId,
      query: state.query,
      items: [...items],
    };
  }),

  on(SearchActions.searchFailed, (
    state,
    { requestId, kind },
  ): SearchState => {
    if (state.tag !== 'loading' ||
        state.requestId !== requestId) {
      return state;
    }

    return {
      tag: 'failure',
      requestId,
      query: state.query,
      kind,
    };
  }),

  on(SearchActions.searchCancelled, (
    state,
    { requestId },
  ): SearchState => {
    if (state.tag !== 'loading' ||
        state.requestId !== requestId) {
      return state;
    }

    return initialSearchState;
  }),
);

export const inventorySearchFeature = createFeature({
  name: 'inventorySearch',
  reducer: inventorySearchReducer,
});

export const selectInventorySearchState =
  inventorySearchFeature.selectInventorySearchState;
```

**Những invariant cần test:**

- `searchRequested(B)` đổi state từ failure A sang loading B; không cần Effect được tạo lại.
- Outcome A chỉ được chấp nhận nếu state còn `loading(A)` với đúng `requestId`.
- Một `searchFailed(A)` đến muộn khi B đang loading **không** ghi đè loading của B.
- `searchSucceeded(B, [])` là ready rỗng, khác lỗi.
- `searchCancelled(A)` sau khi đã sang B không được hủy B.
- Reducer không thực hiện HTTP, retry timer, logging hay dispatch action khác.

### 7.1. Reducer không chứng minh Effect sống

Một reducer test có thể cho kết quả đúng khi truyền action B trực tiếp, ngay cả nếu Effect thực tế đã chết sau lỗi A. Vì vậy phải kết hợp **reducer unit tests** với **Effect unit/integration tests** kiểm tra A error rồi B thực sự mở HTTP và phát outcome.

## 8. API boundary: tách HTTP khỏi logic Effect

### 8.1. Injection token cho async port

```ts
import { InjectionToken } from '@angular/core';
import type { Observable } from 'rxjs';

export interface InventoryGateway {
  search(query: SearchQuery): Observable<unknown>;
}

export const INVENTORY_GATEWAY =
  new InjectionToken<InventoryGateway>('INVENTORY_GATEWAY');
```

Cổng trả `Observable<unknown>` có chủ đích để Effect/mapper chịu trách nhiệm **kiểm tra runtime response**, thay vì coi generic TypeScript là validation. Một adapter thật vẫn có thể parse response schema trước khi đưa vào Effect nếu ứng dụng đã có kiến trúc như vậy; trong ví dụ này việc xác nhận nằm ở boundary mapper.

### 8.2. Adapter HTTP

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import type { Observable } from 'rxjs';

@Injectable()
export class HttpInventoryGateway implements InventoryGateway {
  private readonly http = inject(HttpClient);

  search(query: SearchQuery): Observable<unknown> {
    return this.http.get<unknown>(
      '/api/inventory/search',
      {
        params: {
          workspaceId: query.workspaceId,
          q: query.text,
        },
      },
    );
  }
}
```

**Hợp đồng backend giả định:** endpoint kiểm tra quyền của người dùng với workspace, trả danh sách đúng scope và một trong các HTTP status thích hợp. Việc frontend kiểm tra `workspaceId` **không thay thế authorization**.

### 8.3. Pure response validator

```ts
export function isInventoryItem(
  value: unknown,
): value is InventoryItem {
  if (typeof value !== 'object' || value === null) {
    return false;
  }

  const item = value as Partial<InventoryItem>;

  return typeof item.id === 'string' &&
    item.id.trim().length > 0 &&
    typeof item.name === 'string' &&
    item.name.trim().length > 0 &&
    typeof item.workspaceId === 'string' &&
    item.workspaceId.trim().length > 0 &&
    typeof item.available === 'boolean';
}

export function isInventoryItems(
  value: unknown,
): value is readonly InventoryItem[] {
  return Array.isArray(value) &&
    value.every(item => isInventoryItem(item));
}
```

Một array rỗng `[]` vẫn là response hợp lệ. Giá trị `null`, string, một object không có `id`, hoặc mảng chứa phần tử sai contract là invalid.

### 8.4. Map success hoặc invalid response thành action thuần

```ts
export function searchResponseAction(
  requestId: number,
  query: SearchQuery,
  response: unknown,
) {
  if (!isInventoryItems(response) ||
      response.some(item =>
        item.workspaceId !== query.workspaceId)) {
    return SearchActions.searchFailed({
      requestId,
      kind: 'invalid-response',
    });
  }

  return SearchActions.searchSucceeded({
    requestId,
    items: [...response],
  });
}
```

Việc loại cross-workspace payload ở client là **phòng vệ dữ liệu hiển thị**, không đủ để thay chính sách phân quyền backend. Trong production, log an toàn một mã lỗi schema/scope, nhưng không đưa toàn bộ payload nhạy cảm vào action hoặc log.

### 8.5. Phân loại lỗi HTTP

```ts
import { HttpErrorResponse } from '@angular/common/http';

export function classifySearchError(
  error: unknown,
): SearchFailureKind {
  if (error instanceof HttpErrorResponse &&
      (error.status === 401 || error.status === 403)) {
    return 'unauthorized';
  }

  return 'network';
}
```

Ở đây mọi error Observable khác 401/403 được quy về `network` để giữ ví dụ tập trung. Trong sản phẩm thực, phân loại thêm timeout, rate limit, 404 nghiệp vụ hoặc lỗi parse theo contract. `classifySearchError` là hàm thuần, unit test không cần Angular HTTP backend.

## 9. Effect hoàn chỉnh: giữ outer sống sau HTTP error

### 9.1. Class-based Effect với injection

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  defer,
  filter,
  map,
  of,
  switchMap,
  takeUntil,
} from 'rxjs';

@Injectable()
export class InventorySearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly gateway = inject(INVENTORY_GATEWAY);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(SearchActions.searchRequested),

    // Một search mới thay thế inner GET cũ.
    switchMap(({ query, requestId }) =>
      defer(() => this.gateway.search(query)).pipe(
        map(response =>
          searchResponseAction(requestId, query, response),
        ),

        // Catch BÊN TRONG inner để outer Actions còn sống.
        catchError(error => of(
          SearchActions.searchFailed({
            requestId,
            kind: classifySearchError(error),
          }),
        )),

        // Cancel đúng request. Cancel A muộn
        // không được hủy request B.
        takeUntil(this.actions$.pipe(
          ofType(SearchActions.searchCancelled),
          filter(action => action.requestId === requestId),
        )),
      ),
    ),
  ));
}
```

**Bốn điểm cần kiểm chứng:**

1. `switchMap` nhận A → subscribe request A; nhận B khi A còn pending → unsubscribe A và subscribe B.
2. `defer` trì hoãn việc gọi gateway tới lúc subscribe và chuyển cả lỗi `throw` đồng bộ thành inner error.
3. `catchError` nằm bên trong từng inner, map lỗi thành `searchFailed(requestId,kind)`, không làm Effect complete.
4. `takeUntil` nghe đúng `searchCancelled(requestId)`; cancel một request không biến thành failure action và không tự dừng outer stream.

### 9.2. Tại sao không thêm `retry` vô điều kiện?

`retry(3)` bên trong HTTP có thể hợp lý cho những lỗi tạm thời của **GET idempotent**, nhưng cũng có thể tạo lưu lượng dư, làm UI chờ lâu, hoặc gây kết quả không đúng nếu request đã lỗi vì 401/403. Với POST có side effect, retry không thể áp dụng máy móc vì server có thể đã commit.

Bài này **không tự retry**. Một người dùng/feature phát `searchRequested` mới sau failure là một intent mới, được test rõ ràng. Nếu cần retry tự động, xác định số lần, delay/backoff, loại lỗi được retry và cách cancel trước khi viết test.

### 9.3. Một response không hợp lệ vẫn giữ outer sống

`searchResponseAction` không `throw` với response sai; nó trả `searchFailed(kind:'invalid-response')`. Lỗi mạng đi theo `catchError`; response sai schema đi theo `map`. Cả hai tạo outcome được reducer hiểu mà không kết thúc Effect.

### 9.4. Lỗi bất ngờ trong code cần quan sát, không che giấu vô điều kiện

Mẫu `catchError` trên cũng có thể bắt một lỗi bị ném từ mapper. Trong sản phẩm thực tế, cần phân biệt lỗi hợp đồng của API với lỗi lập trình và ghi telemetry **không lộ thông tin nhạy cảm**. Không gọi mọi programmer error là `network` rồi bỏ qua nguyên nhân. Tuy vậy, một lỗi đơn lẻ của adapter không nên vô ý phá vỡ toàn bộ tính năng lắng nghe search.

## 10. Một timeline chuẩn cho test “A lỗi, B vẫn thành công”

Để test chính xác, dùng dữ kiện sau:

| Mốc logic | Hành động | Kỳ vọng |
| --- | --- | --- |
| T0 | Tạo Effect, subscribe một lần vào `search$` | Chưa có HTTP, chưa phát outcome |
| T1 | Phát `searchRequested(QUERY_A, 1)` | Gateway có request A pending |
| T2 | A phát error tương đương HTTP 503 | Effect phát `searchFailed(1,'network')` |
| T3 | Kiểm tra `subscription.closed` | `false`: Effect vẫn lắng nghe |
| T4 | Phát `searchRequested(QUERY_B, 2)` **trên cùng luồng** | Gateway có request B mới |
| T5 | B trả `[LENS_B]` thành công | Effect phát `searchSucceeded(2,[LENS_B])` |
| T6 | Phát `searchRequested(QUERY_A, 3)` | Một request C mới vẫn mở được |
| T7 | C trả `[]` | Effect phát `searchSucceeded(3,[])` |

Một test chỉ thực hiện T1–T2 sẽ không đủ. T3–T5 là phần quan trọng nhất; T6–T7 chứng minh recovery không phải một lần tình cờ.

### 10.1. Các loại lỗi trong timeline

- HTTP 503: transport error; A chuyển failure.
- HTTP 401/403: authorization error; có thể cần UX phiên đăng nhập, nhưng Effect không tự chết.
- Response `[]`: success không có kết quả, **không** phải failure.
- Response sai schema: invalid-response outcome, Effect vẫn nhận lệnh sau.
- Adapter `throw` đồng bộ: `defer` và inner `catchError` bảo vệ Effect.
- A bị `unsubscribe` khi B tới: đây là **cancel**, không được giả làm failure.

## 11. Unit test pure functions trước khi dựng NgRx runtime

Pure tests giúp xác định error/response mapping mà không cần TestBed, Store, Effects hoặc HTTP testing backend.

### 11.1. Response hợp lệ và rỗng

```ts
describe('searchResponseAction', () => {
  it('array hợp lệ phát success action', () => {
    expect(searchResponseAction(
      1,
      QUERY_A,
      [CAMERA_A],
    )).toEqual(
      SearchActions.searchSucceeded({
        requestId: 1,
        items: [CAMERA_A],
      }),
    );
  });

  it('mảng rỗng vẫn là search success', () => {
    expect(searchResponseAction(
      2,
      QUERY_B,
      [],
    )).toEqual(
      SearchActions.searchSucceeded({
        requestId: 2,
        items: [],
      }),
    );
  });
});
```

Nếu chuyển `[]` thành `searchFailed`, UI sẽ báo “mạng lỗi” khi tìm kiếm không ra bản ghi nào.

### 11.2. Payload sai cấu trúc

```ts
it('HTTP 200 với dữ liệu sai trả invalid-response', () => {
  expect(searchResponseAction(
    3,
    QUERY_A,
    { items: [CAMERA_A] },
  )).toEqual(
    SearchActions.searchFailed({
      requestId: 3,
      kind: 'invalid-response',
    }),
  );

  expect(searchResponseAction(
    3,
    QUERY_A,
    [{ id: 'NO-NAME' }],
  )).toEqual(
    SearchActions.searchFailed({
      requestId: 3,
      kind: 'invalid-response',
    }),
  );

  expect(searchResponseAction(
    3,
    QUERY_A,
    [null],
  )).toEqual(
    SearchActions.searchFailed({
      requestId: 3,
      kind: 'invalid-response',
    }),
  );
});
```

### 11.3. Scope mismatch

```ts
it('payload W2 không được accepted vào query W1', () => {
  const foreign: InventoryItem = {
    id: 'LIGHT-C',
    name: 'Đèn C',
    workspaceId: 'W2',
    available: true,
  };

  expect(searchResponseAction(
    1,
    QUERY_A,
    [foreign],
  )).toEqual(
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'invalid-response',
    }),
  );
});
```

Client từ chối một response trái scope là lớp phòng vệ, nhưng server vẫn phải authorize theo session. Không dùng validation client làm bằng chứng backend bảo mật.

### 11.4. HTTP classifier

```ts
import { HttpErrorResponse } from '@angular/common/http';

describe('classifySearchError', () => {
  it('phân biệt 401 và 403', () => {
    expect(classifySearchError(
      new HttpErrorResponse({
        status: 401,
        statusText: 'Unauthorized',
      }),
    )).toBe('unauthorized');

    expect(classifySearchError(
      new HttpErrorResponse({
        status: 403,
        statusText: 'Forbidden',
      }),
    )).toBe('unauthorized');
  });

  it('503 và lỗi không phải HTTP thuộc network', () => {
    expect(classifySearchError(
      new HttpErrorResponse({
        status: 503,
        statusText: 'Service Unavailable',
      }),
    )).toBe('network');

    expect(classifySearchError(
      new Error('connection reset'),
    )).toBe('network');
  });
});
```

Phân loại khác nhau không có nghĩa phải retry mọi lỗi: `unauthorized` có thể dẫn tới flow đăng nhập, còn `network` có thể cho nút thử lại.

## 12. Unit test reducer: state có thể phục hồi sau failure

### 12.1. Failure A, requested B, success B

```ts
describe('inventorySearchReducer', () => {
  it('cho B chạy sau khi A thất bại', () => {
    const loadingA = inventorySearchReducer(
      initialSearchState,
      SearchActions.searchRequested({
        query: QUERY_A,
        requestId: 1,
      }),
    );

    expect(loadingA.tag).toBe('loading');

    const failedA = inventorySearchReducer(
      loadingA,
      SearchActions.searchFailed({
        requestId: 1,
        kind: 'network',
      }),
    );

    expect(failedA.tag).toBe('failure');

    const loadingB = inventorySearchReducer(
      failedA,
      SearchActions.searchRequested({
        query: QUERY_B,
        requestId: 2,
      }),
    );

    expect(loadingB.tag).toBe('loading');

    const readyB = inventorySearchReducer(
      loadingB,
      SearchActions.searchSucceeded({
        requestId: 2,
        items: [LENS_B],
      }),
    );

    expect(readyB.tag).toBe('ready');
    if (readyB.tag === 'ready') {
      expect(readyB.requestId).toBe(2);
      expect(readyB.items).toEqual([LENS_B]);
      expect(readyB.query).toEqual(QUERY_B);
    }
  });
});
```

### 12.2. Lỗi A đến muộn không được ghi đè B

```ts
it('stale failure không thay loading B', () => {
  const loadingB: SearchState = {
    tag: 'loading',
    requestId: 2,
    query: QUERY_B,
  };

  const stale = inventorySearchReducer(
    loadingB,
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'network',
    }),
  );

  expect(stale).toBe(loadingB);
});
```

`toBe` cho biết reducer trả lại **chính object state hiện hành** với một outcome lỗi thời, không tạo một state mới làm selectors recompute vô nghĩa.

### 12.3. Success A cũng phải bị bỏ qua khi B active

```ts
it('stale success không ghi dữ liệu A vào B', () => {
  const loadingB: SearchState = {
    tag: 'loading',
    requestId: 2,
    query: QUERY_B,
  };

  const stale = inventorySearchReducer(
    loadingB,
    SearchActions.searchSucceeded({
      requestId: 1,
      items: [CAMERA_A],
    }),
  );

  expect(stale).toBe(loadingB);
});
```

### 12.4. Cancel chỉ có hiệu lực với request ID đang chờ

```ts
it('cancel A cũ không hủy loading B', () => {
  const loadingB: SearchState = {
    tag: 'loading',
    requestId: 2,
    query: QUERY_B,
  };

  expect(inventorySearchReducer(
    loadingB,
    SearchActions.searchCancelled({ requestId: 1 }),
  )).toBe(loadingB);

  expect(inventorySearchReducer(
    loadingB,
    SearchActions.searchCancelled({ requestId: 2 }),
  )).toEqual({ tag: 'idle' });
});
```

Các tests reducer ở mục 12 **không chứng minh Effect đang lắng nghe**. Chúng chỉ xác nhận reducer xử lý các action nếu action được phát. Mục kế tiếp sẽ test nguồn thực sự tạo outcome.

## 13. Effect unit test: MockActions và API spy

Đây là test nhanh nhất để bắt đúng lỗi “Effect chết sau request A thất bại”. Không đăng ký NgRx Store/reducer thật và không gọi HttpClient.

### 13.1. Khung TestBed cô lập một Effect

```ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import {
  Subject,
  of,
  throwError,
} from 'rxjs';

describe('InventorySearchEffects isolated', () => {
  let actions$: Subject<Action>;
  let gateway: jasmine.SpyObj<InventoryGateway>;
  let effects: InventorySearchEffects;

  beforeEach(() => {
    actions$ = new Subject<Action>();

    gateway = jasmine.createSpyObj<InventoryGateway>(
      'InventoryGateway',
      ['search'],
    );

    TestBed.configureTestingModule({
      providers: [
        InventorySearchEffects,
        provideMockActions(() => actions$),
        {
          provide: INVENTORY_GATEWAY,
          useValue: gateway,
        },
      ],
    });

    effects = TestBed.inject(InventorySearchEffects);
  });

  afterEach(() => {
    actions$.complete();
  });

  // Case 13.2–13.7 dùng setup này.
});
```

Test dùng một `Subject<Action>` là một **hot action source có thể chủ động phát**. Cùng một instance `effects` được sử dụng trong mỗi `it`; không có đăng ký Effects module để tự động dispatch outcome vào Store. Ta **subscribe trực tiếp** vào `effects.search$` và thu các action nó phát.

### 13.2. Test tối thiểu nhưng đủ mạnh: A lỗi rồi B thành công

```ts
it('sau HTTP A lỗi, cùng Effect vẫn nhận B', () => {
  const server503 = new HttpErrorResponse({
    status: 503,
    statusText: 'Service Unavailable',
  });

  gateway.search.and.returnValues(
    throwError(() => server503),
    of([LENS_B]),
  );

  const emitted: Action[] = [];
  const subscription = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  // A lỗi ngay trong inner Observable.
  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  expect(emitted).toEqual([
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'network',
    }),
  ]);

  // Đây là assertion quan trọng:
  // Effect stream vẫn là một active subscription.
  expect(subscription.closed).toBeFalse();

  // KHÔNG tạo mới effect/testbed hoặc subscribe lại.
  actions$.next(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  expect(gateway.search).toHaveBeenCalledTimes(2);
  expect(gateway.search).toHaveBeenCalledWith(QUERY_B);

  expect(emitted).toEqual([
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'network',
    }),
    SearchActions.searchSucceeded({
      requestId: 2,
      items: [LENS_B],
    }),
  ]);

  expect(subscription.closed).toBeFalse();
  subscription.unsubscribe();
});
```

**Kết luận đủ căn cứ:** cùng một subscription đã phát failure A và success B, còn open sau A. Nếu `catchError` bị đặt bên ngoài `switchMap` và thay toàn bộ luồng bằng `of(failure)`, test sẽ thấy `subscription.closed===true` hoặc không có lần gọi API thứ hai.

### 13.3. Hai lần lỗi liên tiếp rồi hồi phục

```ts
it('sau hai lỗi liên tiếp, lần thứ ba vẫn thành công', () => {
  gateway.search.and.returnValues(
    throwError(() => new Error('offline A')),
    throwError(() => new Error('offline B')),
    of([CAMERA_A]),
  );

  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  const commands = [
    SearchActions.searchRequested({
      query: QUERY_A,
      requestId: 1,
    }),
    SearchActions.searchRequested({
      query: QUERY_B,
      requestId: 2,
    }),
    SearchActions.searchRequested({
      query: QUERY_A,
      requestId: 3,
    }),
  ];

  for (const command of commands) {
    actions$.next(command);
  }

  expect(gateway.search).toHaveBeenCalledTimes(3);
  expect(emitted).toEqual([
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'network',
    }),
    SearchActions.searchFailed({
      requestId: 2,
      kind: 'network',
    }),
    SearchActions.searchSucceeded({
      requestId: 3,
      items: [CAMERA_A],
    }),
  ]);

  expect(sub.closed).toBeFalse();
  sub.unsubscribe();
});
```

Điểm cần nhìn là **số lần gateway được gọi và outcome lần ba**, không chỉ hai error actions đầu tiên.

### 13.4. Lỗi `throw` đồng bộ trong adapter vẫn được catch

```ts
it('defer bao bọc gateway throw đồng bộ', () => {
  let calls = 0;

  gateway.search.and.callFake(() => {
    calls++;

    if (calls === 1) {
      throw new Error('synchronous adapter failure');
    }

    return of([LENS_B]);
  });

  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  expect(emitted[0]).toEqual(
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'network',
    }),
  );
  expect(sub.closed).toBeFalse();

  actions$.next(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  expect(calls).toBe(2);
  expect(emitted[1]).toEqual(
    SearchActions.searchSucceeded({
      requestId: 2,
      items: [LENS_B],
    }),
  );

  sub.unsubscribe();
});
```

Test này có giá trị riêng vì `throw` xảy ra **trước khi gateway trả Observable**. `defer` bảo đảm nó đi vào inner error channel. Nếu xóa `defer` khỏi Effect, error từ method call có thể thoát projector và làm outer Effect kết thúc.

### 13.5. Response malformed rồi request mới vẫn chạy

```ts
it('response sai schema không làm chết Effect', () => {
  gateway.search.and.returnValues(
    of({ items: 'not-an-array' }),
    of([]),
  );

  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  actions$.next(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  expect(emitted).toEqual([
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'invalid-response',
    }),
    SearchActions.searchSucceeded({
      requestId: 2,
      items: [],
    }),
  ]);

  expect(sub.closed).toBeFalse();
  sub.unsubscribe();
});
```

HTTP 200 nhưng JSON sai schema là failure nghiệp vụ của boundary; GET B trả `[]` vẫn là success. Cả hai không dừng action listener.

### 13.6. HTTP 401/403 có outcome riêng

```ts
it('401 phát unauthorized, lần sau vẫn được lắng nghe', () => {
  gateway.search.and.returnValues(
    throwError(() => new HttpErrorResponse({
      status: 401,
      statusText: 'Unauthorized',
    })),
    of([LENS_B]),
  );

  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  actions$.next(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  expect(emitted).toEqual([
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'unauthorized',
    }),
    SearchActions.searchSucceeded({
      requestId: 2,
      items: [LENS_B],
    }),
  ]);

  sub.unsubscribe();
});
```

Đây là **unit test Effect**: nó không có nghĩa UI nên cho phép tìm tiếp với credential chưa hợp lệ. Một ứng dụng thật có thể phát action yêu cầu đăng nhập, hủy phiên hoặc chặn các requests cho đến khi quyền được khôi phục. Test chỉ khẳng định lỗi 401 không vô ý làm **subscription của Effect** chết.

### 13.7. Chỉ assert failure A sẽ tạo test dương tính giả

```ts
// Test yếu, không đạt mục tiêu của bài:
it('phát action lỗi khi GET lỗi', () => {
  gateway.search.and.returnValue(
    throwError(() => new Error('503')),
  );

  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  expect(emitted[0]?.type)
    .toBe(SearchActions.searchFailed.type);

  sub.unsubscribe();
});
```

Một Effect có `catchError` sai vị trí có thể pass test này. Luôn thêm **action B sau error** và kiểm tra gateway mở request B, outcome B xuất hiện trên **cùng subscription**.

## 14. Controlled fake: kiểm tra request thực sự còn chạy sau lỗi

`throwError(...)` và `of(...)` giúp test recovery nhanh, nhưng chúng phát/complete đồng bộ nên không tạo giai đoạn HTTP **pending** để kiểm tra `switchMap` và `searchCancelled`. Một fake lạnh (cold) cho từng request giúp test tự giữ request A, cho A phát lỗi, rồi mở B và tự quyết định khi nào B trả.

### 14.1. Request fake phân biệt complete, error và cancel

```ts
import type { Subscriber } from 'rxjs';

export type FakeRequestStatus =
  | 'pending'
  | 'completed'
  | 'failed'
  | 'cancelled';

export class FakeInventoryRequest {
  status: FakeRequestStatus = 'pending';

  constructor(
    readonly query: SearchQuery,
    private readonly subscriber: Subscriber<unknown>,
  ) {}

  respond(payload: unknown): boolean {
    if (this.status !== 'pending' ||
        this.subscriber.closed) {
      return false;
    }

    this.status = 'completed';
    this.subscriber.next(payload);
    this.subscriber.complete();
    return true;
  }

  fail(error: unknown): boolean {
    if (this.status !== 'pending' ||
        this.subscriber.closed) {
      return false;
    }

    this.status = 'failed';
    this.subscriber.error(error);
    return true;
  }

  onTeardown(): void {
    if (this.status === 'pending') {
      this.status = 'cancelled';
    }
  }
}
```

**Vì sao cần `status`?** Teardown xảy ra khi Observable complete, error **hoặc** unsubscribe. Nếu fake đánh dấu cancelled trong mọi teardown, một request đã success cũng bị coi là hủy, tạo kết luận sai. `status` được đổi trước `complete/error` và chỉ một request còn pending mới có thể chuyển thành cancelled.

### 14.2. Gateway fake tạo request tại thời điểm subscribe

```ts
import { Observable } from 'rxjs';

export class ControlledInventoryGateway
    implements InventoryGateway {
  readonly requests: FakeInventoryRequest[] = [];

  search(query: SearchQuery): Observable<unknown> {
    return new Observable(subscriber => {
      const request = new FakeInventoryRequest(
        { ...query },
        subscriber,
      );

      this.requests.push(request);
      return () => request.onTeardown();
    });
  }

  pending(text: string): FakeInventoryRequest {
    const matches = this.requests.filter(
      request =>
        request.query.text === text &&
        request.status === 'pending',
    );

    if (matches.length !== 1) {
      throw new Error(
        'Cần một request pending cho "' +
        text + '", thực tế=' + matches.length,
      );
    }

    return matches[0];
  }
}
```

Nếu method `gateway.search` chỉ được gọi để tạo một Observable nhưng Observable không được subscribe, fake sẽ **chưa ghi request**. Điều này gần với semantics của `HttpClient.get` hơn một spy luôn tăng count khi method được gọi.

### 14.3. TestBed dùng fake điều khiển

```ts
describe('InventorySearchEffects with controlled gateway', () => {
  let actions$: Subject<Action>;
  let gateway: ControlledInventoryGateway;
  let effects: InventorySearchEffects;

  beforeEach(() => {
    actions$ = new Subject<Action>();
    gateway = new ControlledInventoryGateway();

    TestBed.configureTestingModule({
      providers: [
        InventorySearchEffects,
        provideMockActions(() => actions$),
        {
          provide: INVENTORY_GATEWAY,
          useValue: gateway,
        },
      ],
    });

    effects = TestBed.inject(InventorySearchEffects);
  });

  afterEach(() => actions$.complete());

  // Các test 14.4–14.8 nằm trong describe này.
});
```

`Subject<Action>` này đại diện cho action stream; không có NgRx Store trong unit test. Các outcome được thu trực tiếp từ `effects.search$`.

### 14.4. A lỗi khi pending, B vẫn nhận outcome thành công

```ts
it('A pending rồi fail; B vẫn mở request và success', () => {
  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  const a = gateway.pending('camera');

  expect(a.status).toBe('pending');
  expect(gateway.requests.length).toBe(1);
  expect(emitted).toEqual([]);

  expect(a.fail(new Error('offline'))).toBeTrue();

  expect(a.status).toBe('failed');
  expect(emitted).toEqual([
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'network',
    }),
  ]);
  expect(sub.closed).toBeFalse();

  actions$.next(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  const b = gateway.pending('lens');

  expect(gateway.requests.length).toBe(2);
  expect(b.status).toBe('pending');

  expect(b.respond([LENS_B])).toBeTrue();

  expect(emitted).toEqual([
    SearchActions.searchFailed({
      requestId: 1,
      kind: 'network',
    }),
    SearchActions.searchSucceeded({
      requestId: 2,
      items: [LENS_B],
    }),
  ]);

  expect(sub.closed).toBeFalse();
  sub.unsubscribe();
});
```

Khác test `throwError/of`, ở đây có thể khẳng định A **từng pending** và B **chỉ bắt đầu** sau khi test chủ động phát failure cho A.

### 14.5. Một search mới hủy A pending, không phát failure

```ts
it('B thay A, không phát failed cho A chỉ vì cancel', () => {
  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  const a = gateway.pending('camera');

  actions$.next(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  const b = gateway.pending('lens');

  expect(a.status).toBe('cancelled');
  expect(b.status).toBe('pending');
  expect(a.fail(new Error('late 503'))).toBeFalse();
  expect(emitted).toEqual([]);

  b.respond([LENS_B]);

  expect(emitted).toEqual([
    SearchActions.searchSucceeded({
      requestId: 2,
      items: [LENS_B],
    }),
  ]);

  sub.unsubscribe();
});
```

Đây là phép kiểm tra **cancellation**, không phải **recovery sau error**. Nếu A bị hủy trước khi error, không cần tạo action báo lỗi mạng cho A. UI reducer sẽ chuyển sang loading B nhờ `searchRequested(B)`.

### 14.6. Cancel theo requestId, không hủy nhầm request mới

```ts
it('cancel A cũ không hủy B đang hoạt động', () => {
  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));
  const a = gateway.pending('camera');

  actions$.next(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));
  const b = gateway.pending('lens');

  expect(a.status).toBe('cancelled');

  actions$.next(SearchActions.searchCancelled({
    requestId: 1,
  }));

  expect(b.status).toBe('pending');

  b.respond([LENS_B]);

  expect(emitted).toEqual([
    SearchActions.searchSucceeded({
      requestId: 2,
      items: [LENS_B],
    }),
  ]);

  sub.unsubscribe();
});
```

Điều này bắt lỗi `takeUntil(ofType(searchCancelled))` không lọc request ID. Với multi-flow thực tế, correlation key nên bao gồm `flowId` và scope để không hủy request của widget khác.

### 14.7. Cancel hiện hành dừng inner, nhưng outer còn sống

```ts
it('cancel A không làm mất search B sau đó', () => {
  const emitted: Action[] = [];
  const sub = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));
  const a = gateway.pending('camera');

  actions$.next(SearchActions.searchCancelled({
    requestId: 1,
  }));

  expect(a.status).toBe('cancelled');
  expect(emitted).toEqual([]);
  expect(sub.closed).toBeFalse();

  actions$.next(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  gateway.pending('lens').respond([LENS_B]);

  expect(emitted).toEqual([
    SearchActions.searchSucceeded({
      requestId: 2,
      items: [LENS_B],
    }),
  ]);

  sub.unsubscribe();
});
```

`takeUntil` nằm trong **inner**; nó không phải một lệnh `takeUntil` áp lên toàn bộ `Actions` stream. Nếu đặt hủy ở ngoài pipeline, một lần cancel có thể dừng cả Effect và khiến B không được xử lý.

### 14.8. Consumer unsubscribe kết thúc subscription của Effect

```ts
it('unsubscribe Effect test hủy inner còn pending', () => {
  const sub = effects.search$.subscribe();

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  const a = gateway.pending('camera');

  expect(sub.closed).toBeFalse();
  sub.unsubscribe();

  expect(sub.closed).toBeTrue();
  expect(a.status).toBe('cancelled');
});
```

Test xác minh lifecycle của subscription đang test. Trong ứng dụng, NgRx Effects runner sở hữu subscription của Effects; khi feature injector hoặc runner được teardown đúng cách, những inner thuộc subscription đó sẽ bị hủy. Việc route/component destroy **không nhất thiết** đồng nghĩa root Effect bị hủy; phải hiểu provider scope và owner.

## 15. Marble test: thời gian ảo chứng minh A error, B vẫn phát

Khi cần mô tả **chính xác các frame**, dùng `TestScheduler.run`. Test này tiếp tục sử dụng **Effect thật** với fake actions và hai cold Observables; nó không chỉ kiểm tra một `switchMap` thuần ngoài NgRx.

### 15.1. Timeline giả định

```text
Outer actions$:
-a----b----|
 A@1 B@6 complete@11

Request A:
  --#          (lỗi sau 2 frame từ subscription@1)
  => failure@3

Request B:
  --x|         (success sau 2 frame từ subscription@6)
  => success@8, complete inner@9

Effect output:
---f----s--|
   f@3  s@8 complete@11
```

**Lưu ý:** failure A được phát ở frame 3 trước B@6. Outer Effect vẫn active khi B tới nên result B được phát ở frame 8.

### 15.2. TestScheduler với MockActions

```ts
import { TestScheduler } from 'rxjs/testing';
import type { Observable } from 'rxjs';

it('marble: Effect vẫn sống sau inner error', () => {
  let virtualActions$: Observable<Action>;

  const gateway = jasmine.createSpyObj<InventoryGateway>(
    'InventoryGateway',
    ['search'],
  );

  TestBed.configureTestingModule({
    providers: [
      InventorySearchEffects,
      provideMockActions(() => virtualActions$),
      {
        provide: INVENTORY_GATEWAY,
        useValue: gateway,
      },
    ],
  });

  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const first$ = cold(
      '--#',
      undefined,
      new Error('A failed'),
    );

    const second$ = cold('--x|', {
      x: [LENS_B],
    });

    gateway.search.and.returnValues(first$, second$);

    virtualActions$ = hot('-a----b----|', {
      a: SearchActions.searchRequested({
        query: QUERY_A,
        requestId: 1,
      }),
      b: SearchActions.searchRequested({
        query: QUERY_B,
        requestId: 2,
      }),
    });

    const effects = TestBed.inject(InventorySearchEffects);

    expectObservable(effects.search$).toBe(
      '---f----s--|',
      {
        f: SearchActions.searchFailed({
          requestId: 1,
          kind: 'network',
        }),
        s: SearchActions.searchSucceeded({
          requestId: 2,
          items: [LENS_B],
        }),
      },
    );

    expectSubscriptions(first$.subscriptions)
      .toBe('-^-!');

    expectSubscriptions(second$.subscriptions)
      .toBe('------^--!');
  });
});
```

Tại sao cần cả hai assertions?

- `expectObservable` chứng minh Effect phát failure A và success B đúng frame, sau đó chỉ complete vì **outer test Actions stream complete**.
- `expectSubscriptions` chứng minh A subscribe@1, kết thúc do error@3; B **thật sự subscribe@6** và complete@9.
- Nếu Effect đã chết khi A lỗi, B sẽ không được subscribe và không có success@8.

**Chú ý TestBed:** Đây là một case đứng riêng, không dùng `effects` đã inject trong suite unit test khác. `virtualActions$` được gán trước khi test inject Effect và subscribe; scheduler sở hữu các cold/hot emissions. Không cần `fakeAsync/tick` trong cùng test.

### 15.3. Khi command B đến trước lỗi dự kiến của A

Một timeline khác:

```text
A requested@1, HTTP A dự kiến error@7
B requested@3, HTTP B thành công@5

switchMap nhận B@3 -> unsubscribe A@3.
A không phát failure@7 vì A đã bị hủy.
```

Điều đó **không** mâu thuẫn với quy tắc Effect sống sau lỗi: ở kịch bản này A không thực sự error tới active subscription. Test A error rồi B mới là bài kiểm tra recovery; test B đến trước A error là bài kiểm tra cancellation.

### 15.4. Một marble test cho cancellation riêng

```ts
it('marble: B hủy A trước khi A error', () => {
  let virtualActions$: Observable<Action>;

  const gateway = jasmine.createSpyObj<InventoryGateway>(
    'InventoryGateway',
    ['search'],
  );

  TestBed.configureTestingModule({
    providers: [
      InventorySearchEffects,
      provideMockActions(() => virtualActions$),
      {
        provide: INVENTORY_GATEWAY,
        useValue: gateway,
      },
    ],
  });

  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const a$ = cold('------#', undefined, 'late error');
    const b$ = cold('--x|', { x: [LENS_B] });

    gateway.search.and.returnValues(a$, b$);

    virtualActions$ = hot('-a-b------|', {
      a: SearchActions.searchRequested({
        query: QUERY_A,
        requestId: 1,
      }),
      b: SearchActions.searchRequested({
        query: QUERY_B,
        requestId: 2,
      }),
    });

    const effect = TestBed.inject(InventorySearchEffects);

    // B requested@3 -> next@5, complete inner@6;
    // outer complete@10. Không có failed(A).
    expectObservable(effect.search$).toBe(
      '-----s----|',
      {
        s: SearchActions.searchSucceeded({
          requestId: 2,
          items: [LENS_B],
        }),
      },
    );

    expectSubscriptions(a$.subscriptions).toBe('-^-!');
    expectSubscriptions(b$.subscriptions).toBe('---^--!');
  });
});
```

Ở đây A dự kiến error@7 nhưng đã unsubscribe@3. Test sẽ fail nếu refactor `switchMap` thành `mergeMap` mà không bổ sung guard/cancellation policy phù hợp.

## 16. Khi flattening operator đổi, test recovery phải đổi theo contract

Dù ví dụ dùng `switchMap` vì tìm kiếm latest-only, kỹ thuật **catch error bên trong inner** áp dụng cho các flattening operators khác. Nhưng policy nhận command B khi A đang chạy khác nhau.

| Operator | B tới khi A pending | Sau khi A lỗi đã được inner catch và hoàn tất | Điều quan trọng cần test |
| --- | --- | --- | --- |
| `switchMap` | Hủy A, mở B ngay | B mới vẫn được nhận | Lỗi A trước B vs hủy A trước lỗi |
| `concatMap` | Queue B sau A | B được subscribe khi A inner complete | Failure A không phá queue B |
| `mergeMap` | Mở B song song A | B độc lập vẫn tiếp tục | Error A đã catch không hủy B |
| `exhaustMap` | B **bị bỏ** khi A active | Lệnh C **đến sau A kết thúc** mới được nhận | Không suy “B sau A lỗi sẽ chạy lại” |

### 16.1. Ngộ nhận với exhaustMap

`exhaustMap` có thể dùng cho submit chống double-click. Nếu command B đến **trong lúc** A pending, B bị bỏ dù A sau đó thất bại. Để kiểm tra Effect còn sống sau lỗi, cần phát command **C sau khi A error được catch**, không dùng B bị bỏ như bằng chứng Effect chết.

### 16.2. Ngộ nhận với concatMap

Khi A inner error được catch thành action failure rồi complete, B trong queue bắt đầu. Nếu A trả `NEVER` hoặc handler `catchError(() => NEVER)`, B sẽ bị chặn mãi. Unit test phải kiểm tra A thực sự complete sau failure outcome, không chỉ đã phát một error label.

### 16.3. Ngộ nhận với mergeMap

Khi một inner A error **không được catch**, kết quả tổng thể của `mergeMap` có thể error và unsubscribe các inner B/C đang chạy. Inner `catchError` biến lỗi của A thành data/action, để các task khác tiếp tục. Nếu các yêu cầu có quan hệ thứ tự, mergeMap dù recover đúng vẫn có thể sai về nghiệp vụ.

### 16.4. Một mô hình retry có điều kiện

```ts
// Sketch thuộc use case GET idempotent:
switchMap(({ query, requestId }) =>
  defer(() => gateway.search(query)).pipe(
    retry({
      count: 2,
      delay: () => timer(200),
    }),
    map(response =>
      searchResponseAction(requestId, query, response),
    ),
    catchError(error => of(
      SearchActions.searchFailed({
        requestId,
        kind: classifySearchError(error),
      }),
    )),
  ),
);
```

Đây là **biến thể minh họa**, không phải code production hoàn chỉnh: `retry` và `timer` cần được import, có giới hạn, hủy khi search mới, không retry 401/403 và nên có backoff/jitter nếu chính sách yêu cầu. Dù dùng retry, `catchError` vẫn nằm trong inner để outer không chết khi đã hết lần thử.

## 17. Tích hợp Store, Effects và HttpTestingController

Một isolated Effect test xác minh chính Effect có thể phát outcome sau A error và B success. Integration test thêm NgRx Store, reducer, Effects runner và Angular HTTP testing backend để chứng minh **cả đường action → HTTP → action → state**.

### 17.1. Fixture tích hợp

```ts
import { Signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  Store,
  provideStore,
  provideState,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

describe('Inventory search integrated', () => {
  let store: Store;
  let http: HttpTestingController;
  let state: Signal<SearchState>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideState(inventorySearchFeature),
        provideEffects(InventorySearchEffects),
        {
          provide: INVENTORY_GATEWAY,
          useClass: HttpInventoryGateway,
        },
      ],
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
    state = store.selectSignal(selectInventorySearchState);
  });

  afterEach(() => http.verify());

  function expectSearch(query: SearchQuery) {
    return http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/inventory/search' &&
      request.params.get('workspaceId') ===
        query.workspaceId &&
      request.params.get('q') === query.text,
    );
  }

  // Các cases 17.2–17.8 thuộc describe này.
});
```

`provideHttpClient()` đứng **trước** `provideHttpClientTesting()`. Test có HTTP testing backend giả thay thế transport; không cần gọi mạng thật. Khác `provideMockActions`, `provideEffects(InventorySearchEffects)` để Effects runner tự dispatch outcome actions vào Store. Không subscribe tay `effects.search$` thêm một lần trong cùng fixture này vì có thể gây **hai lần chạy side effects**.

### 17.2. HTTP 503 A rồi B vẫn gửi request và vào ready

```ts
it('A 503 rồi B thành công trong một Effects runtime', () => {
  store.dispatch(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  expect(state().tag).toBe('loading');

  const a = expectSearch(QUERY_A);
  a.flush(
    { message: 'Service Unavailable' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  const failed = state();
  expect(failed.tag).toBe('failure');

  if (failed.tag === 'failure') {
    expect(failed.requestId).toBe(1);
    expect(failed.kind).toBe('network');
  }

  // Không reset TestBed, không đăng ký lại Effect.
  store.dispatch(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  expect(state().tag).toBe('loading');

  // Nếu Effect đã chết thì không có HTTP request B.
  const b = expectSearch(QUERY_B);
  b.flush([LENS_B]);

  const ready = state();
  expect(ready.tag).toBe('ready');

  if (ready.tag === 'ready') {
    expect(ready.requestId).toBe(2);
    expect(ready.query).toEqual(QUERY_B);
    expect(ready.items).toEqual([LENS_B]);
  }
});
```

Đây là integration test trọng tâm: request B chỉ xuất hiện khi Effect vẫn hoạt động. Reducer tiếp nhận `searchSucceeded(2)` và thay failure A thành ready B.

### 17.3. Hai lỗi 503 liên tiếp không giết Effect

```ts
it('sau hai lỗi HTTP, yêu cầu thứ ba vẫn hoạt động', () => {
  store.dispatch(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  expectSearch(QUERY_A).flush(
    { message: 'temporary A' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  store.dispatch(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  expectSearch(QUERY_B).flush(
    { message: 'temporary B' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  expect(state().tag).toBe('failure');

  store.dispatch(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 3,
  }));

  expectSearch(QUERY_A).flush([CAMERA_A]);

  const third = state();
  expect(third.tag).toBe('ready');

  if (third.tag === 'ready') {
    expect(third.requestId).toBe(3);
    expect(third.items).toEqual([CAMERA_A]);
  }
});
```

Đây là ba **user commands riêng**, không phải tự động retry một HTTP request. Nếu sản phẩm muốn retry với delay/backoff, cần thêm chính sách và test tương ứng.

### 17.4. HTTP 200 sai schema rồi request mới vẫn success

```ts
it('payload sai không làm chết Effect', () => {
  store.dispatch(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  expectSearch(QUERY_A).flush({
    items: 'wrong-shape',
  });

  const invalid = state();
  expect(invalid.tag).toBe('failure');

  if (invalid.tag === 'failure') {
    expect(invalid.kind).toBe('invalid-response');
  }

  store.dispatch(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  expectSearch(QUERY_B).flush([]);

  const ready = state();
  expect(ready.tag).toBe('ready');

  if (ready.tag === 'ready') {
    expect(ready.items).toEqual([]);
    expect(ready.requestId).toBe(2);
  }
});
```

Một response `[]` là success hợp lệ; một object thay array là `invalid-response`. Không dùng `catchError(() => of([]))` để biến lỗi HTTP thành empty success.

### 17.5. HTTP 401 trở thành failure unauthorized

```ts
it('401 được phân loại, Effect không error ra ngoài', () => {
  store.dispatch(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  expectSearch(QUERY_A).flush(
    { message: 'Not authenticated' },
    { status: 401, statusText: 'Unauthorized' },
  );

  const failure = state();
  expect(failure.tag).toBe('failure');

  if (failure.tag === 'failure') {
    expect(failure.kind).toBe('unauthorized');
  }
});
```

Unit này không nói rằng người dùng đã lấy lại quyền. Ứng dụng production có thể mở flow đăng nhập, dừng command cho phiên cũ hoặc reset Store; đó là **policy session** cần test riêng.

### 17.6. Cancel GET A khi user phát search B

```ts
it('switchMap hủy A khi B đến; stale error A không ghi đè', () => {
  store.dispatch(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  const a = expectSearch(QUERY_A);

  store.dispatch(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  expect(a.cancelled).toBeTrue();

  const b = expectSearch(QUERY_B);
  b.flush([LENS_B]);

  const readyB = state();
  expect(readyB.tag).toBe('ready');

  store.dispatch(SearchActions.searchFailed({
    requestId: 1,
    kind: 'network',
  }));

  expect(state()).toBe(readyB);
});
```

Không gọi `a.flush(...)` sau khi `cancelled===true`. Angular testing backend có thể không cho flush một request đã hủy. Để kiểm tra **reducer guard**, test tiêm trực tiếp stale outcome A sau B.

Đây là test cancellation riêng: A chưa phát error trước khi B đến. Nó **khác** test phục hồi sau lỗi thật ở mục 17.2.

### 17.7. Cancel hiện hành không làm mất lệnh mới

```ts
it('cancel A không dừng Effect nhận B', () => {
  store.dispatch(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  const a = expectSearch(QUERY_A);

  store.dispatch(SearchActions.searchCancelled({
    requestId: 1,
  }));

  expect(a.cancelled).toBeTrue();
  expect(state().tag).toBe('idle');

  store.dispatch(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 2,
  }));

  expectSearch(QUERY_B).flush([LENS_B]);
  expect(state().tag).toBe('ready');
});
```

Nếu `takeUntil` đặt **ngoài** `switchMap`, một lần cancel có thể kết thúc toàn bộ Effect. Vì vậy test một lần cancel rồi B success cũng có giá trị như test error rồi B success.

### 17.8. Stale success không khởi động HTTP

```ts
it('stale success không tạo GET và không thay failure', () => {
  store.dispatch(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  expectSearch(QUERY_A).flush(
    { message: 'A failed' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  const old = state();

  store.dispatch(SearchActions.searchSucceeded({
    requestId: 1,
    items: [CAMERA_A],
  }));

  expect(state()).toBe(old);
  http.expectNone(req =>
    req.url === '/api/inventory/search',
  );
});
```

Outcome action chỉ cập nhật reducer khi state đang `loading(requestId)`; Effect chỉ nghe `searchRequested`. Trong một feature nhiều Effects, cần kiểm tra side effects nào được nối từ outcome ở ranh giới riêng.

## 18. Facade và Signal: đọc trạng thái sau khi lỗi được catch

### 18.1. Facade giữ ownership của command và ID

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Injectable({ providedIn: 'root' })
export class InventorySearchFacade {
  private readonly store = inject(Store);
  private nextId = 0;

  readonly state = this.store.selectSignal(
    selectInventorySearchState,
  );

  search(query: SearchQuery): void {
    this.store.dispatch(SearchActions.searchRequested({
      query: { ...query },
      requestId: ++this.nextId,
    }));
  }

  cancelCurrent(): void {
    const current = this.state();

    if (current.tag !== 'loading') return;

    this.store.dispatch(SearchActions.searchCancelled({
      requestId: current.requestId,
    }));
  }
}
```

Ví dụ giả định có **một facade root làm owner duy nhất** cấp request IDs cho Store slice. Nếu nhiều component/facade instances cùng thao tác một shared state nhưng tự có bộ đếm từ 0, IDs có thể trùng. Cần allocator scope đúng hoặc request key duy nhất. ID phía client không thay token authorization.

### 18.2. Component chỉ đọc state và dispatch intent

```ts
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-inventory-search',
  standalone: true,
  template: `
    @if (facade.state(); as state) {
      @switch (state.tag) {
        @case ('idle') {
          <p>Chưa tìm kiếm.</p>
        }
        @case ('loading') {
          <p role="status">
            Đang tìm: {{ state.query.text }}
          </p>
        }
        @case ('ready') {
          <p>Số kết quả: {{ state.items.length }}</p>
        }
        @case ('failure') {
          <p role="alert">
            Không tải được danh sách: {{ state.kind }}
          </p>
        }
      }
    }
  `,
})
export class InventorySearchComponent {
  readonly facade = inject(InventorySearchFacade);
}
```

`Store.selectSignal` cho phép Angular template đọc trạng thái đồng bộ. Component không gọi HTTP từ một `computed`, getter hoặc Angular `effect` dựa trên `state.tag==='loading'`: side effect đã thuộc NgRx Effect. Nếu cả component lẫn NgRx Effect mở request, test một lần dispatch có thể phát hiện **hai GET**.

### 18.3. UI test khác Effect recovery test

Một component test có thể cấp trực tiếp một state `failure` rồi `ready` cho fake facade, xác nhận role alert và số kết quả render. Nó không thể chứng minh gateway thực sự được gọi sau lỗi vì đã **bỏ qua Effect**. Test mỗi tầng theo responsibility:

- Isolated Effect → lỗi A, success B trên cùng subscription.
- Integration Store/HTTP → có request B thực và state mới.
- Component → template render failure và ready đúng.
- Backend → authorization, response schema và tính nhất quán dữ liệu thật.

## 19. Error action, loading và view model

Khi A lỗi, người dùng cần nhìn thấy trạng thái failure thay vì loading vô hạn. Một thiết kế phổ biến là union state đã có trong ví dụ.

### 19.1. Không cập nhật loading bằng finalize thiếu request key

```ts
// Anti-pattern: callback của request A có thể kết thúc
// loading B nếu dùng cùng một writable boolean toàn cục.
finalize(() => loading.set(false));
```

Nếu A bị `switchMap` hủy khi B đến, `finalize` của A chạy ngay. Nếu B vừa đặt `loading=true` nhưng A finalize đặt false, UI có thể tắt spinner của request B.

Với ví dụ này, reducer quản lý `loading(requestId,query)` qua action requested/succeeded/failed/cancelled. Một outcome A chỉ có hiệu lực với state còn `loading(A)`. Test stale failure và cancel nhằm bảo đảm spinner của B không bị A tác động.

### 19.2. Empty success và failed phải có thông báo khác nhau

| State | Hiển thị phù hợp |
| --- | --- |
| `loading` | “Đang tìm…” |
| `ready, items=[]` | “Không có thiết bị phù hợp” |
| `ready, items=[...]` | Danh sách kết quả |
| `failure kind=network` | “Không tải được. Thử lại” |
| `failure kind=unauthorized` | Hướng dẫn đăng nhập/quyền truy cập |
| `failure kind=invalid-response` | Lỗi dữ liệu/hỗ trợ, không coi danh sách rỗng |

Một test chỉ assert `items.length===0` sau HTTP 503 có thể khiến UI hiển thị “không có thiết bị” sai nguyên nhân. State union bảo toàn ý nghĩa lỗi, thuận tiện cho test.

### 19.3. Retain-stale-data là một policy khác

Có ứng dụng muốn giữ kết quả A trong lúc tải B, kèm nhãn `stale/loading`. Đây không phải behavior của state union trong bài, vì `loading` không chứa `items`. Nếu cần, mở rộng một state `refreshing` hoặc metadata `lastSuccessfulQuery`, rồi test không hiển thị dữ liệu A **như kết quả đã xác nhận của B**. Không âm thầm giữ object A với label B.

## 20. Ma trận kiểm thử: chọn đúng cấp và bằng chứng

Không cần dựng toàn bộ Angular/NgRx runtime cho mọi điều kiện. Một bộ test tốt tách những câu hỏi nhỏ và dùng đúng cấp:

| Cần chứng minh | Cấp test nhanh và rõ nhất | Không đủ nếu chỉ test |
| --- | --- | --- |
| Response `null`/sai schema được map thành failure | Pure mapper unit | UI end-to-end |
| HTTP 401/403 phân loại riêng | Pure classifier unit | Một GET success |
| Failure A không khóa transition B | Reducer unit | HTTP controller |
| Effect còn sống sau error Observable | MockActions + gateway spy/fake | Chỉ một failure action |
| Effect bắt được gateway `throw` đồng bộ | MockActions + spy throw | Chỉ fake `throwError` |
| Lỗi A rồi B mở request mới thật | Store + Effects + HTTP TestBed | Chỉ reducer unit |
| HTTP URL/params đúng | `HttpTestingController` | Fake port không có URL |
| A bị hủy khi B tới | Controlled fake + HTTP `cancelled` | Chỉ kết quả UI là B |
| Stale outcome không ghi đè state | Reducer unit/integration manual action | Chỉ `switchMap` marble |
| Effect chịu hai, ba lỗi liên tiếp | Một Effect subscription qua nhiều commands | Tạo lại Effect mỗi lần |
| Timeline subscription/error/success chính xác | `TestScheduler.run` | Sleep/timer thật |
| User thấy failure và có thể retry | Component/facade test + tích hợp Store | Chỉ pure mapper |
| Backend bảo vệ dữ liệu workspace | Backend authorization contract | Frontend test scope |
| Không tạo trùng POST khi retry | Backend idempotency contract | Chỉ `exhaustMap` hoặc `switchMap` |

### 20.1. Khi cần MockStore?

Effect trong ví dụ **không đọc Store**: nó chỉ nhận query/requestId từ action. Vì vậy isolated Effect test không cần `provideMockStore`, giúp setup nhỏ và tránh tạo các selector mock vô nghĩa.

Nếu một Effect khác phụ thuộc `concatLatestFrom(() => this.store.select(selectWorkspace))`, có thể dùng `provideMockStore` và `overrideSelector` để kiểm tra giá trị Store tại lúc action tới. Trong tình huống đó, cần nhớ:

- Action được dispatch không chứng minh reducer đã chấp nhận nó.
- Không mở HTTP sau outcome cũ chỉ vì Effect thấy action đó.
- Một guard `filter(valid)` **trước `switchMap`** có thể làm event mới không đi qua switchMap nên **không hủy** request cũ.
- Khi cần latest-only, để sự kiện mới đi tới `switchMap` rồi quyết định trả `EMPTY` hoặc mở HTTP trong inner để cancellation đúng.
- Lỗi HTTP vẫn phải được catch ở request-specific inner, không trộn với logic chọn state.

NgRx MockStore là công cụ cho các Effect thật sự có dependency vào Store, không phải một yêu cầu bắt buộc cho mọi bài test Effects.

### 20.2. Kiểm chứng action outputs không đồng nghĩa đăng ký Effect runner

Ở unit test, `effects.search$.subscribe(...)` thu trực tiếp action output. Nó không tự làm cho reducer chạy nếu không có Effects runner. Ở integration test, `provideEffects(InventorySearchEffects)` làm runner subscribe và dispatch output; **không** subscribe tay thêm một lần.

Nếu một test vô tình có hai subscribers trên cùng Effect Observable có side effects, một command có thể tạo **hai HTTP requests**. Đây là lỗi cấu hình test, không phải NgRx luôn nhân đôi request.

### 20.3. Tránh nhầm “test pass sau error” với “error handler đã cứu Effect”

Một bộ test chỉ dựa vào NgRx runner có thể gặp cơ chế resubscription mặc định khi Effect gặp uncaught error. Nó đôi khi vẫn nhận command sau và khiến test tưởng pipeline đã catch đúng, dù event trong khoảng gián đoạn có thể mất hoặc retry không có domain action hợp lý.

**Bằng chứng ưu tiên:** test trực tiếp `effects.search$` ở mục 13–15 và assert `sub.closed===false` sau A error, rồi B success **trên chính subscription đó**. Sau đó dùng HTTP integration test để xác minh wiring Store/runner. Hai lớp bổ sung nhau.

## 21. Các anti-pattern thường gặp khi test Effects sau lỗi

### 21.1. Bảng lỗi và cách sửa

| Anti-pattern | Vì sao nguy hiểm | Test/cách sửa |
| --- | --- | --- |
| `catchError` nằm ngoài `switchMap` rồi `of(failure)` | Cả Effect stream complete sau A | B trên cùng subscription phải thành công |
| Không `catchError` | Error nổi lên Effect runner | Catch trong inner, phát domain failure |
| Chỉ test action `searchFailed(A)` | Effect chết vẫn có thể pass | Phát B, assert second HTTP/success |
| Tạo lại TestBed/Effect trước command B | Không chứng minh cùng Effect còn hoạt động | Một fixture, một subscription A→B |
| Chỉ assert `sub.closed===false` | Có thể stream sống nhưng không gọi API B | Assert số calls và B outcome |
| Chỉ assert API B được gọi | Có thể B không phát outcome hoặc reducer từ chối | Assert success action và ready state |
| `catchError(() => EMPTY)` không có failure outcome | Effect sống nhưng UI có thể kẹt loading | Phát action failure hoặc policy completion rõ |
| `catchError(() => of([]))` | Lỗi mạng biến thành success rỗng | Error action khác ready([]) |
| Gateway `throw` đồng bộ trước khi trả Observable | Lỗi có thể thoát projector | `defer` + test sync throw |
| Chỉ test `throwError` | Không bao phủ lỗi synchronous method call | Spy `and.callFake` throw |
| Bắt mọi lỗi và bỏ qua nguyên nhân | Che bug lập trình/authorization | Phân loại an toàn, telemetry phù hợp |
| Retry toàn bộ `Actions` stream | Re-subscribe hot source không replay commands | Retry request-specific inner có policy |
| Unbounded retry | Spam network/kẹt UI | Giới hạn và kiểm thử timeout/backoff |
| Retry 401/403 y như 503 | Có thể tiếp tục dùng credential sai | Policy auth/refresh riêng |
| `filter` invalid command trước `switchMap` | Invalid B không hủy A pending | Cho B đi qua switchMap rồi trả `EMPTY` |
| `takeUntil` cancel đặt ngoài flattened stream | Cancel A làm chết cả Effect | Cancel chỉ inner và test B sau cancel |
| Dùng `exhaustMap` rồi test B tới lúc A pending | B đúng ra bị bỏ; kết luận sai “Effect chết” | Phát C **sau khi A lỗi/complete** |
| Dùng `concatMap` với inner `NEVER` | B xếp hàng mãi | Test inner completion/error outcome |
| Dùng `mergeMap` cho latest-only mà không guard | A lỗi/success muộn ghi đè B | Chọn operator hoặc reducer request ID |
| Không kiểm tra `HttpTestingController.verify` | Request dư/còn chờ bị bỏ sót | Verify ở teardown |
| Flush request đã `cancelled` | Không mô phỏng đúng lifecycle test backend | Kiểm tra cancelled và inject stale action riêng |
| Chỉ đọc `items.length===0` sau 503 | Nhầm error với empty success | Test union state tag/kind |
| Không guard `requestId` ở reducer | Outcome A cũ ghi state của B | Reducer unit stale error/success |
| Cấp request IDs trùng từ nhiều components | Reducer correlation không đáng tin | Một ID allocator đúng scope |
| Unit test HTTP giả làm backend authorization | Không có kiểm chứng server | Server contract/integration tests |
| Nghĩ unsubscribe POST hoàn tác giao dịch | Backend có thể đã commit | Idempotency + reconcile |
| Dùng `setTimeout` để chờ các HTTP tests | Flaky và chậm | Fake response/`flush`/virtual scheduler |

### 21.2. Vì sao `catchError(() => EMPTY)` vẫn có thể sai dù Effect sống?

```ts
// Outer còn sống, nhưng không có searchFailed action:
switchMap(({ query }) =>
  api.search(query).pipe(
    catchError(() => EMPTY),
  ),
);
```

Người dùng có thể vẫn nhìn thấy `loading` vì reducer chưa nhận outcome kết thúc request. Khi kiểm thử “sống sau lỗi”, cần kiểm tra **cả** subscription tiếp tục lắng nghe lẫn **state machine không bị kẹt**.

Trong một ứng dụng event log không cần UI loading, việc bỏ qua lỗi có thể là policy hợp lệ. Nhưng với search có loading/error hiển thị, đây là thiếu sót.

### 21.3. Vì sao `catchError(() => of([]))` còn nguy hiểm hơn?

```ts
// Sai nếu [] được hiểu là API thành công không có kết quả.
api.search(query).pipe(
  catchError(() => of([])),
  map(items => SearchActions.searchSucceeded({
    requestId,
    items,
  })),
);
```

Cả 503 và “tìm hợp lệ nhưng không có thiết bị” thành cùng một outcome. UI và telemetry không phân biệt sự cố dịch vụ với dữ liệu trống. Test cần có **hai case độc lập**: HTTP A lỗi ⇒ `searchFailed`, HTTP B trả `[]` ⇒ `searchSucceeded(items:[])`.

### 21.4. Không mặc định mọi lỗi Effect đều cần phục hồi cùng cách

Một lỗi API do network tạm thời khác lỗi invariant lập trình, action ngoài contract hoặc lỗi cấu hình provider. Với programmer error, việc luôn bắt rồi tiếp tục có thể che lỗi nghiêm trọng. Hãy có telemetry và thông báo phù hợp; không dùng Effect error handler mặc định như cơ chế business retry. Bài tập trung vào **lỗi request dự kiến** và khả năng không làm gián đoạn việc xử lý command tương lai.

## 22. Bài thực hành: kiểm tra Effect sống qua ba lần lỗi và một lần hủy

Dùng fixtures `QUERY_A`/`QUERY_B`, `CAMERA_A`/`LENS_B` của mục 5, actions/reducer/Effect của mục 6–9 và một fixture mới cho mỗi test.

### 22.1. Dữ liệu thực hành

- Workspace `W1`, query A = `camera`, query B = `lens`.
- CAM-A: `id='CAM-A'`, `workspaceId='W1'`, `available=true`.
- LENS-B: `id='LENS-B'`, `workspaceId='W1'`, `available=false`.
- Mỗi action có `requestId` rõ từ 101 trở đi.
- HTTP status thử nghiệm: **503** cho network, **401** cho unauthorized; status **200** nhưng JSON sai schema cho invalid-response.
- Request GET của ví dụ được phép cancel khi user tìm kiếm mới; không có POST mutation trong kịch bản.

### 22.2. Timeline bài tập chính

| Mốc | Hành động | Kỳ vọng Effect và Store |
| --- | --- | --- |
| T0 | Tạo một Effect/Store runtime | `idle`, chưa HTTP |
| T1 | `searchRequested(QUERY_A,101)` | `loading(101)`, GET A pending |
| T2 | A trả HTTP 503 | `searchFailed(101,'network')`, state failure 101 |
| T3 | `searchRequested(QUERY_B,102)` | **Cùng Effect** mở GET B, state loading 102 |
| T4 | B trả HTTP 503 | `searchFailed(102,'network')`, state failure 102 |
| T5 | `searchRequested(QUERY_A,103)` | Effect mở GET thứ ba |
| T6 | C trả `[CAMERA_A]` | `searchSucceeded(103)`, state ready 103 |
| T7 | `searchRequested(QUERY_B,104)` | GET D pending, state loading 104 |
| T8 | Trước khi D trả, `searchRequested(QUERY_A,105)` | D cancelled, GET E pending, state loading 105 |
| T9 | Tiêm thủ công `searchFailed(104,'network')` | State vẫn loading 105 |
| T10 | E trả `[]` | `searchSucceeded(105,[])`, state ready rỗng |
| T11 | `searchRequested(QUERY_A,106)` | GET F pending |
| T12 | `searchCancelled(106)` | F cancelled, state idle; Effect vẫn nghe |
| T13 | `searchRequested(QUERY_B,107)` | GET G pending |
| T14 | G trả JSON object sai schema | `searchFailed(107,'invalid-response')` |
| T15 | `searchRequested(QUERY_B,108)` | GET H pending |
| T16 | H trả `[LENS_B]` | `ready(108,[LENS_B])` |

**Các mốc chỉ là logic stages, không phải thời gian thật.** Cần tách “A trả lỗi rồi B mở” khỏi “D bị hủy bởi E” khi kiểm thử: cái thứ nhất chứng minh **recovery**, cái thứ hai chứng minh **cancellation**. Không `flush` D sau khi D cancelled; T9 tiêm một action cũ để kiểm tra reducer guard.

### 22.3. Nhiệm vụ

1. Vẽ sơ đồ action → Effect → gateway → outcome → reducer → Signal.
2. Viết `searchResponseAction`: array hợp lệ và `[]` tạo success; JSON sai tạo `invalid-response`.
3. Viết `classifySearchError` để phân biệt 503 với 401/403.
4. Viết reducer bảo vệ `requestId` và cho phép request mới từ failure state.
5. Cố tình tạo broken Effect có `catchError` bên ngoài `switchMap`; viết một test chứng minh nó mất lệnh B.
6. Sửa Effect bằng inner `catchError` và thêm `defer` để test synchronous `throw`.
7. Dùng `provideMockActions` và API spy xác minh T1–T6 **trên cùng effect subscription**, không reset fixture.
8. Dùng `ControlledInventoryGateway` tạo pending requests và test T7–T10.
9. Dùng `HttpTestingController` test URL/params, 503 và B success; xác nhận mỗi action dự kiến có request.
10. Dùng reducer test xác minh action stale ở T9 no-op và giữ state object hiện hành.
11. Test T11–T12: cancel pending GET mà không phát failure, và Effect vẫn nhận T13.
12. Test T14–T16: response malformed không giết Effect; request sau vẫn ready.
13. Viết marble test với T1–T6 thu nhỏ: A error ở frame 3, B success ở frame 8.
14. Nếu đổi `switchMap` thành `exhaustMap`, giải thích tại sao một B đến **trong lúc A pending** phải bị bỏ và làm thế nào test recovery đúng.
15. Nêu giới hạn: vì sao những tests này không chứng minh backend authorization hoặc rollback POST?

### 22.4. Một bài giải mẫu theo isolated Effect

```ts
it('A lỗi và B success với cùng Effect', () => {
  gateway.search.and.returnValues(
    throwError(() => new HttpErrorResponse({
      status: 503,
      statusText: 'Service Unavailable',
    })),
    of([LENS_B]),
  );

  const results: Action[] = [];
  const subscription = effects.search$.subscribe(action =>
    results.push(action),
  );

  actions$.next(SearchActions.searchRequested({
    query: QUERY_A,
    requestId: 101,
  }));

  expect(results).toEqual([
    SearchActions.searchFailed({
      requestId: 101,
      kind: 'network',
    }),
  ]);

  expect(subscription.closed).toBeFalse();

  actions$.next(SearchActions.searchRequested({
    query: QUERY_B,
    requestId: 102,
  }));

  expect(gateway.search).toHaveBeenCalledTimes(2);

  expect(results).toEqual([
    SearchActions.searchFailed({
      requestId: 101,
      kind: 'network',
    }),
    SearchActions.searchSucceeded({
      requestId: 102,
      items: [LENS_B],
    }),
  ]);

  subscription.unsubscribe();
});
```

Bài giải dùng setup `provideMockActions` của mục 13. Một test chỉ có `results[0]` sẽ không đủ làm đáp án vì Effect chết sau A vẫn có thể phát đúng failure đầu tiên.

### 22.5. Đáp án đối chiếu theo mốc

- **T0:** Chưa dispatch thì Effect chưa mở GET; state idle.
- **T1:** Reducer vào loading 101, Effect mở GET A.
- **T2:** HTTP 503 được inner catch chuyển thành failure action 101; Effect không complete.
- **T3:** Cùng Effect nhận command B, mở GET B mới; reducer loading 102.
- **T4:** Lỗi thứ hai thành failure 102; outer vẫn active.
- **T5–T6:** Lần thứ ba thành success 103 và state ready; chứng minh recovery qua nhiều failures.
- **T7–T8:** `switchMap` hủy GET D khi E đến; `TestRequest.cancelled===true` hoặc fake `status='cancelled'`.
- **T9:** Reducer kiểm tra request ID, không chấp nhận failure 104 khi đang loading 105.
- **T10:** `[]` là ready rỗng của request 105, không phải error.
- **T11–T12:** Cancel F chỉ kết thúc inner có requestId 106; state idle và outer Effect sống.
- **T13:** GET G vẫn mở được sau cancel.
- **T14:** Payload object sai schema tạo invalid-response, không chấm dứt outer.
- **T15–T16:** GET H vẫn mở được và ready 108.
- **Với exhaustMap:** lệnh đến trong thời gian A pending bị bỏ; muốn test Effect tiếp tục sau A error thì phát một lệnh **sau khi A đã phát failure và inner complete**.

### 22.6. Vì sao bài giải cần nhiều mức kiểm thử?

- Pure mapper test bảo đảm phân biệt `[]` và malformed JSON.
- Reducer test bảo đảm stale outcomes không ghi đè.
- Isolated Effect test chứng minh subscription **không chết** sau error.
- Controlled fake test chứng minh cancellation và pending requests.
- HttpTestingController test chứng minh request B được mở ở đúng URL, reducer nhận outcome.
- Backend test, nếu được thực hiện riêng, mới chứng minh service thật phân quyền và thực thi hợp đồng dữ liệu.

Không cố biến một mega-test thành bằng chứng thay thế mọi tầng.

## 23. Checklist review Effects sau lỗi yêu cầu

- [ ] Đã xác định đây là lỗi **một inner request**, không phải lỗi kết thúc toàn feature.
- [ ] `catchError` nằm trong higher-order inner và trả failure outcome có `requestId`.
- [ ] Outer Effect vẫn lắng nghe action sau HTTP 503.
- [ ] Test phát B sau error A **trên cùng Effect instance/subscription**.
- [ ] Test assert gateway B được gọi, không chỉ kiểm tra failure A.
- [ ] Test assert success B được phát và Store chuyển ready B.
- [ ] Có test hai lỗi liên tiếp rồi lần thứ ba success nếu workflow cần chịu lỗi lặp.
- [ ] Adapter `throw` đồng bộ cũng được xử lý đúng qua `defer` hoặc hợp đồng nguồn phù hợp.
- [ ] HTTP 200 payload sai schema không được coi là success.
- [ ] Success `items=[]` khác failure.
- [ ] Error classifier có policy 401/403 khác lỗi transport khi cần.
- [ ] Không dùng `catchError(() => EMPTY)` khiến UI kẹt loading nếu cần failure action.
- [ ] Không dùng `catchError(() => of([]))` để che lỗi mạng thành rỗng.
- [ ] Không dựa riêng vào NgRx Effects error handler mặc định để làm business retry.
- [ ] Có cancellation test riêng, không nhầm cancel với error.
- [ ] `takeUntil` hủy đúng inner/request ID, không kết thúc cả Effect.
- [ ] Reducer guard requestId cho cả success và failure outcomes.
- [ ] Bộ cấp request IDs có phạm vi nhất quán với Store slice.
- [ ] Không dùng `exhaustMap` rồi kết luận B bị drop là Effect chết.
- [ ] Với `concatMap`, inner failure phải được xử lý để queue có cơ hội tiếp tục khi policy cho phép.
- [ ] Với `mergeMap`, lỗi một inner không vô ý hủy các request độc lập khác.
- [ ] Với latest-only GET, `switchMap` có test A pending bị hủy bởi B.
- [ ] Có isolated MockActions test để thấy subscription A→B không bị runner resubscribe che giấu.
- [ ] Có HTTP integration test với `provideHttpClient` trước `provideHttpClientTesting`.
- [ ] `HttpTestingController.verify()` được gọi; các request pending có chủ đích được xử lý.
- [ ] Không flush request đã cancelled để giả vờ server reply muộn.
- [ ] Không dùng timer thật cho điều kiện có thể điều khiển bằng fake/scheduler.
- [ ] Template/Signals chỉ đọc Store state; không mở thêm HTTP ngoài Effect.
- [ ] Retry GET có policy giới hạn, không retry 401/403 vô điều kiện.
- [ ] Với POST mutation, backend idempotency/reconciliation được xác định; unsubscribe không phải rollback.
- [ ] Lỗi/response logging không đưa dữ liệu nhạy cảm vào Store hoặc telemetry không kiểm soát.
- [ ] Tests độc lập, không phụ thuộc thứ tự TestBed hoặc action của ca trước.

## 24. Tóm tắt

| Điều muốn bảo đảm | Kiểu test nên có | Kết quả đúng |
| --- | --- | --- |
| Lỗi A được chuyển thành action | MockActions hoặc HTTP integration | `searchFailed(A)` |
| Effect vẫn xử lý B sau A lỗi | **Một Effect subscription**, phát A error rồi B | `searchSucceeded(B)` |
| Hai lỗi không làm Effect chết | A fail, B fail, C success | Có cả ba outcomes |
| Gateway method throw đồng bộ | API spy throw lần đầu rồi trả Observable | A failure, B success |
| JSON sai rồi GET mới thành công | Mapper unit + Effect/HTTP integration | invalid-response rồi ready |
| A bị hủy khi B tới trước khi A error | Controlled fake hoặc HTTP cancelled | A cancelled; B xử lý |
| Failure A cũ không làm hỏng B | Reducer stale-action test | State B không đổi |
| Timing error → request mới | `TestScheduler.run` | Correct frames và subscriptions |
| UI hết loading khi A lỗi | Reducer/Signal/component test | Failure state có ý nghĩa |
| GET B đúng URL/params | `HttpTestingController` | Request B thực sự tồn tại |
| Lỗi không được che thành danh sách rỗng | Pure mapping/error tests | Failed khác ready([]) |

**Ghi nhớ:** Để xác nhận một NgRx Effect **tiếp tục hoạt động sau lỗi yêu cầu**, không dừng ở việc thấy action thất bại. Phải phát **yêu cầu tiếp theo trên cùng Effect subscription**, chứng minh HTTP/API được mở lại và outcome mới được phát, rồi xác minh reducer/Signal nhận đúng state. Đặt `catchError` **bên trong request-specific Observable**, dùng `defer` nếu adapter có thể throw đồng bộ, kiểm tra request IDs và phân biệt error với cancellation. Kết hợp MockActions tests, controlled fake, `TestScheduler` và `HttpTestingController` theo đúng ranh giới để phát hiện cả lỗi **Effect chết**, lỗi **request dư**, và lỗi **state bị dữ liệu cũ ghi đè**.




