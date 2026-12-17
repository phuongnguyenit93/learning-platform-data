# Integration test từ dispatch qua effect đến cập nhật state

Một trang Angular cho phép người dùng tìm sản phẩm. Khi người dùng nhập **“signal”** rồi bấm tìm, giao diện phải chuyển ngay sang **đang tải**, một request GET được gửi, và sau khi server trả dữ liệu, Store phải chuyển sang **sẵn sàng** để component hiển thị đúng danh sách. Nếu request lỗi, Store phải chuyển sang **lỗi**; nếu người dùng tìm từ khóa mới trước khi request cũ hoàn tất, kết quả cũ không được phép ghi đè state mới.

Việc test riêng một reducer hoặc một Effect chưa bảo đảm rằng **toàn bộ chuỗi tích hợp** thật sự chạy: reducer có thể đúng nhưng action sai tên; Effect có thể đúng nhưng chưa được đăng ký; HTTP mock có thể trả giá trị đúng nhưng request thực tế sai query; component có thể đọc selector khác với feature state được cập nhật. Bài này tập trung kiểm chứng **từ một lần `store.dispatch(...)` đến kết quả state mà component sẽ đọc**, với dependency I/O được điều khiển an toàn.

Bài **“Integration test từ dispatch qua effect đến cập nhật state”** thuộc chương **Kiểm thử NgRx** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS, NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài sử dụng Angular standalone, NgRx Store + Effects, RxJS và `HttpTestingController`. Những đoạn code mang tên file theo vai trò để bạn chuyển vào dự án; toàn bộ giải thích nằm trong một tài liệu này.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **unit test reducer**, **unit test Effect**, **integration test Store + Effects + HTTP fake** và **component integration test**.
2. Thiết lập `TestBed` với `provideStore`, `provideState`, `provideEffects`, `provideHttpClient` và `provideHttpClientTesting` đúng thứ tự.
3. Dispatch action qua **Store thật** và kiểm reducer **đổi sang loading trước khi HTTP được flush**.
4. Kiểm API method, URL, query, số request, HTTP success/error và state sau response.
5. Kiểm chuỗi action input → Effect → action output → reducer, nhưng không tạo **hai subscription Effect**.
6. Dùng `store.selectSignal` hoặc selector để xác minh state cuối, đồng thời kiểm reference immutability.
7. Thử `switchMap`: request A bị hủy khi request B đến; response/action cũ không ghi đè state B.
8. Kiểm Cancel/Reset theo `requestId`, thất bại rồi retry và source lỗi không làm Effect chết.
9. Test DOM component OnPush mà không dùng network thật hoặc timer tùy tiện.
10. Nhận biết ranh giới mà fake HTTP không kiểm được: backend idempotency, authorization, transaction commit và lifecycle phức tạp.

## 2. “Integration test” tích hợp những gì?

Ta muốn kiểm **một luồng có các cạnh nối thật**:

```mermaid
flowchart LR
  A["UI / test dispatch"] --> B["NgRx Store"]
  B --> C["Reducer: loading"]
  B --> D["NgRx Actions"]
  D --> E["Effect"]
  E --> F["ProductsApi"]
  F --> G["HttpClient"]
  G --> H["HttpTestingController"]
  H -->|flush 2xx / 5xx| G
  G --> E
  E --> I["Success/Failure action"]
  I --> B
  B --> J["Selector / selectSignal"]
  J --> K["Component OnPush / test assertion"]
```

Trong bài này, **người điều khiển backend giả** là test. Những phần vẫn chạy thật:

- NgRx **Store** reducer registration và `dispatch`.
- NgRx **Effects runtime** quan sát Actions và dispatch output actions.
- `ProductsApi` gọi `HttpClient` thật của Angular.
- `HttpClient` được thay **transport backend** bằng `provideHttpClientTesting`.
- Selector/`store.selectSignal` đọc state từ reducer thật.

Do đó đây không phải E2E tới server thật. Test cho độ tin cậy cao ở **ranh giới Angular/NgRx/HTTP**, còn contract backend thật cần kiểm ở tầng riêng.

### 2.1. So sánh các tầng

| Tầng test | Thành phần thật | Thành phần giả | Chứng minh được |
|---|---|---|---|
| Reducer unit | Hàm reducer | Không cần API | Transition thuần và guard |
| Selector unit | Projector hoặc selector | State fixture | Read model/derived value |
| Effect unit | Effect instance/stream | `provideMockActions`, API spy | Action input → output và concurrency |
| **NgRx integration** | Store, feature reducer, Effects, HttpClient, selectors | HTTP testing backend | **dispatch → HTTP → state** |
| Component integration | Thêm Angular component/template | HTTP testing backend | **dispatch → state → DOM** |
| Backend contract | Server/API thật | Mock bên ngoài nếu có | Version, auth, idempotency, domain rules |
| E2E | App chạy qua browser/backend | Tùy môi trường | Hành vi người dùng xuyên nhiều tầng |

**Không nhất thiết tích hợp mọi thứ vào một test.** Nếu chỉ cần kiểm mapping HTTP error thành Failed action, unit test Effect nhanh hơn. Nếu cần bắt lỗi “quên `provideEffects` nên không có request”, integration test cần **Store + Effects runtime** thật.

### 2.2. Bốn quan sát khác nhau

Một test tích hợp đủ tốt thường đo:

- **State trước response:** reducer đã nhận yêu cầu và chuyển sang loading?
- **I/O:** Effect đã gửi đúng GET, đúng query, đúng số lần?
- **Outcome:** sau `flush`, action success/error có được phát và state có chuyển đúng?
- **Race/lifecycle:** request cũ có bị hủy, action lỗi thời có bị chặn và source còn nhận lệnh mới?

Chỉ kiểm `expect(apiSpy.search).toHaveBeenCalled()` chưa đủ để khẳng định Store được cập nhật.

## 3. Hợp đồng nghiệp vụ của ví dụ

Trang có một **vùng tìm kiếm hiện hành**, mỗi lần user bấm Search tạo một `requestId` duy nhất trong phạm vi phiên.

| Sự kiện | State trước HTTP | State sau outcome |
|---|---|---|
| Search Requested(A, r1) | `phase='loading'`, query A, ID r1, xóa danh sách cũ | Đợi response |
| GET A trả danh sách | — | `phase='ready'`, items canonical, activeRequestId=null |
| GET A trả `[]` | — | `phase='ready'`, items rỗng (không phải lỗi) |
| GET A lỗi 503 | — | `phase='error'`, thông báo an toàn |
| Search Requested(B, r2) khi A pending | B là request hiện hành, A bị Effect hủy | Chỉ response B có quyền commit |
| Search Canceled(r2) | Đang loading r2 | Về idle, hủy inner r2 |
| Search Canceled(r1) khi B pending | B giữ nguyên | B tiếp tục |
| Page Reset | Trở về initial state | Hủy mọi request hiện hành |
| Search Requested sau lỗi | Lại loading | Thành công/lỗi tùy request mới |

**Chính sách UI được chọn:** xóa `items` khi bắt đầu lượt mới để tránh hiện danh sách A dưới query B. Ứng dụng có thể cố ý giữ dữ liệu cũ như *stale-while-revalidate*, nhưng khi đó phải mô hình rõ nhãn stale và query owner. Ví dụ này chọn state đơn giản để dễ xác minh.

### 3.1. Tại sao vừa cần `switchMap` vừa cần `requestId`?

- `switchMap` unsubscribe **inner request** khi một action Search Requested mới đến.
- `requestId` trong reducer ngăn **action outcome lỗi thời** được dispatch từ nguồn khác (SDK callback, duplicate response hoặc feature khác) ghi lên state.
- `pageReset` xóa request ID để mọi response thuộc phiên cũ mất quyền commit.

`switchMap` không thay thế reducer guard; reducer guard không tự hủy HTTP. Hai lớp bảo vệ có ý nghĩa khác nhau.

## 4. Model dữ liệu và trạng thái

```ts
// products.model.ts
export interface Product {
  readonly id: string;
  readonly name: string;
}

export type SearchPhase = 'idle' | 'loading' | 'ready' | 'error';

export interface ProductsState {
  readonly phase: SearchPhase;
  readonly query: string;
  readonly activeRequestId: string | null;
  readonly items: readonly Product[];
  readonly message: string | null;
}

export const initialProductsState: ProductsState = {
  phase: 'idle',
  query: '',
  activeRequestId: null,
  items: [],
  message: null
};
```

`initialProductsState` chỉ là **giá trị khởi tạo**. Nó không tự kích hoạt HTTP. `Store` chỉ đổi trạng thái khi reducer xử lý một action.

Các trường có ý nghĩa:

- `phase`: read model cho loading/ready/error, không trộn lỗi với danh sách rỗng.
- `query`: query mà state hiện hành đang biểu diễn.
- `activeRequestId`: lượt đang chờ; về null khi hoàn tất/hủy.
- `items`: kết quả hiển thị; luôn cập nhật bất biến.
- `message`: câu báo lỗi đã được chuẩn hóa, không chứa HTTP raw error body.

### 4.1. Bất biến cần bảo toàn

1. `phase='loading'` thường đi cùng `activeRequestId !== null`.
2. `phase='ready'` hoặc `'error'` đi cùng `activeRequestId === null`.
3. Success/Failed chỉ có quyền commit nếu **requestId và query cùng khớp** với request hiện hành.
4. Page Reset đưa state về giá trị ban đầu; mọi outcome cũ bị bỏ qua.
5. Empty result là `ready` với `items=[]`, không phải `error`.
6. Reducer không mutate `state`/`items` cũ; selector/OnPush dựa vào tính bất biến.

Nếu nghiệp vụ cần loading song song nhiều query, phải thay `activeRequestId` đơn bằng map theo key. Bài này chủ ý mô hình **một panel latest-wins**.

