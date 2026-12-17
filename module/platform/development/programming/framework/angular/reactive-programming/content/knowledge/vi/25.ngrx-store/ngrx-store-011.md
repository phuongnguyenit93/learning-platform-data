# Quản lý lifecycle của feature được nạp hoặc tháo theo route

Trong ứng dụng Angular dùng **NgRx Store**, một feature như “Đơn hàng” thường chỉ cần thiết khi người dùng vào `/orders/:id`. Ta có thể nạp code của feature theo route và đăng ký reducer/effects bằng `provideState`, `provideEffects`. Nhưng khi người dùng rời trang, liệu state biến mất, effect ngừng lắng nghe và tất cả request được hủy? **Không được mặc định như vậy.** Nạp code, kích hoạt route, tạo injector, đăng ký state/effect và dọn state là **những vòng đời khác nhau**.

Ví dụ dễ gặp: người dùng mở đơn A, chuyển sang B thật nhanh rồi rời feature. GET của A trả muộn và ghi nhầm dữ liệu; một effect còn sống lại phản ứng với action ở nơi khác; hoặc khi trở lại feature, UI hiển thị lỗi của phiên trước. Ngược lại, xóa feature state quá sớm có thể làm mất bộ lọc, bản nháp hoặc tiến trình công việc mà sản phẩm muốn giữ khi người dùng quay lại.

Bài thuộc chương **NgRx Store** của module `ANGULAR_REACTIVE_PROGRAMMING`. Module tập trung tổ chức trạng thái và sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

**Thông điệp chính:** hãy xác định riêng **thời điểm feature được đăng ký**, **thời điểm feature đang active**, **thời điểm reset state**, **vòng đời của effects/subscriptions** và **thời điểm injector thực sự bị destroy**. `provideState` đặt ở route là cấu hình DI và đăng ký feature state, **không phải lời hứa rằng mọi thứ được tháo ngay tại mỗi lần `NavigationEnd` rời trang**.

Sau bài này, bạn có thể:

- Cấu hình feature NgRx được nạp qua Angular Router với `provideStore`, `provideState`, `provideEffects`.
- Phân biệt JavaScript lazy loading, component activation, route `EnvironmentInjector` và feature registration.
- Chọn chính sách **giữ / reset / tháo** state theo yêu cầu sản phẩm; hiểu route reuse và điều hướng bị hủy.
- Dùng actions `pageEntered/pageLeft`, reducer guard `requestId` và Effect `switchMap/takeUntil` để quản lý HTTP an toàn.
- Kết nối NgRx Store với component OnPush qua `selectSignal`, đồng thời phân biệt state global và state UI cục bộ.
- Kiểm thử khi đổi ID, rời/đến route, phản hồi muộn, logout, và vòng đời provider theo phiên bản Angular.

## 1. Năm vòng đời có liên quan nhưng không đồng nhất

Đầu tiên phải tách **năm khái niệm**. Nếu thiếu bước này, câu “feature được unload khi rời route” có thể diễn giải sai hoàn toàn.

| Vòng đời | Câu hỏi | Sự kiện/đối tượng |
|---|---|---|
| **Tải mã (code loading)** | JavaScript module của feature đã tải chưa? | `loadChildren` / `loadComponent`, lazy chunk |
| **Kích hoạt view** | Component/route hiện có đang được hiển thị không? | Router activation, `ngOnDestroy`, route reuse |
| **Scope DI** | `EnvironmentInjector`/provider của route tồn tại tới khi nào? | Route `providers`, injector destruction |
| **Đăng ký NgRx** | Reducer/effects của feature đã được đăng ký trong hệ thống NgRx chưa? | `provideState`, `provideEffects`, runtime registration |
| **Phiên nghiệp vụ** | Lượt vào feature hiện hành có còn hợp lệ không? | `pageEntered`, `pageLeft`, `requestId`, logout |

```text
Ứng dụng bootstrap
   |
   +-- Root injector: provideStore(), provideEffects(...)
   |      |
   |      +-- Store root tồn tại trong vòng đời app
   |
   +-- Người dùng vào /orders/12
          |
          +-- Lazy route config/chunk được tải (khi cần)
          +-- Route EnvironmentInjector có thể được tạo
          +-- provideState(ordersFeature), provideEffects(OrdersEffects)
          +-- Component được tạo/kích hoạt
          +-- pageEntered(12, requestId=r1)
          +-- GET /orders/12
          |
       /orders/13 (cùng route config)
          |
          +-- Component có thể được TÁI SỬ DỤNG
          +-- paramMap cập nhật -> pageEntered(13, r2)
          +-- GET r1 bị hủy subscription; r2 là hiện hành
          |
       Rời /orders sang /home
          |
          +-- Component có thể destroy -> pageLeft
          +-- Reset UI feature session (nếu policy chọn)
          +-- Ngắt HTTP đang chạy theo action pageLeft
          +-- Route injector CÓ THỂ vẫn tồn tại
          +-- Root Store luôn còn trong app
          |
       Quay lại /orders/12
          |
          +-- Có thể dùng route injector/JS chunk đã nạp
          +-- Mở phiên mới, không dùng response r2 lỗi thời
```

**Điều cần nhớ:** kể cả khi component đã destroy và request đã unsubscribe, JavaScript chunk không tự “un-download”. Cũng không suy luận reducer/effect đã tháo khỏi hệ thống chỉ từ việc UI biến mất.

## 2. “Feature loaded” có thể mang ba nghĩa

Trong thảo luận dự án, cụm “feature đã được load” thường được dùng cho ba bước:

1. **Router tải code lazy:** `import('./orders.routes')` giải quyết thành module. Trình duyệt giữ code đã tải; lần sau thường không cần tải lại chunk.
2. **Route injector được tạo:** các provider dành cho route có scope tương ứng, có thể được khởi tạo khi Router cần route.
3. **NgRx feature registration diễn ra:** `provideState` tạo registration cho reducer và `provideEffects` cấp effect sources qua cơ chế của NgRx.

Chúng không nhất thiết xảy ra đúng vào thời điểm `NavigationEnd` và không tương đương với việc màn hình đã hiện ra.

### 2.1. “Feature unloaded” cũng phải được định nghĩa

Một sản phẩm có thể muốn:

- **Ẩn view**: không còn hiển thị trang Orders.
- **Ngừng request**: GET cho lựa chọn cũ không cần chạy nữa.
- **Xóa trạng thái phiên**: bỏ ID đã chọn, lỗi và spinner cũ.
- **Giữ cache**: vẫn giữ một số danh sách/đơn đã tải để lần quay lại nhanh hơn.
- **Dừng effect nền**: không nghe actions khi feature không còn thuộc owner.
- **Tháo reducer/provider**: loại feature registration khi injector thực sự bị dọn, nếu runtime hỗ trợ.
- **Xóa dữ liệu vì bảo mật**: logout/chuyển tenant phải invalidate dù feature còn được đăng ký.

Không có một lệnh “unload” duy nhất tự động đảm bảo cả bảy mục. Thiết kế phải nói rõ **đang cần kết quả nào**.

## 3. `provideStore` ở root, `provideState` và `provideEffects` ở route

Với Angular standalone và NgRx hiện đại, ta có thể đăng ký Store cơ sở ở root rồi thêm feature reducer/effect tại route.

