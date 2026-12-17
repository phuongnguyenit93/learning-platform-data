# Sử dụng Devtools để quan sát chuỗi action và thay đổi state

## 1. Vì sao cần nhìn **chuỗi sự kiện**, không chỉ ảnh chụp giao diện?

Một ứng dụng Angular có danh sách tài liệu theo workspace. Người dùng tìm **Angular**, ngay sau đó tìm **RxJS**, rồi chuyển workspace. Giao diện đôi khi hiển thị lại danh sách Angular của lần tìm cũ. Nếu chỉ nhìn màn hình sau cùng, ta thấy “kết quả sai” nhưng không biết:

- Người dùng đã dispatch bao nhiêu action?
- Reducer có nhận action của lần tìm mới không?
- Effect đã gửi hai HTTP request hay ba request?
- Response cũ xuất hiện sau request mới, hay selector đang dùng dữ liệu cũ?
- State thực sự đã bị sửa sai, hay chỉ DOM chưa render lại?
- Khi đổi workspace, dữ liệu cũ được xóa ngay hay chỉ bị ẩn trong template?

**NgRx Store DevTools** giúp xem các action được dispatch và những trạng thái đi qua reducer; **Redux DevTools extension** cung cấp giao diện hiển thị history, action payload và state diff. Tuy nhiên, DevTools **không tự quan sát toàn bộ mạng, mọi subscription RxJS hay tất cả Angular Signals**. Bài này giúp kết hợp nhiều nguồn chứng cứ mà không nhầm lẫn nhiệm vụ của từng công cụ.

Bài nằm trong chương **Hiệu năng và chẩn đoán** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái.

**Mục tiêu sau bài học:**

1. Thiết lập NgRx Store DevTools theo cấu hình **chỉ dành cho phát triển**.
2. Xác định action nào là **ý định**, action nào là **kết quả**, action nào là **thay đổi ngữ cảnh**.
3. Đọc chi tiết payload, state trước/sau và diff để xác định reducer đã thực sự thay đổi gì.
4. Phân biệt **action được dispatch** với **state có thay đổi** và **selector có phát giá trị mới**.
5. Chẩn đoán response HTTP đến muộn, action bị lặp, lỗi không được xử lý và lỗi lựa chọn flattening operator RxJS.
6. Hiểu time travel/skip/replay trong công cụ, tránh xem việc tua state là hoàn tác side effect.
7. Kết hợp Redux DevTools, Angular DevTools, Network, Performance và kiểm thử xác định.
8. Tránh lộ dữ liệu nhạy cảm trong action/state được ghi lại.
9. Đo chi phí instrumentation, selector và change detection thay vì kết luận hiệu năng từ số lượng action.
10. Biến một trace bất thường thành test reducer/Effect/HTTP có thể tái hiện.

## 2. Ba lớp diễn ra khi người dùng nhấn nút

```mermaid
flowchart LR
    A["Component Angular: click/submit"] --> B["dispatch Action"]
    B --> C["Reducer"]
    C --> D["State mới trong NgRx Store"]
    D --> E["Selector / selectSignal"]
    E --> F["Template Angular"]
    B --> G["NgRx Effect"]
    G --> H["HTTP / RxJS"]
    H --> I["Success / Failure Action"]
    I --> C
    B -. "Action history" .-> J["Store DevTools"]
    C -. "State transitions" .-> J
    H -. "Network / test instrumentation" .-> K["HTTP / RxJS diagnostics"]
    F -. "Profiler" .-> L["Angular DevTools"]
```

**NgRx Store DevTools tập trung vào hai dòng:** action và state. Nó có thể cho biết `Search API Succeeded(r1)` đã được dispatch, nhưng tự nó không chứng minh `HttpClient` đã hủy transport của r1. Một reducer trả cùng state khi nhận action stale vẫn có thể làm action ấy xuất hiện trong lịch sử. Đó thường là hành vi **đúng**.

### Cùng một bug, các câu hỏi khác nhau

| Câu hỏi | Chứng cứ phù hợp |
| --- | --- |
| User đã dispatch action gì? | Store DevTools → danh sách action. |
| Action mang query, workspace, request ID nào? | Store DevTools → action payload. |
| Reducer có ghi lại dữ liệu cũ? | State diff và snapshot trước/sau. |
| HTTP cũ có bị unsubscribe? | Network/cancellation instrumentation và `HttpTestingController`. |
| Selector có tính lại nhiều lần không? | Test selector/profiling selector riêng. |
| Angular render chậm ở component nào? | Angular DevTools Profiler/Performance. |
| Frame nào có long task? | Trình duyệt Performance panel. |
| Server có thực sự hủy một giao dịch? | Backend telemetry/operation ID; không suy từ client. |

Không công cụ nào trong bảng tự trả lời tất cả câu hỏi. Chọn nguồn chứng cứ **phù hợp với mệnh đề cần kiểm chứng**.

## 3. Phân biệt NgRx Store DevTools, Redux DevTools và Angular DevTools

| Công cụ | Quan sát trực tiếp | Không mặc nhiên biết |
| --- | --- | --- |
| **NgRx Store DevTools** (`@ngrx/store-devtools`) | Instrument action/state của **NgRx Store** đã đăng ký. | Mọi biến `signal()`, Observable bên ngoài Store, HTTP abort. |
| **Redux DevTools extension** | Giao diện hiển thị kết nối, action log, payload, state, diff và history. | State của ứng dụng chưa kết nối instrumentation. |
| **Angular DevTools** | Cây component, change detection/profiling tùy phiên bản. | Chi tiết action của NgRx nếu không có Store instrumentation. |
| **Browser DevTools → Network** | Request, response, timing, status và một số dấu hiệu cancel. | Reducer đã nhận hoặc bỏ action nào. |
| **Browser DevTools → Performance** | Main-thread tasks, scripting/rendering, frames và call stacks. | Ý nghĩa nghiệp vụ của từng action nếu không tự gắn dấu. |
| **RxJS TestScheduler** | Lịch emission/subscribe/unsubscribe trong test ảo. | Thời gian mạng thật của người dùng production. |

Tên tab, biểu tượng hoặc tính năng chi tiết của extension có thể đổi theo phiên bản browser, Redux DevTools và NgRx. Khi giao diện khác, tìm **action list**, **state tree**, **diff** và điều khiển history theo chức năng thay vì phụ thuộc hình chụp của một bản extension cụ thể.

### Điểm quan trọng với Signals và SignalStore

Một Angular `signal()` thông thường không tự xuất hiện như một feature của NgRx Store trong Redux DevTools. **NgRx SignalStore** cũng có mô hình state riêng; khả năng kết nối DevTools cho SignalStore tùy gói/plugin và phiên bản được sử dụng. Không mặc định mọi lần `patchState` của SignalStore sẽ xuất hiện trong lịch sử NgRx Store truyền thống. Khi dùng cả hai, cần xác định **nguồn sự thật** và công cụ instrumentation đang theo dõi nguồn nào.

## 4. Chuẩn bị môi trường quan sát

**Yêu cầu:**

- Ứng dụng Angular có NgRx Store và action/reducer thực sự được đăng ký.
- Gói `@ngrx/store-devtools` phù hợp với **major version NgRx** của dự án.
- Giao diện Redux DevTools phù hợp trong browser đang dùng, hoặc integration tương đương mà ứng dụng hỗ trợ.
- Chạy bằng **development build** với test data không nhạy cảm.

Ví dụ lệnh tham khảo khi tạo một project thực hành (không cần chạy trong bài viết):

```bash
# Chọn phiên bản tương thích đúng với NgRx Store đã cài.
npm install @ngrx/store-devtools

# Với project chưa có NgRx Store, cần thêm các gói Store/Effects
# theo hướng dẫn chính thức và version của Angular hiện hành.
```

**Không chạy `npm install @latest` một cách máy móc trên một project đang khóa phiên bản cũ.** Kiểm tra lockfile, peer dependencies và release notes của những gói NgRx/Angular bạn thực sự dùng. Bài trình bày API standalone hiện đại; dự án NgModule dùng cấu hình khác ở phần 6.

### Trình tự kiểm tra ban đầu

1. Mở ứng dụng development.
2. Mở browser DevTools và giao diện Redux DevTools.
3. Xác minh ứng dụng được nhận diện, có kết nối Store hợp lệ.
4. Dispatch một action thử có dữ liệu không nhạy cảm.
5. Kiểm tra action xuất hiện và state thay đổi như reducer quy định.
6. Nếu không thấy action, kiểm tra `provideStore`/`provideState`/`provideStoreDevtools` và nơi đăng ký provider trước khi kết luận reducer sai.

## 5. Thiết lập NgRx Store DevTools trong Angular standalone

Ví dụ thực hành dùng cấu hình `ApplicationConfig`. Instrumentation chỉ được đăng ký khi `isDevMode()` đúng; **production không tự giữ action/state history**.

```ts
// app.config.ts
import {
  ApplicationConfig,
  isDevMode,
} from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideStoreDevtools } from '@ngrx/store-devtools';

import { searchReducer } from './search.reducer';
import { searchEffect } from './search.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ search: searchReducer }),
    provideEffects({ searchEffect }),
    ...(isDevMode()
      ? [
          provideStoreDevtools({
            name: 'Reactive Search Lab (dev)',
            maxAge: 25,
            autoPause: true,
            trace: false,
          }),
        ]
      : []),
  ],
};
```

Ý nghĩa:

- `provideStore({search: searchReducer})` đăng ký feature state `search` cho demo.
- `provideEffects({searchEffect})` đăng ký **đúng một** functional Effect.
- `provideStoreDevtools(...)` thêm instrumentation để Redux DevTools có thể kết nối.
- `isDevMode()` hạn chế chạy instrumentation ở development; đây là **nguyên tắc triển khai**, không chỉ là thay đổi màu giao diện.
- `maxAge:25` giới hạn số state/action transitions lưu trong history của công cụ; giá trị phù hợp phải được chọn theo nhu cầu debug và dung lượng state.
- `autoPause:true` có thể giảm overhead khi công cụ không hoạt động, tùy cơ chế của phiên bản thư viện.
- `trace:false` tránh thu thập call stack mặc định khi chưa cần; bật trace tạm thời khi cần chẩn đoán nguồn dispatch.

**Không đồng nhất `logOnly:true` với bảo mật production.** Dù người dùng không thể time-travel, bản thân việc instrumentation lưu/phơi bày action/state có thể không phù hợp môi trường thật. Kiểm tra quyền truy cập và chính sách dữ liệu; thường nên **không cung cấp DevTools provider ở production**.

## 6. Dự án NgModule: cấu hình tương đương

Một codebase Angular cũ có thể dùng `StoreModule.forRoot` và `StoreDevtoolsModule.instrument`:

```ts
// app.module.ts — ví dụ phong cách NgModule, không dùng song song
// với cấu hình standalone ở phần 5 trong cùng ứng dụng.
import { isDevMode, NgModule } from '@angular/core';
import { StoreModule } from '@ngrx/store';
import { EffectsModule } from '@ngrx/effects';
import { StoreDevtoolsModule } from '@ngrx/store-devtools';
import { searchReducer } from './search.reducer';
import { SearchEffectsClass } from './search.effects-class';

@NgModule({
  imports: [
    StoreModule.forRoot({ search: searchReducer }),
    EffectsModule.forRoot([SearchEffectsClass]),
    ...(isDevMode()
      ? [StoreDevtoolsModule.instrument({
          name: 'Reactive Search Lab (dev)',
          maxAge: 25,
        })]
      : []),
  ],
})
export class AppModule {}
```

