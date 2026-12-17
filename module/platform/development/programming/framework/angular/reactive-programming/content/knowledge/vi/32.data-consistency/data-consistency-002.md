# Ngăn phản hồi cũ ghi đè trạng thái mới bằng định danh yêu cầu

## 1. Vấn đề: request khởi động trước không nhất thiết hoàn tất trước

Một màn hình Angular hiển thị kết quả tìm kiếm tài liệu theo workspace. Người dùng tìm từ khóa **Angular** rồi ngay sau đó đổi thành **RxJS**. Request đầu mất 900 ms, request thứ hai mất 120 ms.

Nếu code xử lý HTTP đơn giản như sau:

```ts
// Mẫu sai: mỗi response đều được phép ghi state mới nhất.
search('angular').subscribe(items => {
  results.set(items);
});

search('rxjs').subscribe(items => {
  results.set(items);
});
```

thì response RxJS đến trước có thể cập nhật giao diện đúng. Nhưng 780 ms sau, response Angular đến muộn và **ghi đè kết quả RxJS**. UI hiện một bộ dữ liệu không tương ứng với lựa chọn mới nhất của người dùng.

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài thuộc chương **Nhất quán dữ liệu**, tập trung vào cách dùng **định danh yêu cầu (`requestId`)** cùng **phiên bản ngữ cảnh (`generation`)** để **từ chối phản hồi lỗi thời ngay tại nơi ghi state**.

**Sau bài học, bạn cần làm được:**

1. Phân biệt thứ tự **gửi request**, thứ tự **response đến** và thứ tự **được phép commit vào Store**.
2. Cấp một `requestId` cho mỗi **ý định tải mới được chấp nhận**, giữ ID đó xuyên toàn bộ vòng đời request.
3. So khớp `requestId` khi xử lý **cả thành công và thất bại**, chứ không chỉ ở UI.
4. Kết hợp `requestId` với `workspaceId`/`generation` khi người dùng đổi tài khoản, workspace hoặc đăng nhập lại.
5. Tách việc **hủy subscription** (`switchMap`, `AbortController`) khỏi việc **quyết định response còn hợp lệ hay không**.
6. Dùng reducer bất biến, selector/Signal đọc state, Effect có ownership HTTP và không phát request trùng ngoài ý định.
7. Kiểm thử các thứ tự response khác nhau bằng action sequence, RxJS `TestScheduler`, Angular `HttpTestingController` và test DOM.
8. Hiểu giới hạn của request ID với server mutation, cache, WebSocket, optimistic updates và xung đột phiên bản dữ liệu.

## 2. Khái niệm nhất quán cần bảo vệ

Điều ta muốn không phải “response nhanh nhất thắng” mà là **response hợp lệ của lượt tải hiện hành mới được phép ghi Store**.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant F as Effect / API
    participant S as NgRx Store
    U->>F: Tìm Angular (r1)
    F-->>F: GET r1 đang chờ
    U->>F: Tìm RxJS (r2)
    U->>S: activeRequestId = r2
    F->>S: Success r2: [RxJS]
    S-->>S: r2 khớp active → ready
    F->>S: Success r1: [Angular] đến muộn
    S-->>S: r1 không còn active → no-op
```

Nếu chỉ kiểm tra tại component:

```ts
// Anti-pattern: kiểm tra ở một consumer thay vì ở nơi ghi Store.
if (queryInput.value === receivedQuery) {
  render(receivedItems);
}
```

thì một consumer khác, một Effect khác hoặc một cache có thể vẫn ghi dữ liệu cũ vào state dùng chung. **Điều kiện nhận kết quả phải được thực thi tại ranh giới commit state**: reducer của NgRx Store, method cập nhật state trong SignalStore hoặc một controller duy nhất của service Signals.

### Ba lớp bảo vệ không thay thế nhau

| Lớp | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Ownership / cancellation** | Có thể ngừng chờ công việc cũ để tiết kiệm tài nguyên không? | `switchMap` unsubscribe GET cũ, `AbortController.abort()`. |
| **Correlation / acceptance** | Response này có thuộc đúng lượt hiện hành không? | `activeRequestId === response.requestId`. |
| **Context / authorization** | Dữ liệu thuộc phiên/workspace nào và người dùng có quyền không? | `workspaceId` + `generation` ở client, xác thực/phân quyền tại server. |

**Hủy thành công không đồng nghĩa commit an toàn trong mọi trường hợp.** Một action cũ có thể đến từ WebSocket, cache, Effect khác, Promise callback không được quản lý tốt hoặc log replay. Reducer guard theo ID vẫn cần thiết ngay cả khi HTTP chủ đạo đã dùng `switchMap`.

## 3. Tình huống mẫu: hai workspace và các lượt tải

Giả định server có dữ liệu:

| Workspace | ID | Tiêu đề |
| --- | --- | --- |
| W-A | A01 | Angular Signals |
| W-A | A02 | RxJS trong Angular |
| W-B | B01 | SignalStore trong dự án |
| W-B | B02 | RxJS Streams |

Mỗi item được trả về cùng `workspaceId` để có thể kiểm tra contract dữ liệu ở client. Server **vẫn phải** kiểm tra authorization cho workspace tương ứng.

**Hợp đồng màn hình:**

- Session Coordinator xác nhận ngữ cảnh hiện hành, ví dụ `{workspaceId:'W-A',generation:21}`.
- Khi submit từ khóa hợp lệ, controller tạo ID duy nhất cho lượt mới, ví dụ `search-101`.
- Reducer đặt `status='loading'`, `activeRequestId='search-101'` và xóa dữ liệu của query cũ (chọn UX **không hiện stale results**).
- Effect chỉ khởi động request nếu reducer **đã chấp nhận** action đó.
- Khi response đến, action kết quả mang lại **cùng `requestId`, `generation`, `workspaceId` và `query` của request gốc**.
- Reducer chỉ ghi kết quả nếu **mọi trường khớp state hiện hành** và `status==='loading'`.
- Nếu người dùng reset view, logout hoặc chuyển workspace, dữ liệu/request ID cũ bị vô hiệu ngay. Response muộn là no-op.
- Một thao tác tìm lại cùng query **đang loading** là no-op; một lần tải lại sau khi đã ready hoặc failed là **lượt mới** có ID mới.

### Timeline phản ví dụ

| Thời điểm logic | Sự kiện | Ngữ cảnh/lượt active | Kết quả được phép |
| --- | --- | --- | --- |
| T0 | Chọn W-A, generation 21 | W-A/21, chưa có request | Chưa render dữ liệu riêng |
| T1 | Submit `angular`, `r1` | W-A/21, `r1` | GET r1 đang chờ |
| T2 | Submit `rxjs`, `r2` | W-A/21, `r2` | GET r2 đang chờ |
| T3 | Response r2 về trước | W-A/21, `r2` | Nhận, render RxJS |
| T4 | Response r1 về sau | W-A/21, không có active request | **Bỏ r1**, không ghi Angular |
| T5 | Chuyển W-B, generation 22 | W-B/22, idle | Xóa kết quả W-A |
| T6 | Replay `r2` từ nguồn khác | W-B/22, idle | **Bỏ r2** dù từng hợp lệ ở W-A |

Mục tiêu không phải tạo một chuỗi thời gian cố định; test cần đổi **thứ tự hoàn tất** và xác minh invariant vẫn đúng.

## 4. Request ID, generation và version là ba khái niệm khác nhau

| Giá trị | Ai cấp | Phạm vi | Dùng để |
| --- | --- | --- | --- |
| `requestId` | Client request coordinator khi tạo một lượt | Một lượt HTTP/workflow logic | Đối chiếu response với lượt còn active. |
| `generation` / session epoch | Session Coordinator khi đổi người dùng/workspace/phiên | Một ngữ cảnh client đã xác nhận | Loại dữ liệu của phiên cũ, kể cả quay lại cùng workspace ID. |
| `dataVersion` / `ETag` | Server hoặc authoritative source | Phiên bản nội dung của tài nguyên | Phát hiện dữ liệu cũ hoặc xung đột ghi trên server. |

Một `requestId` **không chứng minh** response có dữ liệu mới nhất trên server. Nó chỉ trả lời: **response có thuộc đúng lần tải của màn hình hiện hành không?** Muốn phát hiện giao dịch ghi khác đã thay đổi dữ liệu trên server cần `version`/`ETag` hoặc hợp đồng nhất quán khác.

### Định danh cần duy nhất đến mức nào?

Nếu mọi request ID là số tăng `1,2,3,...` trong một owner được tạo một lần cho toàn vòng đời client, guard có thể hoạt động ổn trong scope đó. Nhưng root Store có thể sống qua nhiều session, module có thể reload, một tab khác có counter riêng, hoặc action cũ được replay. Khi ấy phải namespace theo generation/owner hoặc dùng ID đủ độc lập. **Không bao giờ dựa vào `Date.now()` đơn lẻ** để bảo đảm unique khi nhiều request cùng millisecond.

### Định danh không phải credential

`requestId` và `generation` không phải token xác thực, không nên có dữ liệu nhạy cảm và không trao quyền đọc workspace. Server phải xác nhận người dùng có quyền với tài nguyên trên **mọi request**. Nếu một response đã chứa dữ liệu người dùng không có quyền, reducer guard không thể “hợp pháp hóa” dữ liệu đó.

## 5. Model: tách dữ liệu, query, request active và ngữ cảnh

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
  readonly error: string | null;
  readonly activeRequestId: string | null;
}

export const INITIAL_SEARCH_STATE: SearchState = {
  context: null,
  query: '',
  items: [],
  status: 'idle',
  error: null,
  activeRequestId: null,
};

export const CONTEXT_A: WorkspaceContext = {
  workspaceId: 'W-A',
  generation: 21,
};

export const CONTEXT_B: WorkspaceContext = {
  workspaceId: 'W-B',
  generation: 22,
};

export const ITEMS_A: readonly SearchItem[] = [
  { id: 'A01', workspaceId: 'W-A', title: 'Angular Signals' },
  { id: 'A02', workspaceId: 'W-A', title: 'RxJS trong Angular' },
];

export const ITEMS_B: readonly SearchItem[] = [
  { id: 'B01', workspaceId: 'W-B', title: 'SignalStore trong dự án' },
  { id: 'B02', workspaceId: 'W-B', title: 'RxJS Streams' },
];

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

**Chủ ý của ví dụ:** state không cache dữ liệu theo query và không giữ item cũ trong khi loading. Điều này đơn giản hóa việc chứng minh invariant UI: `status==='ready'` tương ứng một response đã được chấp nhận cho `query` hiện hành.

### Những bất biến phải đúng sau mọi action

1. `context===null` kéo theo `query=''`, `items=[]`, `status='idle'`, `error=null`, `activeRequestId=null`.
2. `status==='loading'` **khi và chỉ khi** `activeRequestId!==null`.
3. `error!==null` chỉ khi `status==='failed'`; lỗi được hiển thị bằng chuỗi an toàn, không phải raw HTTP exception.
4. `status==='ready'` biểu thị một response được chấp nhận; `items=[]` khi ready là **kết quả rỗng thực**, không phải placeholder cho loading.
5. `items` phải thuộc `context.workspaceId` hiện hành (dựa trên contract/API validation; reducer có thể kiểm tra bổ sung).
6. Nếu reducer nhận success/failure **không cùng ID/ngữ cảnh/query**, state không thay đổi **ngay cả reference**.
7. Thay context là một transition reset có tính nguyên tử. View không được nhìn thấy item W-A dưới nhãn W-B.
8. Reducer không mutate state, mảng hay item cũ; computed/selector dựa trên tham chiếu có thể phản ứng đúng.

## 6. Action: mang correlation metadata đi xuyên workflow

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
  source: 'Session Coordinator',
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
    'Retry Clicked': props<{
      workspaceId: string;
      generation: number;
      requestId: string;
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

Các action `Submitted`/`Retry Clicked` là **ý định**, còn `Succeeded`/`Failed` là **kết quả**. Chúng không cùng action type: một Effect lắng nghe `Submitted` không được tự kích hoạt lại chỉ vì nó dispatch `Succeeded`.

**Request ID phải được mang nguyên vẹn.** Không tạo ID mới khi response về, không gọi hàm sinh ID trong reducer/selector; nếu làm vậy sẽ không còn correlation với lượt gửi GET. `query` trong action kết quả phải là query đã gửi, không phải đọc lại giá trị input hiện hành khi HTTP hoàn tất.

## 7. Reducer: điều kiện chấp nhận kết quả nằm ở điểm ghi Store

Đây là nơi bảo đảm tính nhất quán. Khi reducer nhận `Succeeded` hoặc `Failed`, nó kiểm tra **sáu điều kiện**: có context, trạng thái đang loading, trùng workspace, trùng generation, trùng request ID và query.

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

function fromCurrentContext(
  state: SearchState,
  workspaceId: string,
  generation: number,
): boolean {
  return state.context !== null &&
    state.context.workspaceId === workspaceId &&
    state.context.generation === generation;
}

function acceptsResponse(
  state: SearchState,
  event: {
    readonly workspaceId: string;
    readonly generation: number;
    readonly requestId: string;
    readonly query: string;
  },
): boolean {
  return state.status === 'loading' &&
    fromCurrentContext(state, event.workspaceId, event.generation) &&
    state.activeRequestId === event.requestId &&
    state.query === event.query;
}

export const searchReducer = createReducer(
  INITIAL_SEARCH_STATE,

  on(SessionActions.contextChanged, (state, { context }): SearchState => {
    if (sameContext(state.context, context)) return state;
    // Thay đổi context và xóa dữ liệu cũ trong một transition.
    return { ...INITIAL_SEARCH_STATE, context };
  }),

  on(SearchPageActions.submitted, (
    state, { workspaceId, generation, query, requestId },
  ): SearchState => {
    if (!fromCurrentContext(state, workspaceId, generation)) {
      return state;
    }

    const normalized = normalizeQuery(query);
    if (!normalized || !requestId) return state;

    // Không thay request active khi đang tìm CÙNG query.
    if (state.status === 'loading' && state.query === normalized) {
      return state;
    }

    return {
      ...state,
      query: normalized,
      items: [],
      status: 'loading',
      error: null,
      activeRequestId: requestId,
    };
  }),

  on(SearchPageActions.retryClicked, (
    state, { workspaceId, generation, requestId },
  ): SearchState => {
    if (!fromCurrentContext(state, workspaceId, generation) ||
        state.status !== 'failed' ||
        !state.query ||
        !requestId) {
      return state;
    }

    return {
      ...state,
      status: 'loading',
      error: null,
      activeRequestId: requestId,
    };
  }),

  on(SearchPageActions.cleared, (state): SearchState => {
    if (state.context === null) return state;
    if (!state.query && !state.items.length &&
        state.status === 'idle' &&
        state.error === null &&
        state.activeRequestId === null) {
      return state;
    }
    return {
      ...state,
      query: '',
      items: [],
      status: 'idle',
      error: null,
      activeRequestId: null,
    };
  }),

  on(SearchApiActions.succeeded, (
    state, action,
  ): SearchState => {
    if (!acceptsResponse(state, action)) return state;

    // Kiểm tra contract: không nhận item của workspace khác.
    // API vẫn phải kiểm tra quyền; đây chỉ là ràng buộc dữ liệu client.
    if (action.items.some(
      item => item.workspaceId !== state.context!.workspaceId,
    )) return {
      ...state,
      status: 'failed',
      error: 'Phản hồi không thuộc workspace hiện hành.',
      activeRequestId: null,
    };

    return {
      ...state,
      items: action.items.map(item => ({ ...item })),
      status: 'ready',
      error: null,
      activeRequestId: null,
    };
  }),

  on(SearchApiActions.failed, (state, action): SearchState => {
    if (!acceptsResponse(state, action)) return state;
    return {
      ...state,
      status: 'failed',
      error: action.message,
      activeRequestId: null,
    };
  }),
);
```