### 3.1. Cấu hình root tối thiểu

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),
    provideStore(),
    provideEffects()
  ]
};
```

`provideStore()` tạo nền tảng root store. `provideEffects()` khởi tạo hạ tầng effects ở root khi dự án có feature effects dùng chung; có thể đăng ký thêm root effects tại đây nếu thực sự có tác vụ toàn ứng dụng.

**Không tạo một `provideStore()` riêng mỗi lần vào route.** Root Store là một container được chia sẻ; `provideState` mở rộng container bằng một phần state của feature.

### 3.2. Route lazy nạp feature khi cần

```ts
// app.routes.ts
import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'orders',
    loadChildren: () =>
      import('./orders/orders.routes')
        .then(module => module.ORDER_ROUTES)
  },
  {
    path: 'home',
    loadComponent: () =>
      import('./home/home.page')
        .then(module => module.HomePage)
  }
];
```

Trong feature route:

```ts
// orders/orders.routes.ts
import { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { ordersFeature } from './state/orders.reducer';
import { OrdersEffects } from './state/orders.effects';

export const ORDER_ROUTES: Routes = [
  {
    path: ':id',
    providers: [
      provideState(ordersFeature),
      provideEffects(OrdersEffects)
    ],
    loadComponent: () =>
      import('./orders-detail.page')
        .then(module => module.OrdersDetailPage)
  }
];
```

Một lược đồ quan hệ:

```mermaid
flowchart TD
  R["Application root injector"] --> S["provideStore() / provideEffects()"]
  R --> Q["Route /orders/:id"]
  Q --> DI["Route EnvironmentInjector"]
  DI --> PS["provideState(ordersFeature)"]
  DI --> PE["provideEffects(OrdersEffects)"]
  DI --> C["OrdersDetailPage"]
  S --> GLOBAL["Global Store / Actions"]
  PS --> GLOBAL
  PE --> GLOBAL
  C --> GLOBAL
```

`ordersFeature` phải có key/selector nhất quán, còn `OrdersEffects` được đăng ký qua route. Tuy nhiên, **route-scoped provider khác component-scoped provider về vòng đời**; sẽ làm rõ ở phần 5.

### 3.3. Đặt provider ở route cha hay route con?

Một feature có `/orders` (danh sách), `/orders/:id` (chi tiết) và `/orders/:id/edit` (form) có thể đặt providers tại route cha:

```ts
export const ORDER_ROUTES: Routes = [
  {
    path: '',
    providers: [
      provideState(ordersFeature),
      provideEffects(OrdersEffects)
    ],
    children: [
      { path: '', component: OrdersListPage },
      { path: ':id', component: OrdersDetailPage },
      { path: ':id/edit', component: OrdersEditPage }
    ]
  }
];
```

Trong ví dụ này, ba component được giả định đã định nghĩa/import trong cùng feature. Cấp provider ở cha giúp các route con dùng chung **một feature registration**, thay vì tạo nhiều đường đăng ký trùng key cho cùng state. Lựa chọn route cha hay con phải theo scope cần chia sẻ và lifetime mong muốn.

### 3.4. Đừng đăng ký cùng feature key tùy tiện

Không gắn `provideState(ordersFeature)` cả ở root lẫn nhiều route con mà không có chủ đích. Việc đăng ký reducer cùng tên nhiều nơi có thể gây khó kiểm soát vòng đời hoặc collision. NgRx có thể xử lý các effect registration lặp theo cơ chế phiên bản, nhưng **đừng dựa vào đó để thay thiết kế owner rõ ràng**.

Một feature key như `'orders'` cần có một chính sách đăng ký nhất quán. Nếu global header phải luôn đọc `orders` khi chưa từng vào route, route-scoped registration có thể không đáp ứng; cân nhắc state chia sẻ tối thiểu ở root và data feature ở route.

## 4. Ví dụ xuyên suốt: model trạng thái đơn hàng

Ta xây một feature state có một đơn hàng được chọn. Khi route ID thay đổi, chỉ request của ID mới có quyền cập nhật view.

Các thao tác cần phân biệt:

- `orderRouteEntered({ orderId, requestId })`: route hiện hành cần hiển thị đơn ID.
- `orderLoadSucceeded(...)`: GET đã trả đơn tương ứng.
- `orderLoadFailed(...)`: GET thất bại.
- `orderRouteLeft()`: **phiên view** kết thúc; reset selection và dừng HTTP theo policy.
- `ordersScopeReset()`: reset do logout/đổi tenant, không đồng nghĩa navigation bình thường.

### 4.1. Actions có đủ dữ liệu tương quan

```ts
// state/orders.actions.ts
import { createAction, props } from '@ngrx/store';

export interface Order {
  id: string;
  status: 'pending' | 'confirmed';
  total: number;
}

export const orderRouteEntered = createAction(
  '[Orders Route] Entered',
  props<{ orderId: string; requestId: string }>()
);

export const orderRouteLeft = createAction(
  '[Orders Route] Left'
);

export const orderLoadSucceeded = createAction(
  '[Orders API] Load Succeeded',
  props<{ orderId: string; requestId: string; order: Order }>()
);

export const orderLoadFailed = createAction(
  '[Orders API] Load Failed',
  props<{ orderId: string; requestId: string; message: string }>()
);

export const ordersScopeReset = createAction(
  '[Orders Scope] Reset'
);
```

`requestId` là một định danh duy nhất cho một lượt yêu cầu. Nó không nhất thiết là Angular `navigationId`, và **không được tái sử dụng** khi component rời đi rồi được tạo lại nếu response cũ vẫn có thể được phát qua một đường khác.

Trong code minh họa, ta sẽ tạo UUID trong browser khi dispatch; dự án hỗ trợ SSR/test có thể inject `RequestIdGenerator` để không phụ thuộc trực tiếp vào `crypto` và có ID cố định trong unit test.

### 4.2. Reducer chặn phản hồi lỗi thời

```ts
// state/orders.reducer.ts
import { createFeature, createReducer, on } from '@ngrx/store';
import {
  Order, orderRouteEntered, orderRouteLeft,
  orderLoadSucceeded, orderLoadFailed, ordersScopeReset
} from './orders.actions';

export interface OrdersState {
  currentId: string | null;
  requestId: string | null;
  status: 'idle' | 'loading' | 'ready' | 'error';
  order: Order | null;
  error: string | null;
}

export const initialOrdersState: OrdersState = {
  currentId: null,
  requestId: null,
  status: 'idle',
  order: null,
  error: null
};

export const ordersFeature = createFeature({
  name: 'orders',
  reducer: createReducer(
    initialOrdersState,

    on(orderRouteEntered, (state, { orderId, requestId }) => ({
      ...state,
      currentId: orderId,
      requestId,
      status: 'loading' as const,
      order: null,
      error: null
    })),

    on(orderLoadSucceeded, (state, { orderId, requestId, order }) => {
      // Một response từ phiên/ID cũ KHÔNG được ghi state mới.
      if (state.currentId !== orderId ||
          state.requestId !== requestId ||
          state.status !== 'loading') {
        return state;
      }

      return {
        ...state,
        order,
        status: 'ready' as const,
        error: null
      };
    }),

    on(orderLoadFailed, (state, { orderId, requestId, message }) => {
      if (state.currentId !== orderId ||
          state.requestId !== requestId ||
          state.status !== 'loading') {
        return state;
      }

      return {
        ...state,
        status: 'error' as const,
        error: message
      };
    }),

    on(orderRouteLeft, ordersScopeReset, () => ({
      ...initialOrdersState
    }))
  )
});
```

**Lưu ý:** đoạn reducer dùng `createFeature` và selectors do NgRx sinh từ thuộc tính state như `selectCurrentId`, `selectStatus` và `selectOrder`. Reducer là **hàm thuần**; nó không gọi Router, HTTP, `Date.now()` hay `localStorage`.

### 4.3. Vì sao không chỉ dựa vào `switchMap`?

`switchMap` xử lý request A/B trong **một effect subscription**, nhưng hệ thống còn có thể có action thành công được dispatch từ cache, effect khác hoặc công việc không hủy được. Reducer guard theo `currentId + requestId` là một **invariant tại nơi commit state**.

```text
t0: Enter A, requestId r1 -> loading A
t1: Enter B, requestId r2 -> loading B
t2: Response A (r1)      -> reducer bỏ qua
t3: Response B (r2)      -> ready B
t4: RouteLeft            -> idle, currentId=null
t5: Response B (r2) muộn -> reducer bỏ qua
```

Đó là hợp đồng cần kiểm dù reducer còn được đăng ký sau khi rời route.

## 5. Điểm dễ sai: rời route không đồng nghĩa route injector bị destroy

**Angular Router có thể giữ route `EnvironmentInjector` sau khi người dùng chuyển khỏi route.** Khi route config vẫn được cache, những provider cấp tại `Route.providers` cũng có thể tồn tại lâu hơn component.

Theo tài liệu Angular hiện hành, **mặc định route injectors có thể tiếp tục tồn tại sau khi rời route**. Với các phiên bản Angular hỗ trợ `withAutoCleanupInjectors()` (API ổn định từ Angular **v22.2**), ứng dụng có thể **chủ động bật** cơ chế dọn các route injectors không còn hoạt động hoặc không còn được lưu qua reuse strategy. Phải kiểm phiên bản framework đang dùng trước khi copy cấu hình này.

### 5.1. So sánh ba phạm vi

| Provider / owner | Khi bắt đầu tồn tại | Khi hết vòng đời |
|---|---|---|
| Root `provideStore()` | Trong quá trình khởi tạo app | Thông thường tới khi root injector/app bị hủy |
| Route `providers: [provideState(...), provideEffects(...)]` | Khi Router tạo/khởi tạo injector liên quan | Theo **route injector lifetime**, không tự bằng thời điểm rời màn hình |
| Component `providers: [PageFacade]` | Khi instance component được tạo | Khi component thật sự destroy; route detach/reuse có thể giữ instance |

**Không kết luận** “`takeUntilDestroyed` trong effect sẽ chạy khi rời trang” nếu effect được tạo từ route injector chưa bị destroy. `DestroyRef` bám vào injector/owner thực sự tạo dependency, không bám vào bất kỳ URL nào user đã từng ghé.

### 5.2. Dọn route injectors khi framework hỗ trợ

Ví dụ cho Angular có `withAutoCleanupInjectors`:

```ts
import { ApplicationConfig } from '@angular/core';
import {
  provideRouter, withAutoCleanupInjectors
} from '@angular/router';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes, withAutoCleanupInjectors()),
    provideStore(),
    provideEffects()
  ]
};
```

**Điều kiện:** API này **chỉ có trên các bản Angular hỗ trợ** (theo tài liệu API: stable since v22.2); nó là **opt-in**. Với strategy mặc định hoặc strategy kế thừa `BaseRouteReuseStrategy` phù hợp, Angular có thể hủy route injector không còn active. Custom `RouteReuseStrategy` phải xử lý hợp đồng `shouldDestroyInjector` và danh sách handles còn lưu theo API của phiên bản; nếu đang giữ route để attach lại, không được dọn injector mà route được lưu vẫn cần.

**Đây không phải thay thế tự động cho action `orderRouteLeft`.** Dọn injector là quản lý **tài nguyên DI**; reset state khi view không còn active là **quy tắc nghiệp vụ**. Chúng có thể xảy ra ở những thời điểm khác nhau.

### 5.3. Nếu Angular phiên bản cũ không có cơ chế này?

Không gọi API chưa tồn tại. Chọn một trong các phương án có chủ đích:

- Giữ route providers được cache, nhưng **phát action left/reset**, và hủy công việc đang chạy theo route session.
- Chuyển dữ liệu **đúng nghĩa component-local** sang component-scoped Signal service; service này được dọn theo component khi không bị detach.
- Nếu một effect phải chạy chỉ khi màn hình active, thêm **activation gate** hoặc một pipeline do component/feature owner kiểm soát; không dựa duy nhất vào ngữ cảnh DI route.
- Kiểm tra hành vi thật của phiên bản Angular/NgRx bằng integration test thay vì tự `destroy()` một injector thuộc quyền sở hữu Router.

**Không tự gọi `inject(EnvironmentInjector).destroy()` trong `CanDeactivate`.** Route config có thể vẫn tham chiếu injector đã bị destroy; lần quay lại route có thể gây lỗi, và navigation còn có thể bị guard hủy.

### 5.4. Dọn injector có tự tháo reducer và effect không?

Thời điểm feature reducer/effect **được đăng ký, giữ lại hoặc dọn** phụ thuộc implementation NgRx, cách đăng ký, injector ownership và phiên bản đang sử dụng. Không nên viết policy bảo mật/cache dựa trên giả định “rời route thì root Store lập tức không còn key `orders`” hay “mọi effect tự ngừng nghe” mà chưa xác minh.

Giải pháp có thể kiểm soát ngay ở lớp ứng dụng:

- **Reset state có chủ đích** qua action.
- **Hủy request hiện hành** qua RxJS cancellation/teardown có owner.
- **Không cấp quyền xử lý action khi feature inactive** qua giao thức entered/left.
- **Kiểm tra feature registration/unregistration bằng integration tests** trên đúng version nếu nó là yêu cầu bắt buộc.

Nếu muốn state không xuất hiện trong root Store sau khi rời feature, phải đặt yêu cầu đó thành một **tiêu chí test kỹ thuật cụ thể** và xác nhận cơ chế hỗ trợ; không dùng `reset` rồi mô tả nhầm là “đã remove reducer”.

## 6. Effects: hủy lượt tải đang chạy, không tự giết pipeline mãi mãi

NgRx Effect thường nhận actions từ root action stream. Khi feature chỉ đang được mở, ta muốn GET chỉ phục vụ **lượt route hiện hành**.

```ts
// state/orders.effects.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, map, of, switchMap, takeUntil
} from 'rxjs';
import {
  Order, orderRouteEntered, orderRouteLeft,
  orderLoadSucceeded, orderLoadFailed
} from './orders.actions';