## 5. Typed actions: input, outcome và lệnh hủy

```ts
// products.actions.ts
import { createAction, props } from '@ngrx/store';
import { Product } from './products.model';

export const searchRequested = createAction(
  '[Products Page] Search Requested',
  props<{ query: string; requestId: string }>()
);

export const searchSucceeded = createAction(
  '[Products API] Search Succeeded',
  props<{
    query: string;
    requestId: string;
    products: readonly Product[];
  }>()
);

export const searchFailed = createAction(
  '[Products API] Search Failed',
  props<{
    query: string;
    requestId: string;
    message: string;
  }>()
);

export const searchCanceled = createAction(
  '[Products Page] Search Canceled',
  props<{ requestId: string }>()
);

export const pageReset = createAction(
  '[Products Page] Page Reset'
);
```

Action **Requested** là ý định, chưa phải Success. Ngược lại, action **Succeeded** phải đến từ response đã được mapper chấp nhận, không phải từ component tự tuyên bố request đã thành công.

### 5.1. Request ID lấy ở đâu?

Trong test, dùng những ID **cố định** như `r1`, `r2` để kết quả tái lập được. Trong app, component/facade tạo ID trước dispatch, không tạo random trong reducer:

```ts
// Ví dụ local UI service; trong app đa phiên cần ID đủ unique
// trên toàn phạm vi có thể còn response đang bay.
export class RequestIdSource {
  private n = 0;

  next(): string {
    this.n += 1;
    return 'search-' + this.n;
  }
}
```

Nếu có nhiều tabs, tenant hoặc request có thể còn sống qua logout, cần `sessionGeneration`/tenant scope và ID không bị dùng lại tùy tiện. ID không phải bí mật bảo mật; backend vẫn kiểm auth.

## 6. Reducer thật: loading, ready, error và guard stale result

```ts
// products.reducer.ts
import { createFeature, createReducer, on } from '@ngrx/store';
import {
  ProductsState, initialProductsState
} from './products.model';
import {
  searchRequested, searchSucceeded,
  searchFailed, searchCanceled, pageReset
} from './products.actions';

export const productsFeature = createFeature({
  name: 'products',
  reducer: createReducer(
    initialProductsState,

    on(searchRequested, (state, { query, requestId }): ProductsState => ({
      ...state,
      phase: 'loading',
      query,
      activeRequestId: requestId,
      items: [],
      message: null
    })),

    on(searchSucceeded, (
      state, { query, requestId, products }
    ): ProductsState => {
      if (state.phase !== 'loading' ||
          state.activeRequestId !== requestId ||
          state.query !== query) {
        return state;
      }

      return {
        ...state,
        phase: 'ready',
        activeRequestId: null,
        items: [...products],
        message: null
      };
    }),

    on(searchFailed, (
      state, { query, requestId, message }
    ): ProductsState => {
      if (state.phase !== 'loading' ||
          state.activeRequestId !== requestId ||
          state.query !== query) {
        return state;
      }

      return {
        ...state,
        phase: 'error',
        activeRequestId: null,
        items: [],
        message
      };
    }),

    on(searchCanceled, (
      state, { requestId }
    ): ProductsState =>
      state.phase === 'loading' &&
      state.activeRequestId === requestId
        ? { ...initialProductsState }
        : state
    ),

    on(pageReset, (): ProductsState => ({
      ...initialProductsState
    }))
  )
});
```

`createFeature` với `name:'products'` cung cấp selector feature `productsFeature.selectProductsState` và các field selectors như `selectPhase`, `selectItems`, `selectActiveRequestId`.

### 6.1. Vì sao kiểm cả `phase` lẫn ID?

Ví dụ outcome của `r1` đến **sau** khi `r1` đã hoàn tất; `activeRequestId` đã là null. Reducer bỏ qua. Nếu một request mới r2 đang loading, outcome cũ cũng bị bỏ. `phase` giúp làm rõ rằng chỉ một **operation còn pending** mới có quyền commit.

### 6.2. Vì sao success sao chép mảng?

`items: [...products]` giúp tách mảng Store khỏi mảng được cấp bởi adapter HTTP test/service. Trong hệ thống thật, nên đảm bảo các object con cũng không bị mutate sau khi đi vào Store; `readonly` là kiểm tra ở TypeScript, không làm deep freeze runtime.

### 6.3. Hạn chế của ví dụ reducer

- Không validate schema HTTP body ở runtime; production nên validate DTO ở data boundary nếu input không tin cậy.
- Mọi request đều dùng một panel. Nhiều panel cần `pendingByKey` hoặc feature instances riêng.
- `pageReset` reset state và hủy request, nhưng nếu một phiên mới có thể dùng lại ID cũ trong cùng namespace, cần thêm session key/generation.
- Không tự gửi lại GET; retry là **intent mới** với ID mới.
- Không dùng reducer để gọi HTTP hay tạo random request ID.

## 7. API thật với HttpClient, nhưng backend được giả trong test

```ts
// products.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient, HttpErrorResponse
} from '@angular/common/http';
import { Observable } from 'rxjs';
import { Product } from './products.model';

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>(
      '/api/products',
      { params: { q: query } }
    );
  }
}

export function safeSearchError(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) {
    return 'Không thể thực hiện tìm kiếm.';
  }

  if (error.status === 0) {
    return 'Không thể kết nối mạng.';
  }
  if (error.status === 401 || error.status === 403) {
    return 'Không có quyền truy cập dữ liệu.';
  }
  if (error.status >= 500) {
    return 'Dịch vụ tìm kiếm tạm thời gián đoạn.';
  }

  return 'Không thể tải kết quả tìm kiếm.';
}
```

**Hợp đồng:** API trả một danh sách sản phẩm, có thể rỗng; HTTP failures đi vào error channel. `HttpClient` là **cold Observable**: một subscription thường kích hoạt một GET. Cùng một request Observable được subscribe hai lần có thể gửi **hai GET** nếu chưa share.

`safeSearchError` chỉ đưa message an toàn tới Store; không sao chép raw error body, token, URL nhạy cảm hoặc stack trace lên actions. Server-side authorization không thể được bảo đảm bởi một error mapper phía client.

## 8. Effect thật: HTTP, `switchMap`, Cancel/Reset và bắt lỗi đúng tầng

```ts
// products.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, defer, filter, map,
  of, switchMap, takeUntil
} from 'rxjs';
import {
  searchRequested, searchSucceeded, searchFailed,
  searchCanceled, pageReset
} from './products.actions';
import { ProductsApi, safeSearchError } from './products.api';

@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ProductsApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(searchRequested),
      switchMap(({ query, requestId }) =>
        // defer chuyển cả lỗi throw đồng bộ của API adapter
        // thành error channel của Observable.
        defer(() => this.api.search(query)).pipe(
          map(products => searchSucceeded({
            query, requestId, products
          })),
          // Catch ở trong inner để outer Actions còn lắng nghe.
          catchError((error: unknown) =>
            of(searchFailed({
              query, requestId,
              message: safeSearchError(error)
            }))
          ),
          // Hủy đúng lượt hoặc khi page reset.
          takeUntil(
            this.actions$.pipe(
              ofType(searchCanceled, pageReset),
              filter(action =>
                action.type === pageReset.type ||
                ('requestId' in action &&
                 action.requestId === requestId)
              )
            )
          )
        )
      )
    )
  );
}
```

### 8.1. Chính sách concurrency

- **Search Requested B** tới khi A pending: `switchMap` unsubscribe inner A, rồi subscribe B.
- **Cancel(r2)**: chỉ hủy inner có ID r2, không tác động r1 không khớp.
- **Page Reset**: hủy inner hiện hành.
- **A lỗi**: `catchError` phát Failed(A) rồi inner hoàn tất; outer Effect vẫn nhận Search Requested B.
- **A thành công**: `map` phát Succeeded(A) và NgRx runtime dispatch action đó vào Store.

`takeUntil` chỉ ở **inner request**. Nếu đặt `takeUntil(pageReset)` lên toàn bộ `actions$` rồi outer complete, sau Reset effect có thể **không còn lắng nghe** cho lần tìm kiếm tiếp theo.

### 8.2. Vì sao `defer` có ích?

Một API adapter có thể throw đồng bộ do mapper bug hoặc validation, trước khi trả Observable:

```ts
// Khi không có defer, throw trước .pipe(...) có thể thoát
// khỏi projection và ảnh hưởng outer Effect.
switchMap(query => this.api.search(query).pipe(...))
```

`defer(() => this.api.search(query))` đưa công việc factory vào Observable, cho phép inner `catchError` nhận exception. Trong production, API service vẫn nên có contract nhất quán trả Observable thay vì throw ngẫu nhiên.

### 8.3. Effects không phải nơi cập nhật Store trực tiếp

Effect này không gọi `store.dispatch` thủ công trong `tap`. Với `createEffect` mặc định, **NgRx Effects runtime** nhận action mà Observable phát ra và dispatch nó. Reducer giữ quyền quyết định transition. Đừng vừa trả action vừa dispatch nó thủ công để tránh double action.

### 8.4. Một rủi ro: hủy HTTP không có nghĩa hủy server mutation

Ví dụ này dùng **GET**. Với POST/PUT/DELETE, `unsubscribe` có thể dừng client observer nhưng không chứng minh server đã rollback transaction. Nếu chuyển ví dụ sang lưu dữ liệu, cần operation ID, idempotency, version/correlation và reconcile khi outcome bất định. HTTP mock chỉ chứng minh phần client.

## 9. Selector và đường đọc state

```ts
// products.selectors.ts
import { createSelector } from '@ngrx/store';
import { productsFeature } from './products.reducer';

export const selectProductNames = createSelector(
  productsFeature.selectItems,
  items => items.map(item => item.name)
);

export const selectIsBusy = createSelector(
  productsFeature.selectPhase,
  phase => phase === 'loading'
);
```

