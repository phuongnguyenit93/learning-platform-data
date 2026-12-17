# Tách side effect khỏi reducer và component

Người dùng mở trang chi tiết đơn hàng, ứng dụng cần gọi HTTP lấy thông tin, hiển thị trạng thái đang tải, xử lý lỗi và tránh kết quả của đơn A ghi đè đơn B khi họ chuyển nhanh giữa các URL. Nếu component vừa tự `subscribe` HTTP, vừa cập nhật mảng dữ liệu, tự bật/tắt spinner, ghi log và gọi Router, mọi thứ có thể chạy ở một màn hình nhỏ nhưng sẽ khó kiểm soát khi nhiều component cùng đọc và ghi dữ liệu.

**NgRx Effects** giúp đưa các tương tác **bất đồng bộ hoặc tác dụng phụ** ra khỏi reducer và giảm trách nhiệm điều phối của component. Component chuyển một **ý định** thành action. Reducer xác định **state mới bằng hàm thuần**. Effect quan sát actions, gọi API/timer/Router hoặc dịch vụ ngoài, rồi thường phát **action kết quả**. Selectors và Signals đưa state đã xử lý quay về giao diện.

Bài thuộc chương **NgRx Effects**, module `ANGULAR_REACTIVE_PROGRAMMING`. Mục tiêu chung của module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài này tập trung vào **ranh giới giữa component, reducer, Effect và data-access service**, thay vì đi sâu riêng một toán tử RxJS.

**Sau bài học, bạn sẽ có thể:**

- Nhận biết side effect, phân biệt với phép tính state thuần và thao tác UI cục bộ.
- Thiết kế luồng `Action → Reducer/Effect → Result Action → Selector → View`.
- Viết class Effect với `Actions`, `createEffect`, `ofType`, `inject`, HTTP gateway và action thành công/thất bại.
- Chọn `switchMap`, `exhaustMap`, `concatMap`, `mergeMap` theo **ngữ nghĩa nghiệp vụ**; không áp dụng một operator cho mọi command.
- Đặt `catchError`, `takeUntil` và retry đúng phạm vi để stream Effects không chết vì một lỗi.
- Dùng `store.selectSignal` với Angular OnPush, tránh tự sao chép state vào nhiều biến có thể ghi.
- Kiểm thử reducer, Effects và HTTP bằng Jasmine/TestBed/`HttpTestingController`, kể cả race condition.
- Giải thích lúc nào **không cần Effect** và lúc nào HTTP/Router thực sự cần một owner khác.

## 1. Trước tiên: side effect là gì?

Một hàm có **side effect** nếu hành vi của nó không chỉ tính và trả kết quả từ input; nó có thể đọc hoặc thay đổi một thứ ở bên ngoài phép tính.

| Hành vi | Thuần hay side effect? | Vì sao? |
|---|---|---|
| Tính tổng tiền từ `quantity × price` | Thuần | Cùng input cho cùng output |
| Lọc các đơn có `status='pending'` | Thuần | Không cần môi trường ngoài |
| Tạo object state mới bằng spread | Thuần nếu không đụng nguồn ngoài | Không thay đối tượng input |
| `HttpClient.get(...)` rồi nhận response | Side effect/I-O | Tương tác hệ thống ngoài; kết quả theo thời gian |
| Lưu vào `localStorage` | Side effect | Thay đổi browser storage |
| Gọi `router.navigate(...)` | Side effect | Thay đổi trạng thái điều hướng |
| Đọc `Date.now()` trong reducer | Nguồn không xác định | Output phụ thuộc đồng hồ ngoài action/state |
| Gọi `console.log`/telemetry trong reducer | Side effect | Ghi ra môi trường ngoài |
| Tạo UUID bằng `crypto.randomUUID()` | Không xác định | Phụ thuộc nguồn ngẫu nhiên |
| `Array.sort()` trên mảng của state | Mutation | Sửa input, phá bất biến |
| Đọc `state.load.kind` để render | Thuần | Chỉ đọc state |
| Focus một HTML input | Side effect DOM | Có thể phù hợp ở component/directive |

**Không phải mọi side effect đều phải đưa vào NgRx Effect.** Focus input và animation ngắn của một component có thể thuộc owner UI. Một HTTP search chỉ dùng trong một dialog độc lập có thể phù hợp với component-scoped facade. Effects đặc biệt hữu ích khi **side effect phát sinh từ actions chung và kết quả cần đi vào Store**.

### 1.1. State hiện tại khác lịch sử sự kiện

`state.order` lưu dữ liệu đơn đang được xem; `loadRequested` mô tả một **ý định tải**; `loadSucceeded` mô tả một **kết quả**. Nếu chỉ giữ `loading=true`, không thể biết ai yêu cầu tải ID nào và kết quả thuộc request nào.

```text
Ý định:        Order Detail Entered (A, r1)
                   |
               Side effect GET /orders/A
                   |
Kết quả:       Order Load Succeeded (A, r1, order)
                   |
Trạng thái:    detail.kind = ready, detail.order = A
```

Mô hình này giúp thay HTTP bằng fake trong test và giúp reducer từ chối một result lỗi thời khi ID đã đổi.

## 2. Ranh giới trách nhiệm: ai làm gì?

Một thiết kế tốt không chỉ “chuyển code HTTP sang file .effects.ts”. Nó tạo ra **hợp đồng rõ** giữa các tầng.

| Tầng | Nên đảm nhiệm | Không nên đảm nhiệm |
|---|---|---|
| Component | Nhận input/route event, dispatch intent, đọc selector/Signal, render, giữ UI state cục bộ | Tự duy trì bản sao toàn bộ Store; chạy request dùng chung thiếu owner |
| Action | Mô tả sự kiện/ý định và dữ liệu tối thiểu liên quan | Gọi API; mang token/secret để log |
| Reducer | Hàm thuần: `(state, action) → newState` | HTTP, Router, timer, random, mutation |
| Effect | Quan sát action, phối hợp I/O, cancellation/retry, phát result action | Trực tiếp mutate Store object; dùng để tính selector đơn giản |
| Gateway/API service | Chi tiết `HttpClient`, URL, body, DTO mapping | Quyết định tất cả UI rendering; dispatch hàng loạt action không có contract |
| Selector | Dẫn xuất read model thuần từ state | Tự tải dữ liệu, ghi state, navigate |
| Backend | Dữ liệu có thẩm quyền, quyền truy cập, commit, idempotency khi cần | Dựa vào client guard để bảo mật |

### 2.1. Luồng một chiều có thể quan sát

```mermaid
flowchart TD
  UI["Angular Component / User / Route"] --> A["dispatch typed Action"]
  A --> R["NgRx Reducer: pure state transition"]
  R --> S["NgRx Store state"]
  A --> E["NgRx Effect: Actions + RxJS"]
  E --> G["Gateway / HttpClient / Router"]
  G --> E
  E --> AR["Success / Failure Action"]
  AR --> R
  S --> SEL["Selector"]
  SEL --> SIG["selectSignal / AsyncPipe"]
  SIG --> UI
```

**Hai nhánh xuất phát từ action**: reducer có thể cập nhật `loading` ngay, trong khi Effect gọi HTTP. Khi HTTP trả, Effect dispatch một action kết quả và reducer quyết định state cuối. Không cần để Effect gọi `store.setState(...)` — đó không phải API chuyển đổi state chính của NgRx Store action-based.

### 2.2. Nếu chỉ tính `isLoading` từ `load.kind`?

Không dùng Effect cho việc đó:

```ts
export const selectIsLoading = createSelector(
  ordersFeature.selectDetail,
  detail => detail.kind === 'loading'
);
```

Đây là phép dẫn xuất thuần từ state. Gọi HTTP là I/O; tính boolean để render là selector hoặc Angular `computed`. **Phân biệt nguồn dữ liệu ngoài và phép biến đổi state bên trong.**

## 3. Tình huống xuyên suốt: trang chi tiết đơn hàng

Giả định ứng dụng có URL `/orders/:id`:

- Vào `/orders/A` → muốn tải A.
- Trong lúc GET A đang chờ, vào `/orders/B` → kết quả A **không được** hiển thị trên route B.
- Server trả 404 → UI hiển thị “không tìm thấy”, không nói sai rằng ID không hợp lệ.
- Mạng lỗi → UI có nút thử lại.
- Rời trang giữa chừng → dừng request đang thuộc view nếu có thể.
- Quay lại → request mới có ID tương quan riêng, không dùng success cũ.
- Một tác vụ lưu đơn hàng quan trọng có thể có policy concurrency **khác** GET chi tiết.

### 3.1. Định nghĩa state bằng discriminated union

```ts
// orders.model.ts
export interface Order {
  id: string;
  status: 'pending' | 'confirmed';
  amount: number;
}

export type DetailState =
  | { kind: 'idle' }
  | { kind: 'loading'; orderId: string; requestId: string }
  | { kind: 'ready'; orderId: string; requestId: string; order: Order }
  | { kind: 'not-found'; orderId: string; requestId: string }
  | { kind: 'error'; orderId: string; requestId: string; message: string };

export interface OrdersState {
  detail: DetailState;
}

export const initialOrdersState: OrdersState = {
  detail: { kind: 'idle' }
};
```

Nhờ union, không có tổ hợp mơ hồ `isLoading=true` đồng thời `hasError=true` mà không biết cờ nào ưu tiên. Mỗi state có đủ ID để đối chiếu request đã sinh ra nó.