`SearchEffectsClass` ở đây là **tên giả định cho dạng class Effect** trong dự án NgModule; không phải class đã được định nghĩa trong bản demo standalone. Chọn **một mô hình đăng ký** phù hợp dự án, không copy cả hai cấu hình vào cùng root để tránh đăng ký Store/Effects trùng.

## 7. Case study: bộ tìm kiếm tài liệu theo workspace

Ta dùng dữ liệu giả, không phải khách hàng hoặc môi trường production:

| Workspace | ID | Tiêu đề |
| --- | --- | --- |
| W-A | A01 | Angular Signals |
| W-A | A02 | RxJS trong Angular |
| W-B | B01 | NgRx SignalStore |

Người dùng ở **W-A, generation 7**, tìm `angular` với request ID `r1`, sau đó tìm `rxjs` với ID `r2`. Response `r2` về trước. Sau đó một nguồn cache có thể dispatch lại `Succeeded(r1)` dù HTTP cũ đã bị hủy. Cuối cùng người dùng chuyển sang **W-B, generation 8**.

### Hợp đồng UI

- Component chỉ dispatch **ý định tìm kiếm**, reducer giữ request active.
- Reducer chỉ chấp nhận kết quả nếu `requestId`, `workspaceId`, `generation`, `query` và status đều khớp.
- Effect thực hiện GET, hủy GET cũ khi nhận lệnh mới và phát action thành công/thất bại.
- Selector/Signal chỉ cung cấp trạng thái đã được reducer chấp nhận.
- Khi đổi workspace, state được reset **trong một transition**.

### Bảng sự kiện mong đợi

| Bước | Action | State sau reducer |
| --- | --- | --- |
| 1 | `Context Changed(W-A,7)` | `idle`, không có dữ liệu riêng |
| 2 | `Submitted(r1,'angular')` | `loading`, `activeRequestId=r1` |
| 3 | `Submitted(r2,'rxjs')` | `loading`, `activeRequestId=r2` |
| 4 | `Succeeded(r2,'rxjs',[A02])` | `ready`, `items=[A02]` |
| 5 | `Succeeded(r1,'angular',[A01])` muộn | **No-op**, vẫn `ready([A02])` |
| 6 | `Context Changed(W-B,8)` | `idle`, `items=[]`, query rỗng |
| 7 | `Failed(r1,'angular')` muộn | **No-op**, không được báo lỗi W-A ở W-B |

**Câu hỏi trọng tâm của DevTools:** bạn có thấy action bước 5 và 7 trong history nhưng state diff **không thay đổi** không? Nếu có, reducer đang làm đúng nhiệm vụ loại response stale. Không xóa action khỏi lịch sử chỉ để “trông sạch”.

## 8. Model dữ liệu cho trace có thể đọc được

```ts
// search.model.ts
export interface WorkspaceContext {
  readonly workspaceId: string;
  readonly generation: number;
}

export interface SearchItem {
  readonly id: string;
  readonly workspaceId: string;
  readonly title: string;
}

export type SearchStatus = 'idle' | 'loading' | 'ready' | 'failed';

export interface SearchState {
  readonly context: WorkspaceContext | null;
  readonly query: string;
  readonly items: readonly SearchItem[];
  readonly status: SearchStatus;
  readonly activeRequestId: string | null;
  readonly error: string | null;
}

export const INITIAL_SEARCH_STATE: SearchState = {
  context: null,
  query: '',
  items: [],
  status: 'idle',
  activeRequestId: null,
  error: null,
};

export const CONTEXT_A: WorkspaceContext = {
  workspaceId: 'W-A',
  generation: 7,
};

export const CONTEXT_B: WorkspaceContext = {
  workspaceId: 'W-B',
  generation: 8,
};

export const ITEM_A1: SearchItem = {
  id: 'A01',
  workspaceId: 'W-A',
  title: 'Angular Signals',
};

export const ITEM_A2: SearchItem = {
  id: 'A02',
  workspaceId: 'W-A',
  title: 'RxJS trong Angular',
};

export const ITEM_B1: SearchItem = {
  id: 'B01',
  workspaceId: 'W-B',
  title: 'NgRx SignalStore',
};

export function normalizeQuery(input: string): string {
  return input.trim().slice(0, 80);
}

export function sameContext(
  a: WorkspaceContext | null,
  b: WorkspaceContext | null,
): boolean {
  if (a === null || b === null) return a === b;
  return a.workspaceId === b.workspaceId &&
    a.generation === b.generation;
}
```

**Vì sao có `generation`?** Một người dùng có thể logout W-A rồi login lại W-A; tên workspace giống nhau nhưng đó có thể là phiên mới. Correlation theo `requestId` và generation giúp đánh dấu response của phiên cũ. `requestId` chỉ là định danh kỹ thuật client, không phải khóa truy cập hay bằng chứng phân quyền.

## 9. Action có tên rõ để lịch sử DevTools kể được một câu chuyện

Chọn tên action thể hiện **nguồn phát và loại sự kiện**, không đặt tất cả là `[App] Update`. Khi nhìn history, ta cần phân biệt hành vi user, thay đổi context và kết quả API.

```ts
// search.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type {
  SearchItem,
  WorkspaceContext,
} from './search.model';

export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Context Changed': props<{
      context: WorkspaceContext | null;
    }>(),
  },
});

export const SearchPageActions = createActionGroup({
  source: 'Search Page',
  events: {
    'Submitted': props<{
      workspaceId: string;
      generation: number;
      requestId: string;
      query: string;
    }>(),
    'Cleared': emptyProps(),
  },
});

export const SearchApiActions = createActionGroup({
  source: 'Search API',
  events: {
    'Succeeded': props<{
      workspaceId: string;
      generation: number;
      requestId: string;
      query: string;
      items: readonly SearchItem[];
    }>(),
    'Failed': props<{
      workspaceId: string;
      generation: number;
      requestId: string;
      query: string;
      message: string;
    }>(),
  },
});
```

Trong history, tên action sẽ có dạng `[Session] Context Changed`, `[Search Page] Submitted`, `[Search API] Succeeded`, `[Search API] Failed`. Nếu user gửi hai lần tìm, chúng **đều xuất hiện** với request ID riêng. Result action **phải mang ID và query của request gốc**, không tạo ID khác khi response đến.

### Tại sao không dispatch một action `Search Completed` chung?

Gộp mọi kết quả vào một event không có `status`, `requestId`, `context` sẽ làm khó so action với state. Những payload rõ nghĩa giúp DevTools có giá trị chẩn đoán, đồng thời hỗ trợ unit test theo kịch bản. Nhưng **đừng thêm raw credential/response nhạy cảm** chỉ để trace đẹp; chính sách data minimization vẫn ưu tiên.

## 10. Reducer: state diff phản ánh transition hợp lệ

```ts
// search.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  INITIAL_SEARCH_STATE,
  normalizeQuery,
  sameContext,
} from './search.model';
import type { SearchState } from './search.model';
import {
  SearchApiActions,
  SearchPageActions,
  SessionActions,
} from './search.actions';

function inContext(
  state: SearchState,
  workspaceId: string,
  generation: number,
): boolean {
  return state.context !== null &&
    state.context.workspaceId === workspaceId &&
    state.context.generation === generation;
}

function acceptsResult(
  state: SearchState,
  action: {
    readonly workspaceId: string;
    readonly generation: number;
    readonly requestId: string;
    readonly query: string;
  },
): boolean {
  return state.status === 'loading' &&
    inContext(state, action.workspaceId, action.generation) &&
    state.activeRequestId === action.requestId &&
    state.query === action.query;
}

export const searchReducer = createReducer(
  INITIAL_SEARCH_STATE,

  on(SessionActions.contextChanged, (
    state, { context },
  ): SearchState => {
    if (sameContext(state.context, context)) return state;
    return {
      ...INITIAL_SEARCH_STATE,
      context,
    };
  }),

  on(SearchPageActions.submitted, (
    state, action,
  ): SearchState => {
    if (!inContext(
      state, action.workspaceId, action.generation,
    )) return state;

    const query = normalizeQuery(action.query);
    if (!query || !action.requestId) return state;

    // Cùng query đang loading: không thay request đang active.
    if (state.status === 'loading' && state.query === query) {
      return state;
    }

    return {
      ...state,
      query,
      items: [],
      status: 'loading',
      activeRequestId: action.requestId,
      error: null,
    };
  }),

  on(SearchPageActions.cleared, (state): SearchState => {
    if (state.context === null) return state;
    if (state.query === '' &&
        state.items.length === 0 &&
        state.status === 'idle' &&
        state.activeRequestId === null &&
        state.error === null) {
      return state;
    }
    return {
      ...state,
      query: '',
      items: [],
      status: 'idle',
      activeRequestId: null,
      error: null,
    };
  }),

  on(SearchApiActions.succeeded, (
    state, action,
  ): SearchState => {
    if (!acceptsResult(state, action)) return state;

    // Client contract check; server vẫn phải kiểm tra authorization.
    if (action.items.some(
      item => item.workspaceId !== state.context!.workspaceId,
    )) {
      return {
        ...state,
        status: 'failed',
        activeRequestId: null,
        error: 'Phản hồi sai workspace.',
      };
    }
    return {
      ...state,
      items: action.items.map(item => ({ ...item })),
      status: 'ready',
      activeRequestId: null,
      error: null,
    };
  }),

  on(SearchApiActions.failed, (
    state, action,
  ): SearchState => {
    if (!acceptsResult(state, action)) return state;
    return {
      ...state,
      status: 'failed',
      activeRequestId: null,
      error: action.message,
    };
  }),
);
```

**Điều DevTools phải cho thấy:**

1. Khi `Submitted(r2)` được chấp nhận, diff đổi `query`, `activeRequestId`, có thể thay `items` và `status`.
2. Khi `Succeeded(r2)` đến, diff đổi `status='ready'`, `items=[A02]`, `activeRequestId=null`.
3. Khi `Succeeded(r1)` đến sau, reducer trả **chính `state` cũ**. Action vẫn có trong log, nhưng **không có state change do reducer này**.
4. Khi `Context Changed(W-B,8)`, diff xóa query/items/error và thay context trong **một transition**, không để W-A items dưới W-B.

NgRx DevTools cho biết điều reducer làm, không tự đánh giá logic đó có đúng hay không. Để khẳng định stale result phải bị bỏ, ta cần **đặc tả và test** bên cạnh việc quan sát history.

## 11. Selectors và Signal: từ state diff tới giao diện Angular

```ts
// search.selectors.ts
import { createFeature, createSelector } from '@ngrx/store';
import { searchReducer } from './search.reducer';
import type {
  SearchItem,
  SearchStatus,
  WorkspaceContext,
} from './search.model';

export const searchFeature = createFeature({
  name: 'search',
  reducer: searchReducer,
});

export interface SearchVm {
  readonly context: WorkspaceContext | null;
  readonly query: string;
  readonly items: readonly SearchItem[];
  readonly status: SearchStatus;
  readonly error: string | null;
}

export const selectSearchVm = createSelector(
  searchFeature.selectContext,
  searchFeature.selectQuery,
  searchFeature.selectItems,
  searchFeature.selectStatus,
  searchFeature.selectError,
  (context, query, items, status, error): SearchVm => ({
    context, query, items, status, error,
  }),
);

export const selectReadyCount = createSelector(
  searchFeature.selectStatus,
  searchFeature.selectItems,
  (status, items) => status === 'ready' ? items.length : 0,
);
```

Một component có thể đọc `store.selectSignal(selectSearchVm)`. Khi reducer trả cùng state cho stale action, selectors dựa trên cùng input references thường không cần tạo result mới. Nhưng **không khẳng định mỗi action đều khiến component render lại**: action history là một luồng, selector/Signal emissions và Angular change detection là những luồng liên quan nhưng **khác nhau**.

