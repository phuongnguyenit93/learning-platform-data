# Mô hình action, reducer, selector và effect của NgRx Store

Hãy hình dung một trang danh mục sản phẩm của ứng dụng Angular. Người dùng nhập từ khóa **`signals`** rồi tìm kiếm. Màn hình phải chuyển sang **đang tải**, gửi GET đến backend, hiển thị sản phẩm phù hợp hoặc báo lỗi. Nếu người dùng nhanh chóng đổi sang **`rxjs`**, kết quả tìm kiếm `signals` đến muộn **không được ghi đè** danh sách `rxjs`. Khi xóa bộ lọc, trạng thái phải trở về ban đầu; nếu người dùng đổi tài khoản, dữ liệu của phiên trước không được lưu lại trong Store hoặc cache.

Có thể viết toàn bộ logic này bằng một component với `signal()`, `subscribe()` và HTTP, nhưng khi nhiều trang cùng quan tâm đến danh mục, bộ lọc, cache hoặc trạng thái loading, những chỗ có quyền ghi state sẽ phân tán. **NgRx Store** cung cấp một mô hình một chiều, có thể quan sát và kiểm thử:

- **Action** mô tả *điều gì vừa xảy ra hoặc được yêu cầu*.
- **Reducer** tính *state kế tiếp* từ state trước đó và action, một cách **đồng bộ, thuần và bất biến**.
- **Selector** trả *thông tin cần hiển thị*, có thể phối hợp và ghi nhớ kết quả tính toán.
- **Effect** xử lý *phần việc bên ngoài reducer* như HTTP, storage, navigation hoặc telemetry rồi thường phát action kết quả.

Bài thuộc chương **NgRx Store** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx** trong Angular, phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy request cũ và kiểm thử chuyển đổi trạng thái. Bài này giải thích sâu **mô hình action, reducer, selector và effect** bằng một feature hoàn chỉnh, từ kiến trúc và triển khai đến những lỗi thường gặp và kiểm thử.

> **Bối cảnh phiên bản:** ví dụ dùng API hiện đại của `@ngrx/store`/`@ngrx/effects` như `createActionGroup`, `createReducer`, `createFeature`, `createSelector`, `provideStore`, `provideState`, `provideEffects` và `Store.selectSignal`. Mã giả định một phiên bản NgRx tương thích với Angular/TypeScript của dự án. Đề bài không cung cấp danh sách package đã cài; khi áp dụng thực tế phải đối chiếu cùng phiên bản `@angular/*`, `@ngrx/*` và RxJS. Các endpoint, payload và tên sản phẩm chỉ là dữ kiện minh họa.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Vẽ luồng **UI/nguồn sự kiện → Action → Reducer → Store → Selector → UI**, và luồng bất đồng bộ **Action → Effect → HTTP → Action kết quả**.
2. Giải thích vì sao một action không phải lệnh gọi hàm trực tiếp tới reducer hay HTTP, và vì sao reducer không được tự gọi API.
3. Khai báo action creator có kiểu bằng `createActionGroup`/`props`/`emptyProps`, tổ chức tên action theo nguồn phát và ý nghĩa nghiệp vụ.
4. Mô hình hóa state có `idle/loading/success/error`, `requestId` và dữ liệu được tải, tránh nhầm mảng rỗng với lỗi.
5. Viết `createReducer`/`on` **không mutate state cũ**, giữ state nhất quán và bỏ qua response không còn thuộc request hiện hành.
6. Dùng `createFeature` và `createSelector` để tạo projection memoized thay vì sao chép derived state vào reducer.
7. Viết NgRx Effect có `ofType`, `switchMap` và `catchError` **ở inner**, rồi phát success/failure action để cập nhật Store.
8. Phân biệt `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` trong Effect theo nghiệp vụ, nhất là với HTTP ghi.
9. Kết nối component với Store qua `selectSignal` hoặc `store.select(... )`/`AsyncPipe` và dispatch action khi có ý định người dùng.
10. Đăng ký Store/effects bằng `provideStore`, `provideState` và `provideEffects` ở phạm vi phù hợp, quản lý dữ liệu phiên đăng nhập và lifecycle.
11. Kiểm thử riêng **reducer, selector, effect, store và HTTP**, bao gồm response đến muộn, hủy, lỗi và reset.
12. Nhận biết lúc state chỉ thuộc component nên dùng `signal`/service thay vì đưa mọi biến UI vào global Store.

## 2. Bốn vai trò trong kiến trúc một chiều

Sơ đồ luồng cơ bản:

```mermaid
flowchart LR
  USER["Người dùng / nguồn event"] --> ACT["Action: sự kiện có type"]
  ACT --> RED["Reducer: state cũ + action"]
  RED --> STATE["Store: state mới"]
  STATE --> SEL["Selector: view model"]
  SEL --> UI["Angular template / component"]
  ACT --> EFF["Effect: ofType + RxJS"]
  EFF --> API["HTTP / external API"]
  API --> EFF
  EFF --> RESULT["Action success / failure"]
  RESULT --> RED
```

**Hai điểm quyết định:**

1. **Reducer xử lý action trước khi Effect quan sát action đó** trong luồng dispatch NgRx. Vì vậy action `searchRequested` có thể cập nhật state sang `loading` ngay, trước khi response HTTP quay về.
2. **Effect không trực tiếp sửa Store**. Cách thông thường là Effect phát action `searchSucceeded`/`searchFailed`; reducer xử lý action đó để cập nhật state. Effect có thể thực hiện side effect không dispatch như analytics, nhưng phải khai báo rõ `{dispatch:false}` và quản lý lỗi.

NgRx Store không tự gọi backend. `store.dispatch(action)` gửi một **mô tả sự kiện**; action có tác dụng nào là do reducer/effect được đăng ký xử lý nó.

### 2.1. Bảng trách nhiệm

| Thành phần | Đầu vào | Đầu ra | Có được làm gì? | Không nên làm gì? |
| --- | --- | --- | --- | --- |
| **Action** | Nguồn event/user intent/API result | Object có `type` và payload | Mang thông tin cần thiết để xử lý | Mang service instance, Observable, DOM node hoặc bí mật không cần thiết |
| **Reducer** | `state, action` | State mới đồng bộ | Tính toán thuần, copy bất biến, guard ID/scope | HTTP, `subscribe`, `Date.now()`/random, đụng localStorage |
| **Selector** | Store state và selector khác | Giá trị dẫn xuất/view model | Lọc, map, count, memoization | Gọi HTTP, dispatch action, mutate mảng/object được chọn |
| **Effect** | `Actions` stream, services/Store chọn lọc | Action mới hoặc side effect có chủ đích | Điều phối HTTP, cancellation, error, log, navigation | Âm thầm mutate state, giấu lỗi, nuốt action bắt buộc |
| **Component** | User events và state được select | UI + dispatch action | Render, validation input nhẹ, phát ý định | Tự sao chép và ghi lại cùng source state ở nhiều nơi |

### 2.2. Một vòng đời cụ thể

```text
T0  User nhấn Tìm "signals"
T1  dispatch [Catalog Page] Search Requested {query, requestId:A}
T2  reducer -> status=loading, query=signals, activeRequestId=A
T3  effect -> HTTP GET /api/products?q=signals
T4  API trả [{id:"S1", title:"Signals"}]
T5  effect -> [Catalog API] Search Succeeded {query, requestId:A, products}
T6  reducer -> status=success, products=[S1], activeRequestId=null
T7  selector -> vm = {status:success, count:1, ...}
T8  template tự phản ứng với selector qua Signal/Observable
```

Không có bước “effect gọi `this.storeState.set(...)`”. Đó là ranh giới giúp logic có thể trace, replay và test.

## 3. Có nên dùng NgRx Store cho mọi state?

NgRx Store đặc biệt phù hợp khi **nhiều màn hình/feature** cần cùng dữ liệu, có các event đến từ nhiều nguồn, có request bất đồng bộ và state transition đủ phức tạp để việc ghi lại lịch action trở nên hữu ích.

| Cần quản lý | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Tooltip đang mở trong **một component** | `signal()` local | State ngắn hạn, một owner, không cần action global |
| Form draft chỉ sống khi modal mở | Component-scoped service/SignalStore | Cô lập mỗi modal, teardown theo component |
| Search query chia sẻ qua URL | Router query params làm source chính | Deep link, Back/Forward, không nhân đôi URL state |
| Giỏ hàng/đơn hàng nhiều màn hình | NgRx Store hoặc feature state có owner rõ | Nhiều actor và action nghiệp vụ |
| Danh sách entity có cache/lifecycle phức tạp | NgRx Store + selectors, có thể NgRx Entity | Cập nhật nhất quán và phối hợp feature |
| HTTP dữ liệu một lần cho một view | Component `toSignal`/`AsyncPipe` có thể đủ | Tránh nghi thức action/reducer/effect không cần thiết |
| Stream WebSocket dài hạn nhiều consumer | Service/Effect theo scope và policy | Subscription và auth lifecycle quan trọng |

