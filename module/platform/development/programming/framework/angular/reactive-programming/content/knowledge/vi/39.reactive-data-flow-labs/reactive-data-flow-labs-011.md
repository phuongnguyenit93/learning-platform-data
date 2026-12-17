# Viết test toàn bộ chuỗi chuyển trạng thái khi lỗi, thử lại và đăng xuất

Một ứng dụng Angular hiển thị danh sách đơn hàng của người đang đăng nhập. Người dùng mở trang và bấm **Tải đơn hàng**; HTTP GET trả lỗi 503 nên giao diện hiển thị thông báo. Họ bấm **Thử lại**, GET mới thành công và danh sách xuất hiện. Sau đó họ bấm **Đăng xuất**: thông tin phiên, đơn hàng và lỗi trước đó phải biến mất. Nếu người dùng đăng xuất **trong khi request còn chờ**, request phía client phải được hủy, và một kết quả cũ đến muộn không được làm danh sách xuất hiện lại.

Đây là bài **thực hành tổng hợp**, không chỉ kiểm một reducer hay một Effect. Chúng ta sẽ kiểm **toàn bộ chuỗi chuyển trạng thái trên client**:

**Session established → dispatch → reducer loading → NgRx Effect → HttpClient → HTTP success/error → outcome action → reducer → Store selector/Signal → Angular OnPush template → logout/reset.**

Bài thuộc chương **Thực hành tổng hợp** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng đến tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Trong lab này, **Store + Effects + HTTP client + component** chạy thật ở TestBed; chỉ **HTTP transport** được giả lập. Không cần backend, timeout thật hay tài khoản thật.

> **Phạm vi an toàn:** hành động `sessionEstablished` trong test đại diện **một kết quả xác thực đã hoàn tất từ hệ thống auth**; lab không giả định rằng dispatch action đó có thể đăng nhập thật. `logoutRequested` reset local state và hủy GET; việc revoke cookie/token/refresh session trên server cần auth integration/contract tests riêng. Không lưu access token trong Store/NgRx DevTools hoặc gửi user ID trong query string để tự xác thực.

## 1. Kết quả mong đợi

Kết thúc bài, người học có thể:

1. Vẽ và giải thích chính xác đường đi của một action từ Store, reducer, Effects, HTTP tới state và DOM.
2. Viết **integration tests với Store và Effects thật**, không thay cả Store bằng MockStore khi cần kiểm reducer.
3. Kiểm **loading trước khi flush HTTP**, rồi kiểm ready/error sau response.
4. Phân biệt lỗi 503, lỗi kết nối, kết quả rỗng, lần gọi lại hợp lệ và lỗi khiến outer Effect ngừng hoạt động.
5. Test **lỗi → Retry cùng endpoint → Success** với `requestId` mới, không lọc mất command retry.
6. Test **đăng xuất khi đang lỗi hoặc đang chờ HTTP**, xác nhận reset state và `TestRequest.cancelled`.
7. Test một **stale outcome** đến sau logout/new login không còn quyền cập nhật Store.
8. Dùng `selectSignal` và component OnPush để xác nhận cả state lẫn nội dung người dùng nhìn thấy.
9. Tách **test chức năng**, **test concurrency/cancellation**, **test owner teardown**, và **backend auth tests**.
10. Dựng test suite có tên, fixture, dữ liệu và cleanup rõ ràng, không phụ thuộc request thật hoặc `sleep`.

## 2. Tình huống lab và giả định dữ liệu

Giả sử API đọc danh sách đơn hàng của **tài khoản hiện đã xác thực trên server**:

```http
GET /api/me/orders
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

[
  { "id": "ORD-101", "total": 125000, "status": "confirmed" },
  { "id": "ORD-102", "total": 45000, "status": "pending" }
]
```

Các response được dùng trong test:

| Tình huống | Response giả | UI/state mong đợi |
|---|---|---|
| Chưa có phiên | Chưa gọi HTTP | `anonymous`, không có đơn hàng |
| Phiên U1/E1 đã được xác nhận | Không tự GET | `idle`, có thể bấm Tải |
| Bấm Tải r1 | GET đang pending | `loading`, requestId r1 |
| HTTP 503 | Body `{code:'UNAVAILABLE'}` | `error`, thông báo an toàn |
| Retry r2, cùng URL | HTTP 200 với 2 orders | `ready`, đúng hai đơn |
| HTTP 200 với `[]` | Mảng rỗng hợp lệ | `ready`, không phải error |
| Logout ở trạng thái error/ready | Không cần response | `anonymous`, xóa orders/error/session |
| Logout khi GET pending | Request bị cancel | `anonymous` và không còn pending |
| Old success sau logout | Outcome mang E1/r1 | Bỏ qua, không hồi sinh data |
| U1 login lại với E2 | Epoch mới dù userId giống | Old outcome E1 không ghi đè E2 |

**Giả định:** Mỗi phiên có `epoch` (mã thế hệ client session) khác nhau ngay cả khi cùng `userId` đăng nhập lại. `epoch` là **correlation ID không phải bí mật**, không phải token xác thực. Mỗi lần tải có `requestId` mới; trong test dùng `r1`, `r2` cố định cho dễ đọc. Dữ liệu tiền là số nguyên VND **phục vụ hiển thị**, không phải số tiền thanh toán được client tự quyết định.

### 2.1. Vì sao chọn một endpoint giống nhau ở mọi phiên?

Endpoint `/api/me/orders` dựa vào **auth context ở server**, không tin tham số `userId` do client gửi để quyết định quyền đọc. Hai phiên có thể cùng gọi một URL nhưng trả dữ liệu khác; do đó lỗi stale/session leakage không thể được giải quyết chỉ bằng cách so URL. Client vẫn phải reset snapshot và guard outcome, còn backend phải kiểm quyền thật.

### 2.2. Các dữ kiện độc lập trong test

Chúng ta dùng các fixtures:

```ts
export const ORDERS_A = [
  { id: 'ORD-101', total: 125_000, status: 'confirmed' },
  { id: 'ORD-102', total: 45_000, status: 'pending' }
] as const;

export const ORDERS_B = [
  { id: 'ORD-201', total: 99_000, status: 'confirmed' }
] as const;

export const SESSION_E1 = { userId: 'user-1', epoch: 'E1' };
export const SESSION_E2 = { userId: 'user-1', epoch: 'E2' };
```

Mỗi `it(...)` phải bắt đầu với TestBed/Store mới, không cộng dồn response hay state của test trước. Tên `ORDERS_A`/`ORDERS_B` là dữ liệu giả, không gán với khách hàng thật.

## 3. Tiêu chí nghiệm thu dưới dạng state machine

Một integration test tốt **không chỉ assert danh sách cuối**. Nó phải chứng minh từng transition và invariant.

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Idle: SessionEstablished
    Idle --> Loading: LoadRequested
    Loading --> Ready: LoadSucceeded hiện hành
    Loading --> Error: LoadFailed hiện hành
    Error --> Loading: Retry / LoadRequested mới
    Ready --> Loading: Refresh / LoadRequested mới
    Loading --> Anonymous: LogoutRequested
    Error --> Anonymous: LogoutRequested
    Ready --> Anonymous: LogoutRequested
    Idle --> Anonymous: LogoutRequested
    Ready --> Ready: Stale outcome bị bỏ
    Anonymous --> Anonymous: Stale outcome bị bỏ
```

**Các bất biến cần test:**

1. Không có session → `phase='anonymous'`, `orders=[]`, `pendingRequestId=null` và không được phát GET.
2. `SessionEstablished` xóa snapshot của phiên trước và chuyển sang `idle`; nó **không** tự tải đơn.
3. `LoadRequested` chỉ hợp lệ nếu `epoch` khớp session hiện tại; reducer chuyển sang loading **trước** response.
4. Chỉ `Succeeded`/`Failed` có **cùng epoch và requestId đang pending** được commit.
5. Lỗi không trở thành dữ liệu `[]` thành công; `200 []` không trở thành error.
6. Retry cùng URL phải tạo **operation mới** dù payload không đổi.
7. Logout reset state **ngay trong reducer** và làm Effect unsubscribe request còn chờ.
8. Hành động/response của phiên E1 không được ghi lên E2, kể cả cùng `userId` và `requestId` được tái sử dụng.
9. `catchError` nằm ở inner để lỗi một GET không khiến Effect ngừng nhận lệnh.
10. HTTP `cancelled===true` là bằng chứng client unsubscribe, **không chứng minh server rollback**.

### 3.1. Thứ tự quan sát bắt buộc

```text
Arrange:  cấu hình Store + Effects + HttpTestingController
Act:      dispatch SessionEstablished(U1, E1)
Assert:   idle, no GET
Act:      dispatch LoadRequested(E1, r1)
Assert:   loading, GET pending
Act:      flush HTTP 503
Assert:   error, safe message
Act:      dispatch LoadRequested(E1, r2)
Assert:   loading, GET pending (mới)
Act:      flush HTTP 200
Assert:   ready, orders canonical
Act:      dispatch LogoutRequested
Assert:   anonymous, orders=[], session=null
Act:      dispatch late Succeeded(E1, r2)
Assert:   vẫn anonymous
```

**Ngoài chuỗi chính**, viết test logout **trước khi GET được flush**, để chứng minh cancellation. Nếu chỉ logout sau khi HTTP hoàn tất, `req.cancelled` không thể là bằng chứng teardown.

## 4. Sơ đồ luồng đầy đủ và quyền sở hữu

```mermaid
flowchart TD
  A["Test / UI event"] --> B["Store.dispatch"]
  B --> C["Orders reducer: state transition"]
  B --> D["NgRx Actions stream"]
  D --> E["OrdersEffects"]
  E --> F["OrdersApi: HttpClient GET"]
  F --> G["HttpTestingController giả HTTP"]
  G -->|flush 200 / 503| F
  F --> E
  E --> H["Succeeded / Failed action"]
  H --> B
  C --> I["Orders selector / Store.selectSignal"]
  I --> J["OnPush template"]
  K["LogoutRequested"] --> B
  K --> L["Effect takeUntil -> unsubscribe pending GET"]