### Sự khác nhau giữa `status=ready,items=[]` và `status=idle,items=[]`

DevTools hiển thị cùng mảng rỗng trong cả hai trường hợp, nhưng ý nghĩa không giống:

- `idle`: chưa có request cần hiển thị hoặc đã clear.
- `loading`: request hiện hành đang chờ, mảng rỗng chưa phải kết quả.
- `ready` với `[]`: API đã trả kết quả rỗng hợp lệ.
- `failed`: request hiện hành gặp lỗi, message được hiển thị.

Đừng quan sát riêng `items.length===0` rồi chẩn đoán “API không trả dữ liệu” khi Store đang `loading`.

## 12. HTTP adapter và request ID cho demo

```ts
// search.api.ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { SearchItem } from './search.model';

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(
    workspaceId: string,
    query: string,
  ): Observable<readonly SearchItem[]> {
    const url = '/api/workspaces/' +
      encodeURIComponent(workspaceId) + '/search';
    const params = new HttpParams().set('q', query);
    return this.http.get<readonly SearchItem[]>(url, { params });
  }
}
```

```ts
// request-ids.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestIds {
  private serial = 0;

  next(): string {
    return 'req-' + (++this.serial);
  }
}
```

Demo dùng counter ở một root owner duy nhất; có thể tạo mã `r1`/`r2` trong test trực tiếp. Trong ứng dụng multi-tab hoặc nhiều owner, cần chính sách định danh rộng hơn (ví dụ ID có namespace/session). **Không lấy `Date.now()` một mình làm bằng chứng duy nhất về tính duy nhất**.

### Phân biệt request ID và server version

`requestId` giúp liên kết một action với GET client đã gửi. Nó **không** chứng minh dữ liệu là phiên bản mới nhất trên server, không xác nhận quyền workspace và không làm server undo một POST đã commit. Để phát hiện lost update khi ghi, cần version/ETag và hợp đồng server.

## 13. Functional Effect: có cả lệnh tìm và tín hiệu hủy

Effect phải thể hiện đúng semantics:

- `Submitted` **được reducer chấp nhận** mới khởi động GET.
- `Submitted` trùng query khi còn loading không được hủy GET đang chạy.
- `Submitted` hợp lệ mới hơn sẽ hủy GET cũ (latest wins).
- `Cleared` hoặc thay context thực sự phải hủy GET pending dù không có request mới.
- GET lỗi sinh `Failed` cho đúng correlation metadata; outer Effect vẫn tiếp tục.

```ts
// search.effects.ts
import { inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  EMPTY,
  catchError,
  distinctUntilChanged,
  filter,
  map,
  merge,
  of,
  switchMap,
} from 'rxjs';
import { SearchApi } from './search.api';
import { sameContext } from './search.model';
import { SearchApiActions, SearchPageActions, SessionActions }
  from './search.actions';
import { searchFeature } from './search.selectors';

type Command =
  | {
      readonly kind: 'run';
      readonly requestId: string;
      readonly workspaceId: string;
      readonly generation: number;
      readonly query: string;
    }
  | { readonly kind: 'cancel' };

export const searchEffect = createEffect(
  (
    actions$ = inject(Actions),
    store = inject(Store),
    api = inject(SearchApi),
  ) => {
    const run$ = actions$.pipe(
      ofType(SearchPageActions.submitted),
      // NgRx đã xử lý reducer trước khi Effects nhận action.
      concatLatestFrom(() =>
        store.select(searchFeature.selectSearchState),
      ),
      filter(([action, state]) =>
        state.context !== null &&
        state.status === 'loading' &&
        state.activeRequestId === action.requestId &&
        state.context.workspaceId === action.workspaceId &&
        state.context.generation === action.generation,
      ),
      map(([, state]): Command => ({
        kind: 'run',
        workspaceId: state.context!.workspaceId,
        generation: state.context!.generation,
        requestId: state.activeRequestId!,
        query: state.query,
      })),
    );

    const clear$ = actions$.pipe(
      ofType(SearchPageActions.cleared),
      map((): Command => ({ kind: 'cancel' })),
    );

    const changeContext$ = actions$.pipe(
      ofType(SessionActions.contextChanged),
      // Không hủy GET bởi event context trùng (reducer no-op).
      distinctUntilChanged((a, b) =>
        sameContext(a.context, b.context),
      ),
      map((): Command => ({ kind: 'cancel' })),
    );

    return merge(run$, clear$, changeContext$).pipe(
      switchMap(command => {
        if (command.kind === 'cancel') return EMPTY;

        const { requestId, workspaceId, generation, query } = command;
        return api.search(workspaceId, query).pipe(
          map(items => SearchApiActions.succeeded({
            requestId, workspaceId, generation, query, items,
          })),
          // Catch lỗi BÊN TRONG inner: Effect còn sống cho tìm kiếm sau.
          catchError(() => of(SearchApiActions.failed({
            requestId, workspaceId, generation, query,
            message: 'Không thể tải kết quả.',
          }))),
        );
      }),
    );
  },
  { functional: true },
);
```

### Điểm rất dễ chẩn đoán sai

`Submitted(r2)` khi đang tìm **cùng query** có thể xuất hiện trong DevTools nhưng reducer trả state cũ, nên **Effect phải lọc r2 trước `switchMap`**. Nếu Effect vẫn chạy r2, nó có thể unsubscribe GET r1, trong khi reducer giữ `activeRequestId=r1`; lúc ấy màn hình bị kẹt loading. DevTools sẽ cho thấy `Submitted(r2)` **không có state diff**, nhưng điều đó **không tự chứng minh** Effect đã bỏ qua action. Muốn xác nhận phải kết hợp HTTP test/instrumentation.

### Vì sao `Context Changed` trùng cần được xử lý?

Session Coordinator đôi khi phát lại cùng `{workspaceId:'W-A',generation:7}` bằng một object mới. Reducer no-op; nếu Effect hủy mọi event `Context Changed` vô điều kiện, GET hiện hành bị hủy nhưng state vẫn loading. `distinctUntilChanged(sameContext)` giới hạn tín hiệu cancel khi **giá trị context thực sự đổi** trong chuỗi event đã quan sát. Hợp đồng ngữ cảnh yêu cầu generation đổi khi phiên/scope thực sự thay.

## 14. Component chỉ dispatch intent, không ghi kết quả HTTP