### Điều kiện nào loại response lỗi thời?

1. **`status==='loading'`:** sau success, failed, clear hoặc logout, một lần replay của cùng response không được ghi lại.
2. **`workspaceId`:** tránh nhầm dữ liệu giữa W-A và W-B.
3. **`generation`:** tránh nhầm khi người dùng chuyển W-A → W-B → W-A hoặc logout rồi login cùng workspace.
4. **`requestId`:** trong cùng session/query, chỉ response của lượt đang active được ghi.
5. **`query`:** response không được tự gắn vào một query khác nếu producer đưa metadata sai.

Nếu result guard thất bại, reducer **trả nguyên `state`**. Điều này quan trọng cho memoization/selectors và là chứng cứ rõ ràng rằng action cũ không tạo thay đổi trạng thái.

### Vì sao không chỉ so `requestId`?

Một ID có thể bị tạo lại ở owner khác hoặc sau reload. Ngay cả khi dùng UUID có xác suất trùng cực thấp, kết quả của W-A vẫn không nên đi vào Store W-B. Kiểm tra ngữ cảnh thể hiện **quy tắc nghiệp vụ**, không đơn thuần giảm xác suất trùng ID.

### Vì sao kiểm tra cả failure?

Nếu GET r1 lỗi sau khi r2 đã thành công, một `Failed(r1)` không được đẩy UI về failed, xóa dữ liệu r2 hoặc đưa thông báo lỗi cũ lên màn hình. **Cả success lẫn error đều là kết quả của một lượt cụ thể** và cần cùng guard.

### Có nên sinh request ID trong reducer?

Không. Reducer phải thuần: cùng state + action tạo cùng state mới. `crypto.randomUUID()`, `Date.now()` hoặc counter mutable trong reducer phá tính quyết định và khả năng test/replay. ID được cấp **trước khi dispatch ý định** bởi một coordinator có vòng đời rõ.

## 8. Selectors: consumer chỉ nhìn một kết quả có trạng thái xác định

`createFeature` liên kết reducer với key `search` và tạo các selector trường state. ViewModel của màn hình dẫn xuất từ **một nguồn state**; nó không tự lấy HTTP response để ghi DOM.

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

// Từ createFeature:
// searchFeature.selectSearchState
// searchFeature.selectContext
// searchFeature.selectQuery
// searchFeature.selectItems
// searchFeature.selectStatus
// searchFeature.selectError
// searchFeature.selectActiveRequestId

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

export const selectResultCount = createSelector(
  searchFeature.selectItems,
  searchFeature.selectStatus,
  (items, status) => status === 'ready' ? items.length : 0,
);
```

**Khi nào UI render `items`?** Chỉ khi `status==='ready'`. Trong ví dụ, reducer đã xóa mảng khi bắt đầu request mới nên không có dữ liệu stale ở state; guard ở template vẫn cần thiết để phân biệt **đang chờ**, **lỗi** và **kết quả rỗng thật**.

### Action cũ không làm mọi consumer cập nhật

Khi `Succeeded(r1)` không còn hợp lệ, reducer trả cùng state. Các selector memoized thường giữ kết quả đã tính; Signal/Observable consumer không cần phát giá trị mới cho một transition vốn không làm dữ liệu thay đổi.

**Không suy từ “action đã xuất hiện trong DevTools” thành “selector chắc chắn phát”.** Action stream và state/selector stream là những tầng khác nhau. Ngược lại, nếu một reducer mutate mảng cũ rồi trả cùng reference, selector có thể bỏ sót một thay đổi *thực sự*; vì vậy state phải bất biến.

## 9. HTTP adapter và bộ cấp request ID

`HttpClient` nhận workspace/query của **lượt đã được chấp nhận**, không đọc query từ một field mutable đang thay đổi ngoài luồng.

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
    const params = new HttpParams().set('q', query);
    const url = '/api/workspaces/' +
      encodeURIComponent(workspaceId) + '/search';

    return this.http.get<readonly SearchItem[]>(url, { params });
  }
}
```

```ts
// request-ids.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestIds {
  private counter = 0;

  next(): string {
    return 'search-' + (++this.counter);
  }
}
```

Counter minh họa **một owner duy nhất trong một vòng đời root injector**. Vì action mang thêm `generation` và `workspaceId`, kết quả cũ bị guard từ chối khi ngữ cảnh đổi. Trong hệ thống có nhiều producer/restart/replay hoặc nhiều tab, có thể cần UUID hoặc một prefix theo phiên và ID ổn định xuyên retry. Không dùng `Date.now()` một mình như khóa bảo đảm duy nhất.

### Vì sao không lấy query hiện hành lúc response về?

Mẫu sai:

```ts
// Anti-pattern: metadata lấy từ state mới thay vì request cũ.
api.search(workspaceId, submittedQuery).pipe(
  map(items => SearchApiActions.succeeded({
    workspaceId,
    generation,
    requestId,
    query: storeQueryNow(), // Có thể đã là query mới của người dùng!
    items,
  })),
);
```

Mỗi response phải được gắn với **snapshot query được gửi đi**. Nếu dùng state hiện hành lúc response về, action cũ có thể bị ngụy trang thành kết quả của query mới. `requestId` vẫn có thể chặn, nhưng correlation metadata đã sai và sẽ gây khó debug khi có source khác.

## 10. Hợp đồng command gửi tới Effect

Ta đưa cả tín hiệu **bắt đầu** và **hủy** qua một luồng điều phối có cùng owner. Nếu reset/logout bị lọc trước `switchMap`, GET cũ có thể vẫn pending.

```ts
// search.effects.ts - phần 1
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
  merge,
  of,
  switchMap,
} from 'rxjs';
import { sameContext } from './search.model';
import type { SearchItem } from './search.model';
import { SearchApiActions, SearchPageActions, SessionActions }
  from './search.actions';
import { SearchApi } from './search.api';
import { searchFeature } from './search.selectors';

export type SearchCommand =
  | {
      readonly kind: 'run';
      readonly workspaceId: string;
      readonly generation: number;
      readonly query: string;
      readonly requestId: string;
    }
  | { readonly kind: 'cancel' };

function sameCommand(a: SearchCommand, b: SearchCommand): boolean {
  if (a.kind === 'cancel' || b.kind === 'cancel') {
    return a.kind === 'cancel' && b.kind === 'cancel';
  }
  return a.workspaceId === b.workspaceId &&
    a.generation === b.generation &&
    a.requestId === b.requestId;
}

export function buildSearchResults(
  commands$: Observable<SearchCommand>,
  request: (
    workspaceId: string,
    query: string,
  ) => Observable<readonly SearchItem[]>,
): Observable<Action> {
  return commands$.pipe(
    distinctUntilChanged(sameCommand),
    switchMap(command => {
      if (command.kind === 'cancel') {
        return EMPTY; // Hủy inner cũ, không khởi động GET mới.
      }

      const { workspaceId, generation, requestId, query } = command;
      return defer(() => request(workspaceId, query)).pipe(
        map(items => SearchApiActions.succeeded({
          workspaceId,
          generation,
          requestId,
          query,
          items,
        })),
        catchError(() => of(SearchApiActions.failed({
          workspaceId,
          generation,
          requestId,
          query,
          message: 'Không thể tải kết quả tìm kiếm.',
        }))),
      );
    }),
  );
}
```

**Cơ chế này bảo đảm những gì?**

- `run(r2)` tới sau `run(r1)`: `switchMap` unsubscribe GET r1 và bắt đầu GET r2.
- Lặp `run(r1)` liên tiếp: `distinctUntilChanged` bỏ emission trùng, không hủy/resubscribe GET r1.
- `cancel` tới: inner GET đang chạy bị unsubscribe; không có GET mới.
- Một GET lỗi: `catchError` **ở trong inner** chuyển error thành action `Failed`, nhưng outer command stream vẫn nhận lệnh tìm mới.
- **Không** có hành động tự động `Succeeded → Submitted`, nên response thành công không tạo feedback loop.

Giới hạn: `distinctUntilChanged` chỉ so lệnh **liền kề**. Nếu ID bị tái sử dụng qua một chuỗi khác, nó không thể thay thế hợp đồng ID duy nhất và reducer guard. Trong thiết kế này, request ID đến từ một coordinator; ID không được cố tình tái dùng cho intent mới.

### Vì sao không dispatch action `cancel` sau mỗi success?

Một inner Observable HTTP đã hoàn tất thì không còn subscription GET active cần hủy. Reducer tự đưa `activeRequestId` về null khi ghi success/failed. Chỉ khi **người dùng đổi ý hoặc context đổi** mới cần tín hiệu hủy từ action thích hợp. Tránh phát action hủy không có lý do chỉ để “đồng bộ” state và Effect.

## 11. Wrapper NgRx Effect: gate action trước khi `switchMap`

NgRx Effects nhận action **sau khi reducer đã xử lý nó**. Ta khai thác điều đó để chỉ chuyển action đã được reducer chấp nhận thành `run`.

```ts
// search.effects.ts - phần 2, tiếp nối imports ở phần 10
export const loadSearch = createEffect(
  (
    actions$ = inject(Actions),
    store = inject(Store),
    api = inject(SearchApi),
  ) => {
    const run$ = actions$.pipe(
      ofType(
        SearchPageActions.submitted,
        SearchPageActions.retryClicked,
      ),
      concatLatestFrom(() =>
        store.select(searchFeature.selectSearchState),
      ),
      // Action no-op vẫn xuất hiện trên Actions;
      // tuyệt đối không cho nó đi tới switchMap.
      filter(([action, state]) =>
        state.context !== null &&
        state.status === 'loading' &&
        state.activeRequestId === action.requestId &&
        state.context.workspaceId === action.workspaceId &&
        state.context.generation === action.generation,
      ),
      map(([, state]): SearchCommand => ({
        kind: 'run',
        workspaceId: state.context!.workspaceId,
        generation: state.context!.generation,
        requestId: state.activeRequestId!,
        query: state.query,
      })),
    );

    const clear$ = actions$.pipe(
      ofType(SearchPageActions.cleared),
      map((): SearchCommand => ({ kind: 'cancel' })),
    );

    const contextCancel$ = actions$.pipe(
      ofType(SessionActions.contextChanged),
      // Cùng workspace + generation lặp lại là NO-OP ở reducer:
      // tuyệt đối không hủy GET đang active vì event trùng này.
      distinctUntilChanged((previous, current) =>
        sameContext(previous.context, current.context),
      ),
      map((): SearchCommand => ({ kind: 'cancel' })),
    );

    return buildSearchResults(
      merge(clear$, contextCancel$, run$),
      (workspaceId, query) => api.search(workspaceId, query),
    );
  },
  { functional: true },
);
```

### Cực kỳ quan trọng: action bị reducer bỏ qua vẫn được Effect nhìn thấy

Giả sử r1 đang loading với query `angular`. User submit lại `angular` với r2:

```text
dispatch(Submitted('angular',r2))
  reducer: query đang 'angular' + loading → NO-OP
  state.activeRequestId vẫn là r1
  Effects vẫn nhận Submitted(r2)
  filter: r2 !== state.activeRequestId(r1) → DROP
  switchMap không thấy r2, nên GET r1 vẫn sống
```

Nếu chỉ viết `ofType(Submitted).pipe(switchMap(...))`, r2 sẽ làm **hủy GET r1** trước khi phát hiện r2 không được chấp nhận. State có thể mắc kẹt ở `loading` với ID r1 mà không còn GET nào hoàn tất. Đây là lý do kiểm tra request ID ở **cả reducer và Effect gate**, mỗi nơi phục vụ một trách nhiệm.