Selectors nên **thuần**. Chúng không gọi API và không dispatch action. Với test tích hợp, có hai đường đọc thuận tiện:

```ts
const state = store.selectSignal(
  productsFeature.selectProductsState
);

expect(state().phase).toBe('loading');
```

Hoặc đọc Observable `store.select(...)` bằng subscriber có cleanup. `selectSignal` phù hợp khi kiểm ngay sau `dispatch`/`flush` vì là Signal đọc state hiện tại đồng bộ.

### 9.1. Đọc state khác với render DOM

`expect(state().items).toEqual([...])` chứng minh Store đã cập nhật. Nó **không** chứng minh template đã render; để kiểm OnPush và binding, thêm một component integration test ở phần sau.

### 9.2. Không dùng `MockStore` nếu muốn kiểm reducer thật

`MockStore.setState(...)` hữu ích cho unit test component/selector phụ thuộc Store, nhưng **bỏ qua bước reducer chuyển từ Requested sang loading**. Trong bài này, cần `provideStore` + `provideState` thật để quan sát đúng chuỗi dispatch → reducer → effect → reducer.

## 10. Thiết lập integration TestBed: dùng Store và Effects thật

Phần test trọng tâm dưới đây không dùng `provideMockActions`, không dùng `provideMockStore` và không gọi `effects.search$.subscribe()` thủ công. Ta cần một **NgRx runtime đã được đăng ký** để action được dispatch qua Store và kết quả Effect quay lại reducer thật.

### 10.1. Một bộ providers đủ và đúng thứ tự

```ts
// products.integration.spec.ts
import { Signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Store, provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, TestRequest,
  provideHttpClientTesting
} from '@angular/common/http/testing';

import { ProductsState } from './products.model';
import { productsFeature } from './products.reducer';
import { ProductsEffects } from './products.effects';
import {
  searchRequested, searchSucceeded,
  searchCanceled, pageReset
} from './products.actions';

describe('Products dispatch -> Effect -> Store integration', () => {
  let store: Store;
  let http: HttpTestingController;
  let state: Signal<ProductsState>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(productsFeature),
        provideEffects(ProductsEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
    state = store.selectSignal(
      productsFeature.selectProductsState
    );
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  function expectSearch(query: string): TestRequest {
    return http.expectOne(
      req =>
        req.url === '/api/products' &&
        req.params.get('q') === query
    );
  }

  // Những it() sau nằm trong describe này.
});
```

**Giải thích providers:**

- `provideStore()`: tạo Store root thật. Nếu trong application đã có Store root, không gọi lần hai ở một route chỉ vì muốn thêm feature.
- `provideState(productsFeature)`: đăng ký reducer cho feature `products`.
- `provideEffects(ProductsEffects)`: đăng ký Effect **với runtime tự subscribe và dispatch output**.
- `provideHttpClient()`: cấp HttpClient.
- `provideHttpClientTesting()`: thay backend HTTP bằng backend giả của Angular; đặt **sau** `provideHttpClient()` để không ghi đè sai provider.
- `TestBed.inject(Store)`: lấy Store thật; `store.selectSignal(...)` quan sát state.

Các APIs trên dành cho cấu hình Angular/NgRx hiện đại. Nếu dự án dùng NgModule hoặc phiên bản khác, chọn cách đăng ký tương đương, giữ nguyên **contract của test**.

### 10.2. Vì sao không dùng `provideMockActions` trong test này?

`provideMockActions` thay đầu vào `Actions` của một Effect bằng Observable do test tự phát. Nó lý tưởng để **unit test Effect**, nhưng nếu ta vẫn dispatch qua Store thật thì Effect có thể **không còn nghe các dispatch ấy** nữa vì nguồn Actions bị thay thế.

Ở đây, **nguồn Actions là NgRx runtime thật**. Ta không cần tự cấp `Subject<Action>`. Việc phát `searchRequested` thực hiện bằng `store.dispatch`.

### 10.3. Vì sao không tự subscribe `effects.search$`?

`provideEffects(ProductsEffects)` đã yêu cầu runtime subscribe và dispatch kết quả. Nếu test còn gọi:

```ts
// Sai trong integration setup ở trên:
const effects = TestBed.inject(ProductsEffects);
effects.search$.subscribe();
```

thì **có thể tạo subscription thứ hai** vào Effect. Cùng một input action có thể gọi API hai lần, hoặc làm test thấy một output được xử lý ngoài ý muốn. Đừng dùng cách “tự subscribe để Effect bắt đầu chạy”; kiểm lại registration của NgRx runtime nếu không thấy HTTP.

### 10.4. Vì sao `http.verify` ở `afterEach`?

`HttpTestingController.verify` bắt các request **chưa được giải quyết/match** mà test không kiểm soát, giúp phát hiện I/O thừa. Trong test có request bị hủy có chủ đích, `ignoreCancelled:true` cho phép bỏ qua những request bị cancel; test vẫn phải **assert `req.cancelled` đúng chỗ**, không để option ấy che regression hủy.

### 10.5. Một chú ý về `TestBed`

Mỗi test nên cấu hình providers **trước khi injector được khởi tạo**. Không gọi `TestBed.configureTestingModule(...)` sau khi đã `inject(Store)` trong cùng spec, vì TestBed có thể đã freeze cấu hình. Để kiểm một wiring khác, dùng `describe`/`beforeEach` riêng.

## 11. Test số 1: initial state và không có HTTP trước intent

Mục tiêu: chứng minh **đăng ký Effect không tự gọi API search** khi chưa có action yêu cầu.

```ts
it('initial state idle và chưa gửi HTTP', () => {
  expect(state()).toEqual({
    phase: 'idle',
    query: '',
    activeRequestId: null,
    items: [],
    message: null
  });

  http.expectNone(req => req.url === '/api/products');
});
```

**Vì sao test này đáng giá?** Một Effect vô tình gọi API ngay khi tạo (ví dụ đặt `startWith(searchRequested(...))` hoặc gọi API ngoài subscription) sẽ tạo HTTP ngoài contract. Mô hình mong muốn chỉ tìm kiếm khi nhận intent.

## 12. Test số 2: dispatch trước flush phải tạo loading

Ta dispatch action r1, nhưng **chưa** `flush` GET:

```ts
it('dispatch -> reducer chuyển loading trước response', () => {
  const before = state();

  store.dispatch(searchRequested({
    query: 'angular',
    requestId: 'r1'
  }));

  const pending = state();

  expect(before.phase).toBe('idle');
  expect(before).not.toBe(pending);
  expect(pending).toEqual({
    phase: 'loading',
    query: 'angular',
    activeRequestId: 'r1',
    items: [],
    message: null
  });

  const req = expectSearch('angular');
  expect(req.request.method).toBe('GET');

  // Để hoàn tất test: không bỏ request đang pending.
  req.flush([]);
});
```

Điều test này chứng minh:

1. `dispatch(searchRequested)` thật sự đi qua reducer đã đăng ký.
2. Store có loading **khi HTTP chưa trả kết quả**.
3. Effect thật sự phát GET cho query hiện hành.
4. State cũ không bị mutate: `before !== pending`.

Nó chưa chứng minh response có thể commit dữ liệu. Test success ở phần tiếp theo bổ sung điều đó.

### 12.1. Lỗi test rất phổ biến: flush quá sớm

```ts
store.dispatch(searchRequested({ query: 'x', requestId: 'r1' }));
http.expectOne('/api/products?q=x').flush([]);

// Chỉ kiểm state sau flush: bạn đã bỏ qua loading!
expect(state().phase).toBe('ready');
```

Test cuối có thể pass ngay cả khi reducer không chuyển loading đúng. **Assert loading trước `flush`** là cách đơn giản để bắt bug này.

## 13. Test số 3: success, canonical results và selector

### 13.1. GET thành công trả đúng danh sách

```ts
it('HTTP success -> Effect action -> reducer ready', () => {
  store.dispatch(searchRequested({
    query: 'signal',
    requestId: 'r1'
  }));

  expect(state().phase).toBe('loading');

  const request = expectSearch('signal');
  expect(request.request.method).toBe('GET');
  expect(request.request.params.get('q')).toBe('signal');

  const products = [
    { id: 'P01', name: 'Angular Signals' },
    { id: 'P02', name: 'RxJS' }
  ];

  request.flush(products);

  expect(state().phase).toBe('ready');
  expect(state().query).toBe('signal');
  expect(state().activeRequestId).toBeNull();
  expect(state().items).toEqual(products);
  expect(state().message).toBeNull();
});
```

**Chuỗi đã được chứng minh tới đâu?** NgRx Effect phát `searchSucceeded` qua runtime; reducer nhận action và đưa state sang ready. Nếu `provideEffects` bị thiếu hoặc HTTP URL bị sai, test không đạt.

### 13.2. Empty success không được thành error

```ts
it('HTTP 200 với [] là ready, không phải failed', () => {
  store.dispatch(searchRequested({
    query: 'not-found',
    requestId: 'r2'
  }));

  expectSearch('not-found').flush([]);

  expect(state().phase).toBe('ready');
  expect(state().items).toEqual([]);
  expect(state().message).toBeNull();
});
```

Một danh sách rỗng từ API hợp lệ không đồng nghĩa không kết nối được. Nếu UI muốn hiện “Không có kết quả”, đó là read-model logic: `phase='ready'` và `items.length === 0`.

### 13.3. Kiểm selector dẫn xuất, không chỉ raw state