```ts
// search-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Store } from '@ngrx/store';
import { RequestIds } from './request-ids';
import { SearchPageActions } from './search.actions';
import { normalizeQuery } from './search.model';
import { selectSearchVm } from './search.selectors';

@Component({
  selector: 'app-search-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm().context; as context) {
      <p>Workspace {{ context.workspaceId }}</p>
      <form (submit)="submit($event)">
        <label for="query">Tìm tài liệu</label>
        <input id="query" [formControl]="draft" />
        <button type="submit">Tìm</button>
        <button type="button" (click)="clear()">Xóa kết quả</button>
      </form>

      @switch (vm().status) {
        @case ('idle') { <p>Chưa tìm.</p> }
        @case ('loading') { <p>Đang tìm "{{ vm().query }}"...</p> }
        @case ('failed') { <p role="alert">{{ vm().error }}</p> }
        @case ('ready') {
          @if (vm().items.length === 0) {
            <p>Không có tài liệu phù hợp.</p>
          } @else {
            <ul>
              @for (item of vm().items; track item.id) {
                <li>{{ item.title }}</li>
              }
            </ul>
          }
        }
      }
    } @else {
      <p>Chưa có workspace.</p>
    }
  `,
})
export class SearchPageComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIds);

  readonly draft = new FormControl('', { nonNullable: true });
  readonly vm = this.store.selectSignal(selectSearchVm);

  submit(event: Event): void {
    event.preventDefault();
    const context = this.vm().context;
    if (!context) return;
    const query = normalizeQuery(this.draft.value);
    if (!query) return;

    this.store.dispatch(SearchPageActions.submitted({
      workspaceId: context.workspaceId,
      generation: context.generation,
      requestId: this.ids.next(),
      query,
    }));
  }

  clear(): void {
    this.draft.setValue('');
    this.store.dispatch(SearchPageActions.cleared());
  }
}
```

Đây là bản demo tập trung vào chẩn đoán action/state. Trong sản phẩm nhiều workspace, bản nháp `FormControl` của workspace cũ cần được reset khi context/generation đổi (kể cả khi query đã áp dụng đều rỗng). Đây là lifecycle **cục bộ component**, không tự xuất hiện trong NgRx DevTools nếu FormControl không phải state của Store.

**Điều nên nhìn trong action history:** click submit → `[Search Page] Submitted` → khi HTTP kết thúc, `[Search API] Succeeded/Failed`. Không có action “component tự đổi items” vì quyền commit thuộc reducer.

## 15. Quy trình quan sát một chuỗi action trong Redux DevTools

Với ứng dụng đã kết nối instrumentation:

1. Mở giao diện Redux DevTools và chọn instance tên `Reactive Search Lab (dev)` (nếu có nhiều cửa sổ/app).
2. Đặt lại danh sách action trong công cụ **nếu cần** để dễ đọc buổi chẩn đoán; hành động xóa lịch sử trong công cụ không đồng nghĩa reset state nghiệp vụ.
3. Đảm bảo demo có context `W-A/7` từ Session Coordinator.
4. Gửi query `angular`, ghi nhận action `Submitted` có `requestId` của lượt đó.
5. Trước khi GET trả về, gửi query `rxjs` với ID khác.
6. Chọn một action trong danh sách, mở phần **Action** để kiểm tra payload.
7. Chuyển sang **State/Tree/Raw** để thấy snapshot sau action, và **Diff** nếu extension hỗ trợ.
8. So state của hai action liên tiếp. Chú ý `activeRequestId`, `status`, `query` và `items`.
9. Chuyển workspace, quan sát action `Context Changed` và phần dữ liệu được xóa.
10. Sau khi có phát hiện, tạo test dùng action và thứ tự response tương ứng; không dùng DevTools thay cho assertion.

**Tên panel khác nhau theo phiên bản:** giao diện có thể dùng `Action`, `State`, `Diff`, `Trace` hoặc bố trí khác. Chức năng cần tìm vẫn là **hành động đã phát** và **snapshot/diff sau reducer**.

### Nên ghi gì trong biên bản chẩn đoán?

```text
Màn hình: Search Page
Scope: W-A / generation 7
Thao tác: submit angular -> submit rxjs -> đổi W-B
Action cuối trước lỗi: [Search API] Succeeded
Request ID của action: r1
Request active ngay trước action: r2 (hoặc null khi r2 ready)
Expected: stale r1 no-op
Observed state diff: ...
Network: request r1 canceled? yes/no/unknown
UI: branch ready/loading/failed nào đang hiển thị?
Reproduction: test case + dữ liệu giả tương ứng
```

Không đưa access token, email người dùng, raw query riêng tư hoặc response có dữ liệu cá nhân vào báo cáo mặc định.

## 16. Cách đọc action payload mà không nhầm metadata

Một action dự kiến:

```json
{
  "type": "[Search Page] Submitted",
  "workspaceId": "W-A",
  "generation": 7,
  "requestId": "r2",
  "query": "rxjs"
}
```

**Các câu hỏi nên hỏi khi nhìn action:**

- `type` có đúng nguồn và ý nghĩa sự kiện không?
- `workspaceId`/`generation` có thuộc context hiện hành không?
- `requestId` có trùng request đang active trong state ngay sau reducer không?
- `query` là query **đã submit**, hay một FormControl value mới chưa được chấp nhận?
- Với `Succeeded`, danh sách `items` có thuộc workspace được nêu không?
- Với `Failed`, message là thông báo miền nghiệp vụ đã chuẩn hóa hay raw HTTP exception chứa thông tin không nên lộ?

**Request ID không cần tăng theo từ điển**. Hai ID có thể là UUID; việc “mới hơn” được quyết định bởi **request đang active trong Store**, không phải string `r9` lớn/nhỏ hơn `r10`.

### Payload có thể không chứa mọi thứ

Một action `[Search Page] Cleared` không cần gửi cả `SearchState` vào payload: reducer đã có state hiện hành. Nếu action payload phải chứa toàn bộ state rồi reducer chép nó vào Store, thiết kế có thể đã mở quyền ghi tùy ý cho UI và làm lịch sử khó hiểu.

## 17. Cách đọc state diff: trường nào được thay, trường nào không?

Từ state:

```json
{
  "search": {
    "context": { "workspaceId": "W-A", "generation": 7 },
    "query": "angular",
    "items": [],
    "status": "loading",
    "activeRequestId": "r1",
    "error": null
  }
}
```

Sau `Submitted(r2,'rxjs')` reducer tạo:

```json
{
  "search": {
    "context": { "workspaceId": "W-A", "generation": 7 },
    "query": "rxjs",
    "items": [],
    "status": "loading",
    "activeRequestId": "r2",
    "error": null
  }
}
```

**Diff nghiệp vụ mong đợi:**

| Field | Trước | Sau | Nhận xét |
| --- | --- | --- | --- |
| `search.query` | `angular` | `rxjs` | User đã đổi ý định tìm kiếm. |
| `search.activeRequestId` | `r1` | `r2` | r2 sở hữu quyền commit. |
| `search.status` | `loading` | `loading` | Không có nghĩa reducer không làm gì. |
| `search.context` | W-A/7 | W-A/7 | Context không thay. |
| `search.items` | `[]` | `[]` | Nội dung nhìn giống nhau, nhưng reducer có thể tạo mảng mới. |
| `search.error` | `null` | `null` | Không có lỗi nào cần hiển thị. |

Nếu dùng **diff theo giá trị**, một field như `items` có thể không hiện khi hai mảng đều rỗng, dù reference của array đã được thay. Ngược lại, selector/Signal thường dựa trên reference của input. Vì vậy nếu cần chứng minh “clone thừa” hoặc “giữ reference sai”, **test `toBe`/`not.toBe`** sẽ chính xác hơn xem UI diff một mình.

### Chú ý thứ tự xử lý

Action `Submitted` đi qua reducer rồi Effects có thể phát request. Khi bạn chọn action trong history, trạng thái đi kèm thường là snapshot sau reducer đã xử lý action đó. **Không dùng state sau success của r2 để suy rằng reducer không từng ở loading r2**; hãy chọn đúng action và nhìn từng transition.

## 18. Khi action xuất hiện nhưng state không thay đổi

Đây là tình huống rất quan trọng, và **không nhất thiết là bug**.

Ví dụ: user submit `angular` khi `angular` đang loading. Reducer của demo có guard:

```ts
if (state.status === 'loading' && state.query === query) {
  return state;
}
```

DevTools có thể hiển thị:

```text
[Search Page] Submitted  r1 / angular   -> loading(r1)
[Search Page] Submitted  r2 / angular   -> NO STATE DIFF
```

Ý nghĩa đúng: một **ý định trùng** đã được dispatch, nhưng reducer chủ động không thay request active. Về mặt chẩn đoán:

- **Action log** xác nhận người dùng hoặc một component đã gửi event.
- **State diff rỗng** xác nhận reducer không làm thay đổi nội dung state; nó không tự chỉ ra reducer có trả cùng reference hay không.
- **HTTP** cần xác minh riêng: Effect **không được hủy r1** chỉ vì nó nhìn thấy r2.

### Các nguyên nhân khác của no-op

| Action | Vì sao có thể no-op? | Cách phân biệt |
| --- | --- | --- |
| `Submitted` trùng query đang loading | Guard ngăn request trùng. | Xem `query`, `status`, `activeRequestId`. |
| `Succeeded(r1)` sau r2 | Response không còn thuộc lượt hiện hành. | So `requestId`/context/result. |
| `Failed(r1)` sau logout | Session generation đã đổi. | Xem `context` sau logout. |
| `Context Changed` cùng context | Không có thay đổi ngữ cảnh thực. | So workspace + generation. |
| Action không có handler trong reducer này | Reducer không liên quan tới event. | Kiểm tra feature ownership và action handlers. |
| Reducer có bug return state cũ | Không thực hiện transition cần thiết. | Unit test với expected state sau action. |

**Không xóa các action no-op khỏi history để “giảm nhiễu” trước khi hiểu nguồn gốc.** Tỷ lệ no-op quá cao có thể chỉ ra nút được click nhiều lần, nguồn Observable bị subscribe trùng, hoặc một Effect phát lệnh lỗi thời.

## 19. Response cũ xuất hiện trong history nhưng state mới vẫn đúng

Giả sử sau `Succeeded(r2)`:

```json
{
  "search": {
    "context": { "workspaceId": "W-A", "generation": 7 },
    "query": "rxjs",
    "items": [
      { "id": "A02", "workspaceId": "W-A", "title": "RxJS trong Angular" }
    ],
    "status": "ready",
    "activeRequestId": null,
    "error": null
  }
}
```

Một producer cache cũ dispatch:

```json
{
  "type": "[Search API] Succeeded",
  "workspaceId": "W-A",
  "generation": 7,
  "requestId": "r1",
  "query": "angular",
  "items": [
    { "id": "A01", "workspaceId": "W-A", "title": "Angular Signals" }
  ]
}
```

Vì `status` đã là `ready` và `activeRequestId` không còn `r1`, reducer trả state cũ. **Action xuất hiện, state không đổi: đây là kết quả mong đợi.**

### Một phản ví dụ nguy hiểm

Nếu reducer luôn ghi:

```ts
on(SearchApiActions.succeeded, (state, { items }) => ({
  ...state,
  items,
  status: 'ready',
}))
```

thì DevTools sẽ cho thấy `Succeeded(r1)` xuất hiện sau r2 và `items` chuyển từ A02 sang A01. Đây là bằng chứng rõ ràng về **stale response overwrite** ở reducer.

**Cách sửa:** xác minh correlation metadata ở điểm commit. Không sửa bằng `setTimeout` tăng delay hoặc bằng cách ẩn A01 trong template; hai cách ấy không ngăn state nguồn bị ghi sai.

## 20. Phân biệt lỗi outcome stale và outcome thật

Một `Failed(r1)` muộn không được thay `status` của r2 thành failed. Trong DevTools:

```text
Submitted(r1, angular)   -> loading(r1)
Submitted(r2, rxjs)      -> loading(r2)
Failed(r1, HTTP 503)     -> NO STATE DIFF
Succeeded(r2, [A02])     -> ready([A02])
```

Ngược lại, nếu request active r2 thật sự lỗi:

```text
Submitted(r2, rxjs)      -> loading(r2)
Failed(r2, generic error)-> failed, activeRequestId=null
```

Chọn đúng action `Failed` và quan sát **ID**, không chỉ đọc message. Nếu hai failure có cùng chuỗi “Không thể tải kết quả”, chỉ message sẽ không đủ để liên kết lỗi với request nào.

### Vì sao cần `catchError` trong inner Effect?

Một pipeline sai:

```ts
// Pseudocode: catchError ở ngoài switchMap có thể làm outer Effects
// kết thúc sau lần lỗi đầu nếu không có cơ chế resubscribe được thiết kế.
trigger$.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of(failureAction)),
);
```

Cách an toàn cho workflow tìm kiếm nhiều lần là bắt lỗi **bên trong mỗi inner request**, đổi nó thành `Failed(requestId,...)`, để outer subscription tiếp tục nhận `Submitted` mới. Test HTTP có thể chứng minh r1 lỗi rồi r2 thành công.

## 21. Hủy request trong RxJS có thể **không tạo action**

Khi `switchMap` nhận run r2, nó unsubscribe inner GET của r1. **Không có mặc định một action `HTTP Canceled(r1)`** được dispatch chỉ vì subscription bị hủy.

Vì thế một trace như sau là **hợp lệ**:

```text
[Search Page] Submitted(r1)
[Search Page] Submitted(r2)
[Search API] Succeeded(r2)
```

Không thấy `Succeeded(r1)` hoặc `Failed(r1)` có thể đơn giản vì request r1 đã bị hủy trước khi HTTP phát kết quả. **Nhưng không thấy action không đủ chứng minh transport đã bị hủy**: Effect có thể lọc result, một source có thể fail âm thầm hoặc developer đã không dispatch action.

### Muốn chứng minh cancellation cần gì?

- Trong test Angular: `HttpTestingController`, `requestA.cancelled===true`.
- Với RxJS stream tự tạo: `TestScheduler.expectSubscriptions` để xác nhận inner unsubscribe.
- Với `fetch` tự tạo: kiểm tra `AbortSignal` và teardown.
- Trong browser Network: xem dấu hiệu request bị cancel/aborted, đồng thời biết browser/caching/proxy có thể diễn giải khác nhau.

Không ghi một action “Canceled” giả từ reducer chỉ để thỏa mãn mong đợi DevTools. Nếu nghiệp vụ **cần** lưu việc cancel vào state, hãy thiết kế action/transition thực sự có semantics, owner và correlation rõ, rồi test riêng.

## 22. Bổ sung diagnostic hooks mà không làm sai state

Trong development, có thể gắn `defer` và `finalize` để xem khi nào mỗi inner **được subscribe** và khi nào subscription kết thúc. **Không nên dùng chúng để vô điều kiện ghi state business**.

```ts
// search.diagnostics.ts — adapter phát triển, không dùng dữ liệu thật nhạy cảm.
export interface SearchDiagnostics {
  started(requestId: string): void;
  finalized(requestId: string): void;
}

export class DevSearchDiagnostics implements SearchDiagnostics {
  started(requestId: string): void {
    console.debug('[search:start]', requestId);
  }

  finalized(requestId: string): void {
    console.debug('[search:finalize]', requestId);
  }
}
```

```ts
// Thay nhánh API trong Effect ở phần 13, khi đã inject diagnostics
// và đang có requestId, workspaceId, generation, query trong scope.
import { defer, finalize } from 'rxjs';