@Injectable()
export class OrdersEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly loadWhenActive$ = createEffect(() =>
    this.actions$.pipe(
      ofType(orderRouteEntered),

      // Entered mới thay kết quả của route ID trước.
      switchMap(({ orderId, requestId }) =>
        this.http.get<Order>(
          '/api/orders/' + encodeURIComponent(orderId)
        ).pipe(
          map(order => orderLoadSucceeded({
            orderId, requestId, order
          })),
          catchError(() =>
            of(orderLoadFailed({
              orderId,
              requestId,
              message: 'Không tải được đơn hàng'
            }))
          ),

          // Chỉ hủy request inner khi user rời view.
          takeUntil(
            this.actions$.pipe(ofType(orderRouteLeft))
          )
        )
      )
    )
  );
}
```

Mẫu trên thể hiện:

1. `orderRouteEntered` khởi tạo một GET.
2. `switchMap` hủy inner cũ khi ID mới tới.
3. `orderRouteLeft` làm inner GET hoàn tất do `takeUntil`, **không hủy outer stream**.
4. Sau khi người dùng vào lại route và dispatch `orderRouteEntered`, effect vẫn có thể phục vụ lượt mới **nếu instance effect còn được đăng ký**.
5. `catchError` ở bên trong HTTP giúp một response lỗi không kết thúc cả stream nhận actions.

**Không viết**:

```ts
// RỦI RO nếu route injector/effect instance còn được cache:
this.actions$.pipe(
  ofType(orderRouteEntered),
  switchMap(...),
  takeUntil(this.actions$.pipe(ofType(orderRouteLeft)))
);
// takeUntil ngoài cùng làm effect stream hoàn tất vĩnh viễn
// khi pageLeft đầu tiên phát: lần re-enter không được nghe nữa.
```

Điều này đặc biệt quan trọng khi route injector còn tồn tại sau khi rời trang. Nếu cần ngừng một **background task theo feature**, đặt bộ điều kiện và owner riêng; không giả sử cứ có `pageLeft` là framework sẽ tạo một effect instance mới ở lượt vào tiếp theo.

### 6.1. `takeUntil` cần notifier phát `next`

`takeUntil(notifier$)` dừng nguồn khi notifier **phát giá trị**. Một `Subject.complete()` đơn độc không tương đương `next()`. Ở ví dụ Effect, `Actions` phát `orderRouteLeft` là một emission nên `takeUntil` thực sự hủy inner.

### 6.2. Teardown client không chứng minh server hủy command

Unsubscribe một `HttpClient.get` thường giúp hủy request phía client. Nhưng khi request đã tới backend, server có thể vẫn xử lý. Không áp dụng pattern hủy tùy tiện cho `POST` thanh toán hoặc tác vụ ghi không được bỏ giữa chừng; những command đó cần idempotency, trạng thái job và workflow nghiệp vụ riêng.

### 6.3. Effect còn đăng ký khi feature inactive thì sao?

Nếu không có `orderRouteEntered`, Effect trên không tự GET nữa. Nhưng điều đó **không đồng nghĩa instance effect đã được giải phóng**. Nếu Effect còn có `timer`, WebSocket, polling hoặc nghe action chung khác, các tác vụ ấy phải có activation gate và cleanup riêng. Nên tránh giữ subscription ngoài `createEffect` hoặc ngoài sự quản lý của một owner có teardown.

## 7. Component route: đọc `paramMap`, dispatch entered/left đúng lúc

Angular Router có thể tái sử dụng cùng component instance khi di chuyển `/orders/12` → `/orders/13`. Nếu chỉ dispatch `orderRouteEntered` một lần trong `ngOnInit` rồi giữ ID lấy từ snapshot, màn hình có thể stale.

Một trang dùng `paramMap`:

```ts
// orders-detail.page.ts
import {
  ChangeDetectionStrategy, Component, DestroyRef, inject
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';
import {
  orderRouteEntered, orderRouteLeft
} from './state/orders.actions';
import { ordersFeature } from './state/orders.reducer';

function parseOrderId(raw: string | null): string | null {
  if (raw === null) return null;
  return /^[A-Za-z0-9-]+$/.test(raw) ? raw : null;
}

@Component({
  selector: 'app-orders-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm(); as state) {
      @switch (state.status) {
        @case ('idle') {
          <p>Chọn đơn hàng để xem.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải đơn {{ state.currentId }}...</p>
        }
        @case ('ready') {
          @if (state.order; as order) {
            <h1>Đơn {{ order.id }}</h1>
            <p>Trạng thái: {{ order.status }}</p>
            <p>Tổng: {{ order.total }}</p>
          }
        }
        @case ('error') {
          <p role="alert">{{ state.error }}</p>
        }
      }
    }
  `
})
export class OrdersDetailPage {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);
  private readonly destroyRef = inject(DestroyRef);

  // selector state của NgRx -> Angular Signal cho OnPush.
  readonly vm = this.store.selectSignal(
    ordersFeature.selectOrdersState
  );

  constructor() {
    this.route.paramMap.pipe(
      map(params => parseOrderId(params.get('id'))),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(orderId => {
      if (orderId === null) {
        // Route guard nên redirect ID không hợp lệ.
        // Đây là chốt an toàn khi component còn sống.
        this.store.dispatch(orderRouteLeft());
        return;
      }

      this.store.dispatch(orderRouteEntered({
        orderId,
        requestId: crypto.randomUUID()
      }));
    });

    this.destroyRef.onDestroy(() => {
      // Chỉ chạy khi component THỰC SỰ destroy.
      this.store.dispatch(orderRouteLeft());
    });
  }
}
```

**Giả định:** môi trường browser hỗ trợ `crypto.randomUUID()`; với SSR/test, inject một `RequestIdGenerator` để tránh phụ thuộc global và để kiểm soát ID. Có thể đặt `parseOrderId` trong module thuần riêng và test trực tiếp.

### 7.1. Tại sao không dùng `NavigationStart` để reset state?

`NavigationStart` chưa chứng minh navigation được chấp nhận. Một `CanDeactivate` có thể từ chối rời editor hoặc một navigation mới thay thế. Nếu reset form/order state ngay tại `NavigationStart`, người dùng có thể mất dữ liệu dù Router vẫn ở trang cũ.

Dispatch `orderRouteLeft` khi component thực sự destroy hoặc khi một quyết định nghiệp vụ rời feature đã được chấp nhận. Khi có custom `RouteReuseStrategy` giữ detached component, `ngOnDestroy` có thể **chưa chạy**: cần một giao thức activation/deactivation hoặc session owner độc lập nếu muốn kết thúc phiên ngay lúc route tạm rời.

### 7.2. Với navigation bị hủy, trang hiện tại vẫn active

Nếu user từ chối rời /orders/12, component không bị destroy; state đơn 12 và request đang hoạt động có thể tiếp tục theo policy. Không dispatch `pageLeft` cho mọi `NavigationCancel`, vì nó có thể là **guard reject** của trang đích, redirect, hoặc navigation bị thay thế.

### 7.3. Dữ liệu lưu lâu hơn route khác với UI session

Nếu người dùng muốn quay lại danh sách và giữ bộ lọc, đừng reset toàn bộ `orders` feature state ở mọi `orderRouteLeft`. Tách:

- **Session state:** `currentId`, request đang tải, lỗi hiển thị của chi tiết.
- **Persistent feature cache:** entities/danh sách đã tải nếu cần và được invalidate đúng.
- **Local draft:** form chưa lưu với một owner khác hoặc route guard.
- **Global state:** job xác nhận đơn đang chạy xuyên route nếu thực sự cần.

Trong ví dụ đơn giản, `orderRouteLeft` reset cả feature detail state; đó là **quyết định UX của ví dụ**, không phải tiêu chuẩn NgRx cho mọi màn hình.

## 8. Bảng chuyển trạng thái giữa các lượt vào/rời feature

Giả sử mỗi lượt vào tạo `requestId` riêng:

| Hành động | Component | Reducer state | Request HTTP |
|---|---|---|---|
| Vào `/orders/12` lần đầu | Tạo | `loading(12, r1)` | GET 12 |
| Đổi `/orders/13` | Có thể reuse | `loading(13, r2)` | GET 12 unsubscribed, GET 13 |
| Response 12 đến muộn | Vẫn ở 13 | Reducer bỏ qua nếu action cũ lọt tới | Không được ghi 12 |
| GET 13 thành công | Vẫn ở 13 | `ready(13, r2)` | Hoàn tất |
| Chuyển sang `/home` | Destroy nếu không detach | `idle` theo `orderRouteLeft` | Pending inner bị cancel |
| Quay lại `/orders/13` | Instance mới hoặc được tái kích hoạt | `loading(13, r3)` | GET 13 mới theo policy |
| Logout/chuyển tenant | Tùy nơi | `ordersScopeReset` | Hủy/invalidate theo phiên |

Bảng này **không có dòng “route rời → feature reducer chắc chắn bị xóa”** vì đó là câu hỏi của injector + NgRx runtime. Nếu cần kiểm reducer registry được tháo, phải đặt thành test riêng và chọn phiên bản/cấu hình hỗ trợ.

### 8.1. Một request ID không thay thế cache key

`requestId` phân biệt **lượt**. `orderId` phân biệt **thực thể**. `tenantId`/filter/locale có thể là thành phần **quyền truy cập và danh tính dữ liệu**. Cache theo mỗi `orderId` có thể sai nếu cùng ID xuất hiện trong nhiều tenant.

Nên mô hình:

```ts
interface OrderQueryKey {
  tenantId: string;
  orderId: string;
}

interface OrderLoadContext extends OrderQueryKey {
  requestId: string;
}
```

Khi logout/chuyển tenant, reset và invalidate ở boundary hợp lệ, không chỉ khi route tình cờ bị destroy.

## 9. Khi nào giữ state qua rời route, khi nào reset?

Đây là **quyết định thiết kế**, không phải lựa chọn kỹ thuật tự động của NgRx.

| State | Giữ khi rời route? | Lý do thường gặp |
|---|---|---|
| Spinner GET chi tiết | **Không** | Request không còn thuộc view |
| Lỗi GET của ID đang chọn | Thường không | Không hiển thị lỗi cũ cho phiên mới |
| ID đang chọn | Có thể không, nếu URL là nguồn thật | Router đã giữ ID hiện tại |
| Filter danh sách | Có thể giữ | Người dùng quay lại muốn giữ bộ lọc |
| Entities cache | Có thể giữ với TTL/invalidation | Tăng tốc chuyển trang |
| Draft chưa lưu | Tùy UX; cần guard hoặc persistence | Tránh mất dữ liệu |
| Job upload/xác nhận đơn đang chạy | Có thể phải giữ ngoài route | Command tiếp tục sau khi view đóng |
| Dữ liệu tenant cũ khi chuyển tài khoản | **Không** | Ranh giới bảo mật |

Một thiết kế tốt thường tách **`OrdersDetailUiState`** và **`OrdersCacheState`** thay vì một action `resetEverything` được gọi trên mọi navigation.

### 9.1. Reset action không tháo reducer

```ts
store.dispatch(orderRouteLeft());

// Sau khi reducer xử lý, state có thể về initialOrdersState.
// Điều này KHÔNG chứng minh 'orders' reducer đã bị unregister.
```

Root Store vẫn tồn tại; feature registration có thể còn trong injector cached. Nếu một global selector đọc `orders` sau route leave, kết quả có thể là initial state (nếu reducer còn đăng ký) hoặc không có slice (nếu đã unregister). Consumer ngoài feature không nên dựa vào một trong hai khi không có hợp đồng rõ.

### 9.2. Dữ liệu toàn ứng dụng nên có owner toàn ứng dụng

Nếu header hiển thị `pendingOrdersCount` ở mọi route và phải nhận push updates kể cả khi chưa ghé Orders, đừng đặt **nguồn duy nhất** của dữ liệu ấy trong reducer/effect đăng ký lazy chỉ khi Orders route được dùng. Có thể:

- Root feature nhỏ cho summary.
- Một query service cấp root.
- NgRx global effect nhận sự kiện server theo lifecycle ứng dụng.

Feature chi tiết Orders có thể dùng lại summary nhưng không nên là điều kiện để header mới có dữ liệu.

## 10. Route reuse: component và injector đều có thể được giữ lại

`RouteReuseStrategy` có hai nhóm hành vi cần phân biệt:

1. **Reuse cùng cấu hình route:** chuyển `/orders/12` sang `/orders/13` có thể dùng cùng component instance (mặc định Router thường reuse khi cùng route config). `paramMap` đổi nhưng `constructor/ngOnInit` không chạy lại.
2. **Detach/attach route handle:** custom strategy có thể lưu một component tree khi rời route và tái gắn nó về sau. Khi detach, component **chưa chắc bị destroy**, nên `DestroyRef` của component chưa phát.

Vì vậy:

- Mới chuyển ID trên cùng route → nghe `paramMap`, đừng dựa vào destroy.
- Thực sự destroy component → `orderRouteLeft` có thể được dispatch trong `onDestroy`.
- Detach nhưng không destroy → nếu policy yêu cầu “inactive khi route rời”, cần thêm signal activation/deactivation; không giả định teardown đã xảy ra.
- Route injector tồn tại ≠ component còn active. Một injector có thể tồn tại trong khi không có view hiển thị.

### 10.1. Với auto cleanup injectors

Trong Angular có `withAutoCleanupInjectors`, Router kiểm route nào còn active hoặc được giữ bởi reuse strategy. Một custom strategy lưu detached handles cần cung cấp thông tin handles còn được lưu và chính sách dọn injectors theo API phiên bản; nếu dọn injector đang được một handle cần attach lại, route có thể lỗi.

**Không đưa auto cleanup vào app mà không test custom reuse.** Vòng đời injection của effect, resolver, service và component phải nhất quán với chính sách tái sử dụng.

### 10.2. Chuyển route khác nhưng URL không rời vì guard từ chối

Một navigation bị `NavigationCancel` do `CanDeactivate` trả `false` không phải “feature closed”. Đừng dùng `NavigationStart` để dispatch `orderRouteLeft` rồi sau đó cố tái tạo state nếu navigation thất bại. Chỉ kết thúc session khi outcome thực sự phù hợp nghiệp vụ.

## 11. Effects lắng nghe actions toàn cục: chọn kích hoạt có chủ đích

NgRx `Actions` là một stream toàn cục của ứng dụng. Khi `OrdersEffects` được đăng ký theo route và instance tồn tại lâu hơn route view, nó **có thể tiếp tục nghe actions**.

Đừng giả định:

```ts
// Sai về tư duy, không phải API:
"Route không active => mọi Effect đăng ký ở route tự im lặng";
```

Mẫu an toàn là để effect chỉ phản ứng với **feature-specific action có phát sinh hợp lệ** và có policy hủy task:

```ts
// Effect chỉ chạy khi được dispatch orderRouteEntered:
// ofType(orderRouteEntered)
//
// Đang tải nhưng pageLeft:
// inner.pipe(takeUntil(actions$.pipe(ofType(orderRouteLeft))))
//
// Khi re-enter:
// một orderRouteEntered mới kích hoạt lại inner.
```

### 11.1. Không thêm polling ngoài Effect mà quên owner

```ts
// Mẫu dễ gây leak nếu chạy trong constructor effect và không dọn:
// interval(5000).subscribe(() => http.get(...).subscribe());
```

Thay bằng một pipeline với activation/stop events:

```ts
import {
  EMPTY, switchMap, takeUntil, timer
} from 'rxjs';

// startPolling$ và leave$ là streams được định nghĩa bởi feature.
const polling$ = startPolling$.pipe(
  switchMap(() =>
    timer(0, 5000).pipe(
      // Mỗi tick phải có concurrency policy rõ ràng.
      takeUntil(leave$)
    )
  )
);
```

Ví dụ chỉ thể hiện **vòng đời timer**, chưa phải pipeline GET đầy đủ. Khi thêm HTTP, chọn `exhaustMap` để không chồng GET nếu server chậm, hoặc `switchMap` để ưu tiên tick mới; không chọn một operator mà không xét nghiệp vụ. Nếu feature có polling phải tồn tại khi route bị detach, cần owner rõ và khả năng stop thật.

### 11.2. `OnRunEffects` không phải nút pause/resume miễn phí

NgRx có cơ chế tùy chỉnh lifecycle effect sources trong một số trường hợp (như `OnRunEffects`). Nhưng nếu bạn làm outer effect stream complete vào lần `pageLeft` đầu, **instance effect vẫn còn đăng ký nhưng không tự restart** chỉ vì user quay lại route. Khi cần pause/resume trong cùng instance, dùng activation gates có thể nhận nhiều cặp enter/left, hoặc quản lý nguồn có owner thích hợp.

## 12. Route-specific providers và NgRx SignalStore / ComponentStore

NgRx Store action-based là container global được mở rộng bằng feature reducers. Với **state thuần UI** chỉ dùng trong một route, có thể cân nhắc **NgRx SignalStore** hoặc `ComponentStore` (nếu dự án đã chọn), được cấp tại component/route theo nhu cầu.

```ts
// Mẫu ý tưởng: route-local state service bằng Signals.
import { Injectable, signal, computed } from '@angular/core';

@Injectable()
export class OrdersPanelState {
  private readonly openIdSource = signal<string | null>(null);

  readonly openId = this.openIdSource.asReadonly();
  readonly isOpen = computed(() => this.openId() !== null);

  open(id: string): void {
    this.openIdSource.set(id);
  }

  close(): void {
    this.openIdSource.set(null);
  }
}
```

Cấp `OrdersPanelState` trong `providers` của component nếu muốn instance bị dọn cùng component. Cấp trong route nếu cần guard/resolver và subtree đọc, **nhưng vòng đời route injector phải được kiểm**, không mặc định instance bị destroy khi chuyển trang.

**Nguyên tắc:** một spinner, tab mở/đóng hay draft form không bắt buộc phải chuyển thành NgRx Actions/Reducers chỉ vì feature có `provideState`. State cục bộ và state Store có thể cùng tồn tại với ownership rõ ràng.

## 13. Selector nào an toàn trước khi route feature được đăng ký?

Một feature chỉ được cung cấp tại route có thể **chưa được đăng ký** lúc ứng dụng mới bootstrap. Nếu một component ở header/root gọi một selector giả định slice `orders` luôn tồn tại, có thể nhận `undefined` hoặc lỗi khi projector truy cập thuộc tính.

```ts
// Không mặc định an toàn nếu 'orders' chưa từng được đăng ký:
readonly status = store.selectSignal(ordersFeature.selectStatus);
```

Các lựa chọn:

- Chỉ inject/read selectors của feature **bên trong route đã đảm bảo registration**.
- Đưa một **summary state** cần dùng toàn ứng dụng lên root Store.
- Nếu thật sự đọc optional feature, xây contract/selector có fallback rõ ràng và test cả trường hợp feature absent.
- Không cố ép kiểu `as OrdersState` để che khả năng runtime chưa có state.

### 13.1. Không đồng nhất “chưa có feature” với “idle”

- **Absent registration:** chưa có reducer/slice cho key.
- **Registered + idle:** feature tồn tại, nhưng không có request/selection hiện hành.
- **Registered + loading/ready/error:** feature có phiên dữ liệu cụ thể.

Đây là ba trạng thái kiến trúc khác nhau. Nếu debug “tại sao header không có count”, phải kiểm thời điểm feature registration và selector boundary trước khi sửa UI.

## 14. Vòng đời với logout/chuyển tenant: bảo mật hơn performance

Một route injector hoặc root Store có thể tồn tại xuyên nhiều lần đăng nhập nếu ứng dụng không reload. Nếu feature state chứa dữ liệu khách hàng A mà user đổi sang tài khoản B, việc lưu cache vì “route có thể quay lại nhanh” có thể dẫn tới rò dữ liệu.

Cần policy rõ:

1. Khi auth context đổi, dispatch `ordersScopeReset` (nếu reducer còn đăng ký) hoặc dùng data/cache owner phản ứng trực tiếp với logout.
2. Hủy request đang chờ của context cũ; nếu không thể hủy, **bỏ kết quả** dựa trên session/tenant/request ID.
3. Xóa hoặc invalidate keyed cache và những nơi persistence chứa dữ liệu theo user.
4. Không chỉ dựa vào thay URL hoặc route injector dọn, vì app có thể vẫn ở cùng route và injector được cache.
5. Backend vẫn phải xác thực authorization; cleanup client là UX và phòng ngừa hiển thị dữ liệu sai, không là kiểm soát quyền truy cập duy nhất.

### 14.1. Hủy request khi reset scope

Nếu `ordersScopeReset` xảy ra lúc GET đang chạy, ví dụ Effect ở phần 6 chỉ hủy theo `orderRouteLeft`. Để bảo vệ logout, mở rộng notifier:

```ts
import { ofType } from '@ngrx/effects';
import { takeUntil } from 'rxjs';
import {
  orderRouteLeft, ordersScopeReset
} from './orders.actions';

// Ở bên trong inner GET:
takeUntil(this.actions$.pipe(
  ofType(orderRouteLeft, ordersScopeReset)
))
```

Reducer đồng thời reset state. Với response đi qua con đường khác, `requestId`/`tenantId` guard tại reducer vẫn cần thiết. Tránh giữ response dữ liệu nhạy cảm của phiên cũ trong cache hoặc telemetry.

## 15. Feature state và data cache: những gì nên giữ sau khi quay lại

Một hệ thống thực tế có thể giữ **entity cache** khi user rời trang, nhưng xóa **view session state**:

```ts
interface OrdersFeatureState {
  entitiesById: Readonly<Record<string, Order>>;
  detailUi: {
    currentId: string | null;
    requestId: string | null;
    status: 'idle' | 'loading' | 'ready' | 'error';
  };
  cacheUpdatedAt: Readonly<Record<string, number>>;
}
```

Đây là kiểu ý tưởng, không phải cấu trúc bắt buộc. Khi rời trang:

- Có thể reset `detailUi` về `idle`.
- Giữ `entitiesById` nếu cùng tenant và chưa quá hạn.
- Đưa cache ownership lên service/store được đăng ký lâu dài nếu các màn hình khác cần dùng trước khi Orders route được mở.
- Nếu `cacheUpdatedAt` không được thay khi server mutate, cache vẫn có thể stale; phải có invalidation logic riêng.

**Lựa chọn lifecycle phải phù hợp với ai có quyền đọc.** Cache cần dùng ở header hoặc route khác không nên phụ thuộc một reducer lazy mà header không thể inject/select trước khi ghé feature.

## 16. Phân biệt reset bằng action, unregistration và hard reload

| Cơ chế | Nó thực sự làm gì? | Không tự đảm bảo |
|---|---|---|
| `orderRouteLeft` | Đổi dữ liệu của slice về initial qua reducer | Reducer bị tháo, service/Effect bị destroy |
| Hủy inner bằng `takeUntil` | Unsubscribe một request/task theo event | Tất cả effect sources bị ngắt, backend rollback |
| Destroy component | Dọn component services/subscriptions theo owner | Route injector và feature registration bị dọn ngay |
| Destroy route injector | Dọn DI resources thuộc injector theo cơ chế framework | Root Store reset, cache ở owner khác bị xóa |
| NgRx feature unregistration | Runtime ngừng quản lý feature reducer theo implementation | Cache ở nơi khác bị xóa, backend dừng |
| Full page reload | Khởi tạo lại app/runtime | Dữ liệu persisted ở storage/backend biến mất |
| Logout | Thay auth context | Tự xóa mọi cache nếu không có policy |

Một thiết kế rõ ràng nên có **acceptance criteria** thay vì chỉ viết “feature unload sạch”:

```text
AC1: Rời Orders page thì GET đang pending được unsubscribe.
AC2: Quay lại Orders không thấy lỗi/lựa chọn từ phiên trước.
AC3: Header toàn ứng dụng vẫn hiện số đơn chờ khi chưa ghé Orders.
AC4: Đổi tenant không còn dữ liệu tenant cũ.
AC5: Nếu bật route injector cleanup, injector cũ bị destroy
     theo điều kiện RouteReuseStrategy/Angular version hỗ trợ.
AC6: Nếu cần reducer unregistration, kiểm key/registry trên runtime thật;
     không thay bằng assert reducer đã reset.
```

## 17. Testing reducer: state reset và phản hồi đến muộn

Reducer là hàm thuần; không cần Router hay HTTP.

```ts
import {
  orderRouteEntered, orderRouteLeft, orderLoadSucceeded
} from './orders.actions';
import {
  initialOrdersState, ordersFeature
} from './orders.reducer';

describe('orders reducer lifecycle', () => {
  const reducer = ordersFeature.reducer;

  it('không commit phản hồi A sau khi đã vào B', () => {
    const a = reducer(
      initialOrdersState,
      orderRouteEntered({ orderId: 'A', requestId: 'r1' })
    );

    const b = reducer(
      a,
      orderRouteEntered({ orderId: 'B', requestId: 'r2' })
    );

    const lateA = reducer(
      b,
      orderLoadSucceeded({
        orderId: 'A',
        requestId: 'r1',
        order: { id: 'A', status: 'confirmed', total: 200 }
      })
    );

    expect(lateA).toBe(b);
    expect(lateA.currentId).toBe('B');
    expect(lateA.status).toBe('loading');
  });

  it('reset khi route thực sự rời rồi bỏ kết quả cũ', () => {
    const active = reducer(
      initialOrdersState,
      orderRouteEntered({ orderId: 'A', requestId: 'r1' })
    );

    const left = reducer(active, orderRouteLeft());

    expect(left).toEqual(initialOrdersState);

    const late = reducer(
      left,
      orderLoadSucceeded({
        orderId: 'A',
        requestId: 'r1',
        order: { id: 'A', status: 'confirmed', total: 200 }
      })
    );

    expect(late).toBe(left);
  });
});
```

Test này khẳng định **quy tắc reducer**, không phải cấu hình provider hay Router. Một phép assert `left === initialOrdersState` theo tham chiếu không cần thiết: implementation đang tạo object mới, nhưng nội dung phải trở về state ban đầu.

## 18. Kiểm thử Effect: đổi ID, rời route và vào lại

Với `HttpTestingController`, ta điều khiển request HTTP không dùng backend thật. Tập trung vào ba mốc: request A, request B và `orderRouteLeft`.

### 18.1. Cấu hình test DI đúng tầng

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Store, provideState, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  ordersFeature
} from './orders.reducer';
import {
  OrdersEffects
} from './orders.effects';
import {
  orderRouteEntered, orderRouteLeft
} from './orders.actions';

describe('OrdersEffects', () => {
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

  it('hủy HTTP A khi B bắt đầu và B khi rời route', () => {
    const store = TestBed.inject(Store);
    const httpMock = TestBed.inject(HttpTestingController);

    store.dispatch(orderRouteEntered({
      orderId: 'A', requestId: 'r1'
    }));
    const requestA = httpMock.expectOne('/api/orders/A');

    store.dispatch(orderRouteEntered({
      orderId: 'B', requestId: 'r2'
    }));
    expect(requestA.cancelled).toBeTrue();

    const requestB = httpMock.expectOne('/api/orders/B');

    store.dispatch(orderRouteLeft());
    expect(requestB.cancelled).toBeTrue();

    // Client đã hủy hai request; backend mock không có response.
    httpMock.verify({ ignoreCancelled: true });
  });
});
```

Với dự án có root effects cần khởi tạo riêng, đảm bảo thứ tự cấu hình tương ứng với NgRx version. `provideHttpClient()` phải đứng **trước** `provideHttpClientTesting()` để test backend thay HTTP transport.

### 18.2. Test effect vẫn hoạt động sau một lần left

Nếu route injector vẫn được giữ và effect instance còn đăng ký, điều quan trọng là **outer stream không bị complete** sau `pageLeft`:

```ts
it('cho phép entered mới sau khi left', () => {
  const store = TestBed.inject(Store);
  const httpMock = TestBed.inject(HttpTestingController);

  store.dispatch(orderRouteEntered({
    orderId: 'A', requestId: 'r1'
  }));
  const first = httpMock.expectOne('/api/orders/A');

  store.dispatch(orderRouteLeft());
  expect(first.cancelled).toBeTrue();

  store.dispatch(orderRouteEntered({
    orderId: 'C', requestId: 'r3'
  }));
  const next = httpMock.expectOne('/api/orders/C');
  next.flush({ id: 'C', status: 'pending', total: 300 });

  const snapshot = store.selectSignal(
    ordersFeature.selectOrdersState
  );

  expect(snapshot().currentId).toBe('C');
  expect(snapshot().status).toBe('ready');

  httpMock.verify({ ignoreCancelled: true });
});
```

Test trên giả định `OrdersEffects` đã được đăng ký trong test injector. Nó phát hiện bug **đặt `takeUntil(pageLeft$)` ngoài `switchMap`**, vốn làm effect không nhận lần entered thứ hai.

### 18.3. Không dùng verify thành công để suy backend đã dừng

`request.cancelled === true` từ `HttpTestingController` chỉ nói **subscription/transport của Angular client đã bị hủy**. Nó không chứng minh server đã hủy thao tác nghiệp vụ thực. Với một command POST quan trọng, cần test idempotency/trạng thái server ở tầng integration phù hợp.

## 19. Kiểm thử route và injector lifecycle trên đúng phiên bản Angular

Những test unit reducer/effect ở trên **không kiểm** route injector bị destroy. Nếu đây là yêu cầu về memory/resource cleanup, cần thêm integration test với Angular Router thực.

### 19.1. Dùng `RouterTestingHarness` để kiểm navigation và DOM

Khung kiểm thử:

```ts
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  provideHttpClientTesting, HttpTestingController
} from '@angular/common/http/testing';
import { routes } from './app.routes';