**NgRx Store là một lựa chọn quản lý state, không thay thế Signals/RxJS.** Trong kiến trúc hiện đại, Store thường là **nguồn sự thật chia sẻ**, RxJS là công cụ xử lý luồng bất đồng bộ ở Effect, còn Angular Signal có thể là **cách đọc state** ở template qua `selectSignal`.

Không đặt một state ở Store chỉ vì “mọi thứ phải nằm trong Store”. Hãy hỏi **ai sở hữu state, ai có quyền thay đổi và nó sống đến khi nào**.

## 4. Thiết kế feature mẫu và các bất biến

Ta sẽ dùng feature **catalog** có ô tìm sản phẩm. Một người dùng có thể thực hiện nhiều lần tìm kiếm; chỉ kết quả của lần tìm **hiện hành** được đưa lên UI. Khi reset, kết quả cũ không còn ý nghĩa.

### 4.1. Các kiểu dữ liệu

```ts
// catalog.models.ts
export interface Product {
  id: string;
  title: string;
  priceVnd: number;
}

export type CatalogStatus =
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

export interface CatalogError {
  kind: 'http' | 'unexpected';
  message: string;
}

export interface CatalogState {
  query: string;
  products: readonly Product[];
  status: CatalogStatus;
  activeRequestId: string | null;
  error: CatalogError | null;
}

export const initialCatalogState: CatalogState = {
  query: '',
  products: [],
  status: 'idle',
  activeRequestId: null,
  error: null
};
```

### 4.2. Bất biến để test

- `status==='idle'`: chưa có query active; `products=[]`; `activeRequestId=null`; `error=null`.
- `status==='loading'`: có request mới, `activeRequestId` khác null; ở thiết kế này `products=[]` để không hiển thị dữ liệu cũ dưới tiêu chí mới.
- `status==='success'`: đã nhận response phù hợp với request hiện hành; `activeRequestId=null`, `error=null`; `products=[]` vẫn **là thành công hợp lệ**.
- `status==='error'`: request hiện hành thất bại; `activeRequestId=null`, `error` có phân loại; không giả bộ `products=[]` là một success.
- Response có `requestId` cũ hoặc `query` cũ **không được thay đổi state** hiện hành.

Bất biến cuối giúp tránh một lỗi phổ biến: request A được gửi trước B, nhưng A trả sau B. Dù `switchMap` ở Effect thường unsubscribe A, reducer vẫn nên có guard ID/query để bảo vệ state trước **action cũ** tới từ nguồn khác, request đã commit hoặc logic thay đổi trong tương lai.

### 4.3. State shape là hợp đồng, không phải nhật ký

Không nhất thiết lưu mọi thứ vào Store: `productCount` có thể tính từ `products.length` bằng selector, không cần một field `productCount` rồi cố đồng bộ nó ở mọi reducer. `lastRequestTime` chỉ nên lưu nếu UI/logic thực sự cần và có **timestamp được mang qua action** (không gọi `Date.now()` trong reducer).

Không đặt `HttpClient`, `Subject`, `Subscription`, callback, `FormGroup` hoặc DOM element trong state. State nên chứa dữ liệu có thể kiểm tra, serializable theo yêu cầu và không làm leak dữ liệu private trong DevTools/log.

## 5. Action: sự kiện có tên, payload có kiểu

NgRx cung cấp `createAction`/`props` cho từng action và `createActionGroup` để gom action theo nguồn. Ví dụ phân chia **action từ trang** và **action kết quả từ API**:

```ts
// catalog.actions.ts
import {
  createActionGroup,
  emptyProps,
  props
} from '@ngrx/store';
import {
  CatalogError,
  Product
} from './catalog.models';

export const CatalogPageActions = createActionGroup({
  source: 'Catalog Page',
  events: {
    'Search Requested': props<{
      query: string;
      requestId: string;
    }>(),
    'Reset': emptyProps()
  }
});

export const CatalogApiActions = createActionGroup({
  source: 'Catalog API',
  events: {
    'Search Succeeded': props<{
      query: string;
      requestId: string;
      products: readonly Product[];
    }>(),
    'Search Failed': props<{
      query: string;
      requestId: string;
      error: CatalogError;
    }>()
  }
});
```

`createActionGroup` tạo các function action creator:

```ts
CatalogPageActions.searchRequested({
  query: 'signals',
  requestId: 'req-101'
});
// Object có type:
// "[Catalog Page] Search Requested"

CatalogApiActions.searchSucceeded({
  query: 'signals',
  requestId: 'req-101',
  products: [
    { id: 'S1', title: 'Signals', priceVnd: 100_000 }
  ]
});

CatalogPageActions.reset();
// type: "[Catalog Page] Reset"
```

Các tên property `searchRequested`, `searchSucceeded`, `searchFailed` và `reset` được sinh từ các tên event trong group; cần kiểm tra quy tắc naming và tránh trùng source/type trong codebase.

### 5.1. Action diễn đạt chuyện gì?

- `[Catalog Page] Search Requested`: người dùng hoặc một source UI có **ý định** tìm theo query.
- `[Catalog API] Search Succeeded`: một request đã trả dữ liệu được chấp nhận theo hợp đồng API.
- `[Catalog API] Search Failed`: request thất bại hoặc response không đáp ứng hợp đồng.
- `[Catalog Page] Reset`: loại bỏ criteria/result của feature, đồng thời báo Effect cần dừng request còn chạy.

Tên **sự kiện** hữu ích vì một action có thể được nhiều nơi lắng nghe, không chỉ một reducer. `searchSucceeded` không phải “setProducts”; reducer có thể quyết định bỏ qua nếu response không còn liên quan.

### 5.2. Mỗi logical request có một ID ổn định

`requestId` dùng để ghép request với response và chống cập nhật muộn. Nó **không phải cơ chế phân quyền**, cũng không phải idempotency key mặc định của thao tác ghi. Với ví dụ tìm kiếm GET, component có thể sinh ID khi user bắt đầu tìm; trong production nên có một generator được test/mock được.

Với mutation POST/PUT, ID lệnh thường cần ổn định khi retry cùng logical operation và phải phối hợp backend idempotency protocol; không tạo ID mới mỗi khi network retry.

### 5.3. Tránh payload quá lớn hoặc có bí mật

Không dispatch access token, mật khẩu, dữ liệu thẻ, raw form chứa PII không cần thiết, `File`, DOM node hoặc service instance chỉ vì nó tiện. DevTools và logging có thể lưu lịch action. Với payload lớn, có thể đưa vào service/registry được quản lý đúng scope và dispatch ID/reference an toàn theo hợp đồng.

## 6. Reducer: transition đồng bộ, thuần và bất biến

Reducer nhận **state cũ + action** rồi trả **state kế tiếp**. Không gọi HTTP, không subscribe, không gọi `router.navigate`, không đọc localStorage và không tự tạo số ngẫu nhiên.

```ts
// catalog.reducer.ts
import {
  createReducer,
  on
} from '@ngrx/store';
import {
  CatalogApiActions,
  CatalogPageActions
} from './catalog.actions';
import {
  CatalogState,
  initialCatalogState
} from './catalog.models';

export const catalogReducer = createReducer(
  initialCatalogState,

  on(
    CatalogPageActions.searchRequested,
    (state, { query, requestId }): CatalogState => ({
      ...state,
      query,
      products: [],
      status: 'loading',
      activeRequestId: requestId,
      error: null
    })
  ),

  on(
    CatalogApiActions.searchSucceeded,
    (state, { query, requestId, products }): CatalogState => {
      if (
        state.activeRequestId !== requestId ||
        state.query !== query
      ) {
        return state; // Không nhận kết quả của request cũ.
      }

      return {
        ...state,
        products: [...products],
        status: 'success',
        activeRequestId: null,
        error: null
      };
    }
  ),

  on(
    CatalogApiActions.searchFailed,
    (state, { query, requestId, error }): CatalogState => {
      if (
        state.activeRequestId !== requestId ||
        state.query !== query
      ) {
        return state;
      }

      return {
        ...state,
        products: [],
        status: 'error',
        activeRequestId: null,
        error
      };
    }
  ),

  on(
    CatalogPageActions.reset,
    (): CatalogState => initialCatalogState
  )
);
```

### 6.1. Vì sao spread và không mutate?

```ts
// PHẢN VÍ DỤ: sửa trực tiếp object state cũ.
on(CatalogApiActions.searchSucceeded, (state, { products }) => {
  state.products = products; // Nếu state readonly thực, TS sẽ chặn.
  return state;
});
```

Mutation phá tính thuần của reducer, khiến selector memoization và change detection dựa vào **tham chiếu object** có thể không nhận ra thay đổi. Đối với mảng, không dùng `state.products.push(...)` hoặc `sort(...)` trực tiếp trên array từ Store; hãy tạo array mới hoặc dùng NgRx Entity adapter khi quản lý tập entity.

