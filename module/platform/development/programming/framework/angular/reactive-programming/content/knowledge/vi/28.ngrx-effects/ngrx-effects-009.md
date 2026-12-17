# Ngăn effect tự kích hoạt lặp và vòng phản hồi giữa nhiều effect

## 1. Vì sao một lần click có thể biến thành hàng trăm action?

Trong Angular sử dụng **NgRx Effects**, một action thường đại diện cho sự kiện người dùng, ví dụ nhấn nút tìm kiếm. Effect nhận action, gọi HTTP, rồi phát action kết quả để reducer cập nhật Store. Nhưng nếu action kết quả vô tình lại kích hoạt chính Effect ban đầu, ứng dụng có thể gọi HTTP lặp vô hạn, tiêu tốn CPU, băng thông và làm giao diện nhấp nháy.

Hãy xem một chuỗi có vấn đề:

```text
Người dùng: "Tải danh mục"
  -> [Catalog] Load Requested
      -> Effect A gửi GET
      -> [Catalog API] Load Succeeded
          -> Effect B dispatch [Catalog] Load Requested
              -> Effect A lại gửi GET
              -> [Catalog API] Load Succeeded
                  -> Effect B lại dispatch ...
```

Một lỗi khác còn kín đáo hơn: Effect chỉ muốn ghi log từ action, dùng `tap(...)` nhưng **quên khai báo `dispatch: false`**. Observable đó phát lại action gốc; NgRx có thể dispatch action ấy một lần nữa, làm chính Effect tiếp tục nhận nó.

Bài thuộc chương **NgRx Effects** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm ở đây là **ngăn effect tự kích hoạt lặp và vòng phản hồi giữa nhiều effect**, không chỉ nhớ tên các toán tử.

**Sau bài học, người học có thể:**

1. Nhận dạng vòng lặp effect trực tiếp `A → A`, gián tiếp `A → B → A` và vòng lặp do Store/router/HTTP interceptor.
2. Phân biệt action **ý định/request**, action **kết quả**, notification và action **reset**, với chủ sở hữu rõ.
3. Sử dụng `dispatch: false` đúng chỗ cho side effect không phát action mới.
4. Thiết kế luồng action một chiều và xác định action nào được phép kích hoạt một HTTP request.
5. Dùng `concatLatestFrom`, reducer guard, request ID, `switchMap` và giới hạn retry mà không tạo vòng phản hồi.
6. Phân biệt khử trùng lặp ý định với **hủy subscription** và **idempotency phía server**.
7. Viết reducer/Effect, component tiêu thụ Store bằng Signals và kiểm thử RxJS marbles, HTTP, UI để bảo đảm **một ý định tạo số request xác định**.
8. Phát hiện chuỗi action bùng nổ bằng NgRx DevTools, assertion số lần gọi, logging an toàn và cảnh báo vận hành.

## 2. Mô hình tư duy: action graph, không phải “Effect chạy một lần”

Mỗi Effect là một phép ánh xạ từ **action đầu vào** sang **không hoặc nhiều action đầu ra**. Khi ghép các Effect, ta có một **đồ thị luồng action**. Một chu trình trong đồ thị có thể tạo vòng lặp nếu không có điều kiện dừng chắc chắn.

```mermaid
flowchart LR
    UI["Người dùng"] --> R["Load Requested"]
    R --> EA["Effect tải dữ liệu"]
    EA --> S["Load Succeeded"]
    S --> RED["Reducer → Store"]
    S --> EB["Effect tự làm mới"]
    EB --> R
```

Vòng lặp ở đây không đến từ việc `Store` “tự chạy Effect” mỗi lần state thay đổi. Nó đến từ **Effect B phát một action mà Effect A lắng nghe**. Với cùng dữ kiện và không có điều kiện dừng, graph chứa chu trình không giới hạn.

### Ba câu hỏi cần trả lời khi đọc một Effect

1. Effect lắng nghe **những action type nào** qua `ofType(...)`?
2. Với mỗi action đầu vào, Observable trả **action type nào** hoặc có `dispatch:false`?
3. Các action đầu ra có đường quay về một trong các action đầu vào hay không, trực tiếp hoặc thông qua Effect khác?

Đặt một loại action vào `ofType` chưa làm nó nguy hiểm. Vấn đề phát sinh khi các đường phát action tạo **chu trình có thể thực thi mãi**, không được chặn bởi trạng thái, số lượt hoặc sự kiện mới của người dùng.

### Một action không tự đồng nghĩa với một HTTP request

`store.dispatch(action)` đưa action vào Store; reducers xử lý state, rồi các Effects có thể quan sát action ấy. **Một action có thể được nhiều Effect lắng nghe**, và một Effect có thể phát nhiều action nếu được thiết kế như vậy. Chính sách “một request cho một lượt tải” cần được áp dụng **có chủ đích**, không phải mặc định của NgRx.

## 3. Những dạng vòng phản hồi cần phân biệt

| Mẫu | Ví dụ | Hậu quả | Ranh giới sửa |
| --- | --- | --- | --- |
| **Tự phát lại cùng action** | `ofType(load).pipe(map(() => load()))` | Action sinh chính nó không dừng. | Không phát lại trigger; phát action kết quả khác hoặc `dispatch:false`. |
| **`tap` rồi quên `dispatch:false`** | `ofType(saved).pipe(tap(showToast))` | Source action bị trả ra và dispatch lần nữa. | Khai báo non-dispatch effect. |
| **Vòng hai Effect** | `load → success → load` | GET liên tục dù server luôn thành công. | Cắt cạnh `success → load`; trigger từ ý định riêng. |
| **Đổi state → tự dispatch** | Effect/observer chọn Store và dispatch action sửa cùng field. | Lặp phản hồi do state bị ghi lại. | Có owner riêng; selector chỉ đọc, action từ intent cụ thể. |
| **Lỗi → retry vô hạn** | `loadFailed → retryRequested → loadFailed` | “Retry storm”, khuếch đại lỗi máy chủ. | Ngân sách retry, backoff, điều kiện lỗi, manual retry độc lập. |
| **Hai feature làm mới nhau** | `CustomerUpdated → refreshOrders → OrdersLoaded → refreshCustomer` | Request chéo lặp giữa feature. | Đồ thị dependency có một chiều và invalidation rõ phạm vi. |
| **Router ↔ Store ↔ Effect** | Query URL đổi → Store action → navigate cùng URL. | History/guards/navigation bị kích hoạt dư. | URL source of truth, navigation chỉ từ intent, no-op guard. |
| **Poll có chủ đích** | Timer phát tick, Effect GET. | Có nhiều request **theo thiết kế**. | Chu kỳ, stop signal, visibility, teardown, backpressure. |

Không phải mọi chu trình đều sai: một workflow **polling có nút Bắt đầu/Dừng, khoảng chờ và điều kiện dừng** có thể hợp lệ. Điều cần ngăn là một **action kết quả tự suy ra quyền bắt đầu một lượt mới vô hạn** khi không có hợp đồng ngừng hoặc không có intent mới.

## 4. Ngữ nghĩa thứ tự: reducer xử lý action trước Effects

Theo mô hình NgRx Store/Effects, action đi qua reducers để tính state mới **trước khi** Effects xử lý action đó. Điều này cho phép Effect kiểm tra state đã được reducer chuyển sang `loading` hoặc request ID đã được ghi nhận.

```mermaid
sequenceDiagram
    participant U as UI
    participant ST as NgRx Store
    participant R as Reducer
    participant FX as NgRx Effect
    participant API as HTTP
    participant V as Consumer
    U->>ST: dispatch(searchSubmitted)
    ST->>R: reduce(previousState, action)
    R-->>ST: status=loading, activeRequestId=r1
    ST-->>V: selector có trạng thái loading
    ST->>FX: searchSubmitted (đã được reduce)
    FX->>API: GET theo query r1
    API-->>FX: response
    FX->>ST: dispatch(loadSucceeded(r1))
    ST->>R: reduce(currentState, success)
    R-->>ST: status=ready, items mới
    ST-->>V: selector có trạng thái ready
```

**Hai thời điểm khác nhau:** xử lý reducer là chuyển state đồng bộ theo action; còn GET và Angular render có lịch riêng. Không suy ra rằng DOM đã paint xong ngay sau `store.dispatch(...)`. Test view phải chờ cơ chế Angular change detection phù hợp, còn test Effect phải điều khiển luồng action/response.

### Guard state phải nhìn đúng thời điểm

Vì reducer chạy trước Effect, nếu reducer đã lưu `activeRequestId=r1` lúc nhận `searchSubmitted(r1)`, Effect có thể dùng `concatLatestFrom(() => store.select(...))` để kiểm tra **r1 còn đang là lượt hợp lệ**. Nhưng nếu reducer trả cùng state vì action trùng, Effect phải **bỏ qua action trùng trước khi `switchMap` hủy request đang chạy**. Ta sẽ xây ranh giới này cẩn thận ở phần 14.

## 5. Anti-pattern trực tiếp: Effect phát lại action gốc

### 5.1. Tự dispatch một action từ `map`

```ts
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { map } from 'rxjs';
import { CatalogPageActions } from './catalog.actions';

// SAI: đầu vào và đầu ra là cùng loại action.
export const brokenLoop = createEffect(
  (actions$ = inject(Actions)) => actions$.pipe(
    ofType(CatalogPageActions.searchSubmitted),
    map(action => CatalogPageActions.searchSubmitted({
      query: action.query,
      requestId: action.requestId,
    })),
  ),
  { functional: true },
);
```

Trong mẫu sai, `ofType(searchSubmitted)` nhận một action, `map` tạo một action khác có **cùng type** và NgRx dispatch nó. Effect lại nhìn thấy action mới → tiếp tục. Nếu không có điều kiện dừng, hành vi có thể tiêu tốn CPU hoặc bị framework/runtime chặn bằng lỗi; **không trông đợi framework tự nhận ra chu trình và sửa logic cho mình**.

### 5.2. `tap` không làm mất emission

```ts
import { tap } from 'rxjs';
import { CatalogApiActions } from './catalog.actions';
import { ToastService } from './toast.service';

// SAI: tap vẫn trả source action; dispatch mặc định là true.
export const brokenToast = createEffect(
  (
    actions$ = inject(Actions),
    toast = inject(ToastService),
  ) => actions$.pipe(
    ofType(CatalogApiActions.loadSucceeded),
    tap(() => toast.success('Đã tải xong')),
  ),
  { functional: true },
);
```

`tap` thực hiện side effect nhưng **không biến stream thành `Observable<void>`**. Nó trả nguyên action `loadSucceeded` tới cuối Effect. Với tùy chọn dispatch mặc định, NgRx có thể dispatch lại chính action success; Effect nhận success lần nữa rồi hiển thị toast mãi.

### 5.3. Cách sửa với `dispatch:false`

```ts
export const notifyAfterLoad = createEffect(
  (
    actions$ = inject(Actions),
    toast = inject(ToastService),
  ) => actions$.pipe(
    ofType(CatalogApiActions.loadSucceeded),
    tap(() => toast.success('Đã tải xong')),
  ),
  { functional: true, dispatch: false },
);
```

**`dispatch: false`** nói rằng emission của Effect này **không được tự động dispatch thành action**. Dùng cho toast, analytics, log an toàn hoặc tác vụ chỉ tạo side effect. Không dùng `dispatch:false` với một Effect có nhiệm vụ phát `loadSucceeded`/`loadFailed`, vì reducer sẽ không nhận kết quả.

Mẫu trên giả định ứng dụng có `ToastService`. Nó được cố ý tách khỏi feature implementation ở các phần tiếp theo, nơi không có dependency toast. **Không thêm cả `brokenToast` và `notifyAfterLoad` vào providers**; các đoạn có nhãn “SAI” chỉ để nhận diện lỗi.

### 5.4. Đừng “sửa” bằng cách trả `undefined`

Một Effect mặc định dispatch phải phát **action hợp lệ**. Đổi `map(...action)` thành `tap(...)` hay `map(() => undefined)` mà không đổi cấu hình có thể tạo invalid action hoặc lặp source action. Phân định ngay từ đầu: **Effect này tạo action kết quả** hay **Effect này không dispatch**?

## 6. Vòng lặp gián tiếp: Effect A và Effect B tự nuôi nhau

Giả sử Effect A nghe `Load Requested`, gọi GET rồi phát `Load Succeeded`. Effect B nghe `Load Succeeded` rồi phát `Load Requested` nhằm “bảo đảm dữ liệu luôn mới”:

```ts
// Đây là anti-pattern rút gọn: giả định api, actions$ đã có.
const effectA$ = actions$.pipe(
  ofType(CatalogPageActions.searchSubmitted),
  switchMap(action => api.search(action.query).pipe(
    map(items => CatalogApiActions.loadSucceeded({
      query: action.query,
      requestId: action.requestId,
      items,
    })),
  )),
);

const effectB$ = actions$.pipe(
  ofType(CatalogApiActions.loadSucceeded),
  map(action => CatalogPageActions.searchSubmitted({
    query: action.query,
    requestId: action.requestId,
  })),
);
```