return defer(() => {
  diagnostics.started(requestId);
  return api.search(workspaceId, query);
}).pipe(
  map(items => SearchApiActions.succeeded({
    requestId, workspaceId, generation, query, items,
  })),
  catchError(() => of(SearchApiActions.failed({
    requestId, workspaceId, generation, query,
    message: 'Không thể tải kết quả.',
  }))),
  finalize(() => diagnostics.finalized(requestId)),
);
```

`SearchDiagnostics` có thể được cung cấp qua một `InjectionToken`/service development, rồi inject khi tạo Effect; `diagnostics` trong snippet là instance đó, **không phải global có sẵn**. `defer` gọi `started` tại thời điểm subscribe, khác với `tap(next)` vốn chỉ quan sát **lúc API phát dữ liệu**. `finalize` chạy vì **complete, error hoặc unsubscribe**: nó **không tự phân biệt** canceled với request thành công. Nếu cần reason, đặt outcome flag theo response/error và chốt lý do từ owner phù hợp; tránh suy đoán “finalized nghĩa là canceled”.

### Cẩn trọng với callback diagnostics

`console.debug`, `performance.mark` hoặc log tùy ý cũng có overhead và có thể chứa PII. Dùng DI adapter phát triển/test và chỉ ghi correlation ID không nhạy cảm; không tự động log full action/state hoặc HTTP body vào production analytics.

## 23. Time travel: tua **state**, không tua lại thế giới bên ngoài

Redux DevTools có thể hỗ trợ chọn action cũ, nhảy giữa snapshot, tạm bỏ qua action, replay hoặc import/export lịch sử. Chi tiết thao tác phụ thuộc phiên bản và cấu hình.

**Sử dụng đúng:** chọn điểm trước action nghi vấn → đọc state → chọn ngay sau action → so diff → đưa cùng state/action vào unit test.

**Giới hạn quan trọng:**

- Quay state về `loading(r1)` **không gửi lại HTTP GET r1** một cách đáng tin cậy.
- Nhảy lùi sau POST **không hoàn tác giao dịch server**.
- Timer, WebSocket, browser storage và các subscription ngoài Store không tự quay ngược thời gian.
- Session thật đã chuyển W-A → W-B, nhưng DevTools tua state W-A có thể khiến UI tạm không nhất quán với quyền/session/network hiện hành.
- Effect/instrumentation có hành vi riêng khi nhận lệnh DevTools theo version. Không coi replay là khởi động lại toàn ứng dụng từ trạng thái sạch.

Time travel đặc biệt có ích khi bug **nằm ở reducer thuần**: một action đổi field sai, context reset thiếu nhánh, hoặc action no-op làm tạo reference mới không cần thiết. Với race HTTP, dùng history để lập giả thuyết rồi dùng test xác định để xác minh.

Không import/export history chứa token, dữ liệu khách hàng, query riêng tư. Hãy dùng dữ liệu giả hoặc dữ liệu đã được cho phép để chẩn đoán.

## 24. Giới hạn history: `maxAge` không phải event store bền vững

`maxAge:25` giới hạn lượng history giữ lại (cơ chế snapshot/initial metadata cụ thể thay đổi theo phiên bản). Khi có 1.000 action, người dùng có thể chỉ thấy phần cuối; nguyên nhân ban đầu đã tác động state nhưng không còn nằm trong action list.

**Đừng đặt `maxAge:10000` vô hạn để “khỏi mất log”.** Với state lớn, chi phí giữ snapshot, serialize payload, diff và trace có thể chiếm CPU/memory. Chọn cửa sổ đủ để tái hiện lỗi, giảm payload và thiết kế telemetry production riêng nếu phải theo dõi lâu dài.

Một ứng dụng chậm khi extension đang thu history **không tự chứng minh NgRx Store chậm**. Khi benchmark, dùng cùng kịch bản nhưng so thêm cấu hình không instrumentation và phân biệt development build với production build.

## 25. Phân biệt action history và số request thật

Trace:

```text
[Search Page] Submitted(r1)
[Search Page] Submitted(r1)      // action lặp
[Search Page] Submitted(r1)      // action lặp
[Search Page] Submitted(r2)
[Search API] Succeeded(r2)
```

có thể do người dùng click nhiều lần, form submit và button click cùng dispatch, source event được subscribe trùng, Signal effect gây vòng phản hồi, hoặc logic retry sai cách. History cho biết **có ba action r1**, nhưng không chứng minh đã mở ba GET. Reducer có thể no-op những action trùng và Effect phải gate trước `switchMap`.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `submittedActionCount` | Số ý định được dispatch, kể cả bị từ chối. |
| `acceptedRequestCount` | Số lượt logic reducer chấp nhận và đặt active. |
| `httpAttemptCount` | Số HTTP subscriptions, có thể nhiều hơn logical requests do retry. |
| `resultActionCount` | Số actions outcome, kể cả stale. |
| `committedResultCount` | Số result thực sự tạo transition trong Store. |
| `renderCount` | Số lần Angular view được kiểm tra; không đồng nhất số action. |

**Mỗi con số có mẫu số khác nhau.** Nếu đang debug một nút gửi action lặp, xác định action lặp được chấp nhận hay no-op trước khi kết luận HTTP hoặc change detection bị chạy lặp.

## 26. Tách độ trễ HTTP, reducer, selector và render

```text
User intent
  ├─> dispatch / action creation
  ├─> reducer / Store update
  ├─> Effect mở HTTP
  ├─> network + server processing
  ├─> response / success action
  ├─> selector / computed recomputation
  └─> Angular change detection / DOM render
```

Một hành động mất 500 ms để hiện lên màn hình **không có nghĩa reducer mất 500 ms**. Nguồn chứng cứ:

- Redux DevTools: action làm field nào đổi.
- Network: request/response waterfall, caching, tải xuống.
- Angular DevTools Profiler: component và change detection.
- Browser Performance: main-thread tasks, scripting/layout/painting.
- Unit benchmark: selector/reducer với fixture đại diện.

### Ví dụ browser performance marks

```ts
// Minh họa instrumentation development, không ghi query cá nhân.
performance.mark('search:req-1:submit');

// Ở callback response hoặc HTTP interceptor đã được thiết kế:
performance.mark('search:req-1:response');
performance.measure(
  'search:req-1:client-wait',
  'search:req-1:submit',
  'search:req-1:response',
);
```

Đây là **thời gian từ submit đến nhận response**, bao gồm scheduling và mạng, **không phải riêng reducer hay render**. Với code thật, dùng request ID thật trong scope an toàn và dọn entries khi không cần bằng `performance.clearMarks`/`clearMeasures`. Muốn đo render phải có điểm mốc sau khi Angular đã hoàn tất rendering theo đúng phiên bản/testing API.

## 27. Memoized selectors: state diff không đồng nghĩa mọi selector chạy lại

NgRx selectors có memoization theo input references. Một selector chỉ phụ thuộc `items` có thể reuse kết quả nếu reducer giữ cùng `items` reference; selector phụ thuộc `status` cũng có thể tính lại nếu status đổi.

```ts
// search.more-selectors.ts
import { createSelector } from '@ngrx/store';
import { searchFeature } from './search.selectors';

export const selectTitles = createSelector(
  searchFeature.selectItems,
  items => items.map(item => item.title),
);

export const selectVisibleCount = createSelector(
  searchFeature.selectStatus,
  searchFeature.selectItems,
  (status, items) => status === 'ready' ? items.length : 0,
);
```

Nếu reducer tạo `items:[]` mới dù mảng cũ cũng rỗng, selector `selectTitles` có thể tính lại vì reference đổi. Với dữ liệu lớn, tối ưu có chủ đích:

- Giữ reference nhánh không đổi; không clone toàn entity collection chỉ vì filter đổi.
- Tách selector theo dependencies chính xác.
- Không mutate mảng input trong selector projector bằng `sort()`/`push()`.
- Dùng `@for (...; track item.id)` với key ổn định.
- Đo trước khi “tối ưu”: `map` vài phần tử không nhất thiết là nút thắt hiệu năng.

## 28. Test selector identity thay vì suy từ Diff panel

```ts
// search.selectors.spec.ts
import {
  CONTEXT_A,
  INITIAL_SEARCH_STATE,
  ITEM_A2,
} from './search.model';
import {
  selectReadyCount,
  selectSearchVm,
} from './search.selectors';