Trong ví dụ đúng, `products: [...products]` lấy snapshot array mới. Điều đó giúp tránh consumer bên ngoài sửa mảng mà reducer đang giữ; tuy nhiên nó **không deep-clone** từng object Product. Không mutate các object bên trong. Runtime checks/TypeScript readonly hỗ trợ phát hiện lỗi, nhưng không thay thế review.

### 6.2. Guard request ID là một bất biến dễ test

```text
A: Search Requested "sig"     → activeRequestId=A
B: Search Requested "signals" → activeRequestId=B
A: Search Succeeded (muộn)    → reducer trả nguyên state B
B: Search Succeeded           → state success cho "signals"
```

Nếu response A không được guard, nó có thể ghi đè data của B. `switchMap` ở Effect giảm nguy cơ nhưng action A vẫn có thể được dispatch từ cache, một effect khác, test hoặc race không qua subscription đó. **Reducer là điểm chặn cuối đối với state transition**.

### 6.3. Một bảng chuyển trạng thái

| State trước | Action | State sau | Ý nghĩa |
| --- | --- | --- | --- |
| idle | searchRequested(A) | loading(A), products=[] | Nhận ý định mới |
| loading(A) | searchRequested(B) | loading(B), products=[] | A không còn hiện hành |
| loading(B) | searchSucceeded(A) | **Không đổi** | Bỏ response cũ |
| loading(B) | searchSucceeded(B,[]) | success(B), products=[] | Kết quả rỗng hợp lệ |
| loading(B) | searchFailed(B,e) | error(B,e) | Lỗi của request hiện hành |
| success/error/loading | reset | idle, products=[] | Xóa state feature |

**Không dùng một field boolean `loading` đơn lẻ làm toàn bộ giao thức** nếu ứng dụng cần phân biệt idle, success rỗng, lỗi và trạng thái request bị thay thế.

## 7. Selector: đọc và dẫn xuất, không ghi state

Reducer quyết định **state được lưu thế nào**. Selector quyết định **consumer nhìn thấy gì**. NgRx cung cấp `createFeature` để khai báo feature và sinh các selector cho field; `createSelector` phối hợp chúng thành view model.

```ts
// catalog.selectors.ts
import {
  createFeature,
  createSelector
} from '@ngrx/store';
import { catalogReducer } from './catalog.reducer';

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: catalogReducer
});

// createFeature tạo các selector cho các field hiện có:
// catalogFeature.selectCatalogState
// catalogFeature.selectQuery
// catalogFeature.selectProducts
// catalogFeature.selectStatus
// catalogFeature.selectActiveRequestId
// catalogFeature.selectError

export const selectCatalogVm = createSelector(
  catalogFeature.selectQuery,
  catalogFeature.selectProducts,
  catalogFeature.selectStatus,
  catalogFeature.selectError,
  (query, products, status, error) => ({
    query,
    products,
    status,
    error,
    resultCount: products.length,
    showEmpty: status === 'success' && products.length === 0,
    canSearch: status !== 'loading'
  })
);

export const selectIsLoading = createSelector(
  catalogFeature.selectStatus,
  status => status === 'loading'
);
```

Những selector được sinh dựa trên **tên field**, không phải tự động lấy tất cả nested property bất kỳ. `selectCatalogState` là selector của feature state; `selectProducts` chọn trực tiếp mảng products.

### 7.1. Selector memoization hoạt động ra sao?

`createSelector` ghi nhớ **tham số đầu vào gần nhất và output cuối** của projector (theo quy tắc memoization). Khi các selector input giữ cùng tham chiếu/giá trị, projector có thể không chạy lại, dù action không liên quan khác được dispatch. Vì vậy:

- Không tạo object mới trong getter component cho mọi change detection nếu chỉ cần một projection đã memoized.
- Không mutate một mảng đã trả từ selector; giữ tham chiếu cũ có thể làm projection không được tính lại như mong đợi.
- Không gọi API hoặc sinh ID ngẫu nhiên bên trong projector.
- Với selector có input là object/array mới mỗi lần, memoization có thể kém hiệu quả; kiểm tra cách reducer tạo state.

Memoization không phải **HTTP cache**: nó không tự lưu response theo query/TTL, không xử lý auth scope và không bảo đảm dữ liệu luôn mới trên server.

### 7.2. Không lưu derived state dư thừa

`resultCount` và `showEmpty` được tính từ `products/status`. Nếu lưu thêm vào state và quên cập nhật trong một reducer, UI có thể có `products.length=0` nhưng `resultCount=6`. Selector thuần giúp loại bỏ loại bất nhất ấy.

### 7.3. Selector có thể phối hợp nhiều feature

Ví dụ giỏ hàng tính số món từ `cartFeature.selectLines` và trạng thái đăng nhập từ `authFeature.selectUserId`; một selector có thể trả view model tổng hợp. Tuy nhiên **không** dùng selector để làm side effect hoặc dispatch một action. Nếu cần fetch thêm dựa vào state, action/Effect hoặc một resource/service có owner rõ ràng phải chịu trách nhiệm.

## 8. Effect: lắng nghe action, gọi HTTP, trả action kết quả

Đây là phần bất đồng bộ của feature. `Actions` là Observable stream các action đã được reducer xử lý. `ofType` chỉ chọn action quan tâm. `switchMap` xử lý **latest-only GET**: tìm kiếm A đang chạy mà B tới, Effect unsubscribe inner A và bắt đầu B.

### 8.1. HTTP service

```ts
// catalog.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  CatalogError,
  Product
} from './catalog.models';

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<Product[]>('/api/products', {
      params: { q: query }
    });
  }
}

export function catalogErrorFromUnknown(
  error: unknown
): CatalogError {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      return {
        kind: 'http',
        message: 'Không kết nối được đến máy chủ'
      };
    }

    return {
      kind: 'http',
      message: 'Không thể tải danh sách (HTTP ' +
        error.status + ')'
    };
  }

  return {
    kind: 'unexpected',
    message: 'Lỗi không mong đợi khi xử lý phản hồi'
  };
}
```

Generic `get<Product[]>` là **kiểu TypeScript kỳ vọng**, không phải runtime schema validator cho JSON. API thật nên validate dữ liệu nếu không thể tin hợp đồng server. Lỗi parse/contract hoặc bug code không được ghi nhầm là lỗi mạng; ví dụ trên ít nhất phân biệt `HttpErrorResponse` với error khác.

### 8.2. NgRx Effect đầy đủ

```ts
// catalog.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import {
  EMPTY,
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';
import {
  CatalogApiActions,
  CatalogPageActions
} from './catalog.actions';
import {
  CatalogApi,
  catalogErrorFromUnknown
} from './catalog.api';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(
        CatalogPageActions.searchRequested,
        CatalogPageActions.reset
      ),
      switchMap(action => {
        if (action.type === CatalogPageActions.reset.type) {
          // Nhận Reset để unsubscribe HTTP đang chạy,
          // nhưng không dispatch thêm action từ nhánh này.
          return EMPTY;
        }

        const { query, requestId } = action;

        return this.api.search(query).pipe(
          map(products =>
            CatalogApiActions.searchSucceeded({
              query,
              requestId,
              products
            })
          ),
          catchError(error =>
            of(CatalogApiActions.searchFailed({
              query,
              requestId,
              error: catalogErrorFromUnknown(error)
            }))
          )
        );
      })
    )
  );
}
```

#### Vì sao dùng `EMPTY` khi reset?

Một `Reset` đến Effect qua `ofType` làm `switchMap` **unsubscribe** HTTP cũ trước rồi chuyển sang một inner `EMPTY` lập tức complete. **Outer Actions stream vẫn sống** và có thể xử lý tìm kiếm sau. Nếu chỉ viết `ofType(searchRequested)` và reducer xử lý `reset`, state UI về idle nhưng request HTTP cũ **không chắc bị unsubscribe ngay**; guard ở reducer sẽ bỏ response muộn, nhưng băng thông/tài nguyên vẫn có thể bị chiếm. Vì vậy khi reset mang nghĩa hủy, Effect cũng phải nhận event đó.

#### Vì sao `catchError` nằm trong inner?

Nếu API A lỗi, nhánh inner phát `searchFailed(A)` rồi complete; `switchMap` ở ngoài tiếp tục lắng nghe `searchRequested(B)`. Nếu `catchError` ở ngoài `switchMap` và chỉ trả `of(failure)`, toàn Effect stream có thể complete sau fallback, không còn xử lý các action sau theo cách mong muốn.

#### Vì sao Effect không gọi `store.dispatch`?

Effect khai báo mặc định **phát action từ Observable kết quả**; NgRx tự dispatch action ấy. Nếu vừa gọi `store.dispatch(searchSucceeded(...))` trong `tap` vừa trả cùng action, bạn có thể dispatch hai lần. Giữ mô hình “một inner → một action outcome” rõ ràng. Với side effect chỉ log, dùng `{dispatch:false}` và không trả action.

### 8.3. Timeline A/B và reset