```mermaid
flowchart LR
    A["searchSubmitted"] --> E1["Effect A: GET"]
    E1 --> B["loadSucceeded"]
    B --> E2["Effect B: yêu cầu tải lại"]
    E2 --> A
```

Mỗi Effect riêng có thể trông “hợp lý”, nhưng **hợp đồng tích hợp sai**. Điều quan trọng là quan sát đường phát action của **toàn bộ feature**, không chỉ đọc từng file Effect.

### Cắt vòng lặp tại đâu?

**Phương án tốt cho tìm kiếm:** chỉ `searchSubmitted`, `retryClicked` hoặc một sự kiện invalidation *được định nghĩa rõ* mới bắt đầu lượt GET. `loadSucceeded` chỉ ghi kết quả vào Store và có thể kích hoạt side effect **không dispatch** như toast/analytics. Không có cạnh mặc định `success → searchSubmitted`.

**Nếu thật sự phải refresh theo kết quả:** cần điều kiện dừng mang nghĩa nghiệp vụ, ví dụ trả về trạng thái `pending` và poll có deadline, hoặc server phát version mới. Hãy mô hình hóa thành một workflow có **số attempt, thời gian chờ, cancellation và sự kiện kết thúc** riêng, không dùng hai Effect cứ phát lại action của nhau.

### Tên action khác nhau không đủ

Đổi tên `Load Succeeded` thành `Data Loaded` hoặc `Refresh Requested` thành `Invalidate Cache` **không phá chu trình** nếu graph vẫn có đường `A → B → A`. Chỉ có thay đổi **quan hệ nhân quả, guard hoặc điều kiện dừng** mới giải quyết vấn đề.

## 7. Quy tắc thiết kế: trigger, outcome và notification không lẫn vai

Một workflow tải dữ liệu nên phân thành các loại action:

| Vai trò | Ví dụ | Reducer/Effect cần làm |
| --- | --- | --- |
| **Ý định người dùng** | `Search Submitted`, `Retry Clicked` | Reducer ghi loading/request ID; một Effect sở hữu HTTP. |
| **Ngừng/hủy** | `Reset Clicked`, `Session Ended` | Reducer bỏ dữ liệu/ID theo scope; Effect hủy in-flight. |
| **Kết quả thành công** | `Load Succeeded` | Reducer cập nhật dữ liệu; **không tự tạo load mới**. |
| **Kết quả thất bại** | `Load Failed` | Reducer ghi lỗi; UI cho phép retry theo chính sách; không phát vòng retry vô hạn. |
| **Thông báo không dispatch** | Toast, analytics | `tap(...)` với `dispatch:false`, không tạo action mới. |
| **Workflow tự động có ngân sách** | Poll Tick, Retry Scheduled | Có owner, số lượt/điều kiện dừng, hủy khi context rời đi. |

Một action có thể có nhiều consumer hợp lệ. Ví dụ `Load Succeeded` được reducer dùng để cập nhật Store, Effect logging ghi analytics (không dispatch), và component đọc selector để render. Nó **không cần** làm trigger tải lại.

### Một event có thể gây nhiều side effect mà không tạo loop

```text
loadSucceeded(r1)
  ├── Reducer: lưu kết quả
  ├── AnalyticsEffect (dispatch:false): ghi một sự kiện
  └── Component: selector thay đổi → hiển thị kết quả
```

Graph không có cạnh quay về `searchSubmitted`. Do đó có thể có **nhiều bên phản ứng với kết quả** mà không có vòng phản hồi hành động.

## 8. Bài toán xuyên suốt: tìm khóa học theo từ khóa

Để áp dụng các nguyên tắc trên, ta xây một feature tìm khóa học:

| ID | Tiêu đề | Nhóm |
| --- | --- | --- |
| C01 | Angular Signals | frontend |
| C02 | RxJS chuyên sâu | frontend |
| C03 | NestJS và API | backend |

**Các quy tắc có chủ đích:**

1. Khi mở màn hình, `status='idle'`, chưa tự gửi HTTP.
2. Người dùng nhập `angular` và bấm **Tìm** → phát `searchSubmitted({query:'angular', requestId:'r1'})`.
3. Reducer chuyển `status='loading'`, ghi `activeRequestId='r1'`.
4. Effect chỉ gửi **một GET** cho lượt `r1`, rồi phát **một** `loadSucceeded` hoặc `loadFailed`.
5. Action kết quả không được nghe bởi bất kỳ Effect nào phát lại `searchSubmitted`.
6. Trong lúc `r1` đang chờ, bấm Tìm lại cùng từ khóa là **no-op**: reducer không đổi state, Effect cũng không được hủy GET đang chạy.
7. Thay query khi GET cũ pending là một lượt mới với ID mới; `switchMap` hủy inner cũ và chỉ chấp nhận dữ liệu của lượt mới.
8. Nút **Thử lại** chỉ có tác dụng khi state đang `failed`; mỗi lần người dùng bấm tạo request ID mới, không có auto retry vô hạn.
9. Nút **Đặt lại** xóa query/items/lỗi/request ID, đồng thời gửi tín hiệu để Effect **hủy GET đang chờ** mà không phát một GET khác.
10. Một action success/lỗi không đúng `requestId` hoặc query hiện hành bị reducer bỏ qua.

Đây là **server-side search**. Khác với ví dụ lọc cục bộ, mỗi lần submit từ khóa mới được chấp nhận tạo một GET theo query; bản nháp chưa submit chỉ sống trong Reactive Form.

### Bảng state mong muốn

| Lượt | Action | State sau reducer | HTTP |
| --- | --- | --- | --- |
| S0 | Khởi tạo | idle, query='', items=[] | 0 GET |
| S1 | `searchSubmitted('angular',r1)` | loading, active r1 | GET #1 |
| S2 | Submit lặp cùng q khi loading, r2 | **Không đổi state** | **Không gửi GET #2, không hủy #1** |
| S3 | `loadSucceeded(r1)` | ready, items=[C01], active=null | GET #1 hoàn tất |
| S4 | `searchSubmitted('rxjs',r3)` | loading, active r3 | GET #3 theo ID, là **GET HTTP thứ 2** |
| S5 | `loadFailed(r3)` | failed, active=null | GET lỗi |
| S6 | `retryClicked(r4)` | loading, active r4 | GET HTTP mới |
| S7 | `resetClicked()` | idle, query='', items=[] | Hủy GET r4 nếu pending |

**Chú ý cách đếm:** request ID là nhãn cho ý định, **không phải** số thứ tự HTTP được gửi. Vì r2 bị từ chối ở S2, GET mang r3 có thể là request HTTP thứ hai. Test phải tách `requestId` và số lượt network.

## 9. Model: tách dữ liệu, trạng thái tải và ID lượt yêu cầu

```ts
// catalog.model.ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly group: 'frontend' | 'backend';
}

export type SearchStatus = 'idle' | 'loading' | 'ready' | 'failed';

export interface SearchState {
  readonly query: string;
  readonly items: readonly Course[];
  readonly status: SearchStatus;
  readonly error: string | null;
  readonly activeRequestId: string | null;
}

export const INITIAL_SEARCH_STATE: SearchState = {
  query: '',
  items: [],
  status: 'idle',
  error: null,
  activeRequestId: null,
};

export const SAMPLE_COURSES: readonly Course[] = [
  { id: 'C01', title: 'Angular Signals', group: 'frontend' },
  { id: 'C02', title: 'RxJS chuyên sâu', group: 'frontend' },
  { id: 'C03', title: 'NestJS và API', group: 'backend' },
];

export function normalizeQuery(query: string): string {
  return query.trim().slice(0, 80);
}
```

**Các bất biến:**

- `status==='loading'` tương đương có `activeRequestId!==null`.
- `status==='idle'/'ready'/'failed'` thì `activeRequestId===null`.
- `status==='ready'` nghĩa là GET của request ID hợp lệ đã thành công; `items=[]` trong ready là **kết quả rỗng thật**.
- `error` khác null chỉ khi failed; query được chuẩn hóa trước khi đưa vào API.
- Không có một WritableSignal `items` khác tự thay nội dung ngoài Store.

Mẫu này giữ `items` cũ trong state khi bắt đầu một lượt tải mới, nhưng template **chỉ render chúng khi ready** để không gắn dữ liệu search cũ dưới nhãn query mới. Nếu muốn *stale-while-revalidate*, hãy thêm một state/field thể hiện dữ liệu đó thuộc query nào và quyết định chính sách UX riêng.

## 10. Action: chỉ trigger và outcome được phép

```ts
// catalog.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type { Course } from './catalog.model';

export const CatalogPageActions = createActionGroup({
  source: 'Catalog Page',
  events: {
    'Search Submitted': props<{ query: string; requestId: string }>(),
    'Retry Clicked': props<{ requestId: string }>(),
    'Reset Clicked': emptyProps(),
  },
});

export const CatalogApiActions = createActionGroup({
  source: 'Catalog API',
  events: {
    'Load Succeeded': props<{
      requestId: string;
      query: string;
      items: readonly Course[];
    }>(),
    'Load Failed': props<{
      requestId: string;
      query: string;
      message: string;
    }>(),
  },
});
```

`requestId` được tạo ở **controller/component** trước khi dispatch; reducer không tự tạo ID ngẫu nhiên. Hai action kết quả đều **chứa ID và query của lượt gửi HTTP** để có thể bị kiểm tra khi đến Store.

**Không dùng chung action type** `Search Submitted` để mô tả cả “người dùng yêu cầu search” và “HTTP đã trả thành công”. Nếu một Effect chỉ có `ofType(Search Submitted)` mà cả hai giai đoạn đều phát action ấy, ta đã tạo cơ hội tự kích hoạt lặp.

## 11. Reducer bất biến: chặn ý định trùng và kết quả đến muộn

```ts
// catalog.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  INITIAL_SEARCH_STATE,
  normalizeQuery,
} from './catalog.model';
import type { SearchState } from './catalog.model';
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';

function acceptsResult(
  state: SearchState,
  requestId: string,
  query: string,
): boolean {
  return state.status === 'loading' &&
    state.activeRequestId === requestId &&
    state.query === query;
}

export const catalogReducer = createReducer(
  INITIAL_SEARCH_STATE,

  on(CatalogPageActions.searchSubmitted,
    (state, { query, requestId }): SearchState => {
      const normalized = normalizeQuery(query);
      // Query trống là intent Reset, không gửi HTTP.
      if (normalized === '') return state;

      // Một ý định trùng trong khi GET cùng query đang chạy:
      // trả cùng state, không thay active request.
      if (state.status === 'loading' && state.query === normalized) {
        return state;
      }

      return {
        ...state,
        query: normalized,
        status: 'loading',
        error: null,
        activeRequestId: requestId,
      };
    },
  ),

  on(CatalogPageActions.retryClicked,
    (state, { requestId }): SearchState => {
      // Chỉ người dùng thấy lỗi mới có thể nhấn Thử lại.
      if (state.status !== 'failed' || !state.query) return state;
      return {
        ...state,
        status: 'loading',
        error: null,
        activeRequestId: requestId,
      };
    },
  ),

  on(CatalogPageActions.resetClicked, (state): SearchState => {
    // Không dùng một action kết quả để kích hoạt reset rồi search.
    return state === INITIAL_SEARCH_STATE
      ? state
      : INITIAL_SEARCH_STATE;
  }),

  on(CatalogApiActions.loadSucceeded,
    (state, { requestId, query, items }): SearchState => {
      if (!acceptsResult(state, requestId, query)) return state;
      return {
        ...state,
        items: [...items],
        status: 'ready',
        error: null,
        activeRequestId: null,
      };
    },
  ),

  on(CatalogApiActions.loadFailed,
    (state, { requestId, query, message }): SearchState => {
      if (!acceptsResult(state, requestId, query)) return state;
      return {
        ...state,
        status: 'failed',
        error: message,
        activeRequestId: null,
      };
    },
  ),
);
```

### Vì sao no-op ở reducer chưa đủ?

Với `searchSubmitted('angular',r1)` đang chạy, người dùng bấm Tìm lại, component tạo `searchSubmitted('angular',r2)`:

1. Reducer thấy `status='loading'` và query tương đương nên **trả lại cùng state** chứa active r1.
2. **Nhưng action r2 vẫn tồn tại trên `Actions`!** Effects vẫn có thể nhận r2 và gọi GET lần nữa nếu chỉ viết `ofType(...).switchMap(...)`.
3. Nguy hiểm hơn: `switchMap` có thể **hủy GET r1** trước khi phát hiện r2 là một no-op; nếu r2 bị bỏ qua sau đó, state kẹt ở loading.

Vì vậy ranh giới Effect phải **lọc ý định không hợp lệ trước `switchMap`**, đồng thời bảo vệ trường hợp cùng request ID bị phát lại. Reducer và Effect có nhiệm vụ **khác nhau**: reducer giữ state nhất quán, Effect kiểm soát các tác vụ bất đồng bộ.

### Vì sao kiểm tra `query` trong action kết quả?