describe('search selector memoization', () => {
  it('cùng input references cho cùng VM reference', () => {
    const root = { search: INITIAL_SEARCH_STATE };
    const first = selectSearchVm(root);
    const second = selectSearchVm(root);
    expect(second).toBe(first);
  });

  it('ready có kết quả, loading chưa phải ready', () => {
    const ready = {
      search: {
        ...INITIAL_SEARCH_STATE,
        context: CONTEXT_A,
        query: 'rxjs',
        items: [ITEM_A2],
        status: 'ready' as const,
      },
    };
    expect(selectReadyCount(ready)).toBe(1);

    const loading = {
      search: {
        ...ready.search,
        status: 'loading' as const,
        activeRequestId: 'r3',
      },
    };
    expect(selectReadyCount(loading)).toBe(0);
    expect(selectSearchVm(loading).status).toBe('loading');
  });
});
```

`toBe` kiểm tra memoization theo reference, **không chứng minh reducer không mutate input**. Một reducer sửa object in-place nhưng giữ reference có thể khiến selector trả giá trị memoized cũ. Kết hợp test reducer immutable, selector correctness và kiểm tra identity.

## 29. Angular DevTools: nhiều action không đồng nghĩa nhiều render thừa

Một `Submitted` hợp lệ đưa status sang loading; Signal trong component nhận state mới và Angular render nhánh loading. Khi `Succeeded` tới, UI render lại nhánh ready. **Hai lượt update này có thể hoàn toàn hợp lệ.**

Ngược lại, hàng loạt action no-op vẫn hiển thị trong Redux DevTools nhưng có thể không làm selector phát giá trị mới hay view render thêm.

Nên dùng Angular DevTools để hỏi:

- Component nào được check nhiều lần?
- Change detection mất thời gian ở component/list nào?
- Template có gọi phép tính nặng thay vì dùng `computed`/selector?
- `@for` có track bằng key ổn định không?
- Có nhiều subscription ghi vào cùng local state, gây update lặp?

**Redux DevTools không phải profiler DOM.** Cần kết hợp action trace với Angular DevTools/Performance, không đoán số render từ số action.

## 30. SignalStore và ứng dụng kết hợp NgRx Store

Một kiến trúc có thể dùng NgRx Store global cho entities/workspace, Effects cho HTTP, SignalStore component-scoped cho draft/filter, Angular `computed` cho dữ liệu dẫn xuất.

Nếu Redux DevTools cho thấy `Succeeded` đã ghi NgRx Store đúng nhưng UI sai:

1. Component có đọc đúng selector của Store này không?
2. SignalStore cục bộ có đang giữ **bản sao writable** của danh sách cũ không?
3. Một `effect` có đồng bộ hai chiều/thiếu cleanup khi đổi route không?
4. Form draft có chưa reset theo workspace/generation?
5. `toSignal` hoặc `AsyncPipe` có làm subscribe Observable lạnh nhiều lần không?

**NgRx Store DevTools không mặc nhiên quan sát mọi writable Signal/SignalStore.** Khả năng instrumentation của các gói interop phụ thuộc phiên bản và plugin đã đăng ký. Thiết kế một **nguồn sự thật** cho dữ liệu chung, tránh hai Store độc lập cùng có quyền ghi không rõ owner.

### Có cần dispatch mỗi ký tự form cho DevTools?

Không. Nếu query mới chỉ là **draft cục bộ**, log mọi phím vào global action history có thể tăng overhead và gây nhiễu. Dispatch ở boundary có nghĩa nghiệp vụ: submit, debounce hợp lệ hoặc khi cần share state. Chọn data flow đúng trước rồi mới chọn cách quan sát.

## 31. Chi phí instrumentation và các tùy chọn DevTools

| Cấu hình | Tác dụng thường gặp | Lưu ý |
| --- | --- | --- |
| `name` | Phân biệt instance. | Không chèn PII. |
| `maxAge` | Giới hạn history. | Snapshot nhiều và lớn tăng memory cost. |
| `autoPause` | Giảm overhead khi DevTools không được dùng nếu version hỗ trợ. | Không coi là bảo mật. |
| `trace` | Ghi stack trace khi dispatch nếu hỗ trợ. | CPU overhead và lộ tên code nội bộ. |
| `traceLimit` | Giới hạn stack depth khi `trace` được bật. | Tránh đặt quá lớn. |
| `logOnly` | Hạn chế thao tác tương tác theo config. | Không tự ẩn dữ liệu action/state. |
| `serialize` / sanitizers | Điều khiển dạng payload được ghi tới instrumentation ở phiên bản hỗ trợ. | Kiểm tra cụ thể version; không thay backend auth. |
| Chỉ instrument development | Không phân phối cơ chế log development ở production. | Production telemetry phải được thiết kế riêng. |

Muốn đo overhead của `trace:true`, so cùng workflow với trace tắt/bật trong cùng loại build, và thêm baseline không instrumentation. **Không so dev build với production build** như thể chỉ khác một biến duy nhất: source maps, optimizations và checks cũng khác.

## 32. Khi không thấy action: checklist theo thứ tự

Nếu không thấy `[Search Page] Submitted` trong Redux DevTools, trước khi sửa reducer hãy kiểm tra:

1. **Đã chọn đúng app instance?** Nhiều tab hoặc nhiều ứng dụng có thể xuất hiện trong extension.
2. **Instrumentation đã đăng ký chưa?** `provideStoreDevtools` có nằm trong providers development thực tế?
3. **`isDevMode()` hiện tại là gì?** Production build thường bỏ provider theo cấu hình ở phần 5.
4. **App có sử dụng NgRx Store này không?** Một component chỉ cập nhật local `signal` sẽ không dispatch action.
5. **Event có đến component không?** Nút disabled, form submit bị chặn, handler không gắn.
6. **Store có được đăng ký đúng không?** Root `provideStore`, feature registration/lazy route đúng scope.
7. **Action đã được dispatch rồi nhưng bị lọc chỉ trong Effect?** Lọc trong Effect không xóa event khỏi Store action history đã dispatch.
8. **History có đủ dài không?** `maxAge` có thể loại action cũ.
9. **Có nhiều NgRx Store/provideStoreDevtools đăng ký nhầm?** Kiểm tra cấu trúc providers, tránh duplicate.
10. **Browser extension có cho phép kết nối?** Kiểm tra cấu hình browser/profile hoặc extension version.

**Lưu ý:** nếu action không xuất hiện ở history, điều đó chưa chứng minh handler không chạy; trước hết xác minh DevTools kết nối và instrumentation đúng. Có thể tạm dùng spy/`store.dispatch` trong test component, nhưng đừng để debug logs không cần thiết ở production.

## 33. Khi action lặp: xem source, không chỉ tắt logging

Các nguyên nhân phổ biến:

- Đăng ký cùng một Effect hai lần (ví dụ ở root và lazy route khi scope không được thiết kế đúng).
- Gọi `subscribe()` nhiều lần lên Observable lạnh, làm lặp HTTP hoặc side effect.
- Template gọi method dispatch action trong biểu thức được đánh giá lại.
- Lắng nghe `form.valueChanges` và đồng thời dispatch ở `submit` mà không có policy.
- Một `tap` hoặc `effect` dispatch action rồi đọc lại state khiến vòng phản hồi.
- `catchError`/`retry` được đặt ở tầng có thể dispatch lệnh request mới lặp vô hạn.
- Router event và ngOnInit cùng khởi tạo một action load.

### Chẩn đoán từ DevTools

```text
Submitted(r1) -> loading(r1)
Submitted(r2) -> loading(r2)
Submitted(r3) -> loading(r3)
Succeeded(r3) -> ready
```

Với mỗi action, hỏi: **Ai dispatch?** `Trace` (nếu bật và hỗ trợ) có thể giúp tìm call stack, nhưng RxJS scheduling có thể làm stack không bao gồm toàn bộ hành trình từ sự kiện UI. Đặt debug instrumentation ở source thích hợp hoặc test count subscriptions/requests.

**Không thêm `distinctUntilChanged()` ngẫu nhiên vào mọi stream** để che nguồn phát action trùng. Toán tử phù hợp phải dựa trên **ngữ nghĩa** (query giống nhau trong lúc loading nên no-op, nhưng refresh cùng query sau ready có thể hợp lệ).

## 34. Khi action chậm: có phải reducer làm việc nặng?

Giả sử chuỗi action chạy theo thứ tự đúng nhưng click mất thời gian mới thấy loading. Có thể:

- Reducer đang clone/sort hàng chục nghìn entities đồng bộ.
- Runtime checks/instrumentation serialization tạo overhead lớn ở dev.
- Selector projector recompute danh sách lớn.
- Angular render bảng quá dài mà thiếu virtualization hoặc key ổn định.
- Một handler click chạy logic CPU nặng **trước `dispatch`**.
- Browser main thread bị long task khác chiếm.

### Mẫu kiểm tra có kiểm soát

| Phép đo | Cách làm | Đừng kết luận |
| --- | --- | --- |
| Reducer pure benchmark | Chạy reducer với fixture đại diện, đo nhiều lần, so baseline. | Đây là thời gian network. |
| Selector projector benchmark | Thay đúng input references, đo recomputation. | Một action luôn làm mọi selector chạy. |
| Angular Profiler | Ghi component check/render time. | State diff là số DOM updates. |
| Performance panel | Xác định long tasks và call stacks. | Nguyên nhân là NgRx chỉ vì tên action gần thời điểm đó. |
| Network waterfall | Phân biệt queuing, TTFB, download. | Server đã hoàn tác khi client cancel. |
| DevTools on/off | So hai cấu hình tương đương. | So dev và production build là một biến duy nhất. |

**Ưu tiên xác định đoạn chậm nhất** trước khi thay architecture: đưa toàn state vào một SignalStore mới chỉ để “giảm NgRx overhead” có thể tạo hai nguồn dữ liệu và mất khả năng kiểm tra consistency.

## 35. Bảo mật và quyền riêng tư khi sử dụng DevTools

Action history có thể chứa **nhiều snapshot**. Những gì bạn cho vào action/state không chỉ tồn tại trong component; chúng có thể hiện trên extension, trong bug report JSON hoặc file xuất history.

### Không đưa dữ liệu này vào action/state để tiện debug

- Access token, refresh token, password, API key.
- Session cookie hoặc thông tin xác thực nhạy cảm.
- Dữ liệu tài chính/y tế/cá nhân không cần thiết cho UI.
- Raw response chứa thông tin riêng tư mà người dùng không được phép xem.
- Thông tin tenant/workspace khác đang được bảo vệ bởi server auth.
- Raw query tự do của người dùng nếu có khả năng chứa PII.

**`requestId` không phải credential.** Ghi request ID giả hoặc opaque ID khi được phép có thể giúp correlation, nhưng không coi nó là một khóa truy cập. Khi xuất log, loại/ẩn payload theo chính sách tổ chức và bảo đảm hành động export được phê duyệt.

### Sanitizer không thay cho loại dữ liệu nguồn

Một vài phiên bản Store DevTools hỗ trợ `actionSanitizer` và `stateSanitizer` để chỉnh cách action/state được gửi đến công cụ. Dùng chúng nếu policy yêu cầu, nhưng đây chỉ là **một lớp hạn chế hiển thị**; không tự đảm bảo bí mật đã không lưu ở nơi khác. Quyền với API response phải được server kiểm tra.

### Production observability khác development time travel

Trong production, cần metric/event telemetry được thiết kế:
- Chỉ gửi correlation ID, loại action, status và duration nếu phù hợp chính sách.
- Tổng hợp tỷ lệ lỗi và latency, không gửi toàn state.
- Giới hạn retention, truy cập, sampling.
- Không xuất mọi action của mọi người dùng chỉ để làm “Redux DevTools trên server”.

## 36. Unit test reducer biến trace thành assertion xác định

Đây là bước quan trọng nhất sau khi đã quan sát `Succeeded(r1)` xuất hiện muộn. Gọi reducer thật bằng các actions giống history, assert **state ngay sau từng action**.

```ts
// search.reducer.spec.ts
import {
  CONTEXT_A, CONTEXT_B,
  INITIAL_SEARCH_STATE, ITEM_A1, ITEM_A2,
} from './search.model';
import type { SearchItem, SearchState } from './search.model';
import { searchReducer } from './search.reducer';
import {
  SearchApiActions,
  SearchPageActions,
  SessionActions,
} from './search.actions';

const submit = (id: string, query: string) =>
  SearchPageActions.submitted({
    workspaceId: 'W-A',
    generation: 7,
    requestId: id,
    query,
  });

const succeed = (
  id: string,
  query: string,
  items: readonly SearchItem[],
) => SearchApiActions.succeeded({
  workspaceId: 'W-A',
  generation: 7,
  requestId: id,
  query,
  items,
});

describe('searchReducer trace replay', () => {
  it('stale r1 không được ghi đè kết quả ready của r2', () => {
    let state: SearchState = searchReducer(
      INITIAL_SEARCH_STATE,
      SessionActions.contextChanged({ context: CONTEXT_A }),
    );
    expect(state.status).toBe('idle');

    state = searchReducer(state, submit('r1', 'angular'));
    expect(state.activeRequestId).toBe('r1');
    expect(state.query).toBe('angular');
    expect(state.status).toBe('loading');

    state = searchReducer(state, submit('r2', 'rxjs'));
    expect(state.activeRequestId).toBe('r2');
    expect(state.query).toBe('rxjs');

    const ready = searchReducer(
      state, succeed('r2', 'rxjs', [ITEM_A2]),
    );
    expect(ready.status).toBe('ready');
    expect(ready.items.map(x => x.id)).toEqual(['A02']);
    expect(ready.activeRequestId).toBeNull();

    const afterStale = searchReducer(
      ready, succeed('r1', 'angular', [ITEM_A1]),
    );
    expect(afterStale).toBe(ready); // Chính reference cũ.
    expect(afterStale.items.map(x => x.id)).toEqual(['A02']);
  });

  it('stale failure không khiến lượt r2 thất bại', () => {
    let state = searchReducer(
      INITIAL_SEARCH_STATE,
      SessionActions.contextChanged({ context: CONTEXT_A }),
    );
    state = searchReducer(state, submit('r1', 'angular'));
    state = searchReducer(state, submit('r2', 'rxjs'));

    const before = state;
    const after = searchReducer(state, SearchApiActions.failed({
      workspaceId: 'W-A',
      generation: 7,
      requestId: 'r1',
      query: 'angular',
      message: 'HTTP 503 cũ',
    }));

    expect(after).toBe(before);
    expect(after.status).toBe('loading');
    expect(after.activeRequestId).toBe('r2');
    expect(after.error).toBeNull();
  });

  it('đổi W-A sang W-B reset data trong một transition', () => {
    let state = searchReducer(
      INITIAL_SEARCH_STATE,
      SessionActions.contextChanged({ context: CONTEXT_A }),
    );
    state = searchReducer(state, submit('r1', 'angular'));
    state = searchReducer(state, succeed('r1', 'angular', [ITEM_A1]));
    expect(state.items.length).toBe(1);

    const changed = searchReducer(
      state,
      SessionActions.contextChanged({ context: CONTEXT_B }),
    );
    expect(changed.context).toEqual(CONTEXT_B);
    expect(changed.items).toEqual([]);
    expect(changed.query).toBe('');
    expect(changed.status).toBe('idle');
    expect(changed.activeRequestId).toBeNull();
  });

  it('submit trùng query khi loading là reducer no-op', () => {
    let state = searchReducer(
      INITIAL_SEARCH_STATE,
      SessionActions.contextChanged({ context: CONTEXT_A }),
    );
    state = searchReducer(state, submit('r1', 'angular'));
    const duplicate = searchReducer(
      state, submit('r2', '  angular  '),
    );
    expect(duplicate).toBe(state);
    expect(duplicate.activeRequestId).toBe('r1');
  });
});
```

**Bằng chứng từ test:** action history được chuyển thành tập transition với input và expected output cụ thể. `toBe` chứng minh reducer trả nguyên reference khi action cũ/no-op. Test này **không** chứng minh HTTP bị hủy; đó là trách nhiệm test integration.

## 37. HTTP integration: đúng số GET và hủy request cũ

Ví dụ với Angular `HttpTestingController` kết hợp NgRx Store/Effect thật:

```ts
// search.http.spec.ts
import { provideHttpClient, type HttpRequest } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { searchEffect } from './search.effects';
import { searchReducer } from './search.reducer';
import {
  SearchApiActions,
  SearchPageActions,
  SessionActions,
} from './search.actions';
import { CONTEXT_A, CONTEXT_B, ITEM_A1, ITEM_A2 } from './search.model';
import { searchFeature } from './search.selectors';
import type { SearchState } from './search.model';