describe('Orders route integration', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter(routes),
        provideStore(),
        provideEffects(),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('vào order route tạo request mới', async () => {
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/orders/A');

    const httpMock = TestBed.inject(HttpTestingController);
    const request = httpMock.expectOne('/api/orders/A');
    request.flush({
      id: 'A', status: 'pending', total: 100
    });

    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent)
      .toContain('Đơn A');

    httpMock.verify();
  });
});
```

Đây là một **khung integration test minh họa** cần đặt cùng routes/providers của feature trong dự án; Angular có thể xử lý stabilizing/rendering khác nhau theo cấu hình test. Mục tiêu là xác nhận feature **thật sự được đăng ký đúng route** và component dùng selector đúng.

### 19.2. Khi kiểm auto cleanup

Với Angular hỗ trợ `withAutoCleanupInjectors`, test nên:

1. Cấu hình `provideRouter(routes, withAutoCleanupInjectors())`.
2. Đi vào route có provider `RouteLifecycleProbe`.
3. Xác nhận probe được tạo từ route injector, có `DestroyRef.onDestroy` ghi nhận.
4. Điều hướng **thành công** sang route khác; không tính một navigation bị guard từ chối.
5. Kiểm probe onDestroy đã chạy **nếu** route không còn active và reuse strategy cho phép dọn.
6. Quay lại route, kiểm provider instance mới được tạo nếu injector cũ đã destroy.

```ts
import { DestroyRef, Injectable, inject } from '@angular/core';