```

| Thành phần | Quyền ghi/việc làm | Không nên làm |
|---|---|---|
| Auth coordinator | Phát `sessionEstablished` sau xác thực; `logoutRequested` khi bắt đầu logout local | Cho client action thay thế backend auth |
| Orders reducer | **Writer duy nhất** của client orders snapshot/session correlation/phase | Gọi HTTP, random, clock |
| OrdersEffects | Quan sát action và gọi API; phát outcome | Tự mutate Store state |
| OrdersApi | Đọc `/api/me/orders` | Giữ writable copy thứ hai, tự cấp quyền |
| HttpTestingController | Giả transport và điều khiển response | Được coi là backend auth test |
| Selector/Signal | Read-only projection | Bật thêm subscription không cần thiết |
| OnPush component | Dispatch intent, render read model | Gọi GET song song với Effect hoặc “tuyên bố success” |
| Test | Điều khiển action/HTTP, assert state/DOM/cancel | Dùng sleep thật, dựa vào test trước |

Một điểm quan trọng của NgRx: **Actions mà Effects nghe được phát sau khi reducer đã xử lý action tương ứng**. Vì vậy Effect có thể kiểm session/pending request trong Store khi nhận `ordersLoadRequested`. Đây là lý do ví dụ Effect phần 9 dùng `withLatestFrom` để chặn action sai phiên trước khi gửi HTTP.

## 5. Các tầng test và phạm vi kết luận

| Tầng | Công cụ | Chứng minh |
|---|---|---|
| Pure reducer test | Gọi reducer với actions | Transition/invariant và stale guard |
| Effect unit test | Mock Actions/API | Mapping, cancellation, error behavior |
| **Store + Effects integration** | `provideStore`/`provideState`/`provideEffects` | Action thật qua reducer và Effect |
| **HTTP integration** | `provideHttpClientTesting` | Method/URL/số GET, flush/cancel |
| **Component integration** | Fixture, `selectSignal`, DOM | Loading/error/ready/logout hiển thị đúng |
| Auth/backend contract | API/backend thực hoặc contract fixture | Quyền truy cập, revoke/expiry/cookies, idempotency |
| Browser E2E | App/route/backend theo môi trường | Hành vi đa trang, navigation, storage |

Bài này làm ba tầng **Store + Effects + HTTP + một số DOM tests**, kèm pure reducer test để cô lập lỗi. Nó **không** tự chứng minh server đã xóa refresh token hoặc rằng user không còn quyền truy cập. Backend phải kiểm độc lập.

## 6. Tổ chức code cho lab

Các đoạn phía sau dùng tên file **theo vai trò**, người học có thể tạo chúng trong dự án Angular standalone riêng:

```text
src/app/orders-lab/
  orders.model.ts
  orders.actions.ts
  orders.feature.ts
  orders.api.ts
  orders.effects.ts
  request-ids.service.ts
  orders-lab.component.ts

  orders.feature.spec.ts
  orders.integration.spec.ts
  orders-lab.component.spec.ts
```

Tài liệu này không chỉnh sửa/đòi mở thêm project files. Đây là hướng dẫn **để người học dựng lab**, không phải một kiểm chứng rằng tất cả mã đã được build trong một workspace cụ thể.

**Giả định kỹ thuật:** Angular standalone + NgRx Store/Effects tương thích phiên bản hiện đại, RxJS và test runner hỗ trợ các matcher kiểu Jasmine (`toBeTrue`, `toHaveBeenCalledOnceWith`). Nếu dự án dùng Jest/Vitest, thay cú pháp matcher tương đương; giữ nguyên semantics. Kiểm phiên bản thư viện của dự án trước khi copy đoạn mã.

## 7. Model: phân biệt anonymous, idle, loading, ready và error

```ts
// orders.model.ts
export interface Order {
  readonly id: string;
  readonly total: number;
  readonly status: 'pending' | 'confirmed';
}

export interface SessionSnapshot {
  readonly userId: string;
  readonly epoch: string; // Non-secret session generation/correlation
}

export type OrdersPhase =
  | 'anonymous'
  | 'idle'
  | 'loading'
  | 'ready'
  | 'error';

export interface OrdersState {
  readonly session: SessionSnapshot | null;
  readonly phase: OrdersPhase;
  readonly orders: readonly Order[];
  readonly pendingRequestId: string | null;
  readonly errorMessage: string | null;
}

export const initialOrdersState: OrdersState = {
  session: null,
  phase: 'anonymous',
  orders: [],
  pendingRequestId: null,
  errorMessage: null
};
```

### 7.1. Tại sao có `session.epoch` dù đã có `userId`?

`userId` có thể giữ nguyên khi người dùng logout rồi login lại. Result từ phiên **E1** không còn quyền cập nhật snapshot của **E2**. `epoch` mô tả **thế hệ client session**, tách hai lần đăng nhập của cùng một người. Nếu người dùng chuyển tenant/role trong một phiên, scope model cũng phải bao gồm tenant/generation thích hợp.

### 7.2. Vì sao `errorMessage` nằm trong state?

Để giao diện render được lỗi như **dữ liệu có nghĩa**, thay vì Effect ném exception rồi kết thúc stream. Không đưa raw `HttpErrorResponse`/request body vào action log; normalize lỗi thành thông báo an toàn.

### 7.3. Một vài trạng thái không hợp lệ cần tránh

```text
anonymous + session!=null                   -> sai
loading   + pendingRequestId==null         -> sai
ready     + errorMessage!=null             -> sai
error     + orders phiên cũ vẫn hiển thị    -> sai theo policy lab
logout    + HTTP result mới ghi lại orders -> sai
```

Có thể mô hình các trường bằng **discriminated union** để compiler chặn thêm illegal states. Lab dùng interface phẳng để tập trung vào integration tests; các assertions vẫn bảo vệ những invariant trên.

## 8. Actions: intent, success/failure và logout

```ts
// orders.actions.ts
import { createAction, props } from '@ngrx/store';
import { Order } from './orders.model';

export const sessionEstablished = createAction(
  '[Auth] Session Established',
  props<{ userId: string; epoch: string }>()
);

export const logoutRequested = createAction(
  '[Auth] Logout Requested'
);

export const ordersLoadRequested = createAction(
  '[Orders Page] Load Requested',
  props<{ epoch: string; requestId: string }>()
);

export const ordersLoadSucceeded = createAction(
  '[Orders API] Load Succeeded',
  props<{
    epoch: string;
    requestId: string;
    orders: readonly Order[];
  }>()
);

export const ordersLoadFailed = createAction(
  '[Orders API] Load Failed',
  props<{
    epoch: string;
    requestId: string;
    message: string;
  }>()
);
```

**Action semantics:**

- `sessionEstablished` đại diện callback từ auth workflow đã xác nhận thành công; lab không dùng nó để cấp quyền thật.
- `ordersLoadRequested` là **ý định tải**, không phải dữ liệu mới.
- `ordersLoadSucceeded` chứa response đã được nhận và mapper chuẩn hóa.
- `ordersLoadFailed` chứa một message an toàn; outer Effect vẫn cần hoạt động.
- `logoutRequested` là tín hiệu **ngắt quyền hiển thị dữ liệu cũ** ngay ở client, không chờ request khác hoàn tất.

Không cần action riêng tên `retry` trong bài này: Retry là **một `ordersLoadRequested` mới với requestId mới**. Điều này giúp test chứng minh action cùng loại vẫn được xử lý sau error, không phụ thuộc query khác.

## 9. Reducer: một writer cho state và guard theo phiên

```ts
// orders.feature.ts
import {
  createFeature, createReducer, createSelector, on
} from '@ngrx/store';
import {
  OrdersState, initialOrdersState
} from './orders.model';
import {
  sessionEstablished, logoutRequested,
  ordersLoadRequested, ordersLoadSucceeded,
  ordersLoadFailed
} from './orders.actions';

function canCommit(
  state: OrdersState,
  epoch: string,
  requestId: string
): boolean {
  return state.phase === 'loading' &&
    state.session?.epoch === epoch &&
    state.pendingRequestId === requestId;
}

export const ordersFeature = createFeature({
  name: 'orders',
  reducer: createReducer(
    initialOrdersState,

    on(sessionEstablished, (
      _state, { userId, epoch }
    ): OrdersState => ({
      ...initialOrdersState,
      session: { userId, epoch },
      phase: 'idle'
    })),

    on(logoutRequested, (): OrdersState => ({
      ...initialOrdersState
    })),

    on(ordersLoadRequested, (
      state, { epoch, requestId }
    ): OrdersState => {
      // Sau logout, action mang epoch cũ là no-op.
      if (state.session?.epoch !== epoch || !requestId) {
        return state;
      }

      return {
        ...state,
        phase: 'loading',
        orders: [],
        pendingRequestId: requestId,
        errorMessage: null
      };
    }),

    on(ordersLoadSucceeded, (
      state, { epoch, requestId, orders }
    ): OrdersState =>
      canCommit(state, epoch, requestId)
        ? {
            ...state,
            phase: 'ready',
            orders: [...orders],
            pendingRequestId: null,
            errorMessage: null
          }
        : state
    ),

    on(ordersLoadFailed, (
      state, { epoch, requestId, message }
    ): OrdersState =>
      canCommit(state, epoch, requestId)
        ? {
            ...state,
            phase: 'error',
            orders: [],
            pendingRequestId: null,
            errorMessage: message
          }
        : state
    )
  )
});

// Derived read model, không là nguồn ghi thứ hai.
export const selectOrderCount = createSelector(
  ordersFeature.selectOrders,
  orders => orders.length
);
```

### 9.1. Vì sao `sessionEstablished` luôn reset orders?

Một user có thể logout và login lại với cùng `userId`; phiên mới có `epoch` khác nên snapshot phiên cũ không tự được giữ. Ngay cả khi UX muốn cache, cache phải được tách theo session key, kiểm freshness/permission và invalidate rõ ràng. Lab cố ý **reset toàn bộ** để việc kiểm dữ liệu không lọt qua phiên dễ quan sát.

### 9.2. Vì sao `ordersLoadRequested` kiểm epoch?

Khi đã logout, code khác vẫn có thể dispatch nhầm `ordersLoadRequested({epoch:'E1'})`. Reducer **không đổi state**. Nếu Effect cũng kiểm state hợp lệ trước I/O, request sai phiên **không được gửi**. Chỉ guard reducer mà Effect vẫn gọi API sẽ tạo công việc thừa và có thể chạm tới server khi client đã mất session.

### 9.3. Vì sao reducer trả chính `state` khi outcome cũ đến?

NgRx selectors và Signals thường dựa vào identity/memoization. `return state` bảo toàn cùng reference cho no-op, đồng thời nói rõ rằng action cũ **không có quyền commit**. Không tạo `{...state}` vô ích khiến derived state phải xem xét lại.

### 9.4. Vì sao không dùng `orders=[]` để biểu diễn lỗi?

`orders=[]` sau HTTP 200 là kết quả hợp lệ, khác với 503. `phase='ready'` + `orders=[]` khác `phase='error'` + `errorMessage`. Trộn hai trường hợp sẽ khiến nút Retry và thông báo lỗi không hoạt động đúng.

### 9.5. Giới hạn của guard client

`epoch`/`requestId` là **lớp bảo vệ read model**, không cấp quyền truy cập. Một actor không tin cậy có thể dispatch action trên client của họ; backend vẫn phải xác thực cookie/token, resource ownership và permissions. Đừng đưa `userId` vào query để “chọn tài khoản” rồi dựa vào client guard làm access control.

## 10. API boundary: dùng `HttpClient` thật, giả backend trong test

```ts
// orders.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Order } from './orders.model';

@Injectable({ providedIn: 'root' })
export class OrdersApi {
  private readonly http = inject(HttpClient);

  listMine(): Observable<readonly Order[]> {
    return this.http.get<readonly Order[]>('/api/me/orders');
  }
}