**Giới hạn có chủ đích:** state này chỉ dành cho **một detail view hiện hành**. Nếu ứng dụng tải nhiều đơn song song, phải dùng keyed state theo `orderId/requestId`; một `switchMap` chung sẽ không đáp ứng yêu cầu.

## 4. Thiết kế actions: ý định khác kết quả

Tên action nên cho biết **nguồn phát và việc đã xảy ra**. Với một feature detail:

```ts
// orders.actions.ts
import { createAction, props } from '@ngrx/store';
import { Order } from './orders.model';

export const detailLoadRequested = createAction(
  '[Orders Detail] Load Requested',
  props<{ orderId: string; requestId: string }>()
);

export const detailLoadSucceeded = createAction(
  '[Orders API] Detail Load Succeeded',
  props<{ orderId: string; requestId: string; order: Order }>()
);

export const detailNotFound = createAction(
  '[Orders API] Detail Not Found',
  props<{ orderId: string; requestId: string }>()
);

export const detailLoadFailed = createAction(
  '[Orders API] Detail Load Failed',
  props<{ orderId: string; requestId: string; message: string }>()
);

export const detailClosed = createAction(
  '[Orders Detail] Closed'
);

export const ordersSessionEnded = createAction(
  '[Session] Orders Session Ended'
);
```

**Tại sao cần `requestId`?**

Giả sử A được yêu cầu với `r1`, sau đó B với `r2`. Một result cũ `loadSucceeded(A,r1)` phải bị loại dù nó đến qua một Effect khác hoặc cache không thể unsubscribe. Khi user quay lại A với `r3`, result `(A,r1)` cũng không được ghi đè. Chỉ so `orderId` chưa đủ khi **cùng ID được yêu cầu nhiều lượt**.

`requestId` có thể là ID tăng dần trong scope của ứng dụng hoặc UUID. Nó dành để tương quan lượt và không tự là credential hay bằng chứng backend đã commit. Nếu cần trace xuyên hệ thống, thiết kế `correlationId`/trace context rõ ràng riêng.

### 4.1. Không nhét ngoại lệ HTTP thô vào action công khai

```ts
// Tránh mặc định:
props<{ error: unknown; fullResponse: unknown }>();
```

Actions có thể được ghi bởi DevTools/telemetry. Raw error có thể mang URL, nội dung body hoặc dữ liệu nhạy cảm. Ưu tiên **mã lỗi hoặc thông báo an toàn đã chuẩn hóa**; kiểm soát logging, redaction và retention.

### 4.2. Không dispatch “Success” trước khi HTTP thành công

Một `detailLoadRequested` chỉ là **ý định**. Reducer có thể lập tức chuyển sang `loading`. Nhưng không phát `detailLoadSucceeded` cho tới khi API trả kết quả đáp ứng contract.

Tương tự, một action `saveRequested` không chứng minh đơn đã lưu; backend mới xác nhận commit. Nếu cần audit “ai sửa đơn”, audit thuộc backend, không nằm ở lịch sử action của trình duyệt.

## 5. Reducer thuần: ghi state bằng action, không gọi API

NgRx `createFeature` giúp đóng gói feature reducer và sinh selectors nền.

```ts
// orders.reducer.ts
import { createFeature, createReducer, on } from '@ngrx/store';
import {
  detailClosed, detailLoadFailed, detailLoadRequested,
  detailLoadSucceeded, detailNotFound, ordersSessionEnded
} from './orders.actions';
import {
  OrdersState, initialOrdersState
} from './orders.model';

function isPending(
  state: OrdersState,
  orderId: string,
  requestId: string
): boolean {
  const detail = state.detail;
  return detail.kind === 'loading' &&
         detail.orderId === orderId &&
         detail.requestId === requestId;
}

export const ordersFeature = createFeature({
  name: 'orders',
  reducer: createReducer(
    initialOrdersState,

    on(detailLoadRequested, (state, { orderId, requestId }) => ({
      ...state,
      detail: { kind: 'loading' as const, orderId, requestId }
    })),

    on(detailLoadSucceeded, (state, { orderId, requestId, order }) =>
      isPending(state, orderId, requestId)
        ? {
            ...state,
            detail: {
              kind: 'ready' as const, orderId, requestId, order
            }
          }
        : state
    ),

    on(detailNotFound, (state, { orderId, requestId }) =>
      isPending(state, orderId, requestId)
        ? {
            ...state,
            detail: {
              kind: 'not-found' as const, orderId, requestId
            }
          }
        : state
    ),

    on(detailLoadFailed, (state, { orderId, requestId, message }) =>
      isPending(state, orderId, requestId)
        ? {
            ...state,
            detail: {
              kind: 'error' as const, orderId, requestId, message
            }
          }
        : state
    ),

    on(detailClosed, ordersSessionEnded, state => ({
      ...state,
      detail: { kind: 'idle' as const }
    }))
  )
});
```

**Đây là nơi duy nhất quyết định result nào được commit.** Cả `switchMap` trong Effect lẫn `HttpClient` cancellation đều là lớp bảo vệ ở đường I/O; reducer còn kiểm `orderId + requestId` tại ranh giới state.

### 5.1. Vì sao reducer phải thuần?

Một reducer được gọi khi Store xử lý action. Nó có thể được test chỉ bằng:

```ts
const next = ordersFeature.reducer(
  initialOrdersState,
  detailLoadRequested({ orderId: 'A', requestId: 'r1' })
);

console.log(next.detail.kind); // 'loading'
```

Nếu reducer tự gọi HTTP:

```ts
// SAI về kiến trúc:
on(detailLoadRequested, (state, action) => {
  http.get('/api/orders/' + action.orderId)
      .subscribe(order => /* mutate state */);
  return state;
});
```

thì có nhiều vấn đề: reducer trả state trước khi HTTP hoàn tất, side effect có thể chạy lại khi debug/replay, không có ranh giới cancellation, khó fake dependency và rất khó chứng minh tính bất biến.

### 5.2. Không tạo request ID ngay trong reducer

```ts
// KHÔNG nên:
on(detailLoadRequested, state => ({
  ...state,
  requestId: crypto.randomUUID()
}));
```

Reducer phụ thuộc random sẽ không còn deterministic khi cùng state/action được tính lại. ID, timestamp và context nên được chuẩn bị **ở event boundary** (component/facade/effect phù hợp) rồi truyền bằng action.

## 6. Gateway chuyên trách HTTP và phép chuyển đổi DTO

Effect nên điều phối workflow, nhưng không cần chứa toàn bộ chi tiết endpoint, headers, định dạng response. Một injectable gateway giúp mock/test và bảo vệ ranh giới dữ liệu.

```ts
// orders.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Order } from './orders.model';

@Injectable({ providedIn: 'root' })
export class OrdersApi {
  private readonly http = inject(HttpClient);

  getById(id: string): Observable<Order> {
    return this.http.get<Order>(
      '/api/orders/' + encodeURIComponent(id)
    );
  }
}
```

**Tại sao không `subscribe` tại đây?** `HttpClient.get` trả một cold Observable: subscription thuộc Effect/consumer; khi `switchMap` hoặc `takeUntil` unsubscribe, HTTP client có cơ hội abort request phía client. Nếu gateway tự subscribe rồi trả `void`, Effect không còn quản lý vòng đời đó.

Nếu API trả DTO khác domain model, map/validate ở adapter/service; không dùng reducer để đoán kiểu dữ liệu runtime. Backend vẫn xác thực quyền và ownership, dù frontend có route guard.

### 6.1. Một dependency dễ thay thế trong unit test

Với gateway là class token, TestBed có thể:

```ts
{ provide: OrdersApi, useValue: fakeOrdersApi }
```

Fake có thể trả `Subject<Order>` do test điều khiển, không gọi mạng thật. Đây là **seam** dễ kiểm thử. Nếu nhiều API implementations cần cùng interface, cân nhắc `InjectionToken` với contract rõ thay vì hardcode một HTTP adapter ở mọi effect.

## 7. Effect đầu tiên: `Actions` + `ofType` + `createEffect`

Trong NgRx Store action-based, Effect được đăng ký để quan sát stream actions và phát kết quả. Class Effect được tạo bởi DI.

```ts
// orders.effects.ts
import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, map, of, switchMap, takeUntil
} from 'rxjs';
import { OrdersApi } from './orders.api';
import {
  detailClosed, detailLoadFailed, detailLoadRequested,
  detailLoadSucceeded, detailNotFound, ordersSessionEnded
} from './orders.actions';

@Injectable()
export class OrdersEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(OrdersApi);

  readonly loadDetail$ = createEffect(() =>
    this.actions$.pipe(
      ofType(detailLoadRequested),
      switchMap(({ orderId, requestId }) =>
        this.api.getById(orderId).pipe(
          map(order => detailLoadSucceeded({
            orderId, requestId, order
          })),
          catchError((error: unknown) => {
            if (error instanceof HttpErrorResponse &&
                error.status === 404) {
              return of(detailNotFound({ orderId, requestId }));
            }

            return of(detailLoadFailed({
              orderId, requestId,
              message: 'Không tải được đơn hàng. Hãy thử lại.'
            }));
          }),

          // Rời detail hoặc đổi session: hủy GET đang chờ.
          takeUntil(this.actions$.pipe(
            ofType(detailClosed, ordersSessionEnded)
          ))
        )
      )
    )
  );
}
```

**Giải thích theo từng bước:**