`requestId` cần duy nhất trong phạm vi owner, nhưng kiểm tra cả query giúp củng cố hợp đồng: một action thành công cho r1 mà gắn nhầm query khác sẽ không ghi kết quả vào state đang hiển thị. Với ứng dụng đa tenant hoặc đổi account, guard phải bao gồm **session/context generation** tương ứng, không chỉ request ID và query.

### Reset và active request

`resetClicked` xóa active ID, dữ liệu và lỗi. Nếu một action success của request cũ xuất hiện sau reset, `acceptsResult` trả false và reducer không nhận. Effect vẫn phải hủy HTTP để tránh lãng phí; guard reducer không tự dọn subscription.

## 12. Selector: một ViewModel để consumer nhận trạng thái hợp lệ

```ts
// catalog.selectors.ts
import { createFeature, createSelector } from '@ngrx/store';
import { catalogReducer } from './catalog.reducer';
import type { SearchState } from './catalog.model';

export const catalogFeature = createFeature({
  name: 'catalogSearch',
  reducer: catalogReducer,
});

export interface CatalogVm {
  readonly query: string;
  readonly items: SearchState['items'];
  readonly status: SearchState['status'];
  readonly error: string | null;
}

export const selectCatalogVm = createSelector(
  catalogFeature.selectQuery,
  catalogFeature.selectItems,
  catalogFeature.selectStatus,
  catalogFeature.selectError,
  (query, items, status, error): CatalogVm => ({
    query,
    items,
    status,
    error,
  }),
);
```

**`createSelector` không khởi động HTTP và không dispatch action.** Nó chỉ dẫn xuất dữ liệu từ Store; thường memoize theo input. Việc UI chuyển từ loading sang ready đến từ reducer xử lý action kết quả, **không** cần một Effect nghe selector rồi dispatch `searchSubmitted` để “đảm bảo dữ liệu”.

## 13. HTTP adapter và request ID owner

```ts
// catalog.api.ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Course } from './catalog.model';

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Course[]> {
    const params = new HttpParams().set('q', query);
    return this.http.get<readonly Course[]>('/api/courses', { params });
  }
}
```

```ts
// request-id.factory.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestIdFactory {
  private value = 0;

  next(): string {
    this.value++;
    return 'search-' + this.value;
  }
}
```

Hai khối mã trên tương ứng **hai tệp khác nhau**, đúng với đường dẫn import trong component. Counter là một owner **trong vòng đời ứng dụng hiện hành**, không phải bằng chứng bảo mật. Khi có SSR, đa tab, phiên đăng nhập hoặc nhiều producer, sử dụng chiến lược ID/namespace/context phù hợp, không giả định counter có tính duy nhất toàn hệ thống.

**`HttpClient` trả Observable lạnh.** Effect subscribe một inner sẽ gửi GET; unsubscribe inner khi query mới tới thường hủy request còn pending phía client. Server vẫn có thể đã nhận request cũ, nên tránh áp dụng logic latest-wins cho mutation không có idempotency.

Không nhét `HttpClient` vào reducer; không làm selector gọi API; không dispatch raw `HttpErrorResponse` chứa thông tin kỹ thuật vào state chỉ để hiển thị trực tiếp.

## 14. Effect đúng: lọc ý định trước khi thay inner

Đây là phần trung tâm. Ta xây một helper thuần nhận **cặp (action, state sau reducer)**; wrapper NgRx dùng `concatLatestFrom` để lấy state hiện hành.

### 14.1. Tạo kiểu cho trigger hợp lệ

```ts
// catalog.effects.ts
import { inject } from '@angular/core';
import type { Action } from '@ngrx/store';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  EMPTY,
  Observable,
  catchError,
  defer,
  distinctUntilChanged,
  filter,
  map,
  of,
  switchMap,
} from 'rxjs';
import type { Course, SearchState } from './catalog.model';
import { CatalogApi } from './catalog.api';
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';
import { catalogFeature } from './catalog.selectors';

export type SearchTrigger =
  | ReturnType<typeof CatalogPageActions.searchSubmitted>
  | ReturnType<typeof CatalogPageActions.retryClicked>
  | ReturnType<typeof CatalogPageActions.resetClicked>;

export type TriggerAndState = readonly [SearchTrigger, SearchState];

function accepted(
  action: SearchTrigger,
  state: SearchState,
): boolean {
  if (action.type === CatalogPageActions.resetClicked.type) {
    return true; // Reset luôn được phép hủy inner đang chạy.
  }

  // Action search/retry cần đúng request ID đã được reducer chấp nhận.
  if (!('requestId' in action)) return false;
  return action.requestId === state.activeRequestId &&
    state.status === 'loading' &&
    state.query !== '';
}

function sameAcceptedRequest(
  previous: TriggerAndState,
  current: TriggerAndState,
): boolean {
  const prevReset =
    previous[0].type === CatalogPageActions.resetClicked.type;
  const currReset =
    current[0].type === CatalogPageActions.resetClicked.type;

  if (prevReset || currReset) return prevReset && currReset;

  // Một action r1 bị dispatch lại với cùng ID sẽ không resubscribe GET r1.
  return previous[1].activeRequestId === current[1].activeRequestId;
}

export function buildCatalogLoadEffect(
  input$: Observable<TriggerAndState>,
  search: (query: string) => Observable<readonly Course[]>,
): Observable<Action> {
  return input$.pipe(
    // Quan trọng: lọc TRƯỚC switchMap, không hủy GET đang chạy vì no-op.
    filter(([action, state]) => accepted(action, state)),
    distinctUntilChanged(sameAcceptedRequest),
    switchMap(([action, state]) => {
      if (action.type === CatalogPageActions.resetClicked.type) {
        return EMPTY; // Hủy GET cũ, không mở request mới.
      }

      const requestId = state.activeRequestId!;
      const query = state.query;

      return defer(() => search(query)).pipe(
        map(items => CatalogApiActions.loadSucceeded({
          requestId,
          query,
          items,
        })),
        catchError(() => of(CatalogApiActions.loadFailed({
          requestId,
          query,
          message: 'Không thể tải danh mục. Hãy thử lại.',
        }))),
      );
    }),
  );
}
```

**Bốn hàng rào tránh lặp/thừa:**

1. `ofType` ở wrapper chỉ cho trigger của người dùng đi vào, **không có `loadSucceeded`/`loadFailed`**.
2. `accepted(...)` bỏ action có `requestId` không trùng state được reducer chấp nhận hoặc đang không loading.
3. `distinctUntilChanged(sameAcceptedRequest)` bỏ trigger phát lại **cùng request ID** trước khi đến `switchMap`. Các reset lặp liền kề cũng chỉ hủy một lần.
4. `switchMap` thay GET chỉ khi có **một trigger được chấp nhận mới**; reset chuyển inner về `EMPTY` và dừng.

**Quan trọng:** `distinctUntilChanged` ở đây chỉ so request ID sau khi đã kiểm tra state, không coi query giống nhau là lý do bỏ qua **một lần tìm lại hợp lệ** khi request trước đã hoàn tất. User submit cùng query ở trạng thái ready sẽ tạo request ID mới và được gửi GET mới; trong lúc loading thì reducer bỏ qua submit cùng query.

### 14.2. Kết nối với NgRx Store và Effects

```ts
export const loadCatalog = createEffect(
  (
    actions$ = inject(Actions),
    store = inject(Store),
    api = inject(CatalogApi),
  ) => {
    const input$ = actions$.pipe(
      ofType(
        CatalogPageActions.searchSubmitted,
        CatalogPageActions.retryClicked,
        CatalogPageActions.resetClicked,
      ),
      // Lấy state SAU khi reducer đã xử lý action.
      concatLatestFrom(() =>
        store.select(catalogFeature.selectCatalogSearchState),
      ),
    );

    return buildCatalogLoadEffect(
      input$,
      query => api.search(query),
    );
  },
  { functional: true },
);
```

`createFeature({name:'catalogSearch',...})` tạo selector `selectCatalogSearchState` theo tên feature. `concatLatestFrom` phù hợp khi cần đọc Store **tại thời điểm action**; nó không tự dispatch hay thay đổi state. Vì reducer đã nhận action trước Effects, với `searchSubmitted(r1)`, selector có `activeRequestId=r1` nếu action được chấp nhận.

### 14.3. Cẩn trọng với action bị reducer bỏ qua

Đây là điểm dễ sai của một thiết kế “lọc sau”:

```text
Đang chạy r1, status=loading, query=angular
User bấm Tìm lại -> dispatch searchSubmitted(angular,r2)
Reducer: no-op -> activeRequestId vẫn r1

Nếu action r2 đi tới switchMap trước khi kiểm tra:
  switchMap hủy GET r1,
  sau đó mới phát hiện r2 không hợp lệ -> EMPTY
  Store vẫn loading r1 nhưng không còn request nào hoàn tất!
```

Mẫu của bài đưa `filter(accepted)` **trước `switchMap`**, nên r2 không tới bước hủy inner. Không chỉ tránh lặp, nó còn bảo vệ state khỏi kẹt loading.

### 14.4. Giới hạn về duplicate ID

ID phải được sinh **một lần trên một intent hợp lệ**, không dùng ID của lượt trước để tạo lại một request. `sameAcceptedRequest` bảo vệ trường hợp action cùng ID bị phát lại liền kề, nhưng không phải biện pháp chống mọi trường hợp replay qua nhiều session hay nhiều producer. Khi có account/workspace switch, thêm **context generation** vào cả action, state và guard giống mô hình session của ứng dụng.

### 14.5. Không auto retry bằng action `Load Failed → Retry Clicked`

Mẫu cố ý **không** có một Effect nghe `loadFailed` rồi phát `retryClicked`. Lỗi HTTP được chuyển thành action kết quả `loadFailed`, reducer ghi `failed`. Nút Thử lại do **người dùng** quyết định tạo intent mới. Nếu cần tự retry lỗi tạm thời, thực hiện một policy hữu hạn **trong cùng inner GET** (xem phần 19), không tạo vòng action dễ bị bỏ quên ngân sách.

## 15. Đăng ký Store, feature và functional Effect

Một ứng dụng Angular standalone có thể đăng ký root Store và feature một lần:

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideState, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { catalogFeature } from './catalog.selectors';
import { loadCatalog } from './catalog.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(catalogFeature),
    provideEffects({ loadCatalog }),
  ],
};
```

**Không đăng ký toàn bộ exports của một module Effect một cách vô ý.** File `catalog.effects.ts` còn chứa hàm helper `buildCatalogLoadEffect` và các kiểu dùng trong test; chỉ `loadCatalog` là functional Effect cần đăng ký. Đăng ký đúng một lần để tránh một action bị hai instance Effect xử lý thành hai GET.

Nếu feature được cung cấp ở lazy route, xác định thời điểm route được kích hoạt và vòng đời providers. Nếu một action dispatch trước khi Effect được đăng ký, đừng giả định NgRx tự replay toàn bộ lịch sử action cũ. Có thể cần action khởi tạo riêng từ state/session hiện hành, với guard tránh tải trùng.

## 16. Component Angular: user intent → dispatch, không gọi API trực tiếp

Component sử dụng **Reactive Forms** cho bản nháp, đọc VM từ `store.selectSignal` và phát action từ các handler. Nó không subscribe trực tiếp HTTP hay phát lại action success.

```ts
// catalog-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Store } from '@ngrx/store';
import { CatalogPageActions } from './catalog.actions';
import { catalogFeature, selectCatalogVm } from './catalog.selectors';
import { RequestIdFactory } from './request-id.factory';
import { normalizeQuery } from './catalog.model';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Tìm khóa học</h1>
    <form (submit)="submit($event)">
      <label for="query">Từ khóa</label>
      <input id="query" type="search" [formControl]="queryDraft" />
      <button type="submit" id="search">Tìm</button>
      <button type="button" id="reset" (click)="reset()">Đặt lại</button>
    </form>

    @if (vm(); as view) {
      @switch (view.status) {
        @case ('idle') {
          <p>Nhập từ khóa rồi nhấn Tìm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ view.query }}"...</p>
        }
        @case ('ready') {
          @if (view.items.length === 0) {
            <p>Không có khóa học phù hợp.</p>
          } @else {
            <ul>
              @for (course of view.items; track course.id) {
                <li>{{ course.title }}</li>
              }
            </ul>
          }
        }
        @case ('failed') {
          <p role="alert">{{ view.error }}</p>
          <button type="button" id="retry" (click)="retry()">
            Thử lại
          </button>
        }
      }
    }
  `,
})
export class CatalogPageComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIdFactory);

  readonly vm = this.store.selectSignal(selectCatalogVm);
  readonly queryDraft = new FormControl('', { nonNullable: true });

  constructor() {
    // Store là nguồn sự thật của query đã áp dụng; input là bản nháp.
    // Khi reset hoặc một nơi khác đổi query, không tạo form event giả.
    this.store.select(catalogFeature.selectQuery).pipe(
      takeUntilDestroyed(),
    ).subscribe(query => {
      if (this.queryDraft.value !== query) {
        this.queryDraft.setValue(query, { emitEvent: false });
      }
    });
  }

  submit(event: Event): void {
    event.preventDefault();
    const query = normalizeQuery(this.queryDraft.value);
    if (query === '') {
      this.reset();
      return;
    }
    this.queryDraft.setValue(query, { emitEvent: false });
    this.store.dispatch(CatalogPageActions.searchSubmitted({
      query,
      requestId: this.ids.next(),
    }));
  }

  retry(): void {
    if (this.vm().status !== 'failed') return;
    this.store.dispatch(CatalogPageActions.retryClicked({
      requestId: this.ids.next(),
    }));
  }

  reset(): void {
    // Cả khi reducer đã idle, draft có thể chứa text chưa submit.
    this.queryDraft.setValue('', { emitEvent: false });
    this.store.dispatch(CatalogPageActions.resetClicked());
  }
}
```