const matches = (query: string) =>
  (request: HttpRequest<unknown>) =>
    request.url === '/api/workspaces/W-A/search' &&
    request.params.get('q') === query;

describe('Search real Store + Effect + HTTP', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({ search: searchReducer }),
        provideEffects({ searchEffect }),
      ],
    });
  });

  it('r2 hủy r1; action kết quả r1 từ nơi khác no-op', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let current!: SearchState;
    const sub = store.select(searchFeature.selectSearchState)
      .subscribe(s => { current = s; });

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'angular',
    }));
    const requestA = backend.expectOne(matches('angular'));

    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r2', query: 'rxjs',
    }));
    expect(requestA.cancelled).toBeTrue();
    expect(current.activeRequestId).toBe('r2');

    // Giả lập producer cache khác dispatch outcome cũ.
    const beforeStale = current;
    store.dispatch(SearchApiActions.succeeded({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'angular',
      items: [ITEM_A1],
    }));
    expect(current).toBe(beforeStale);

    const requestB = backend.expectOne(matches('rxjs'));
    requestB.flush([ITEM_A2]);
    expect(current.status).toBe('ready');
    expect(current.items.map(x => x.id)).toEqual(['A02']);

    sub.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });

  it('submit trùng không được hủy GET đang active', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let current!: SearchState;
    const sub = store.select(searchFeature.selectSearchState)
      .subscribe(s => { current = s; });

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'angular',
    }));
    const pending = backend.expectOne(matches('angular'));

    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r2', query: ' angular ',
    }));

    expect(current.activeRequestId).toBe('r1');
    expect(pending.cancelled).toBeFalse();
    backend.expectNone(matches('angular')); // Không có GET thứ hai.

    pending.flush([ITEM_A1]);
    expect(current.status).toBe('ready');
    sub.unsubscribe();
    backend.verify();
  });
});
```

**Test kết hợp hai loại chứng cứ:** `requestA.cancelled` kiểm tra client unsubscribe GET cũ; `current===beforeStale` kiểm tra reducer từ chối result action cũ. Không `flush` một request đã canceled để giả lập HTTP muộn: hãy dispatch action cũ từ producer giả lập hoặc test reducer như phần 36.

Test này không tự khởi động browser Redux DevTools; nó xác minh hành vi mà history dùng để chẩn đoán. Tùy NgRx/Angular testing version, quá trình khởi động Effects trong TestBed có thể cần flush/initialization theo runner; tránh thay bằng `sleep(500)`.

### Ca bổ sung: context trùng phải giữ GET, context khác phải hủy

```ts
// Thêm it(...) này vào cùng describe Search real Store + Effect + HTTP
// ở phía trên để nhận cùng beforeEach providers.
it('context event trùng không hủy GET, đổi scope thật thì hủy', () => {
  const store = TestBed.inject(Store);
  const backend = TestBed.inject(HttpTestingController);
  let current!: SearchState;
  const sub = store.select(searchFeature.selectSearchState)
    .subscribe(s => { current = s; });

  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
  store.dispatch(SearchPageActions.submitted({
    workspaceId: 'W-A', generation: 7,
    requestId: 'r1', query: 'angular',
  }));
  const request = backend.expectOne(matches('angular'));
  const beforeSameContext = current;

  // Object khác reference, nhưng cùng workspace + generation.
  store.dispatch(SessionActions.contextChanged({
    context: { workspaceId: 'W-A', generation: 7 },
  }));
  expect(current).toBe(beforeSameContext);
  expect(request.cancelled).toBeFalse();

  // Chuyển workspace thật, reducer reset, Effect cancel.
  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_B }));
  expect(request.cancelled).toBeTrue();
  expect(current.status).toBe('idle');
  expect(current.context).toEqual(CONTEXT_B);
  expect(current.items).toEqual([]);
  backend.expectNone(req => req.url.includes('/search'));

  sub.unsubscribe();
  backend.verify({ ignoreCancelled: true });
});
```

Ca này cho thấy hai action `Context Changed` có thể hiện trong lịch sử: event trùng **không diff và không cancel**, event thật sự đổi context **có diff và cancel**. Chỉ nhìn state diff mà không kiểm tra HTTP vẫn có thể bỏ sót một Effect vô tình hủy GET bởi event no-op.

## 38. Marble test: DevTools không cho biết chính xác frame unsubscribe

Khi muốn xác nhận subscription inner bị hủy ở frame trigger mới, `TestScheduler.expectSubscriptions` cung cấp bằng chứng xác định:

```ts
// cancellation.marble.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('switchMap hủy request cũ tại frame của query mới', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const queries$ = hot('-a------b----------|');
    const old$ = cold('----------x|');
    const newer$ = cold('--y|');

    const results$ = queries$.pipe(
      switchMap(query => query === 'a' ? old$ : newer$),
    );

    expectObservable(results$).toBe('----------y--------|');
    expectSubscriptions(old$.subscriptions).toBe('-^------!');
    expectSubscriptions(newer$.subscriptions).toBe('--------^--!');
  });
});
```

Ở frame 8 có query b → inner a bị unsubscribe; success giả của a ở frame 11 không tới observer. Không có Redux DevTools nào tự suy ra subscription marble từ action history; đây là một lớp kiểm thử riêng.

## 39. Sơ đồ chẩn đoán nhanh từ triệu chứng đến đúng công cụ

```mermaid
flowchart TD
    A["UI không đúng sau một tương tác"] --> B{"Action mong đợi có trong history?"}
    B -->|"Không"| C["Kiểm tra event/dispatch/providers/kết nối DevTools"]
    B -->|"Có"| D{"State diff đúng quy tắc?"}
    D -->|"Không"| E["Reducer/metadata/nguồn action: unit test"]
    D -->|"Có"| F{"HTTP/Effects có đúng số request và cancellation?"}
    F -->|"Không"| G["HTTP Testing / TestScheduler / source subscriptions"]
    F -->|"Có"| H{"Selector/Signal có giá trị đúng?"}
    H -->|"Không"| I["Memoization/ownership/read-model tests"]
    H -->|"Có"| J["Angular DOM/change detection/Profiler"]