```text
t=0    Search Requested A("sig")
       reducer: loading(A)
       effect: subscribe HTTP A

t=10   Search Requested B("signals")
       reducer: loading(B)
       effect switchMap: unsubscribe A, subscribe HTTP B

t=20   B -> products B
       effect: Search Succeeded(B)
       reducer: success(B)

t=30   server A hoàn tất muộn
       client observer A đã unsubscribe; không update Store B

t=40   Reset
       reducer: idle; products=[]
       effect: nếu còn inner, unsubscribe và switch tới EMPTY
```

Client unsubscribe **không cam kết server đã ngừng xử lý**; với GET tìm kiếm nó chủ yếu ngăn response không còn liên quan đi vào Store và giải phóng tài nguyên client.

## 9. Chọn flattening operator trong Effect theo nghiệp vụ

NgRx không có “một operator đúng cho mọi Effect”. `ofType` chỉ chọn action; **higher-order mapping** quyết định xử lý các action tới gần nhau thế nào.

| Operator | Khi action B tới trong lúc inner A chạy | Use case | Rủi ro |
| --- | --- | --- | --- |
| `switchMap` | **Hủy subscription A**, chạy B | GET tìm kiếm, bộ lọc latest-only | Với mutation, client hủy không đồng nghĩa server rollback |
| `concatMap` | **Xếp hàng B**, chờ A complete | Command ghi cần giữ thứ tự trong một owner | Queue tăng, một inner treo chặn các lệnh sau |
| `mergeMap` | **Chạy B đồng thời**, có thể giới hạn concurrency | Upload entity độc lập, read/write không phụ thuộc | Response đảo thứ tự, quá tải hoặc race cùng resource |
| `exhaustMap` | **Bỏ B** trong lúc A active | Submit một yêu cầu, không nhận click trùng khi bận | Mất action hợp lệ nếu nghiệp vụ cần xử lý mọi yêu cầu |

### 9.1. Phân biệt GET và POST

```ts
// GET latest-only: thường hợp lý.
ofType(CatalogPageActions.searchRequested),
switchMap(({ query }) => api.search(query))

// Mutation phải giữ từng lệnh và thứ tự:
ofType(DraftActions.saveRequested),
concatMap(({ command }) => api.save(command))

// Các upload độc lập, tối đa 3 request đồng thời:
ofType(FileActions.uploadRequested),
mergeMap(({ file }) => api.upload(file), 3)

// Single-flight submit: bỏ click tới khi đang bận.
ofType(OrderActions.submitRequested),
exhaustMap(({ draftId }) => api.placeOrder(draftId))
```

Các đoạn trên là **phác thảo phần bên trong pipeline**, giả định action/API ứng dụng đã định nghĩa; một Effect thực cần map response thành success/failure action và xử lý lỗi trong inner. Đừng chép `switchMap` từ ví dụ GET sang lệnh tạo đơn vì lời giải “chỉ cần cái mới nhất” có thể làm thất lạc receipt của mutation cũ đã commit.

### 9.2. Effect dùng state thế nào?

Khi Effect cần thông tin từ Store tại thời điểm action (ví dụ tenant ID, current filter), có thể dùng `concatLatestFrom` của `@ngrx/effects` hoặc chọn selector đúng scope. Nhưng **đừng** để một selector được subscribe dài hạn không cần thiết từ lúc Effect khởi tạo nếu chỉ cần snapshot sau action.

```ts
import {
  concatLatestFrom
} from '@ngrx/effects';
import { Store } from '@ngrx/store';

// Trong class effect đã inject Actions và Store:
readonly traceSelected$ = createEffect(
  () => this.actions$.pipe(
    ofType(CatalogPageActions.searchRequested),
    concatLatestFrom(() =>
      this.store.select(catalogFeature.selectStatus)
    ),
    tap(([action, status]) => {
      this.logger.record({
        actionType: action.type,
        statusAfterReducer: status
      });
    })
  ),
  { dispatch: false }
);
```

Đây là ví dụ quan sát/log, cần import `tap` và giả định `store`, `logger` là dependency đã inject. Không log raw query có thể chứa dữ liệu riêng tư, và chỉ thu thập telemetry theo chính sách consent. Vì action đã qua reducer, `statusAfterReducer` đối với `searchRequested` thường là `loading`. Nếu muốn đo **state trước** action, phải có thiết kế/middleware/test phù hợp, không đọc Store từ Effect rồi giả định là state trước.

## 10. Đăng ký Store, feature và Effects ở đúng phạm vi

Trong ứng dụng standalone, có thể dùng providers:

```ts
// app.config.ts — phương án đăng ký catalog ở app root.
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import {
  provideState,
  provideStore
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { catalogFeature } from './catalog.selectors';
import { CatalogEffects } from './catalog.effects';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),
    provideStore(),
    provideState(catalogFeature),
    provideEffects(CatalogEffects)
  ]
};
```

`provideStore()` tạo root Store infrastructure; `provideState(catalogFeature)` đăng ký feature state dưới key `catalog`; `provideEffects(CatalogEffects)` đăng ký Effect để nhận Actions. Không quên cung cấp `HttpClient` khi API service inject nó.

### 10.1. Root hay feature/route?

Nếu catalog chỉ cần khi vào một route, có thể đăng ký feature tại route:

```ts
// app.config.ts
export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(),
    provideRouter(routes),
    provideHttpClient()
  ]
};

// app.routes.ts — phương án THAY THẾ, không đăng ký trùng root.
export const routes: Routes = [
  {
    path: 'catalog',
    providers: [
      provideState(catalogFeature),
      provideEffects(CatalogEffects)
    ],
    loadComponent: () =>
      import('./catalog-page.component')
        .then(m => m.CatalogPageComponent)
  }
];
```

Các snippet của phương án route là **mô tả cấu hình thay thế**: cần import `ApplicationConfig`, `Routes`, `provideRouter`, `provideHttpClient`, `provideStore`, `provideState`, `provideEffects` và các symbol feature tương ứng. Không vừa khai báo catalog ở root vừa route một cách vô thức.

**Cảnh báo lifecycle:** `Route.providers` tạo route `EnvironmentInjector`, có thể tồn tại **lâu hơn component route** và được Router lưu lại tùy version/cấu hình. Không coi điều hướng ra URL khác là bằng chứng Effect/feature provider chắc chắn đã bị destroy ngay. Nếu state private hoặc workflow muốn reset khi rời trang, có policy reset/invalidation riêng và test Router thực tế. Với feature NgRx nên xác minh phiên bản và cơ chế remove feature/effect theo injector.

### 10.2. Nếu không đăng ký Effect thì sao?

Action vẫn có thể làm reducer chuyển `status='loading'`, nhưng **không có HTTP** từ Effect và không có success/failure action. Đó là một lỗi cấu hình dễ phát hiện: UI loading mãi, trong khi backend không nhận request.

Nếu không đăng ký reducer/feature state phù hợp, selector có thể không nhận feature key. Điều này khác với việc API trả mảng rỗng: phải phân biệt **DI/configuration problem** và **business data state**.

## 11. Component dùng selector, không tự sao chép Store vào state khác

Component chỉ cần đọc view model và dispatch ý định. Với NgRx hiện đại, `Store.selectSignal(selector)` trả Angular Signal để template đọc; đó là **projection của Store**, không phải writable Signal thứ hai.

```ts
// catalog-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import { CatalogPageActions } from './catalog.actions';
import { selectCatalogVm } from './catalog.selectors';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label>
      Tìm sản phẩm
      <input
        #queryInput
        type="search"
        [value]="vm().query"
        (keyup.enter)="search(queryInput.value)"
      />
    </label>

    <button type="button" (click)="search(queryInput.value)">
      Tìm
    </button>
    <button type="button" (click)="clear()">Xóa</button>

    @if (vm(); as current) {
      @if (current.status === 'idle') {
        <p>Nhập từ khóa để tìm kiếm.</p>
      } @else if (current.status === 'loading') {
        <p>Đang tải cho: {{ current.query }}</p>
      } @else if (current.status === 'error') {
        <p role="alert">{{ current.error?.message }}</p>
      } @else if (current.showEmpty) {
        <p>Không có sản phẩm phù hợp.</p>
      } @else if (current.status === 'success') {
        <p>Có {{ current.resultCount }} kết quả.</p>
        <ul>
          @for (product of current.products; track product.id) {
            <li>{{ product.title }}</li>
          }
        </ul>
      }
    }
  `
})
export class CatalogPageComponent {
  private readonly store = inject(Store);

  readonly vm = this.store.selectSignal(selectCatalogVm);

  search(raw: string): void {
    const query = raw.trim();

    if (!query) {
      this.clear();
      return;
    }

    this.store.dispatch(
      CatalogPageActions.searchRequested({
        query,
        requestId: crypto.randomUUID()
      })
    );
  }