### Vì sao không `valueChanges.subscribe(() => dispatch(searchSubmitted))`?

Trong ví dụ, query là **dữ liệu đã submit**, không phải ký tự đang gõ. Nếu lắng nghe `valueChanges` rồi tự dispatch mỗi phím, nhiều request có thể được khởi động khi input đổi, kể cả khi người dùng chưa xác nhận. Đó là một **chính sách UX khác**; nếu cần live-search, phải có debounce, hủy request cũ, kiểm soát query tương đương và không gây navigation loop. Không lén biến search submit thành search-as-you-type.

### Vì sao form cần `emitEvent:false` khi đồng bộ?

Nếu code đồng bộ query từ Store về FormControl làm phát `valueChanges` và ở nơi khác lại biến mọi form event thành `searchSubmitted`, một action success hoặc reset có thể vô tình tạo một lượt tìm kiếm mới. `emitEvent:false` bảo vệ chiều **Store → Form** không bị hiểu thành user input. Nhưng nguyên tắc gốc vẫn là **Store không tự trigger HTTP bằng state change**, chỉ trigger đã được xác định.

### Khi user bấm nút nhiều lần

Mỗi click có thể sinh một request ID mới. Reducer no-op với query trùng trong lúc loading, Effect **phải bỏ qua ID không được reducer chấp nhận**. Không dùng `switchMap` “để tự giải quyết duplicate”: `switchMap` theo mặc định **hủy** inner cũ nếu nhận action mới, ngay cả khi action đó không hợp lệ. Đây là lý do vừa có guard ở reducer, vừa có guard trước switchMap.

## 17. Phân tích từng frame của vòng đời tìm kiếm

```mermaid
sequenceDiagram
    participant UI as Component
    participant S as Store/Reducer
    participant E as Effect
    participant H as HttpClient
    UI->>S: searchSubmitted(angular,r1)
    S-->>S: loading, active=r1
    S->>E: action r1
    E->>E: accepted(r1) = true
    E->>H: GET angular
    UI->>S: searchSubmitted(angular,r2)
    S-->>S: no-op, active vẫn r1
    S->>E: action r2
    E->>E: accepted(r2) = false, không đụng GET r1
    H-->>E: kết quả angular
    E->>S: loadSucceeded(r1)
    S-->>S: ready, active=null
    Note over E,S: loadSucceeded không nằm trong ofType của Effect tải
```

### Trường hợp query mới thắng

```text
T0  searchSubmitted(angular,r1)
    reducer: loading(r1)
    Effect: GET /api/courses?q=angular

T1  searchSubmitted(rxjs,r2)
    reducer: loading(r2)
    Effect: switchMap unsubscribe GET angular
            GET /api/courses?q=rxjs

T2  Nếu một producer cũ dispatch loadSucceeded(r1,angular,...)
    reducer: r1 !== active r2 -> bỏ qua

T3  GET rxjs thành công
    Effect dispatch loadSucceeded(r2,rxjs,[C02])
    reducer: ready, items=[C02], active=null
```

**Cần cả hai lớp:** `switchMap` xử lý vòng đời subscriber GET do Effect này sở hữu; reducer `acceptsResult` từ chối action lỗi thời của producer khác hoặc race không đi qua subscription ấy. Không được diễn giải việc unsubscribe là server đã rollback.

### Trường hợp reset trong lúc GET pending

```text
T0  GET r1 đang chạy, state.loading(r1)
T1  resetClicked()
    reducer: idle, query='', items=[], active=null
    Effect: nhận reset, switchMap -> EMPTY, unsubscribe GET r1
T2  loadSucceeded(r1) từ nguồn ngoài xuất hiện
    reducer: không loading, active=null -> bỏ qua
```

Nếu chỉ reset reducer mà Effect không lắng nghe `resetClicked`, GET r1 có thể chạy đến cuối và lãng phí tài nguyên. Guard vẫn chặn state sai, nhưng cancellation không được đảm bảo. Nếu Effect lắng nghe reset rồi **dispatch thêm `resetClicked`**, nó tự tạo vòng lặp; reset chỉ nên chuyển inner sang `EMPTY`.

## 18. Tách workflow reload/invalidation khỏi success

Nhiều lỗi feedback xuất hiện vì một feature muốn “đảm bảo các phần liên quan luôn đồng bộ”:

```text
CourseUpdated -> refreshCourseList
CourseListLoaded -> refreshCourseSummary
CourseSummaryLoaded -> refreshCourseList
```

Nếu danh sách và summary cùng làm mới nhau sau thành công, có chu trình. Hai hướng an toàn hơn:

**Hướng 1 — một invalidation owner:** `CourseUpdated` tạo **một** action `Catalog Invalidated`. Một coordinator quyết định những resource nào cần reload. Kết quả `Loaded` **không tự phát thêm invalidation**.

```mermaid
flowchart LR
    U["Course Updated"] --> I["Catalog Invalidated"]
    I --> L["Load List"]
    I --> M["Load Summary"]
    L --> S["List Succeeded"]
    M --> T["Summary Succeeded"]
    S --> V["Selectors / UI"]
    T --> V
```

**Hướng 2 — dẫn xuất, không GET thêm:** nếu summary chỉ là tổng số/nhóm dữ liệu **đã nằm trong Store**, viết selector `createSelector(selectCourses,...)` hoặc `computed` thay vì Effect gọi thêm endpoint rồi phát action mới. Điều này loại cả edge phản hồi lẫn request thừa.

### Không được tạo vòng lặp chỉ để đồng bộ một field

```ts
// Sai ý tưởng: effects nối nhau chỉ để cập nhật derived state.
// listSucceeded -> updateCount -> listSucceeded -> updateCount -> ...

// Đúng nếu count dẫn xuất từ danh sách có sẵn:
export const selectCourseCount = createSelector(
  catalogFeature.selectItems,
  items => items.length,
);
```

Đoạn selector giả định đã import `createSelector` và `catalogFeature` trong module chứa selector. Khi count cần tổng số từ server vì dữ liệu phân trang, hãy lưu một `total` từ **cùng response** hoặc request độc lập có owner, không tạo một vòng Effect để đoán count.

## 19. Retry hữu hạn là một chuỗi bên trong request, không phải action phản hồi

Khi backend báo 503, có thể cần retry tự động. **Không** giải quyết bằng hai Effect:

```text
Load Failed -> Effect retry dispatch Load Requested
Load Requested -> Effect GET -> Load Failed -> ...
```

Tốt hơn, áp dụng retry **giới hạn** trong Observable GET, giữ nguyên request ID và sau khi hết ngân sách mới phát một action failure:

```ts
// Ví dụ biến thể INNER của buildCatalogLoadEffect.
import { HttpErrorResponse } from '@angular/common/http';
import { retry, throwError, timer } from 'rxjs';

function isTransient(error: unknown): boolean {
  return error instanceof HttpErrorResponse &&
    [0, 408, 429, 500, 502, 503, 504].includes(error.status);
}

const request$ = defer(() => search(query)).pipe(
  retry({
    count: 2, // Hai retry sau lần đầu: tối đa 3 GET attempts.
    delay: (error, attempt) =>
      isTransient(error)
        ? timer(Math.min(250 * 2 ** (attempt - 1), 2_000))
        : throwError(() => error),
  }),
  map(items => CatalogApiActions.loadSucceeded({
    requestId, query, items,
  })),
  catchError(() => of(CatalogApiActions.loadFailed({
    requestId, query, message: 'Không thể tải danh mục.',
  }))),
);
```

**Giới hạn quan trọng:**

- Đây là **biến thể minh họa trong scope có `search`, `query` và `requestId`**, không phải một module tự chạy. Trong code đầy đủ ở phần 14 không bật auto retry để đơn giản hóa đếm request.
- Mỗi GET ở đây cần là thao tác đọc có thể replay; không áp dụng tự động cho POST tạo đơn hàng hoặc thanh toán.
- Lỗi 401/403 thường đòi xử lý xác thực/quyền riêng, **không** nên auto retry với cùng credential.
- Với 429, `Retry-After` hoặc chính sách rate-limit từ server phải được tôn trọng; công thức 250/500 ms ở trên **chưa** xử lý header này. Trong sản phẩm thật, nếu server yêu cầu đợi lâu hơn ngân sách, hãy dừng retry thay vì gửi sớm.
- `retry({count:2})` cho tối đa **ba subscription tới nguồn GET**. Một user click manual retry sau thất bại tạo **lượt mới**, có thể tạo tối đa ba attempts nữa; UX cần giới hạn spam và chính sách tổng thời gian.
- Khi `switchMap` unsubscribe inner do query mới hoặc reset, timer backoff bên trong cũng được dọn theo subscription; không được để timer tự tạo GET cũ về sau.

Một workflow với retry cần thêm **timeout từng attempt và ngân sách tổng** khi UX yêu cầu. Timeout trên từng GET không tự giới hạn tổng thời gian vì backoff và các attempt cộng lại. Đừng dựa vào giới hạn “3 attempts” để suy ra một deadline thời gian chính xác.

### Vì sao không dispatch `Load Failed` cho mỗi attempt?

Trong policy này, `loadFailed` là **kết quả cuối cùng của một lượt người dùng**, sau khi retry tự động đã hết. Nếu cần hiển thị “đang thử lại lần 2”, mô hình hóa `retrying(attempt,delay)` như một state/status có ý nghĩa và vẫn giới hạn workflow, thay vì sử dụng action failure như trigger vô hạn.

## 20. Chọn toán tử flattening không giải quyết được vòng graph sai

| Toán tử | Khi action mới tới trong lúc inner đang chạy | Phù hợp | Không tự sửa được |
| --- | --- | --- | --- |
| `switchMap` | Unsubscribe inner cũ, bắt đầu inner mới. | Tìm kiếm GET mới nhất thắng. | Feedback `success → request` sẽ tiếp tục GET nối nhau. |
| `exhaustMap` | Bỏ qua action mới khi inner còn hoạt động. | Chặn double click submit đang chạy. | Sau khi inner hoàn tất, success tạo request mới vẫn chạy tiếp. |
| `concatMap` | Xếp hàng action mới, xử lý tuần tự. | Workflow ghi có thứ tự. | Loop sẽ tạo hàng đợi không ngừng tăng. |
| `mergeMap` | Chạy nhiều inner đồng thời. | Request độc lập cho nhiều ID. | Loop có thể tăng tải mạnh nhất nếu không giới hạn concurrency. |

Một nguyên tắc dễ nhớ: **toán tử điều phối những request đã được yêu cầu; nó không quyết định action nào nên được quyền yêu cầu request**. Quy tắc action graph và điều kiện ngừng phải có trước khi chọn toán tử.

### `exhaustMap` không thay thế kiểm tra reducer

Nếu hai request action trùng tới khi GET đang chạy, `exhaustMap` có thể bỏ action thứ hai; nhưng reducer vẫn có thể đã chuyển `activeRequestId` sang ID mới trước khi Effect bỏ action, khiến response ID cũ bị reducer từ chối và state kẹt ở loading. Khi dùng `exhaustMap`, reducer cũng cần **policy bỏ qua action khi loading**. Không thay `switchMap` bằng `exhaustMap` chỉ để giảm GET mà bỏ qua mối quan hệ với state.

### `concatMap` cũng không đủ cho giao dịch server

`concatMap` giữ thứ tự subscription tại client, không đảm bảo server xử lý mutation đúng một lần khi response mất hoặc user retry. Với thao tác có side effect, dùng idempotency key và hợp đồng xác nhận từ backend, không trông chờ duy nhất vào toán tử RxJS.

## 21. Quan sát Store và Router: tránh tạo vòng feedback ngoài Effects

Vòng phản hồi không nhất thiết nằm giữa hai `createEffect`. Nó có thể đi qua subscription do component/service tự tạo:

```ts
// Sai ý tưởng: nghe query trong Store rồi luôn dispatch tìm kiếm.
store.select(catalogFeature.selectQuery).subscribe(query => {
  store.dispatch(CatalogPageActions.searchSubmitted({
    query,
    requestId: ids.next(),
  }));
});
```

Query có thể đổi do chính action `searchSubmitted`. Nếu subscriber lại phát một `searchSubmitted` mới, ta đang tạo feedback qua **Store selector**. No-op reducer/Effect guard có thể giới hạn một phần nhưng code vẫn tạo action không có ý nghĩa và khó kiểm soát.