### Vì sao `cancel` không bị lọc trước `switchMap`?

Logout hoặc `Cleared` là **một command có ý nghĩa riêng**: dừng GET hiện hành. Nếu viết `filter(context !== null)` hoặc `filter(action.type==='Submitted')` trên toàn luồng trước `switchMap`, tín hiệu hủy có thể biến mất. Thiết kế trên đưa `clear$` và `contextCancel$` vào cùng `merge` sau khi lọc riêng `run$`.

**Tránh hủy do context event trùng:** reducer trả cùng state khi `Context Changed(W-A,21)` được phát lại mà context vẫn W-A/21. Nếu Effect hủy GET r1 ở sự kiện trùng ấy, Store vẫn giữ loading r1 nhưng GET đã mất. `distinctUntilChanged(sameContext)` trên **chuỗi context events** giữ lại sự kiện chuyển ngữ cảnh thật, loại các bản phát lại cùng workspace/generation. Điều này dựa trên hợp đồng Session Coordinator tăng generation mỗi khi phiên/scope thực sự thay; event đầu tiên trong vòng đời Effect cần là trạng thái đã được xác nhận, không được dùng một thông báo tùy ý giả làm phiên mới.

### Tách data consistency và network cancellation

`switchMap` kiểm soát Observable GET của **Effect này**. Reducer guard chặn mọi action kết quả cũ trước khi ghi Store, **kể cả action đến từ producer khác**. Cả hai cùng cần thiết. `unsubscribe` có thể làm Angular HttpClient hủy transport đang pending; server vẫn có thể đã nhận và xử lý request.

## 12. Đăng ký providers trong Angular standalone

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { searchFeature } from './search.selectors';
import { loadSearch } from './search.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(searchFeature),
    provideEffects({ loadSearch }),
  ],
};
```

`provideStore()` tạo root Store; `provideState(searchFeature)` đăng ký reducer đúng key `search`; `provideEffects({loadSearch})` đăng ký **đúng một** functional Effect. Không đăng ký toàn bộ exports helper như `buildSearchResults` bằng cách vô tình truyền một module namespace chứa những hàm không phải Effect.

**Scope phải thống nhất:** nếu Session Coordinator dispatch `Context Changed` trước khi feature/Effects được đăng ký (ví dụ feature lazy route), event đó không tự được replay cho feature mới. Khi chọn route-level providers, phải có cách **khởi tạo lại context từ session hiện hành** và bảo đảm không gửi request trùng. Ví dụ chính chọn root providers để action đổi phiên luôn có consumer.

## 13. Component Angular: người dùng tạo intent, không ghi response

Component dùng Reactive Forms cho **bản nháp**, Signal từ Store cho **state đã chấp nhận**, và một RequestIds service để cấp ID. Nó không gọi `SearchApi` và không `subscribe` kết quả HTTP.

```ts
// search-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Store } from '@ngrx/store';

import { RequestIds } from './request-ids';
import { normalizeQuery, sameContext } from './search.model';
import type { WorkspaceContext } from './search.model';
import { SearchPageActions } from './search.actions';
import { searchFeature, selectSearchVm } from './search.selectors';