```

**Bước đầu phải có expected outcome.** Một state diff rỗng có thể là bug hoặc no-op đúng. Không thể kết luận khi chưa biết action có được chấp nhận hay không.

### Triệu chứng và điểm đọc đầu tiên

| Triệu chứng | Hướng đọc đầu tiên | Hành động kiểm chứng |
| --- | --- | --- |
| Không thấy action từ nút submit | Component event + DevTools kết nối | Spy `dispatch` trong test DOM. |
| Action có, state không đổi | Reducer handler và guard | Unit test expected no-op/transition. |
| Result r1 ghi đè r2 | History theo requestId + diff | Reducer stale outcome test. |
| Request cũ còn pending | Network và Effect ownership | `HttpTestingController.cancelled`. |
| Có hai GET cho một click | Subscriptions, Effects registration | HTTP request count, source spy. |
| Result đã đúng nhưng UI cũ | Selector/Signal/local copy | Selector test + Angular view test. |
| Action history làm app chậm | Instrumentation/trace/maxAge | So baseline có/không DevTools cùng build. |
| Rời màn hình còn listener/timer | Subscription lifecycle | Teardown counts + `takeUntilDestroyed`. |
| Logout lộ dữ liệu W-A ở W-B | Context generation và cache scopes | Session reset + late result test. |
| Server vẫn còn mutation cũ | API operation/version | Backend idempotency/version test. |

## 40. Hai mươi lỗi thường gặp khi dùng DevTools

### Lỗi 1: Cho rằng action xuất hiện đồng nghĩa state đã đổi

Reducer có thể trả cùng state vì action no-op, stale hoặc không liên quan feature đó. Xem state diff và kiểm tra reducer.

### Lỗi 2: Cho rằng state diff rỗng đồng nghĩa handler không chạy

Handler có thể chạy rồi chủ động return state. Hoặc handler tạo state có nội dung bằng nhau nhưng reference khác; Diff theo giá trị không nói hết chuyện identity.

### Lỗi 3: Đếm action thay số HTTP

Một intent có thể không được chấp nhận, hoặc một logical request có nhiều HTTP attempts do retry. Dùng HTTP test/network count.

### Lỗi 4: Không mang `requestId`/generation trong kết quả

Hai success cùng query khó phân biệt, especially sau đổi workspace. Capture correlation metadata từ lúc request bắt đầu.

### Lỗi 5: Chỉ nhìn action cuối

Một result r1 muộn có thể đã làm UI sai tạm thời rồi r2 sửa lại. Xem từng transition giữa đường.

### Lỗi 6: Coi `switchMap` tự tạo “Canceled” action

Unsubscribe thường không phát business action. Dùng subscription marbles hoặc HTTP cancellation check.

### Lỗi 7: Đặt `catchError` ngoài pipeline sai tầng

Một lỗi có thể làm outer Effect không còn nhận submit mới. Test error rồi request tiếp theo.

### Lỗi 8: Tua state và nghĩ đã rollback giao dịch server

Time travel chỉ tác động history/state được instrument; network, database và WebSocket không tự quay lại.

### Lỗi 9: Dùng DevTools extension làm production audit log

History của extension không bảo đảm lưu trữ lâu, bảo mật, độ toàn vẹn hoặc đủ event. Cần observability production riêng.

### Lỗi 10: Cấu hình `maxAge` quá lớn

State/action snapshots và diff tốn tài nguyên, đặc biệt với collections lớn. Chọn history window có mục đích.

### Lỗi 11: Bật `trace` cho mọi action mà không đo overhead

Thu stack trace tốn CPU/memory; bật tạm khi điều tra call site rồi tắt nếu không cần.

### Lỗi 12: Coi `logOnly` là đã bảo vệ dữ liệu

Hạn chế tương tác UI không tự ngăn dữ liệu nhạy cảm đi vào action/state/history. Không instrument production ngoài policy.

### Lỗi 13: Ghi toàn bộ response có PII vào action để “dễ debug”

Dữ liệu có thể lưu ở history/export. Chọn fields cần thiết, bảo vệ backend và sử dụng sanitizer theo chính sách khi có hỗ trợ.

### Lỗi 14: Đăng ký Effects trùng rồi “sửa” bằng cách ẩn action

Hai Effect subscribers có thể tạo hai HTTP requests. Tìm nguyên nhân duplicate registration và test request count.

### Lỗi 15: Không phân biệt NgRx Store với SignalStore

Một local SignalStore có thể đang giữ state sai nhưng không xuất hiện trong global Store DevTools. Kiểm tra owner và instrumentation cụ thể.

### Lỗi 16: Dispatch mọi lần gõ vào Store chỉ để action history đầy đủ

Có thể làm action log nhiễu và tăng overhead. Chỉ đưa event có ý nghĩa business vào global Store theo yêu cầu thực tế.

### Lỗi 17: Kết luận reducer chậm từ HTTP latency

Submit → response bao gồm mạng/server. Đo reducer, selector và render bằng nguồn chứng cứ riêng.

### Lỗi 18: Không so selector identity

State diff theo giá trị có thể không phát hiện một array reference mới không cần thiết; memoization test cần `toBe`/`not.toBe`.

### Lỗi 19: Quên logout/context invalidation

Store root có thể giữ data W-A khi user sang W-B. Chuyển context phải reset data và hủy request cũ theo đúng owner.

### Lỗi 20: Chỉ nhìn DevTools, không viết regression test

Chẩn đoán trực quan khó tái hiện trên CI. Chuyển trace thành reducer/HTTP/marble/DOM tests có inputs, thứ tự, expected outputs cụ thể.

## 41. Bài tập thực hành: đọc log và đề xuất test

**Dữ kiện chung:** dùng model ở phần 8 với W-A/generation 7, W-B/generation 8, ba tài liệu A01/A02/B01. Mỗi tình huống **độc lập** và bắt đầu từ context/initial state được nêu trong chính tình huống đó. **Không cộng dồn** action counts, request IDs hoặc HTTP attempts giữa các ca.

### Ca A — Kết quả cũ tới sau

```text
1. ContextChanged(W-A,7)
2. Submitted(r1,angular)
3. Submitted(r2,rxjs)
4. Succeeded(r2,rxjs,[A02])
5. Succeeded(r1,angular,[A01])
```

**Yêu cầu:** ghi state sau các bước 2–5. Chỉ ra action nào phải có **empty diff**, vì sao log action vẫn có thể xuất hiện, và viết unit test `expect(afterStale).toBe(beforeStale)`.

### Ca B — Người dùng submit trùng

```text
1. ContextChanged(W-A,7)
2. Submitted(r1,angular) -> GET pending
3. Submitted(r2," angular ") -> ??
4. Response r1: [A01]
```

**Yêu cầu:** reducer phải giữ `activeRequestId=r1` tại bước 3. Trong DevTools, action r2 có thể xuất hiện với state diff rỗng. Nhưng Effect cũng phải **không hủy GET r1**; dùng `HttpTestingController` kiểm chứng.

### Ca C — Đổi workspace khi GET còn pending

```text
1. ContextChanged(W-A,7)
2. Submitted(r1,angular) -> GET pending
3. ContextChanged(W-B,8)
4. Succeeded(r1,angular,[A01]) từ cache cũ
```

**Yêu cầu:** bước 3 phải xóa query/items/request ID trong một transition; bước 4 no-op. Test both reducer state và HTTP cancellation. Nêu vì sao reducer guard không thể thay thế backend authorization.

### Ca D — Request lỗi rồi người dùng tìm tiếp

```text
1. Submitted(r1,angular)
2. Failed(r1,"Không thể tải kết quả.")
3. Submitted(r2,rxjs)
4. Succeeded(r2,rxjs,[A02])
```

**Yêu cầu:** Error của r1 phải dẫn tới `failed`, r2 phải chuyển lại `loading`, sau đó `ready`. Kiểm tra `catchError` nằm trong inner Effect; đừng để lỗi r1 chấm dứt outer stream vĩnh viễn.

### Ca E — History có 30 `Submitted` nhưng Network chỉ có 1 GET

**Yêu cầu:** đưa ra ít nhất hai giả thuyết: reducer chặn duplicate khi đang loading, hoặc một nguồn UI phát lại intent không cần thiết. Phân biệt action count, accepted count và HTTP attempts; viết test `requestCount===1`, không chỉ nhìn action list.

### Ca F — Global Store đúng, UI local SignalStore sai

**Yêu cầu:** nêu năm vị trí kiểm tra từ Store selector đến template, chỉ ra vì sao Redux DevTools không đảm bảo thấy mọi local SignalStore transition. Thiết kế lại owner của `items` để không có hai writable sources.

### Ca G — Bật trace làm thao tác chậm hơn

**Yêu cầu:** lập benchmark ba cấu hình: trace off, trace on và baseline không instrumentation trên cùng workflow/loại build. Ghi thêm Network/Angular DevTools. Không kết luận CPU chậm do reducer nếu chưa loại overhead instrumentation.

### Ca H — Time travel sau PATCH server

Người dùng đổi tên tài liệu trên server rồi time-travel Store về tên cũ.

**Yêu cầu:** giải thích vì sao database không được rollback. Nêu cơ chế optimistic concurrency (ETag/If-Match), idempotency và server operation tracking nếu cần bảo đảm mutation.

### Ca I — Lộ token trong action

Một action `[Session] Logged In` chứa access token dạng plain text; lịch sử có thể được export.

**Yêu cầu:** điều chỉnh kiến trúc để không lưu credential trong NgRx global state/action history, nêu chính sách instrumentation development và giới hạn của sanitizer. Không xuất history thật để làm bài tập.

### Ca J — Action không xuất hiện

User click submit nhưng không thấy `Submitted` trong Redux DevTools.

**Yêu cầu:** sắp xếp kiểm tra theo thứ tự: đúng app instance → DevTools connected → provider instrumentation → event handler → dispatch spy → NgRx Store registration. Không sửa reducer trước khi xác minh action thực sự được dispatch.

## 42. Bảng tự đối chiếu kết quả

| Ca | Dấu hiệu/đáp án chính |
| --- | --- |
| A | Bước 4 ready A02; bước 5 stale r1 no-op, không đổi snapshot. |
| B | Submit trùng bị reducer từ chối và Effect gate, GET r1 không bị cancel. |
| C | Đổi context reset state và hủy pending GET; action W-A cũ không được commit ở W-B. |
| D | Inner `catchError` giữ Effect sống; r2 chạy tiếp. |
| E | Nhiều action không đồng nghĩa nhiều HTTP attempts; kiểm tra duplicate event/guard. |
| F | Kiểm tra owner, read model, interop và local copies; một source of truth. |
| G | Instrumentation có overhead; benchmark cùng điều kiện và tách time của từng tầng. |
| H | Time travel chỉ là client state/history, server mutation cần contract riêng. |
| I | Không đưa secrets vào action/state; sanitizer không phải quyền bảo mật. |
| J | Xác minh kết nối và dispatch trước khi xem reducer/state diff. |

**Bài tập nâng cao:** lưu một trace **giả lập** dạng JSON với khoảng 8 actions ở ca A/C/D. Tạo một harness reducer thuần nhận chuỗi action và snapshot ban đầu, in state sau mỗi bước. So diff dự kiến và viết test kiểm tra cả status lẫn request ID và context ngay sau action stale, không chỉ state cuối.

## 43. Checklist cho một buổi chẩn đoán NgRx có hệ thống

1. **Xác nhận mục tiêu:** bug về correctness, cancellation hay latency?
2. **Chọn đúng công cụ:** Store DevTools cho action/state; Angular DevTools cho render; Network cho HTTP.
3. **Dùng development data không nhạy cảm.**
4. **Kiểm tra provider:** Store, Effects và DevTools được đăng ký đúng và không trùng.
5. **Kiểm tra đúng app instance/tab** trong extension.
6. **Giới hạn history đủ dùng** với `maxAge`.
7. **Bật trace chỉ khi cần** và cân nhắc overhead.
8. **Ghi lại thao tác tái hiện** theo thứ tự cụ thể.
9. **Theo dõi action type có tên nguồn/ý nghĩa rõ.**
10. **Đọc payload correlation:** workspace, generation, requestId, query.
11. **So state trước/sau từng action** thay vì chỉ snapshot cuối.
12. **Phân biệt no-op hợp lệ với bug reducer.**
13. **Cả success và failure** đều guard theo request ID/context.
14. **Không đếm actions thay số HTTP attempts.**
15. **Xác minh Effect gate trước `switchMap`** đối với action no-op.
16. **Kiểm tra HTTP cancellation riêng** bằng `HttpTestingController` hoặc Network.
17. **Không suy từ `finalize` rằng request đã thành công hay canceled.**
18. **Quan sát context reset** xóa dữ liệu riêng của workspace cũ.
19. **Phân biệt requestId với server version/authorization.**
20. **Không dùng time travel để xác nhận server rollback.**
21. **Kiểm tra selector memoization** và reference identity khi cần.
22. **Kiểm tra Signals/SignalStore cục bộ** nếu UI sai nhưng global Store đúng.
23. **Dùng Angular Profiler** khi nghi ngờ component render tốn kém.
24. **Dùng Performance panel** khi main thread bị chặn.
25. **So benchmark trong điều kiện tương đương** với instrumentation on/off.
26. **Giữ root/feature provider scopes nhất quán** khi lazy-load.
27. **Đừng log credential, PII hoặc raw response tùy tiện.**
28. **Không export production history** ra môi trường không được phép.
29. **Chuyển trace thành reducer/HTTP/marble/DOM regression tests.**
30. **Ghi rõ bằng chứng còn thiếu:** chưa xác minh transport, server hay selector thì nói là chưa.
31. **Đối chiếu tài liệu theo version** vì API/extension panels có thể thay đổi.

## 44. Tài liệu tham khảo để đối chiếu với version dự án

- [NgRx Store — khái niệm Actions, Reducers, Selectors](https://ngrx.io/guide/store).
- [NgRx Store DevTools — hướng dẫn cấu hình](https://ngrx.io/guide/store-devtools).
- [NgRx Store DevTools — API](https://ngrx.io/api/store-devtools).
- [NgRx Effects — xử lý bất đồng bộ](https://ngrx.io/guide/effects).
- [NgRx Operators — concatLatestFrom](https://ngrx.io/api/operators/concatLatestFrom).
- [NgRx Store Testing](https://ngrx.io/guide/store/testing).
- [Redux DevTools — dự án công cụ](https://github.com/reduxjs/redux-devtools).
- [Angular DevTools — profiling](https://angular.dev/tools/devtools).
- [Angular Signals](https://angular.dev/guide/signals).
- [Angular HTTP testing](https://angular.dev/guide/http/testing).
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing).
- [Chrome DevTools — Performance](https://developer.chrome.com/docs/devtools/performance).

Các đường dẫn là tài liệu để **người học tự đối chiếu API tại version đang dùng**, không phải cam kết rằng mọi nhãn UI/option đều giống nhau trên tất cả các bản.

## 45. Tổng kết

**NgRx Store DevTools là công cụ đọc câu chuyện về những action đã đến Store và những state transitions reducer đã tạo.** Giá trị lớn nhất nằm ở việc đối chiếu **event → payload → state trước/sau → expected transition**:

- Action có trong history **không đồng nghĩa** state đã đổi; stale response/no-op được phép không tạo diff.
- State diff cho biết nội dung đổi, nhưng không nhất thiết phản ánh **reference identity** hay số lượt selector recompute.
- `switchMap` hủy inner cũ ở RxJS nhưng thường không sinh action Canceled; cần test subscription/HTTP riêng.
- Time travel giúp tái hiện logic reducer nhưng không rollback server, timer, WebSocket hay toàn bộ thế giới bên ngoài Store.
- Angular DevTools/Performance cung cấp góc nhìn render và main thread, không thay thế Redux action/state history.
- Instrumentation có chi phí CPU/memory và có thể phơi bày dữ liệu; giới hạn nó vào development theo chính sách và giữ action/state không chứa secrets.
- Một trace tốt phải được chuyển thành **bài kiểm thử có expected output** để ngăn bug quay lại, thay vì chỉ được “sửa tạm” sau khi nhìn DevTools.

**Nguyên tắc cuối:** khi UI không đúng, hãy hỏi **“Action nào đã xảy ra, reducer thay state ở đâu, request nào thực sự được subscribe/hủy, và component đang đọc nguồn dữ liệu nào?”**. Trả lời từng câu bằng đúng công cụ, Angular reactive sẽ dễ chẩn đoán hơn và những tối ưu hiệu năng sẽ dựa trên bằng chứng thay vì suy đoán.