  clear(): void {
    this.store.dispatch(CatalogPageActions.reset());
  }
}
```

`crypto.randomUUID()` trong ví dụ được gọi **trong sự kiện tương tác của browser**. Nếu chạy trong môi trường không hỗ trợ Web Crypto hoặc cần test ID xác định, dùng một **ID generator được inject** thay vì sinh ID ngay trong reducer/selector. Không dùng ID này để cấp quyền; backend phải xác thực và phân quyền HTTP.

### 11.1. Tại sao không dùng một writable Signal `products` trong component?

```ts
// PHẢN VÍ DỤ: nhân bản dữ liệu Store và làm mất source of truth.
readonly products = signal<Product[]>([]);

constructor() {
  this.store.select(catalogFeature.selectProducts)
    .subscribe(products => this.products.set([...products]));
}
```

Nếu chỉ để render, dùng `selectSignal` hoặc `store.select(...) | async`. Subscription thủ công trên Store còn đòi hỏi lifecycle/teardown phù hợp. Một bản sao writable khiến component khác có thể sửa dữ liệu mà Store không biết, gây hai nguồn sự thật.

### 11.2. Observable + AsyncPipe vẫn hoàn toàn hợp lệ

```ts
// Trong component:
readonly vm$ = this.store.select(selectCatalogVm);
```

```html
@if (vm$ | async; as current) {
  <p>{{ current.status }}</p>
}
```

Mẫu này yêu cầu import `AsyncPipe` trong component standalone và dùng template tương ứng. `AsyncPipe` quản lý subscription theo view; `selectSignal` có thể thuận tiện khi cần kết hợp thêm `computed` của Angular. Cả hai đều là **consumer**, không thay đổi ai sở hữu Store state.

### 11.3. Query từ URL nên do Router làm nguồn

Nếu tiêu chí tìm kiếm cần bookmark/Back/Forward, URL query params nên là source canonical. Một coordinator có thể đọc `ActivatedRoute.queryParamMap` và dispatch `searchRequested` khi criteria có ý nghĩa đổi. Khi đó **tránh** một effect khác vừa ghi query Store → Router vừa đọc Router → Store không có guard; thiết kế tốt là **event người dùng → router.navigate → route stream → action**.

## 12. State, effect, RxJS và Angular Signal khác nhau thế nào?

| Cơ chế | Trách nhiệm | Cách kích hoạt | Owner/lifecycle |
| --- | --- | --- | --- |
| NgRx `Store` | Giữ state chia sẻ và cho reducer xử lý action | `store.dispatch(action)` | Root/feature providers và phạm vi app |
| NgRx `createEffect` | Lắng nghe action, chạy IO/logic bất đồng bộ | Effect được đăng ký subscribe Actions | Scope effect registration |
| RxJS Observable | Biểu diễn luồng sự kiện/async | Subscribe, flattening operator | Subscription và producer |
| Angular `signal()` | Giữ state đồng bộ và notify consumers | `set/update` | Owner tạo Signal |
| Angular `computed()` | Dẫn xuất state đồng bộ thuần | Khi dependencies thay đổi và được đọc | Signal graph |
| Angular `effect()` | Side effect dựa vào Signal dependencies | Angular scheduler/effect run | Injection context/EffectRef |
| `Store.selectSignal` | Đọc selector Store như Signal | Store state thay đổi qua reducer | Consumer và Store internals |

**NgRx Effect không phải Angular `effect()`**. NgRx Effect là một pipeline trên **action stream**; Angular effect theo dõi **signal reads**. Không dùng Angular `effect` để phát action ngược lại vô điều kiện khi Store selector đổi: rất dễ tạo vòng `action → reducer → selector → effect → action`.

### 12.1. RxJS vẫn nằm giữa action và kết quả

```mermaid
sequenceDiagram
  participant UI as Angular Component
  participant S as NgRx Store
  participant E as NgRx Effect
  participant H as HttpClient/Server
  UI->>S: dispatch Search Requested(A)
  S->>S: reducer -> loading(A)
  S-->>UI: selector -> Signal loading(A)
  S->>E: Actions emits Search Requested(A)
  E->>H: subscribe GET A
  H-->>E: products A / error
  E->>S: emit Search Succeeded/Failed(A)
  S->>S: reducer checks activeRequestId
  S-->>UI: selector -> Signal success/error
```

Khi B đến trong lúc A chạy, `switchMap` của Effect unsubscribe GET A và bắt đầu B. Khi GET thất bại, `catchError` trong inner biến lỗi thành action failure, **outer Actions stream vẫn hoạt động**.

### 12.2. Có cần dùng cả `toSignal` trên Store không?

Không nhất thiết. `Store.selectSignal(...)` là API trực tiếp cho Angular Signals; `toSignal(store.select(...), ...)` là một lựa chọn khác khi cần bridge Observable với tùy chọn riêng, nhưng có thể tạo subscription riêng và phải xem đúng injector. Không tạo nhiều bridge chỉ để đọc cùng một selector trong template.

## 13. Concurrency, teardown và dữ liệu phiên đăng nhập

### 13.1. Latest-only không đủ để bảo đảm dữ liệu riêng tư

Một root Store có thể tồn tại qua nhiều lần đăng nhập trong cùng SPA runtime:

```text
T0  User A search → products A trong Store
T1  User A logout, app không reload
T2  User B login
T3  Component B đọc selector catalog
T4  Nếu Store chưa reset → có thể thấy products A
```

Phải có một **auth boundary** rõ:

1. Dispatch reset/invalidate các feature state private ngay khi logout/đổi tenant/quyền.
2. Cho Effects nhận sự kiện scope đổi để cancel in-flight request thuộc phiên cũ.
3. Cache key có user/tenant/permission generation khi response khác theo scope; không dùng chung entry private.
4. Reducer kiểm tra `requestId` **và** scope/generation nếu state phục vụ nhiều session.
5. Khi login B, không chấp nhận action success của A vào feature B.
6. Backend xác thực và phân quyền mọi request; NgRx action guard chỉ bảo vệ UI state, **không phải kiểm soát truy cập**.

Mẫu catalog cơ bản dùng `requestId`/`query` và `Reset` đủ để diễn giải bài toán latest-only trong một phiên. Trong multi-user production, mở rộng action/state để có `sessionGeneration` hoặc dispatch reset chắc chắn trên logout, và test race A/B.

### 13.2. Reset state và cancel Effect phải đồng hành

Nếu chỉ reducer reset, HTTP từ Effect có thể vẫn chạy. Nếu chỉ Effect cancel mà không reset Store, dữ liệu cũ vẫn hiển thị. Bởi vậy action `Reset` trong ví dụ được cả reducer **và Effect** xử lý.

Nếu một feature có request ngoài Effect này (polling, WebSocket, interceptor cache), chúng cần cleanup riêng theo owner. Client unsubscribe không bảo đảm server đã rollback mutation; với GET catalog không có thao tác ghi phải hoàn tác.

### 13.3. Scope của feature và root không đồng nghĩa vòng đời component

Một Effect đăng ký ở root **không bị hủy** chỉ vì component danh mục đóng. Một feature đăng ký ở route có thể sống theo route injector lâu hơn view. Nếu nghiệp vụ yêu cầu hủy theo **mỗi component instance**, cân nhắc local service/SignalStore thay vì một root Effect action stream chung hoặc bổ sung action/hợp đồng cancel rõ ràng.

### 13.4. SSR và state riêng từng request

Khi server-side rendering, không lưu dữ liệu user A trong một singleton module-level dùng chung process cho mọi request. Store/provider và cache phải cô lập theo request/auth scope đúng với môi trường thực tế. Một NgRx feature/root store của một app SSR được tạo cho request không nên bị tái sử dụng như global cache private giữa các request.

## 14. Những quy tắc giúp reducer và selector vẫn thuần

**Reducer là một hàm toán học của input:**

```text
nextState = reducer(previousState, action)
```

Với cùng `previousState` và `action`, kết quả phải như nhau, không phụ thuộc network, đồng hồ, random, storage hoặc current route ẩn.

### 14.1. Các phản ví dụ

```ts
// SAI: reducer phát HTTP.
on(CatalogPageActions.searchRequested, (state, action) => {
  http.get('/api/products').subscribe(...);
  return state;
});

// SAI: reducer ghi localStorage.
on(CatalogPageActions.reset, state => {
  localStorage.clear();
  return initialCatalogState;
});

// SAI: tự sinh timestamp/random trong reducer.
// Cùng action/state ở thời điểm khác có kết quả khác.
on(CatalogPageActions.searchRequested, state => ({
  ...state,
  startedAt: Date.now()
}));
```

Các đoạn sai là minh họa anti-pattern, không phải TS code hoàn chỉnh để biên dịch. HTTP đi vào Effect/service, persistence đi vào side-effect layer có consent và policy; nếu state cần timestamp, tạo timestamp **trước khi dispatch** rồi mang như payload hoặc dùng dữ liệu server có hợp đồng.

### 14.2. Không mutate array từ selector

```ts
// PHẢN VÍ DỤ: sort in-place làm thay đổi mảng trong Store.
const sorted = selectedProducts.sort(
  (a, b) => a.priceVnd - b.priceVnd
);