1. `Actions` là stream actions của hệ thống NgRx, không phải mọi callback DOM.
2. `ofType(detailLoadRequested)` lọc đúng những action yêu cầu tải detail.
3. `switchMap` nhận action mới và unsubscribe request của action trước: đúng yêu cầu **một detail hiện hành**.
4. `api.getById(orderId)` tạo Observable GET, Effect giữ ownership subscription.
5. `map` chuyển giá trị API thành **action thành công**.
6. `catchError` chuyển lỗi HTTP thành **action thất bại có kiểu**, phân biệt 404 với network/500.
7. `takeUntil` nằm **trong inner**, nên dừng GET khi trang đóng, nhưng không làm stream Effect ngừng nghe lần mở trang kế tiếp.
8. NgRx dispatch action result do Effect emit; reducer nhận và cập nhật Store.

### 7.1. `ofType` không tự gọi API

`ofType` chỉ chọn loại action từ `Actions`; side effect bắt đầu **khi pipeline nhận action và subscribe inner HTTP**. Việc tự dispatch một `detailLoadRequested` sẽ được NgRx xử lý qua reducer, Effect và các thành phần được đăng ký phù hợp.

### 7.2. `createEffect` có dispatch mặc định

Với `createEffect(() => action$)`, NgRx mặc định kỳ vọng stream **phát actions hợp lệ** để dispatch. Trong ví dụ, `map/catchError` đều trả action object. Không return `Order` hoặc `boolean` từ Effect đang dispatch:

```ts
// KHÔNG đúng cho dispatching effect:
createEffect(() =>
  actions$.pipe(
    ofType(detailLoadRequested),
    switchMap(action => api.getById(action.orderId))
    // Stream phát Order trực tiếp, không phải NgRx Action.
  )
);
```

Một Effect cần làm navigation/logging mà không phát action sẽ dùng `{ dispatch: false }` theo policy ở phần sau.

### 7.3. Không `subscribe` thủ công bên trong dispatching effect

```ts
// SAI: nested subscribe khiến ownership, lỗi và hủy khó kiểm soát.
createEffect(() =>
  actions$.pipe(
    ofType(detailLoadRequested),
    tap(action => {
      api.getById(action.orderId).subscribe(order => {
        store.dispatch(detailLoadSucceeded({
          orderId: action.orderId,
          requestId: action.requestId,
          order
        }));
      });
    })
  )
);
```

Ngoài nguy cơ tạo stream phát chính input action nếu thiếu `dispatch:false`, nested subscription ở `tap` không được outer `switchMap` quản lý. Hãy **return inner Observable** rồi `map` thành action. Manual subscribe chỉ phù hợp khi bạn thực sự đang tự xây boundary có teardown và không mong NgRx quản lý result action, nhưng đó không phải mẫu Effect chuẩn cho HTTP.

## 8. Đăng ký root Store và Effects đúng scope

Trong Angular standalone, cấu hình tối thiểu có thể là:

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { ordersFeature } from './orders.reducer';
import { OrdersEffects } from './orders.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(ordersFeature),
    provideEffects(OrdersEffects)
  ]
};
```

Trong dự án thực tế, root Store có thể đã được khởi tạo nơi khác. Không thêm `provideStore()` lần nữa trong feature nếu chỉ cần đăng ký một slice; dùng `provideState` theo scope. NgRx hỗ trợ đặt `provideState`/`provideEffects` tại route để lazy load khi vào feature.

### 8.1. Root Effects và route Effects có vòng đời khác nhau

| Vị trí provider | Đặc tính | Khi nên dùng |
|---|---|---|
| Root | Được đăng ký theo vòng đời root app | Session/auth, thông báo chung, job toàn ứng dụng |
| Route/feature | Được cấp theo route injector, có thể lazy | Lấy dữ liệu/điều phối dành riêng feature |
| Component-local facade | Không phải NgRx Effect; sống theo component injector | Tác vụ UI cục bộ, form đơn lẻ |

**Quan trọng:** rời route **không chắc chắn** destroy ngay route injector, vì Router có thể giữ/reuse injector. Do đó action `detailClosed`/`ordersSessionEnded` và cancellation trong inner vẫn có giá trị ngay cả khi Effects được cung cấp ở route.

Không tự kết luận “component bị destroy ⇒ reducer/effect route chắc chắn bị unregister”. Nếu cần chứng minh việc tháo providers, test riêng theo Angular/NgRx version và chính sách Router reuse.

### 8.2. Khi feature chưa đăng ký

Một global header không nên đọc selector `ordersFeature.selectDetail` trước khi lazy feature được đăng ký nếu slice đó chưa tồn tại. Nếu global UI phải luôn có số đơn chờ, nên có summary state/service root rõ ràng, không dựa vào một Effect chỉ đăng ký khi user từng ghé Orders.

## 9. Angular component mỏng: dispatch intent, đọc Signal

Component detail chỉ cần:

- Lắng nghe `ActivatedRoute.paramMap` để biết ID được mở.
- Kiểm input URL, không gửi `/api/orders/null`.
- Dispatch `detailLoadRequested` với ID và request ID.
- Render state đã được reducer commit qua `store.selectSignal`.
- Dispatch `detailClosed` khi **owner detail thực sự kết thúc**.

### 9.1. Request ID generator có thể test

```ts
// request-id.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestIdService {
  private next = 0;

  create(): string {
    this.next += 1;
    return 'detail-' + this.next;
  }
}
```

Ví dụ chỉ cần uniqueness trong một app instance, không phải ID có giá trị bảo mật hoặc phân tán. Với tracing xuyên tab/backend, dùng một generator phù hợp hơn và inject vào code thay vì gọi random trong reducer.

### 9.2. Component OnPush hoàn chỉnh

```ts
// orders-detail.page.ts
import {
  ChangeDetectionStrategy, Component, DestroyRef, inject
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import { distinctUntilChanged, map } from 'rxjs';
import {
  detailClosed, detailLoadRequested
} from './orders.actions';
import { ordersFeature } from './orders.reducer';
import { RequestIdService } from './request-id.service';

function parseOrderId(raw: string | null): string | null {
  if (raw === null) return null;
  return /^[A-Za-z0-9-]+$/.test(raw) ? raw : null;
}

@Component({
  selector: 'app-orders-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (detail(); as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Chọn đơn hàng để xem.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải đơn {{ vm.orderId }}...</p>
        }
        @case ('ready') {
          <h1>Đơn {{ vm.order.id }}</h1>
          <p>Giá trị: {{ vm.order.amount }}</p>
        }
        @case ('not-found') {
          <p>Không tìm thấy đơn {{ vm.orderId }}.</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
          <button type="button" (click)="retry()">Thử lại</button>
        }
      }
    }
  `
})
export class OrdersDetailPage {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIdService);
  private readonly destroyRef = inject(DestroyRef);
  private currentId: string | null = null;

  readonly detail = this.store.selectSignal(
    ordersFeature.selectDetail
  );

  constructor() {
    this.route.paramMap.pipe(
      map(params => parseOrderId(params.get('id'))),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(id => {
      this.currentId = id;

      if (id === null) {
        this.store.dispatch(detailClosed());
        return;
      }

      this.request(id);
    });

    this.destroyRef.onDestroy(() => {
      this.store.dispatch(detailClosed());
    });
  }

  retry(): void {
    if (this.currentId !== null) {
      this.request(this.currentId);
    }
  }

  private request(orderId: string): void {
    this.store.dispatch(detailLoadRequested({
      orderId,
      requestId: this.ids.create()
    }));
  }
}
```

Đây là **đường đi hợp lệ của một detail state thuộc component**. Nếu một custom `RouteReuseStrategy` detach component mà không destroy, `DestroyRef.onDestroy` chưa chạy: muốn dừng request ngay khi view bị ẩn, cần owner/activation signal khác. Không dispatch `detailClosed` từ mọi `NavigationStart` vì guard có thể từ chối điều hướng và trang vẫn hiện.

**Giả định:** ứng dụng đăng ký `OrdersEffects`/`ordersFeature` và `HttpClient` trong injector phù hợp; route đã có chính sách xử lý ID sai (guard redirect hoặc hiển thị lỗi). Nhánh invalid ở component đang đưa state về `idle`, không tự thông báo URL sai; nếu UX muốn hiển thị lỗi cụ thể, thêm một state/action `invalid` hoặc guard có redirect rõ.

### 9.3. Vì sao không subscribe Store rồi gán một biến local?

```ts
// Dễ tạo thêm nguồn state writable ngoài ý muốn:
this.store.select(selectDetail).subscribe(detail => {
  this.detail = detail;
});
```

`store.selectSignal(...)` cung cấp Signal đọc từ Store cho template OnPush. Không cần quản lý subscription thủ công chỉ để sao chép state. Với màn hình cần RxJS kết hợp thêm Router/form events, `store.select(...)` + `AsyncPipe` hoặc `toSignal` có thể phù hợp; nhưng business state vẫn thuộc Store.

## 10. Concurrency: chọn operator theo nghiệp vụ, không theo thói quen

NgRx Effects dùng RxJS higher-order operators. Chúng kiểm **lúc nào và bao nhiêu inner Observable hoạt động**.