```ts
import { selectProductNames } from './products.selectors';

it('selector danh sách tên phản ánh response', () => {
  const names = store.selectSignal(selectProductNames);

  expect(names()).toEqual([]);

  store.dispatch(searchRequested({
    query: 'rxjs',
    requestId: 'r3'
  }));
  expectSearch('rxjs').flush([
    { id: 'P02', name: 'RxJS' },
    { id: 'P03', name: 'NgRx Store' }
  ]);

  expect(names()).toEqual(['RxJS', 'NgRx Store']);
});
```

Nếu component đọc `selectProductNames` nhưng feature reducer trả sai field, test selector tích hợp có thể bắt được lỗi mà test riêng Effect không thấy.

### 13.4. Kiểm không mutate state cũ

```ts
it('reducer tạo snapshots bất biến qua loading và ready', () => {
  const initial = state();

  store.dispatch(searchRequested({
    query: 'angular', requestId: 'r4'
  }));

  const loading = state();
  expect(loading).not.toBe(initial);
  expect(initial.phase).toBe('idle');

  expectSearch('angular').flush([
    { id: 'P01', name: 'Angular' }
  ]);

  const ready = state();
  expect(ready).not.toBe(loading);
  expect(loading.phase).toBe('loading');
  expect(loading.items).toEqual([]);
  expect(ready.items).toEqual([
    { id: 'P01', name: 'Angular' }
  ]);
});
```

NgRx runtime có thể bật runtime checks để phát hiện mutation; test snapshot cụ thể bổ sung **bằng chứng về hợp đồng immutability** tại các transition chính.

## 14. Test số 4: action outcome thực sự đã đi qua runtime

Kiểm state sau `flush` đã cho thấy toàn chuỗi hoạt động. Khi cần xem **action output** của Effect, có thể đăng ký **listener thụ động** vào NgRx `Actions`, không subscribe Effect lần hai.

```ts
import { Action } from '@ngrx/store';
import { Actions, ofType } from '@ngrx/effects';
import {
  searchSucceeded, searchFailed
} from './products.actions';

it('runtime phát action Succeeded đúng requestId', () => {
  const observed: Action[] = [];

  const subscription = TestBed.inject(Actions).pipe(
    ofType(searchSucceeded, searchFailed)
  ).subscribe(action => observed.push(action));

  try {
    store.dispatch(searchRequested({
      query: 'signal', requestId: 'r5'
    }));

    expect(observed).toEqual([]);

    expectSearch('signal').flush([
      { id: 'P01', name: 'Signals' }
    ]);

    expect(observed).toEqual([
      searchSucceeded({
        query: 'signal',
        requestId: 'r5',
        products: [
          { id: 'P01', name: 'Signals' }
        ]
      })
    ]);

    expect(state().phase).toBe('ready');
  } finally {
    subscription.unsubscribe();
  }
});
```

NgRx `Actions` ở đây là stream các actions do runtime cung cấp, người nghe chỉ quan sát, không dispatch thêm. Test này bắt lỗi mapping `requestId`/query trong output; **state assertions vẫn quan trọng** vì action đúng không tự đảm bảo reducer đúng.

### 14.1. Không lẫn ngữ nghĩa action observer với Effects runner

Subscription vào `TestBed.inject(Actions)` **chỉ nghe các actions**. Nó không làm Effect chạy hai lần. Subscription vào `effects.search$` thủ công, trong khi `provideEffects` đã đăng ký, mới có nguy cơ nhân đôi pipeline I/O.

### 14.2. Không dùng `Actions` để ép state

Đừng tự `next(...)` vào Actions của Store thật trong một integration test để giả dispatch. Để đi qua reducer + Effects đúng đường, gọi **`store.dispatch(action)`**. `provideMockActions` dành cho unit test Effects với source riêng.

## 15. Test số 5: HTTP error → Failed action → error state

`HttpClient` đưa status 4xx/5xx vào error channel. `catchError` trong Effect phải phát Failed để reducer cập nhật state.

```ts
it('HTTP 503 chuyển state sang error', () => {
  store.dispatch(searchRequested({
    query: 'signal',
    requestId: 'r6'
  }));

  expect(state().phase).toBe('loading');

  expectSearch('signal').flush(
    { code: 'UPSTREAM_UNAVAILABLE' },
    {
      status: 503,
      statusText: 'Service Unavailable'
    }
  );

  expect(state().phase).toBe('error');
  expect(state().activeRequestId).toBeNull();
  expect(state().items).toEqual([]);
  expect(state().message).toBe(
    'Dịch vụ tìm kiếm tạm thời gián đoạn.'
  );
});
```

**Vì sao không assert raw response body?** Store chỉ nhận message an toàn; nếu API trả stack trace, token hoặc dữ liệu nhạy cảm, không nên đưa nguyên bản vào action/state.

### 15.1. HTTP network error và lỗi quyền

`HttpTestingController` cũng cho phép mô phỏng network error bằng `req.error(new ProgressEvent('error'))`, thường dẫn tới `HttpErrorResponse.status===0`.

```ts
it('network error -> message kết nối', () => {
  store.dispatch(searchRequested({
    query: 'angular',
    requestId: 'r7'
  }));

  expectSearch('angular').error(
    new ProgressEvent('error')
  );

  expect(state().phase).toBe('error');
  expect(state().message).toBe(
    'Không thể kết nối mạng.'
  );
});
```

Với 401/403, reducer vẫn dùng `phase='error'`; việc chuyển route đăng nhập hay refresh token là **chính sách nghiệp vụ bên ngoài ví dụ**. Không tùy tiện đặt `pageReset` vào error mapper nếu ứng dụng cần bảo toàn query cho retry.

## 16. Test số 6: lỗi rồi retry — Effect phải còn sống

Một anti-pattern:

```ts
// Phản ví dụ:
this.actions$.pipe(
  ofType(searchRequested),
  switchMap(a => api.search(a.query)),
  catchError(() => of(searchFailed({ /* ... */ })))
);
// Catch outer có thể kết thúc cả stream nhận commands.
```

Test **error → action mới → success** sẽ bắt bug này.

```ts
it('sau 503, request mới vẫn chạy và thành công', () => {
  store.dispatch(searchRequested({
    query: 'signal', requestId: 'r8'
  }));

  expectSearch('signal').flush(
    { code: 'FAILED' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(state().phase).toBe('error');

  // Retry cùng query nhưng ID mới.
  store.dispatch(searchRequested({
    query: 'signal', requestId: 'r9'
  }));

  expect(state().phase).toBe('loading');
  expect(state().activeRequestId).toBe('r9');

  expectSearch('signal').flush([
    { id: 'P01', name: 'Signals' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items).toEqual([
    { id: 'P01', name: 'Signals' }
  ]);
});
```

Không áp `distinctUntilChanged` chỉ theo query lên **explicit Search Requested** nếu UX cho phép Retry/Refresh cùng query. Cùng query không có nghĩa cùng **operation**.

### 16.1. Cần test lại ngay sau Cancel và Reset

Nếu `takeUntil` đặt sai ở outer, một Page Reset đầu có thể làm effect không còn xử lý action mới. Vì thế test phải có **Search Requested sau Reset**, không chỉ kiểm request cũ bị hủy.

## 17. Test số 7: `switchMap` hủy A, chỉ B được commit

Timeline:

```text
t0: dispatch Search Requested('A','r1')
    -> Store loading A, HTTP A pending

t1: dispatch Search Requested('B','r2')
    -> Store loading B, Effect unsubscribe HTTP A
    -> HTTP B pending

t2: HTTP B trả products B
    -> Store ready B

t3: stale Search Succeeded(A,r1) từ nguồn khác
    -> Reducer từ chối, Store vẫn ready B
```

### 17.1. Test nguyên chuỗi

```ts
it('B thay A: hủy HTTP A và không nhận stale outcome', () => {
  store.dispatch(searchRequested({
    query: 'A', requestId: 'r1'
  }));
  const reqA = expectSearch('A');

  expect(state().phase).toBe('loading');
  expect(state().query).toBe('A');

  store.dispatch(searchRequested({
    query: 'B', requestId: 'r2'
  }));
  const reqB = expectSearch('B');

  expect(reqA.cancelled).toBeTrue();
  expect(state().phase).toBe('loading');
  expect(state().query).toBe('B');
  expect(state().activeRequestId).toBe('r2');

  // Một outcome lỗi thời có thể xuất hiện từ nguồn khác:
  store.dispatch(searchSucceeded({
    query: 'A',
    requestId: 'r1',
    products: [{ id: 'OLD', name: 'Stale A' }]
  }));

  expect(state().phase).toBe('loading');
  expect(state().query).toBe('B');
  expect(state().items).toEqual([]);

  reqB.flush([
    { id: 'NEW', name: 'Current B' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().query).toBe('B');
  expect(state().items).toEqual([
    { id: 'NEW', name: 'Current B' }
  ]);

  // A đến trễ ngay cả sau B commit cũng không được ghi đè:
  store.dispatch(searchSucceeded({
    query: 'A',
    requestId: 'r1',
    products: [{ id: 'OLD2', name: 'Stale Again' }]
  }));

  expect(state().items).toEqual([
    { id: 'NEW', name: 'Current B' }
  ]);
});
```

**Không gọi `reqA.flush(...)` sau khi request bị cancel.** `HttpTestingController` không mô phỏng một HTTP response được gửi qua subscription đã unsubscribe. Để thử “stale response” ở mức state, ta **dispatch outcome cũ trực tiếp** và kiểm reducer guard. Hai assertions bảo vệ hai tầng:

1. `reqA.cancelled === true`: cancellation của inner HTTP phía client.
2. Dispatch Succeeded(A,r1) không thay state: guard ở reducer khi action lỗi thời xuất hiện từ nơi khác.

### 17.2. Nếu chỉ kiểm B success thì còn thiếu gì?

Một pipeline có thể cho B thắng nhưng vẫn giữ A pending, gây tốn tài nguyên. Ngược lại, Effect có thể hủy A nhưng reducer không guard outcome từ source ngoài. Test cần kiểm **cả teardown lẫn state authorization**.