export function safeOrderError(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) {
    return 'Không thể tải đơn hàng.';
  }

  if (error.status === 0) {
    return 'Không thể kết nối mạng.';
  }
  if (error.status === 401) {
    return 'Phiên đăng nhập không còn hợp lệ.';
  }
  if (error.status >= 500) {
    return 'Dịch vụ đơn hàng tạm thời gián đoạn.';
  }

  return 'Không thể tải đơn hàng.';
}
```

**`HttpClient.get` là một cold Observable:** mỗi subscription thường tạo một GET. `OrdersEffects` sẽ là owner subscription; component không subscribe GET thêm lần nữa. `HttpTestingController` trong TestBed thay transport để test chủ động phát HTTP 200, 503, network error và quan sát cancel.

### 10.1. Không đưa credentials vào state để “tiện test”

Lab không cài auth interceptor, cookie hoặc token thật. Trong app, interceptor/auth infrastructure xử lý credentials theo policy. NgRx actions/DevTools có thể bị log, nên không dispatch access token, refresh token, raw error body hay dữ liệu cá nhân chỉ để thực hiện bài test.

### 10.2. HTTP 401 và auth coordinator

`safeOrderError` đưa 401 thành error message; lab không tự logout ngay khi 401. Production có thể cần auth refresh, chuyển tới login, hoặc revoke local session theo policy. Kiểm 401 client UI và server auth separately, tránh viết một Effect vô tình gây vòng logout/login/refresh.

### 10.3. Chuẩn hóa response tại adapter trong ứng dụng thật

Ví dụ dùng type annotation `get<readonly Order[]>`, vốn **không validate JSON runtime**. Nếu API không đáng tin hoặc có versioning, cần validate DTO ở boundary. Thay đổi shape server cần contract tests, không chỉ TypeScript types.

## 11. Effect: nhận intent, kiểm phiên, hủy GET và tiếp tục sau lỗi

```ts
// orders.effects.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, defer, filter, map,
  of, switchMap, takeUntil, withLatestFrom
} from 'rxjs';
import {
  sessionEstablished, logoutRequested,
  ordersLoadRequested, ordersLoadSucceeded,
  ordersLoadFailed
} from './orders.actions';
import { ordersFeature } from './orders.feature';
import { OrdersApi, safeOrderError } from './orders.api';

@Injectable()
export class OrdersEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(OrdersApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ordersLoadRequested),
      withLatestFrom(
        this.store.select(ordersFeature.selectOrdersState)
      ),
      // Chặn lệnh sai phiên TRƯỚC khi gọi API.
      filter(([command, state]) =>
        state.phase === 'loading' &&
        state.session?.epoch === command.epoch &&
        state.pendingRequestId === command.requestId
      ),
      switchMap(([command]) =>
        defer(() => this.api.listMine()).pipe(
          map(orders => ordersLoadSucceeded({
            epoch: command.epoch,
            requestId: command.requestId,
            orders
          })),
          // Catch nằm TRONG inner để outer Actions tiếp tục.
          catchError((error: unknown) =>
            of(ordersLoadFailed({
              epoch: command.epoch,
              requestId: command.requestId,
              message: safeOrderError(error)
            }))
          ),
          // Logout hoặc phiên mới hủy GET đang pending.
          takeUntil(this.actions$.pipe(
            ofType(logoutRequested, sessionEstablished)
          ))
        )
      )
    )
  );
}
```

### 11.1. Hai tầng bảo vệ không thay thế nhau

**Effect filter:** nếu `ordersLoadRequested` tới khi signed-out hoặc epoch không khớp state, không tạo HTTP. **Reducer guard:** nếu một `ordersLoadSucceeded`/`Failed` vẫn được dispatch từ source khác sau logout/relogin, Store không chấp nhận.

**`switchMap`:** một GET mới trong **cùng panel latest-wins** sẽ unsubscribe GET cũ. **`takeUntil`:** Logout/SessionEstablished hủy inner request dù không có một LoadRequested mới. Mỗi cơ chế xử lý một rủi ro khác nhau.

### 11.2. Vì sao dùng `withLatestFrom` với Store?

NgRx Effects nghe Actions **sau khi reducers đã xử lý action**. Khi `ordersLoadRequested(E1,r1)` tới Effect, reducer đã đặt `phase='loading'` và `pendingRequestId='r1'` nếu session E1 hợp lệ. `withLatestFrom` đọc state hiện hành để quyết định có gọi API không. Đây là **read guard**, không phải một writer.

Với effects phức tạp, dự án có thể dùng `concatLatestFrom` (nếu thư viện/cấu hình NgRx hỗ trợ) để lấy state lười; test vẫn phải giữ cùng hợp đồng: action không hợp lệ không gọi API.

### 11.3. Sai lầm: đặt `catchError` ở outer

```ts
// Anti-pattern: catch ở outer có thể hoàn tất cả Effect.
this.actions$.pipe(
  ofType(ordersLoadRequested),
  switchMap(() => this.api.listMine()),
  catchError(() => of(/* failure action */))
);
```

Sau lỗi đầu tiên, outer pipeline có thể complete, khiến lần Retry sau **không còn GET**. Trong code đúng, `catchError` nằm trong `defer(...).pipe(...)` của mỗi request, outer stream vẫn sống.

### 11.4. Sai lầm: đặt `takeUntil(logout)` ở outer

```ts
// Anti-pattern: logout có thể giết luôn Effect cho login mới.
this.actions$.pipe(
  takeUntil(this.actions$.pipe(ofType(logoutRequested))),
  ofType(ordersLoadRequested),
  ...
);
```

Nếu muốn session E2 có thể tải sau khi E1 logout, chỉ hủy **inner I/O**, không complete toàn bộ stream Commands. Test “logout → sessionEstablished(E2) → load success” sẽ bắt bug này.

### 11.5. `defer` bảo vệ cả trường hợp adapter throw đồng bộ

Nếu `OrdersApi.listMine()` throw trước khi trả Observable, `defer` chuyển exception sang error channel của inner để `catchError` tạo Failed action. API adapter nên có contract nhất quán trả Observable; `defer` là một lớp an toàn thêm, không thay việc kiểm thử adapter.

## 12. Request IDs và component OnPush đọc một read model

Component không tự giữ writable `orders` hay `error`. Nó đọc NgRx selector dưới dạng Signal; nút Retry phát **một LoadRequested mới**.

### 12.1. Nguồn request ID

```ts
// request-ids.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestIds {
  private sequence = 0;

  next(): string {
    this.sequence += 1;
    return 'orders-' + this.sequence;
  }
}
```

Counter là ví dụ client correlation. **Session epoch vẫn cần unique theo lần authenticated session**, không được suy từ counter này. Hệ thống nhiều tabs hoặc requests sống qua reload cần scope rộng hơn và tránh tái sử dụng ID trong những tình huống có late outcomes.

### 12.2. Component + template hoàn chỉnh

```ts
// orders-lab.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  ordersLoadRequested, logoutRequested
} from './orders.actions';
import { ordersFeature } from './orders.feature';
import { RequestIds } from './request-ids.service';