| Operator | Khi action mới đến lúc inner cũ chưa xong | Bài toán phù hợp | Rủi ro nếu chọn sai |
|---|---|---|---|
| `switchMap` | Unsubscribe inner cũ, subscribe inner mới | Live search, detail chỉ cần ID hiện hành | Hủy consumer của command quan trọng |
| `exhaustMap` | Bỏ action mới cho đến khi inner hiện tại hoàn tất | Chặn submit trùng, login không muốn overlap | Bỏ luôn action mới quan trọng |
| `concatMap` | Xếp hàng, thực hiện lần lượt | Ghi tuần tự, thứ tự là hợp đồng | Queue chậm/lớn, action cũ vẫn chạy |
| `mergeMap` | Cho phép nhiều inner chạy đồng thời | Tác vụ độc lập nhiều ID, telemetry theo policy | Kết quả có thể về sai thứ tự, cần keyed state |

### 10.1. `switchMap`: “chỉ detail mới nhất được xem”

```text
t0: loadRequested(A,r1) ───── GET A pending
t1: loadRequested(B,r2) ───── GET A unsubscribe
                             GET B pending
t2: Response A đến ───────── không phát tới Effect cũ
t3: Response B đến ───────── loadSucceeded(B,r2)
```

Trong ví dụ xuyên suốt, `switchMap` phù hợp vì chỉ có **một chi tiết đơn hiện hành**. Nó không đủ nếu dashboard cần tải độc lập A và B để so sánh — khi đó cần keyed load state và `mergeMap`/grouped concurrency.

### 10.2. `exhaustMap`: tránh gửi form trùng

```ts
import { exhaustMap } from 'rxjs';

readonly save$ = createEffect(() =>
  this.actions$.pipe(
    ofType(saveRequested),
    exhaustMap(action =>
      this.api.save(action.orderId, action.changes).pipe(
        map(order => saveSucceeded({
          orderId: action.orderId, order
        })),
        catchError(() => of(saveFailed({
          orderId: action.orderId,
          message: 'Lưu thất bại'
        })))
      )
    )
  )
);
```

Đoạn code **minh họa riêng**: `saveRequested/saveSucceeded/saveFailed`, `api.save` cần được định nghĩa theo contract của feature save. Nó diễn tả policy “khi một lượt save đang chạy thì **bỏ** mọi save mới”.

**Nhưng** một `exhaustMap` toàn cục cũng bỏ save của **đơn B** khi đơn A đang lưu. Nếu yêu cầu cho phép A/B lưu độc lập, cần điều phối theo key hoặc `mergeMap` kèm operation state theo ID. Không sao chép mẫu mà không xác nhận policy.

### 10.3. `concatMap`: giữ thứ tự command

```ts
readonly appendHistory$ = createEffect(() =>
  this.actions$.pipe(
    ofType(historyAppendRequested),
    concatMap(action =>
      this.api.appendHistory(action.entry).pipe(
        map(result => historyAppendSucceeded({
          entryId: result.id
        })),
        catchError(() =>
          of(historyAppendFailed({ entryId: action.entry.id }))
        )
      )
    )
  )
);
```

Đây là mẫu **minh họa** với actions/gateway của tính năng History độc lập. `concatMap` giữ thứ tự **subscription inner** theo action đến, không tự bảo đảm backend commit đúng trong các tác vụ chạy ngoài pipeline; cần API/idempotency contract nếu ordering là yêu cầu trọng yếu.

### 10.4. `mergeMap`: tác vụ độc lập, không overwrite một slot

```ts
readonly loadMany$ = createEffect(() =>
  this.actions$.pipe(
    ofType(loadTileRequested),
    mergeMap(({ tileId }) =>
      this.api.loadTile(tileId).pipe(
        map(tile => loadTileSucceeded({ tileId, tile })),
        catchError(() =>
          of(loadTileFailed({ tileId }))
        )
      )
    )
  )
);
```

Nếu dùng `mergeMap`, reducer nên lưu theo key như `tilesById[tileId]` và `loadingById[tileId]`, không dùng một `currentTile` writable chung. Giới hạn concurrency nếu nguồn action có thể tạo vô hạn request; RxJS `mergeMap(project, concurrent)` có option kiểm số inner đồng thời.

### 10.5. `switchMap` không hủy được commit backend đã xảy ra

Unsubscribe một GET của `HttpClient` có thể abort network phía client. Nhưng với POST thanh toán hoặc lệnh sửa dữ liệu, **ngừng quan sát không đồng nghĩa rollback**. Chọn operator theo khả năng hủy thật và nghiệp vụ, không theo tên “switch” có vẻ tiện.

## 11. `catchError` phải đặt ở đúng tầng

Đây là một lỗi lớn khiến người dùng nói: “Sau một lần API thất bại, bấm thử lại không còn chạy nữa.”

### 11.1. Mẫu sai: bắt lỗi ngoài cùng rồi trả một action

```ts
// SAI cho Effect cần hoạt động lâu dài sau các lần error.
readonly broken$ = createEffect(() =>
  this.actions$.pipe(
    ofType(detailLoadRequested),
    switchMap(action => this.api.getById(action.orderId)),
    map(order => someLoadedAction({ order })),
    catchError(() => of(someFailedAction()))
  )
);
```

Sau lỗi đầu tiên, `catchError` thay **toàn bộ output của outer actions pipeline** bằng `of(failedAction)`. Observable thay thế emit rồi complete; subscription vào `Actions` không tiếp tục theo cách mong muốn.

### 11.2. Mẫu đúng: bắt lỗi bên trong mỗi HTTP

```ts
readonly load$ = createEffect(() =>
  this.actions$.pipe(
    ofType(detailLoadRequested),
    switchMap(({ orderId, requestId }) =>
      this.api.getById(orderId).pipe(
        map(order => detailLoadSucceeded({
          orderId, requestId, order
        })),
        catchError(() => of(detailLoadFailed({
          orderId, requestId,
          message: 'Lỗi tải đơn'
        })))
      )
    )
  )
);
```

Một HTTP lỗi chỉ kết thúc **inner request đó** bằng một action failure. Outer Effect tiếp tục quan sát `detailLoadRequested` kế tiếp.

### 11.3. Error handler mặc định của NgRx không thay xử lý nghiệp vụ

Một số phiên bản/cấu hình NgRx Effects có cơ chế xử lý lỗi stream Effect và resubscribe có giới hạn. **Không nên dựa vào đó để quản lý HTTP failure thông thường.** Nếu request trả 404 hoặc 503, ứng dụng vẫn cần action lỗi có ý nghĩa để reducer/UI nhận biết và retry đúng.

### 11.4. Catch error không phải “mọi lỗi trả mảng rỗng”

```ts
// Rủi ro che lỗi:
catchError(() => of(productsLoaded({ items: [] })))
```

Khi server 500, trả “Loaded([])” làm UI hiểu “không có sản phẩm” thay vì “không thể tải”. Dùng `LoadFailed` hoặc union state `error`, chỉ trả empty khi **đó là dữ liệu nghiệp vụ hợp lệ**.

## 12. Hủy request khi view không còn owner

Người dùng rời `/orders/A` khi GET còn pending. Ta muốn request không tiếp tục cập nhật view và có cơ hội abort phía client.

```ts
switchMap(action =>
  api.getById(action.orderId).pipe(
    // ...map/catchError...
    takeUntil(actions$.pipe(ofType(detailClosed)))
  )
)
```

### 12.1. Vì sao `takeUntil` ở inner?

```ts
// Đừng đặt ngoài cùng nếu Effect phải phục vụ lần mở trang kế tiếp:
actions$.pipe(
  ofType(detailLoadRequested),
  switchMap(action => api.getById(action.orderId)),
  takeUntil(actions$.pipe(ofType(detailClosed)))
);
```

Nếu Effect instance vẫn được đăng ký, lần `detailClosed` đầu **complete toàn bộ Effect stream**. Lần sau mở lại trang và dispatch `detailLoadRequested` mới có thể không còn ai nghe. Đặt `takeUntil` trong inner chỉ hủy GET của lượt đang chạy, giữ outer Effects hoạt động.

### 12.2. `takeUntil` phản ứng với emission, không phải complete trống

`takeUntil(notifier$)` hủy khi notifier **phát `next`**. Một Subject chỉ `complete()` mà không phát next không tự làm source bị hủy. Stream `Actions` có emission `detailClosed` nên notifier trong ví dụ hoạt động.

### 12.3. Cẩn thận với scope của `detailClosed`

Nếu có hai detail panes cùng mở hoặc một route B được tạo trước khi owner A phát `detailClosed`, một action `detailClosed` **không có ID** có thể hủy tất cả GET của cả A/B. Mẫu đang giả định **một detail owner duy nhất**. Với nhiều owner, đặt `ownerId/requestId` vào action đóng và filter cancellation theo khóa phù hợp.

### 12.4. Route navigation bị hủy không phải là “view đã đóng”

Một `NavigationStart` có thể bị `CanDeactivate` từ chối. Nếu dispatch `detailClosed` ngay lúc bắt đầu điều hướng, có thể hủy GET và xóa data của trang vẫn đang hiển thị. Với component owner bình thường, dọn khi component thật sự destroy; với custom route reuse/detach, dùng cơ chế activation/deactivation do feature định nghĩa.

## 13. Retry: thao tác của người dùng hay chính sách tự động?

Có ít nhất hai kiểu retry:

1. **Retry theo ý định người dùng:** người dùng bấm “Thử lại”, component dispatch `detailLoadRequested` với **requestId mới**.
2. **Retry tự động trong request:** Effect dùng `retry` trong inner khi error thuộc loại có thể retry.

### 13.1. User retry luôn phải còn hoạt động

Trong component mẫu:

```ts
retry(): void {
  if (this.currentId !== null) {
    this.request(this.currentId); // Tạo requestId mới.
  }
}
```

Sau `detailLoadFailed`, reducer về `error`. Bấm retry phát action mới; `switchMap` tạo GET mới. Điều này phụ thuộc `catchError` không làm chết outer Effect.

### 13.2. Retry tự động có giới hạn

```ts
import { retry } from 'rxjs';

return api.getById(orderId).pipe(
  retry({
    count: 2,
    delay: (error, retryCount) => {
      // Ví dụ chính sách đơn giản; production nên phân loại lỗi.
      return timer(200 * retryCount);
    }
  }),
  map(order => detailLoadSucceeded({
    orderId, requestId, order
  })),
  catchError(() => of(detailLoadFailed({
    orderId, requestId, message: 'Không tải được đơn'
  })))
);
```

Đoạn minh họa cần import `timer` từ `rxjs`; đặt trong inner `switchMap` để khi ID đổi hoặc view đóng, cả chuỗi retry/delay cũng bị hủy theo subscription. Không retry vô hạn và không tự động retry mutation thiếu idempotency.

### 13.3. Không coi mọi lỗi là tạm thời

- 404 “không có đơn”: thường không retry ngay cùng ID.
- 401/403: yêu cầu xử lý auth/permission phù hợp.
- 500/503 hoặc mất mạng: có thể retry với backoff có giới hạn.
- Timeout: có thể cần hành vi riêng, không kết luận backend chưa xử lý request.
- 409 conflict khi save: thường cần refresh/merge, không gửi lại command y nguyên vô hạn.

Retry thuộc **policy nghiệp vụ và data-access**, không phải mặc định của Effect.

## 14. Effect chỉ làm side effect mà không dispatch action

Không phải mọi Effect đều cần phát action. Ví dụ sau khi save thành công, app có thể điều hướng sang trang chi tiết.

```ts
// Ví dụ tách biệt: đã định nghĩa saveSucceeded({ orderId }).
import { Router } from '@angular/router';
import { tap } from 'rxjs';

@Injectable()
export class NavigationEffects {
  private readonly actions$ = inject(Actions);
  private readonly router = inject(Router);

  readonly openSavedOrder$ = createEffect(() =>
    this.actions$.pipe(
      ofType(saveSucceeded),
      tap(({ orderId }) => {
        void this.router.navigate(['/orders', orderId])
          .catch(() => {
            // Ghi lỗi qua telemetry an toàn nếu cần.
          });
      })
    ),
    { dispatch: false }
  );
}
```

`dispatch: false` nói với NgRx **không dispatch output emission** của stream như một action mới. Nếu quên, stream `tap` vẫn phát lại `saveSucceeded`, có nguy cơ vòng lặp dispatch.

**Tuy vậy:** một lời gọi `router.navigate` trả `Promise<boolean>`. `false` có thể nghĩa điều hướng không được chấp nhận (ví dụ guard từ chối), không nhất thiết throw. Nếu nghiệp vụ cần phản ứng với kết quả navigation, hãy xử lý Promise/Observable và định nghĩa action kết quả hoặc notification rõ ràng, không nuốt hết mọi outcome.

### 14.1. Logging/telemetry Effect

Một Effect non-dispatch có thể ghi một event audit/tracing **không nhạy cảm** khi action quan trọng xảy ra:

```ts
readonly logOrderOpened$ = createEffect(() =>
  this.actions$.pipe(
    ofType(detailLoadRequested),
    tap(({ orderId, requestId }) => {
      // telemetry.record({ name: 'order.detail.requested', ... });
    })
  ),
  { dispatch: false }
);
```

**Không** log toàn bộ action vì có thể chứa PII/secret. Và DevTools/telemetry frontend **không thay** audit nghiệp vụ backend: một action được dispatch không chứng minh server đã commit.

### 14.2. Khi nào navigation ở component tốt hơn?

Nếu navigation chỉ là phản ứng trực tiếp cho nút “Quay lại” trong một component, `routerLink` hoặc component handler có thể đơn giản và đúng owner hơn. Navigation Effect đáng cân nhắc khi nó thực sự là **hậu quả của action nghiệp vụ dùng chung**, ví dụ save succeeded từ nhiều màn hình.

## 15. Tách API gateway giúp Effect không phình to

Một Effect có thể dần chứa:

- Endpoint, query params, token.
- Mapping DTO và normalize data.
- Logic kiểm status HTTP.
- Retry/backoff.
- Loading/timeout.
- Navigation.
- Store selectors.
- Analytics.

Đây là tín hiệu cần chia lại trách nhiệm.

### 15.1. Gợi ý phân ranh giới

```text
Component             NgRx Effect            Gateway / data service
----------            -----------            ---------------------
user clicks  ─action→ decide workflow ─call→ HTTP/DTO validation
route ID     ─action→ choose concurrency      serialization
template  ←selector  ←result action← mapped domain result/error

Reducer: pure, only state + action
Selector: pure, only state → read model
```

Gateway có thể biết HTTP URL và DTO mapping, nhưng không cần biết loading banner ở component. Effect biết action `detailLoadRequested` và việc phải phát `detailLoadSucceeded/Failed`, nhưng không cần biết response raw của từng endpoint.

### 15.2. Có phải tất cả HTTP đều qua NgRx Effects?

**Không.** Những request chỉ phục vụ một form/component nhỏ, không cần được chia sẻ trong Store, có thể đặt ở component-scoped service/facade với RxJS/Signals và cleanup rõ. Nếu đang dùng Angular `resource/rxResource` cho một đọc dữ liệu cục bộ, vẫn phải xác định nguồn có thẩm quyền và cách invalidate; không cần ép nó thành action-based Store chỉ để “đúng kiến trúc”.

**Quy tắc thực dụng:** dùng Effect khi side effect là **phản ứng với action của state workflow**, kết quả được nhiều consumer dùng hoặc cần tracing/điều phối chung. Chọn owner nhỏ nhất đáp ứng yêu cầu chia sẻ, vòng đời và kiểm thử.

## 16. Kết hợp selector và Angular Signals sau khi Effect cập nhật Store

Sau khi `detailLoadSucceeded` được reducer xử lý, view đọc state qua selectors. `createFeature` ở phần 5 tự sinh `ordersFeature.selectDetail`.

```ts
const detailSignal = store.selectSignal(
  ordersFeature.selectDetail
);
```

Trong template OnPush, đọc `detailSignal()`. Không cần Effect gọi `ChangeDetectorRef.detectChanges()` hoặc component tự `subscribe` state rồi gán biến. Angular nhận notification từ Signal; view sử dụng một nguồn state có thẩm quyền.

### 16.1. Selector chuyên biệt cho UI

```ts
// orders.selectors.ts
import { createSelector } from '@ngrx/store';
import { ordersFeature } from './orders.reducer';

export const selectIsDetailLoading = createSelector(
  ordersFeature.selectDetail,
  detail => detail.kind === 'loading'
);

export const selectCurrentOrder = createSelector(
  ordersFeature.selectDetail,
  detail => detail.kind === 'ready' ? detail.order : null
);
```

Selectors không phát HTTP và không đổi Store. Khi reducer chuyển `loading → ready`, selectors tính lại theo data thích hợp.

### 16.2. Không dựng vòng `Effect → Signal → Effect` thiếu chủ đích

```text
Action làm thay state
  → Signal đổi
  → Angular effect dispatch action khác
  → Reducer lại đổi state
  → Signal lại đổi...
```

Vòng lặp này có thể sinh duplicate calls hoặc update loops. Khi một hành động nghiệp vụ cần I/O, để **action intent kích hoạt NgRx Effect**. Angular `effect()` phù hợp với những side effects gắn với việc đọc Signals trong owner UI; nó không cần thay vai trò orchestration NgRx nếu state workflow đã dùng Actions/Effects.

## 17. Khi Effect cần thêm state hiện tại: snapshot có chủ đích

Có trường hợp action chỉ nói “Làm mới”, còn ID được chọn nằm trong Store. Effect cần kết hợp action với snapshot state **tại lúc action xảy ra**.

NgRx cung cấp toán tử như `concatLatestFrom` (trong `@ngrx/operators` ở các phiên bản NgRx hiện đại) để đọc selector khi có source action, giảm subscription không cần thiết khi chưa có action.

```ts
// orders-refresh.effects.ts — ví dụ Effect bổ sung.
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store, createAction } from '@ngrx/store';
import { concatLatestFrom } from '@ngrx/operators';
import { filter, map } from 'rxjs';
import { detailLoadRequested } from './orders.actions';
import { ordersFeature } from './orders.reducer';
import { RequestIdService } from './request-id.service';

export const detailRefreshClicked = createAction(
  '[Orders Detail] Refresh Clicked'
);

@Injectable()
export class OrdersRefreshEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIdService);

  readonly refresh$ = createEffect(() =>
    this.actions$.pipe(
      ofType(detailRefreshClicked),
      concatLatestFrom(() =>
        this.store.select(ordersFeature.selectDetail)
      ),
      map(([, detail]) =>
        detail.kind === 'idle' ? null : detail.orderId
      ),
      filter((id): id is string => id !== null),
      map(orderId => detailLoadRequested({
        orderId,
        requestId: this.ids.create()
      }))
    )
  );
}
```