## 18. Test số 8: Cancel theo ID và Reset toàn màn hình

### 18.1. Cancel đúng ID phải dừng request

```ts
it('Cancel r1 -> HTTP r1 cancelled và Store idle', () => {
  store.dispatch(searchRequested({
    query: 'rxjs', requestId: 'r1'
  }));

  const pending = expectSearch('rxjs');
  expect(pending.cancelled).toBeFalse();

  store.dispatch(searchCanceled({
    requestId: 'r1'
  }));

  expect(pending.cancelled).toBeTrue();
  expect(state().phase).toBe('idle');
  expect(state().activeRequestId).toBeNull();
  expect(state().items).toEqual([]);
});
```

### 18.2. Cancel ID cũ không được hủy lượt mới

```ts
it('Cancel r1 không ảnh hưởng B đang chạy ở r2', () => {
  store.dispatch(searchRequested({
    query: 'A', requestId: 'r1'
  }));
  const reqA = expectSearch('A');

  store.dispatch(searchRequested({
    query: 'B', requestId: 'r2'
  }));
  const reqB = expectSearch('B');

  expect(reqA.cancelled).toBeTrue();

  store.dispatch(searchCanceled({
    requestId: 'r1'
  }));

  expect(reqB.cancelled).toBeFalse();
  expect(state().phase).toBe('loading');
  expect(state().activeRequestId).toBe('r2');

  reqB.flush([{ id: 'B01', name: 'B result' }]);
  expect(state().phase).toBe('ready');
});
```

Nếu `takeUntil` chỉ dùng `ofType(searchCanceled)` mà không lọc `requestId`, bất kỳ Cancel nào cũng hủy B. Test này phát hiện trực tiếp sai sót đó.

### 18.3. Page Reset hủy request và không giết Effect

```ts
it('Reset hủy request, rồi tìm lại được', () => {
  store.dispatch(searchRequested({
    query: 'A', requestId: 'r1'
  }));
  const reqA = expectSearch('A');

  store.dispatch(pageReset());

  expect(reqA.cancelled).toBeTrue();
  expect(state()).toEqual({
    phase: 'idle',
    query: '',
    activeRequestId: null,
    items: [],
    message: null
  });

  // Stale success không được khôi phục dữ liệu trang đã reset.
  store.dispatch(searchSucceeded({
    query: 'A', requestId: 'r1',
    products: [{ id: 'OLD', name: 'Old' }]
  }));
  expect(state().items).toEqual([]);

  // Quan trọng: Effect vẫn nhận lệnh mới sau Reset.
  store.dispatch(searchRequested({
    query: 'C', requestId: 'r3'
  }));

  expectSearch('C').flush([
    { id: 'C01', name: 'New C' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items).toEqual([
    { id: 'C01', name: 'New C' }
  ]);
});
```

### 18.4. Cancel chưa đúng ID phải là no-op

```ts
it('Cancel sai ID không thay đổi pending request', () => {
  store.dispatch(searchRequested({
    query: 'A', requestId: 'r1'
  }));
  const req = expectSearch('A');

  const loading = state();
  store.dispatch(searchCanceled({
    requestId: 'unrelated'
  }));

  expect(state()).toBe(loading);
  expect(req.cancelled).toBeFalse();

  req.flush([]);
  expect(state().phase).toBe('ready');
});
```

**Lưu ý:** Cancel và Reset là **business actions**. Unsubscribe không tự khiến reducer biết nên trở về idle; reducer cần xử lý actions tương ứng. Nếu chỉ hủy HTTP ở Effect mà không cập nhật state, UI có thể đứng mãi ở `loading`.
## 19. Component integration test: từ nút bấm tới DOM OnPush

Đến đây ta đã chứng minh Store cập nhật. Muốn bảo đảm người dùng **nhìn thấy** dữ liệu đó, ta thêm component thật trong TestBed. Component chỉ dispatch action và đọc state qua Signal; không gọi HTTP trực tiếp.

### 19.1. Component tối giản nhưng có nhiều nhánh UI

```ts
// products-search.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import { searchRequested } from './products.actions';
import { productsFeature } from './products.reducer';

@Component({
  selector: 'app-products-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label>
      Từ khóa
      <input aria-label="Từ khóa"
             [value]="query"
             (input)="onQuery($event)" />
    </label>

    <button type="button" (click)="search()">
      Tìm kiếm
    </button>

    @switch (vm().phase) {
      @case ('loading') {
        <p role="status">Đang tải...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm().message }}</p>
      }
      @case ('ready') {
        @if (vm().items.length === 0) {
          <p>Không có kết quả</p>
        } @else {
          <ul>
            @for (product of vm().items; track product.id) {
              <li>{{ product.name }}</li>
            }
          </ul>
        }
      }
      @default {
        <p>Nhập từ khóa để tìm</p>
      }
    }
  `
})
export class ProductsSearchComponent {
  private readonly store = inject(Store);
  private nextRequest = 0;

  readonly vm = this.store.selectSignal(
    productsFeature.selectProductsState
  );

  query = '';

  onQuery(event: Event): void {
    const input = event.target as HTMLInputElement | null;
    this.query = input?.value ?? '';
  }

  search(): void {
    const query = this.query.trim();
    if (!query) return;

    // Duy nhất trong vòng đời component cho ví dụ này.
    // Nhiều phiên/tenants cần ID scope rộng hơn.
    this.nextRequest += 1;
    this.store.dispatch(searchRequested({
      query,
      requestId: 'ui-' + this.nextRequest
    }));
  }
}
```

- `vm()` đọc một **Signal từ Store**.
- `OnPush` không phải lý do để mutate DOM hoặc gọi `detectChanges` trong code production; Signal read trong template giúp Angular theo dõi dữ liệu.
- `search()` chỉ phát intent, không tự đánh dấu `phase='ready'`.
- `onQuery` đọc input event, nhưng chỉ click Search mới tạo request.
- Empty query được chặn ở UI của ví dụ; reducer/Effect mẫu vẫn nhận action từ các nguồn khác nếu cố dispatch empty query. Nếu yêu cầu domain là không bao giờ query rỗng, cần validate ở **action boundary/facade** thay vì chỉ phụ thuộc nút UI.

### 19.2. Test DOM: idle → loading → ready

```ts
// products-search.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

import { ProductsSearchComponent } from './products-search.component';
import { productsFeature } from './products.reducer';
import { ProductsEffects } from './products.effects';