@Component({
  selector: 'app-search-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Tìm kiếm tài liệu</h1>
    @if (vm().context; as context) {
      <p>Workspace: {{ context.workspaceId }}</p>
      <form (submit)="submit($event)">
        <label for="search-query">Từ khóa</label>
        <input
          id="search-query"
          type="search"
          [formControl]="draft"
        />
        <button type="submit" id="submit-search">Tìm</button>
        <button type="button" id="clear-search" (click)="clear()">
          Đặt lại
        </button>
      </form>

      @switch (vm().status) {
        @case ('idle') {
          <p>Nhập từ khóa rồi nhấn Tìm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ vm().query }}"...</p>
        }
        @case ('failed') {
          <p role="alert">{{ vm().error }}</p>
          <button type="button" id="retry-search" (click)="retry()">
            Thử lại
          </button>
        }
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
      <p>Chưa có workspace hoặc phiên đã kết thúc.</p>
    }
  `,
})
export class SearchPageComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIds);
  private previousContext: WorkspaceContext | null = null;

  readonly vm = this.store.selectSignal(selectSearchVm);
  readonly draft = new FormControl('', { nonNullable: true });

  constructor() {
    // Draft của workspace cũ phải xóa cả khi query applied đều là ''.
    this.store.select(searchFeature.selectContext).pipe(
      takeUntilDestroyed(),
    ).subscribe(context => {
      if (!sameContext(this.previousContext, context)) {
        this.previousContext = context;
        this.draft.setValue('', { emitEvent: false });
      }
    });
  }

  submit(event: Event): void {
    event.preventDefault();
    const context = this.vm().context;
    if (context === null) return;

    const query = normalizeQuery(this.draft.value);
    if (!query) {
      this.clear();
      return;
    }
    this.draft.setValue(query, { emitEvent: false });
    this.store.dispatch(SearchPageActions.submitted({
      workspaceId: context.workspaceId,
      generation: context.generation,
      requestId: this.ids.next(),
      query,
    }));
  }

  retry(): void {
    const state = this.vm();
    if (state.context === null || state.status !== 'failed') return;
    this.store.dispatch(SearchPageActions.retryClicked({
      workspaceId: state.context.workspaceId,
      generation: state.context.generation,
      requestId: this.ids.next(),
    }));
  }

  clear(): void {
    this.draft.setValue('', { emitEvent: false });
    this.store.dispatch(SearchPageActions.cleared());
  }
}
```

### Quan hệ quyền sở hữu

- **Session Coordinator:** xác nhận và dispatch `Context Changed`, cấp generation mới khi scope/phiên đổi.
- **Component:** đọc context hiện hành, chuẩn hóa bản nháp, cấp request ID và dispatch user intent.
- **Reducer:** chấp nhận/từ chối intent, giữ tính nhất quán state, guard mọi result action.
- **Effect:** sở hữu GET, cancellation và việc chuyển HTTP thành result action.
- **Selectors/Signals:** chỉ đọc state; Angular render theo change detection, không tự ghi state vì nhận tín hiệu thay đổi.
- **Backend:** kiểm tra authentication/authorization cho endpoint và dữ liệu thực sự.

### Vì sao cần reset cả draft cục bộ khi context đổi?

Nếu query của W-A và W-B đều rỗng trong Store nhưng người dùng đang gõ một bản nháp **chưa submit** ở W-A, chỉ subscribe `selectQuery` sẽ không thấy giá trị mới để xóa draft. Component theo dõi **context (workspaceId + generation)** nên có thể xóa bản nháp dù query trước/sau đều là `''`. Một reducer guard đúng nhưng UI để lộ draft cũ vẫn là trải nghiệm không nhất quán.

## 14. Từng thời điểm trong một cuộc đua response

```text
W-A, generation 21, initial idle

1. Submitted('angular', r1):
   reducer -> loading, query='angular', active=r1, items=[]
   Effect -> GET /api/workspaces/W-A/search?q=angular

2. Submitted('rxjs', r2), khi r1 đang pending:
   reducer -> loading, query='rxjs', active=r2, items=[]
   Effect -> switchMap unsubscribe r1; GET rxjs/r2

3. Response r2: [A02]
   Effect -> Succeeded(W-A,21,r2,'rxjs',[A02])
   reducer -> ready, items=[A02], active=null

4. Producer cũ phát Succeeded(W-A,21,r1,'angular',[A01])
   reducer -> NO-OP (status không còn loading, ID sai)
   UI -> vẫn [A02], không bị Angular ghi đè

5. Context Changed(W-B,22):
   reducer -> context W-B, idle, items=[], query='', active=null
   Effect -> cancel GET còn lại (nếu có), không gửi GET mới

6. Producer cũ phát Failed(W-A,21,r2,...)
   reducer -> NO-OP vì context và status không khớp
```

Đừng dùng `setTimeout` ngẫu nhiên để “chờ response nhanh hơn” trong test. Ta có thể điều khiển thứ tự nhận action và thời gian phát Observable bằng `TestScheduler` hoặc `HttpTestingController.flush`, rồi assert **cả state cuối lẫn các transition giữa chừng**.

## 15. Lượt mới nhất thắng theo **scope**, không phải theo toàn ứng dụng

Chiến lược một `activeRequestId` duy nhất phù hợp khi màn hình chỉ hiển thị **một bộ kết quả tìm kiếm** tại một thời điểm. Nhưng nếu cùng lúc tải:

- Chi tiết dự án P01.
- Thông báo chưa đọc.
- Danh sách thành viên của workspace.

thì request của thông báo mới hơn **không được hủy request chi tiết dự án** chỉ vì ID có giá trị “lớn hơn”. Đó là các resource độc lập.

### Anti-pattern: một ID cho mọi resource

```ts
// Ý tưởng sai nếu dashboard có nhiều widget tải đồng thời.
let latestRequestId = '';

function startAnyRequest(id: string): void {
  latestRequestId = id;
}

function commitAnyResponse(id: string): boolean {
  return latestRequestId === id;
}
```

Nếu widget A bắt đầu r1, widget B bắt đầu r2, response r1 sẽ bị bỏ dù **A không hề có request mới thay thế**.

### Cách đúng: ID active theo resource key

Mô hình thuần rút gọn sau cho thấy guard theo `resourceKey`:

```ts
interface ResourceEntry<T> {
  readonly activeRequestId: string | null;
  readonly status: 'idle' | 'loading' | 'ready' | 'failed';
  readonly value: T | null;
}

type ResourceMap<T> = Readonly<Record<string, ResourceEntry<T>>>;

function acceptResourceResult<T>(
  state: ResourceMap<T>,
  resourceKey: string,
  requestId: string,
  value: T,
): ResourceMap<T> {
  const entry = state[resourceKey];
  if (!entry ||
      entry.status !== 'loading' ||
      entry.activeRequestId !== requestId) {
    return state;
  }

  return {
    ...state,
    [resourceKey]: {
      ...entry,
      status: 'ready',
      value,
      activeRequestId: null,
    },
  };
}
```

Trong ứng dụng multi-tenant, key logic phải phân biệt **tenant/workspace + loại resource + resource ID**, và state/result vẫn cần generation khi phiên thay đổi. Ví dụ `W-A:project:P01` và `W-B:project:P01` là **hai resource khác nhau** dù cùng ID P01. Tránh tự nối key bằng delimiter nếu ID có thể chứa ký tự gây collision; có thể dùng cấu trúc object lồng nhau hoặc một hàm encode canonical có test.

**Nguyên tắc:** newest-wins phải được áp dụng **trong một luồng có cùng ý nghĩa**, không làm mất những kết quả độc lập vốn đều hợp lệ.

## 16. Phân biệt stale response và response trùng

Ba trường hợp trông giống nhau ở DevTools nhưng có ý nghĩa khác nhau:

| Tình huống | Ví dụ | Hành động đúng |
| --- | --- | --- |
| **Stale**: không còn là lượt active | r1 về sau khi r2 đã active/ready | Reducer bỏ qua, giữ state hiện hành. |
| **Duplicate**: cùng result bị phát lại | `Succeeded(r2)` đến lần thứ hai sau khi đã ready | Reducer bỏ vì status không còn loading. |
| **Invalid/mismatched**: payload không khớp context | Success r2 nhưng workspaceId/query sai hoặc item thuộc workspace khác | Không commit; nếu r2 đang active mà payload vi phạm contract, chuyển failed an toàn và giám sát lỗi dữ liệu. |

**Không dùng mọi response không khớp để chuyển UI về failed.** Nếu r1 đã lỗi thời và r2 đang loading, `Failed(r1)` phải là no-op, không phải lỗi của r2. Chỉ khi **chính response của lượt active** vi phạm schema/contract thì mới hợp lý để kết thúc lượt ấy bằng failed.

### Có nên giữ lịch sử request ID đã xử lý?

Mẫu một request active không cần giữ danh sách mọi ID trước đó: `status==='loading'` + `activeRequestId` là đủ để reject action cũ trong scope hiện hành. Nếu ứng dụng cần chống replay qua restart hoặc bảo đảm xử lý tác vụ đúng một lần, đó là bài toán lớn hơn: persistence của operation state, idempotency key và cơ chế đồng bộ với backend.

### Đừng lấy sự thay đổi của DOM làm bằng chứng duy nhất

Một response stale bị bỏ qua có thể không tạo emission mới từ selector và không thay DOM; **đúng**. Test trực tiếp reducer `expect(afterStale).toBe(beforeStale)` sẽ chứng minh rõ điều này hơn việc chỉ nhìn một dòng HTML không thay đổi.

## 17. RxJS cancellation và những nguồn không được hủy như mong đợi

### `switchMap` với Angular HttpClient

Khi action r2 được chấp nhận, `switchMap` unsubscribe inner HTTP của r1. Với `HttpClient` thông thường, unsubscribe có thể hủy transport nếu còn pending. Nhưng không được suy ra server đã ngừng xử lý, đặc biệt với mutation.

### Promise đã khởi động ngoài luồng

Một Promise có thể được thực thi trước khi một Observable mới được subscribe:

```ts
// Anti-pattern: công việc đã chạy trước khi Observable sở hữu nó.
const pending = fetch('/api/search?q=angular');

// Chuyển Promise thành Observable sau đó không tự làm fetch có thể hủy.
// from(pending) không có quyền rollback một Promise đã được khởi động.
```

Với fetch dùng `AbortController`, phải truyền `signal` và gọi `abort()` theo đúng owner. Ngay cả khi đã abort, một callback/outcome khác vẫn có thể dispatch action cũ; **requestId guard phải ở điểm commit**.

### Stream chia sẻ và caching

`shareReplay` hoặc một service root cache kết quả có thể giữ subscription/giá trị vượt khỏi component. Nếu một Effect unsubscribe r1 nhưng service vẫn emit cache r1 qua một producer khác, Store không được ghi đè dữ liệu r2. Cache phải được khóa theo **workspace, query và phiên bản ngữ cảnh** phù hợp, không dùng một Subject toàn cục `lastResponse$` không có metadata.

### WebSocket và sự kiện server push

Server push không nhất thiết mang `requestId` do client tạo. Khi đó không nên giả vờ mọi push đều là response của một GET. Thiết kế một **action loại khác**, có `resourceKey`, `serverVersion`/sequence và context, rồi áp dụng policy nhận dữ liệu theo nguồn có thẩm quyền. `requestId` phù hợp cho **kết quả một lượt client-initiated**, không đủ để sắp xếp mọi thay đổi từ WebSocket.

## 18. Retry: một lượt logic có thể có nhiều HTTP attempts

Giả sử người dùng submit `angular` với `requestId=r1`. Backend trả 503 và client tự retry hai lần trước khi kết thúc.

Ta cần phân biệt:

- **Logical request r1:** một ý định của người dùng, dùng **cùng correlation ID** đến khi success hoặc failed.
- **HTTP attempts của r1:** GET lần 1, retry lần 2, retry lần 3.
- **Manual retry r2:** khi r1 thất bại cuối cùng và người dùng bấm Thử lại, đó là **một ý định mới**, cần ID mới.

Một biến thể có retry bên trong inner Effect:

```ts
// Minh họa bên trong nhánh command.kind === 'run' của phần 10.
// Đã có request, workspaceId, query, generation, requestId trong scope.
import { HttpErrorResponse } from '@angular/common/http';
import { retry, throwError, timer } from 'rxjs';

function transient(error: unknown): boolean {
  return error instanceof HttpErrorResponse &&
    [0, 408, 429, 500, 502, 503, 504].includes(error.status);
}

const result$ = defer(() => request(workspaceId, query)).pipe(
  retry({
    count: 2,
    delay: (error, attempt) =>
      transient(error)
        ? timer(250 * 2 ** (attempt - 1))
        : throwError(() => error),
  }),
  map(items => SearchApiActions.succeeded({
    workspaceId, generation, requestId, query, items,
  })),
  catchError(() => of(SearchApiActions.failed({
    workspaceId, generation, requestId, query,
    message: 'Không thể tải kết quả tìm kiếm.',
  }))),
);
```

`count:2` nghĩa là **tối đa hai lần thử lại** sau attempt ban đầu, tức tối đa ba HTTP subscriptions cho **cùng requestId**. Một reset hoặc query mới khiến `switchMap` unsubscribe inner, kể cả timer backoff. `Failed(r1)` chỉ phát **sau khi hết ngân sách**; không dùng `Failed → Submit → Failed` làm vòng action không giới hạn.

**Ràng buộc thực tế:** retry chỉ dành cho thao tác an toàn để lặp lại và lỗi có thể phục hồi. Với HTTP 429 cần tôn trọng `Retry-After` từ backend, ví dụ 250/500 ms này **chưa** xử lý header ấy. Với 401/403, xử lý auth/permission thay vì retry mù quáng. Với một mutation POST, tự retry có thể tạo nhiều giao dịch nếu không có idempotency key.

### Vì sao không tạo ID mới cho từng attempt?

Nếu ID bị thay từ r1 thành r1-attempt-2 trong lúc reducer vẫn lưu r1, response thành công cuối có thể bị chặn sai. Request ID trong ví dụ đại diện **lượt logic**, còn số attempt có thể được ghi telemetry riêng. Nếu backend yêu cầu ID riêng cho mỗi transport attempt, giữ **logicalRequestId** ổn định song song **attemptId** và dùng trường thích hợp để guard.

## 19. Request ID không giải quyết xung đột **ghi** ở máy chủ

Khi người dùng sửa một tài liệu, hai yêu cầu PATCH có thể được gửi:

```text
PATCH #1: đổi title thành "Bản nháp A"
PATCH #2: đổi title thành "Bản nháp B"
```

Nếu server xử lý PATCH #2 trước và PATCH #1 sau, **dữ liệu trên server có thể trở về A** dù UI bỏ response #1 bằng requestId. Client newest-wins chỉ ngăn response cũ ghi UI; nó **không bắt server commit theo thứ tự tương ứng**.

### Công cụ đúng cho mutation

| Mục tiêu | Cơ chế thường dùng |
| --- | --- |
| Không áp dụng response của lượt UI cũ | `requestId` + context guard. |
| Ngăn hai writer ghi đè nhau mà không phát hiện | Optimistic concurrency bằng version/`ETag` + `If-Match`, xử lý `409/412`. |
| Retry request tạo đơn hàng mà không tạo đơn trùng | Idempotency key do server hiểu và lưu kết quả operation. |
| Giữ thứ tự một chuỗi mutation client | `concatMap`, nhưng vẫn cần hợp đồng server và xử lý lỗi. |
| Chặn cập nhật từ session không còn quyền | Backend authentication/authorization và policy session. |

### Ví dụ `If-Match`

```ts
// Minh họa HTTP client; không phải phần của GET search trong bài.
const headers = { 'If-Match': documentEtag };

http.patch(
  '/api/documents/doc-42',
  { title: 'Bản nháp B' },
  { headers },
);
```

Server chỉ nhận ghi nếu ETag còn khớp phiên bản hiện hành. Nếu có xung đột, server trả phản hồi thích hợp và client phải có giao diện giải quyết/xác nhận lại. **Không** coi request ID là một “phiên bản tài liệu” đủ để server ngăn lost updates.

### Optimistic UI rollback cũng phải có guard

Nếu UI đã lạc quan hiển thị B, rồi failure của mutation A đến muộn và handler rollback vô điều kiện về giá trị trước A, UI có thể mất B. Rollback phải kiểm tra **operation còn sở hữu trường đang sửa hay không** (operation ID/version) trước khi hoàn tác. Quy tắc correlation không chỉ dành cho GET, nhưng **chiến lược commit** của mutation khác với kết quả tìm kiếm chỉ đọc.

## 20. Unit test reducer: response cũ phải là no-op ngay cả khi đến sai thứ tự

Reducer là hàm thuần, nên không cần `TestBed` hay HTTP để kiểm tra quyết định **có nhận result hay không**. Dựng state thông qua chính các action đã định nghĩa, tránh tự tạo snapshot hợp lệ giả bằng cách bỏ qua transition.

```ts
// search.reducer.spec.ts
import {
  CONTEXT_A,
  CONTEXT_B,
  INITIAL_SEARCH_STATE,
  ITEMS_A,
  ITEMS_B,
} from './search.model';
import type { SearchState, WorkspaceContext } from './search.model';
import { searchReducer } from './search.reducer';
import {
  SearchApiActions,
  SearchPageActions,
  SessionActions,
} from './search.actions';

function inContext(context: WorkspaceContext = CONTEXT_A): SearchState {
  return searchReducer(
    INITIAL_SEARCH_STATE,
    SessionActions.contextChanged({ context }),
  );
}

function start(
  state: SearchState,
  query: string,
  requestId: string,
): SearchState {
  const context = state.context!;
  return searchReducer(state, SearchPageActions.submitted({
    workspaceId: context.workspaceId,
    generation: context.generation,
    requestId,
    query,
  }));
}

function successA(
  state: SearchState,
  requestId: string,
  query: string,
): SearchState {
  return searchReducer(state, SearchApiActions.succeeded({
    workspaceId: 'W-A',
    generation: 21,
    requestId,
    query,
    // Fixture mô phỏng server trả item phù hợp với query đã gửi.
    items: ITEMS_A.filter(item =>
      item.title.toLocaleLowerCase('vi')
        .includes(query.toLocaleLowerCase('vi')),
    ),
  }));
}

function assertInvariant(state: SearchState): void {
  if (state.context === null) {
    expect(state).toEqual(INITIAL_SEARCH_STATE);
    return;
  }

  expect(state.status === 'loading')
    .toBe(state.activeRequestId !== null);

  if (state.status !== 'failed') {
    expect(state.error).toBeNull();
  }

  for (const item of state.items) {
    expect(item.workspaceId).toBe(state.context.workspaceId);
  }
}

describe('searchReducer request correlation', () => {
  it('chỉ success của request đang active được nhận', () => {
    let state = inContext();
    state = start(state, 'angular', 'r1');
    expect(state.status).toBe('loading');
    expect(state.activeRequestId).toBe('r1');

    const wrong = successA(state, 'other', 'angular');
    expect(wrong).toBe(state); // Cùng reference vì reject.

    const accepted = successA(state, 'r1', 'angular');
    expect(accepted.status).toBe('ready');
    expect(accepted.items.map(x => x.id)).toEqual(['A01', 'A02']);
    expect(accepted.activeRequestId).toBeNull();
    expect(accepted.items).not.toBe(ITEMS_A);
    assertInvariant(accepted);

    const repeated = successA(accepted, 'r1', 'angular');
    expect(repeated).toBe(accepted);
  });

  it('r1 trả muộn khi r2 đang loading không được ghi đè query r2', () => {
    let state = inContext();
    state = start(state, 'angular', 'r1');
    state = start(state, 'rxjs', 'r2');

    const beforeStale = state;
    state = successA(state, 'r1', 'angular');

    expect(state).toBe(beforeStale);
    expect(state.status).toBe('loading');
    expect(state.query).toBe('rxjs');
    expect(state.activeRequestId).toBe('r2');
    expect(state.items).toEqual([]);
    assertInvariant(state);

    const ready = successA(state, 'r2', 'rxjs');
    expect(ready.status).toBe('ready');
    expect(ready.query).toBe('rxjs');
    expect(ready.activeRequestId).toBeNull();
    assertInvariant(ready);
  });

  it('failure r1 không được làm r2 thất bại', () => {
    let state = inContext();
    state = start(state, 'angular', 'r1');
    state = start(state, 'rxjs', 'r2');

    const afterOldFailure = searchReducer(
      state,
      SearchApiActions.failed({
        workspaceId: 'W-A',
        generation: 21,
        requestId: 'r1',
        query: 'angular',
        message: 'Lỗi request cũ',
      }),
    );

    expect(afterOldFailure).toBe(state);
    expect(afterOldFailure.status).toBe('loading');
    expect(afterOldFailure.error).toBeNull();
    expect(afterOldFailure.activeRequestId).toBe('r2');
  });

  it('submit cùng query khi loading là no-op, không thay active ID', () => {
    const loading = start(inContext(), 'angular', 'r1');
    const duplicate = start(loading, ' angular ', 'r2');

    expect(duplicate).toBe(loading);
    expect(duplicate.activeRequestId).toBe('r1');
    // Test Effect riêng để chứng minh r2 không hủy GET r1.
  });

  it('clear vô hiệu request pending và không giữ dữ liệu cũ', () => {
    const loading = start(inContext(), 'angular', 'r1');
    const cleared = searchReducer(
      loading,
      SearchPageActions.cleared(),
    );

    expect(cleared.context).toBe(CONTEXT_A);
    expect(cleared.query).toBe('');
    expect(cleared.items).toEqual([]);
    expect(cleared.status).toBe('idle');
    expect(cleared.activeRequestId).toBeNull();

    const afterStale = successA(cleared, 'r1', 'angular');
    expect(afterStale).toBe(cleared);
    assertInvariant(afterStale);
  });

  it('đổi W-A sang W-B xóa dữ liệu W-A trong một transition', () => {
    let state = successA(
      start(inContext(), 'angular', 'r1'),
      'r1',
      'angular',
    );
    expect(state.items.length).toBe(2);

    state = searchReducer(state, SessionActions.contextChanged({
      context: CONTEXT_B,
    }));
    expect(state.context).toBe(CONTEXT_B);
    expect(state.items).toEqual([]);
    expect(state.query).toBe('');
    expect(state.status).toBe('idle');
    expect(state.activeRequestId).toBeNull();

    const stale = successA(state, 'r1', 'angular');
    expect(stale).toBe(state);
    assertInvariant(stale);
  });

  it('cùng W-A nhưng generation mới phải loại response phiên cũ', () => {
    const loading = start(inContext(), 'angular', 'r1');
    const nextSession = searchReducer(
      loading,
      SessionActions.contextChanged({
        context: { workspaceId: 'W-A', generation: 23 },
      }),
    );
    expect(nextSession.items).toEqual([]);
    expect(nextSession.context?.generation).toBe(23);
    expect(successA(nextSession, 'r1', 'angular')).toBe(nextSession);
  });

  it('response sai workspace trong payload không được coi là ready', () => {
    const loading = start(inContext(), 'angular', 'r1');
    const invalid = searchReducer(
      loading,
      SearchApiActions.succeeded({
        workspaceId: 'W-A',
        generation: 21,
        requestId: 'r1',
        query: 'angular',
        items: ITEMS_B, // Mismatch dù header nói W-A.
      }),
    );

    expect(invalid.status).toBe('failed');
    expect(invalid.items).toEqual([]);
    expect(invalid.error).toContain('workspace');
    assertInvariant(invalid);
  });
});
```

### Hai loại assertion không nên lẫn

`expect(stale).toBe(previous)` kiểm tra **chính xác cùng object reference**: reducer không thay state vì response stale. `toEqual(...)` chỉ kiểm tra nội dung tương đương, có thể không phát hiện việc reducer tạo object mới không cần thiết.

### Kiểm tra status giữa đường, không chỉ cuối

Nếu test chỉ chạy toàn bộ chuỗi r1 → r2 → r1 stale → r2 success rồi assert state cuối ready, vẫn có thể bỏ sót việc r1 tạm thời làm UI hiện sai trước r2. Hãy assert ngay **sau stale action** rằng state còn loading r2, không có dữ liệu r1 và reference chưa đổi.

## 21. Kiểm thử result guard với failure, retry và logout

Một API lỗi rồi user bấm Thử lại phải sinh **request ID mới**, nhưng lỗi cũ đến sau không được làm hỏng lượt retry:

```ts
// Bổ sung trong search.reducer.spec.ts
describe('failure/retry/logout', () => {
  it('failure hợp lệ kết thúc r1; retry r2 nhận kết quả mới', () => {
    const loading = start(inContext(), 'rxjs', 'r1');
    const failed = searchReducer(loading, SearchApiActions.failed({
      workspaceId: 'W-A',
      generation: 21,
      requestId: 'r1',
      query: 'rxjs',
      message: 'Không thể tải kết quả tìm kiếm.',
    }));

    expect(failed.status).toBe('failed');
    expect(failed.activeRequestId).toBeNull();
    expect(failed.error).not.toBeNull();

    const retry = searchReducer(failed, SearchPageActions.retryClicked({
      workspaceId: 'W-A',
      generation: 21,
      requestId: 'r2',
    }));
    expect(retry.status).toBe('loading');
    expect(retry.activeRequestId).toBe('r2');
    expect(retry.error).toBeNull();

    const oldFailure = searchReducer(retry, SearchApiActions.failed({
      workspaceId: 'W-A',
      generation: 21,
      requestId: 'r1',
      query: 'rxjs',
      message: 'Lỗi cũ đã được replay',
    }));
    expect(oldFailure).toBe(retry);

    const ready = successA(retry, 'r2', 'rxjs');
    expect(ready.status).toBe('ready');
    expect(ready.activeRequestId).toBeNull();
    assertInvariant(ready);
  });

  it('logout xóa state và từ chối success/failure cũ', () => {
    const loading = start(inContext(), 'angular', 'r1');
    const loggedOut = searchReducer(
      loading,
      SessionActions.contextChanged({ context: null }),
    );
    expect(loggedOut).toEqual(INITIAL_SEARCH_STATE);

    const oldSuccess = successA(loggedOut, 'r1', 'angular');
    const oldFailure = searchReducer(
      oldSuccess,
      SearchApiActions.failed({
        workspaceId: 'W-A',
        generation: 21,
        requestId: 'r1',
        query: 'angular',
        message: 'Đến muộn',
      }),
    );

    expect(oldSuccess).toBe(loggedOut);
    expect(oldFailure).toBe(loggedOut);
    assertInvariant(oldFailure);
  });

  it('sai query với đúng requestId cũng bị từ chối', () => {
    const loading = start(inContext(), 'rxjs', 'r9');
    const wrongQuery = successA(loading, 'r9', 'angular');
    expect(wrongQuery).toBe(loading);
    expect(wrongQuery.query).toBe('rxjs');
    expect(wrongQuery.status).toBe('loading');
  });
});
```

**Lưu ý bố cục:** khối này tiếp tục sử dụng các helper `inContext`, `start`, `successA` và `assertInvariant` ở phần 20. Trong dự án, đặt các describe trong cùng spec hoặc đưa helper chung vào test utilities rõ owner; không import một file helper chưa được tạo.

## 22. Unit test selector: dữ liệu được đọc đúng trạng thái

Selector cũng là hàm thuần và không có quyền dispatch. Ta có thể kiểm tra ViewModel với root state giả:

```ts
// search.selectors.spec.ts
import {
  CONTEXT_A,
  INITIAL_SEARCH_STATE,
  ITEMS_A,
} from './search.model';
import {
  selectSearchVm,
  selectResultCount,
} from './search.selectors';

describe('search selectors', () => {
  it('ready cung cấp đúng dữ liệu và count', () => {
    const search = {
      ...INITIAL_SEARCH_STATE,
      context: CONTEXT_A,
      query: 'angular',
      items: ITEMS_A,
      status: 'ready' as const,
      activeRequestId: null,
    };
    const root = { search };

    const vm = selectSearchVm(root);
    expect(vm.context).toBe(CONTEXT_A);
    expect(vm.query).toBe('angular');
    expect(vm.items.map(item => item.id)).toEqual(['A01', 'A02']);
    expect(vm.status).toBe('ready');
    expect(selectResultCount(root)).toBe(2);
  });

  it('loading không báo đã có kết quả ready', () => {
    const root = {
      search: {
        ...INITIAL_SEARCH_STATE,
        context: CONTEXT_A,
        query: 'rxjs',
        status: 'loading' as const,
        activeRequestId: 'r2',
        items: ITEMS_A, // Mô phỏng cache giữ lại trong biến thể UX khác.
      },
    };
    expect(selectResultCount(root)).toBe(0);
    expect(selectSearchVm(root).status).toBe('loading');
  });

  it('memoized selector tái sử dụng result cho cùng input', () => {
    const root = { search: INITIAL_SEARCH_STATE };
    const a = selectSearchVm(root);
    const b = selectSearchVm(root);
    expect(a).toBe(b);
  });
});
```

Trong ví dụ này `selectResultCount` chỉ trả số phần tử khi ready; ở một UX có stale cache, count “0” trong loading là **count kết quả đã xác nhận hiện có thể hiển thị**, không có nghĩa cache trống. Hãy đặt tên selector theo nghĩa nghiệp vụ để consumer không hiểu sai.

## 23. Marble test: request trùng không hủy request hợp lệ, request mới thắng

Hàm `buildSearchResults` là một Observable pipeline có tham số. Có thể dùng RxJS `TestScheduler` để kiểm tra **action output và subscription timeline**, không phải chạy HTTP thật hay chờ thời gian ngẫu nhiên.

### Case A: r1 → lặp r1 → r2 → cancel

```ts
// search.effects.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { CONTEXT_A, ITEMS_A } from './search.model';
import { SearchApiActions } from './search.actions';
import {
  buildSearchResults,
} from './search.effects';
import type { SearchCommand } from './search.effects';

describe('buildSearchResults', () => {
  it('không resubscribe khi lặp cùng ID, nhưng hủy r1 khi r2 tới', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
    let calls = 0;

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions,
    }) => {
      const run1: SearchCommand = {
        kind: 'run',
        workspaceId: 'W-A',
        generation: 21,
        query: 'angular',
        requestId: 'r1',
      };
      const run2: SearchCommand = {
        kind: 'run',
        workspaceId: 'W-A',
        generation: 21,
        query: 'rxjs',
        requestId: 'r2',
      };

      const commands$ = hot('-a--a--b--c----|', {
        a: run1,
        b: run2,
        c: { kind: 'cancel' } as SearchCommand,
      });

      const requestA$ = cold('--------x|', {
        x: [ITEMS_A[0]],
      });
      const requestB$ = cold('--y|', {
        y: [ITEMS_A[1]],
      });

      const result$ = buildSearchResults(commands$, (_, query) => {
        calls++;
        return query === 'angular' ? requestA$ : requestB$;
      });

      expectObservable(result$).toBe('---------s-----|', {
        s: SearchApiActions.succeeded({
          workspaceId: 'W-A',
          generation: 21,
          requestId: 'r2',
          query: 'rxjs',
          items: [ITEMS_A[1]],
        }),
      });

      expectSubscriptions(requestA$.subscriptions).toBe('-^-----!');
      expectSubscriptions(requestB$.subscriptions).toBe('-------^--!');
    });

    expect(calls).toBe(2); // r1 và r2, không có request thứ ba.
  });
});
```

**Timeline với frame ảo (mỗi dấu `-` là một frame):**

```text
Frame 1:  run(r1/angular)   -> subscribe request A
Frame 4:  run(r1/angular)   -> distinctUntilChanged bỏ duplicate
Frame 7:  run(r2/rxjs)      -> unsubscribe A, subscribe B
Frame 9:  B phát success    -> result action cho r2
Frame 10: cancel           -> không gửi GET mới
Frame 15: nguồn commands$ hoàn tất
```

**Điều test chứng minh:** một command r1 bị replay liền kề không khởi động lại GET r1; một command mới r2 đã được chấp nhận khiến inner A bị hủy; action duy nhất phát ra là success r2.

### Case B: clear/logout khi GET chưa trả dữ liệu

```ts
it('cancel pending GET khiến không có result action nào', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const input$ = hot('-a----c----|', {
      a: {
        kind: 'run',
        workspaceId: 'W-A',
        generation: 21,
        query: 'angular',
        requestId: 'r1',
      } as SearchCommand,
      c: { kind: 'cancel' } as SearchCommand,
    });

    const pending$ = cold('----------x|', {
      x: [ITEMS_A[0]],
    });
    const output$ = buildSearchResults(input$, () => pending$);

    expectObservable(output$).toBe('-----------|');
    expectSubscriptions(pending$.subscriptions).toBe('-^----!');
  });
});
```

Ở frame 6, `cancel` khiến `switchMap` unsubscribe GET A đang chờ; không có success dù GET giả nếu còn subscription sẽ phát sau đó. **Guard reducer vẫn phải được test riêng**, vì một producer khác có thể dispatch action success cũ mà không đi qua pipeline này.

## 24. Marble test: lỗi ở GET cũ không làm mất khả năng tìm lại

Một HTTP error phải tạo `Failed` cho chính lượt của nó, **không làm toàn Effect kết thúc**. Nếu người dùng gửi một request hợp lệ sau lỗi, pipeline vẫn phải nhận được.

```ts
it('lỗi r1 rồi request r2 vẫn cho success', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  let calls = 0;

  scheduler.run(({ hot, cold, expectObservable }) => {
    const input$ = hot('-a----b------|', {
      a: {
        kind: 'run',
        workspaceId: 'W-A',
        generation: 21,
        requestId: 'r1',
        query: 'angular',
      } as SearchCommand,
      b: {
        kind: 'run',
        workspaceId: 'W-A',
        generation: 21,
        requestId: 'r2',
        query: 'rxjs',
      } as SearchCommand,
    });

    const error$ = cold('--#', undefined, new Error('HTTP 503'));
    const ok$ = cold('--y|', { y: [ITEMS_A[1]] });

    const output$ = buildSearchResults(input$, () =>
      ++calls === 1 ? error$ : ok$,
    );

    expectObservable(output$).toBe('---f----s----|', {
      f: SearchApiActions.failed({
        workspaceId: 'W-A',
        generation: 21,
        requestId: 'r1',
        query: 'angular',
        message: 'Không thể tải kết quả tìm kiếm.',
      }),
      s: SearchApiActions.succeeded({
        workspaceId: 'W-A',
        generation: 21,
        requestId: 'r2',
        query: 'rxjs',
        items: [ITEMS_A[1]],
      }),
    });
  });

  expect(calls).toBe(2);
});
```

**Giải thích:** r1 phát failure tại frame 3, r2 được nhận tại frame 6 và phát success tại frame 8. Nếu đặt `catchError` **ngoài `switchMap`** rồi thay bằng một `of(Failed)` kết thúc, outer command stream có thể hoàn tất sau r1, khiến r2 không còn consumer.

### Cần test wrapper với Store thật nữa

Những marble test trên bắt đầu từ `SearchCommand`, nghĩa là chúng **giả định** request action đã qua reducer gate. Chúng chưa chứng minh `Submitted(r2)` không hợp lệ đã bị wrapper NgRx lọc khỏi command stream. Đó là trách nhiệm của bài integration test Store + Effects + HTTP ở phần tiếp theo.

### Một bẫy khi assert thời gian ảo

Không kiểm tra `calls` **ngay trước khi `scheduler.run` hoàn tất**: khi ấy Observable có thể chưa được subscribe. Đặt biến đếm ngoài callback, để scheduler flush, sau đó assert; cách này không phụ thuộc vào wall-clock timer.

## 25. Integration test: một request đang chạy không bị submit trùng hủy

Một reducer có thể trả state cũ khi action submit trùng, **nhưng action vẫn được đưa tới Effects**. Kiểm thử tích hợp phải xác minh wrapper `filter` ở phần 11 thực sự không cho action trùng đi tới `switchMap`.

```ts
// search.http.spec.ts
import { provideHttpClient, type HttpRequest } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideState, provideStore } from '@ngrx/store';

import { CONTEXT_A, CONTEXT_B, INITIAL_SEARCH_STATE, ITEMS_A, ITEMS_B }
  from './search.model';
import type { SearchState } from './search.model';
import {
  SearchApiActions,
  SearchPageActions,
  SessionActions,
} from './search.actions';
import { searchFeature } from './search.selectors';
import { loadSearch } from './search.effects';

const matches = (workspaceId: string, query: string) =>
  (request: HttpRequest<unknown>): boolean =>
    request.url === '/api/workspaces/' + workspaceId + '/search' &&
    request.params.get('q') === query;

describe('Search Store + Effects + HttpClient', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideState(searchFeature),
        provideEffects({ loadSearch }),
      ],
    });
  });

  it('submit trùng không mở request mới, cũng không hủy request r1', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let latest!: SearchState;
    const sub = store.select(searchFeature.selectSearchState)
      .subscribe(state => { latest = state; });

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 21,
      requestId: 'r1', query: 'angular',
    }));

    const request1 = backend.expectOne(matches('W-A', 'angular'));
    expect(latest.status).toBe('loading');
    expect(latest.activeRequestId).toBe('r1');
    expect(request1.cancelled).toBeFalse();

    // Người dùng submit lại cùng query, nhưng reducer không nhận r2.
    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 21,
      requestId: 'r2', query: ' angular ',
    }));

    expect(latest.activeRequestId).toBe('r1');
    expect(request1.cancelled).toBeFalse();
    backend.expectNone(matches('W-A', 'angular')); // Không có GET #2.

    request1.flush([ITEMS_A[0]]);
    expect(latest.status).toBe('ready');
    expect(latest.items.map(item => item.id)).toEqual(['A01']);
    backend.expectNone(req => req.url.includes('/search'));

    sub.unsubscribe();
    backend.verify();
  });
});
```

**Ba kết luận được kiểm tra riêng:**

1. Reducer giữ `activeRequestId=r1` vì r2 là no-op.
2. Effect không gửi request mới cho r2 và **không unsubscribe request r1**.
3. Response r1 vẫn có thể hoàn tất và đưa state sang ready.

Nếu đặt bước kiểm tra request ID sau `switchMap`, test `request1.cancelled` hoặc trạng thái ready sẽ thất bại; màn hình có thể kẹt loading với r1 đã bị hủy.

### Case bổ sung: `Context Changed` trùng không được hủy GET

```ts
// Thêm vào cùng describe của search.http.spec.ts.
it('lặp cùng context/generation không làm hủy request hiện hành', () => {
  const store = TestBed.inject(Store);
  const backend = TestBed.inject(HttpTestingController);
  let latest!: SearchState;
  const sub = store.select(searchFeature.selectSearchState)
    .subscribe(state => { latest = state; });

  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
  store.dispatch(SearchPageActions.submitted({
    workspaceId: 'W-A',
    generation: 21,
    requestId: 'r1',
    query: 'angular',
  }));
  const request = backend.expectOne(matches('W-A', 'angular'));
  const activeBeforeDuplicate = latest;

  // Payload tương đương về ngữ nghĩa, không phải phiên mới.
  store.dispatch(SessionActions.contextChanged({
    context: { workspaceId: 'W-A', generation: 21 },
  }));

  expect(latest).toBe(activeBeforeDuplicate);
  expect(request.cancelled).toBeFalse();
  expect(latest.activeRequestId).toBe('r1');

  request.flush([ITEMS_A[0]]);
  expect(latest.status).toBe('ready');
  sub.unsubscribe();
  backend.verify();
});
```

Nếu để mọi `Context Changed` đi thẳng tới `switchMap → EMPTY` mà không phân biệt context thực sự thay đổi, test này phát hiện GET bị hủy trong khi reducer vẫn giữ `loading(r1)`. `distinctUntilChanged(sameContext)` ở `contextCancel$` chặn trường hợp lặp liên tiếp cùng workspace/generation.

## 26. Integration test: kết quả r1 không được ghi đè r2 và request bị hủy

`HttpTestingController` xác minh tầng HTTP; dispatch một action kết quả cũ trực tiếp vào Store để kiểm tra reducer guard **khi source ngoài Effect vẫn có thể phát action**.

```ts
// Bổ sung vào search.http.spec.ts
it('r2 thay r1; late success/failure của r1 không thay state r2', () => {
  const store = TestBed.inject(Store);
  const backend = TestBed.inject(HttpTestingController);
  let latest!: SearchState;
  const sub = store.select(searchFeature.selectSearchState)
    .subscribe(state => { latest = state; });

  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
  store.dispatch(SearchPageActions.submitted({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular',
  }));
  const requestA = backend.expectOne(matches('W-A', 'angular'));

  store.dispatch(SearchPageActions.submitted({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r2', query: 'rxjs',
  }));
  expect(requestA.cancelled).toBeTrue();
  expect(latest.activeRequestId).toBe('r2');
  expect(latest.query).toBe('rxjs');

  // Từ producer khác, success cũ tới trong lúc r2 còn pending.
  const beforeOldResult = latest;
  store.dispatch(SearchApiActions.succeeded({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular',
    items: [ITEMS_A[0]],
  }));
  expect(latest).toBe(beforeOldResult);
  expect(latest.status).toBe('loading');

  // Tương tự, failure r1 cũng không được làm r2 failed.
  store.dispatch(SearchApiActions.failed({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular', message: 'Lỗi cũ',
  }));
  expect(latest).toBe(beforeOldResult);
  expect(latest.error).toBeNull();

  const requestB = backend.expectOne(matches('W-A', 'rxjs'));
  requestB.flush([ITEMS_A[1]]);

  expect(latest.status).toBe('ready');
  expect(latest.query).toBe('rxjs');
  expect(latest.items.map(item => item.id)).toEqual(['A02']);
  expect(latest.activeRequestId).toBeNull();

  // Replay success cũ sau khi r2 ready vẫn không được ghi đè.
  const afterB = latest;
  store.dispatch(SearchApiActions.succeeded({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular',
    items: ITEMS_A,
  }));
  expect(latest).toBe(afterB);
  expect(latest.items.map(item => item.id)).toEqual(['A02']);

  sub.unsubscribe();
  backend.verify({ ignoreCancelled: true });
});
```

**Hai lớp cùng được xác nhận:**

- `requestA.cancelled===true` là bằng chứng **client unsubscribe GET cũ**, không phải server rollback.
- `expect(latest).toBe(beforeOldResult)` là bằng chứng **reducer không commit action cũ**, dù action do nguồn khác dispatch trực tiếp vào Store.

**Đừng `flush` một `TestRequest` đã bị hủy** để mô phỏng response cũ; không phải cơ chế RxJS HTTP cancellation mà ta đang kiểm thử. Hãy phát action cũ trực tiếp vào reducer/Store như ví dụ.

## 27. Integration test: context generation và logout

Việc chuyển ngữ cảnh phải đồng thời reset state và phát tín hiệu hủy GET. Đặc biệt, **đăng nhập lại cùng workspace ID với generation mới** vẫn phải loại response cũ.

```ts
// Bổ sung vào search.http.spec.ts
it('đổi W-A/21 sang W-B/22 hủy request và không lộ dữ liệu cũ', () => {
  const store = TestBed.inject(Store);
  const backend = TestBed.inject(HttpTestingController);
  let latest!: SearchState;
  const sub = store.select(searchFeature.selectSearchState)
    .subscribe(state => { latest = state; });

  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
  store.dispatch(SearchPageActions.submitted({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular',
  }));
  const pendingA = backend.expectOne(matches('W-A', 'angular'));

  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_B }));
  expect(pendingA.cancelled).toBeTrue();
  expect(latest.context).toBe(CONTEXT_B);
  expect(latest.items).toEqual([]);
  expect(latest.status).toBe('idle');
  expect(latest.activeRequestId).toBeNull();

  store.dispatch(SearchPageActions.submitted({
    workspaceId: 'W-B', generation: 22,
    requestId: 'r2', query: 'signal',
  }));
  const pendingB = backend.expectOne(matches('W-B', 'signal'));

  // Replay kết quả W-A dù W-B đang loading.
  const beforeStale = latest;
  store.dispatch(SearchApiActions.succeeded({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular',
    items: ITEMS_A,
  }));
  expect(latest).toBe(beforeStale);

  pendingB.flush([ITEMS_B[0]]);
  expect(latest.context).toBe(CONTEXT_B);
  expect(latest.items.map(item => item.id)).toEqual(['B01']);
  expect(latest.status).toBe('ready');

  sub.unsubscribe();
  backend.verify({ ignoreCancelled: true });
});

it('logout khiến pending GET bị hủy; không tự gửi GET mới', () => {
  const store = TestBed.inject(Store);
  const backend = TestBed.inject(HttpTestingController);
  let latest!: SearchState;
  const sub = store.select(searchFeature.selectSearchState)
    .subscribe(state => { latest = state; });

  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
  store.dispatch(SearchPageActions.submitted({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular',
  }));
  const pending = backend.expectOne(matches('W-A', 'angular'));

  store.dispatch(SessionActions.contextChanged({ context: null }));
  expect(pending.cancelled).toBeTrue();
  expect(latest).toEqual(INITIAL_SEARCH_STATE);

  store.dispatch(SearchApiActions.failed({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular',
    message: 'Lỗi đến sau logout',
  }));
  expect(latest).toEqual(INITIAL_SEARCH_STATE);
  backend.expectNone(req => req.url.includes('/search'));

  sub.unsubscribe();
  backend.verify({ ignoreCancelled: true });
});
```

Khi tổ chức file test thật, đặt hai `it(...)` này **bên trong cùng `describe('Search Store + Effects + HttpClient', ...)`**, để chúng nhận `beforeEach` thiết lập providers. Bài học chia khối để người đọc tập trung vào từng kịch bản.

### Không kiểm tra riêng workspaceId

Nếu user logout W-A/21 rồi login lại W-A/23, một guard chỉ so `workspaceId==='W-A'` sẽ không phân biệt hai phiên. `generation` phải được cấp mới khi ngữ cảnh thay thế, và reducer cần so cùng generation với result. Test unit ở phần 20 đã chứng minh điều này; có thể thêm integration test hai lần `Context Changed` cùng workspace khác generation khi sản phẩm có workflow đó.

## 28. Integration test: lỗi hợp lệ, manual retry và reset

Một failure hợp lệ phải kết thúc **đúng lượt**, không tự tạo vòng retry. User bấm Thử lại sẽ tạo ID mới, và reset trong lúc pending sẽ hủy GET mà không tự mở request mới.

```ts
// Bổ sung trong describe của search.http.spec.ts
it('GET r1 lỗi; chỉ retryClick r2 mới tạo GET kế tiếp', () => {
  const store = TestBed.inject(Store);
  const backend = TestBed.inject(HttpTestingController);
  let latest!: SearchState;
  const sub = store.select(searchFeature.selectSearchState)
    .subscribe(state => { latest = state; });

  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
  store.dispatch(SearchPageActions.submitted({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'rxjs',
  }));
  backend.expectOne(matches('W-A', 'rxjs')).flush('unavailable', {
    status: 503, statusText: 'Service Unavailable',
  });

  expect(latest.status).toBe('failed');
  expect(latest.error).toBe('Không thể tải kết quả tìm kiếm.');
  expect(latest.activeRequestId).toBeNull();
  backend.expectNone(req => req.url.includes('/search'));

  store.dispatch(SearchPageActions.retryClicked({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r2',
  }));
  expect(latest.status).toBe('loading');
  expect(latest.activeRequestId).toBe('r2');

  backend.expectOne(matches('W-A', 'rxjs')).flush([ITEMS_A[1]]);
  expect(latest.status).toBe('ready');
  expect(latest.items.map(item => item.id)).toEqual(['A02']);
  expect(latest.error).toBeNull();

  sub.unsubscribe();
  backend.verify();
});

it('clear khi GET pending trả idle, hủy transport và chặn result cũ', () => {
  const store = TestBed.inject(Store);
  const backend = TestBed.inject(HttpTestingController);
  let latest!: SearchState;
  const sub = store.select(searchFeature.selectSearchState)
    .subscribe(state => { latest = state; });

  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
  store.dispatch(SearchPageActions.submitted({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular',
  }));
  const request = backend.expectOne(matches('W-A', 'angular'));

  store.dispatch(SearchPageActions.cleared());
  expect(request.cancelled).toBeTrue();
  expect(latest.status).toBe('idle');
  expect(latest.query).toBe('');
  expect(latest.items).toEqual([]);
  expect(latest.activeRequestId).toBeNull();

  const idle = latest;
  store.dispatch(SearchApiActions.succeeded({
    workspaceId: 'W-A', generation: 21,
    requestId: 'r1', query: 'angular',
    items: ITEMS_A,
  }));
  expect(latest).toBe(idle);
  backend.expectNone(req => req.url.includes('/search'));

  sub.unsubscribe();
  backend.verify({ ignoreCancelled: true });
});
```

**Nhận xét:** `catchError` ở inner GET đảm bảo failure r1 không giết Effect; lần retry r2 tiếp tục được xử lý. `Cleared` đi vào nhánh cancel, nên `switchMap` không chờ GET cũ hoàn tất. Reducer guard làm stale success sau clear trở thành no-op.

### Một giới hạn về scheduling

Ví dụ integration điều khiển response qua `HttpTestingController.flush` thay vì chờ mạng. Với cấu hình Angular/NgRx khác nhau, `TestBed` có thể cần đồng bộ hóa effects hoặc change detection phù hợp trước khi assert, nhưng **không** nên thay bằng `sleep(300)`. Hãy quan sát actual request/selector emission và flush các task được test runner hỗ trợ.

## 29. DOM test: query mới và workspace mới phải hiện đúng kết quả

Reducer và Effect có thể đúng nhưng template vẫn hiển thị cache riêng từ một component field hoặc form draft của workspace cũ. Test DOM dùng **component thật**, Store/Effect thật và HTTP testing backend để kiểm tra consumer Angular Signals.

```ts
// search-page.component.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideState, provideStore } from '@ngrx/store';
import { CONTEXT_A, CONTEXT_B, ITEMS_A }
  from './search.model';
import { SearchPageActions, SessionActions }
  from './search.actions';
import { searchFeature } from './search.selectors';
import { loadSearch } from './search.effects';
import { SearchPageComponent } from './search-page.component';

describe('SearchPageComponent with real Store', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [SearchPageComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideState(searchFeature),
        provideEffects({ loadSearch }),
      ],
    });
  });

  it('render theo result active, không theo success cũ', () => {
    const fixture = TestBed.createComponent(SearchPageComponent);
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Chưa có workspace');

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    fixture.detectChanges();

    const input = fixture.nativeElement.querySelector(
      '#search-query',
    ) as HTMLInputElement;
    const form = fixture.nativeElement.querySelector('form')
      as HTMLFormElement;
    const submit = () => form.dispatchEvent(new Event('submit', {
      bubbles: true,
      cancelable: true,
    }));

    input.value = 'angular';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    submit();
    fixture.detectChanges();

    const first = backend.expectOne(req =>
      req.url === '/api/workspaces/W-A/search' &&
      req.params.get('q') === 'angular',
    );
    expect(fixture.nativeElement.textContent).toContain('Đang tìm');

    // Submit trùng không gửi GET thứ hai hoặc hủy GET đầu.
    submit();
    expect(first.cancelled).toBeFalse();
    backend.expectNone(req =>
      req.url === '/api/workspaces/W-A/search' &&
      req.params.get('q') === 'angular',
    );
    first.flush([ITEMS_A[0]]);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Angular Signals');

    input.value = 'rxjs';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    submit();
    fixture.detectChanges();

    const second = backend.expectOne(req =>
      req.url === '/api/workspaces/W-A/search' &&
      req.params.get('q') === 'rxjs',
    );
    expect(fixture.nativeElement.textContent)
      .not.toContain('Angular Signals'); // Đang loading mới.
    second.flush([ITEMS_A[1]]);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('RxJS trong Angular');
    expect(fixture.nativeElement.textContent)
      .not.toContain('Angular Signals');

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_B }));
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .not.toContain('RxJS trong Angular');
    expect(input.value).toBe('');

    fixture.destroy();
    backend.verify();
  });

  it('draft chưa submit của W-A bị xóa dù applied query đều rỗng', () => {
    const fixture = TestBed.createComponent(SearchPageComponent);
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    fixture.detectChanges();
    const input = fixture.nativeElement.querySelector(
      '#search-query',
    ) as HTMLInputElement;

    input.value = 'Bản nháp riêng của W-A';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    expect(input.value).toBe('Bản nháp riêng của W-A');

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_B }));
    fixture.detectChanges();
    expect(input.value).toBe('');

    backend.expectNone(req => req.url.includes('/search'));
    fixture.destroy();
    backend.verify();
  });

  it('reset giữa chừng xóa kết quả và hủy HTTP', () => {
    const fixture = TestBed.createComponent(SearchPageComponent);
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    fixture.detectChanges();

    const input = fixture.nativeElement.querySelector(
      '#search-query',
    ) as HTMLInputElement;
    input.value = 'angular';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    (fixture.nativeElement.querySelector('form') as HTMLFormElement)
      .dispatchEvent(new Event('submit', {
        bubbles: true,
        cancelable: true,
      }));
    const pending = backend.expectOne(req =>
      req.url === '/api/workspaces/W-A/search',
    );

    (fixture.nativeElement.querySelector('#clear-search')
      as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(pending.cancelled).toBeTrue();
    expect(input.value).toBe('');
    expect(fixture.nativeElement.textContent)
      .toContain('Nhập từ khóa');
    expect(fixture.nativeElement.textContent)
      .not.toContain('Angular Signals');

    fixture.destroy();
    backend.verify({ ignoreCancelled: true });
  });
});
```

### Test DOM có giới hạn gì?

Nó chứng minh template, form, dispatcher, Store, Effect và HTTP testing backend phối hợp với nhau trong **một trình duyệt/test runner**. Không chứng minh backend trả dữ liệu đúng quyền hoặc server mutation đã được rollback. Những vấn đề đó phải được kiểm tra ở API contract, backend integration và policy cache/authorization.

### Angular Signals và lịch change detection

`store.selectSignal(selectSearchVm)` cung cấp Signal cho component. Khi state được cập nhật, Angular đánh dấu view đọc Signal để kiểm tra lại. Test gọi `fixture.detectChanges()` sau dispatch/flush; đừng khẳng định DOM đã repaint ngay trong cùng call stack với `dispatch`.

## 30. Một kiểm thử tổ hợp bất biến theo chuỗi action

Đối với race, có thể dùng các **chuỗi hành động ngắn xác định** để kiểm tra bất biến sau từng bước, thay vì chỉ kiểm tra một kết quả cuối. Đây là kỹ thuật bổ sung, không thay thế expected outcomes của những test trên.

```ts
// Bổ sung vào search.reducer.spec.ts, dùng helpers phần 20.
import type { Action } from '@ngrx/store';

it('mọi chuỗi ba action mẫu vẫn giữ bất biến', () => {
  const actions: readonly Action[] = [
    SessionActions.contextChanged({ context: CONTEXT_A }),
    SessionActions.contextChanged({ context: CONTEXT_B }),
    SessionActions.contextChanged({ context: null }),
    SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 21,
      requestId: 'r1', query: 'angular',
    }),
    SearchPageActions.cleared(),
    SearchApiActions.succeeded({
      workspaceId: 'W-A', generation: 21,
      requestId: 'r1', query: 'angular',
      items: ITEMS_A,
    }),
    SearchApiActions.failed({
      workspaceId: 'W-A', generation: 21,
      requestId: 'r1', query: 'angular', message: 'HTTP 503',
    }),
  ];

  for (const a of actions) {
    for (const b of actions) {
      for (const c of actions) {
        let state: SearchState = INITIAL_SEARCH_STATE;
        for (const action of [a, b, c]) {
          state = searchReducer(state, action);
          assertInvariant(state);
        }
      }
    }
  }
});
```

Có **7³ = 343 chuỗi**, mỗi chuỗi kiểm tra invariant sau cả ba bước. Những thứ tự vô lý (result đến khi chưa có request) phải trở thành **no-op**, không làm state sụp đổ. Trong dự án, có thể thêm property-based testing có seed và shrinking; không dùng random không seed trong CI làm bug khó tái hiện.

**Giới hạn:** một reducer luôn trả initial state cũng có thể giữ nhiều bất biến. Cần kết hợp kiểm thử cụ thể “r2 success tạo ready”, “r1 cũ no-op”, “logout xóa dữ liệu” và test HTTP/DOM để chứng minh **đúng hành vi**, không chỉ state luôn hợp lệ.

## 31. Chẩn đoán khi kết quả cũ xuất hiện trong UI

Đừng bắt đầu bằng cách thêm `detectChanges()` hoặc `setTimeout`. Cần xác định **lỗi xảy ra tại tầng nào**:

| Triệu chứng | Kiểm tra đầu tiên | Nguyên nhân thường gặp |
| --- | --- | --- |
| Màn hình RxJS bỗng hiện Angular sau vài giây | Timeline action `Succeeded` + state diff | Reducer nhận result r1 khi r2 đã active/ready. |
| Result r1 đã bị bỏ nhưng vẫn có GET trong Network | Subscription/cancellation của Effect | Không có cancel signal, dùng `mergeMap` hoặc subscribe HTTP thủ công. |
| Submit trùng khiến màn hình kẹt loading | Reducer activeRequestId + request cancellation | Action no-op vẫn tới `switchMap`, hủy GET hợp lệ. |
| GET r2 thành công nhưng state không nhận | requestId trong response/action | ID bị tạo lại ở mapper; response gắn sai query/context. |
| Lỗi r1 hiện sau khi r2 ready | Guard cho `Failed` | Chỉ guard `Succeeded`, không guard error. |
| Logout rồi login cùng W-A thấy dữ liệu cũ | `generation` và root Store scope | Chỉ so workspace ID hoặc session epoch không tăng. |
| Hai widget độc lập làm mất kết quả của nhau | Phạm vi của active ID | Dùng một global `activeRequestId` cho nhiều resource. |
| Store đúng nhưng ô input còn text của tài khoản trước | Reactive Form draft | Chỉ đồng bộ form theo query, không theo context/generation. |
| UI “đúng” nhưng server lưu bản cũ | ETag/version/idempotency | Nhầm client response guard với server concurrency control. |
| CI đôi khi pass/đôi khi fail | Lịch test | Dùng timer/network thật thay vì chủ động flush response. |
| GET bị hủy khi Session Coordinator phát trùng context | `contextCancel$` | Hủy mọi Context Changed mà không dedupe event no-op. |

### Thứ tự debug có ích

```text
1. User intent: query/workspace có thực sự đổi không?
2. Action: Submitted(requestId, generation, workspaceId, query)
3. Reducer: action được chấp nhận hay no-op?
4. Store: activeRequestId / status / query ngay SAU reducer
5. Effect gate: có cho action vào run$ không?
6. Transport: GET nào được subscribe, GET nào bị unsubscribe?
7. Result action: có giữ nguyên correlation metadata từ request không?
8. Reducer acceptance: result đúng lượt active hay stale?
9. Selector/Signal: có giá trị được chọn mới thật không?
10. Angular view: đã chạy change detection với đúng branch chưa?
```

Khi đối chiếu log, **cần giữ riêng ba con số**: số user intents, số logical requests được reducer chấp nhận và số HTTP attempts (do retry có thể nhiều hơn một). Không suy rằng có hai GET đồng nghĩa hai lần click; cũng không suy một click luôn tạo đúng một HTTP attempt khi policy retry được bật.

### Trace có correlation ID

```text
event                    context  reqId  query    transition
ContextChanged           W-A/21    -     -        idle
SearchSubmitted accepted W-A/21    r1    angular  loading(r1)
HTTP started             W-A/21    r1    angular  GET #1
SearchSubmitted accepted W-A/21    r2    rxjs     loading(r2)
HTTP r1 unsubscribed     W-A/21    r1    angular  cancel client
HTTP r2 success          W-A/21    r2    rxjs     response
Succeeded accepted       W-A/21    r2    rxjs     ready([A02])
Succeeded r1 replay      W-A/21    r1    angular  no-op
ContextChanged           W-B/22    -     -        idle / reset
```

Đây là trace minh họa, không phải log thực tế. Trong production, **tránh ghi raw query có dữ liệu nhạy cảm, token và response body** vào telemetry. Có thể lưu một query category hoặc correlation key đã được thiết kế theo chính sách bảo mật; một hàm hash yếu không tự biến input nhạy cảm thành dữ liệu vô danh.

### DevTools giúp gì và không giúp gì?

NgRx Store DevTools có thể hiển thị action và state diff, giúp thấy `Succeeded(r1)` đã xuất hiện nhưng reducer không thay state. Tuy nhiên việc time-travel client state **không undo** một request POST đã commit trên server và không hủy network/cache đang sống ngoài Store. Khi phân tích race, đối chiếu DevTools với HTTP testing/network instrumentation.

## 32. Hai mươi hai sai lầm thường gặp và cách sửa

### Sai lầm 1: Dùng `Date.now()` như bằng chứng request mới nhất

Hai request có thể tạo trong cùng millisecond; clock cũng không phải counter bảo đảm thứ tự khi hệ thống thay đổi giờ. Dùng request ID do owner cấp và so **equality với ID active**, không so thời gian đoán mò.

### Sai lầm 2: Cấp request ID lúc response về

Nếu mapper `map(items => ({requestId: ids.next(),items}))`, ID sẽ không khớp lượt đã được reducer lưu. Capture ID ngay **trước khi dispatch intent** và mang qua toàn bộ pipeline.

### Sai lầm 3: Chỉ kiểm tra query string

Hai lượt tìm cùng query có thể khác phiên hoặc là một manual refresh hợp lệ. `query==='rxjs'` không chứng minh result thuộc đúng lượt active. Dùng `requestId` và context generation.

### Sai lầm 4: Chỉ dùng `switchMap`, không guard reducer

`switchMap` chỉ unsubscribe một inner Observable do Effect quản lý. Một action từ cache, websocket, producer khác hoặc replay vẫn có thể tới Store. Reducer phải xác minh metadata ở điểm commit.

### Sai lầm 5: Kiểm tra action trùng sau `switchMap`

Action r2 bị reducer no-op có thể vẫn hủy GET r1. Kiểm tra action có khớp `state.activeRequestId` **trước khi tới switchMap**.

### Sai lầm 6: Hủy GET trên mọi `Context Changed` kể cả no-op

Session Coordinator phát lại W-A/21 khi state đã W-A/21; reducer không đổi nhưng Effect hủy request đang chạy. Dedupe context events theo workspace/generation và tăng generation khi thực sự thay scope.

### Sai lầm 7: Lọc `null` trước toán tử hủy

Logout không được đưa tới `switchMap`, nên GET cũ vẫn pending. Cho tín hiệu context-null đi vào nhánh `cancel → EMPTY`.

### Sai lầm 8: Guard success mà quên failure

`Failed(r1)` đến muộn có thể khiến UI của r2 chuyển failed, xóa data mới hoặc hiện error không liên quan. Cả hai action outcome phải cùng guard.

### Sai lầm 9: Đổi workspace mà giữ dữ liệu trước trong state dùng chung

Giao diện có thể hiển thị item W-A dưới tiêu đề W-B. Hard reset context/data/error/requestId trong một transition; nếu muốn cache theo account, cache phải có isolation/authorization rõ.

### Sai lầm 10: Login cùng workspace được xem như cùng phiên

W-A/21 logout rồi W-A/23 login vẫn là context khác. Chỉ so `workspaceId` là không đủ; dùng generation/session epoch.

### Sai lầm 11: Dùng một ID toàn cục để chặn mọi widget

Request của thông báo có thể vô tình làm response chi tiết dự án bị loại. Quản lý latest-wins **theo resource key hoặc owner**.

### Sai lầm 12: Dùng `mergeMap` cho search latest-wins mà không có policy

Nhiều request cùng phát outcome theo thứ tự bất định. Nếu nghiệp vụ là “chỉ query mới nhất”, chọn `switchMap` cùng reducer guard, không để kết quả cũ được phép commit.

### Sai lầm 13: Cho `exhaustMap` bỏ action mà reducer vẫn cập nhật active ID

Reducer lưu ID r2, Effect bỏ request r2 vì đang chạy r1, sau đó response r1 bị guard loại và state kẹt loading r2. Quy tắc **accept/drop action** phải nhất quán giữa reducer và flattening operator.

### Sai lầm 14: Đổi `activeRequestId` khi bắt đầu retry HTTP nội bộ

Logical request r1 có nhiều HTTP attempts; nếu tự đổi ID giữa chừng mà reducer không biết, kết quả hợp lệ bị reject. Giữ logicalRequestId ổn định; manual retry mới dùng ID mới.

### Sai lầm 15: Mọi lỗi đều được auto retry vô hạn

Lỗi 401/403 không thể sửa bằng việc gửi lại request giống hệt; 429 cần tôn trọng rate limit; POST mutation có thể không idempotent. Retry phải phân loại lỗi, có giới hạn và cancellation.

### Sai lầm 16: Coi unsubscribe client là server rollback

Server có thể đã nhận và commit mutation. Request ID chỉ bảo vệ điểm commit **ở client**; server cần idempotency/version/authorization.

### Sai lầm 17: Copy HTTP response vào WritableSignal khác ngoài Store

Component/subscription phụ có thể ghi lại kết quả cũ sau reducer guard. Một source of truth, tất cả outcomes đi qua một nơi kiểm tra ID và context.

### Sai lầm 18: Mutation trên mảng rồi trả cùng state reference

Selector memoization/Signal equality có thể bỏ sót thay đổi thật. Trả object/mảng mới từ reducer; test kiểm tra state cũ không bị mutate.

### Sai lầm 19: Dùng `[]` để đại diện cả idle, loading và ready-empty

Không phân biệt “chưa tải”, “đang tải”, “kết quả rỗng thật” và “bị lỗi”. Có `status` riêng, chỉ ready-empty sau response được chấp nhận.

### Sai lầm 20: Chỉ đồng bộ form theo query applied khi context đổi

Nếu query W-A/W-B cùng rỗng nhưng bản nháp của W-A chưa submit, draft cũ còn hiển thị. Theo dõi context/generation trong component và xóa local draft khi scope đổi.

### Sai lầm 21: Test bằng `setTimeout` và “hy vọng” request r1 về sau

Độ trễ thật không xác định, test dễ flake. Dùng `TestScheduler` để kiểm soát emission/subscription và `HttpTestingController.flush` để chọn thứ tự response.

### Sai lầm 22: Coi request ID là hệ thống phân quyền hoặc server version

Client request ID có thể được đoán, sửa hoặc làm giả; nó không cho phép truy cập dữ liệu. Backend phải xác thực mọi request, và tài nguyên cần ETag/version nếu có xung đột ghi.

## 33. Bài tập thực hành: thử làm response về sai thứ tự

**Mỗi tình huống A–G là độc lập.** Sử dụng dữ liệu của phần 3 và mô hình các action ở phần 6; **không cộng dồn** generation, request ID hoặc số lượt HTTP từ tình huống này sang tình huống khác.

### Tình huống A — Hai truy vấn trong cùng workspace

Ngữ cảnh W-A generation 21.

1. `Submitted(W-A,21,r1,'angular')`, GET r1 pending.
2. `Submitted(W-A,21,r2,'rxjs')`.
3. Response r2 tới trước: `Succeeded(W-A,21,r2,'rxjs',[A02])`.
4. Response r1 đến sau: `Succeeded(W-A,21,r1,'angular',[A01,A02])`.

**Yêu cầu:** xác định state sau **mỗi** bước, test `toBe` reference khi r1 đến muộn, và kiểm tra GET r1 đã bị unsubscribe khi r2 được Effect chấp nhận. UI cuối chỉ hiện dữ liệu của query r2.

### Tình huống B — Request trùng lúc đang loading

Ngữ cảnh W-A/21.

1. `Submitted(W-A,21,r1,'angular')` mở GET r1.
2. Trong khi r1 pending, user submit `' angular '` với ID mới r2.
3. GET r1 hoàn tất với [A01,A02].

**Yêu cầu:** reducer không nhận r2; Effect không được hủy GET r1; chỉ có một GET thật và một result action được nhận. Giải thích vì sao **chỉ no-op trong reducer chưa đủ**.

### Tình huống C — Đăng xuất rồi đăng nhập lại cùng workspace

1. W-A/21 tìm `angular` với r1, GET pending.
2. `Context Changed(null)`.
3. `Context Changed({workspaceId:'W-A',generation:23})`.
4. Response `Succeeded(W-A,21,r1,'angular',[A01])` từ producer cũ đến.
5. User submit lại `angular` với r2 trong W-A/23 và nhận success r2.

**Yêu cầu:** chứng minh bước 4 bị từ chối dù `workspaceId` giống nhau, và kết quả bước 5 được nhận. Test cả dữ liệu Store và bản nháp FormControl xuyên đổi phiên.

### Tình huống D — Lỗi r1 đến sau khi r2 đang tải

1. W-A/21, r1/angular pending.
2. r2/rxjs được reducer chấp nhận.
3. `Failed(W-A,21,r1,'angular','HTTP 503')` từ producer khác đến.
4. r2 thành công với [A02].

**Yêu cầu:** ở bước 3 state vẫn loading r2, error null, items []; ở bước 4 ready [A02]. Không được hiển thị lỗi r1 cho màn hình r2.

### Tình huống E — Dashboard có hai request độc lập

1. Widget chi tiết dự án P01 mở request r1.
2. Widget thông báo mở request r2.
3. Thông báo r2 về trước, chi tiết r1 về sau.

**Yêu cầu:** giải thích vì sao **global latestRequestId=r2** là sai; thiết kế `activeRequestId` theo resourceKey và test cả hai widget cùng nhận result hợp lệ. Nếu ứng dụng multi-tenant, key phải chứa tenant/scope cần thiết.

### Tình huống F — Mutation và xung đột trên server

1. Người dùng gửi PATCH A đổi tên tài liệu thành “Bản nháp A”.
2. Gửi PATCH B đổi tên thành “Bản nháp B”.
3. Server commit B trước rồi commit A.
4. Client bỏ response A nhờ request ID.

**Yêu cầu:** giải thích vì sao server cuối có thể vẫn là “Bản nháp A”. Thiết kế thêm ETag/`If-Match` hoặc version check, xử lý conflict; nếu retry mutation, cân nhắc idempotency key. Chỉ dùng client requestId **không đủ**.

### Tình huống G — Context event trùng khi GET đang chờ

1. Session Coordinator phát `Context Changed(W-A,21)`.
2. User submit r1/angular, GET đang pending.
3. Coordinator phát lại `Context Changed(W-A,21)` với object mới nhưng cùng nội dung.
4. GET r1 trả thành công.

**Yêu cầu:** reducer phải giữ cùng state ở bước 3; Effect cũng không được hủy r1 ở bước 3. Dùng `distinctUntilChanged(sameContext)` trên chuỗi context events, marble/HTTP test xác nhận `request.cancelled===false`.

### Tự đối chiếu từng ca

| Ca | Kết quả đúng |
| --- | --- |
| A | r2 success được nhận, r1 success stale no-op; UI không chuyển về Angular. |
| B | r2 submit trùng bị bỏ trước `switchMap`; GET r1 tiếp tục đến ready. |
| C | Logout reset data/active ID; success generation 21 bị bỏ trong generation 23. |
| D | Failure r1 không đổi status/error của r2; r2 mới được quyền tạo ready. |
| E | Mỗi widget có correlation theo key riêng; cả hai response độc lập hợp lệ. |
| F | Client response guard không điều khiển thứ tự commit của server; cần server version/ETag. |
| G | Context duplicate no-op không làm mất GET đang chạy. |

**Bài tập nâng cao:** viết property-based test có seed, sinh các chuỗi `ContextChanged`, `Submitted`, `Cleared`, `Succeeded`, `Failed` xen kẽ và kiểm tra invariants. Khi gặp counterexample, rút gọn thành chuỗi vài action đủ tái hiện; đừng chỉ log state cuối.

## 34. Checklist chống stale response trong dự án Angular

1. **Định nghĩa scope latest-wins:** một màn hình tìm kiếm, một resource key, hay nhiều widget độc lập.
2. **Cấp request ID trước dispatch:** do một coordinator đáng tin cấp, không tạo trong reducer/selector hoặc lúc nhận response.
3. **Snapshot metadata:** workspace, generation, request ID và query tại thời điểm gửi.
4. **Phân biệt session generation:** login lại cùng workspace vẫn có thể là context mới.
5. **Định nghĩa action request/result riêng:** outcome không tự trigger lại request.
6. **Reducer đặt active ID khi intent được chấp nhận:** no-op cho submit trùng đang loading.
7. **Guard mọi outcome ở reducer:** status, context, ID, query; success và failure chung điều kiện.
8. **Không commit dữ liệu khác workspace:** validate contract response và server authorization độc lập.
9. **Trả cùng state khi stale:** giảm update thừa, giữ memoization đúng.
10. **Effect gate trước `switchMap`:** action no-op không được hủy GET hợp lệ.
11. **Dedupe trigger cùng ID:** không resubscribe request khi action bị replay.
12. **Phân biệt context duplicate với context change:** đừng hủy request vì event trùng.
13. **Đưa clear/logout vào cancellation path:** `switchMap → EMPTY`, không filter mất tín hiệu hủy.
14. **Bắt lỗi ở inner GET:** Effect vẫn nhận request kế tiếp.
15. **Retry có ngân sách:** giữ logical ID xuyên attempts, manual retry dùng ID mới.
16. **UI dùng status rõ:** idle, loading, ready, failed; ready-empty là kết quả rỗng thật.
17. **Selectors/Signals chỉ đọc:** không copy response sang state mutable thứ hai tại component.
18. **Form draft theo context:** xóa bản nháp chưa submit khi generation đổi.
19. **Cache đa nguồn theo key:** tenant/workspace/query/version; không có Subject cache toàn cục thiếu metadata.
20. **Server mutation có cơ chế riêng:** ETag/version/idempotency; client requestId không rollback.
21. **Đăng ký providers đúng scope:** Effect/feature không bị thiếu hoặc chạy trùng.
22. **Unit test reducer:** stale success/failure no-op, context reset, ID mismatch, repeated result.
23. **Marble test:** subscription cũ bị hủy đúng frame, duplicate không làm mất GET, outer stream sống sau lỗi.
24. **HTTP integration:** đếm request và kiểm tra `cancelled`, không `flush` request đã hủy.
25. **DOM test:** kết quả UI theo query hiện hành, không lộ dữ liệu/draft context cũ.
26. **Test không phụ thuộc wall-clock:** dùng TestScheduler/HttpTestingController, không dùng sleep để “đoán” thứ tự.
27. **Telemetry có correlation an toàn:** không log credential, dữ liệu cá nhân hoặc response body vô tội vạ.
28. **Rà phiên bản API:** Angular, NgRx, RxJS và nơi import `concatLatestFrom`/`provideEffects` tương thích dự án.

## 35. Tổng kết

**Request ID không sắp xếp được thời gian thực và cũng không ngăn server xử lý các yêu cầu ngoài thứ tự.** Vai trò của nó chính xác hơn: **xác định kết quả nào còn được phép cập nhật state tại thời điểm result đến**.

- Khi một lượt tìm mới được chấp nhận, reducer lưu `activeRequestId` cùng query và context hiện hành.
- Mỗi action success/failure mang lại metadata của chính request gốc.
- Reducer **chỉ commit khi status đang loading, ID, workspace, generation và query khớp**; stale response phải là no-op.
- `switchMap` hủy GET cũ để tiết kiệm tài nguyên, nhưng reducer guard vẫn cần cho kết quả phát từ nguồn ngoài subscription ấy.
- Action no-op phải được Effect **lọc trước switchMap**; context event trùng cũng không được làm hủy GET hợp lệ.
- Cùng ID workspace ở phiên khác **không** có nghĩa cùng context; cần generation/session epoch.
- Với nhiều widget độc lập, correlation phải theo resource key. Với mutation/server writes, cần server version/ETag và idempotency, không dựa vào request ID client để quyết định commit server.
- Kiểm thử phải khống chế **thứ tự response, thời điểm hủy, state trung gian và DOM**, không chỉ trạng thái cuối.

### Nguồn tài liệu chính thức để đối chiếu phiên bản

- [NgRx Store — Actions, Reducers và Selectors](https://ngrx.io/guide/store).
- [NgRx Effects — xử lý side effects và action stream](https://ngrx.io/guide/effects).
- [NgRx Effects API — createEffect](https://ngrx.io/api/effects/createEffect).
- [NgRx Operators — concatLatestFrom](https://ngrx.io/api/operators/concatLatestFrom).
- [Angular HttpClient — hướng dẫn HTTP](https://angular.dev/guide/http).
- [Angular HTTP Testing](https://angular.dev/guide/http/testing).
- [Angular Signals và change detection](https://angular.dev/guide/signals).
- [RxJS — higher-order Observables và switchMap](https://rxjs.dev/guide/higher-order-observables).
- [RxJS — Marble testing và TestScheduler](https://rxjs.dev/guide/testing/marble-testing).
- [HTTP Semantics — conditional requests, ETag/If-Match](https://www.rfc-editor.org/rfc/rfc9110).

**Nguyên tắc cuối:** đừng hỏi “response nào đến sau?” mà hãy hỏi **“response nào còn là kết quả được ủy quyền cho lượt yêu cầu hiện hành của đúng ngữ cảnh?”**. Khi câu trả lời được kiểm tra ở reducer hoặc điểm commit duy nhất, dữ liệu Angular có thể giữ nhất quán ngay cả khi mạng trả kết quả theo thứ tự bất định.