Khi dùng ví dụ này, đăng ký cả `OrdersEffects` lẫn `OrdersRefreshEffects` trong `provideEffects(...)` tại scope thích hợp. `detailRefreshClicked` là ý định lấy lại đơn **đang được chọn**; Effect lấy snapshot của `detail` rồi phát `detailLoadRequested` với `requestId` mới, để Effect tải chính **ở phần 7** làm HTTP và reducer kiểm correlation như cũ. Cách tách này tránh tạo một đường tải HTTP thứ hai thiếu request ID. Nếu không có ID hiện hành (`idle`), refresh không làm gì; đây là policy riêng của nút refresh, không phải cách xử lý tham số URL sai.

### 17.1. Vì sao không đọc tùy ý `store.selectSignal` trong reducer?

Reducer không nên inject Store hay đọc Signal bên ngoài state/action. Effect được phép đọc Store vì nó là tầng điều phối, nhưng **đọc state theo action** phải có policy rõ. Nếu dữ liệu cần để thực thi request đã có trong action, ưu tiên action payload đúng contract hơn là một lượt read Store thừa.

### 17.2. Cạm bẫy của `filter` trước `switchMap`

Trong Effect refresh phía trên, `filter` bỏ `null` là có chủ đích: không có detail hiện hành thì nút “Làm mới” không có gì để tải. Tuy nhiên, nếu bạn dùng cách này **trực tiếp trên `route.paramMap`**, ID chuyển sang null sẽ bị lọc trước khi đến `switchMap`, khiến request cũ không tự hủy. Khi route input sai hoặc view đóng, phát `detailClosed` hoặc cho giá trị null tới chính pipeline hủy request; đừng coi `filter` là cancellation.

## 18. Kiểm thử reducer: tính thuần và chống result đến muộn

Reducer có thể test mà không cần TestBed hay HTTP.

```ts
// orders.reducer.spec.ts
import {
  detailClosed, detailLoadRequested,
  detailLoadSucceeded
} from './orders.actions';
import {
  ordersFeature
} from './orders.reducer';
import {
  initialOrdersState
} from './orders.model';

describe('orders reducer', () => {
  const reducer = ordersFeature.reducer;

  it('từ idle sang loading khi nhận intent', () => {
    const state = reducer(
      initialOrdersState,
      detailLoadRequested({ orderId: 'A', requestId: 'r1' })
    );

    expect(state.detail).toEqual({
      kind: 'loading',
      orderId: 'A',
      requestId: 'r1'
    });
  });

  it('từ chối success cũ A khi B đã được yêu cầu', () => {
    const a = reducer(
      initialOrdersState,
      detailLoadRequested({ orderId: 'A', requestId: 'r1' })
    );
    const b = reducer(
      a,
      detailLoadRequested({ orderId: 'B', requestId: 'r2' })
    );

    const stale = reducer(
      b,
      detailLoadSucceeded({
        orderId: 'A',
        requestId: 'r1',
        order: { id: 'A', amount: 100, status: 'pending' }
      })
    );

    expect(stale).toBe(b);
    expect(stale.detail.kind).toBe('loading');
  });

  it('không nhận result của request đã đóng view', () => {
    const opened = reducer(
      initialOrdersState,
      detailLoadRequested({ orderId: 'A', requestId: 'r1' })
    );
    const closed = reducer(opened, detailClosed());

    const late = reducer(
      closed,
      detailLoadSucceeded({
        orderId: 'A', requestId: 'r1',
        order: { id: 'A', amount: 100, status: 'pending' }
      })
    );

    expect(closed.detail.kind).toBe('idle');
    expect(late).toBe(closed);
  });
});
```

Những test này chứng minh **transition invariants**, chưa chứng minh HTTP thật được gọi. Dùng integration test Effect/HTTP ở phần sau.

## 19. Kiểm thử Effect bằng Store thật và `HttpTestingController`

Ta dùng TestBed cấu hình root Store + feature reducer + Effect + backend HTTP giả. Sau khi dispatch action, quan sát request và state được reducer cập nhật.

### 19.1. Cấu hình test

```ts
// orders.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  Store, provideState, provideStore
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  detailClosed, detailLoadRequested,
  ordersSessionEnded
} from './orders.actions';
import { ordersFeature } from './orders.reducer';
import { OrdersEffects } from './orders.effects';

describe('OrdersEffects + HTTP integration', () => {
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
  });

  afterEach(() => {
    TestBed.inject(HttpTestingController).verify({
      ignoreCancelled: true
    });
  });

  // Các test dưới đây được đặt trong describe này.
});
```

`provideHttpClientTesting()` đứng sau `provideHttpClient()` để thay HTTP backend bằng test controller. Không có request mạng thực. NgRx Effects được đăng ký trong test injector; đây là **kiểm thử tích hợp Effects → HTTP → Actions → Reducer**, khác với unit test projector thuần.

### 19.2. Success: request đúng ID, state từ loading sang ready

```ts
it('GET thành công và reducer nhận đúng result', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(detailLoadRequested({
    orderId: 'A', requestId: 'r1'
  }));

  expect(store.selectSignal(
    ordersFeature.selectDetail
  )().kind).toBe('loading');

  const req = http.expectOne('/api/orders/A');
  expect(req.request.method).toBe('GET');

  req.flush({
    id: 'A', status: 'pending', amount: 150
  });

  expect(store.selectSignal(
    ordersFeature.selectDetail
  )()).toEqual({
    kind: 'ready',
    orderId: 'A',
    requestId: 'r1',
    order: { id: 'A', status: 'pending', amount: 150 }
  });
});
```

Test này giúp bắt lỗi: Effect phát thiếu requestId, reducer kiểm sai ID, URL sai, hoặc success action không được dispatch. `expectOne` phát hiện cả **không có request** và **nhiều hơn một request** khớp điều kiện.

### 19.3. 404 và lỗi mạng khác nhau

```ts
it('HTTP 404 thành not-found, không thành ready', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(detailLoadRequested({
    orderId: 'missing', requestId: 'r1'
  }));

  http.expectOne('/api/orders/missing').flush(
    { message: 'Not found' },
    { status: 404, statusText: 'Not Found' }
  );

  const detail = store.selectSignal(
    ordersFeature.selectDetail
  )();

  expect(detail.kind).toBe('not-found');
});

it('HTTP 503 thành error và không giết Effect', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(detailLoadRequested({
    orderId: 'A', requestId: 'r1'
  }));
  http.expectOne('/api/orders/A').flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(store.selectSignal(
    ordersFeature.selectDetail
  )().kind).toBe('error');

  store.dispatch(detailLoadRequested({
    orderId: 'B', requestId: 'r2'
  }));
  const retry = http.expectOne('/api/orders/B');
  retry.flush({
    id: 'B', status: 'confirmed', amount: 200
  });

  expect(store.selectSignal(
    ordersFeature.selectDetail
  )().kind).toBe('ready');
});
```

Test thứ hai chứng minh **outer Effect vẫn nghe action mới** sau lỗi HTTP. Đây là lý do đặt `catchError` bên trong inner request.

### 19.4. Race A → B: HTTP A bị unsubscribe

```ts
it('ID B mới hủy GET A và chỉ render B', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(detailLoadRequested({
    orderId: 'A', requestId: 'r1'
  }));
  const oldReq = http.expectOne('/api/orders/A');

  store.dispatch(detailLoadRequested({
    orderId: 'B', requestId: 'r2'
  }));
  expect(oldReq.cancelled).toBeTrue();

  const newReq = http.expectOne('/api/orders/B');
  newReq.flush({
    id: 'B', status: 'pending', amount: 250
  });

  const detail = store.selectSignal(
    ordersFeature.selectDetail
  )();

  expect(detail.kind).toBe('ready');
  if (detail.kind === 'ready') {
    expect(detail.order.id).toBe('B');
    expect(detail.requestId).toBe('r2');
  }
});
```

`oldReq.cancelled` chỉ chứng minh **subscription HTTP phía Angular client** bị hủy. Nếu backend đã nhận request, không thể khẳng định nó chưa thực hiện công việc. Với GET detail, đó thường là trade-off chấp nhận được.

### 19.5. Rời view rồi vào lại: Effect không chết

```ts
it('detailClosed hủy inner nhưng Effect nhận re-enter', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(detailLoadRequested({
    orderId: 'A', requestId: 'r1'
  }));
  const requestA = http.expectOne('/api/orders/A');

  store.dispatch(detailClosed());
  expect(requestA.cancelled).toBeTrue();
  expect(store.selectSignal(
    ordersFeature.selectDetail
  )().kind).toBe('idle');

  store.dispatch(detailLoadRequested({
    orderId: 'C', requestId: 'r3'
  }));
  const requestC = http.expectOne('/api/orders/C');

  requestC.flush({
    id: 'C', status: 'confirmed', amount: 300
  });

  const state = store.selectSignal(
    ordersFeature.selectDetail
  )();
  expect(state.kind).toBe('ready');
});
```

Nếu `takeUntil(detailClosed$)` bị đặt **ngoài** `switchMap`, test này có thể thất bại ở `expectOne('/api/orders/C')`.

### 19.6. Kết quả cũ từ một nguồn khác vẫn không được commit

Thậm chí khi Effect đã unsubscribe GET A, một action `detailLoadSucceeded(A,r1)` có thể được dispatch từ chỗ khác. Hãy giữ unit test reducer phần 18 để xác nhận state B không bị ghi đè. **Đừng xem cancellation và requestId guard là hai cách trùng nhau**; chúng bảo vệ những ranh giới khác nhau.