describe('ProductsSearchComponent integration', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ProductsSearchComponent],
      providers: [
        provideStore(),
        provideState(productsFeature),
        provideEffects(ProductsEffects),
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

  it('click -> loading -> response -> danh sách trong DOM', () => {
    const fixture = TestBed.createComponent(
      ProductsSearchComponent
    );
    const http = TestBed.inject(HttpTestingController);

    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Nhập từ khóa để tìm');

    const input = fixture.nativeElement.querySelector(
      'input'
    ) as HTMLInputElement;

    input.value = 'signals';
    input.dispatchEvent(new Event('input'));

    const button = fixture.nativeElement.querySelector(
      'button'
    ) as HTMLButtonElement;

    button.click();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Đang tải');

    const req = http.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'signals'
    );

    expect(req.request.method).toBe('GET');

    req.flush([
      { id: 'P01', name: 'Angular Signals' },
      { id: 'P02', name: 'NgRx Effects' }
    ]);

    fixture.detectChanges();

    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Angular Signals');
    expect(text).toContain('NgRx Effects');
    expect(text).not.toContain('Đang tải');

    fixture.destroy();
  });
});
```

Đây là **component integration**: người dùng click thật trên button DOM, component dispatch, NgRx runtime chạy Effect, HTTP được flush và DOM render lại theo `store.selectSignal`. Test Store-only ở phần trước nhanh và dễ debug hơn; test DOM này tăng tự tin rằng wiring của template đúng.

### 19.3. Test error của DOM và accessibility

```ts
it('HTTP 503 hiển thị role alert', () => {
  const fixture = TestBed.createComponent(
    ProductsSearchComponent
  );
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  const input = fixture.nativeElement.querySelector(
    'input'
  ) as HTMLInputElement;
  input.value = 'angular';
  input.dispatchEvent(new Event('input'));

  (fixture.nativeElement.querySelector(
    'button'
  ) as HTMLButtonElement).click();

  const req = http.expectOne(request =>
    request.url === '/api/products' &&
    request.params.get('q') === 'angular'
  );

  req.flush(
    { code: 'BACKEND_FAILURE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  fixture.detectChanges();

  const alert = fixture.nativeElement.querySelector(
    '[role="alert"]'
  ) as HTMLElement;

  expect(alert).not.toBeNull();
  expect(alert.textContent).toContain(
    'Dịch vụ tìm kiếm tạm thời gián đoạn.'
  );

  fixture.destroy();
});
```

Đặt test này trong `describe` component integration đã cấu hình providers ở trên. Nếu dùng Angular testing với rendering/changing scheduling không đồng bộ, có thể cần `await fixture.whenStable()` trong một `it async` trước khi assert DOM. Không tự chèn `setTimeout` để test “đợi đại”.

### 19.4. Tránh kết luận sai từ DOM test

DOM hiện sản phẩm chứng minh UI đã render, nhưng chưa đủ để khẳng định:

- Server thật trả DTO hợp lệ trong mọi tình huống.
- NgRx code của nhiều lazy routes không đăng ký feature trùng.
- HTTP mutation đã được backend commit.
- Các trường hợp A→B race và cancellation đều đúng.

Vì vậy suite kết hợp **Store integration** với một số **component integration** trọng điểm, thay vì chỉ một end-to-end test lớn.

## 20. API spy thay cho HTTP backend: tích hợp một phần

Không phải mọi Effect đều dùng `HttpClient`. Một Effect có thể gọi IndexedDB, gRPC client, SDK hoặc WebSocket. Khi cần tích hợp **Store + Effects nhưng giả toàn bộ API adapter**, override provider `ProductsApi` bằng fake.

### 20.1. Test dispatch → fake API Subject → state

```ts
import { TestBed } from '@angular/core/testing';
import { Store, provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { Subject } from 'rxjs';

import { ProductsApi } from './products.api';
import { ProductsEffects } from './products.effects';
import { productsFeature } from './products.reducer';
import { searchRequested } from './products.actions';
import { Product } from './products.model';

it('Store thật + Effects thật + API spy điều khiển emission', () => {
  const response$ = new Subject<readonly Product[]>();
  const apiSpy = jasmine.createSpyObj<ProductsApi>(
    'ProductsApi', ['search']
  );
  apiSpy.search.and.returnValue(response$.asObservable());

  TestBed.configureTestingModule({
    providers: [
      provideStore(),
      provideState(productsFeature),
      provideEffects(ProductsEffects),
      { provide: ProductsApi, useValue: apiSpy }
    ]
  });

  const store = TestBed.inject(Store);
  const state = store.selectSignal(
    productsFeature.selectProductsState
  );

  store.dispatch(searchRequested({
    query: 'signal',
    requestId: 'spy-r1'
  }));

  expect(apiSpy.search).toHaveBeenCalledOnceWith('signal');
  expect(state().phase).toBe('loading');

  response$.next([{ id: 'P01', name: 'Signals' }]);
  response$.complete();

  expect(state().phase).toBe('ready');
  expect(state().items).toEqual([
    { id: 'P01', name: 'Signals' }
  ]);
});
```

Đây vẫn là integration **dispatch → reducer → Effect → reducer**, nhưng **không chứng minh HTTP method/URL/query**. Đó là lý do bộ test chính sử dụng `HttpTestingController`.

### 20.2. Kiểm teardown với API fake cho nguồn không kết thúc

```ts
import { Observable } from 'rxjs';

// Trong một spec riêng, cấu hình TestBed với API spy như trên:
let subscribed = 0;
let unsubscribed = 0;

const hanging$ = new Observable<readonly Product[]>(() => {
  subscribed += 1;
  return () => {
    unsubscribed += 1;
  };
});

apiSpy.search.and.returnValue(hanging$);

// Sau khi TestBed đã cấu hình/ngrx runtime sẵn sàng:
store.dispatch(searchRequested({
  query: 'A', requestId: 'r1'
}));
expect(subscribed).toBe(1);

store.dispatch(pageReset());
expect(unsubscribed).toBe(1);
```

Đoạn trên là **một biến thể test**, không dán ngay sau test HTTP mà không thay providers/imports. Trong test đầy đủ, tạo fake **trước TestBed injection** và bảo đảm feature/Effects đều được đăng ký, rồi mới dispatch.

Spy method call chỉ đo **factory call**. `subscribed` và `unsubscribed` đo **vòng đời Observable**; với cancellation, đây mới là bằng chứng trực tiếp cho đúng producer.

### 20.3. Khi nào không nên dùng `of(...)` làm API mock?

```ts
apiSpy.search.and.returnValue(of([]));
```

`of([])` emit và complete **đồng bộ**. Nếu bài toán cần kiểm **loading trước response**, `switchMap` giữa hai HTTP đang pending hoặc `takeUntil` hủy request, `of` sẽ che mất cửa sổ pending. Hãy dùng `Subject`/`Observable` được điều khiển hoặc `HttpTestingController`.

## 21. Các tình huống nâng cao: nhiều writers, phiên và caching

Một integration test có thể pass với một panel độc lập nhưng application thật có nhiều nguồn cập nhật state. Những rủi ro sau cần được định danh trước khi mở rộng.

### 21.1. Search result và server push cùng ghi một collection

Nếu một WebSocket cũng dispatch `productUpdated` trong lúc GET tìm kiếm pending, `searchSucceeded` có thể ghi đè item mới hơn bằng snapshot cũ. Guard `requestId` chỉ giải quyết **lượt tìm kiếm**, không giải quyết **server data version**. Với domain đó, thiết kế entity version/ETag, merge policy và test cross-stream riêng.

### 21.2. Logout/đổi tenant trước khi response đến

Trong ví dụ, `pageReset` hủy GET và xóa `activeRequestId`, nên response cũ không thể commit khi ID mới chưa bị tái dùng. Nếu app đổi tenant và request ID có thể trùng trong phiên mới:

```text
Tenant A: Search Requested(A, r1)
Logout -> pageReset
Tenant B: Search Requested(B, r1)
Late result từ A dùng lại requestId r1
```

Chỉ guard requestId có thể chưa đủ. Thêm `sessionGeneration`/tenant key vào state và outcome, bảo đảm API/request context được xác thực ở backend và làm mới IDs đúng scope. Test “response phiên A đến sau khi B login” là cần thiết cho ứng dụng nhiều tenant.

### 21.3. Component bị destroy không nhất thiết hủy root Effects

`ProductsEffects` được đăng ký tại root injector trong ví dụ. Destroy một component không tự dừng root Effect. Nếu người dùng rời màn hình và cần hủy GET, component/route owner phải dispatch `pageReset` hoặc action hủy thích hợp; reducer/Effect mới thực hiện cleanup.

**Đừng nhầm `fixture.destroy()` với `pageReset()`.** Nếu muốn test navigation cleanup, phải test component/Router wiring dispatch Reset khi leave hoặc sử dụng một feature-scoped Effect có vòng đời được đảm bảo, thay vì suy diễn từ một HTTP request trong TestBed root.

### 21.4. Tải nhiều ID đồng thời khác với search latest-wins

Nếu mỗi card tự tải chi tiết theo ID, `switchMap` **toàn cục** có thể hủy GET cho card A khi card B tới. Khi nghiệp vụ cho phép nhiều ID độc lập, dùng `mergeMap` hoặc nhóm theo key và guard `requestId` per entity. Cần integration tests cho A và B cùng pending, B trả trước A, cả hai đều tồn tại đúng entity.

### 21.5. Khi feature đăng ký lazy

Trong production, feature NgRx có thể dùng route-scoped `provideState`/`provideEffects` thay cho root test setup. Khi test direct feature integration, cung cấp providers trong một injector duy nhất đủ để chạy chuỗi. Muốn chứng minh **lazy route activation** đăng ký providers đúng lúc, cần Router integration test riêng bằng `RouterTestingHarness` hoặc fixture phù hợp.

### 21.6. State cleanup không thay thế backend authentication

Test mock HTTP có thể trả P01 cho bất kỳ query nào; nó **không chứng minh** backend kiểm quyền đúng. Dữ liệu nhiều tenant cần cả client-side guards và server-side authorization. Nếu yêu cầu đồng bộ cache qua reload/tabs, cũng phải mở rộng test qua storage boundaries.

## 22. Ma trận integration tests khuyến nghị

| Tình huống | Trước `flush` | I/O | Sau outcome | Điều regression bị bắt |
|---|---|---|---|---|
| Chưa dispatch | Idle | Không GET | Idle | Effect chạy API ngoài intent |
| Search r1 | Loading r1 | Một GET đúng q | Pending | Quên reducer/provideEffects |
| Success 2 items | Loading | GET 200 | Ready, 2 items | Sai output action/reducer |
| Success `[]` | Loading | GET 200 | Ready, [] | Nhầm empty với error |
| Error 503 | Loading | GET 503 | Error safe message | Catch sai/nuốt lỗi |
| Network status 0 | Loading | Network error | Error “kết nối” | Phân loại lỗi sai |
| Error → retry | Error rồi Loading r2 | Hai requests nối tiếp | Ready | Outer Effect chết sau lỗi |
| Search A→B | Loading B | A cancelled, B GET | Ready B | Sai `switchMap` |
| Stale Succeeded A | Loading/Ready B | Không API mới | State B nguyên | Thiếu requestId guard |
| Cancel current | Loading r1 | GET cancelled | Idle | Hủy sai/không reset state |
| Cancel old r1 | Loading r2 | GET r2 không cancel | Ready r2 | Thiếu cancel ID filter |
| Page Reset | Loading | GET cancelled | Idle | Teardown sai |
| Search sau Reset | Idle rồi Loading | GET mới | Ready | `takeUntil` đặt outer |
| Selector names | Ready | Không GET thừa | Names đúng | Selector sai field |
| OnPush DOM success | Loading DOM | GET 200 | Li render | Template không đọc đúng state |
| OnPush DOM error | Loading DOM | GET 503 | Role alert | UI không render error |
| Trùng ID qua phiên | Phiên B loading | Request A tới muộn | B nguyên | Thiếu session guard |
| Multi-ID độc lập | A/B cùng pending | 2 GET | A/B đúng | `switchMap` global sai |
| Auth/backend contract | Tùy nghiệp vụ | Server thật | Domain result | Mock HTTP không đủ |

**Không chạy mọi ca ở mọi tầng.** Tập trung integration suite vào các cạnh nối có nguy cơ sai, còn reducer logic phức tạp nên có unit tests riêng để dễ định vị lỗi.

## 23. Những lỗi setup và test khiến kết luận sai

### 23.1. “Không thấy HTTP” dù dispatch đã chạy

Kiểm lần lượt:

1. Có `provideStore()` trong TestBed không?
2. Có `provideState(productsFeature)` và `name` feature phù hợp không?
3. Có `provideEffects(ProductsEffects)` không?
4. Test có vô tình dùng `provideMockActions` thay Actions stream thật không?
5. `searchRequested` dispatch có đúng action creator mà `ofType` đang nghe?
6. Test gọi `http.expectOne` với URL/query đúng không?
7. API mock có bị override nhầm khiến không có HttpClient GET không?

Đừng chữa bằng `effects.search$.subscribe()` thủ công nếu runtime đã subscribe; điều đó dễ gây duplicate I/O.

### 23.2. “Có GET nhưng Store không thành ready”

Kiểm:

- Đã gọi `flush` cho **đúng** request chưa?
- Effect có `map` từ response sang `searchSucceeded` không?
- `catchError` có vô tình nuốt success không?
- Reducer `on(searchSucceeded)` có được đăng ký ở feature không?
- `requestId` và query trong outcome có khớp `activeRequestId` đang loading không?
- Một action Reset/Cancel/Search B đã làm outcome A bị từ chối có chủ đích chưa?
- Feature key trong selector có trùng `createFeature.name` không?

### 23.3. “Test thấy hai GET” dù chỉ dispatch một lần

Nguyên nhân thường là:

- `provideEffects` đã đăng ký nhưng test lại subscribe `search$` thủ công.
- Component gọi `http.get` trực tiếp **và** dispatch để Effect cũng gọi API.
- Một Effect được đăng ký hai lần qua nhiều injector không kiểm soát.
- Một cold Observable được subscribe ở hai chỗ mà chưa share.
- Test có hai event handlers dispatch cùng action do setup DOM sai.

Không chỉ sửa assertion thành `expectOne` hoặc `match` cho qua; xác minh **ai tạo subscriptions**.

### 23.4. “Error test pass nhưng Effect không retry được”

Rất có thể `catchError` nằm ngoài `switchMap` và trả một Observable hoàn tất. Test error duy nhất không bắt được; phải có **ít nhất hai Search Requested sau nhau**, với request đầu error và request sau success.

### 23.5. “Test pass nhưng cancellation vẫn sai”

Nếu test dùng `of(data)` cho API, request đã complete đồng bộ trước khi B bắt đầu; không có pending để hủy. Với HTTP integration, giữ A chưa `flush`, dispatch B, rồi assert `reqA.cancelled`. Với API spy, giữ `Subject` pending hoặc dùng custom teardown Observable.

### 23.6. “OnPush DOM không đổi nhưng state đúng”

Đầu tiên kiểm component có đang **đọc đúng selector/Signal** không. Sau đó kiểm `fixture.detectChanges()` hoặc `fixture.whenStable()` đúng lịch test. Đừng thay reducer/Effect chỉ vì thiếu một lượt cập nhật view trong integration spec. Với Signals đọc trong template, Angular có cơ chế mark view khi Signal đổi; direct Signal test và DOM test vẫn là hai tầng quan sát khác nhau.

### 23.7. “Sau reset GET mới không chạy”

Tìm `takeUntil` đặt ở outer Actions stream. Trong ví dụ, `takeUntil` chỉ bao quanh **inner request** để Reset hủy request mà Effect tiếp tục sống. Test “Reset → Search C” là regression test bắt lỗi này.

### 23.8. “Một request cancel vẫn làm test teardown thất bại”

- Kiểm `req.cancelled` tại điểm hủy.
- `http.verify({ignoreCancelled:true})` ở afterEach nếu suite cố ý có canceled requests.
- Đừng gọi `flush` trên TestRequest đã cancel.
- Đừng dùng `ignoreCancelled:true` để bỏ qua mọi HTTP ngoài ý muốn.

### 23.9. “Mọi thứ pass nhưng server thật trả dữ liệu khác”

`HttpTestingController` không thực thi backend thật. Cần contract tests có server hoặc OpenAPI validator cho schema, pagination, HTTP status, permissions, idempotency, request headers và ETag/version nếu có.
## 24. Bài tập thực hành

Các bài tập dùng cùng hợp đồng ở phần 3–10: `searchRequested`, `searchSucceeded`, `searchFailed`, `searchCanceled`, `pageReset`; `productsFeature`, `ProductsEffects` và `ProductsApi`. Trong lời giải, những tests sử dụng `store`, `http`, `state` và helper `expectSearch` được đặt **bên trong `describe` của phần 10**, sau khi TestBed đã cấp các providers thật.

### Bài A — Chứng minh đủ chuỗi Requested → loading → HTTP → ready

Một test cũ chỉ có:

```ts
store.dispatch(searchRequested({
  query: 'angular', requestId: 'r1'
}));

expectSearch('angular').flush([
  { id: 'P01', name: 'Signals' }
]);

expect(state().items.length).toBe(1);
```

Hãy mở rộng để test chứng minh:

1. Trước dispatch, state là idle và chưa có GET.
2. Sau dispatch nhưng trước `flush`, state là loading và `activeRequestId='r1'`.
3. HTTP gửi đúng method và query.
4. Sau response, state là ready, `activeRequestId=null` và danh sách đúng.
5. State cũ không bị mutate.
6. Vì sao test này sẽ fail nếu quên `provideEffects`?

<details>
<summary>Đáp án bài A</summary>

Một lời giải gồm cả state assertions ở hai thời điểm:

```ts
it('A: kiểm từ dispatch đến ready, không chỉ items cuối', () => {
  const before = state();
  expect(before.phase).toBe('idle');
  http.expectNone(req => req.url === '/api/products');

  store.dispatch(searchRequested({
    query: 'angular', requestId: 'r1'
  }));

  const loading = state();
  expect(loading).not.toBe(before);
  expect(before.phase).toBe('idle');
  expect(loading.phase).toBe('loading');
  expect(loading.activeRequestId).toBe('r1');
  expect(loading.items).toEqual([]);

  const req = expectSearch('angular');
  expect(req.request.method).toBe('GET');
  expect(req.request.params.get('q')).toBe('angular');

  req.flush([
    { id: 'P01', name: 'Signals' }
  ]);

  const ready = state();
  expect(ready).not.toBe(loading);
  expect(loading.phase).toBe('loading');
  expect(ready.phase).toBe('ready');
  expect(ready.activeRequestId).toBeNull();
  expect(ready.items).toEqual([
    { id: 'P01', name: 'Signals' }
  ]);
});
```

Nếu thiếu `provideEffects(ProductsEffects)`, `dispatch` vẫn làm reducer chuyển loading, nhưng không có Effect nào gọi `ProductsApi.search`, nên `expectSearch('angular')` thất bại. Đây là giá trị đặc thù của integration test mà pure reducer test không cung cấp.

Không tạo hai `effects.search$.subscribe()` để “sửa” lỗi; cần đăng ký đúng runtime.

</details>

### Bài B — HTTP 503, sau đó Retry cùng query

Người dùng tìm `rxjs` với `r1`, HTTP trả 503. Sau đó bấm Retry với cùng `rxjs` nhưng `r2` và API thành công.

Hãy viết test kiểm:

1. Lần đầu phát message an toàn, không đưa raw body lên Store.
2. Lần hai chuyển từ error sang loading, không bị chặn vì query trùng.
3. GET lần hai được gửi, state cuối là ready.
4. Nếu đặt `catchError` ngoài `switchMap`, test này bắt được lỗi gì?

<details>
<summary>Đáp án bài B</summary>

```ts
it('B: lỗi rồi retry cùng query vẫn chạy', () => {
  store.dispatch(searchRequested({
    query: 'rxjs', requestId: 'r1'
  }));

  expectSearch('rxjs').flush(
    { internalDebug: 'DO_NOT_LEAK' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(state().phase).toBe('error');
  expect(state().activeRequestId).toBeNull();
  expect(state().message).toBe(
    'Dịch vụ tìm kiếm tạm thời gián đoạn.'
  );
  expect(JSON.stringify(state())).not.toContain('DO_NOT_LEAK');

  store.dispatch(searchRequested({
    query: 'rxjs', requestId: 'r2'
  }));

  expect(state().phase).toBe('loading');
  expect(state().activeRequestId).toBe('r2');
  expect(state().message).toBeNull();

  expectSearch('rxjs').flush([
    { id: 'P02', name: 'RxJS' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items).toEqual([
    { id: 'P02', name: 'RxJS' }
  ]);
});
```

Nếu `catchError` được đặt ở **outer Actions stream** và trả Observable hoàn tất, nó có thể khiến Effect ngừng lắng nghe Search Requested. Lần đầu vẫn tạo Failed đúng, nhưng lần sau **không có HTTP GET r2**, nên `expectSearch('rxjs')` báo lỗi.

Nếu app có retry cùng query, tránh `distinctUntilChanged` chỉ so query trên explicit command stream: lần retry phải được nhận là một **operation mới**.

</details>

### Bài C — A pending, B thay A, action lỗi thời cố ghi vào Store

Timeline:

```text
t0 dispatch Search Requested('A', 'r1')
t1 dispatch Search Requested('B', 'r2')
t2 một SDK cũ dispatch Search Succeeded('A','r1',[OLD])
t3 GET B trả [NEW]
t4 một action Failed('A','r1',...) đến muộn
```

Hãy thiết kế test khẳng định:

1. Request A đã bị unsubscribe.
2. B vẫn đang loading sau action success A đến muộn.
3. Sau B success, state chứa duy nhất NEW.
4. Action failed A đến muộn không chuyển state sang error.
5. Vì sao **chỉ dùng `switchMap` mà không có reducer guard** vẫn chưa đủ?

<details>
<summary>Đáp án bài C</summary>

```ts
it('C: stale success/failure đều không ghi đè B', () => {
  store.dispatch(searchRequested({
    query: 'A', requestId: 'r1'
  }));
  const a = expectSearch('A');

  store.dispatch(searchRequested({
    query: 'B', requestId: 'r2'
  }));
  const b = expectSearch('B');

  expect(a.cancelled).toBeTrue();
  expect(b.cancelled).toBeFalse();

  store.dispatch(searchSucceeded({
    query: 'A', requestId: 'r1',
    products: [{ id: 'OLD', name: 'Stale A' }]
  }));

  expect(state().phase).toBe('loading');
  expect(state().query).toBe('B');
  expect(state().activeRequestId).toBe('r2');
  expect(state().items).toEqual([]);

  b.flush([{ id: 'NEW', name: 'B result' }]);

  expect(state().phase).toBe('ready');
  expect(state().items).toEqual([
    { id: 'NEW', name: 'B result' }
  ]);

  store.dispatch(searchFailed({
    query: 'A', requestId: 'r1',
    message: 'Lỗi cũ không liên quan'
  }));

  expect(state().phase).toBe('ready');
  expect(state().message).toBeNull();
  expect(state().items).toEqual([
    { id: 'NEW', name: 'B result' }
  ]);
});
```

`switchMap` chỉ hủy **subscription của inner Observable do Effect đó quản lý**. Một action Succeeded/Failed có thể được phát từ nguồn khác, hoặc một callback SDK không tuân theo Observable cancellation. Reducer cần guard theo `requestId`, query và trạng thái pending để xác định outcome nào còn quyền commit.

Đừng cố gọi `a.flush(...)` sau khi `a.cancelled=true` để mô phỏng server response muộn; dispatch một stale action trực tiếp là cách phù hợp để kiểm guard của reducer.

</details>

### Bài D — Cancel sai ID, Reset, rồi tìm mới trên component OnPush

Người dùng tìm A (`r1`), sau đó B (`r2`); A bị hủy. Một action Cancel(r1) đến trong khi B còn pending. Sau đó người dùng Reset và tìm C. Hãy giải thích và kiểm:

1. Cancel(r1) có được hủy B không?
2. Reset có làm Store về idle và unsubscribe GET B không?
3. Effect có tiếp tục xử lý C sau Reset không?
4. Trong component OnPush, cần thêm bước nào để kiểm DOM chứ không chỉ state?
5. Nếu `fixture.destroy()` được gọi nhưng Effect đặt ở root, có thể suy ra request tự hủy không?

<details>
<summary>Đáp án bài D</summary>

Cancel của ID đã lỗi thời không được tác động request hiện hành; Page Reset hủy B và đưa Store về idle. Effect có `takeUntil` **trong inner**, vì vậy sau Reset vẫn nhận Search Requested C.

```ts
it('D: Cancel cũ không hủy B; Reset xong vẫn tìm C', () => {
  store.dispatch(searchRequested({
    query: 'A', requestId: 'r1'
  }));
  const a = expectSearch('A');

  store.dispatch(searchRequested({
    query: 'B', requestId: 'r2'
  }));
  const b = expectSearch('B');

  expect(a.cancelled).toBeTrue();

  store.dispatch(searchCanceled({
    requestId: 'r1'
  }));

  expect(b.cancelled).toBeFalse();
  expect(state().activeRequestId).toBe('r2');

  store.dispatch(pageReset());

  expect(b.cancelled).toBeTrue();
  expect(state().phase).toBe('idle');
  expect(state().activeRequestId).toBeNull();

  store.dispatch(searchRequested({
    query: 'C', requestId: 'r3'
  }));
  expectSearch('C').flush([
    { id: 'P03', name: 'New C' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items).toEqual([
    { id: 'P03', name: 'New C' }
  ]);
});
```

Để kiểm component OnPush, tạo `fixture` với `ProductsSearchComponent` ở phần 19, tương tác input/button hoặc dispatch qua UI facade rồi gọi `fixture.detectChanges()` / `await fixture.whenStable()` theo test environment và assert DOM. Kiểm state qua `selectSignal` **không** thay thế DOM assertion.

Destroy component **không tự đồng nghĩa** Effect đăng ký ở root bị hủy: root Effect có thể tiếp tục nghe Actions sau khi view rời. Muốn rời view hủy GET, component/route cần dispatch `pageReset` hoặc một cancellation action theo thiết kế owner, và kiểm điều đó qua test navigation/teardown riêng.

</details>

## 25. Checklist trước khi kết luận một NgRx integration test đã đúng

**Đăng ký và ownership**

- [ ] Test dùng `provideStore()` thật, không dùng MockStore khi cần kiểm reducer?
- [ ] Feature được đăng ký bằng `provideState(productsFeature)`?
- [ ] Effect được đăng ký bằng `provideEffects(ProductsEffects)`?
- [ ] Có tránh tự `subscribe()` Effect lần hai?
- [ ] Không dùng `provideMockActions` khi muốn kiểm dispatch từ Store thật?
- [ ] `provideHttpClient()` đứng trước `provideHttpClientTesting()`?
- [ ] TestBed được cấu hình trước khi `inject()`, không cấu hình lại khi injector đã freeze?
- [ ] Test case độc lập, không dùng Subject/Store global rò giữa specs?

**State và action correctness**

- [ ] State ban đầu là idle và không có request ngoài intent?
- [ ] Sau dispatch Requested, reducer chuyển loading **trước flush**?
- [ ] `query` và `activeRequestId` của loading đúng action input?
- [ ] Success action được runtime dispatch và reducer chuyển ready?
- [ ] Empty `[]` vẫn là ready, không nhầm với HTTP error?
- [ ] Failure chuyển error, clear active request và hiển thị message an toàn?
- [ ] Reducer kiểm requestId/query trước khi commit outcome?
- [ ] State cũ không bị mutate khi tạo state mới?
- [ ] Selector/`selectSignal` đọc đúng feature và field?

**HTTP và Effects**

- [ ] `HttpTestingController.expectOne` xác nhận URL, query params, method?
- [ ] Mỗi intent tạo đúng số requests, không có duplicate subscription?
- [ ] HTTP 200/503/network error được điều khiển bằng `flush`/`error`?
- [ ] Lỗi được catch trong inner HTTP, không làm chết outer Effect?
- [ ] Có test **lỗi → retry cùng query → success**?
- [ ] `switchMap` có hủy request A khi B tới?
- [ ] Có kiểm `req.cancelled` chứ không chỉ output B đúng?
- [ ] Có test stale action outcome trực tiếp để bảo vệ reducer?
- [ ] Cancel có lọc đúng requestId, không hủy operation khác?
- [ ] Reset hủy request nhưng Effect vẫn nhận lượt mới?
- [ ] Không coi unsubscribe client là server transaction rollback?
- [ ] Không bật `ignoreCancelled:true` để che mọi request chưa kiểm?

**DOM và Angular lifecycle**

- [ ] Với component OnPush, test có đọc state qua Signal/selector đúng?
- [ ] DOM test có mô phỏng input/click thực sự?
- [ ] Có test nhánh loading, empty, ready và error nếu UI hỗ trợ?
- [ ] `fixture.detectChanges()`/`whenStable()` được dùng theo đúng render scheduling?
- [ ] Component destroy có test đúng owner nếu là yêu cầu teardown?
- [ ] Không giả định root Effect sẽ bị destroy khi component rời route?
- [ ] Lazy feature providers được test ở Router integration nếu activation quan trọng?

**Biên của test và chất lượng kết luận**

- [ ] Biết rõ đây là Angular/NgRx integration với **HTTP backend giả**, không phải E2E server thật?
- [ ] Có test backend riêng cho auth, schema, idempotency, ETag/version nếu domain yêu cầu?
- [ ] Không dùng `of(...)` để giả request async trong test cần kiểm pending/cancel?
- [ ] Không dùng timer/sleep thật nếu `HttpTestingController` hoặc Subject đã đủ?
- [ ] Không test chỉ kết quả cuối mà bỏ loading/race/teardown?
- [ ] Mỗi test có tên theo behavior, dữ liệu độc lập và cleanup trong `afterEach`?
- [ ] Khi test thất bại, có biết do reducer, Effect, API, registration hay DOM không?

**Kết luận:** Một integration test NgRx có ý nghĩa khi nó thật sự bắt đầu ở **`store.dispatch`**, để **reducer thật** ghi loading, cho **Effect do NgRx runtime đăng ký** gọi API, dùng **HTTP testing backend** điều khiển response, rồi kiểm **outcome action/Store state** và khi cần kiểm **DOM OnPush**. `requestId` và cancellation giúp tránh response cũ; failure→retry bảo đảm Effect không ngừng lắng nghe; test Cancel/Reset bảo vệ vòng đời. Hãy kết hợp các integration tests này với unit tests reducer/Effect và backend contract tests, thay vì kỳ vọng một test lớn chứng minh mọi tầng.

---

### Tài liệu tham khảo

- [NgRx — Store](https://ngrx.io/guide/store): Store, action dispatch và state ownership.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): pure state transitions với `createReducer` và `on`.
- [NgRx — Feature creators](https://ngrx.io/guide/store/feature-creators): `createFeature` và generated selectors.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): memoization, read models và `selectSignal`.
- [NgRx — Effects](https://ngrx.io/guide/effects): `createEffect`, `ofType`, RxJS và dispatch outputs.
- [NgRx — Effects testing](https://ngrx.io/guide/effects/testing): unit test Effects, `provideMockActions` và marble/spy approaches.
- [NgRx — Testing Store](https://ngrx.io/guide/store/testing): `MockStore` và lựa chọn giữa mock với real Store integration.
- [Angular — HttpClient](https://angular.dev/guide/http): HTTP Observables và request lifecycle.
- [Angular — Testing HTTP](https://angular.dev/guide/http/testing): `HttpTestingController`, `provideHttpClientTesting` và verify/cancel.
- [Angular — Component testing](https://angular.dev/guide/testing/components-basics): TestBed, fixture, DOM và change detection.
- [Angular — Signals](https://angular.dev/guide/signals): Signal reads và OnPush.
- [Angular — Router testing](https://angular.dev/guide/routing/testing): kiểm lazy route/injector activation ở tầng riêng.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `catchError`, `takeUntil`, `defer` và Observable lifecycle.