**Thiết kế đúng:** input form chỉ phát `searchSubmitted` từ một event người dùng/intent đã xác nhận; query trong Store là **read model** để render, không phải lệnh “cứ khi query đổi là tìm lại” trừ khi policy app đặc biệt đòi hỏi.

### Router là trường hợp thường gặp

```text
Router queryParamMap
    -> dispatch(filtersChanged)
       -> Effect navigate từ Store
          -> Router queryParamMap ...
```

Nếu URL là nguồn sự thật của bộ lọc, chiều **URL → Store** nên chỉ cập nhật state dẫn xuất, còn chiều **UI intent → Router** phải có guard so semantic trước khi điều hướng. Không tạo một Effect vừa lắng nghe route update vừa ghi ngược cùng URL vô điều kiện. Khi cần canonicalize URL, đó là một tác vụ riêng có so sánh `UrlTree` và `replaceUrl`.

### Đừng dùng `tap(() => store.dispatch(...))` bên trong dispatching Effect

Một Effect kiểu:

```ts
// Sai: dispatch thủ công + Effect mặc định vẫn dispatch source action.
createEffect(() => actions$.pipe(
  ofType(CatalogApiActions.loadSucceeded),
  tap(() => store.dispatch(CatalogPageActions.searchSubmitted({
    query: 'angular',
    requestId: ids.next(),
  }))),
));
```

có **hai đường phát action**: gọi `store.dispatch` trong `tap` và NgRx tự dispatch emission của Observable. Ngoài việc dễ loop, nó làm ownership khó test. Nếu cần tạo action từ một Effect, **dùng `map/mergeMap` trả action đúng**; nếu chỉ thực hiện side effect không dispatch, dùng `dispatch:false`. Không trộn hai cách không có lý do rõ ràng.

## 22. Error handling: Effect phải còn sống sau một request lỗi

Một Effect sai khác thường gặp:

```ts
// Sai: catchError nằm ngoài switchMap, có thể làm kết thúc cả action stream.
actions$.pipe(
  ofType(CatalogPageActions.searchSubmitted),
  switchMap(action => api.search(action.query).pipe(
    map(items => CatalogApiActions.loadSucceeded({
      query: action.query,
      requestId: action.requestId,
      items,
    })),
  )),
  catchError(() => of(CatalogApiActions.loadFailed({
    query: 'unknown',
    requestId: 'unknown',
    message: 'Tải lỗi',
  }))),
);
```

Khi API lỗi, catch ở tầng ngoài có thể chuyển error thành một Observable ngắn rồi **complete toàn Effect**. Action mới tới sau đó không được xử lý, dù UI đang cho người dùng bấm “Thử lại”.

Mẫu phần 14 đặt `catchError` **trong inner `defer(() => search(query)).pipe(...)`**. Một lỗi HTTP tạo `loadFailed` cho lượt hiện hành, nhưng stream Actions bên ngoài vẫn hoạt động. Điều đó khác với việc **tự động retry**: giữ Effect còn sống không có nghĩa tự phát lại request; chỉ một trigger hợp lệ tiếp theo mới mở GET mới.

### Error của side-effect không dispatch

Một Effect analytics/toast với `dispatch:false` vẫn có thể ném lỗi từ SDK; cần policy xử lý riêng, không để lỗi bất ngờ phá pipeline hành động. Ví dụ analytics có thể trả Observable có `catchError(() => EMPTY)` trong inner thay vì tự dispatch action load nào đó. Không phát `searchSubmitted` chỉ vì logging bị lỗi; telemetry là workflow khác với tìm kiếm.

### Không dùng `catchError(() => of(CatalogPageActions.searchSubmitted(...)))`

Nếu mỗi lần lỗi đều biến thành **trigger tìm kiếm mới**, tạo vòng retry không có ngân sách. Nếu muốn một action `Retry Scheduled` có nghĩa, hãy đưa `attempt`, deadline, trạng thái hủy, và giới hạn số lần vào workflow thay vì để catch tự sinh trigger mãi.

## 23. Kiểm thử reducer: đúng loại action nào được chấp nhận?

Trước khi kiểm tra HTTP, hãy kiểm tra **trạng thái**. Reducer là hàm thuần, nên không cần `TestBed`:

```ts
// catalog.reducer.spec.ts
import { INITIAL_SEARCH_STATE, SAMPLE_COURSES } from './catalog.model';
import { catalogReducer } from './catalog.reducer';
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';

describe('catalogReducer', () => {
  it('từ idle sang loading với request ID của lần submit', () => {
    const state = catalogReducer(
      INITIAL_SEARCH_STATE,
      CatalogPageActions.searchSubmitted({
        query: '  angular ',
        requestId: 'r1',
      }),
    );

    expect(state.status).toBe('loading');
    expect(state.query).toBe('angular');
    expect(state.activeRequestId).toBe('r1');
    expect(state.items).toEqual([]);
  });

  it('submit trùng khi loading là no-op, không thay request ID', () => {
    const loading = catalogReducer(
      INITIAL_SEARCH_STATE,
      CatalogPageActions.searchSubmitted({
        query: 'angular',
        requestId: 'r1',
      }),
    );
    const repeated = catalogReducer(
      loading,
      CatalogPageActions.searchSubmitted({
        query: ' angular ',
        requestId: 'r2',
      }),
    );

    expect(repeated).toBe(loading);
    expect(repeated.activeRequestId).toBe('r1');
  });

  it('thay query lúc loading nhận request ID mới', () => {
    const loading = catalogReducer(
      INITIAL_SEARCH_STATE,
      CatalogPageActions.searchSubmitted({
        query: 'angular', requestId: 'r1',
      }),
    );
    const next = catalogReducer(
      loading,
      CatalogPageActions.searchSubmitted({
        query: 'rxjs', requestId: 'r3',
      }),
    );

    expect(next.query).toBe('rxjs');
    expect(next.activeRequestId).toBe('r3');
    expect(next.status).toBe('loading');
  });

  it('chỉ success đúng request và query mới được áp dụng', () => {
    let state = catalogReducer(
      INITIAL_SEARCH_STATE,
      CatalogPageActions.searchSubmitted({
        query: 'rxjs', requestId: 'r3',
      }),
    );

    const stale = catalogReducer(state,
      CatalogApiActions.loadSucceeded({
        query: 'angular', requestId: 'r1',
        items: SAMPLE_COURSES,
      }),
    );
    expect(stale).toBe(state);

    const wrongQuery = catalogReducer(state,
      CatalogApiActions.loadSucceeded({
        query: 'angular', requestId: 'r3',
        items: SAMPLE_COURSES,
      }),
    );
    expect(wrongQuery).toBe(state);

    state = catalogReducer(state, CatalogApiActions.loadSucceeded({
      query: 'rxjs',
      requestId: 'r3',
      items: [SAMPLE_COURSES[1]],
    }));
    expect(state.status).toBe('ready');
    expect(state.items.map(course => course.id)).toEqual(['C02']);
    expect(state.activeRequestId).toBeNull();
  });

  it('retry chỉ được nhận ở trạng thái failed', () => {
    const loading = catalogReducer(
      INITIAL_SEARCH_STATE,
      CatalogPageActions.searchSubmitted({
        query: 'angular', requestId: 'r1',
      }),
    );

    expect(catalogReducer(loading,
      CatalogPageActions.retryClicked({ requestId: 'r2' }),
    )).toBe(loading);

    const failed = catalogReducer(loading,
      CatalogApiActions.loadFailed({
        query: 'angular',
        requestId: 'r1',
        message: 'Không thể tải danh mục.',
      }),
    );
    expect(failed.status).toBe('failed');

    const retry = catalogReducer(failed,
      CatalogPageActions.retryClicked({ requestId: 'r3' }),
    );
    expect(retry.status).toBe('loading');
    expect(retry.activeRequestId).toBe('r3');
    expect(retry.error).toBeNull();
  });

  it('reset hủy kết quả cũ ở ranh giới reducer', () => {
    const loading = catalogReducer(
      INITIAL_SEARCH_STATE,
      CatalogPageActions.searchSubmitted({
        query: 'rxjs', requestId: 'r1',
      }),
    );
    const reset = catalogReducer(
      loading, CatalogPageActions.resetClicked(),
    );
    expect(reset).toEqual(INITIAL_SEARCH_STATE);

    const afterStale = catalogReducer(reset,
      CatalogApiActions.loadSucceeded({
        query: 'rxjs', requestId: 'r1',
        items: SAMPLE_COURSES,
      }),
    );
    expect(afterStale).toBe(reset);
  });
});
```

**Reducer test chứng minh state**, chưa chứng minh Effect **không gửi GET** cho action r2 bị no-op. Vì action vẫn tồn tại trên `Actions`, kiểm thử Effect phải kiểm tra cả subscription và số lần gọi adapter.

## 24. TestScheduler: khử trigger trùng trước `switchMap`

Helper `buildCatalogLoadEffect` nhận cặp action/state đã được reducer xử lý, nên test có thể phát cả hai theo thời gian ảo mà không cần dựng Store:

### Case A: action r2 bị từ chối không hủy GET r1

```ts
// catalog.effects.spec.ts
import { TestScheduler } from 'rxjs/testing';
import {
  INITIAL_SEARCH_STATE,
  SAMPLE_COURSES,
} from './catalog.model';
import type { SearchState } from './catalog.model';
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';
import { buildCatalogLoadEffect } from './catalog.effects';
import type { TriggerAndState } from './catalog.effects';

describe('buildCatalogLoadEffect', () => {
  it('bỏ submit trùng, không hủy GET đang chạy, chỉ phát một success', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
    let calls = 0;

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions,
    }) => {
      const active: SearchState = {
        ...INITIAL_SEARCH_STATE,
        query: 'angular',
        status: 'loading',
        activeRequestId: 'r1',
      };
      const actions$ = hot('-a---d---|', {
        a: [
          CatalogPageActions.searchSubmitted({
            query: 'angular', requestId: 'r1',
          }), active,
        ] as TriggerAndState,
        d: [
          CatalogPageActions.searchSubmitted({
            query: 'angular', requestId: 'r2',
          }), active, // Reducer đã bỏ r2, active vẫn r1.
        ] as TriggerAndState,
      });

      const request$ = cold('------x|', {
        x: [SAMPLE_COURSES[0]],
      });
      const result$ = buildCatalogLoadEffect(actions$, () => {
        calls++;
        return request$;
      });

      expectObservable(result$).toBe('-------s-|', {
        s: CatalogApiActions.loadSucceeded({
          query: 'angular',
          requestId: 'r1',
          items: [SAMPLE_COURSES[0]],
        }),
      });
      expectSubscriptions(request$.subscriptions).toBe('-^------!');

    });
    // Assert sau khi TestScheduler đã flush tất cả emission.
    expect(calls).toBe(1);
  });
});
```

**Mốc thời gian ảo:** r1 ở frame 1 → GET bắt đầu; r2 ở frame 5 → `accepted(r2)` false nên **không tới switchMap**; GET r1 phát success frame 7 và complete frame 8; nguồn action complete frame 9. Nếu filter đặt **sau `switchMap`**, test sẽ quan sát request cũ bị cancel hoặc thiếu success.

**Lưu ý về clock test:** lưu biến `calls` ở ngoài `scheduler.run(...)` rồi assert **sau khi `run` trả về**, vì lúc ấy virtual scheduler đã flush. Tránh assert ngay trong callback trước khi scheduler flush, vì lúc ấy Observable chưa chạy.

### Case B: replay đúng cùng ID không tạo subscription thứ hai

```ts
it('lặp cùng request ID cũng không resubscribe', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  let calls = 0;

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const state: SearchState = {
      ...INITIAL_SEARCH_STATE,
      query: 'rxjs', status: 'loading', activeRequestId: 'r5',
    };
    const samePair: TriggerAndState = [
      CatalogPageActions.searchSubmitted({
        query: 'rxjs', requestId: 'r5',
      }), state,
    ];
    const inputs$ = hot('-a---a---|', { a: samePair });
    const request$ = cold('------x|', {
      x: [SAMPLE_COURSES[1]],
    });
    const result$ = buildCatalogLoadEffect(inputs$, () => {
      calls++;
      return request$;
    });

    expectObservable(result$).toBe('-------s-|', {
      s: CatalogApiActions.loadSucceeded({
        query: 'rxjs', requestId: 'r5',
        items: [SAMPLE_COURSES[1]],
      }),
    });
    expectSubscriptions(request$.subscriptions).toBe('-^------!');
  });

  expect(calls).toBe(1);
});
```

Ở đây `requestId` r5 bị phát lại đúng hai lần. `accepted` cho cả hai, nhưng `distinctUntilChanged(sameAcceptedRequest)` bỏ lần thứ hai **trước khi switchMap**. Vì thế GET đầu không bị hủy và không tạo GET mới.

## 25. TestScheduler: query mới thắng, reset hủy GET cũ

### Case C: r1 đang chờ, r3 được chấp nhận, rồi reset