## 20. Unit test Effect bằng fake gateway và action stream

Không phải test Effect nào cũng cần HTTP test backend. Khi muốn kiểm **đúng lựa chọn operator**, dùng fake gateway trả `Subject<Order>` giúp chủ động quyết định A/B phát lúc nào.

Mẫu ý tưởng:

```ts
import { Subject } from 'rxjs';
import { Order } from './orders.model';

const pendingA = new Subject<Order>();
const pendingB = new Subject<Order>();

const fakeApi = {
  getById(id: string) {
    return id === 'A'
      ? pendingA.asObservable()
      : pendingB.asObservable();
  }
};
```

Đăng ký fake qua `{ provide: OrdersApi, useValue: fakeApi }`; test Effect với `Actions` giả hoặc Store thật. Cho A start, B start, rồi emit A sau khi B đã được chọn. Assert A đã bị unsubscribe hoặc không có `detailLoadSucceeded(A,r1)`, trong khi B có thể phát action result bình thường.

**Chú ý:** nếu dùng các Subject và subscribe trực tiếp vào output Effect (thay vì để NgRx chạy/dispatch), cần hiểu `createEffect` tạo một Observable có metadata; bạn đang test pipeline riêng, không test registration thật. Integration test ở phần 19 vẫn quan trọng để bắt lỗi provider/wiring.

### 20.1. Kiểm teardown không dựa vào timer thật

```ts
let unsubscribedA = false;

const fakeA$ = new Observable<Order>(subscriber => {
  // Test có thể lưu subscriber để phát theo kịch bản.
  return () => { unsubscribedA = true; };
});
```

Đoạn này minh họa callback teardown; cần import `Observable` từ `rxjs` nếu dùng như test TypeScript. Chủ động nhận biết unsubscribe đáng tin cậy hơn việc ngủ `setTimeout(2000)` rồi mong một event đến đúng lúc.

### 20.2. Test HTTP không phải test backend rollback

Test `HttpTestingController` chứng minh request phía client đã bị hủy hoặc nhận response mock. Nó **không chứng minh** backend thật dừng xử lý công việc. Với command quan trọng, thêm integration/contract tests cho idempotency, authorization và kết quả commit ở backend.

## 21. Những lỗi thiết kế thường gặp

| Mẫu sai/thiếu | Hậu quả | Hướng sửa |
|---|---|---|
| Reducer gọi HTTP/Router | Không thuần, khó replay/test | Chuyển I/O sang Effect/service |
| Reducer gọi `Date.now()` hoặc random | Same action/state không cho same result | Tạo metadata ở boundary, truyền action |
| Component chứa nhiều nested subscriptions | Teardown và concurrency khó suy luận | Dispatch intent, đọc selector/Signal |
| Effect `tap` rồi tự `subscribe` HTTP | Inner subscription không chịu cancellation của outer | Return inner Observable và map result action |
| Effect dispatching trả `Order` thay vì Action | Output không đúng contract NgRx | Map sang typed success/failure action |
| Effect non-dispatch quên `{ dispatch: false }` | Có thể lặp lại input action | Khai báo dispatch false |
| `catchError` ngoài `switchMap` trả `of(failure)` | Stream effect có thể complete sau error | Catch lỗi từng inner request |
| Catch HTTP error thành dữ liệu rỗng | UI không phân biệt “empty” và lỗi | Action error/not-found riêng |
| `switchMap` cho mọi save/charge | Unsubscribe command không có rollback | Chọn concurrency theo nghiệp vụ |
| `exhaustMap` chung cho nhiều entity | Bỏ command của entity khác | Điều phối theo key/`mergeMap` |
| `concatMap` cho trigger tăng không giới hạn | Queue lớn, xử lý action cũ | Backpressure/queue policy |
| `mergeMap` cùng ghi một slot chung | Kết quả đến muộn ghi đè | Keyed state, requestId guard |
| `takeUntil(pageLeft$)` ngoài Effect | Effect có thể ngừng vĩnh viễn khi re-enter | Đặt cancellation trong inner |
| `takeUntil` notifier chỉ complete, không next | Không hủy nguồn | Đảm bảo notifier có emission |
| Dispatch pageLeft ở mọi `NavigationStart` | Guard reject vẫn làm mất dữ liệu trang cũ | Dựa vào owner destroy/deactivation hợp lệ |
| Dùng `requestId` nhưng reducer không kiểm | Action muộn vẫn commit | Invariant ở reducer |
| Feature provider route được tưởng là destroy ngay | Effect/listener sống ngoài dự đoán | Kiểm route injector lifetime và cleanup policy |
| Store selector global đọc lazy feature absent | Lỗi `undefined` khi feature chưa đăng ký | Đăng ký owner đúng scope |
| Ghi toàn bộ HTTP error/action vào DevTools | Rò dữ liệu nhạy cảm/overhead | Metadata tối thiểu, redact |
| Chỉ test reducer, không test HTTP effect | Không bắt lỗi URL/operator/DI | Thêm Effect + HTTP test |
| Chỉ test HTTP, không test stale result | Miss race khi action đến từ nguồn khác | Thêm reducer guard test |
| Chỉ dùng UI button disabled chống submit trùng | Action có thể đến từ nơi khác | Guard ở Effect/service và backend |
| Lấy state từ Effect rồi gọi component method | Coupling khó test, owner không rõ | Result action + selector |
| Đưa mọi DOM effect vào NgRx | Tăng boilerplate cho UI local | Giữ DOM focus/animation ở owner phù hợp |

### 21.1. Cách điều tra một lỗi “bấm retry nhưng không chạy”

```text
UI bấm "Thử lại"
        |
Action detailLoadRequested mới đã dispatch?
        |
Effect có đăng ký và vẫn còn sống?
        |
ofType có khớp action type?
        |
Outer Effect có bị catchError/takeUntil complete?
        |
switchMap đã subscribe inner GET?
        |
Gateway URL/params có đúng?
        |
HTTP success/error có map thành result action?
        |
Reducer có bỏ result vì requestId không khớp?
        |
Selector/Signal/OnPush có nhận state mới?
```

**Đừng** thêm `detectChanges()` hoặc refresh trang ngay khi thấy UI không cập nhật. Trước hết xác định **action không phát, Effect không chạy, HTTP không trả, reducer không commit hay selector không đổi**.

## 22. Đường biên trách nhiệm khi tích hợp NgRx, Signals và Router

Một màn hình route mới không nhất thiết tạo một Effect mới ở mỗi lần điều hướng. NgRx effects đăng ký theo DI scope, Angular Router có thể giữ component hoặc route injector; `ActivatedRoute.paramMap` tiếp tục phát ID mới khi cùng component được tái sử dụng.

**Ba loại lifetime cần tách:**

- **Component owner:** sống tới khi component thực sự destroy; `takeUntilDestroyed` dọn subscriptions gắn owner.
- **Effect registration:** phụ thuộc NgRx provider/injector scope; không tự biến mất khi một `NavigationStart` xuất hiện.
- **Request inner:** sống theo subscription của `switchMap` và cancellation notifier, có thể kết thúc sớm hơn Effect instance.

### 22.1. Cùng một action type có thể có nhiều nguồn

`detailLoadRequested` có thể do route page, nút retry, facade hoặc một logic refresh phát. Hợp đồng action cần đủ `orderId/requestId` để Effect không phải đoán source từ component instance. Nếu cần phân biệt **user retry** với **route enter** cho analytics, tạo action type riêng hoặc metadata rõ, nhưng không vì thế mà nhân đôi HTTP gateway.

### 22.2. NgRx là state và workflow, không phải nơi giữ DOM

Focus input, đo kích thước element và animation thường cần DOM/injection context của component/directive. Đẩy chúng vào global Effect làm phụ thuộc view và giảm khả năng test. Nếu cần focus sau load success, component có thể dựa vào Signal state và lifecycle render; chỉ tạo điều phối liên feature khi có nhu cầu thực.

### 22.3. URL là nguồn định danh tự nhiên cho màn hình detail

Nếu `/orders/B` là route hiện tại, một `selectedOrderId` writable khác trong Store có thể lệch với URL khi navigation bị guard từ chối. Component đã kích hoạt đọc `paramMap`, dispatch action có ID chuẩn hóa, và reducer giữ data response theo request ID. Không dispatch state “current route đã đổi” ở `NavigationStart` trước khi Router thực sự chấp nhận navigation.

## 23. Bài tập thực hành

### Bài A — Phân loại side effect theo owner

Một màn hình có các hoạt động:

1. Lọc `orders` theo `status` đã ở Store.
2. Bấm nút “Tải lại đơn” gọi GET.
3. Khi save thành công, điều hướng đến `/orders/:id`.
4. Bật/tắt một tooltip chỉ có trong component.
5. Ghi ai duyệt đơn vào nhật ký audit được lưu bền vững.

Hãy phân loại việc nào dùng selector/reducer, Effect, component-local và backend.

<details>
<summary>Đáp án bài A</summary>

1. **Selector**: lọc dữ liệu hiện có là phép tính thuần, không cần I/O.
2. **Action + Effect + Gateway + Reducer** nếu dữ liệu thuộc Store/được chia sẻ; trong màn hình rất nhỏ, một facade local vẫn là lựa chọn hợp lệ.
3. Một **non-dispatch navigation Effect** có thể phù hợp vì đó là hệ quả của action nghiệp vụ `saveSucceeded`; nếu chỉ có một component owner, điều hướng trong component/service cũng có thể đủ.
4. **Local Signal** hoặc state của component: không cần global Store/Effect.
5. **Backend audit** phải ghi actor/entity/outcome commit theo policy bảo mật. Frontend có thể gửi correlation ID nhưng action DevTools không thay bằng chứng backend.