// ĐÚNG: tạo bản sao cho phép biến đổi.
const sorted = [...selectedProducts].sort(
  (a, b) => a.priceVnd - b.priceVnd
);
```

Nếu sắp xếp là derived view, đưa logic thuần vào `createSelector` và chỉ tính khi inputs thay đổi. Với sản phẩm thật, sort có thể đã do server làm theo query; tránh sort client làm sai pagination.

### 14.3. Tránh selector phụ thuộc state quá rộng

`createSelector(selectWholeRootState, root => ({...}))` có thể tính lại khi bất cứ field nào đổi. Chọn đúng input selectors cần thiết để memoization có ích. Ngược lại, tạo selector factory mới trong template mỗi lần change detection cũng làm mất lợi thế memoization.

## 15. Kiểm thử reducer: không cần TestBed, không HTTP

Reducer là phần dễ kiểm thử nhất vì **hàm thuần**. Gọi reducer trực tiếp với state và action.

### 15.1. Tìm kiếm mới tạo loading, không mutate state trước

```ts
// catalog.reducer.spec.ts
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';
import { catalogReducer } from './catalog.reducer';
import { initialCatalogState } from './catalog.models';

describe('catalogReducer', () => {
  it('Search Requested tạo state loading mới', () => {
    const before = initialCatalogState;

    const after = catalogReducer(
      before,
      CatalogPageActions.searchRequested({
        query: 'signals',
        requestId: 'A'
      })
    );

    expect(after).not.toBe(before);
    expect(before.status).toBe('idle');
    expect(after).toEqual({
      query: 'signals',
      products: [],
      status: 'loading',
      activeRequestId: 'A',
      error: null
    });
  });

  it('nhận success của request hiện hành', () => {
    const loading = catalogReducer(
      initialCatalogState,
      CatalogPageActions.searchRequested({
        query: 'rxjs',
        requestId: 'B'
      })
    );

    const after = catalogReducer(
      loading,
      CatalogApiActions.searchSucceeded({
        query: 'rxjs',
        requestId: 'B',
        products: [
          { id: 'P1', title: 'RxJS', priceVnd: 100_000 }
        ]
      })
    );

    expect(after.status).toBe('success');
    expect(after.activeRequestId).toBeNull();
    expect(after.products[0].id).toBe('P1');
    expect(after.error).toBeNull();
  });

  it('bỏ response muộn của A khi B đang active', () => {
    const a = catalogReducer(
      initialCatalogState,
      CatalogPageActions.searchRequested({
        query: 'sig', requestId: 'A'
      })
    );

    const b = catalogReducer(
      a,
      CatalogPageActions.searchRequested({
        query: 'signals', requestId: 'B'
      })
    );

    const afterLateA = catalogReducer(
      b,
      CatalogApiActions.searchSucceeded({
        query: 'sig',
        requestId: 'A',
        products: [
          { id: 'OLD', title: 'Cũ', priceVnd: 1 }
        ]
      })
    );

    expect(afterLateA).toBe(b); // Trả nguyên state B.
    expect(afterLateA.status).toBe('loading');
    expect(afterLateA.query).toBe('signals');
  });

  it('mảng rỗng thành success, không thành lỗi', () => {
    const loading = catalogReducer(
      initialCatalogState,
      CatalogPageActions.searchRequested({
        query: 'unknown', requestId: 'C'
      })
    );

    const after = catalogReducer(
      loading,
      CatalogApiActions.searchSucceeded({
        query: 'unknown',
        requestId: 'C',
        products: []
      })
    );

    expect(after.status).toBe('success');
    expect(after.products).toEqual([]);
    expect(after.error).toBeNull();
  });

  it('reset xóa state, success cũ không được nhận', () => {
    const loading = catalogReducer(
      initialCatalogState,
      CatalogPageActions.searchRequested({
        query: 'signals', requestId: 'D'
      })
    );

    const reset = catalogReducer(
      loading,
      CatalogPageActions.reset()
    );

    const lateSuccess = catalogReducer(
      reset,
      CatalogApiActions.searchSucceeded({
        query: 'signals',
        requestId: 'D',
        products: [
          { id: 'LATE', title: 'Lỗi', priceVnd: 1 }
        ]
      })
    );

    expect(reset).toEqual(initialCatalogState);
    expect(lateSuccess).toBe(reset);
  });

  it('lỗi của request hiện hành tạo state error', () => {
    const loading = catalogReducer(
      initialCatalogState,
      CatalogPageActions.searchRequested({
        query: 'rxjs', requestId: 'E'
      })
    );

    const after = catalogReducer(
      loading,
      CatalogApiActions.searchFailed({
        query: 'rxjs',
        requestId: 'E',
        error: {
          kind: 'http',
          message: '503'
        }
      })
    );

    expect(after.status).toBe('error');
    expect(after.products).toEqual([]);
    expect(after.error?.kind).toBe('http');
  });
});
```

Các test trên **không gọi API** và không cần tạo Angular component. Nếu reducer cần TestBed/HttpTestingController để chạy, thường ranh giới trách nhiệm đã bị trộn.

## 16. Kiểm thử selector và Store integration

### 16.1. Kiểm thử projector thuần

Vì `selectCatalogVm` được tạo từ các selector input, có thể kiểm tra projector để cô lập phép tính view model:

```ts
import { selectCatalogVm } from './catalog.selectors';

it('selector phân biệt loading và success rỗng', () => {
  const loadingVm = selectCatalogVm.projector(
    'rxjs',
    [],
    'loading',
    null
  );

  const emptyVm = selectCatalogVm.projector(
    'rxjs',
    [],
    'success',
    null
  );

  expect(loadingVm.showEmpty).toBeFalse();
  expect(emptyVm.showEmpty).toBeTrue();
  expect(emptyVm.resultCount).toBe(0);
});
```

Test projector chứng minh **công thức**, không chứng minh selector đã được nối đúng feature key `catalog`. Vì thế có thêm test integration.

### 16.2. Test selector thật với Store trong TestBed

```ts
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { catalogReducer } from './catalog.reducer';
import { selectCatalogVm } from './catalog.selectors';
import { CatalogPageActions } from './catalog.actions';

it('Store dispatch làm selectSignal cập nhật', () => {
  TestBed.configureTestingModule({
    providers: [
      provideStore({ catalog: catalogReducer })
    ]
  });

  const store = TestBed.inject(Store);
  const vm = store.selectSignal(selectCatalogVm);

  expect(vm().status).toBe('idle');

  store.dispatch(CatalogPageActions.searchRequested({
    query: 'signals',
    requestId: 'A'
  }));

  expect(vm().status).toBe('loading');
  expect(vm().query).toBe('signals');
});
```

Không đăng ký `CatalogEffects` trong test này: ta đang kiểm thử **Store + reducer + selector**, tránh HTTP làm nhiễu kết quả. Một bộ test component có thể dùng `provideMockStore` từ `@ngrx/store/testing` để mock selector khi chỉ cần kiểm tra view/dispatch; test effect nên mock `Actions` và API riêng, không giả lập toàn hệ thống.

### 16.3. Một bất biến memoization cần hiểu

Khi dispatch action không liên quan, nếu selector inputs không đổi, `selectCatalogVm` có thể trả **cùng object reference** và không tính projector lại. Đây là tối ưu, không phải business rule phải đúng trong mọi custom memoization. Test chủ yếu nên assert **giá trị view model đúng**; chỉ assert số lượt recomputation khi tính năng performance cụ thể đòi hỏi.

## 17. Kiểm thử Effect: action A/B, lỗi và cancellation

NgRx Effects có hai khía cạnh cần chứng minh:

1. **Action nào khiến Effect gọi API và phát outcome nào?**
2. **Subscription HTTP nào bị hủy khi có action mới hoặc Reset?**

Có thể test trực tiếp effect bằng `provideMockActions` và fake API, không cần toàn Store/reducer.

### 17.1. Fake API có teardown spy

```ts
// catalog-effect-fakes.spec.ts — rút gọn theo mục đích test
import { Observable, Subject } from 'rxjs';
import { Product } from './catalog.models';

class FakeCatalogApi {
  readonly started: string[] = [];
  readonly stopped: string[] = [];

  private readonly pending =
    new Map<string, Subject<readonly Product[]>>();

  search(query: string): Observable<readonly Product[]> {
    return new Observable<readonly Product[]>(subscriber => {
      this.started.push(query);

      const inner = this.subject(query).subscribe(subscriber);

      return () => {
        this.stopped.push(query);
        inner.unsubscribe();
      };
    });
  }

  emit(query: string, products: readonly Product[]): void {
    this.subject(query).next(products);
  }

  fail(query: string): void {
    this.subject(query).error(new Error('mock-failure'));
  }