@Component({
  selector: 'app-orders-lab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm().session) {
      <button
        type="button"
        data-testid="load"
        (click)="load()"
      >Tải đơn hàng</button>

      <button
        type="button"
        data-testid="logout"
        (click)="logout()"
      >Đăng xuất</button>

      @switch (vm().phase) {
        @case ('idle') {
          <p>Chưa tải danh sách</p>
        }
        @case ('loading') {
          <p role="status">Đang tải đơn hàng...</p>
        }
        @case ('error') {
          <p role="alert">{{ vm().errorMessage }}</p>
          <button
            type="button"
            data-testid="retry"
            (click)="load()"
          >Thử lại</button>
        }
        @case ('ready') {
          @if (vm().orders.length === 0) {
            <p>Chưa có đơn hàng</p>
          } @else {
            <ul>
              @for (order of vm().orders; track order.id) {
                <li>{{ order.id }} — {{ order.total }}</li>
              }
            </ul>
          }
        }
      }
    } @else {
      <p data-testid="signed-out">Chưa đăng nhập</p>
    }
  `
})
export class OrdersLabComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIds);

  readonly vm = this.store.selectSignal(
    ordersFeature.selectOrdersState
  );

  load(): void {
    const session = this.vm().session;
    if (!session) return;

    this.store.dispatch(ordersLoadRequested({
      epoch: session.epoch,
      requestId: this.ids.next()
    }));
  }

  logout(): void {
    this.store.dispatch(logoutRequested());
  }
}
```

**Một owner duy nhất:** component chỉ giữ `RequestIds` và đọc `vm`; reducer ghi `orders/error/phase`. `Store.selectSignal` đã trả Signal đọc, nên không cần `toSignal(store.select(...))` cho cùng data nếu không có lý do riêng.

### 12.3. Vì sao không gọi `load()` tự động lúc tạo component?

Lab muốn kiểm tách biệt **đã có phiên** và **đã có ý định tải**. Nếu UX production tự tải khi vào route, bạn có thể dispatch từ route activation/facade, nhưng test phải xác minh cả lifecycle/duplicate request và không tạo GET cho màn hình unauthenticated.

### 12.4. Trạng thái logout của component không phải auth backend

Nút Logout ở đây dispatch `logoutRequested`, làm local snapshot bị xóa ngay và hủy GET. Ứng dụng thực cần một auth orchestrator thực thi phần revoke/clear session credentials, xử lý lỗi/redirect theo chính sách bảo mật. Không dùng test DOM “Chưa đăng nhập” làm bằng chứng refresh token server đã mất hiệu lực.

## 13. TestBed tích hợp: real Store, real Effects, fake HTTP

### 13.1. Setup dùng lại cho các tests Store-level

```ts
// orders.integration.spec.ts
import { Signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  Store, provideStore, provideState
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, TestRequest,
  provideHttpClientTesting
} from '@angular/common/http/testing';

import {
  OrdersState, initialOrdersState
} from './orders.model';
import { ordersFeature } from './orders.feature';
import { OrdersEffects } from './orders.effects';
import {
  sessionEstablished, logoutRequested,
  ordersLoadRequested, ordersLoadSucceeded,
  ordersLoadFailed
} from './orders.actions';

const ORDERS_A = [
  { id: 'ORD-101', total: 125_000, status: 'confirmed' },
  { id: 'ORD-102', total: 45_000, status: 'pending' }
] as const;

describe('Orders: dispatch -> HTTP -> state', () => {
  let store: Store;
  let http: HttpTestingController;
  let state: Signal<OrdersState>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(ordersFeature),
        provideEffects(OrdersEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
    state = store.selectSignal(
      ordersFeature.selectOrdersState
    );
  });

  afterEach(() => {
    // Requests được cancel có chủ đích phải được assert riêng.
    http.verify({ ignoreCancelled: true });
  });

  function establish(epoch = 'E1'): void {
    store.dispatch(sessionEstablished({
      userId: 'user-1',
      epoch
    }));
  }

  function request(epoch: string, requestId: string): void {
    store.dispatch(ordersLoadRequested({ epoch, requestId }));
  }

  function expectGet(): TestRequest {
    const req = http.expectOne('/api/me/orders');
    expect(req.request.method).toBe('GET');
    return req;
  }

  // Mỗi it bên dưới là độc lập và nằm trong describe này.
});
```

**Vì sao các providers theo thứ tự ấy?**

- `provideStore()` tạo Store thật.
- `provideState(ordersFeature)` đăng ký reducer thật.
- `provideEffects(OrdersEffects)` đăng ký Effect và để **NgRx runtime tự subscribe, dispatch output**.
- `provideHttpClient()` cấp HttpClient.
- `provideHttpClientTesting()` thay backend; phải đặt **sau** `provideHttpClient()` để không ghi đè sai providers.
- `selectSignal` đọc state đồng bộ sau dispatch/flush; không cần subscribe selector bằng tay.

### 13.2. Không dùng `provideMockActions` cho bài integration này

`provideMockActions` thay nguồn Actions của một Effect bằng stream test tạo. Nó phù hợp **Effect unit test**; nếu dùng trong suite này, `store.dispatch` có thể không được Effect quan sát qua mock Actions. Mục tiêu của chúng ta là kiểm **Store → Effects → HTTP → Store** thật.

### 13.3. Không subscribe `effect.load$` thủ công

`provideEffects(OrdersEffects)` đã khiến runtime subscribe. Nếu test lại gọi `TestBed.inject(OrdersEffects).load$.subscribe()`, có thể tạo **subscription thứ hai**, gây hai GET hoặc action output ở ngoài luồng dự kiến. Nếu không có HTTP, sửa registration/guards trước, không bật Effect bằng subscribe thủ công.

### 13.4. Ý nghĩa của `verify({ignoreCancelled:true})`

Nó tránh báo lỗi cho requests đã bị cancel có chủ đích. **Không** coi tùy chọn này là bằng chứng cancel đúng; test cần tự assert `req.cancelled` tại bước logout hoặc load mới. Với test không có cancellation, `verify()` thông thường chặt hơn. Các requests đã được `expectOne` match được test chịu trách nhiệm `flush`/cancel; không để pending không giải thích.

## 14. Test 1 — Anonymous không được tạo HTTP

Test đầu bảo vệ ranh giới **không có session thì không tải đơn hàng**, kể cả khi một component cũ dispatch nhầm lệnh.

```ts
it('anonymous: no session, no GET', () => {
  expect(state()).toEqual(initialOrdersState);

  request('E1', 'r1'); // Command tới khi chưa xác thực.

  expect(state()).toEqual(initialOrdersState);
  http.expectNone('/api/me/orders');
});
```

Nếu reducer không nhận nhưng Effect vẫn gửi GET thì chỉ assert state sẽ không phát hiện. `expectNone` chứng minh **không có I/O ngoài quyền**.

### 14.1. Session established chỉ đưa UI về idle

```ts
it('sessionEstablished -> idle, chưa tự gửi GET', () => {
  establish('E1');

  expect(state()).toEqual({
    session: { userId: 'user-1', epoch: 'E1' },
    phase: 'idle',
    orders: [],
    pendingRequestId: null,
    errorMessage: null
  });

  http.expectNone('/api/me/orders');
});
```

Trong app thật, auth coordinator dispatch `sessionEstablished` sau khi xác thực với server thành công. Unit/integration lab dùng action này làm **điểm xuất phát**, không mô phỏng một lần login qua backend.

### 14.2. Command sai epoch không chạy

```ts
it('session E2 từ chối LoadRequested của E1', () => {
  establish('E2');

  const before = state();
  request('E1', 'r1');

  expect(state()).toBe(before);
  http.expectNone('/api/me/orders');
});
```

Đây là kiểm thử chống **stale intent**. Một event/timer từ màn hình cũ không được tạo GET sau khi session generation đổi.

## 15. Test 2 — Loading phải tồn tại trước HTTP response

```ts
it('Load E1/r1 -> loading trước HTTP.flush', () => {
  establish('E1');

  const idle = state();
  request('E1', 'r1');

  const loading = state();
  expect(loading).not.toBe(idle);
  expect(loading.phase).toBe('loading');
  expect(loading.session).toEqual({
    userId: 'user-1', epoch: 'E1'
  });
  expect(loading.pendingRequestId).toBe('r1');
  expect(loading.orders).toEqual([]);
  expect(loading.errorMessage).toBeNull();

  const req = expectGet();
  expect(req.cancelled).toBeFalse();

  // Giải quyết request để test không bỏ pending I/O.
  req.flush([]);
  expect(state().phase).toBe('ready');
});
```

**Không flush trước khi assert loading.** Test chỉ nhìn state cuối có thể pass dù reducer không bao giờ biểu diễn giai đoạn đang tải.

### 15.1. Kiểm bất biến snapshot

`idle` và `loading` là hai object khác nhau; snapshot `idle` vẫn có phase cũ. Sau success, snapshot `loading` vẫn là loading. Reducer không được mutate state cũ hoặc arrays cũ chỉ để tiết kiệm một allocation.

## 16. Test 3 — HTTP 503 thành error state, không phải empty success

```ts
it('HTTP 503 -> Failed action -> error state', () => {
  establish('E1');
  request('E1', 'r1');

  expect(state().phase).toBe('loading');

  expectGet().flush(
    { code: 'UNAVAILABLE', internalTrace: 'DO_NOT_LOG' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(state().phase).toBe('error');
  expect(state().pendingRequestId).toBeNull();
  expect(state().orders).toEqual([]);
  expect(state().errorMessage).toBe(
    'Dịch vụ đơn hàng tạm thời gián đoạn.'
  );
  expect(JSON.stringify(state())).not.toContain('DO_NOT_LOG');
});
```

Chuỗi đầy đủ đã được chạy: `ordersLoadRequested` → reducer loading → Effect GET → HTTP error → `catchError` phát Failed → NgRx runtime dispatch → reducer error.

### 16.1. Network error: HTTP status 0

```ts
it('lỗi mạng có thông báo khác 503', () => {
  establish();
  request('E1', 'r1');

  expectGet().error(new ProgressEvent('error'));

  expect(state().phase).toBe('error');
  expect(state().errorMessage).toBe(
    'Không thể kết nối mạng.'
  );
});
```

`HttpTestingController.error(new ProgressEvent('error'))` mô phỏng network error của client; không tạo kết nối thật. Không kiểm thời gian bằng `sleep`.

### 16.2. Empty response là ready

```ts
it('HTTP 200 với [] là ready, không phải error', () => {
  establish();
  request('E1', 'r1');

  expectGet().flush([]);

  expect(state().phase).toBe('ready');
  expect(state().orders).toEqual([]);
  expect(state().errorMessage).toBeNull();
});
```

“Không có đơn hàng” và “Không tải được đơn hàng” là hai nhánh UX khác nhau. Một state union hoặc phase rõ giúp template hiển thị đúng.

## 17. Test 4 — Lỗi → Retry cùng URL → Success

Đây là test quan trọng nhất để biết Effect **còn sống sau error**. Không đổi endpoint, chỉ đổi operation ID.

```ts
it('503 -> Retry r2 cùng endpoint -> ready', () => {
  establish('E1');

  request('E1', 'r1');
  expect(state().phase).toBe('loading');

  expectGet().flush(
    { code: 'UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(state().phase).toBe('error');
  expect(state().errorMessage).toBe(
    'Dịch vụ đơn hàng tạm thời gián đoạn.'
  );
  expect(state().pendingRequestId).toBeNull();

  // Retry CÙNG URL, NHƯNG một operation mới.
  request('E1', 'r2');

  expect(state().phase).toBe('loading');
  expect(state().pendingRequestId).toBe('r2');
  expect(state().errorMessage).toBeNull();

  const secondGet = expectGet();
  expect(secondGet.cancelled).toBeFalse();

  secondGet.flush([
    { id: 'ORD-101', total: 125_000, status: 'confirmed' },
    { id: 'ORD-102', total: 45_000, status: 'pending' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().orders.map(order => order.id)).toEqual([
    'ORD-101', 'ORD-102'
  ]);
  expect(state().pendingRequestId).toBeNull();
  expect(state().errorMessage).toBeNull();
});
```

Nếu `catchError` đặt ngoài `switchMap` và làm outer Effect complete, lần đầu vẫn có thể chuyển error, nhưng lần Retry không có GET nên `expectGet()` sẽ fail. Nếu `distinctUntilChanged` chặn command chỉ vì URL không đổi, lỗi tương tự xuất hiện. **Retry là operation mới**, không phải một giá trị text mới.

### 17.1. Vì sao không mock API bằng `of(orders)`?

`of(orders)` phát đồng bộ; state có thể chuyển loading → ready ngay trong call stack của `dispatch`. Nó che mất trạng thái pending và không mô phỏng cancel. `HttpTestingController` cho phép giữ request chưa `flush` để kiểm các transition.

### 17.2. Vì sao không tự bật `retry({count:3})`?

Bài này kiểm **Retry do người dùng yêu cầu**. Retry tự động cần policy riêng cho backoff, loại lỗi, hủy khi logout và số requests. Với mutation, còn cần idempotency và reconciliation. Không tự retry 401 hoặc POST chỉ vì mạng lỗi.

## 18. Test 5 — Một kịch bản xuyên suốt Error → Retry → Ready → Logout

```ts
it('toàn chuỗi lỗi → thử lại → thành công → đăng xuất', () => {
  expect(state().phase).toBe('anonymous');

  establish('E1');
  expect(state().phase).toBe('idle');

  request('E1', 'r1');
  expect(state().phase).toBe('loading');
  expectGet().flush(
    { code: 'UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  expect(state().phase).toBe('error');
  expect(state().errorMessage).toBeTruthy();

  request('E1', 'r2');
  expect(state().phase).toBe('loading');
  expect(state().errorMessage).toBeNull();

  expectGet().flush([
    { id: 'ORD-101', total: 125_000, status: 'confirmed' }
  ]);
  expect(state().phase).toBe('ready');
  expect(state().orders.map(order => order.id))
    .toEqual(['ORD-101']);

  store.dispatch(logoutRequested());

  expect(state()).toEqual(initialOrdersState);
  expect(state().session).toBeNull();
  expect(state().orders).toEqual([]);
  expect(state().errorMessage).toBeNull();
  expect(state().pendingRequestId).toBeNull();
  http.expectNone('/api/me/orders');
});
```

**Giới hạn:** GET ở đây đã complete trước logout, nên test này **không chứng minh cancellation** khi request đang chờ. Muốn làm điều đó phải có một test riêng logout **trước `flush`** ở phần 20.

## 19. Test 6 — Logout ngay từ trạng thái error

User có thể không bấm Retry. Đăng xuất khi đang error phải xóa message của người dùng trước.

```ts
it('logout từ error xóa mọi error/session snapshot', () => {
  establish();
  request('E1', 'r1');

  expectGet().flush(
    { code: 'FAILED' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  expect(state().phase).toBe('error');

  store.dispatch(logoutRequested());
  expect(state()).toEqual(initialOrdersState);

  // Một error outcome lỗi thời được dispatch từ nơi khác.
  store.dispatch(ordersLoadFailed({
    epoch: 'E1',
    requestId: 'r1',
    message: 'Lỗi muộn'
  }));

  expect(state()).toEqual(initialOrdersState);
});
```

Nếu UI còn hiển thị message sau logout, ngoài vấn đề khó chịu còn có nguy cơ lộ dữ liệu/ngữ cảnh phiên cũ. State reset phải **bao gồm cả error**, không chỉ xóa danh sách đơn.

## 20. Test 7 — Logout trong lúc Retry còn pending

Đây mới là test chứng minh **HTTP client cancellation**.

```ts
it('logout trong lúc Retry pending -> cancel GET + reset', () => {
  establish('E1');

  // Lần đầu lỗi.
  request('E1', 'r1');
  expectGet().flush(
    { code: 'FAILED' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  expect(state().phase).toBe('error');

  // Lần Retry đang chờ, cố ý CHƯA flush.
  request('E1', 'r2');
  const retryGet = expectGet();
  expect(retryGet.cancelled).toBeFalse();
  expect(state().phase).toBe('loading');

  store.dispatch(logoutRequested());

  expect(retryGet.cancelled).toBeTrue();
  expect(state()).toEqual(initialOrdersState);

  // Một source độc lập phát stale success sau khi logout.
  store.dispatch(ordersLoadSucceeded({
    epoch: 'E1',
    requestId: 'r2',
    orders: [
      { id: 'OLD', total: 1, status: 'confirmed' }
    ]
  }));

  expect(state()).toEqual(initialOrdersState);
  http.expectNone('/api/me/orders');
});
```

**Không gọi `retryGet.flush(...)` sau khi `retryGet.cancelled===true`.** Request đã bị unsubscribe khỏi HTTP testing backend. Muốn thử stale outcome từ nguồn khác, dispatch action cũ trực tiếp như trên. Hai điều này là **hai assertions khác nhau**:

1. `retryGet.cancelled===true` — Effect/HTTP subscription đã hủy trên client.
2. Reducer bỏ `ordersLoadSucceeded(E1,r2)` — kết quả/action lỗi thời không có quyền ghi state.

Test này vẫn không chứng minh server rollback hoặc session credential đã được revoke.

### 20.1. Vì sao `fixture.destroy()` không tự tương đương logout?

`OrdersEffects` được đăng ký ở TestBed/root-like environment. Destroy một component chỉ destroy **component owner**, không đồng nghĩa root Effect bị destroy. Nếu business yêu cầu rời trang hủy tải, thiết kế thêm `ordersPageLeft` hoặc một request-scoped cancellation policy; test Router/component wiring riêng. Lab chọn **logoutRequested** là tín hiệu explicit cancel.

## 21. Test 8 — E1 logout, E2 login lại cùng userId

Lỗi rủi ro cao: guard chỉ so `userId` hoặc `requestId` nên action của phiên E1 có thể vào E2.

```ts
it('E1 logout, E2 login lại: outcome E1 không ghi E2', () => {
  establish('E1');
  request('E1', 'r1');

  const oldGet = expectGet();
  store.dispatch(logoutRequested());

  expect(oldGet.cancelled).toBeTrue();
  expect(state().phase).toBe('anonymous');

  // Cùng user, phiên mới khác epoch.
  establish('E2');
  expect(state().session).toEqual({
    userId: 'user-1', epoch: 'E2'
  });
  expect(state().phase).toBe('idle');

  // Cố tình dùng lại ID để chứng minh epoch guard.
  request('E2', 'r1');
  const currentGet = expectGet();

  store.dispatch(ordersLoadSucceeded({
    epoch: 'E1',
    requestId: 'r1',
    orders: [
      { id: 'LEAK', total: 5, status: 'confirmed' }
    ]
  }));

  expect(state().phase).toBe('loading');
  expect(state().session?.epoch).toBe('E2');
  expect(state().pendingRequestId).toBe('r1');
  expect(state().orders).toEqual([]);

  currentGet.flush([
    { id: 'ORD-201', total: 99_000, status: 'confirmed' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().orders.map(o => o.id)).toEqual(['ORD-201']);
});
```

`epoch` là một client correlation guard; nếu tenant/role có thể đổi **trong cùng epoch**, cần bao gồm scope đó hoặc tạo thế hệ mới. Với một hệ thống nhiều tabs/session restores, quy tắc phát ID không trùng trên phạm vi còn late responses cũng cần được kiểm.

### 21.1. SessionEstablished mới khi GET cũ còn pending

`takeUntil(ofType(sessionEstablished))` còn xử lý trường hợp auth coordinator thay session **không đi qua logoutRequested** trước đó:

```ts
it('SessionEstablished E2 trực tiếp cũng hủy GET E1', () => {
  establish('E1');
  request('E1', 'r1');
  const oldGet = expectGet();

  establish('E2');

  expect(oldGet.cancelled).toBeTrue();
  expect(state().phase).toBe('idle');
  expect(state().session?.epoch).toBe('E2');
  expect(state().orders).toEqual([]);
});
```

Không phải mọi app đều cho phép thay session trực tiếp; test này bảo vệ implementation đã chọn để tránh GET cũ tồn tại khi identity đổi.

## 22. Test 9 — Hai lần Load cùng một phiên: latest-wins

Một màn hình orders list duy nhất muốn kết quả mới nhất. Khi r2 đến trong lúc r1 pending, Effect dùng `switchMap` để hủy r1.

```ts
it('r2 thay r1: r1 cancel, stale failure không sửa r2', () => {
  establish('E1');

  request('E1', 'r1');
  const firstGet = expectGet();

  request('E1', 'r2');
  expect(firstGet.cancelled).toBeTrue();

  expect(state().phase).toBe('loading');
  expect(state().pendingRequestId).toBe('r2');

  store.dispatch(ordersLoadFailed({
    epoch: 'E1',
    requestId: 'r1',
    message: 'Lỗi của lượt cũ'
  }));

  expect(state().phase).toBe('loading');
  expect(state().errorMessage).toBeNull();

  const secondGet = expectGet();
  secondGet.flush([
    { id: 'ORD-201', total: 99_000, status: 'confirmed' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().orders.map(o => o.id)).toEqual(['ORD-201']);
});
```

Nếu domain cần tải **hai entities độc lập song song**, `switchMap` toàn cục có thể hủy nhầm. Khi đó dùng keyed state/owners, `mergeMap`/grouping theo key và guard outcome tương ứng. Đừng sao chép operator “latest wins” sang mọi nghiệp vụ.

## 23. Test 10 — Sau logout, Effect vẫn phục vụ phiên mới

Một anti-pattern đặt `takeUntil(logoutRequested)` ở **outer Actions stream**. Nó khiến Effect complete sau logout đầu tiên.

```ts
it('logout không giết outer Effect cho lần login mới', () => {
  establish('E1');
  request('E1', 'r1');

  const oldGet = expectGet();
  store.dispatch(logoutRequested());
  expect(oldGet.cancelled).toBeTrue();

  establish('E2');
  request('E2', 'r2');

  // Nếu outer Effect chết, GET thứ hai không xuất hiện.
  expect(state().phase).toBe('loading');

  expectGet().flush([
    { id: 'ORD-201', total: 99_000, status: 'confirmed' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().orders[0]?.id).toBe('ORD-201');
});
```

Một test chỉ kiểm “logout đã cancel” chưa đủ; app cần hoạt động sau khi login lại. `takeUntil` phải hủy **inner GET**, không dừng luôn subscription Effect nghe tất cả actions.

### 23.1. Đừng trộn đồng hồ giả khi không cần

Tất cả tests trên điều khiển bất đồng bộ bằng `HttpTestingController.flush`/`error`; **không cần** `fakeAsync`, `tick`, `TestScheduler` hay `setTimeout`. Nếu production pipeline có `debounceTime`/`retry delay`, chọn một clock ảo phù hợp và tách test timing riêng để không làm integration suite flaky.

## 24. Unit test reducer: cô lập quy tắc trước khi debug integration

Nếu integration test fail, cần biết lỗi ở **reducer** hay **Effect/API**. Kiểm một số transition bằng reducer thuần giúp khoanh vùng.

```ts
// orders.feature.spec.ts
import {
  ordersFeature
} from './orders.feature';
import {
  initialOrdersState
} from './orders.model';
import {
  sessionEstablished, logoutRequested,
  ordersLoadRequested, ordersLoadSucceeded,
  ordersLoadFailed
} from './orders.actions';

it('reducer không nhận late success sau logout', () => {
  const reduce = ordersFeature.reducer;

  const idle = reduce(
    initialOrdersState,
    sessionEstablished({
      userId: 'user-1', epoch: 'E1'
    })
  );

  const loading = reduce(
    idle,
    ordersLoadRequested({
      epoch: 'E1', requestId: 'r1'
    })
  );
  expect(loading.phase).toBe('loading');

  const anonymous = reduce(loading, logoutRequested());
  expect(anonymous).toEqual(initialOrdersState);

  const late = reduce(
    anonymous,
    ordersLoadSucceeded({
      epoch: 'E1',
      requestId: 'r1',
      orders: [
        { id: 'LEAK', total: 1, status: 'confirmed' }
      ]
    })
  );

  expect(late).toBe(anonymous);
  expect(late.orders).toEqual([]);
});
```

### 24.1. Không cần TestBed để test reducer thuần

Reducer không có DI/HTTP; gọi hàm reducer trực tiếp sẽ nhanh, deterministic và dễ xác định chính xác action nào bị xử lý sai. Integration suite cần để chứng minh **các phần được kết nối**; unit test vẫn hữu ích cho các nhánh guards nhỏ.

### 24.2. Test immutable snapshot sau lỗi

```ts
it('Failed chỉ thay state mới, không mutate loading', () => {
  const reduce = ordersFeature.reducer;

  const idle = reduce(
    initialOrdersState,
    sessionEstablished({
      userId: 'user-1', epoch: 'E1'
    })
  );
  const loading = reduce(
    idle,
    ordersLoadRequested({
      epoch: 'E1', requestId: 'r1'
    })
  );

  const failed = reduce(
    loading,
    ordersLoadFailed({
      epoch: 'E1',
      requestId: 'r1',
      message: 'Không thể tải'
    })
  );

  expect(failed).not.toBe(loading);
  expect(loading.phase).toBe('loading');
  expect(loading.errorMessage).toBeNull();
  expect(failed.phase).toBe('error');
  expect(failed.errorMessage).toBe('Không thể tải');
});
```

Nếu action không làm thay đổi fact (ví dụ stale outcome), reducer nên return **cùng reference**. Nếu action thật đổi state, cần tạo snapshot mới phù hợp với NgRx/Signals memoization.

## 25. Optional: quan sát outcome action mà không nhân đôi Effect

Có lúc state cuối đúng nhưng muốn kiểm output action còn mang đúng `epoch/requestId`. Có thể quan sát `Actions` **thụ động**, không subscribe `OrdersEffects.load$` lần thứ hai.

```ts
// Một it trong describe integration của phần 13.
import { Actions, ofType } from '@ngrx/effects';

it('Actions timeline có Failed rồi Succeeded đúng ID', () => {
  const seen: string[] = [];
  const subscription = TestBed.inject(Actions).pipe(
    ofType(
      ordersLoadRequested,
      ordersLoadFailed,
      ordersLoadSucceeded,
      logoutRequested
    )
  ).subscribe(action => seen.push(action.type));

  try {
    establish('E1');

    request('E1', 'r1');
    expectGet().flush(
      { code: 'FAILED' },
      { status: 503, statusText: 'Service Unavailable' }
    );

    request('E1', 'r2');
    expectGet().flush([
      { id: 'ORD-101', total: 100, status: 'confirmed' }
    ]);

    store.dispatch(logoutRequested());

    expect(seen).toEqual([
      ordersLoadRequested.type,
      ordersLoadFailed.type,
      ordersLoadRequested.type,
      ordersLoadSucceeded.type,
      logoutRequested.type
    ]);
  } finally {
    subscription.unsubscribe();
  }
});
```

**Lưu ý:** Timeline trên kiểm **action types**; test `requestId/epoch` cần lưu action objects và assert props nếu đó là mục tiêu. Không log raw HTTP error, token, email/PII vào NgRx DevTools chỉ để dễ debug.

Một subscription vào `Actions` để quan sát **không tạo thêm Effect I/O**. Ngược lại, tự subscribe `effects.load$` khi `provideEffects` đã đăng ký có thể gây duplicate GET; test nên tránh.

## 26. Component integration: từ click đến DOM OnPush

Store integration chứng minh state đổi; chưa chắc template đọc đúng selector hoặc render nhánh lỗi. Component test cần thêm fixture thực.

### 26.1. Setup cho component suite riêng

```ts
// orders-lab.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  Store, provideStore, provideState
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

import { OrdersLabComponent } from './orders-lab.component';
import { ordersFeature } from './orders.feature';
import { OrdersEffects } from './orders.effects';
import { sessionEstablished } from './orders.actions';

describe('OrdersLabComponent integration', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [OrdersLabComponent],
      providers: [
        provideStore(),
        provideState(ordersFeature),
        provideEffects(OrdersEffects),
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

  // Các it sau nằm trong describe này.
});
```

Cùng một feature state nhưng TestBed được cấu hình **mới theo mỗi test**. Không chia sẻ fixture/session giữa các tests. `OrdersLabComponent` là standalone, nên đặt trong `imports`; providers NgRx và HTTP đặt trong `providers`.

### 26.2. Test cả chuỗi qua nút Tải, Retry, Logout

```ts
it('DOM: load -> 503 -> Retry -> ready -> logout', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(sessionEstablished({
    userId: 'user-1', epoch: 'E1'
  }));

  const fixture = TestBed.createComponent(OrdersLabComponent);
  fixture.detectChanges();

  const el = fixture.nativeElement as HTMLElement;

  expect(el.textContent).toContain('Chưa tải danh sách');

  (el.querySelector('[data-testid="load"]') as HTMLButtonElement)
    .click();
  fixture.detectChanges();

  expect(el.querySelector('[role="status"]')?.textContent)
    .toContain('Đang tải đơn hàng');

  const first = http.expectOne('/api/me/orders');
  expect(first.request.method).toBe('GET');

  first.flush(
    { code: 'UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  fixture.detectChanges();

  const alert = el.querySelector('[role="alert"]') as HTMLElement;
  expect(alert).not.toBeNull();
  expect(alert.textContent).toContain(
    'Dịch vụ đơn hàng tạm thời gián đoạn.'
  );

  (el.querySelector('[data-testid="retry"]') as HTMLButtonElement)
    .click();
  fixture.detectChanges();

  expect(el.querySelector('[role="status"]')?.textContent)
    .toContain('Đang tải');

  const retry = http.expectOne('/api/me/orders');
  retry.flush([
    { id: 'ORD-101', total: 125_000, status: 'confirmed' },
    { id: 'ORD-102', total: 45_000, status: 'pending' }
  ]);
  fixture.detectChanges();

  expect(el.textContent).toContain('ORD-101');
  expect(el.textContent).toContain('ORD-102');
  expect(el.querySelector('[role="alert"]')).toBeNull();

  (el.querySelector('[data-testid="logout"]') as HTMLButtonElement)
    .click();
  fixture.detectChanges();

  expect(el.querySelector('[data-testid="signed-out"]')?.textContent)
    .toContain('Chưa đăng nhập');
  expect(el.textContent).not.toContain('ORD-101');
  expect(el.textContent).not.toContain('ORD-102');
  expect(el.querySelector('[role="alert"]')).toBeNull();

  fixture.destroy();
});
```

**Giá trị của test:** tương tác click thật đi qua component → Store dispatch → reducer → Effects → HTTP giả → reducer → `Store.selectSignal` → OnPush view. Nếu component đọc selector sai hoặc template render message của phiên cũ, test có thể bắt lỗi mà Store-only test không thấy.

### 26.3. Logout khi HTTP pending cũng phải kiểm DOM

```ts
it('DOM: Logout đang loading không render lại orders cũ', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(sessionEstablished({
    userId: 'user-1', epoch: 'E1'
  }));

  const fixture = TestBed.createComponent(OrdersLabComponent);
  fixture.detectChanges();
  const el = fixture.nativeElement as HTMLElement;

  (el.querySelector('[data-testid="load"]') as HTMLButtonElement)
    .click();
  fixture.detectChanges();

  const req = http.expectOne('/api/me/orders');
  expect(req.cancelled).toBeFalse();

  (el.querySelector('[data-testid="logout"]') as HTMLButtonElement)
    .click();
  fixture.detectChanges();

  expect(req.cancelled).toBeTrue();
  expect(el.querySelector('[data-testid="signed-out"]')).not.toBeNull();
  expect(el.querySelector('li')).toBeNull();

  fixture.destroy();
});
```

### 26.4. Đọc Signal có thể đồng bộ nhưng render có scheduling

Trong TestBed, `store.selectSignal(...)()` phản ánh state sau dispatch/flush; DOM cần một lượt `fixture.detectChanges()` để test cập nhật view. Một số môi trường dùng scheduling/zones khác nhau có thể cần `await fixture.whenStable()` khi việc render còn pending. **Không dùng `setTimeout(20)` để “chờ cho chắc”** nếu framework cung cấp cơ chế xác định sự ổn định.

### 26.5. Component destroy không thay thế Logout

`OrdersEffects` được cung cấp trong TestBed/root-like injector, không nằm trong providers của component. `fixture.destroy()` hủy view, nhưng **không tự dispatch logout hoặc reset Store**. Nếu nghiệp vụ yêu cầu rời route hủy HTTP, thiết kế explicit `ordersPageLeft` hoặc feature scope đúng, rồi viết Router/lifecycle test riêng. Không kết luận từ một DOM test rằng root Effect tự biến mất khi view bị destroy.

## 27. Những thay đổi nhỏ để tự “phá” lab và quan sát test fail

Một cách học hiệu quả là thực hiện **mutation testing thủ công**: đổi một dòng có chủ đích rồi xác nhận test thích hợp fail. Không giữ những lỗi này trong code cuối.

| Thay đổi thử | Test phải fail | Giải thích |
|---|---|---|
| Bỏ `provideEffects(OrdersEffects)` | Loading test có GET/Retry integration | Reducer chạy nhưng không ai gọi API |
| Bỏ `provideState(ordersFeature)` | Mọi state-transition assertion | Feature reducer chưa đăng ký |
| Đưa `catchError` ra ngoài `switchMap` | Error→Retry | Outer Effect có thể complete |
| Đưa `takeUntil(logout)` lên outer stream | Logout→E2 load | Effect chết sau logout |
| Xóa `takeUntil(logoutRequested)` trong inner | Logout-pending cancel | HTTP vẫn pending nếu không có load mới |
| Bỏ epoch guard ở reducer | E1→E2 same requestId | Stale result có thể ghi nhầm |
| Bỏ epoch filter ở Effect | Invalid epoch no HTTP | GET được gửi khi command sai phiên |
| Bỏ `switchMap`, dùng `mergeMap` global | r2 thay r1 | GET r1 không bị hủy |
| Không clear `errorMessage` ở LoadRequested | Error→Retry loading | UI vẫn giữ lỗi cũ khi retry |
| Không reset `orders` ở Logout | Complete→Logout | Dữ liệu phiên trước còn hiện |
| Mock API bằng `of([...])` | Loading trước flush không thể test | Không có pending window |
| Subscribe `effects.load$` thủ công | Một intent có thể tạo hai GET | Duplicate subscription |
| Test Logout chỉ sau success | Không bắt cancel pending | Request đã complete |
| Cache GET theo URL mà không có session key | E1→E2 | Trả snapshot phiên trước |
| Cho component tự set `phase='ready'` | Store/DOM bị lệch nguồn sự thật | Không còn một writer |

Sau mỗi thay đổi thử, **hoàn nguyên** rồi chạy lại test tương ứng trong project thực. Mục tiêu là biết chính xác **test nào bảo vệ invariant nào**, không chỉ đạt một tỷ lệ coverage cao.

## 28. Vì sao “test pass” vẫn có thể chưa đủ?

### 28.1. HTTP fake không kiểm quyền backend

`HttpTestingController` không gửi token thật, không gọi auth server, không chứng minh cookie đã bị xóa hay refresh token bị revoke. Bài này chỉ bảo vệ **client UI/state**. Backend cần test từ chối `/api/me/orders` khi session đã hết hạn hoặc không có quyền.

### 28.2. GET cancel không bảo đảm server ngừng xử lý

`req.cancelled===true` xác nhận phía client unsubscribe. Server có thể đã nhận request và vẫn xử lý. Với GET, chủ yếu là bỏ kết quả không còn cần. Với mutation, cần hợp đồng server idempotency/version/reconcile.

### 28.3. Một giả định quan trọng: epoch là non-secret generation

Nếu app khôi phục epoch cũ hoặc dùng ID trùng trong khi stale outcome còn sống, guard có thể không đủ. Trong app có nhiều tenants, tabs, auth switching, mở rộng scope identity. Test thêm trường hợp cùng user khác tenant nếu dữ liệu riêng theo tenant.

### 28.4. Không kiểm rò rỉ Observable dài hạn bằng test một GET

Root service có polling/WebSocket có thể còn hoạt động sau logout nếu logout notifier không được wiring vào nó. Test thêm `finalize`/active subscriptions và route/session lifetime khi có nguồn dài hạn. Không suy leak từ một snapshot memory duy nhất.

### 28.5. Chỉ state assertions không đảm bảo accessibility

Nếu DOM error có message nhưng không có `role="alert"` hoặc focus management, người dùng công nghệ hỗ trợ có thể không nhận thông báo. Component integration nên kiểm semantics cơ bản; audit accessibility và e2e navigation là phạm vi khác.

### 28.6. Test không chạy thật phải được gọi đúng tên

Các snippets trong bài là mẫu để dựng project. **Chưa chạy build/tests trong bài viết này**; trong dự án thực, cần kiểm phiên bản TypeScript/Angular/NgRx, test runner, provider scope và import paths. Việc readback Markdown thành công không đồng nghĩa các tests đã được thực thi.

## 29. Ma trận kiểm thử toàn bộ chuỗi và cách tìm lỗi nhanh

| Tình huống | State trước HTTP | Hành động HTTP/event | State cuối | Bằng chứng chính |
|---|---|---|---|---|
| Anonymous | `anonymous` | Dispatch Load E1 | `anonymous` | `expectNone(GET)` |
| Session Established E1 | `idle` | Chưa Load | `idle` | Không auto GET |
| Load E1/r1 | `loading` | GET pending | Chưa success | Assert trước `flush` |
| HTTP 200 có 2 orders | `loading` | `flush([orders])` | `ready` | List canonical và ID |
| HTTP 200 `[]` | `loading` | `flush([])` | `ready` rỗng | Phân biệt empty/error |
| HTTP 503 | `loading` | `flush(...,{status:503})` | `error` | Safe message |
| Network status 0 | `loading` | `error(ProgressEvent)` | `error` | Message kết nối |
| Error → Retry cùng URL | `error` rồi `loading` | GET mới r2 200 | `ready` | Outer Effect còn sống |
| Ready → Logout | `ready` | Dispatch Logout | `anonymous` | Orders/error/session xóa |
| Error → Logout | `error` | Dispatch Logout | `anonymous` | Không giữ error message |
| Retry pending → Logout | `loading` r2 | Logout trước `flush` | `anonymous` | `req.cancelled===true` |
| Old outcome sau Logout | `anonymous` | Dispatch Succeeded E1 | Không đổi | Reducer guard |
| Login E2 cùng user | `idle` E2 | Stale E1 action | Không đổi | Guard epoch |
| Hai Loads r1/r2 | `loading` r2 | r1 canceled, r2 200 | `ready` của r2 | `switchMap` + requestId |
| Logout → Login E2 → Load | `idle` E2 rồi loading | GET mới 200 | `ready` E2 | Outer Effect chưa complete |
| UI click Load/Retry/Logout | Theo từng nhánh | DOM events + `flush` | DOM đúng | OnPush + selector |

**Quy trình xác định tầng lỗi:**

```mermaid
flowchart TD
  A["Integration test không đạt"] --> B{"Sau dispatch có loading?"}
  B -->|Không| C["Kiểm reducer, provideState, epoch guard"]
  B -->|Có| D{"HttpTestingController có GET?"}
  D -->|Không| E["Kiểm provideEffects, ofType, filter, API"]
  D -->|Có| F{"Sau flush Store đổi?"}
  F -->|Không| G["Kiểm inner catchError, action mapping, guard"]
  F -->|Có| H{"DOM hiển thị?"}
  H -->|Không| I["Kiểm selectSignal, template, fixture render"]
  H -->|Có| J{"Logout/cancel/stale test đạt?"}
  J -->|Không| K["Kiểm takeUntil, epoch, requestId, owner"]
  J -->|Có| L["Client flow đạt; backend contract kiểm riêng"]
```

Khi test fail, **không sửa bằng cách gọi `fixture.detectChanges()` thêm nhiều lần** nếu Store còn sai. Nếu state đã đúng mà DOM chưa cập nhật, khi đó mới kiểm component/Angular scheduling. Tách theo boundary giúp tránh debug nhầm thư viện.

## 30. Bài tập thực hành có đáp án

Bốn bài tập **độc lập** sử dụng hợp đồng ở phần 7–13. Không cộng dồn session, orders hoặc request IDs giữa các bài. Khi một test ghi “đặt trong describe integration”, tức là dùng `store`, `state`, `http`, `establish`, `request` và `expectGet` đã được khai báo ở phần 13. Bài tập yêu cầu người học viết và chạy mã trong project Angular của mình; đáp án giúp tự đối chiếu về ngữ nghĩa.

### Bài A — Hoàn thiện bảng chuyển trạng thái và reducer guard

Một user đã xác thực với epoch `E1`, chưa tải đơn. Sau đó:

```text
1. LoadRequested(E1, r1)
2. LoadFailed(E1, r1, 'Dịch vụ gián đoạn')
3. LoadRequested(E1, r2)      // Retry
4. LoadSucceeded(E1, r1, OLD) // Late outcome của r1
5. LoadSucceeded(E1, r2, NEW)
6. LogoutRequested
7. LoadSucceeded(E1, r2, OLD) // Late outcome sau logout
```

**Yêu cầu:**

1. Điền `phase`, `pendingRequestId`, `orders`, `errorMessage` sau từng bước.
2. Giải thích vì sao bước 4 và 7 phải **return cùng state**.
3. Viết pure reducer test cho bước 3–7.
4. Cho biết vì sao test này chưa đủ để chứng minh GET bị hủy.
5. Nếu `userId` vẫn là `user-1` sau login mới, guard nào còn cần thiết?

<details>
<summary>Đáp án bài A</summary>

| Bước | Phase | Pending ID | Orders | Error |
|---|---|---|---|---|
| Bắt đầu đã login | idle | null | [] | null |
| 1 | loading | r1 | [] | null |
| 2 | error | null | [] | Message lỗi |
| 3 | loading | r2 | [] | null |
| 4 | loading | r2 | [] | null |
| 5 | ready | null | [NEW] | null |
| 6 | anonymous | null | [] | null |
| 7 | anonymous | null | [] | null |

Bước 4 dùng requestId `r1` trong khi pending là `r2`, nên không thể commit. Bước 7 không còn session/pending request, nên cũng bị chặn. Trả cùng state giúp bảo toàn identity/memoization.

```ts
import {
  ordersFeature
} from './orders.feature';
import {
  initialOrdersState
} from './orders.model';
import {
  sessionEstablished, ordersLoadRequested,
  ordersLoadFailed, ordersLoadSucceeded,
  logoutRequested
} from './orders.actions';

it('A: stale outcomes không ghi đè Retry hoặc Logout', () => {
  const reduce = ordersFeature.reducer;

  let current = reduce(
    initialOrdersState,
    sessionEstablished({
      userId: 'user-1', epoch: 'E1'
    })
  );

  current = reduce(
    current,
    ordersLoadRequested({ epoch: 'E1', requestId: 'r1' })
  );

  current = reduce(
    current,
    ordersLoadFailed({
      epoch: 'E1',
      requestId: 'r1',
      message: 'Dịch vụ gián đoạn'
    })
  );
  expect(current.phase).toBe('error');

  current = reduce(
    current,
    ordersLoadRequested({ epoch: 'E1', requestId: 'r2' })
  );
  expect(current.phase).toBe('loading');

  const afterStaleR1 = reduce(
    current,
    ordersLoadSucceeded({
      epoch: 'E1',
      requestId: 'r1',
      orders: [{ id: 'OLD', total: 1, status: 'confirmed' }]
    })
  );
  expect(afterStaleR1).toBe(current);

  current = reduce(
    afterStaleR1,
    ordersLoadSucceeded({
      epoch: 'E1',
      requestId: 'r2',
      orders: [{ id: 'NEW', total: 20, status: 'pending' }]
    })
  );
  expect(current.phase).toBe('ready');
  expect(current.orders[0]?.id).toBe('NEW');

  current = reduce(current, logoutRequested());
  expect(current).toEqual(initialOrdersState);

  const afterLogoutLate = reduce(
    current,
    ordersLoadSucceeded({
      epoch: 'E1',
      requestId: 'r2',
      orders: [{ id: 'OLD', total: 1, status: 'confirmed' }]
    })
  );
  expect(afterLogoutLate).toBe(current);
});
```

Pure reducer test không subscribe HttpClient, nên **không** chứng minh request bị cancel. Test integration cần giữ `HttpTestingController.expectOne` pending, dispatch Logout rồi assert `req.cancelled===true`.

Sau login mới cùng `userId`, cần so **session generation/epoch** cùng request ID; nếu tenant/permissions thay đổi trong cùng epoch, phải mở rộng scope identity. Backend vẫn kiểm quyền thực.

</details>

### Bài B — Viết một test full chain 503 → Retry → Logout pending

Tình huống độc lập:

- Session E1 đã được auth coordinator xác nhận.
- Load r1 trả HTTP 503.
- Retry r2 đang pending.
- User logout **trước khi r2 được flush**.
- Một source khác dispatch Succeeded(E1,r2) sau logout.

**Yêu cầu:**

1. Assert state idle trước Load, loading trước HTTP 503.
2. Assert error message an toàn, không raw body.
3. Assert Retry tạo **GET thứ hai** cùng URL và `pendingRequestId='r2'`.
4. Assert Logout làm GET r2 canceled, state anonymous và xóa error.
5. Assert stale success không khôi phục data.
6. Nêu vì sao không được gọi `flush` trên GET r2 sau cancel.

<details>
<summary>Đáp án bài B</summary>

Đặt test này trong `describe` integration của phần 13:

```ts
it('B: 503 -> Retry pending -> Logout -> stale ignored', () => {
  establish('E1');
  expect(state().phase).toBe('idle');

  request('E1', 'r1');
  expect(state().phase).toBe('loading');

  const first = expectGet();
  first.flush(
    { code: 'DOWN', secretDebug: 'SHOULD_NOT_LEAK' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(state().phase).toBe('error');
  expect(state().errorMessage).toBe(
    'Dịch vụ đơn hàng tạm thời gián đoạn.'
  );
  expect(JSON.stringify(state())).not.toContain(
    'SHOULD_NOT_LEAK'
  );

  request('E1', 'r2');
  expect(state().phase).toBe('loading');
  expect(state().pendingRequestId).toBe('r2');
  expect(state().errorMessage).toBeNull();

  const second = expectGet();
  expect(second.request.url).toBe('/api/me/orders');
  expect(second.cancelled).toBeFalse();

  // Không flush second: đang kiểm logout-pending cancellation.
  store.dispatch(logoutRequested());

  expect(second.cancelled).toBeTrue();
  expect(state()).toEqual(initialOrdersState);

  store.dispatch(ordersLoadSucceeded({
    epoch: 'E1',
    requestId: 'r2',
    orders: [
      { id: 'LEAK', total: 7, status: 'confirmed' }
    ]
  }));

  expect(state()).toEqual(initialOrdersState);
  http.expectNone('/api/me/orders');
});
```

Sau khi cancel, `second` không còn observer để nhận response; việc cố `flush` trên request đã canceled không mô phỏng đúng một server response được subscriber nhận. Stale action được phát **từ nguồn khác** để test reducer guard độc lập.

Bài này có **hai GET** theo hai user intents (Load và Retry), không phải **hai GET trùng do subscribe lặp**. `HttpTestingController` kiểm mỗi intent một request, không cần đặt clock giả.

</details>

### Bài C — Sửa Effect bị ngừng hoạt động sau Logout

Một đồng nghiệp viết:

```ts
readonly load$ = createEffect(() =>
  this.actions$.pipe(
    ofType(ordersLoadRequested),
    switchMap(() => this.api.listMine()),
    takeUntil(this.actions$.pipe(ofType(logoutRequested))),
    catchError(() =>
      of(ordersLoadFailed({
        epoch: 'E1',
        requestId: 'r1',
        message: 'Lỗi'
      }))
    )
  )
);
```

**Yêu cầu:**

1. Chỉ ra **ba lỗi** về lifetime, error handling và correlation.
2. Viết lại skeleton Effect để logout chỉ hủy **inner GET**.
3. Chỉ cho action hợp lệ theo session hiện hành được gọi API.
4. Đề xuất **ba integration tests** chứng minh code đã sửa.
5. Vì sao `switchMap` không đủ ngăn mọi stale outcome đến từ source khác?

<details>
<summary>Đáp án bài C</summary>

Ba lỗi:

- `takeUntil(logoutRequested)` ở outer có thể **kết thúc Effect vĩnh viễn** sau lần logout đầu; E2 login lại không load được.
- `catchError` ở outer có thể complete stream sau HTTP error; Retry không còn được xử lý.
- `ordersLoadFailed` hardcode E1/r1, làm sai correlation của operation r2/E2, khiến reducer guard bỏ qua lỗi hoặc ghi sai state nếu guard yếu.

Skeleton đúng (cùng hợp đồng phần 11):

```ts
readonly load$ = createEffect(() =>
  this.actions$.pipe(
    ofType(ordersLoadRequested),
    withLatestFrom(
      this.store.select(ordersFeature.selectOrdersState)
    ),
    filter(([cmd, state]) =>
      state.phase === 'loading' &&
      state.session?.epoch === cmd.epoch &&
      state.pendingRequestId === cmd.requestId
    ),
    switchMap(([cmd]) =>
      defer(() => this.api.listMine()).pipe(
        map(orders => ordersLoadSucceeded({
          epoch: cmd.epoch,
          requestId: cmd.requestId,
          orders
        })),
        catchError((error: unknown) =>
          of(ordersLoadFailed({
            epoch: cmd.epoch,
            requestId: cmd.requestId,
            message: safeOrderError(error)
          }))
        ),
        takeUntil(this.actions$.pipe(
          ofType(logoutRequested, sessionEstablished)
        ))
      )
    )
  )
);
```

Ba tests tối thiểu:

1. **Error→Retry:** GET r1 503, request r2 cùng URL xuất hiện và thành công.
2. **Logout pending:** GET r1 chưa flush, Logout làm `req.cancelled=true` và state anonymous.
3. **Logout→E2:** E1 logout, `sessionEstablished(E2)` rồi Load(E2,r2) vẫn tạo GET; chứng minh outer Effect chưa complete.

Thêm test **Invalid epoch no GET** sẽ bảo vệ `withLatestFrom/filter`, và test **stale Succeeded(E1,r1)** sẽ bảo vệ reducer guard.

`switchMap` chỉ unsubscribe **inner Observable do Effect quản lý**; một source khác vẫn có thể dispatch Succeeded action. Reducer quyết định write authorization bằng epoch/requestId đang pending.

</details>

### Bài D — Kiểm DOM, session leakage và ranh giới backend

Tình huống độc lập:

- Session E1 đã established; user bấm Load.
- UI hiện loading; GET 200 trả ORD-101.
- User bấm Logout; UI phải chỉ còn “Chưa đăng nhập”.
- Sau đó user login E2 cùng userId, GET trả ORD-201.
- Một old outcome E1 xuất hiện; E2 vẫn chỉ hiển thị ORD-201.

**Yêu cầu:**

1. Kiểm component OnPush hiển thị loading, ready và signed-out.
2. Kiểm lệnh logout không làm HTTP GET mới.
3. Kiểm stale outcome E1 không xuất hiện trong DOM sau E2.
4. Nêu **hai việc** TestBed fake HTTP không chứng minh về backend auth.
5. Nếu logout xảy ra **trước** HTTP 200, assertion nào bổ sung?

<details>
<summary>Đáp án bài D</summary>

Một test component có thể sử dụng setup phần 26:

```ts
it('D: E1 ready -> Logout -> E2 ready, không lộ E1', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(sessionEstablished({
    userId: 'user-1', epoch: 'E1'
  }));

  const fixture = TestBed.createComponent(OrdersLabComponent);
  fixture.detectChanges();
  const el = fixture.nativeElement as HTMLElement;

  const loadButton = () =>
    el.querySelector('[data-testid="load"]') as HTMLButtonElement;

  loadButton().click();
  fixture.detectChanges();
  expect(el.querySelector('[role="status"]')).not.toBeNull();

  http.expectOne('/api/me/orders').flush([
    { id: 'ORD-101', total: 100, status: 'confirmed' }
  ]);
  fixture.detectChanges();

  expect(el.textContent).toContain('ORD-101');

  (el.querySelector('[data-testid="logout"]') as HTMLButtonElement)
    .click();
  fixture.detectChanges();

  expect(el.textContent).toContain('Chưa đăng nhập');
  expect(el.textContent).not.toContain('ORD-101');
  http.expectNone('/api/me/orders');

  store.dispatch(sessionEstablished({
    userId: 'user-1', epoch: 'E2'
  }));
  fixture.detectChanges();

  loadButton().click();
  http.expectOne('/api/me/orders').flush([
    { id: 'ORD-201', total: 200, status: 'pending' }
  ]);
  fixture.detectChanges();

  store.dispatch(ordersLoadSucceeded({
    epoch: 'E1',
    requestId: 'orders-1',
    orders: [
      { id: 'LEAK', total: 1, status: 'confirmed' }
    ]
  }));
  fixture.detectChanges();

  expect(el.textContent).toContain('ORD-201');
  expect(el.textContent).not.toContain('ORD-101');
  expect(el.textContent).not.toContain('LEAK');

  fixture.destroy();
});
```

`RequestIds` trong component phát `orders-1` ở lần đầu và `orders-2` ở lần thứ hai nếu dùng cùng instance; stale outcome E1 được bỏ vì session E2/phase ready không khớp. Để test **epoch guard mạnh hơn**, còn nên viết test khi E2 **đang loading và requestId cố tình trùng** như phần 21.

TestBed fake HTTP **không chứng minh** (a) backend revoke token/cookie sau logout và (b) backend từ chối user/tenant không có quyền truy cập. Cần auth/backend integration/contract tests.

Nếu logout xảy ra khi GET đang pending, assert thêm `req.cancelled===true` **trước khi** flush và `signed-out` không render list. Không dùng `fixture.destroy()` như vật thay thế cho logout khi Effect thuộc root injector.

</details>

## 31. Checklist tự đánh giá trước khi coi lab đạt

**Wiring**

- [ ] Dùng `provideStore()` và `provideState(ordersFeature)` thật?
- [ ] Dùng `provideEffects(OrdersEffects)` để runtime tự subscribe và dispatch outcome?
- [ ] Dùng `provideHttpClient()` trước `provideHttpClientTesting()`?
- [ ] Không dùng `MockStore` hoặc `provideMockActions` cho test cần chuỗi thật?
- [ ] Không subscribe Effect thủ công gây duplicate GET?
- [ ] TestBed được setup mới trước khi inject trong mỗi test?
- [ ] Test có `http.verify()` hoặc `verify({ignoreCancelled:true})` kèm assert cancel explicit?

**Transition**

- [ ] `anonymous` không tạo GET dù có stale LoadRequested?
- [ ] `sessionEstablished` đưa state về idle và không tự gọi HTTP?
- [ ] Dispatch Load chuyển loading **trước `flush`**?
- [ ] Pending ID/epoch ở Store khớp action input?
- [ ] HTTP 200 list → ready, danh sách đúng?
- [ ] HTTP 200 `[]` → ready rỗng, không phải error?
- [ ] HTTP 503 và status 0 tạo đúng error message an toàn?
- [ ] Raw HTTP error body không bị đưa vào Store/NgRx DevTools?
- [ ] Lỗi→Retry cùng endpoint phát GET mới, không bị deduplicate sai?
- [ ] Sau Retry, error được clear và Store ready đúng?
- [ ] Logout từ error/ready xóa session, orders, error và pending ID?

**Cancellation và session isolation**

- [ ] Logout khi GET còn pending làm `req.cancelled===true`?
- [ ] Stale Succeeded/Failed sau logout không hồi sinh dữ liệu?
- [ ] Phiên E2 cùng user nhưng epoch khác không nhận outcome E1?
- [ ] Reset có thể hủy request cả khi không có load mới?
- [ ] Logout không làm outer Effect complete: E2 load vẫn chạy?
- [ ] Lệnh Load sai epoch không gửi GET?
- [ ] Khi r2 thay r1 trong cùng panel, r1 cancel và chỉ r2 commit?
- [ ] Không gọi `flush` lên request đã canceled để giả một stale outcome?
- [ ] Phân biệt client unsubscribe với backend server rollback/auth revocation?

**Signals/DOM**

- [ ] Component chỉ đọc `Store.selectSignal`, không có writable copy orders thứ hai?
- [ ] OnPush template hiển thị loading, error role alert, ready và signed-out?
- [ ] DOM không còn danh sách/error phiên E1 sau Logout?
- [ ] Test DOM dùng `fixture.detectChanges`/`whenStable` đúng môi trường, không sleep tùy ý?
- [ ] Rời view/component destroy không bị nhầm là root Effect logout?
- [ ] Các test có data fixtures độc lập, không phụ thuộc thứ tự chạy?

**Giới hạn kết luận**

- [ ] Không tuyên bố TestBed mock HTTP đã test server permissions hay token revocation?
- [ ] Có backend contract tests riêng cho authenticated `/api/me/orders`?
- [ ] Có policy riêng cho mutation retry/idempotency nếu lab được mở rộng sang POST?
- [ ] Có test session/tenant generation nếu sản phẩm hỗ trợ switching/multi-tabs?
- [ ] Đã phân biệt readback Markdown, chạy unit/integration tests và Content QA là các bước khác nhau?

**Tóm tắt tiêu chuẩn hoàn thành:** Khi người học bấm tải, Store phải chuyển **loading trước HTTP**. HTTP 503 đưa State sang **error**, Retry cùng endpoint tạo **một GET mới**, response 200 đưa UI về **ready**. Logout xóa local snapshot **ngay**; nếu GET đang chờ, client hủy subscription; outcome từ E1 không được ghi vào E2. Bộ test phải chứng minh cả **state, HTTP cancellation và DOM**, thay vì chỉ kiểm kết quả cuối.

## 32. Tài liệu tham khảo

- [NgRx — Store](https://ngrx.io/guide/store): state, actions và reducer flow.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): `createReducer`, `on` và pure updates.
- [NgRx — Feature creators](https://ngrx.io/guide/store/feature-creators): `createFeature` và generated selectors.
- [NgRx — Effects](https://ngrx.io/guide/effects): action stream sau reducer, `createEffect`, `ofType` và đăng ký `provideEffects`.
- [NgRx — Store testing](https://ngrx.io/guide/store/testing): MockStore và giới hạn unit/integration.
- [NgRx — Effects testing](https://ngrx.io/guide/effects/testing): mock Actions/API khi test Effect riêng.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController.expectOne`, `flush`, `error`, `cancelled` và `verify`.
- [Angular — HttpClient](https://angular.dev/guide/http): HTTP Observable và request lifecycle.
- [Angular — Component testing](https://angular.dev/guide/testing/components-basics): TestBed, fixture và DOM assertions.
- [Angular — Signals](https://angular.dev/guide/signals): read Signals, derived state và OnPush.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`/`toObservable` và injection lifecycle khi cần.
- [RxJS — Observable](https://rxjs.dev/guide/observable): subscription, completion, error và teardown.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `withLatestFrom`, `catchError`, `takeUntil`, `defer`.

**Kết luận:** Integration test chất lượng không cố “đợi cho ứng dụng chạy xong”. Nó **điều khiển từng async boundary**, quan sát state đúng lúc, cố tình tạo lỗi, Retry và Logout, rồi xác nhận dữ liệu cũ không quay lại. Khi đường đi từ **action → reducer → Effect → HTTP → action → selector → DOM** có bằng chứng rõ ràng, bạn có thể thay đổi kiến trúc Signals/RxJS/NgRx mà vẫn bảo vệ được tính đúng đắn của trải nghiệm người dùng.