</details>

### Bài B — Tại sao Effect bị chết sau lỗi HTTP?

Cho đoạn:

```ts
createEffect(() =>
  actions$.pipe(
    ofType(loadRequested),
    switchMap(action => api.getById(action.id)),
    map(entity => loadSucceeded({ entity })),
    catchError(() => of(loadFailed()))
  )
);
```

Người dùng gửi load A → HTTP 500, rồi bấm load B nhưng Effect không phát result nữa.

1. Vấn đề là vị trí của operator nào?
2. Viết lại để lỗi A không làm mất khả năng tải B.
3. Nêu hai assertion nên có trong test.

<details>
<summary>Đáp án bài B</summary>

`catchError` ở ngoài `switchMap` thay cả stream `Actions` bằng một Observable failure rồi complete. Đặt `map/catchError` **trong inner API**:

```ts
createEffect(() =>
  actions$.pipe(
    ofType(loadRequested),
    switchMap(action =>
      api.getById(action.id).pipe(
        map(entity => loadSucceeded({ id: action.id, entity })),
        catchError(() =>
          of(loadFailed({ id: action.id }))
        )
      )
    )
  )
);
```

Test: (1) HTTP A trả 500 làm Store nhận error/failure phù hợp, không crash; (2) dispatch load B sau đó vẫn có GET B, flush success B và state về ready. Có thể test thêm số lần HTTP để phát hiện duplicate subscription.

</details>

### Bài C — Chọn operator và chống race

Bốn bài toán:

1. Ô tìm kiếm chỉ cần query mới nhất.
2. Nút submit chỉ chấp nhận một request trong lúc đang gửi.
3. Ghi log các bước lên API cần giữ thứ tự.
4. Nhiều upload file độc lập chạy song song.

Hãy chọn operator ban đầu cho mỗi bài toán và nêu một nguy cơ cần kiểm tra.

<details>
<summary>Đáp án bài C</summary>

1. **`switchMap`**: hủy subscription của query cũ; nhớ query rỗng cũng phải đến operator để dừng request trước.
2. **`exhaustMap`** hoặc guard: bỏ submit trùng. Nếu có nhiều đơn cần submit độc lập, `exhaustMap` toàn cục có thể bỏ nhầm command của đơn khác.
3. **`concatMap`**: inner được subscribe tuần tự. Phải kiểm queue tăng, lỗi và tính idempotent nếu ghi lại command.
4. **`mergeMap`** hoặc concurrency theo key: các upload khác nhau có thể song song. Cần giới hạn concurrent jobs và state keyed theo file ID để kết quả upload A không ghi vào slot B.

Operator chỉ bảo vệ luồng ở client; với mutation quan trọng cần thêm contract backend.

</details>

### Bài D — Thiết kế test request đến muộn sau khi rời route

Timeline:

```text
t0: detailLoadRequested(A, r1) → GET A
t1: detailLoadRequested(B, r2) → GET A unsubscribe; GET B
t2: detailClosed() → GET B unsubscribe; reducer về idle
t3: detailLoadSucceeded(B, r2) bị dispatch từ một source khác
t4: detailLoadRequested(B, r3) → GET B mới
```

1. State ở t3 là gì?
2. Vì sao `requestId` phải đổi ở t4 dù orderId vẫn là B?
3. `takeUntil(detailClosed)` nên đặt ở đâu để lần vào t4 vẫn hoạt động?
4. Nên có những test nào để khẳng định kết quả?

<details>
<summary>Đáp án bài D</summary>

1. Ở t3 state vẫn **idle**. Reducer chỉ chấp nhận success khi detail còn `loading` và `orderId/requestId` khớp; response cũ không được commit.
2. `r3` phân biệt **phiên/lượt mới** với `r2`. Nếu tái sử dụng `r2`, một result cũ có thể nhìn như hợp lệ ở lượt mới.
3. Đặt `takeUntil(actions$.pipe(ofType(detailClosed)))` **bên trong inner HTTP** của `switchMap`, không ở outer Effects.
4. Test reducer late success sau left → vẫn idle; test HTTP A/B cancelled khi ID đổi/left; test re-enter sau left → effect tạo GET B mới; test flush success r3 → ready B; test action success r2 đến giữa chừng → bị bỏ qua.

</details>

## 24. Checklist khi tách side effect

**Architecture**

- [ ] Reducer có phải hàm thuần chỉ dùng state/action và trả state mới?
- [ ] Không HTTP, Router, clock, random, localStorage, subscribe hay mutation trong reducer?
- [ ] Component chỉ dispatch intent và đọc Store qua selector/Signal khi state dùng chung?
- [ ] DOM focus/tooltip nhỏ vẫn ở component/directive đúng owner?
- [ ] Gateway xử lý URL, HTTP, DTO rõ ràng, không tự subscribe gây mất ownership?
- [ ] Mỗi action có tên nguồn/ý nghĩa rõ, không trộn request với success?

**Actions và state**

- [ ] Có state `idle/loading/ready/error/not-found` với ý nghĩa tách bạch?
- [ ] Success/failure có `orderId/requestId` hoặc key đủ để từ chối result lỗi thời?
- [ ] Reducer chỉ commit result khi request hiện hành khớp?
- [ ] Có phân biệt API 404, lỗi mạng và dữ liệu rỗng?
- [ ] Có tránh log token/PII/raw response vào action/telemetry?

**Effects và RxJS**

- [ ] `createEffect` dispatching phát đúng NgRx Action?
- [ ] `ofType` lọc action cần thiết?
- [ ] `switchMap/exhaustMap/concatMap/mergeMap` được chọn theo tính chất command?
- [ ] HTTP Observable được **return** từ inner, không nested subscribe trong `tap`?
- [ ] `catchError` ở inner để Effect không ngừng nghe actions sau một lỗi?
- [ ] Non-dispatch Effect có `{ dispatch: false }` và xử lý lỗi side effect của mình?
- [ ] `takeUntil(pageLeft)` đặt trong inner nếu Effect phải hoạt động sau re-enter?
- [ ] Retry có giới hạn, phân loại lỗi và hủy theo owner?
- [ ] GET cancellation không bị hiểu nhầm là backend đã rollback mutation?
- [ ] Nếu nhiều entity chạy song song, có keyed state/correlation thay vì một loading slot?

**Angular integration**

- [ ] `provideStore/provideState/provideEffects` đăng ký đúng injector scope?
- [ ] Route injector lifetime không bị đồng nhất với component destroy?
- [ ] Route `paramMap` được quan sát nếu component có thể reuse theo ID?
- [ ] OnPush template dùng `store.selectSignal`/`AsyncPipe`, không copy một Store state writable khác?
- [ ] Không dispatch “rời trang” ngay `NavigationStart` nếu guard còn có thể từ chối?
- [ ] Logout/chuyển tenant có policy reset và hủy request thuộc context cũ?

**Kiểm thử**

- [ ] Test reducer thuần cho request/current ID và late success?
- [ ] Test Effect success/failure/404 với `HttpTestingController`?
- [ ] Test sau 500, action kế tiếp vẫn tạo HTTP?
- [ ] Test A → B: A cancelled và B ready?
- [ ] Test pageLeft → re-enter: Effect vẫn sống và nhận intent mới?
- [ ] Test UI OnPush/selector trong tích hợp khi cần?
- [ ] Test mutation/idempotency backend riêng, không suy từ client cancellation?

**Ghi nhớ:** component **phát ý định và hiển thị**, reducer **tính state mới bằng hàm thuần**, Effect **điều phối side effect theo action**, gateway **thực hiện I/O**, selector/Signal **cung cấp read model**. Khi một Effect dùng RxJS, vị trí của `catchError` và `takeUntil` quyết định stream còn sống hay không; operator concurrency quyết định request nào còn hiệu lực. **Cancellation ở Effect không thay thế request ID guard ở reducer**, và cả hai không tự bảo đảm backend rollback command. Ranh giới được thiết kế rõ làm Angular/NgRx dễ đọc, dễ test và dễ debug hơn việc dồn mọi thứ vào một component hoặc một “service lớn”.

---

### Tài liệu tham khảo

- [NgRx — Effects](https://ngrx.io/guide/effects): `Actions`, `createEffect`, `ofType`, xử lý side effects.
- [NgRx — Testing Effects](https://ngrx.io/guide/effects/testing): kiểm hành vi Effects và streams.
- [NgRx — Store](https://ngrx.io/guide/store): actions, reducers và state.
- [NgRx — Feature creators](https://ngrx.io/guide/store/feature-creators): `createFeature` và selectors.
- [NgRx — concatLatestFrom](https://ngrx.io/guide/operators/operators): cách lấy state phụ trợ theo action trong Effects.
- [Angular — HttpClient](https://angular.dev/guide/http): HTTP Observables, request lifecycle và lỗi.
- [Angular — Testing HTTP](https://angular.dev/guide/http/testing): `provideHttpClientTesting` và `HttpTestingController`.
- [Angular — Signals](https://angular.dev/guide/signals): sử dụng Signal với OnPush.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed` và `toSignal`.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `exhaustMap`, `concatMap`, `mergeMap`, `catchError`, `takeUntil`.