  private subject(query: string): Subject<readonly Product[]> {
    let source = this.pending.get(query);

    if (!source) {
      source = new Subject<readonly Product[]>();
      this.pending.set(query, source);
    }

    return source;
  }
}
```

`started` ghi **lúc subscribe** inner, `stopped` ghi lúc teardown, bao gồm complete/error và unsubscribe. Để phân biệt nguyên nhân chính xác, có thể thêm flag terminal hoặc kiểm tra `HttpTestingController.req.cancelled`. Một `finalize` đơn lẻ không chứng minh “user đã cancel” vì nó còn chạy khi complete/error.

### 17.2. B đến khi A còn chạy: A bị unsubscribe, chỉ B thắng

```ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject, Subscription } from 'rxjs';
import { CatalogEffects } from './catalog.effects';
import { CatalogApi } from './catalog.api';
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';

describe('CatalogEffects', () => {
  let actions$: Subject<Action>;
  let api: FakeCatalogApi;
  let effects: CatalogEffects;

  beforeEach(() => {
    actions$ = new Subject<Action>();
    api = new FakeCatalogApi();

    TestBed.configureTestingModule({
      providers: [
        CatalogEffects,
        provideMockActions(() => actions$),
        { provide: CatalogApi, useValue: api }
      ]
    });

    effects = TestBed.inject(CatalogEffects);
  });

  it('switchMap hủy A khi B đến', () => {
    const emitted: Action[] = [];
    const sub: Subscription = effects.load$
      .subscribe(action => emitted.push(action));

    actions$.next(CatalogPageActions.searchRequested({
      query: 'sig',
      requestId: 'A'
    }));
    expect(api.started).toEqual(['sig']);

    actions$.next(CatalogPageActions.searchRequested({
      query: 'signals',
      requestId: 'B'
    }));

    expect(api.started).toEqual(['sig', 'signals']);
    expect(api.stopped).toContain('sig');

    api.emit('sig', [
      { id: 'OLD', title: 'Cũ', priceVnd: 1 }
    ]);
    api.emit('signals', [
      { id: 'NEW', title: 'Mới', priceVnd: 2 }
    ]);

    expect(emitted).toEqual([
      CatalogApiActions.searchSucceeded({
        query: 'signals',
        requestId: 'B',
        products: [
          { id: 'NEW', title: 'Mới', priceVnd: 2 }
        ]
      })
    ]);

    sub.unsubscribe();
  });

  it('Reset dọn request active và không phát success', () => {
    const emitted: Action[] = [];
    const sub = effects.load$.subscribe(
      action => emitted.push(action)
    );

    actions$.next(CatalogPageActions.searchRequested({
      query: 'rxjs',
      requestId: 'C'
    }));
    actions$.next(CatalogPageActions.reset());

    expect(api.stopped).toContain('rxjs');

    api.emit('rxjs', [
      { id: 'LATE', title: 'Trễ', priceVnd: 1 }
    ]);

    expect(emitted).toEqual([]);
    sub.unsubscribe();
  });

  it('inner error thành failure, action sau vẫn chạy', () => {
    const emitted: Action[] = [];
    const sub = effects.load$.subscribe(
      action => emitted.push(action)
    );

    actions$.next(CatalogPageActions.searchRequested({
      query: 'first',
      requestId: 'D'
    }));
    api.fail('first');

    actions$.next(CatalogPageActions.searchRequested({
      query: 'second',
      requestId: 'E'
    }));
    api.emit('second', []);

    expect(emitted.length).toBe(2);
    expect(emitted[0].type)
      .toBe(CatalogApiActions.searchFailed.type);
    expect(emitted[1]).toEqual(
      CatalogApiActions.searchSucceeded({
        query: 'second',
        requestId: 'E',
        products: []
      })
    );

    sub.unsubscribe();
  });
});
```

Những test này quan sát **output Observable của Effect**; trong test thực tế, NgRx runtime sẽ nhận action output và dispatch vào Store. Việc `FakeCatalogApi` không complete trong `emit` là cố ý: giúp thấy teardown của inner khi B đến hoặc Reset. Với HTTP GET thực, source thường tự complete sau một response.

### 17.3. HttpTestingController: xác nhận cancel HTTP thật ở client

Fake Subject chứng minh logic RxJS; HTTP testing giúp xác nhận `HttpClient` bị unsubscribe:

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import { Action } from '@ngrx/store';
import { Subject } from 'rxjs';

it('Effect hủy GET A, chỉ nhận response B', () => {
  const actions$ = new Subject<Action>();

  TestBed.configureTestingModule({
    providers: [
      CatalogEffects,
      CatalogApi,
      provideMockActions(() => actions$),
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const effects = TestBed.inject(CatalogEffects);
  const httpMock = TestBed.inject(HttpTestingController);
  const outcomes: Action[] = [];
  const sub = effects.load$.subscribe(action => {
    outcomes.push(action);
  });

  actions$.next(CatalogPageActions.searchRequested({
    query: 'sig',
    requestId: 'A'
  }));

  const reqA = httpMock.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/products' &&
    req.params.get('q') === 'sig'
  );

  actions$.next(CatalogPageActions.searchRequested({
    query: 'signals',
    requestId: 'B'
  }));

  expect(reqA.cancelled).toBeTrue();

  const reqB = httpMock.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/products' &&
    req.params.get('q') === 'signals'
  );

  reqB.flush([
    { id: 'P1', title: 'Signals', priceVnd: 100_000 }
  ]);

  expect(outcomes).toEqual([
    CatalogApiActions.searchSucceeded({
      query: 'signals',
      requestId: 'B',
      products: [
        { id: 'P1', title: 'Signals', priceVnd: 100_000 }
      ]
    })
  ]);

  sub.unsubscribe();
  httpMock.verify({ ignoreCancelled: true });
});
```

`reqA.cancelled` chỉ khẳng định **client testing backend** xem request A đã bị hủy. Không suy ra server đã rollback mutation. `httpMock.expectOne(predicate)` nhận một **HttpRequest**, nên đọc `req.url/req.params` trong predicate; object `reqA` sau khi match là **TestRequest** có `cancelled`/`flush`.

### 17.4. Có nên test mọi thứ trong một TestBed?

Không bắt buộc. Một test HTTP lớn có thể đi qua component → Store → Effect → HttpClient, nhưng khó biết failure ở đâu. Tách:

- **Reducer unit:** state transition, request ID guard.
- **Selector unit:** projection thuần.
- **Store integration:** reducer được đăng ký đúng feature key.
- **Effect unit:** action input, cancellation, outcome action, xử lý error.
- **HTTP test:** số request, query, hủy, status code.
- **UI test:** template hiển thị loading/success/error và dispatch đúng action.

Một bộ test end-to-end vẫn hữu ích để kiểm tra wiring, nhưng không thay thế các phép thử độc lập rõ nguyên nhân.

## 18. DevTools, runtime checks và khả năng trace

NgRx được chọn không chỉ vì cú pháp reducer, mà vì **trace state transition**:

```text
[Catalog Page] Search Requested (A)
  state.catalog.status: idle -> loading

[Catalog Page] Search Requested (B)
  state.catalog.query: "sig" -> "signals"

[Catalog API] Search Succeeded (B)
  state.catalog.status: loading -> success
```

NgRx DevTools có thể giúp xem action, diff state và replay trong môi trường development. Khi bật:

- Không gửi token/password/PII nhạy cảm vào action/state/log.
- Không dùng DevTools ở production mà không có policy an toàn.
- Chú ý số lượng action và payload lớn ảnh hưởng hiệu năng.
- Runtime checks phát hiện một số mutation/serializability issues, nhưng không tự phát hiện lỗi hợp đồng nghiệp vụ như “response A ghi đè B”.
- Log action theo source/type, có correlation ID đã làm sạch; không log toàn bộ dữ liệu riêng tư.

**Không coi có thể time-travel là được phép replay hiệu ứng HTTP thật.** Reducer replay có thể thuần; Effect gọi API lại là side effect có thể gây mutation. Cần tách replay/debug khỏi việc gửi lại đơn hàng hoặc thanh toán.

## 19. Bài thực hành: thiết kế luồng tìm kiếm có race và reset

Một catalog có ô tìm kiếm và feature Store duy nhất. Mọi hành động diễn ra trong **một phiên user A**, trừ tình huống logout cuối. Backend GET trả mảng `Product[]` hoặc HTTP error; `CatalogState` và action được định nghĩa như mục 4–6.

### 19.1. Dữ kiện tình huống

| Mốc | Sự kiện |
| --- | --- |
| T0 | State ban đầu: `query=''`, `status='idle'`, `products=[]` |
| T1 | Search Requested `query='sig', requestId='A'`; HTTP A chưa trả |
| T2 | Search Requested `query='signals', requestId='B'` trước khi A hoàn tất |
| T3 | HTTP B trả `[{id:'S1', title:'Signals', priceVnd:100000}]` rồi complete |
| T4 | Một nguồn cũ cố dispatch Search Succeeded cho request A với sản phẩm `OLD` |
| T5 | User nhấn Reset |
| T6 | Search Requested `query='rxjs', requestId='C'`; HTTP C trả status 503 |
| T7 | User thử lại `query='rxjs', requestId='D'`; HTTP D trả mảng rỗng thành công |
| T8 | User A logout; user B đăng nhập trong cùng SPA runtime; một success của scope A tới muộn |