```ts
it('query mới hủy request cũ, reset không tạo GET', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  let calls = 0;

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const s1: SearchState = {
      ...INITIAL_SEARCH_STATE,
      query: 'angular', status: 'loading', activeRequestId: 'r1',
    };
    const s3: SearchState = {
      ...s1, query: 'rxjs', activeRequestId: 'r3',
    };
    const source$ = hot('-a--d---b----z----|', {
      a: [
        CatalogPageActions.searchSubmitted({
          query: 'angular', requestId: 'r1',
        }), s1,
      ] as TriggerAndState,
      d: [
        CatalogPageActions.searchSubmitted({
          query: 'angular', requestId: 'r2',
        }), s1,
      ] as TriggerAndState,
      b: [
        CatalogPageActions.searchSubmitted({
          query: 'rxjs', requestId: 'r3',
        }), s3,
      ] as TriggerAndState,
      z: [
        CatalogPageActions.resetClicked(), INITIAL_SEARCH_STATE,
      ] as TriggerAndState,
    });

    const requestA$ = cold('----------x|', {
      x: [SAMPLE_COURSES[0]],
    });
    const requestB$ = cold('--y|', {
      y: [SAMPLE_COURSES[1]],
    });
    const result$ = buildCatalogLoadEffect(source$, query => {
      calls++;
      return query === 'angular' ? requestA$ : requestB$;
    });

    expectObservable(result$).toBe('----------s-------|', {
      s: CatalogApiActions.loadSucceeded({
        query: 'rxjs', requestId: 'r3',
        items: [SAMPLE_COURSES[1]],
      }),
    });
    expectSubscriptions(requestA$.subscriptions).toBe('-^------!');
    expectSubscriptions(requestB$.subscriptions).toBe('--------^--!');
  });

  expect(calls).toBe(2); // angular, rxjs; duplicate r2 không có GET.
});
```

**Cách tính:** r1 ở frame 1, r2 (no-op) ở frame 4, r3 ở frame 8 làm request A bị unsubscribe; request B phát ở frame 10, complete frame 11. Reset frame 13 không có HTTP mới. Source complete frame 18. Đây là kiểm thử **không có vòng phản hồi hoặc request thừa**, không chỉ kiểm tra data cuối.

### Case D: reset trong lúc GET chưa hoàn tất

```ts
it('reset hủy GET pending và không phát action kết quả', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const loading: SearchState = {
      ...INITIAL_SEARCH_STATE,
      query: 'angular', status: 'loading', activeRequestId: 'r1',
    };
    const inputs$ = hot('-a----r------|', {
      a: [
        CatalogPageActions.searchSubmitted({
          query: 'angular', requestId: 'r1',
        }), loading,
      ] as TriggerAndState,
      r: [
        CatalogPageActions.resetClicked(), INITIAL_SEARCH_STATE,
      ] as TriggerAndState,
    });
    const request$ = cold('----------x|', {
      x: [SAMPLE_COURSES[0]],
    });
    const effect$ = buildCatalogLoadEffect(inputs$, () => request$);

    expectObservable(effect$).toBe('-------------|');
    expectSubscriptions(request$.subscriptions).toBe('-^----!');
  });
});
```

Một reset đúng phải làm **hai việc khác scope**: reducer xóa state đã áp dụng, Effect dừng HTTP hiện hành. Nếu chỉ kiểm tra `vm.status==='idle'`, test có thể xanh dù HTTP request cũ vẫn chạy trong nền.

## 26. TestScheduler: lỗi không làm Effect chết, retry là intent mới

```ts
it('HTTP lỗi rồi click Thử lại vẫn phát success, không auto loop', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  let calls = 0;

  scheduler.run(({ hot, cold, expectObservable }) => {
    const first: SearchState = {
      ...INITIAL_SEARCH_STATE,
      query: 'rxjs', status: 'loading', activeRequestId: 'r1',
    };
    const retry: SearchState = {
      ...first, activeRequestId: 'r2',
    };
    const inputs$ = hot('-a----b------|', {
      a: [
        CatalogPageActions.searchSubmitted({
          query: 'rxjs', requestId: 'r1',
        }), first,
      ] as TriggerAndState,
      b: [
        CatalogPageActions.retryClicked({ requestId: 'r2' }), retry,
      ] as TriggerAndState,
    });

    const error$ = cold('--#', undefined, new Error('HTTP 503'));
    const success$ = cold('--y|', {
      y: [SAMPLE_COURSES[1]],
    });

    const effect$ = buildCatalogLoadEffect(inputs$, () =>
      ++calls === 1 ? error$ : success$,
    );

    expectObservable(effect$).toBe('---f----s----|', {
      f: CatalogApiActions.loadFailed({
        query: 'rxjs',
        requestId: 'r1',
        message: 'Không thể tải danh mục. Hãy thử lại.',
      }),
      s: CatalogApiActions.loadSucceeded({
        query: 'rxjs',
        requestId: 'r2',
        items: [SAMPLE_COURSES[1]],
      }),
    });
  });

  expect(calls).toBe(2);
});
```

Kết quả: lỗi ở frame 3 tạo **một action failure**; không có GET mới cho đến khi người dùng phát `retryClicked` ở frame 6. GET mới trả success frame 8. Nếu dùng một Effect `loadFailed → retryClicked` vô điều kiện, test đếm request có thể không bao giờ ổn định vì chu trình không có điểm dừng.

### Những gì marble test chưa chứng minh

`TestScheduler` kiểm tra logic RxJS, timing và unsubscribe của Observable test. Nó **không** chứng minh Angular HttpClient thật tạo GET đúng URL, hoặc NgRx provider đã đăng ký đúng Effect. Phần tiếp theo kết nối Store/Effect với `HttpTestingController`.

## 27. Integration test: Store + Effects + HttpTestingController

Test dưới đây dùng **reducer thật, selector thật, functional Effect thật và HTTP testing backend**. Việc điều khiển `request.flush(...)` giúp các assertion không phụ thuộc mạng hay `sleep`.

```ts
// catalog.http.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideState, provideStore } from '@ngrx/store';
import type { SearchState } from './catalog.model';
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';
import { catalogFeature } from './catalog.selectors';
import { loadCatalog } from './catalog.effects';

const byQuery = (query: string) =>
  (req: import('@angular/common/http').HttpRequest<unknown>) =>
    req.url === '/api/courses' && req.params.get('q') === query;

describe('Catalog search HTTP integration', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideState(catalogFeature),
        provideEffects({ loadCatalog }),
      ],
    });
  });

  it('submit trùng trong loading không tạo GET thứ hai, GET đầu vẫn sống', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let latest!: SearchState;
    const sub = store.select(catalogFeature.selectCatalogSearchState)
      .subscribe(state => { latest = state; });

    store.dispatch(CatalogPageActions.searchSubmitted({
      query: 'angular', requestId: 'r1',
    }));
    const requestA = backend.expectOne(byQuery('angular'));
    expect(latest.status).toBe('loading');
    expect(latest.activeRequestId).toBe('r1');

    store.dispatch(CatalogPageActions.searchSubmitted({
      query: ' angular ', requestId: 'r2',
    }));

    backend.expectNone(byQuery('angular')); // Không có GET mới.
    expect(requestA.cancelled).toBeFalse(); // GET r1 vẫn chờ.
    expect(latest.activeRequestId).toBe('r1');

    requestA.flush([
      { id: 'C01', title: 'Angular Signals', group: 'frontend' },
    ]);
    expect(latest.status).toBe('ready');
    expect(latest.items.map(item => item.id)).toEqual(['C01']);
    backend.expectNone(req => req.url === '/api/courses');

    sub.unsubscribe();
    backend.verify();
  });

  it('submit query mới hủy GET cũ, kết quả cũ không vào Store', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let latest!: SearchState;
    const sub = store.select(catalogFeature.selectCatalogSearchState)
      .subscribe(state => { latest = state; });

    store.dispatch(CatalogPageActions.searchSubmitted({
      query: 'angular', requestId: 'r1',
    }));
    const requestA = backend.expectOne(byQuery('angular'));

    store.dispatch(CatalogPageActions.searchSubmitted({
      query: 'rxjs', requestId: 'r3',
    }));
    expect(requestA.cancelled).toBeTrue();

    const requestB = backend.expectOne(byQuery('rxjs'));
    requestB.flush([
      { id: 'C02', title: 'RxJS chuyên sâu', group: 'frontend' },
    ]);
    expect(latest.query).toBe('rxjs');
    expect(latest.items.map(item => item.id)).toEqual(['C02']);

    // Producer khác dispatch kết quả r1 quá muộn.
    const afterB = latest;
    store.dispatch(CatalogApiActions.loadSucceeded({
      query: 'angular',
      requestId: 'r1',
      items: [
        { id: 'C01', title: 'Angular Signals', group: 'frontend' },
      ],
    }));
    expect(latest).toBe(afterB);

    backend.expectNone(req => req.url === '/api/courses');
    sub.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });

  it('reset hủy GET và action success cũ không gây request mới', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let latest!: SearchState;
    const sub = store.select(catalogFeature.selectCatalogSearchState)
      .subscribe(state => { latest = state; });

    store.dispatch(CatalogPageActions.searchSubmitted({
      query: 'angular', requestId: 'r1',
    }));
    const request = backend.expectOne(byQuery('angular'));

    store.dispatch(CatalogPageActions.resetClicked());
    expect(request.cancelled).toBeTrue();
    expect(latest.status).toBe('idle');
    expect(latest.activeRequestId).toBeNull();
    expect(latest.items).toEqual([]);

    const resetState = latest;
    store.dispatch(CatalogApiActions.loadSucceeded({
      query: 'angular',
      requestId: 'r1',
      items: [
        { id: 'C01', title: 'Angular Signals', group: 'frontend' },
      ],
    }));
    expect(latest).toBe(resetState);
    backend.expectNone(req => req.url === '/api/courses');

    sub.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });

  it('HTTP lỗi chỉ tạo failed; click retry mới tạo GET tiếp theo', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let latest!: SearchState;
    const sub = store.select(catalogFeature.selectCatalogSearchState)
      .subscribe(state => { latest = state; });

    store.dispatch(CatalogPageActions.searchSubmitted({
      query: 'rxjs', requestId: 'r1',
    }));
    backend.expectOne(byQuery('rxjs')).flush('unavailable', {
      status: 503, statusText: 'Service Unavailable',
    });

    expect(latest.status).toBe('failed');
    expect(latest.error).toBe('Không thể tải danh mục. Hãy thử lại.');
    backend.expectNone(req => req.url === '/api/courses');

    store.dispatch(CatalogPageActions.retryClicked({ requestId: 'r2' }));
    expect(latest.status).toBe('loading');
    const request2 = backend.expectOne(byQuery('rxjs'));
    request2.flush([
      { id: 'C02', title: 'RxJS chuyên sâu', group: 'frontend' },
    ]);
    expect(latest.status).toBe('ready');
    expect(latest.error).toBeNull();
    backend.expectNone(req => req.url === '/api/courses');

    sub.unsubscribe();
    backend.verify();
  });
});
```

**Điều test này bắt được:**

- Nếu Effect vô tình lắng nghe `loadSucceeded` và khởi động lại GET, `backend.expectNone(...)` sau `flush` sẽ thất bại.
- Nếu action submit trùng tới `switchMap` rồi hủy GET r1, `expect(requestA.cancelled).toBeFalse()` sẽ thất bại.
- Nếu Effect không phản ứng với reset, `request.cancelled` sẽ false dù reducer đã idle.
- Nếu failure tự kích hoạt retry không giới hạn, test thấy request ngoài dự kiến **trước khi** có click retry manual.

`HttpTestingController.verify({ignoreCancelled:true})` chỉ được dùng khi test **đã khẳng định** request cụ thể phải bị cancel; không dùng nó để bỏ qua request đang chạy không rõ nguyên nhân.

### Không dùng `flush` cho request đã bị hủy

Để mô phỏng action lỗi thời từ nguồn khác, hãy **dispatch `CatalogApiActions.loadSucceeded` trực tiếp vào Store** như test thứ hai. `HttpTestingController` đánh dấu client request canceled; cố ép response vào request ấy không phải kiểm thử đúng về RxJS cancellation.

## 28. DOM test: một lần submit, một lần tải, không bật lại sau thành công

Test Angular với fake API do test kiểm soát có thể đi qua event form thật và kiểm tra trạng thái template. Không cần network hay timer:

```ts
// catalog-page.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideState, provideStore } from '@ngrx/store';
import { Subject } from 'rxjs';
import type { Course } from './catalog.model';
import { CatalogApi } from './catalog.api';
import { loadCatalog } from './catalog.effects';
import { catalogFeature } from './catalog.selectors';
import { CatalogPageComponent } from './catalog-page.component';

describe('CatalogPageComponent action flow', () => {
  it('submit trùng không tải lại; success không tự tái kích hoạt', () => {
    const calls: Array<{
      query: string;
      response: Subject<readonly Course[]>;
    }> = [];

    TestBed.configureTestingModule({
      imports: [CatalogPageComponent],
      providers: [
        provideStore(),
        provideState(catalogFeature),
        provideEffects({ loadCatalog }),
        {
          provide: CatalogApi,
          useValue: {
            search: (query: string) => {
              const response = new Subject<readonly Course[]>();
              calls.push({ query, response });
              return response.asObservable();
            },
          },
        },
      ],
    });

    const fixture = TestBed.createComponent(CatalogPageComponent);
    fixture.detectChanges();

    const input = fixture.nativeElement.querySelector(
      '#query',
    ) as HTMLInputElement;
    const form = fixture.nativeElement.querySelector('form') as HTMLFormElement;
    const submit = () => form.dispatchEvent(new Event('submit', {
      bubbles: true,
      cancelable: true,
    }));

    input.value = 'angular';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    submit();
    fixture.detectChanges();

    expect(calls.length).toBe(1);
    expect(calls[0].query).toBe('angular');
    expect(fixture.nativeElement.textContent).toContain('Đang tìm');

    submit(); // Không mở GET thứ hai khi GET đầu chưa hoàn tất.
    expect(calls.length).toBe(1);

    calls[0].response.next([
      { id: 'C01', title: 'Angular Signals', group: 'frontend' },
    ]);
    calls[0].response.complete();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Angular Signals');
    expect(calls.length).toBe(1); // Success không kích hoạt lại GET.

    input.value = 'rxjs';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    submit();
    fixture.detectChanges();
    expect(calls.length).toBe(2);
    expect(calls[1].query).toBe('rxjs');

    // Reset không cần chờ response và không gửi GET mới.
    const reset = fixture.nativeElement.querySelector(
      '#reset',
    ) as HTMLButtonElement;
    reset.click();
    fixture.detectChanges();
    expect(input.value).toBe('');
    expect(fixture.nativeElement.textContent).toContain('Nhập từ khóa');
    expect(fixture.nativeElement.textContent).not.toContain('Angular Signals');
    expect(calls.length).toBe(2);

    fixture.destroy();
  });
});
```

Vì test dùng `Subject` để điều khiển fake API, ta biết **chính xác** khi nào lượt HTTP giả phát hoặc complete. Với code sản xuất, Angular `HttpTestingController` ở phần trước kiểm tra request URL, header/params và cancellation. Không cần tạo một app chạy server thật chỉ để kiểm tra feedback loop.

### Nếu dùng `AsyncPipe` thay vì Signal?

`store.select(selectCatalogVm)` trả Observable để template dùng `| async`. `AsyncPipe` tự subscribe/dọn theo view; không nên tạo một `subscribe` riêng rồi chép dữ liệu sang WritableSignal chỉ để render. Trong component ví dụ, `store.selectSignal(selectCatalogVm)` đã đủ.

## 29. Kiểm tra action graph bằng test tĩnh và test động

Một test tĩnh có thể mô tả **quan hệ action type** do đội phát triển xác định:

```ts
interface ActionEdge {
  readonly from: string;
  readonly to: string;
  readonly producer: string;
}

function graphHasCycle(edges: readonly ActionEdge[]): boolean {
  const map = new Map<string, string[]>();
  for (const edge of edges) {
    const outgoing = map.get(edge.from) ?? [];
    outgoing.push(edge.to);
    map.set(edge.from, outgoing);
  }

  const visiting = new Set<string>();
  const visited = new Set<string>();
  function visit(node: string): boolean {
    if (visiting.has(node)) return true;
    if (visited.has(node)) return false;
    visiting.add(node);
    for (const target of map.get(node) ?? []) {
      if (visit(target)) return true;
    }
    visiting.delete(node);
    visited.add(node);
    return false;
  }

  return [...map.keys()].some(visit);
}

describe('action graph review', () => {
  it('phát hiện request → success → request', () => {
    expect(graphHasCycle([
      { from: 'request', to: 'success', producer: 'loader' },
      { from: 'success', to: 'request', producer: 'auto-refresh' },
    ])).toBeTrue();
  });

  it('workflow trigger → outcome là không có chu trình', () => {
    expect(graphHasCycle([
      { from: 'request', to: 'success', producer: 'loader' },
      { from: 'request', to: 'failure', producer: 'loader' },
      { from: 'success', to: 'analytics', producer: 'logger' },
    ])).toBeFalse();
  });
});
```

**Giới hạn:** đây là kiểm thử trên **edge list do con người khai báo**, không phải công cụ tự phân tích mã TypeScript và suy ra mọi action runtime. Một cycle tĩnh cũng không luôn sai nếu có guard/attempt limit, còn graph không có cycle khai báo vẫn có thể loop qua component/router không được đưa vào bảng. Dùng nó như công cụ review thiết kế, bổ sung bằng **marble test, HTTP test và giám sát thực tế**.

### Tại sao test số action quan trọng hơn chỉ kiểm tra state cuối?

Một loop có thể liên tục tạo GET giống nhau và liên tục trả cùng dữ liệu; cuối cùng `state.items` vẫn đúng. Test chỉ assert danh sách có C01 có thể **pass** trong khi app đã gửi 50 request. Hãy assert:

- Số `CatalogPageActions.searchSubmitted` phát từ người dùng.
- Số `CatalogApiActions.loadSucceeded/loadFailed` được Effect phát.
- Số GET adapter thực sự subscribe.
- Không có request tự phát sau success/failure.
- Không có request sau reset/logout hoặc sau khi component/session bị hủy.

Đối chiếu từng con số với **hợp đồng action**; đừng tự giả định luôn một request cho mỗi action vì một GET có thể retry nội bộ có giới hạn.

## 30. Chẩn đoán vòng lặp trong dự án Angular/NgRx thực tế

Khi thấy CPU tăng, một endpoint bị gọi liên tục hoặc UI loading/ready nhấp nháy, hãy theo thứ tự:

1. **Đọc NgRx Store DevTools** theo timeline: action nào lặp, nhịp phát, payload có thay hay chỉ cùng ID.
2. **Lấy action type làm nút:** vẽ cạnh từ action mà Effect lắng nghe tới action nó phát. Với action đích, tìm các Effect khác lắng nghe nó.
3. **Kiểm tra `dispatch:false`:** Effect analytics/toast có dùng `tap` nhưng quên cấu hình non-dispatch không?
4. **Kiểm tra HTTP call count:** có một GET mỗi submit được chấp nhận, hay success lại tự mở request mới?
5. **Tách trigger UI và action kết quả:** nếu `loadSucceeded` kích hoạt `reloadRequested`, xác nhận đó là workflow **có điều kiện dừng** chứ không phải “đồng bộ tự động” vô hạn.
6. **Kiểm tra reducer no-op:** action trùng có bị bỏ qua ở state không? Effect có gate trước `switchMap` để tránh hủy request hợp lệ không?
7. **Kiểm tra multiple registration:** cùng Effect được `provideEffects` ở root và route cùng lúc có thể xử lý một action thành nhiều side effect, dù chưa có cycle.
8. **Kiểm tra subscription ngoài Effect:** component/service có `store.select(...).subscribe(() => dispatch(...))` hoặc FormControl đồng bộ ngược không?
9. **Kiểm tra Router:** URL đổi → Store change → navigate → URL đổi là một vòng feedback phổ biến.
10. **Kiểm tra lỗi và retry:** retry có giới hạn, backoff, timeout, điều kiện dừng khi 401/403/429 và cancellation không?

### Bảng triệu chứng và nguyên nhân khả dĩ

| Triệu chứng | Nghi vấn đầu tiên | Kiểm tra |
| --- | --- | --- |
| Một click tạo GET liên tiếp ngay cả khi thành công | `loadSucceeded → searchSubmitted` | Xem action graph, effect listeners. |
| Toast hiện vô hạn nhưng số GET không tăng | `tap` quên `dispatch:false` | Effect toast có trả lại action success không? |
| Hai GET xuất hiện đồng thời sau một action | Đăng ký Effect hai lần, hai subscriber HTTP | Kiểm tra providers, `expectOne`, DevTools action count. |
| Click trùng khiến loading không bao giờ hết | `switchMap` hủy GET hợp lệ trước khi lọc no-op | Test subscription timeline và `activeRequestId`. |
| Sau reset vẫn còn GET trong Network | Reset không được Effect nhận như tín hiệu hủy | Đưa reset vào trigger chuyển `switchMap → EMPTY`. |
| GET thất bại liên tục không ngừng | Failure → retry action vô hạn | Ngân sách retry, stop condition và error classification. |
| Action vẫn chạy nhưng UI không thay | Reducer no-op, selector equality, stale result guard hoặc DOM binding | So state transition với selector output trước khi sửa OnPush. |
| Back dẫn tới điều hướng tiến lại ngay | Router ↔ Store auto-sync | Ownership URL, guard semantic no-op, `emitEvent:false`. |
| Đổi account nhưng thấy kết quả cũ | Cache/request không theo generation | Session epoch, requestId, invalidation, backend auth. |
| CI test đôi lúc pass, đôi lúc treo | Timer thật, vòng không có điểm dừng, test không cleanup | TestScheduler/HttpTestingController và assert teardown. |

### Log an toàn, không ghi token vào action

NgRx DevTools hữu ích để quan sát loại action và state diff, nhưng payload có thể được ghi lại. Không dispatch/access log access token, refresh token, mật khẩu hoặc dữ liệu riêng tư chỉ để thuận tiện debug. Khi cần correlation:

```text
timestamp | eventType                | requestId | queryKey | status
12:00:00  | Catalog Page/Submitted   | r1        | q-hash   | accepted
12:00:00  | HTTP GET started         | r1        | q-hash   | pending
12:00:01  | Catalog API/Succeeded    | r1        | q-hash   | ready
```

`q-hash` chỉ minh họa một khóa theo dõi không để lộ nguyên văn nội dung tìm kiếm; **không mặc định băm yếu là ẩn danh an toàn** cho truy vấn nhạy cảm. Trong sản phẩm thật, quyết định telemetry cần dựa trên chính sách bảo mật/retention của đội ngũ.

### Một giới hạn vận hành thực tế

Đặt cảnh báo nếu số GET cho một màn hình tăng bất thường so với số intent đã chấp nhận. Có thể phân biệt request do người dùng tạo, retry tự động và polling có chủ đích. Khi thấy một tỷ lệ như **200 GET / 1 click**, không nên vội đặt `debounceTime(1000)` làm “sửa lỗi”: debounce chỉ giảm tần suất, **không loại chu trình A → B → A** ở graph. Cần sửa ranh giới action.

## 31. Hai mươi lỗi thiết kế Effect thường gặp

### Lỗi 1: Effect `map` chính trigger đang nghe

`ofType(searchSubmitted) → map(searchSubmitted)` tạo feedback trực tiếp. Kết quả cần là action khác hoặc non-dispatch side effect.

### Lỗi 2: `tap` với dispatch mặc định

`tap` không xóa emission action. Nếu chỉ ghi toast/analytics, dùng `{dispatch:false}`; nếu muốn phát một action mới, dùng toán tử trả action mới tường minh.

### Lỗi 3: Hai Effect tải lại nhau

`A: load → success` và `B: success → load` là cycle dù tên có khác nhau. Cắt cạnh không có nguyên nhân nghiệp vụ hoặc thêm workflow giới hạn có điều kiện dừng.

### Lỗi 4: Phát `Retry Clicked` từ `Load Failed` vô hạn

Đây không còn là “người dùng click”. Nếu cần auto retry, giữ attempt/deadline trong workflow, kiểm tra loại lỗi và tôn trọng server rate limit.

### Lỗi 5: Gọi `store.dispatch` trong reducer

Reducer phải thuần, không phát action và không gọi API. Action tiếp theo do user intent hoặc Effect/coordinator có owner rõ tạo ra.

### Lỗi 6: Gọi `store.dispatch` trong `tap` của Effect mặc định dispatch

Effect có thể tạo **hai đường phát action** cùng lúc. Dùng `map/mergeMap` trả action hợp lệ nếu Effect dispatch, hoặc `dispatch:false` nếu chỉ thực hiện side effect.

### Lỗi 7: Chỉ dùng `distinctUntilChanged` theo query rồi cấm cả manual refresh

Sau GET thành công hoặc lỗi, người dùng có thể muốn tải lại **cùng từ khóa**. Dedupe phải dựa trên **ý định + trạng thái lượt hiện hành**; đừng luôn nuốt mọi query trùng không phân biệt ngữ cảnh.

### Lỗi 8: Reducer no-op nhưng Effect vẫn gửi HTTP

Action vẫn xuất hiện trong `Actions` dù reducer trả cùng state. Effect phải gate bằng state/request ID hoặc có controller lọc intent **trước khi dispatch**, tùy kiến trúc.

### Lỗi 9: Kiểm tra no-op sau `switchMap`

Một action không hợp lệ có thể hủy inner GET hợp lệ trước khi bị loại, khiến Store kẹt loading. Lọc action trước khi đến flattening operator.

### Lỗi 10: Dùng `exhaustMap` nhưng reducer vẫn thay active ID cho click bị bỏ

Effect bỏ inner mới nhưng reducer đã đẩy active ID sang lượt bị bỏ; response cũ không còn được chấp nhận. Reducer/Effect phải thống nhất **chính sách chấp nhận trigger**.

### Lỗi 11: Dùng `mergeMap` cho search newest-wins

Nhiều GET có thể cùng sống; response query cũ về muộn ghi đè state mới nếu thiếu reducer guard. Chọn `switchMap` cho GET newest-wins và thêm request ID/context khi cần.