@Injectable()
export class RouteLifecycleProbe {
  private readonly destroyRef = inject(DestroyRef);
  readonly events: string[] = [];

  constructor() {
    this.events.push('created');
    this.destroyRef.onDestroy(() => {
      this.events.push('destroyed');
    });
  }
}
```

**Không chỉ nhìn component `ngOnDestroy` để suy route injector cũng destroy.** Dùng một probe được **cấp tại route injector** và được inject thực sự trong route consumer. Nếu cần xác minh reducer unregistration/effect teardown, bổ sung assertions dành riêng cho NgRx implementation của version đang dùng; probe chỉ chứng minh injector lifecycle.

### 19.3. Test route reuse

Các ca cần kiểm:

- `/orders/A` → `/orders/B`: khi cùng route config, `paramMap` phát B; không mong constructor chạy lại.
- `/orders/A` → `/home` với strategy mặc định: page component bị destroy, `pageLeft` reset; injector có thể vẫn được cache nếu chưa bật cleanup.
- `/orders/A` → `/home` qua custom detach: component có thể còn sống; `onDestroy` không phải dấu hiệu duy nhất “view đang inactive”.
- Guard hủy navigation: vẫn ở Orders; không dispatch `pageLeft` chỉ vì `NavigationStart`.
- Trở lại sau left: effect cần nhận entered mới, không bị complete vĩnh viễn.

## 20. Lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân hay gặp | Cách khắc phục |
|---|---|---|
| “Rời route là reducer tự bị remove” | Đồng nhất component deactivation với injector destruction | Kiểm scope, Angular version, test runtime NgRx |
| Quay lại route còn lỗi cũ | Feature slice còn registered và không reset | `orderRouteLeft`/session reset có chủ đích |
| Quay lại route không tải nữa | Outer effect bị `takeUntil(pageLeft$)` complete | Hủy trong inner, giữ outer lắng nghe |
| GET A ghi đè GET B | Không có switch/correlation guard | `switchMap` + reducer check `requestId` |
| Đổi `:id` mà không gọi API mới | Chỉ đọc `route.snapshot` một lần | `paramMap` reactive |
| Guard từ chối rời nhưng state bị reset | Dispatch left ngay tại `NavigationStart` | Reset sau khi route thật sự rời |
| Effect vẫn nhận actions sau khi route biến mất | Route injector/effect instance còn sống hoặc task độc lập | Activation gate, cleanup request, kiểm registration |
| Route reload làm nhiều GET đồng thời | Trùng registration/dispatch, hoặc query pipeline không kiểm | Xác định một owner/action; test số HTTP |
| Header selector lỗi trước khi vào Orders | Feature reducer được đăng ký lazy | Đưa shared summary lên root hoặc optional selector |
| Dữ liệu tenant A hiện ở tenant B | Cache state sống qua auth context | Scope reset + invalidate + API authorization |
| `takeUntilDestroyed` trong route service không chạy khi rời | Injector route chưa bị destroy | Dựa vào action left cho task UI, config cleanup khi hỗ trợ |
| Custom reuse giữ component mà vẫn kỳ vọng `ngOnDestroy` | Detached handle chưa destroy | Thiết kế activation/deactivation policy |
| Tự destroy router injector ở guard | Router còn giữ reference đến injector đã hủy | Dùng API Router chính thức, không destroy thủ công |
| `NavigationEnd` xong nên coi POST thành công | Navigation != server command | Operation state riêng |
| Reducer còn registered nhưng initial state bị xem là unload | Reset dữ liệu khác tháo registration | Tách hai acceptance criteria và test riêng |
| `provideEffects` duplicate không có chủ đích | Provider scope không rõ | Đăng ký đúng owner và test hành vi thực |
| Cache theo orderId nhưng bỏ tenantId | Trộn dữ liệu giữa tenant | Key theo đầy đủ identity, reset khi đổi tenant |

### 20.1. Trình tự điều tra một bug lifecycle

```text
Bug: "Rời Orders rồi vào lại nhưng dữ liệu sai"
                |
         Route thực sự rời?
         /               \
       Không              Có
        |                  |
  Guard/cancelled?     Component destroy?
                           |
                   Custom detach/reuse?
                           |
                  pageLeft đã dispatch?
                           |
                  Reducer về initial?
                           |
                Effect inner GET đã cancel?
                           |
               Re-enter có requestId mới?
                           |
                Request cũ có commit được?
                           |
                Cache/session/tenant có đúng?
                           |
           Nếu nghi DI leak: probe route injector
           và kiểm Angular version + cleanup config.