Giả định mọi request ID trong tình huống là **khác nhau** và feature state có chính sách **latest-only**. Với T8, hãy mở rộng state/action thêm `sessionGeneration` hoặc bảo đảm reset và guard dữ liệu riêng tư như mục 13; đừng coi request ID đơn thuần là cơ chế phân quyền.

### 19.2. Câu hỏi

1. Vẽ sơ đồ **UI → action → reducer/Effect → API → result action → reducer → selector** cho T1 đến T3.
2. Viết tên và payload bốn action `Search Requested`, `Search Succeeded`, `Search Failed`, `Reset`.
3. Tại T2, reducer phải cập nhật field nào? Effect phải làm gì với HTTP A? Vì sao hai lớp trách nhiệm khác nhau?
4. T3 state phải là gì? `resultCount` nên nằm trong reducer state hay selector?
5. T4 là action success cũ đã được dispatch từ một nguồn khác. Reducer dùng điều kiện nào để bỏ qua?
6. T5: chỉ reset reducer có đủ hủy HTTP in-flight không? Thiết kế Effect nhận Reset ra sao?
7. T6: `catchError` đặt ở đâu để T7 vẫn được xử lý? State error và success rỗng khác nhau thế nào?
8. T8 cần reset/cancel/guard dữ liệu nào, kể cả cache/NgRx Store và response muộn?
9. Viết một selector trả `query/status/products/resultCount/showEmpty`. Khi nào projector không cần chạy lại?
10. Viết năm test: reducer guard late A, selector empty vs loading, Effect hủy A, Effect lỗi C rồi nhận D, HTTP cancellation, và một test logout scope.
11. Nếu đây là thao tác **thanh toán POST** thay vì GET tìm kiếm, `switchMap` có còn mặc định hợp lý không? Giải thích.
12. Nếu một ô tooltip chỉ dùng trong CatalogPage, nên lưu ở NgRx Store hay component Signal? Vì sao?

### 19.3. Tự đối chiếu

| Mốc | State/Effect mong đợi |
| --- | --- |
| T0 | `idle`, query rỗng, danh sách rỗng, không có request active |
| T1 | Reducer chuyển `loading(A)`, Effect subscribe GET A |
| T2 | Reducer chuyển `loading(B)` và xóa products cũ, Effect `switchMap` unsubscribe A rồi subscribe B |
| T3 | Effect phát success(B); reducer nhận vì ID/query khớp, state `success(B)` có một sản phẩm |
| T4 | Reducer trả nguyên state vì `activeRequestId` không phải A |
| T5 | Reducer reset state; Effect nhận Reset để cancel inner nếu còn |
| T6 | Effect chuyển HTTP 503 thành Search Failed(C); reducer tạo state `error` |
| T7 | Lệnh D vẫn được xử lý; response [] tạo `success` với `products=[]`, selector `showEmpty=true` |
| T8 | Reset/clear private state; invalidate cache của A; hủy kết nối/request cũ; guard session generation để B không thấy dữ liệu A |

**Bốn thành phần:**

- **Action:** source of truth về event/intent có payload nhận diện.
- **Reducer:** cập nhật bất biến; không gọi API, guard ID/query/scope.
- **Selector:** trả view model, tính `resultCount/showEmpty` từ state; không thực hiện side effect.
- **Effect:** HTTP GET latest-only, hủy request cũ, bắt lỗi inner và phát outcome action.

**Test nên đạt:**

- Reducer với response A muộn trả cùng state reference B; success B được nhận.
- Selector phân biệt `loading + []` với `success + []`.
- Fake Effect nhận hai action A/B, thấy teardown A và success B duy nhất.
- Effect sau 503 vẫn nhận action D và phát success empty.
- `HttpTestingController` xác nhận request A bị cancel; chỉ request B còn active.
- Khi logout A rồi login B, state/cache của A không hiển thị dù URL/query giống; response A muộn bị từ chối.
- Một tooltip local chỉ cần `signal(false)` trong component; đẩy vào Store có thể làm tăng complexity không cần thiết.

**Nếu đổi từ GET sang POST:** không mặc định dùng `switchMap`. Dù unsubscribe client, server có thể đã commit. Cần chọn `concatMap/mergeMap/exhaustMap` theo hợp đồng xử lý lệnh ghi và dùng idempotency/đối soát phía server.

## 20. Các lỗi thường gặp và checklist code review

### 20.1. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Reducer gọi HTTP hoặc storage | Không còn pure/deterministic, khó test/replay | Đưa IO sang Effect/service |
| Effect trực tiếp mutate Store state | Mất một chiều và bỏ qua reducer invariants | Phát result action, reducer cập nhật |
| Action name quá chung `Set Data` | Không rõ nguồn/sự kiện | `[Catalog API] Search Succeeded` với payload |
| Chỉ lưu boolean loading | Không phân biệt idle/empty/error/cancel | State union/status rõ |
| Không có requestId/scope guard | Response A có thể ghi đè B | Correlation ID + reducer guard |
| `catchError` ngoài `switchMap` | Effect có thể complete sau một lỗi | Bắt lỗi từng inner |
| Dùng `switchMap` cho payment | Mất receipt client, server có thể commit | Chọn operator write phù hợp, idempotency |
| Lưu `resultCount` dư thừa | Hai field không đồng bộ | Dùng selector derived |
| Mutate mảng từ selector | Memoization/selectors sai | Copy bất biến |
| Gọi `store.select(...).subscribe()` chỉ để render | Manual lifecycle, nhân bản state | `selectSignal` hoặc `AsyncPipe` |
| Dispatch action từ Angular `effect` đọc chính selector | Dễ vòng action/effect | Handler một chiều hoặc coordinator có guard |
| Đăng ký thiếu `provideEffects` | Chỉ loading, không gọi API | Kiểm tra root/feature registration |
| Reset reducer nhưng Effect không cancel | HTTP cũ còn chạy | Effect cũng xử lý Reset |
| Logout nhưng root Store/cache còn data A | Rủi ro lộ dữ liệu | Clear/invalidate/cancel + generation |
| NgRx Store cho mọi tooltip local | Boilerplate và tăng coupling | Local Signal/component store |

### 20.2. Checklist

- **Action:** tên có nguồn rõ, payload typed, có `requestId`/scope khi cần?
- **Reducer:** không side effect, không mutation, cùng input cho cùng output, xử lý reset/error/success rỗng?
- **State:** source of truth duy nhất, lưu data cần thiết, không lưu những derived values có thể tính bằng selector?
- **Selector:** thuần, memoized, không gọi API/dispatch, không mutate dữ liệu?
- **Effect:** dùng `ofType` đúng action, flattening operator đúng nghiệp vụ, HTTP outcome thành action?
- **Error:** `catchError` ở inner, outer Actions tiếp tục hoạt động sau lỗi?
- **Cancellation:** request cũ/hủy/reset có teardown, không nhầm client unsubscribe với server rollback?
- **Wiring:** `provideStore`, `provideState`, `provideEffects` và `provideHttpClient` đăng ký đúng scope/version?
- **UI:** render qua `selectSignal`/`AsyncPipe`, action từ handler; không tự tạo writable copy của Store?
- **Session:** root state/cache có clear khi logout/đổi user/tenant, reject response cũ?
- **Testing:** reducer, selector, Effect, HttpClient, Store integration và UI được test ở tầng phù hợp?
- **Security:** không log/action chứa secret hoặc dữ liệu riêng tư không cần thiết; backend luôn phân quyền?

### 20.3. Tài liệu đối chiếu

- [NgRx — Store Overview](https://ngrx.io/guide/store).
- [NgRx — Actions](https://ngrx.io/guide/store/actions).
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers).
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors).
- [NgRx — createFeature / feature creators](https://ngrx.io/guide/store/feature-creators).
- [NgRx — Effects](https://ngrx.io/guide/effects).
- [NgRx — Testing Effects](https://ngrx.io/guide/effects/testing).
- [NgRx — @ngrx/store API Reference](https://ngrx.io/api/store).
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).
- [Angular — Signals](https://angular.dev/guide/signals).

**Ghi nhớ:** NgRx Store tổ chức state theo một chiều: **Action nêu sự kiện → Reducer tạo state mới → Selector cung cấp view model → UI render**, trong khi **Effect nghe action, thực hiện IO và phát outcome action**. Tính đúng đắn không chỉ nằm ở việc “GET trả dữ liệu”: phải kiểm tra **thứ tự yêu cầu, response cũ, lỗi, reset, vòng đời subscription, phạm vi phiên người dùng và các bất biến của reducer**. Khi dùng NgRx ở đúng phạm vi, Signals và RxJS bổ sung cho Store thay vì tạo thêm nguồn state cạnh tranh.