### Lỗi 12: Bắt lỗi bên ngoài toàn bộ pipeline

`catchError` ngoài `switchMap` có thể kết thúc Effect sau request lỗi đầu. Giữ error handling ở inner để những action tiếp theo còn được xử lý.

### Lỗi 13: Đăng ký cùng Effect hai lần

Một action có thể kích hoạt hai instance cùng gửi GET; đây là nhân đôi side effect, không nhất thiết là cycle. Đăng ký Effects theo scope rõ và kiểm tra tests.

### Lỗi 14: Subscribe HTTP thủ công trong Effect

Effect đã sở hữu Observable lifecycle. Gọi `api.search().subscribe(...)` bên trong `tap` dễ tạo subscription vượt khỏi `switchMap`, cancellation và lỗi không được quản lý. Trả inner Observable và map thành action.

### Lỗi 15: Selector tự dispatch để “đồng bộ”

Selector phải thuần và chỉ dẫn xuất state. Dispatch từ một subscriber nghe selector dẫn xuất có thể tạo vòng state → action → state. Tách read model khỏi intent.

### Lỗi 16: Tự ghi Router từ mọi thay đổi route

`queryParamMap → dispatch → navigate → queryParamMap` dễ tạo vòng URL. Chỉ navigate từ ý định đã được kiểm tra no-op; đọc route chỉ cập nhật read state.

### Lỗi 17: Chỉ dùng client cancellation để bảo vệ mutation

`unsubscribe` không chứng minh giao dịch server rollback. Cần idempotency key/operation ID và quy tắc xác nhận kết quả của backend.

### Lỗi 18: Quên reset/logout trong nguồn hủy

Nếu reset chỉ thay reducer, HTTP cũ có thể vẫn sống. Cho reset/logout đi qua Effect để thay inner bằng `EMPTY`, đồng thời có reducer guard chống kết quả lỗi thời.

### Lỗi 19: Test chỉ assert data cuối, không đếm action/GET

Một feedback loop có thể tạo 100 GET giống nhau và cuối cùng state vẫn chứa đúng dữ liệu. Test cần assert cả **emission action, số request, cancellation và không có side effect phát sinh sau success**.

### Lỗi 20: Lấy `setTimeout` hoặc debounce làm thuốc chữa vòng lặp

Delay có thể làm loop chạy chậm hơn nhưng không phá đường `A → B → A`. Xác định action owner, cắt cạnh phản hồi hoặc đặt điều kiện dừng thực sự.

## 32. Bài tập thực hành: điều tra một feedback loop

**Bối cảnh chung:** Màn hình tìm khóa học có `q` từ người dùng và API `GET /api/courses?q=...`. Khi trạng thái ready, kết quả có thể chứa:

```text
C01: Angular Signals, frontend
C02: RxJS chuyên sâu, frontend
C03: NestJS và API, backend
```

Mỗi tình huống dưới đây **độc lập**. Các request ID chỉ là nhãn định danh, không phải tổng số HTTP requests giữa nhiều tình huống.

### Tình huống A — Effect toast bị lặp vô hạn

Code được giao:

```ts
const notify$ = createEffect(
  () => actions$.pipe(
    ofType(CatalogApiActions.loadSucceeded),
    tap(() => toast.success('Đã tải xong')),
  ),
);
```

**Câu hỏi:**

1. `tap` có thay đổi action phát ra từ Observable không?
2. Với dispatch mặc định, action nào được phát lại?
3. Effect có lắng nghe lại action ấy không? Vòng lặp đi qua những nút nào?
4. Sửa tối thiểu là gì? Test nào chứng minh toast chỉ xuất hiện một lần?

### Tình huống B — Một cặp Effect gọi GET liên tục

Hai Effect:

```text
Effect A: searchSubmitted → GET → loadSucceeded
Effect B: loadSucceeded → searchSubmitted
```

**Yêu cầu:** vẽ đồ thị action, xác định vòng; sửa để `loadSucceeded` chỉ cập nhật Store và analytics không dispatch. Khi người dùng muốn refresh, phải tạo một action **ý định** khác. Nếu nghiệp vụ có polling, nêu trigger/stop/attempt budget tường minh.

### Tình huống C — Duplicate submit làm hủy GET hợp lệ

1. Frame 1: `searchSubmitted('angular',r1)` được reducer chấp nhận; GET r1 bắt đầu.
2. Frame 5: `searchSubmitted('angular',r2)` tới trong lúc r1 loading; reducer bỏ qua r2.
3. Effect lại `switchMap` ngay trên mọi submit rồi mới kiểm tra state.

**Câu hỏi:** Vì sao GET r1 có thể bị unsubscribe? State có thể kẹt ở trạng thái nào? Đặt `filter(accepted)` và so request ID ở vị trí nào để không có GET thứ hai cũng không hủy GET đầu?

### Tình huống D — Failure → retry storm

1. GET #1 nhận HTTP 503.
2. Effect X phát `loadFailed`.
3. Effect Y nghe `loadFailed` và lập tức phát `searchSubmitted` mới.
4. Backend tiếp tục trả 503.

**Yêu cầu:** chứng minh đây là cycle; viết một retry policy cho GET có tối đa **hai lần thử lại sau request đầu** (ba attempts), backoff 250 ms rồi 500 ms trong bài tập, và đưa toàn bộ lỗi vào một `loadFailed` cuối cùng nếu hết ngân sách. Giải thích tại sao 401/403 không nên tự replay tương tự, và tại sao 429 cần tôn trọng `Retry-After`.

### Tình huống E — Reset trong lúc HTTP đang pending

1. GET r1 với query `rxjs` đang chờ.
2. Người dùng bấm **Đặt lại**, reducer về `idle`.
3. Sau đó một nguồn khác dispatch `loadSucceeded(r1, 'rxjs', [C02])`.

**Nhiệm vụ:** kiểm tra hai lớp: request GET r1 phải được Effect hủy ở client; action success đến sau phải bị reducer bỏ. Dùng `TestScheduler` kiểm tra subscription timeline và `HttpTestingController` kiểm tra `cancelled`; với action từ nguồn ngoài, test reducer trực tiếp.

### Tình huống F — Hai feature tự refresh chéo

```text
CustomerSaved → refreshOrders
OrdersLoaded → refreshCustomer
CustomerLoaded → refreshOrders
```

**Nhiệm vụ:** thiết kế lại luồng với một action `CustomerSaved` invalidation owner, phát một hoặc vài request độc lập có kết quả rõ nhưng **không nghe kết quả để tự phát lại invalidation**. Nếu một summary có thể dẫn xuất từ Store, thay Effect GET bằng selector. Viết graph trước/sau và chỉ ra cạnh đã bị bỏ.

### Tự đối chiếu

| Ca | Kết quả mong muốn |
| --- | --- |
| A | `tap` vẫn trả action cũ; dùng `dispatch:false` cho notification, không phát lại success. |
| B | Cắt `loadSucceeded → searchSubmitted`; chỉ intent/invalidation hợp lệ mới trigger GET. |
| C | r2 không tới `switchMap`; GET r1 tiếp tục, đúng một success r1. |
| D | Một lượt search có tối đa ba GET attempts; hết ngân sách mới có một action failure; không có vòng action retry vô hạn. |
| E | Reset hủy subscription và xóa activeRequestId; success cũ không đổi state. |
| F | Kết quả load không phát lại invalidation vô điều kiện; graph action không còn chu trình tự nuôi nhau. |

**Bài tập bổ sung:** thêm case ngắt/đổi session khi request đang chờ. Khi action success của phiên A đến sau login phiên B, cần thêm `sessionGeneration` vào state/action và guard. `requestId` đơn lẻ không thay thế xác thực/phân quyền ở server.

## 33. Checklist trước khi đưa Effect vào production

1. **Action đầu vào rõ:** liệt kê mọi `ofType`; không lắng nghe success để vô điều kiện phát lại request.
2. **Action đầu ra rõ:** mọi dispatching Effect phải phát action hợp lệ; non-dispatch effect có `dispatch:false`.
3. **Review action graph:** tìm cạnh tự vòng `A→A` và chu trình `A→B→A` xuyên feature, component, Router.
4. **Chỉ một owner HTTP cho workflow:** không vừa Effect GET vừa component tự gọi GET cho cùng intent.
5. **Đăng ký Effect một lần đúng scope:** tránh root + lazy duplicate hoặc register cả exports helper như Effects.
6. **Reducer phải thuần:** không mutate, không HTTP, không dispatch trong reducer.
7. **Dedupe ở đúng ranh giới:** action no-op không tới flattening operator để hủy request hợp lệ.
8. **ID của mỗi lượt rõ:** requestId ổn định trong một lượt, mới cho lượt khác; thêm generation/tenant nếu thay context.
9. **Reducer guard stale response:** cả success và failure sai lượt không đổi state.
10. **Cancellation có chủ sở hữu:** query mới/reset/logout hủy inner đúng lúc; không để timer retry cũ phát GET sau.
11. **Retry hữu hạn:** lỗi tạm thời mới retry, có số attempt/backoff/deadline, tôn trọng 429/`Retry-After`.
12. **Error ở inner:** một request lỗi không làm toàn Effect ngừng lắng nghe action tương lai.
13. **Không auto retry 401/403:** auth flow/permission khác với lỗi mạng tạm thời.
14. **Notification không dispatch:** toast, analytics, logging dùng `dispatch:false` và error handling riêng.
15. **Selectors chỉ đọc:** không dispatch để “đẩy” read model về Store hoặc Router.
16. **Bộ lọc và form có owner:** UI draft ≠ query đã submit; đồng bộ Store→Form không phát input event giả.
17. **Chọn RxJS flattening theo nghiệp vụ:** latest-wins, drop, queue, concurrent; toán tử không tự cắt vòng graph.
18. **Bảo vệ mutation:** unsubscribe không cam kết rollback; cần idempotency và xác nhận server.
19. **Kiểm thử action count:** assert GET đúng số lần, result action đúng lượt, không có GET sau success/reset.
20. **Kiểm thử mọi ranh giới:** reducer, marble subscriptions, HTTP testing, component DOM.
21. **Giám sát production:** action/request correlation, loop detection/rate alert, không log token/PII.
22. **Đọc version docs:** kiểm tra version NgRx/Angular/RxJS, `createEffect`, `provideEffects`, `concatLatestFrom` và lifecycle tương ứng.

## 34. Tổng kết

NgRx Effects không tự tạo vòng lặp chỉ vì có nhiều Effect. Vòng phản hồi phát sinh khi **action kết quả hoặc thông báo bị sử dụng như trigger cho workflow đã tạo ra chính nó**, hoặc khi một Effect vô tình phát lại action gốc do cấu hình dispatch sai.

Để ngăn vấn đề:

- Vẽ **action graph** và định nghĩa từng cạnh `trigger → effect → outcome`; cắt chu trình không có điều kiện dừng.
- Dùng **`dispatch:false`** cho toast/analytics/logging: `tap` không làm mất emission action.
- Tách **ý định/request** khỏi **kết quả success/failure**. Kết quả cập nhật Store, không tự phát lại request vô điều kiện.
- Kết hợp **reducer guard** với **Effect gate trước `switchMap`** để action trùng không hủy GET hợp lệ.
- Dùng `requestId` và context generation khi cần, `switchMap` cho GET mới nhất thắng, `EMPTY` khi reset và `catchError` trong inner.
- Auto retry phải **hữu hạn, có backoff và lỗi đủ điều kiện**; manual retry là intent mới của người dùng, không phải hành vi phát lại lỗi vô tận.
- Kiểm thử **số action, số GET và subscription timeline**, không chỉ giá trị state cuối cùng.

### Tài liệu chính thức để tra cứu API theo phiên bản

- [NgRx Effects — tổng quan, xử lý action và non-dispatch effect](https://ngrx.io/guide/effects).
- [NgRx Effects — API `createEffect` và cấu hình](https://ngrx.io/api/effects/createEffect).
- [NgRx Effects — API `ofType`](https://ngrx.io/api/effects/ofType).
- [NgRx Operators — `concatLatestFrom`](https://ngrx.io/api/operators/concatLatestFrom).
- [NgRx Store — Actions](https://ngrx.io/guide/store/actions).
- [NgRx Store — Reducers](https://ngrx.io/guide/store/reducers).
- [NgRx Store — Selectors](https://ngrx.io/guide/store/selectors).
- [Angular — Signals và reactive consumption](https://angular.dev/guide/signals).
- [Angular — HTTP Testing](https://angular.dev/guide/http/testing).
- [RxJS — tài liệu toán tử và TestScheduler](https://rxjs.dev/guide/testing/marble-testing).

**Nguyên tắc cuối:** một Effect chỉ nên tiếp tục workflow khi nhận **một sự kiện được phép tiếp tục**, không phải chỉ vì nó nhìn thấy kết quả do chính workflow sinh ra. Khi trigger, outcome, notification, retry budget và cancellation có owner rõ, NgRx Effects sẽ tạo luồng dữ liệu có thể dự đoán, ngăn vòng phản hồi và kiểm thử được.