```

Không sửa bằng cách thêm `setTimeout` hoặc refresh toàn trang khi chưa xác định **đúng tầng bị sai**.

## 21. Các bài tập thực hành

### Bài A — Phân biệt năm vòng đời

Một ứng dụng dùng `loadChildren` để tải feature Orders và `provideState(ordersFeature)` trong route `providers`. Người dùng mở Orders lần đầu, chuyển sang Home, rồi quay lại Orders. Chưa bật `withAutoCleanupInjectors`.

Hãy phân loại các phát biểu:

1. Chunk Orders chắc chắn bị xóa khỏi bộ nhớ khi rời route.
2. Trang Orders có thể bị destroy nhưng route injector vẫn tồn tại.
3. Root Store không còn tồn tại khi rời route Orders.
4. Reducer bị reset về initial state nếu action `orderRouteLeft` được xử lý bởi feature reducer còn đăng ký.
5. Mỗi lần quay lại route nhất định tạo một injector mới.

<details>
<summary>Đáp án bài A</summary>

1. **Sai**: lazy JS chunk đã tải thường vẫn được môi trường giữ lại; route navigation không tự “un-download”.
2. **Đúng**: vòng đời component khác route `EnvironmentInjector`.
3. **Sai**: `provideStore()` root vẫn tồn tại trong app.
4. **Đúng có điều kiện**: nếu reducer còn đăng ký và đã nhận action left, state được reset theo implementation reducer ví dụ; reset không chứng minh reducer đã bị tháo.
5. **Sai**: với route injectors có thể cache, quay lại không nhất thiết tạo instance injector mới; cần kiểm config cleanup/reuse/version.

</details>

### Bài B — Hủy đúng tầng Effect

Effect xử lý `orderRouteEntered` rồi GET; người dùng vào A, rời feature, sau đó vào B. Đội lập trình đặt:

```ts
this.actions$.pipe(
  ofType(orderRouteEntered),
  switchMap(action => http.get('/api/orders/' + action.orderId)),
  takeUntil(this.actions$.pipe(ofType(orderRouteLeft)))
);
```

Nếu effect instance vẫn sống sau khi rời route, điều gì xảy ra ở lần vào B? Sửa operator placement theo mục tiêu “hủy GET A khi left, nhưng vẫn nhận enter B”.

<details>
<summary>Đáp án bài B</summary>

`takeUntil` nằm ngoài cùng sẽ làm **toàn bộ effect output stream complete** ở lần `orderRouteLeft` đầu. Effect instance còn được đăng ký không tự động subscribe lại chỉ vì re-enter, nên B có thể không được tải.

Đặt `takeUntil(actions$.pipe(ofType(orderRouteLeft)))` **bên trong inner HTTP** của `switchMap`. Như vậy only GET A bị unsubscribe khi rời; outer `Actions` vẫn nhận lần `orderRouteEntered(B)` sau. Đặt `catchError` trong inner để lỗi một HTTP không kết thúc outer command stream.

</details>

### Bài C — Reducer chống response đến muộn

Cho chuỗi:

```text
orderRouteEntered({ orderId:'A', requestId:'r1' })
orderRouteEntered({ orderId:'B', requestId:'r2' })
orderRouteLeft()
orderLoadSucceeded({ orderId:'B', requestId:'r2', order:B })
```

1. State sau `orderRouteLeft` phải là gì theo reducer ví dụ?
2. Response r2 có được ghi vào state sau khi left không?
3. Nếu vào lại B với requestId `r3`, response `r2` có hợp lệ không?
4. Vì sao vẫn cần reducer guard dù Effect đã dùng `switchMap`?

<details>
<summary>Đáp án bài C</summary>

1. State về `initialOrdersState`: currentId/requestId null, status idle, order/error null.
2. **Không**. Reducer kiểm `currentId + requestId + status='loading'`; sau left điều kiện không thỏa.
3. **Không**. Dù orderId cùng là B, requestId hiện hành `r3` khác `r2`.
4. Vì action result có thể đến từ một đường khác với effect GET chính (cache, task không hủy được, effect/service khác), hoặc có bug dispatch ở boundary. Reducer guard bảo vệ **nơi commit state**; `switchMap` bảo vệ concurrency của **một pipeline**.

</details>

### Bài D — Đặt provider và chọn chính sách reset/cache

Ứng dụng có các route `/orders`, `/orders/:id`, `/orders/:id/edit`. Header ở mọi route luôn hiển thị số đơn pending. Khi user rời Orders, cần hủy GET chi tiết và xóa lỗi, nhưng giữ cache entity 60 giây. Khi logout phải xóa dữ liệu tenant cũ.

Hãy thiết kế sơ bộ scope của root/feature state, actions và test.

<details>
<summary>Đáp án bài D</summary>

- Root: `provideStore()` cùng một nguồn **pending count** hoặc query/cache service cấp cao nếu header luôn cần dùng trước khi vào Orders.
- Orders feature: `provideState`/`provideEffects` tại route cha của Orders subtree để danh sách/chi tiết/edit chia sẻ feature registration có chủ đích.
- State: tách `detailUi` (current ID, request ID, loading/error) khỏi `entities/cache` (key theo tenantId+orderId, TTL 60 giây và invalidation khi mutation).
- Khi detail route rời: phát `pageLeft` để reset `detailUi` và hủy GET inner; không xóa entities nếu còn hợp lệ.
- Khi logout/đổi tenant: reset/invalidate cả cache thuộc tenant cũ; hủy hoặc từ chối response muộn theo context ID; backend vẫn kiểm quyền.
- Test: route params A→B, GET A abort; left→re-enter vẫn hoạt động; cache còn trong 60 giây theo clock fake; logout xóa cache; header vẫn có pending count trước khi feature nạp; test injector cleanup riêng khi framework hỗ trợ.

**Không** dùng `provideState` trong route làm cơ chế audit, và không giả định rời route sẽ tự hủy mọi provider.

</details>

## 22. Checklist trước khi triển khai lifecycle của NgRx feature

**Phạm vi và DI**

- [ ] Root chỉ có một `provideStore()` cùng cơ chế root effects phù hợp?
- [ ] `provideState(ordersFeature)` đăng ký tại route cha/con hợp lý, không duplicate key?
- [ ] `provideEffects(OrdersEffects)` có scope rõ; effect nào thật sự cần sống ngoài feature?
- [ ] Đã phân biệt lazy code loading, component activation, route injector lifetime và NgRx registration?
- [ ] Đã kiểm Angular version có `withAutoCleanupInjectors()` không trước khi sử dụng?
- [ ] Nếu bật injector cleanup, custom `RouteReuseStrategy` có tuân thủ hợp đồng giữ/dọn handles?
- [ ] Có test route injector destroy thật khi tính năng phụ thuộc vào teardown?

**State và session**

- [ ] Khi vào feature có `pageEntered` với ID và request ID rõ?
- [ ] Khi đổi route params trên cùng component có dùng `paramMap` thay vì snapshot một lần?
- [ ] Khi rời route, `pageLeft` chỉ phát ở outcome phù hợp, không phát ở mọi `NavigationStart`?
- [ ] State nào cần reset, state nào cần giữ cache, đã ghi policy rõ?
- [ ] Có phân biệt reset state với tháo reducer/DI provider?
- [ ] Header/global consumer có đọc một feature chỉ đăng ký lazy trước khi tồn tại không?
- [ ] Khi logout/chuyển tenant, cache và in-flight requests của context cũ được invalidate?

**Effects và concurrency**

- [ ] `switchMap` hủy GET ID cũ khi ID mới đến?
- [ ] `takeUntil(pageLeft$)` đặt trong inner nếu outer effect cần nhận re-enter?
- [ ] `catchError` đặt trong inner để một lỗi không kết thúc action stream?
- [ ] `requestId` được kiểm trước khi reducer commit kết quả, kể cả khi orderId giống nhau?
- [ ] Có hiểu hủy subscription phía client không chứng minh backend rollback?
- [ ] Polling/WebSocket/subscribe thủ công của feature có activation gate và teardown owner đúng?
- [ ] Các command quan trọng có idempotency/retry policy thay vì hủy tùy tiện?

**Kiểm thử và quan sát**

- [ ] Unit test reducer với A/B, late response, left/reset và re-enter?
- [ ] Test Effect với `HttpTestingController` khi ID đổi và pageLeft?
- [ ] Test effect vẫn nhận action sau re-enter trong cùng injector khi yêu cầu?
- [ ] Router integration test xác nhận provider đăng ký ở route lazy và OnPush render đúng?
- [ ] Test guard cancel không làm reset dữ liệu của màn hình vẫn active?
- [ ] Test route reuse/detach và injector cleanup nếu app có custom strategy?
- [ ] Không dùng “state về initial” làm bằng chứng reducer đã unregistered?
- [ ] Không dùng `HttpTestingController.cancelled` làm bằng chứng backend dừng command?
- [ ] Có nguồn dữ liệu có thẩm quyền duy nhất cho mỗi entity/cache và session state?

**Ghi nhớ:** `provideState` và `provideEffects` cho phép đăng ký NgRx feature theo route, nhưng **vòng đời đăng ký không tự trùng với việc người dùng rời trang**. Angular có thể reuse component và giữ route injector; cơ chế `withAutoCleanupInjectors` chỉ có ở phiên bản hỗ trợ và phải được bật/kiểm cùng `RouteReuseStrategy`. Vì vậy hãy quản lý **phiên feature** bằng actions `entered/left/reset`, quản lý **HTTP cũ** bằng `switchMap`/`takeUntil`, bảo vệ **state commit** bằng `requestId`, và kiểm **tháo provider/reducer** bằng integration test riêng nếu đó là yêu cầu. Dữ liệu server/cache, trạng thái UI và các công việc backend có owner khác nhau — đừng gom chúng thành một giả định “unload route”.

---

### Tài liệu tham khảo

- [NgRx — Store](https://ngrx.io/guide/store): root store, state, actions, reducers và selectors.
- [NgRx — Effects](https://ngrx.io/guide/effects): `provideEffects` tại root/feature, xử lý action stream và I/O.
- [NgRx — provideState](https://ngrx.io/api/store/provideState): đăng ký feature reducer qua environment providers.
- [Angular — Route API](https://angular.dev/api/router/Route): `providers` tạo `EnvironmentInjector` cho route và children.
- [Angular — Customizing route behavior](https://angular.dev/guide/routing/customizing-route-behavior): `RouteReuseStrategy` và auto cleanup của unused route injectors.
- [Angular — withAutoCleanupInjectors](https://angular.dev/api/router/withAutoCleanupInjectors): opt-in cleanup cho Angular version hỗ trợ.
- [Angular — Debugging DI](https://angular.dev/guide/di/debugging-and-troubleshooting-di): vòng đời route injectors và các tình huống scope khác.
- [Angular — ActivatedRoute](https://angular.dev/api/router/ActivatedRoute): `paramMap`, cập nhật params khi component reuse.
- [Angular — Router testing](https://angular.dev/guide/routing/testing): `RouterTestingHarness` và tests điều hướng.
- [Angular — HttpTestingController](https://angular.dev/guide/http/testing): kiểm network requests và `cancelled` ở client.
- [RxJS — Higher-order mapping](https://rxjs.dev/guide/operators): `switchMap`, `takeUntil`, `catchError`, và unsubscribe.
