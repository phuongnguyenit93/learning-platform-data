# Phân biệt hủy hiển thị kết quả với hủy tác dụng phụ đã gửi

## 1. Vì sao một request “đã hủy” vẫn có thể tạo lịch hẹn?

Một màn hình Angular cho phép tìm căn hộ và đặt lịch xem nhà:

1. Người dùng gõ `studio` rồi gõ `2 phòng ngủ`. Danh sách kết quả của tìm kiếm cũ không còn cần thiết.
2. Người dùng bấm **Đặt lịch xem** cho căn hộ H-101 lúc 09:00. Client gửi `POST /viewing-appointments`.
3. Trong khi request còn đang chờ, người dùng bấm Back hoặc đóng màn hình.
4. Component bị destroy, subscription HTTP bị hủy. Trình duyệt có thể đánh dấu request là **canceled**.
5. Nhưng server đã nhận yêu cầu và có thể đã **tạo lịch hẹn**.

Nếu UI suy luận “subscription canceled ⇒ không có lịch hẹn”, người dùng có thể bấm đặt lại, tạo **hai lịch hẹn** hoặc gặp tình huống không biết lệnh trước đã thành công hay chưa.

Bài học thuộc chương **Nhất quán dữ liệu** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, hủy request lỗi thời, quản lý subscriptions và kiểm thử các chuyển đổi trạng thái.

**Mục tiêu:** phân biệt chính xác việc **không hiển thị một kết quả nữa**, việc **unsubscribe/abort vận chuyển HTTP**, và việc **hủy hoặc bù trừ tác dụng phụ đã gửi đến server**. Ba cơ chế có phạm vi bảo đảm khác nhau.

Sau bài, bạn có thể:

- Xác định ý nghĩa của `switchMap`, `takeUntilDestroyed`, `unsubscribe` và `AbortController.abort()`.
- Chỉ ra vì sao “response không tới component” **không** chứng minh “server không thực hiện”.
- Dùng request ID cho GET và operation/idempotency key cho POST với ownership riêng.
- Tổ chức state `pending/confirmed/rejected/unknown` cho mutation, không tạo “canceled” giả.
- Thiết kế kiểm tra trạng thái (reconciliation), server idempotency và version/ETag khi cần.
- Phân biệt scope của UI component, root Effect, session và server operation.
- Viết unit, RxJS marble, `HttpTestingController` và integration tests cho những điều **client kiểm chứng được**, biết rõ giới hạn của từng test.

## 2. Ba lớp hủy và một lớp bù trừ

| Lớp | Việc thực sự xảy ra | Có bảo đảm server không commit? |
| --- | --- | --- |
| **Hủy hiển thị/quan tâm kết quả** | UI không dùng response cũ, reducer bỏ action stale, component không còn render. | **Không**. |
| **Hủy subscription/transport** | RxJS unsubscribe; Angular `HttpClient` có thể abort request ở transport mà nó sở hữu. | **Không**. |
| **Hủy operation có xác nhận từ server** | Server nhận một yêu cầu cancel, kiểm tra state và **xác nhận operation đã hủy theo hợp đồng**. | **Chỉ theo semantics cụ thể của server**; nếu đã commit, có thể từ chối cancel. |
| **Bù trừ sau commit** | Một operation mới hoàn tác/bù trừ một tác dụng phụ có thể hoàn tác, ví dụ hủy lịch hẹn đã tạo. | **Không phải** xóa dấu vết lịch sử; phụ thuộc nghiệp vụ/transaction. |

Một nút “Hủy” phải có **định nghĩa sản phẩm**: “Đóng hộp thoại” có thể chỉ đóng UI; “Ngừng tải danh sách” có thể unsubscribe GET; “Hủy lịch đã đặt” thường là **operation mới do server xử lý**, không phải `unsubscribe()`.

### Một sơ đồ tách bốn khái niệm

```mermaid
flowchart LR
    A["Người dùng nhấn Hủy"] --> B{"Ý nghĩa của lệnh?"}
    B -->|"Ẩn kết quả cũ"| C["Đổi UI state / guard stale"]
    B -->|"Ngừng yêu cầu mạng"| D["Unsubscribe / abort transport"]
    B -->|"Hủy việc server đang làm"| E["Gọi cancel API + kiểm tra ACK"]
    B -->|"Undo việc đã tạo"| F["Operation bù trừ, ví dụ cancel booking"]
    C -. "không suy ra" .-> G["Server rollback"]
    D -. "không suy ra" .-> G
    E --> H{"Server cho phép cancel?"}
    H -->|"Có"| I["Server xác nhận canceled"]
    H -->|"Không / đã commit"| F
```

## 3. Timeline: điểm không thể biết chỉ từ client

```text
Thời điểm   Angular/RxJS                      HTTP/Server
T0          Click Đặt lịch
T1          subscribe POST ------->         Server nhận request
T2          Component rời màn hình          Server bắt đầu xử lý
T3          unsubscribe / abort ---X        Server có thể đã COMMIT
T4          Không nhận next/error ở UI      Server trả 201 (client không nhận)
T5          UI tưởng "đã hủy"               Lịch hẹn đã tồn tại
```

Ngay cả nếu transport báo canceled ở T3, không thể từ đó biết operation đã đến server trước T3 hay chưa. Các tình huống thực tế có thể gồm:

1. Request chưa ra khỏi trình duyệt: server chưa nhận.
2. Request đã đến server nhưng chưa bắt đầu xử lý.
3. Server đang xử lý và biết cách hủy an toàn **nếu operation hỗ trợ cancel**.
4. Server đã commit rồi, response bị mất hoặc client không còn subscribe.
5. Proxy/queue/worker phía sau server đã nhận lệnh; connection client đóng nhưng job tiếp tục chạy.

**Từ kết quả quan sát “client không nhận response” không thể xác định duy nhất một trong năm trường hợp.** Trạng thái đúng lúc này thường là **chưa rõ kết quả** (*outcome unknown*), không phải tự động “thất bại”, “hủy thành công” hoặc “chưa gửi”.

### Chứng cứ nào mới đáng tin?

```text
Client unsubscribe        → Bằng chứng của lifecycle observer.
HttpTestingController.cancelled → Bằng chứng request test đã bị client cancel.
Network panel "canceled"  → Dấu hiệu transport bị đóng trong browser.
Server ACK canceled       → Bằng chứng theo hợp đồng hủy của server.
Server operation status   → Nguồn đối chiếu kết quả đã commit.
Database / audit event    → Bằng chứng server-side tương ứng.
```

**Đừng biến một quan sát ở tầng thấp thành kết luận ở tầng cao hơn** nếu không có contract của tầng ấy.

## 4. GET tìm kiếm và POST tạo lịch hẹn có cùng kiểu Observable nhưng khác nghiệp vụ

| Khía cạnh | GET tìm kiếm | POST tạo lịch hẹn |
| --- | --- | --- |
| Ý nghĩa | Đọc dữ liệu để hiển thị hiện tại | Đề nghị server tạo một đối tượng mới |
| Khi query mới đến | Thường `switchMap`: bỏ GET cũ | Không tự hủy POST cũ vì người dùng sang màn hình khác |
| Kết quả đến muộn | Bỏ nếu không còn request active | Phải biết operation cũ thành công/chưa rõ; không làm như chưa gửi |
| Retry | Thường an toàn theo hợp đồng GET | Có nguy cơ tạo trùng nếu thiếu idempotency |
| Unsubscribe | Có thể tiết kiệm client/băng thông | Không có ý nghĩa rollback |
| Ownership | Component/feature đang xem kết quả | Owner sống theo thời gian xử lý operation: feature/root/service và server |
| Kết quả lỗi network | Hiển thị lỗi GET rồi cho tìm lại | Có thể là **unknown**: đã commit nhưng response bị mất |
| Server authority | Kết quả/permissions của GET | Version, idempotency, trạng thái operation thực và quyền hủy |

Đây là khác biệt theo **semantics của API**, không chỉ theo HTTP method. Một GET gây side effect không được thiết kế đúng REST cũng có thể tiếp tục có tác dụng; một POST chỉ thực hiện tính toán không ghi dữ liệu có thể có contract hủy khác. Hãy đọc **hợp đồng operation thực tế**, không suy từ tên method một cách máy móc.

## 5. Hai từ “cancel” dễ gây nhầm trong UX

Trong giao diện sản phẩm, cần phân biệt ít nhất:

- **“Đóng”**: ẩn modal, không tự hủy tác vụ đã gửi.
- **“Ngừng tải kết quả”**: bỏ/abort request đọc nếu không cần.
- **“Hủy yêu cầu tạo chưa hoàn tất”**: chỉ khả thi nếu backend hỗ trợ hủy operation với ACK rõ.
- **“Hủy lịch đã đặt”**: một mutation nghiệp vụ sau khi lịch hẹn tồn tại; có thể có phí/quy tắc riêng.
- **“Thử lại”**: với POST, có thể cần dùng **cùng idempotency key** cho **cùng một logical operation**; không tự tạo operation mới mỗi lần timeout.

Một thông báo như “Yêu cầu đã được hủy thành công” **không được hiển thị** chỉ vì `takeUntilDestroyed` chạy. Với trường hợp không nhận được xác nhận cuối cùng, UI nên hiển thị rõ:

> Không xác nhận được kết quả tạo lịch hẹn. Hệ thống sẽ kiểm tra trạng thái yêu cầu trước khi cho đặt lại.

Nội dung thông báo phải khớp thực tế backend và chính sách sản phẩm. Không hứa “hệ thống sẽ kiểm tra” nếu ứng dụng chưa triển khai cơ chế reconciliation.

## 6. Mô hình nhất quán theo hai vòng đời

```mermaid
flowchart TD
    A["Search UI owner"] --> B["GET search (latest wins)"]
    B --> C["Render ready nếu request active"]
    B --> D["Unsubscribe GET khi query/context đổi"]
    E["Mutation owner (sống theo operation)"] --> F["POST create viewing appointment"]
    F --> G{"Có xác nhận đáng tin?"}
    G -->|"201 + bookingId hợp lệ"| H["Confirmed"]
    G -->|"Từ chối dứt khoát theo API"| I["Rejected"]
    G -->|"Mất kết nối / timeout / 5xx mơ hồ"| J["Unknown"]
    J --> K["GET operation status theo operationId"]
    K --> G
    H --> L["Một operation mới nếu muốn hủy lịch"]
```

**Search state** thường tồn tại theo màn hình/feature. **Mutation state** phải sống đủ lâu để xác định operation đã gửi, hoặc có cách truy xuất lại trạng thái từ server sau khi owner bị destroy. Nếu cả hai cùng gắn `takeUntilDestroyed(componentDestroyRef)` theo thói quen, việc rời màn hình có thể xóa mất **kênh nhận kết quả POST**, dù POST đã commit.

## 7. Dữ liệu ví dụ và giả định backend

Bài sử dụng dữ liệu giả để dạy reactive programming, không phải API production:

| Trường | Giá trị |
| --- | --- |
| Workspace/session đang xem | `W-A`, generation `7` |
| Căn hộ đang xem | `H-101` |
| Khung giờ muốn đặt | `2027-01-15T09:00:00+07:00` |
| Operation ID đầu | `op-101` |
| Lịch hẹn do server tạo | `booking-501` |
| Query tìm kiếm A | `studio` |
| Query tìm kiếm B | `2 phòng ngủ` |
| Search request IDs | `r1`, `r2` |

**Giả định hợp đồng backend của ví dụ:**

1. `POST /api/workspaces/W-A/viewing-appointments` nhận JSON `{listingId,slot}` và header `Idempotency-Key: op-101`.
2. Trong phạm vi tenant/user đã xác thực, **cùng idempotency key + cùng payload** trỏ tới cùng logical create operation; server có chính sách lưu key đủ lâu và từ chối dùng cùng key với payload khác.
3. Server có thể trả `201 {bookingId:'booking-501'}`, hoặc response từ chối dứt khoát được document hóa, ví dụ `422 {code:'SLOT_UNAVAILABLE'}`.
4. `GET /api/workspaces/W-A/operations/op-101` cho biết một trạng thái **có thẩm quyền**: `confirmed`, `rejected` hoặc `pending`. Một mã `404` trên endpoint eventual-consistent **không tự chứng minh POST chưa xảy ra**.
5. Backend xác thực workspace, quyền người dùng và thao tác tạo/hủy trên server; các ID do client gửi không phải bằng chứng quyền.
6. Tạo lịch hẹn và hủy lịch đã tạo là **hai operation riêng**, mỗi operation có trạng thái, quyền và idempotency contract riêng.

Đây là **các giả định cần backend thực sự hỗ trợ** khi áp dụng. Chỉ thêm header `Idempotency-Key` từ Angular **không tự tạo idempotency** nếu backend bỏ qua header.

## 8. Phân biệt năm loại ID và mốc thời gian

| ID/thông tin | Được tạo hoặc sở hữu bởi | Dùng để | Không bảo đảm |
| --- | --- | --- | --- |
| `r1`/`r2` | Search owner | Chặn GET response không còn active | Server đã dừng GET cũ |
| `operationId=op-101` | Client mutation owner, duy nhất mỗi operation | Correlation, idempotency/reconciliation nếu backend hỗ trợ | Xác nhận booking được tạo |
| `bookingId=booking-501` | Backend | Định danh tài nguyên đã tạo | Có thể tự hủy chỉ bằng unsubscribe |
| `generation=7` | Session/context owner | Không gắn outcome của session cũ vào session mới | Quyền truy cập server |
| `serverVersion`/ETag | Backend | Kiểm soát update có điều kiện/lost update | Thay thế idempotency của create operation |

Một **request attempt** có thể thất bại rồi retry, nhưng **logical operation** vẫn giữ cùng operation ID/idempotency key nếu retry thật sự là “hoàn thành lệnh tạo ban đầu”. Nếu người dùng chủ ý tạo **một lịch hẹn thứ hai**, đó là operation mới với key mới. Hai trường hợp không được gộp.

## 9. Shared context: không trộn kết quả hai workspace

```ts
// shared-context.ts
import { createActionGroup, props } from '@ngrx/store';

export interface WorkspaceContext {
  readonly workspaceId: string;
  readonly generation: number;
}

export const CONTEXT_A: WorkspaceContext = {
  workspaceId: 'W-A',
  generation: 7,
};

export function sameContext(
  a: WorkspaceContext | null,
  b: WorkspaceContext | null,
): boolean {
  if (a === null || b === null) return a === b;
  return a.workspaceId === b.workspaceId &&
    a.generation === b.generation;
}

export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Context Changed': props<{
      context: WorkspaceContext | null;
    }>(),
  },
});
```

Đổi màn hình trong cùng workspace **không** nhất thiết đổi context; logout/login mới phải có policy thay generation, nhất là khi cùng một workspace ID được dùng lại. Đặt session context ở owner rõ ràng. Reducer có thể từ chối result của phiên cũ, nhưng API phía server vẫn phải **xác thực quyền theo session hiện hành**.

## 10. Search state: chỉ một GET được quyền quyết định danh sách hiển thị

```ts
// search.model.ts
import type { WorkspaceContext } from './shared-context';

export interface SearchHit {
  readonly listingId: string;
  readonly title: string;
}

export type SearchStatus = 'idle' | 'loading' | 'ready' | 'failed';

export interface SearchState {
  readonly context: WorkspaceContext | null;
  readonly query: string;
  readonly status: SearchStatus;
  readonly activeRequestId: string | null;
  readonly hits: readonly SearchHit[];
  readonly error: string | null;
}

export const INITIAL_SEARCH_STATE: SearchState = {
  context: null,
  query: '',
  status: 'idle',
  activeRequestId: null,
  hits: [],
  error: null,
};

export const HIT_STUDIO: SearchHit = {
  listingId: 'H-101',
  title: 'Studio H-101',
};

export const HIT_TWO_BED: SearchHit = {
  listingId: 'H-202',
  title: 'Căn hộ 2 phòng ngủ H-202',
};

export function normalizeSearchQuery(raw: string): string {
  return raw.trim().slice(0, 100);
}
```

```ts
// search.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type { SearchHit } from './search.model';

type SearchScope = {
  workspaceId: string;
  generation: number;
  requestId: string;
  query: string;
};

export const SearchPageActions = createActionGroup({
  source: 'Listing Search Page',
  events: {
    'Submitted': props<SearchScope>(),
    'Cleared': emptyProps(),
  },
});

export const SearchApiActions = createActionGroup({
  source: 'Listing Search API',
  events: {
    'Succeeded': props<SearchScope & {
      hits: readonly SearchHit[];
    }>(),
    'Failed': props<SearchScope & { message: string }>(),
  },
});
```

### Reducer bảo vệ **kết quả hiển thị**, không giả vờ hủy server

```ts
// search.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  INITIAL_SEARCH_STATE,
  normalizeSearchQuery,
} from './search.model';
import type { SearchState } from './search.model';
import {
  SearchApiActions,
  SearchPageActions,
} from './search.actions';
import {
  sameContext,
  SessionActions,
} from './shared-context';

function currentScope(
  state: SearchState,
  a: {
    workspaceId: string;
    generation: number;
  },
): boolean {
  return state.context !== null &&
    state.context.workspaceId === a.workspaceId &&
    state.context.generation === a.generation;
}

function acceptsResult(
  state: SearchState,
  a: {
    workspaceId: string;
    generation: number;
    requestId: string;
    query: string;
  },
): boolean {
  return state.status === 'loading' &&
    currentScope(state, a) &&
    state.activeRequestId === a.requestId &&
    state.query === a.query;
}

export const searchReducer = createReducer(
  INITIAL_SEARCH_STATE,
  on(SessionActions.contextChanged, (
    state, { context },
  ): SearchState => {
    if (sameContext(state.context, context)) return state;
    return { ...INITIAL_SEARCH_STATE, context };
  }),
  on(SearchPageActions.submitted, (
    state, action,
  ): SearchState => {
    if (!currentScope(state, action) || !action.requestId) {
      return state;
    }
    const query = normalizeSearchQuery(action.query);
    if (!query) return state;
    if (state.status === 'loading' && state.query === query) {
      return state; // Trùng intent: giữ GET đang pending.
    }
    return {
      ...state,
      query,
      status: 'loading',
      activeRequestId: action.requestId,
      hits: [],
      error: null,
    };
  }),
  on(SearchPageActions.cleared, (state): SearchState => {
    if (state.context === null) return state;
    if (state.status === 'idle' &&
        state.query === '' && state.hits.length === 0 &&
        state.activeRequestId === null && state.error === null) {
      return state;
    }
    return {
      ...state,
      query: '',
      status: 'idle',
      activeRequestId: null,
      hits: [],
      error: null,
    };
  }),
  on(SearchApiActions.succeeded, (
    state, action,
  ): SearchState => {
    if (!acceptsResult(state, action)) return state;
    return {
      ...state,
      status: 'ready',
      hits: action.hits.map(hit => ({ ...hit })),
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
      error: action.message,
      activeRequestId: null,
    };
  }),
);
```

Nhận `Succeeded(r1)` sau khi r2 đã thành công vẫn có thể tạo action trong DevTools. **Action tồn tại không đồng nghĩa Store phải thay đổi**: reducer trả đúng state cũ vì r1 không còn active. Đây chính là **hủy quyền hiển thị kết quả cũ**.

## 11. GET adapter và Effect: unsubscribe là lựa chọn hợp lý cho tìm kiếm

```ts
// search.api.ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { SearchHit } from './search.model';

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(
    workspaceId: string,
    query: string,
  ): Observable<readonly SearchHit[]> {
    return this.http.get<readonly SearchHit[]>(
      '/api/workspaces/' +
        encodeURIComponent(workspaceId) + '/listings',
      { params: new HttpParams().set('q', query) },
    );
  }
}
```

```ts
// search.selectors.ts
import { createFeature } from '@ngrx/store';
import { searchReducer } from './search.reducer';

export const searchFeature = createFeature({
  name: 'search',
  reducer: searchReducer,
});
```

Effect dùng `concatLatestFrom` để đọc state **sau khi reducer xử lý action**, từ đó chỉ mở GET nếu command được chấp nhận. Context change và Clear có thể hủy request **mà không cần một query mới**.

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
import {
  SearchPageActions,
  SearchApiActions,
} from './search.actions';
import { SearchApi } from './search.api';
import { searchFeature } from './search.selectors';
import {
  sameContext,
  SessionActions,
} from './shared-context';

type SearchCommand = {
  readonly kind: 'run';
  readonly workspaceId: string;
  readonly generation: number;
  readonly requestId: string;
  readonly query: string;
};
type Command = SearchCommand | { readonly kind: 'cancel' };

export const listingSearchEffect = createEffect(
  (
    actions$ = inject(Actions),
    store = inject(Store),
    api = inject(SearchApi),
  ) => {
    const run$ = actions$.pipe(
      ofType(SearchPageActions.submitted),
      concatLatestFrom(() =>
        store.select(searchFeature.selectSearchState),
      ),
      filter(([a, state]) =>
        state.status === 'loading' &&
        state.context?.workspaceId === a.workspaceId &&
        state.context?.generation === a.generation &&
        state.activeRequestId === a.requestId,
      ),
      map(([, state]): SearchCommand => ({
        kind: 'run',
        workspaceId: state.context!.workspaceId,
        generation: state.context!.generation,
        requestId: state.activeRequestId!,
        query: state.query,
      })),
      // Nếu cùng action/requestId được replay khi GET pending:
      distinctUntilChanged((a, b) =>
        a.workspaceId === b.workspaceId &&
        a.generation === b.generation &&
        a.requestId === b.requestId &&
        a.query === b.query,
      ),
    );

    const cancel$ = actions$.pipe(
      ofType(SearchPageActions.cleared),
      concatLatestFrom(() =>
        store.select(searchFeature.selectSearchState),
      ),
      // Clear no-op khi đang loading là không thể theo reducer.
      filter(([, state]) => state.status !== 'loading'),
      map((): Command => ({ kind: 'cancel' })),
    );

    const scopeChange$ = actions$.pipe(
      ofType(SessionActions.contextChanged),
      distinctUntilChanged((a, b) =>
        sameContext(a.context, b.context),
      ),
      map((): Command => ({ kind: 'cancel' })),
    );

    return merge(run$, cancel$, scopeChange$).pipe(
      switchMap(command => {
        if (command.kind === 'cancel') return EMPTY;

        const { workspaceId, generation, requestId, query } = command;
        return api.search(workspaceId, query).pipe(
          map(hits => SearchApiActions.succeeded({
            workspaceId, generation, requestId, query, hits,
          })),
          catchError(() => of(SearchApiActions.failed({
            workspaceId, generation, requestId, query,
            message: 'Không tải được danh sách.',
          }))),
        );
      }),
    );
  },
  { functional: true },
);
```

**Semantics:** `switchMap` unsubscribe GET r1 khi run r2 đến. Với `HttpClient`, việc hủy subscription có thể hủy transport mà Angular sở hữu; nhưng không thể kết luận server chắc chắn chưa nhận/lưu log GET r1. Với GET tìm kiếm, điều quan trọng nhất là **r1 không còn quyền điều khiển danh sách hiện tại**.

### Một cạnh sắc của context-change dedupe

`distinctUntilChanged` trên `SessionActions.contextChanged` chỉ so **những sự kiện mà Effect đã quan sát**. Nếu Effect khởi động **sau hydration** và event đầu tiên trùng context hiện hành nhưng reducer no-op, Effect vẫn có thể phát cancel. Với feature đăng ký lazy, nên lọc context-change dựa trên **accepted transition/revision** từ session owner hoặc có policy phát event chỉ khi context thực đổi. Đừng coi dedupe hai event liên tiếp là một chứng minh hoàn chỉnh cho mọi lifecycle.

## 12. Ba mức “không nhận GET r1” khác nhau

1. **Bỏ result tại reducer:** kết quả r1 vẫn có thể dispatch nhưng Store no-op. Đây là hàng rào nhất quán ở điểm commit.
2. **`switchMap` unsubscribe r1:** inner source ngừng gửi notification tới downstream; nếu adapter hỗ trợ teardown, transport có thể abort.
3. **Server ngừng xử lý GET:** cần quan sát hoặc xác nhận backend, không thể suy trực tiếp từ cấp Observable.

Với luồng **đọc dữ liệu**, 1 + 2 thường đã đáp ứng yêu cầu người dùng: không hiển thị stale data và tránh công việc client không cần. Với luồng **ghi**, 1 + 2 không đủ để chứng minh side effect chưa xảy ra.

## 13. Mutation state: đừng dùng một boolean `canceled` sai nghĩa

```ts
// booking.model.ts
import type { WorkspaceContext } from './shared-context';

export type BookingStatus =
  | 'sending'
  | 'confirmed'
  | 'rejected'
  | 'unknown';

export interface BookingOperation {
  readonly operationId: string;
  readonly workspaceId: string;
  readonly generation: number;
  readonly listingId: string;
  readonly slot: string;
  readonly status: BookingStatus;
  readonly bookingId: string | null;
  readonly message: string | null;
}

export interface BookingState {
  readonly context: WorkspaceContext | null;
  readonly operations: Readonly<Record<string, BookingOperation>>;
  // Demo này chỉ cho một POST create đang pending trong một scope.
  readonly activeCreateId: string | null;
}

export const INITIAL_BOOKING_STATE: BookingState = {
  context: null,
  operations: {},
  activeCreateId: null,
};

export const APPOINTMENT_SLOT = '2027-01-15T09:00:00+07:00';

export const SAFE_OPERATION_ID = /^[A-Za-z0-9_-]{1,80}$/;

export function hasOwnOperation(
  state: BookingState,
  id: string,
): boolean {
  return Object.prototype.hasOwnProperty.call(state.operations, id);
}
```

**Vì sao có `unknown`?** Một HTTP timeout, mất kết nối, lỗi gateway hoặc client không nhận được response **không luôn có nghĩa server từ chối hoặc chưa ghi dữ liệu**. Khi chưa có ACK dứt khoát, trạng thái an toàn là “chưa biết”.

### Phân biệt trạng thái và hiển thị

| State | Backend/client đã biết gì? | Nên hiển thị gì? | Có thể tạo operation mới cho cùng lịch? |
| --- | --- | --- | --- |
| `sending` | Lệnh đang gửi/chờ phản hồi | “Đang xử lý yêu cầu” | Không theo contract demo |
| `confirmed` | Server đã xác nhận booking ID | “Đã đặt lịch” | Không tạo trùng cho cùng lịch |
| `rejected` | Server xác nhận từ chối dứt khoát | “Không đặt được”, nêu mã lỗi an toàn | Có thể chọn slot khác |
| `unknown` | Kết quả chưa được xác nhận | “Đang xác minh kết quả” | **Không tạo lại bừa với key mới** |

**Không định nghĩa `unknown = failed`**: người dùng có thể đã có một lịch hẹn thật. Ngược lại, cũng không báo `confirmed` khi chỉ biết request đã được client gửi.

## 14. Mutation actions: operation ID là danh tính nghiệp vụ

```ts
// booking.actions.ts
import {
  createActionGroup,
  props,
} from '@ngrx/store';

export interface OperationScope {
  readonly operationId: string;
  readonly workspaceId: string;
  readonly generation: number;
}

export const BookingPageActions = createActionGroup({
  source: 'Viewing Appointment Page',
  events: {
    'Create Requested': props<OperationScope & {
      listingId: string;
      slot: string;
    }>(),
    'Reconcile Requested': props<OperationScope>(),
  },
});

export const BookingApiActions = createActionGroup({
  source: 'Viewing Appointment API',
  events: {
    'Create Confirmed': props<OperationScope & {
      bookingId: string;
    }>(),
    'Create Rejected': props<OperationScope & {
      code: string;
    }>(),
    'Outcome Unknown': props<OperationScope & {
      reason: string;
    }>(),
    'Status Observed': props<OperationScope & {
      result: 'confirmed' | 'rejected' | 'pending';
      bookingId: string | null;
      code: string | null;
    }>(),
    'Reconcile Failed': props<OperationScope & {
      reason: string;
    }>(),
  },
});
```

**Đáng chú ý:** không có action `Create Canceled` chỉ vì component destroy hoặc HTTP subscription bị ngắt. Muốn biểu diễn **server-confirmed cancellation** thật, cần action khác có **server ACK** của cancel operation. Đừng trộn nó với `Outcome Unknown`.

### Vì sao phải lưu operation ID ở Store?

Lệnh POST có thể tiếp tục sau khi component rời màn hình. Một ID ổn định giúp:

- Không gửi lại cùng logical create bằng một key mới khi timeout.
- Liên kết kết quả và yêu cầu tạo gốc.
- Cho UI khác hoặc trang lịch hẹn hiển thị operation đang chờ.
- Gọi API xác minh trạng thái với ID đã được server hiểu.
- Xóa/ẩn thông tin của session cũ khi logout mà không gắn nhầm dữ liệu cho người dùng khác.

**Nguồn phát ID production cần đủ duy nhất theo phạm vi idempotency backend.** Counter trong unit test là công cụ test, không phải chiến lược uniqueness qua reload/tab/device. Nếu outcome unknown phải được khôi phục sau reload, application cần chiến lược lưu/tra cứu key **an toàn và có giới hạn**, không tự ghi toàn payload riêng tư vào local storage.

## 15. Reducer mutation: chỉ cập nhật operation đúng scope, không sửa giả kết quả

```ts
// booking.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  INITIAL_BOOKING_STATE,
  SAFE_OPERATION_ID,
  hasOwnOperation,
} from './booking.model';
import type {
  BookingOperation,
  BookingState,
} from './booking.model';
import {
  BookingApiActions,
  BookingPageActions,
} from './booking.actions';
import type { OperationScope } from './booking.actions';
import {
  sameContext,
  SessionActions,
} from './shared-context';

function matchesScope(
  state: BookingState,
  a: { workspaceId: string; generation: number },
): boolean {
  return state.context !== null &&
    state.context.workspaceId === a.workspaceId &&
    state.context.generation === a.generation;
}

function getOperation(
  state: BookingState,
  scope: OperationScope,
): BookingOperation | null {
  if (!matchesScope(state, scope)) return null;
  if (!hasOwnOperation(state, scope.operationId)) return null;
  return state.operations[scope.operationId] ?? null;
}

function replaceOperation(
  state: BookingState,
  current: BookingOperation,
  updated: BookingOperation,
): BookingState {
  if (current === updated) return state;
  return {
    ...state,
    operations: {
      ...state.operations,
      [current.operationId]: updated,
    },
  };
}

function isSameAppointment(
  operation: BookingOperation,
  listingId: string,
  slot: string,
): boolean {
  return operation.listingId === listingId &&
    operation.slot === slot;
}

export const bookingReducer = createReducer(
  INITIAL_BOOKING_STATE,

  on(SessionActions.contextChanged, (
    state, { context },
  ): BookingState => {
    if (sameContext(state.context, context)) return state;
    // Đổi session/scope: xóa state đang thấy của owner cũ.
    // Không suy POST cũ đã rollback trên server.
    return {
      ...INITIAL_BOOKING_STATE,
      context,
    };
  }),

  on(BookingPageActions.createRequested, (
    state, action,
  ): BookingState => {
    if (!matchesScope(state, action) ||
        !SAFE_OPERATION_ID.test(action.operationId) ||
        !action.listingId || !action.slot) {
      return state;
    }
    if (state.activeCreateId !== null ||
        hasOwnOperation(state, action.operationId)) {
      return state; // Demo chỉ một POST đang hoạt động, ID không reuse.
    }

    // Ngăn tạo booking trùng cùng listing/slot khi đã confirmed
    // hoặc chưa biết kết quả của operation trước.
    const duplicateIntent = Object.values(state.operations).some(
      operation =>
        isSameAppointment(
          operation, action.listingId, action.slot,
        ) &&
        (operation.status === 'confirmed' ||
         operation.status === 'unknown' ||
         operation.status === 'sending'),
    );
    if (duplicateIntent) return state;

    const operation: BookingOperation = {
      operationId: action.operationId,
      workspaceId: action.workspaceId,
      generation: action.generation,
      listingId: action.listingId,
      slot: action.slot,
      status: 'sending',
      bookingId: null,
      message: null,
    };
    return {
      ...state,
      operations: {
        ...state.operations,
        [action.operationId]: operation,
      },
      activeCreateId: action.operationId,
    };
  }),

  on(BookingApiActions.createConfirmed, (
    state, action,
  ): BookingState => {
    const op = getOperation(state, action);
    if (!op || op.status !== 'sending' ||
        state.activeCreateId !== action.operationId ||
        !action.bookingId) return state;
    const updated = replaceOperation(state, op, {
      ...op,
      status: 'confirmed',
      bookingId: action.bookingId,
      message: null,
    });
    return { ...updated, activeCreateId: null };
  }),

  on(BookingApiActions.createRejected, (
    state, action,
  ): BookingState => {
    const op = getOperation(state, action);
    if (!op || op.status !== 'sending' ||
        state.activeCreateId !== action.operationId) return state;
    const updated = replaceOperation(state, op, {
      ...op,
      status: 'rejected',
      message: action.code,
    });
    return { ...updated, activeCreateId: null };
  }),

  on(BookingApiActions.outcomeUnknown, (
    state, action,
  ): BookingState => {
    const op = getOperation(state, action);
    if (!op || op.status !== 'sending' ||
        state.activeCreateId !== action.operationId) return state;
    const updated = replaceOperation(state, op, {
      ...op,
      status: 'unknown',
      message: action.reason,
    });
    return { ...updated, activeCreateId: null };
  }),

  on(BookingApiActions.statusObserved, (
    state, action,
  ): BookingState => {
    const op = getOperation(state, action);
    // Reconciliation chỉ giải quyết operation chưa rõ kết quả;
    // không ghi đè operation đã confirmed/rejected.
    if (!op || op.status !== 'unknown') return state;

    if (action.result === 'confirmed' && action.bookingId) {
      return replaceOperation(state, op, {
        ...op,
        status: 'confirmed',
        bookingId: action.bookingId,
        message: null,
      });
    }
    if (action.result === 'rejected' && action.code) {
      return replaceOperation(state, op, {
        ...op,
        status: 'rejected',
        message: action.code,
      });
    }
    // 'pending' hoặc payload không đủ chứng cứ: vẫn unknown.
    return state;
  }),

  on(BookingApiActions.reconcileFailed, (
    state, action,
  ): BookingState => {
    const op = getOperation(state, action);
    if (!op || op.status !== 'unknown') return state;
    if (op.message === action.reason) return state;
    return replaceOperation(state, op, {
      ...op,
      message: action.reason,
    });
  }),
);
```

### Ba bất biến quan trọng

1. **Không có transition `sending → canceled` chỉ từ unsubscribe.** Reducer chưa từng nhận bằng chứng server đã hủy.
2. **`unknown` không phải ngõ cụt:** server trả kết quả có thẩm quyền thì `statusObserved` có thể đưa operation sang `confirmed` hoặc `rejected`.
3. **Không lộ kết quả khác session:** khi `SessionActions.contextChanged` reset state, action cũ cho W-A/generation 7 không thể tạo lại operation trong W-B; việc server đã làm gì vẫn cần tra cứu đúng quyền ở backend.

### Vì sao demo chỉ cho một POST create active?

Đây là **giới hạn nghiệp vụ được chọn cho bài**, giúp người học tập trung vào hủy/nhất quán. Ứng dụng thực có thể cho nhiều tạo lịch hẹn độc lập chạy đồng thời, nhưng khi đó cần registry và concurrency policy **theo operation ID**, không dùng một `activeCreateId` toàn cục. Không dùng `exhaustMap` toàn cục nếu reducer đã chấp nhận một operation khác: operation ấy sẽ bị bỏ ở Effect trong khi Store vẫn đợi.

## 16. Reconciliation: kết quả không rõ phải được xác minh

Một API xác minh có thể trả:

```json
{
  "result": "confirmed",
  "bookingId": "booking-501",
  "code": null
}
```

Hoặc:

```json
{
  "result": "pending",
  "bookingId": null,
  "code": null
}
```

Theo hợp đồng ví dụ, chỉ response `confirmed` hoặc `rejected` **được backend xác nhận có thẩm quyền** mới quyết định outcome cuối. Response `pending` chưa đủ. `404` có thể là “chưa có trong read model” nếu hệ thống nhất quán cuối cùng, không thể tự động suy “POST chắc chắn không đến”.

**Không tự gửi lại POST với key mới** sau lần đầu bị timeout. Hãy tra cứu `operationId`, và nếu backend có contract retry idempotent, có thể thử lại **cùng key và cùng payload** trong cửa sổ retention được công bố.

## 17. HTTP adapter cho mutation: giữ nguyên logical operation ID

```ts
// booking.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';

export interface CreateBookingRequest {
  readonly operationId: string;
  readonly workspaceId: string;
  readonly listingId: string;
  readonly slot: string;
}

export interface CreateBookingResponse {
  readonly bookingId: string;
}

export interface OperationStatusResponse {
  readonly result: 'confirmed' | 'rejected' | 'pending';
  readonly bookingId: string | null;
  readonly code: string | null;
}

@Injectable({ providedIn: 'root' })
export class BookingApi {
  private readonly http = inject(HttpClient);

  create(
    request: CreateBookingRequest,
  ): Observable<CreateBookingResponse> {
    const url = '/api/workspaces/' +
      encodeURIComponent(request.workspaceId) +
      '/viewing-appointments';

    return this.http.post<CreateBookingResponse>(
      url,
      { listingId: request.listingId, slot: request.slot },
      {
        headers: { 'Idempotency-Key': request.operationId },
      },
    );
  }

  readOperation(
    workspaceId: string,
    operationId: string,
  ): Observable<OperationStatusResponse> {
    return this.http.get<OperationStatusResponse>(
      '/api/workspaces/' +
        encodeURIComponent(workspaceId) +
        '/operations/' +
        encodeURIComponent(operationId),
    );
  }
}
```

`HttpClient.post` trả Observable lạnh: thông thường request bắt đầu khi được subscribe. Điều đó **không biến POST thành operation có thể rollback**. Ngay khi transport đã gửi request, server có thể tiếp tục xử lý độc lập với subscription.

### Header idempotency chỉ hiệu quả nếu server thực thi

Server phải định nghĩa khóa được so trong phạm vi nào (user/tenant + operation), giữ bao lâu, xử lý cùng key/cùng payload và cùng key/khác payload ra sao. Nếu server bỏ qua header hoặc hết retention, client không thể tự bảo đảm “retry không tạo trùng”.

**Một lỗ hổng UX cần phòng:** user mất kết nối rồi refresh trang. Nếu ID chỉ tồn tại trong component bị destroy, client sẽ không biết phải tra cứu operation nào. Hãy có cơ chế khôi phục/tra cứu theo server identity hoặc lưu **tối thiểu metadata được phép** với TTL và kiểm soát quyền; không tự đưa token, booking payload riêng tư vào browser storage.

## 18. Phân loại lỗi: không gọi mọi HTTP error là server từ chối

Một bảng để quyết định action:

| Phản hồi/biến cố | Ý nghĩa hợp lệ theo ví dụ | Action tương ứng |
| --- | --- | --- |
| `201` có `bookingId` hợp lệ | Server xác nhận đã tạo | `Create Confirmed` |
| `422` với mã `SLOT_UNAVAILABLE` theo API contract | Server xác nhận **chưa tạo** vì slot không thể đặt | `Create Rejected` |
| `status=0`, mất mạng, abort bất ngờ | Không biết operation đã tới server/commit chưa | `Outcome Unknown` |
| `504 Gateway Timeout` | Gateway không có response cuối; server có thể tiếp tục | `Outcome Unknown` |
| `500` không có xác nhận dứt khoát | Không đủ bằng chứng về kết quả | `Outcome Unknown` |
| `409` | Có thể là conflict hoặc replay operation đã có | **Đọc contract**, nếu không rõ thì `unknown` |
| `200/201` nhưng response body thiếu ID | Payload sai contract, không thể xác nhận local identity | `Outcome Unknown` và điều tra |
| User rời component | Không phải một HTTP outcome | **Không** dispatch `Create Rejected/Canceled` |

**Chỉ coi 422 là “chắc chắn chưa tạo” nếu backend thực sự cam kết điều đó cho mã `SLOT_UNAVAILABLE`.** Trong hệ thống thật, một số status code có thể được trả từ gateway/lớp khác mà không nói đủ về commit. Chính sách phân loại phải xuất phát từ API contract, không từ việc mã HTTP thuộc nhóm 4xx hay 5xx nói chung.

### Utility phân loại có thể kiểm thử

```ts
// booking-errors.ts
import { HttpErrorResponse } from '@angular/common/http';

export function definitiveCreateRejection(
  error: unknown,
): string | null {
  if (!(error instanceof HttpErrorResponse)) return null;

  const body: unknown = error.error;
  if (error.status === 422 &&
      typeof body === 'object' &&
      body !== null &&
      'code' in body &&
      body.code === 'SLOT_UNAVAILABLE') {
    return 'SLOT_UNAVAILABLE';
  }
  return null;
}
```

Không log toàn bộ `error.error` ra action Store: server trả lỗi có thể chứa thông tin nhạy cảm. UI dùng mã lỗi/hướng dẫn đã chuẩn hóa. Nếu lỗi chưa phân loại được, trạng thái vẫn phải cho phép **reconcile**.

## 19. NgRx Effects cho POST: **không dùng `switchMap` để giả rollback**

```ts
// booking.selectors.ts
import { createFeature } from '@ngrx/store';
import { bookingReducer } from './booking.reducer';

export const bookingFeature = createFeature({
  name: 'booking',
  reducer: bookingReducer,
});
```

```ts
// booking.effects.ts
import { inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  catchError,
  distinctUntilChanged,
  filter,
  map,
  mergeMap,
  of,
} from 'rxjs';
import { BookingApi } from './booking.api';
import { definitiveCreateRejection } from './booking-errors';
import {
  BookingApiActions,
  BookingPageActions,
} from './booking.actions';
import { bookingFeature } from './booking.selectors';

export const createBookingEffect = createEffect(
  (
    actions$ = inject(Actions),
    store = inject(Store),
    api = inject(BookingApi),
  ) => actions$.pipe(
    ofType(BookingPageActions.createRequested),
    concatLatestFrom(() =>
      store.select(bookingFeature.selectBookingState),
    ),
    filter(([a, state]) => {
      const operation = state.operations[a.operationId];
      return state.context?.workspaceId === a.workspaceId &&
        state.context?.generation === a.generation &&
        state.activeCreateId === a.operationId &&
        operation?.status === 'sending' &&
        operation.listingId === a.listingId &&
        operation.slot === a.slot;
    }),
    map(([a]) => a),
    // Replay cùng action ID khi request còn pending không
    // được tự khởi động POST thứ hai.
    distinctUntilChanged((a, b) =>
      a.operationId === b.operationId &&
      a.workspaceId === b.workspaceId &&
      a.generation === b.generation,
    ),
    // Demo cho một create active; mergeMap không tự hủy
    // operation cũ khi action mới đến.
    mergeMap(a =>
      api.create({
        operationId: a.operationId,
        workspaceId: a.workspaceId,
        listingId: a.listingId,
        slot: a.slot,
      }).pipe(
        map(response => {
          if (typeof response?.bookingId !== 'string' ||
              !response.bookingId) {
            // HTTP trả nhưng không xác nhận được resource ID.
            throw new Error('INVALID_CREATE_RESPONSE');
          }
          return BookingApiActions.createConfirmed({
            operationId: a.operationId,
            workspaceId: a.workspaceId,
            generation: a.generation,
            bookingId: response.bookingId,
          });
        }),
        // Đặt catchError ở INNER để Effect tiếp tục sống.
        catchError((error: unknown) => {
          const code = definitiveCreateRejection(error);
          if (code) {
            return of(BookingApiActions.createRejected({
              operationId: a.operationId,
              workspaceId: a.workspaceId,
              generation: a.generation,
              code,
            }));
          }
          return of(BookingApiActions.outcomeUnknown({
            operationId: a.operationId,
            workspaceId: a.workspaceId,
            generation: a.generation,
            reason: 'Chưa xác minh kết quả từ máy chủ.',
          }));
        }),
      ),
    ),
  ),
  { functional: true },
);
```

**Tại sao dùng `mergeMap`?** Nó không hủy create operation trước chỉ vì có lệnh khác. Reducer của demo chỉ chấp nhận **một create đang gửi**; operation khác đang pending bị no-op. Nếu sau một lỗi kết quả chưa rõ lại tạo operation **khác mục đích**, `mergeMap` có thể tiếp tục theo dõi cả hai HTTP streams, còn mỗi outcome guard theo ID riêng.

### Hàng rào duplicate không thay được idempotency server

`distinctUntilChanged` chỉ dedupe những create commands **liên tiếp trong stream Effect đã quan sát**. Nó không bảo vệ trước reload, tab khác, retry ở proxy hoặc một client khác. Hơn nữa, nếu owner root được khởi tạo lại, bộ nhớ về action trước cũng biến mất. **Chỉ backend có hợp đồng idempotency mới giải quyết duplicate mutation qua network/reload/client boundaries**.

### Khi component destroy

`createBookingEffect` được đăng ký **ở root application** trong ví dụ: component rời màn hình không tự hủy inner HTTP. Khi POST hoàn tất, action được dispatch và root Store có thể giữ `confirmed`. Điều này giúp tránh đánh mất thông tin chỉ vì component đã unmount. Nhưng nó cũng yêu cầu **quản lý session và quyền** cẩn thận: nếu logout giữa chừng, reducer bỏ outcome khỏi session mới, backend vẫn có thể đã commit operation cũ.

## 20. Effect đối chiếu operation chưa rõ

```ts
// booking.reconcile.effects.ts
import { inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  catchError,
  filter,
  map,
  mergeMap,
  of,
} from 'rxjs';
import { BookingApi } from './booking.api';
import {
  BookingApiActions,
  BookingPageActions,
} from './booking.actions';
import { bookingFeature } from './booking.selectors';

export const reconcileBookingEffect = createEffect(
  (
    actions$ = inject(Actions),
    store = inject(Store),
    api = inject(BookingApi),
  ) => actions$.pipe(
    ofType(BookingPageActions.reconcileRequested),
    concatLatestFrom(() =>
      store.select(bookingFeature.selectBookingState),
    ),
    filter(([a, state]) =>
      state.context?.workspaceId === a.workspaceId &&
      state.context?.generation === a.generation &&
      state.operations[a.operationId]?.status === 'unknown',
    ),
    mergeMap(([a]) =>
      api.readOperation(
        a.workspaceId,
        a.operationId,
      ).pipe(
        map(reply => {
          // Chỉ nâng lên confirmed/rejected nếu payload đủ bằng chứng.
          const result =
            reply?.result === 'confirmed' &&
            typeof reply.bookingId === 'string' &&
            reply.bookingId.length > 0
              ? 'confirmed' as const
              : reply?.result === 'rejected' &&
                typeof reply.code === 'string' &&
                reply.code.length > 0
                ? 'rejected' as const
                : 'pending' as const;

          return BookingApiActions.statusObserved({
            operationId: a.operationId,
            workspaceId: a.workspaceId,
            generation: a.generation,
            result,
            bookingId: result === 'confirmed'
              ? reply.bookingId : null,
            code: result === 'rejected' ? reply.code : null,
          });
        }),
        catchError(() => of(BookingApiActions.reconcileFailed({
          operationId: a.operationId,
          workspaceId: a.workspaceId,
          generation: a.generation,
          reason: 'Chưa thể xác minh, hãy kiểm tra lại.',
        }))),
      ),
    ),
  ),
  { functional: true },
);
```

Reconciliation dùng GET đọc trạng thái operation, **không tự gọi lại POST**. Một request check lỗi không được biến operation thành `rejected`. Nó giữ `unknown` và thông báo chưa xác minh.

### Vì sao không `switchMap` ở cấp toàn bộ reconcile stream?

Nếu đang kiểm tra op-101 rồi user kiểm tra op-102, `switchMap` toàn cục có thể unsubscribe kết quả của op-101. Trong demo dùng `mergeMap` để các operation được tra cứu độc lập. Với hệ thống thật cần giới hạn đồng thời, dedupe check theo operation ID và timeout/retry phù hợp; **tăng thêm một GET xác minh không nên tạo thêm POST**, nhưng vẫn phải tránh DoS/rate limit.

### Server phải xác thực cả thao tác truy vấn trạng thái

Không chỉ create/cancel endpoints, `GET /operations/{operationId}` cũng cần kiểm tra người dùng có quyền thấy operation này. Operation ID có thể bị đoán hoặc rò rỉ; không coi việc biết ID là quyền đọc. Khi session đổi, reducer không nhận outcome cũ cho scope mới.

## 21. Đăng ký state owner: GET theo view, POST theo operation

```ts
// app.config.ts — một cấu hình minh họa Angular standalone.
import type { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { searchReducer } from './search.reducer';
import { bookingReducer } from './booking.reducer';
import { listingSearchEffect } from './search.effects';
import { createBookingEffect } from './booking.effects';
import { reconcileBookingEffect }
  from './booking.reconcile.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({
      search: searchReducer,
      booking: bookingReducer,
    }),
    provideEffects({
      listingSearchEffect,
      createBookingEffect,
      reconcileBookingEffect,
    }),
  ],
};
```

Đăng ký `Booking` tại root là **quyết định về lifecycle** trong ví dụ: route component có thể biến mất nhưng operation tracker vẫn tồn tại cho đến khi session/reset phù hợp. Nếu một feature chỉ được cung cấp ở route-scoped provider, việc rời route có thể destroy Effect; lúc đó phải có cơ chế tra cứu operation từ server, không giả định POST bị rollback.

### Vị trí đặt `takeUntilDestroyed`

| Subscription | Owner nên dùng | Khi owner bị destroy |
| --- | --- | --- |
| Form changes dùng riêng SearchPage | SearchPage component | Dọn subscription |
| GET search phục vụ SearchPage | View/feature search owner | Có thể unsubscribe/abort khi rời view |
| Booking POST đã gửi | Operation owner/feature hoặc root phù hợp | **Không mất chứng cứ nghiệp vụ**; tiếp tục theo dõi hoặc có reconciliation server |
| Booking status indicator trong component | Component đọc từ root Store | Dọn listener UI, **không tự hủy operation** |
| WebSocket nhận server operation events | Session/operation stream owner | Theo chính sách scope, reattach/reconcile khi cần |

Không có một vòng đời phù hợp cho **mọi** Observable. “Dùng `takeUntilDestroyed` cho tất cả subscriptions” là lời khuyên thiếu điều kiện nếu nó được hiểu là **tất cả công việc server phải biến mất cùng component**.

## 22. Component đặt lịch: UI có thể biến mất, operation owner vẫn còn

Ví dụ tạo operation ID qua một service. Trong unit test có thể thay service bằng ID cố định; trong browser production dùng một bộ cấp ID đủ duy nhất, và hợp đồng server kiểm soát idempotency.

```ts
// operation-ids.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class OperationIds {
  next(): string {
    // Ví dụ dùng trong browser secure context.
    // Dự án SSR/môi trường không có Web Crypto cần adapter phù hợp.
    return 'op-' + crypto.randomUUID();
  }
}
```

```ts
// booking-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import {
  BookingPageActions,
} from './booking.actions';
import { bookingFeature } from './booking.selectors';
import {
  APPOINTMENT_SLOT,
} from './booking.model';
import { OperationIds } from './operation-ids';

@Component({
  selector: 'app-booking-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (state().context; as ctx) {
      <p>Workspace {{ ctx.workspaceId }}</p>
      <label for="slot">Thời gian xem nhà</label>
      <input id="slot" [formControl]="slot" />
      <button
        type="button"
        data-testid="create"
        [disabled]="!canCreate()"
        (click)="create()">
        Đặt lịch xem H-101
      </button>
      <ul>
        @for (op of operations(); track op.operationId) {
          <li>
            <span>{{ op.operationId }}</span>:
            @switch (op.status) {
              @case ('sending') {
                <span>Đang gửi yêu cầu</span>
              }
              @case ('confirmed') {
                <span>Đã đặt lịch {{ op.bookingId }}</span>
              }
              @case ('rejected') {
                <span>Không thể đặt: {{ op.message }}</span>
              }
              @case ('unknown') {
                <span>Chưa xác minh kết quả</span>
                <button type="button"
                  (click)="check(op.operationId)">
                  Kiểm tra trạng thái
                </button>
              }
            }
          </li>
        }
      </ul>
    } @else {
      <p>Chưa có workspace hợp lệ.</p>
    }
  `,
})
export class BookingPageComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(OperationIds);

  readonly state = this.store.selectSignal(
    bookingFeature.selectBookingState,
  );
  readonly slot = new FormControl(
    APPOINTMENT_SLOT,
    { nonNullable: true },
  );
  readonly slotValue = toSignal(this.slot.valueChanges, {
    initialValue: this.slot.value,
  });
  readonly operations = computed(() =>
    Object.values(this.state().operations),
  );
  readonly canCreate = computed(() => {
    const state = this.state();
    const slot = this.slotValue();
    return state.context !== null &&
      state.activeCreateId === null &&
      slot.trim().length > 0 &&
      !this.operations().some(op =>
        op.listingId === 'H-101' &&
        op.slot === slot &&
        (op.status === 'sending' ||
         op.status === 'unknown' ||
         op.status === 'confirmed'),
      );
  });

  create(): void {
    const context = this.state().context;
    const slot = this.slot.value.trim();
    if (!context || !this.canCreate() || !slot) return;

    this.store.dispatch(BookingPageActions.createRequested({
      operationId: this.ids.next(),
      workspaceId: context.workspaceId,
      generation: context.generation,
      listingId: 'H-101',
      slot,
    }));
  }

  check(operationId: string): void {
    const context = this.state().context;
    if (!context) return;
    this.store.dispatch(BookingPageActions.reconcileRequested({
      operationId,
      workspaceId: context.workspaceId,
      generation: context.generation,
    }));
  }
}
```

**Điều component không làm:** tự subscribe POST, tự đánh dấu canceled khi destroy, tự retry bằng operation ID mới sau timeout, hoặc đọc lại booking mới từ server trước khi backend có contract.

### Thông tin riêng tư và session

Khi `SessionActions.contextChanged({context:null})` (logout), reducer xóa operation details khỏi state hiển thị của session cũ. POST đã gửi có thể vẫn chạy tại backend. Cần cơ chế reattach/reconciliation được server cho phép khi đăng nhập lại, nhưng không mang data W-A sang W-B một cách tự động. **Root Store không có nghĩa dữ liệu thuộc mọi tài khoản đều được phép cùng tồn tại/hiển thị.**

## 23. Test một sự thật cơ bản: unsubscribe không hoàn tác side effect

Đây là **mô phỏng RxJS thuần**, không phải test server thật. Nguồn giả lập một operation đã có tác dụng phụ **trước khi trả response**.

```ts
// unsubscribe-semantics.spec.ts
import { Observable, Subject } from 'rxjs';

it('không nhận response không có nghĩa side effect chưa xảy ra', () => {
  const response = new Subject<string>();
  const observed: string[] = [];
  let committed = 0; // Mô phỏng thay đổi ở hệ thống độc lập.

  const operation$ = new Observable<string>(subscriber => {
    committed++; // Side effect giả đã xảy ra.
    const inner = response.subscribe(subscriber);
    return () => inner.unsubscribe();
  });

  const subscription = operation$.subscribe(value =>
    observed.push(value),
  );
  expect(committed).toBe(1);

  subscription.unsubscribe(); // Chỉ chấm dứt việc quan sát.
  response.next('booking-501'); // Bên ngoài vẫn có thể tạo outcome.

  expect(observed).toEqual([]); // UI không nhận response.
  expect(committed).toBe(1);   // Side effect đã xảy ra không bị đảo.
});
```

Không suy từ mock này rằng **mọi POST luôn commit trước unsubscribe**. Nó chứng minh một mệnh đề yếu nhưng quan trọng: **RxJS unsubscribe không có semantics giao dịch tự động hoàn tác một side effect đã xảy ra**.

### Phân biệt unsubscribe với `finalize`

`finalize` chạy khi Observable **complete, error hoặc unsubscribe**. Nếu viết:

```ts
// SAI đối với mutation:
api.create(request).pipe(
  finalize(() => store.dispatch(
    BookingApiActions.createRejected({
      ...scope,
      code: 'CANCELED',
    }),
  )),
);
```

thì ngay cả khi server trả 201 thành công, `finalize` vẫn chạy và có thể dispatch **Create Rejected** giả. `finalize` phù hợp cho **dọn resource/log kết thúc subscription** chứ không tự cho biết operation đã commit/reject/cancel ra sao.

## 24. Tối thiểu cần một test xác nhận lifecycle khác nhau

Một test component nên khẳng định: **rời màn hình đặt lịch không giết Effect root**, trong khi một GET tìm kiếm thuộc view có thể bị cancel theo owner policy. Cả hai đều là subscription, nhưng không được ép chúng có cùng lifecycle.

Ví dụ ở phần sau sẽ dùng `HttpTestingController` và `fixture.destroy()`. Kết quả cần chứng minh chỉ là **Effect còn nhận được response mô phỏng sau khi UI destroy**; muốn biết server thực tế có commit sau transport abort hay không, phải có **backend integration test/telemetry**.

## 25. Test GET: r2 hủy transport r1, stale action không thay danh sách

```ts
// consistency.integration.spec.ts — phần imports chung.
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideStore } from '@ngrx/store';

import { CONTEXT_A, SessionActions }
  from './shared-context';
import { HIT_STUDIO, HIT_TWO_BED }
  from './search.model';
import {
  SearchPageActions,
  SearchApiActions,
} from './search.actions';
import { searchReducer } from './search.reducer';
import { searchFeature } from './search.selectors';
import { listingSearchEffect } from './search.effects';

import { bookingReducer } from './booking.reducer';
import { bookingFeature } from './booking.selectors';
import { BookingPageComponent } from './booking-page.component';
import {
  BookingPageActions,
} from './booking.actions';
import { createBookingEffect } from './booking.effects';
import { reconcileBookingEffect }
  from './booking.reconcile.effects';
import { OperationIds } from './operation-ids';
import { APPOINTMENT_SLOT } from './booking.model';

describe('Consistency integration: GET vs POST', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [BookingPageComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({
          search: searchReducer,
          booking: bookingReducer,
        }),
        provideEffects({
          listingSearchEffect,
          createBookingEffect,
          reconcileBookingEffect,
        }),
        // Deterministic ID cho test, không thay ID source production.
        { provide: OperationIds, useValue: { next: () => 'op-101' } },
      ],
    });
  });

  it('GET r1 bị cancel, chỉ result r2 được commit', () => {
    const store = TestBed.inject(Store);
    const http = TestBed.inject(HttpTestingController);
    const state = store.selectSignal(
      searchFeature.selectSearchState,
    );

    store.dispatch(SessionActions.contextChanged({
      context: CONTEXT_A,
    }));
    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'studio',
    }));
    const r1 = http.expectOne(req =>
      req.url === '/api/workspaces/W-A/listings' &&
      req.params.get('q') === 'studio',
    );

    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r2', query: '2 phòng ngủ',
    }));
    expect(r1.cancelled).toBeTrue();
    const r2 = http.expectOne(req =>
      req.url === '/api/workspaces/W-A/listings' &&
      req.params.get('q') === '2 phòng ngủ',
    );
    r2.flush([HIT_TWO_BED]);

    expect(state().status).toBe('ready');
    expect(state().hits.map(h => h.listingId)).toEqual(['H-202']);
    const ready = state();

    // Nguồn khác (cache/websocket) vẫn có thể phát action r1 cũ.
    store.dispatch(SearchApiActions.succeeded({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'studio',
      hits: [HIT_STUDIO],
    }));
    expect(state()).toBe(ready);
    expect(state().hits.map(h => h.listingId)).toEqual(['H-202']);

    http.verify({ ignoreCancelled: true });
  });
});
```

**Test đã kiểm tra được:** client unsubscribe request GET r1 và reducer không commit result r1 muộn. **Test không kết luận:** server không nhận GET r1 hoặc đã dừng CPU work tại backend.

## 26. Test POST: component destroy nhưng root Effect vẫn có outcome

Thêm test sau vào cùng `describe('Consistency integration: GET vs POST', ...)` ở phần 25, để dùng cùng providers.

```ts
it('đóng màn hình không tự cancel POST do root Effect sở hữu', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);
  const state = store.selectSignal(
    bookingFeature.selectBookingState,
  );

  store.dispatch(SessionActions.contextChanged({
    context: CONTEXT_A,
  }));
  const fixture = TestBed.createComponent(BookingPageComponent);
  fixture.detectChanges();

  const create = fixture.nativeElement.querySelector(
    '[data-testid="create"]',
  ) as HTMLButtonElement;
  expect(create.disabled).toBeFalse();
  create.click();

  const request = http.expectOne(req =>
    req.method === 'POST' &&
    req.url === '/api/workspaces/W-A/viewing-appointments',
  );
  expect(request.request.headers.get('Idempotency-Key'))
    .toBe('op-101');
  expect(request.request.body).toEqual({
    listingId: 'H-101',
    slot: APPOINTMENT_SLOT,
  });
  expect(state().operations['op-101'].status).toBe('sending');

  fixture.destroy();
  // Inner POST thuộc root Effect chứ không thuộc component.
  expect(request.cancelled).toBeFalse();

  request.flush(
    { bookingId: 'booking-501' },
    { status: 201, statusText: 'Created' },
  );

  expect(state().operations['op-101'].status).toBe('confirmed');
  expect(state().operations['op-101'].bookingId)
    .toBe('booking-501');
  http.verify();
});
```

**Đọc đúng kết quả:** test **mô phỏng backend trả success sau khi component destroy** để xác minh kiến trúc owner. Nó không chứng minh POST luôn thành công, cũng không chứng minh mọi server sẽ tiếp tục sau khi socket client đóng.

### Nếu POST được gắn `takeUntilDestroyed(component)` thì sao?

Khi component destroy, `HttpClient` có thể unsubscribe/abort transport. Trong test, request có thể hiện `cancelled=true`; **đó vẫn không phải một kết luận server rollback**. Quan trọng hơn, UI/Store có thể mất kênh nhận ACK và không biết operation đã được tạo. Vì thế chọn owner phải dựa trên **lifecycle của logical operation**, không chỉ lifecycle của view.

## 27. Test timeout: `unknown → reconcile → confirmed`

```ts
// Thêm trong cùng describe và beforeEach ở phần 25.
it('504 không tự thành rejected; GET status xác minh confirmed', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);
  const state = store.selectSignal(
    bookingFeature.selectBookingState,
  );
  const scope = {
    operationId: 'op-101',
    workspaceId: 'W-A',
    generation: 7,
  };

  store.dispatch(SessionActions.contextChanged({
    context: CONTEXT_A,
  }));
  store.dispatch(BookingPageActions.createRequested({
    ...scope,
    listingId: 'H-101',
    slot: APPOINTMENT_SLOT,
  }));
  const create = http.expectOne(req =>
    req.method === 'POST' &&
    req.url.endsWith('/viewing-appointments'),
  );

  // Gateway không đưa kết quả cuối tới client.
  create.flush('Gateway Timeout', {
    status: 504,
    statusText: 'Gateway Timeout',
  });

  expect(state().operations['op-101'].status).toBe('unknown');
  expect(state().operations['op-101'].bookingId).toBeNull();
  expect(state().activeCreateId).toBeNull();

  store.dispatch(BookingPageActions.reconcileRequested(scope));
  const check = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/workspaces/W-A/operations/op-101',
  );
  check.flush({
    result: 'confirmed',
    bookingId: 'booking-501',
    code: null,
  });

  expect(state().operations['op-101'].status).toBe('confirmed');
  expect(state().operations['op-101'].bookingId)
    .toBe('booking-501');
  http.verify();
});
```

### Vì sao đây là test nhất quán, không chỉ test UI?

Nó buộc client giữ nhận thức rằng **mất response không đồng nghĩa server không thực hiện**. Nếu một developer sửa `catchError` thành `Create Rejected` cho mọi 504, test này sẽ fail. Nếu một developer cho phép tạo operation mới cùng listing/slot khi `unknown`, test bổ sung ở phần 29 sẽ bắt lỗi duplicate intent.

## 28. Test server từ chối dứt khoát và kết quả xác minh vẫn chưa rõ

```ts
// Thêm trong describe từ phần 25.
it('422 với mã contract là rejected, không phải unknown', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);
  const state = store.selectSignal(bookingFeature.selectBookingState);

  store.dispatch(SessionActions.contextChanged({
    context: CONTEXT_A,
  }));
  store.dispatch(BookingPageActions.createRequested({
    workspaceId: 'W-A', generation: 7,
    operationId: 'op-101',
    listingId: 'H-101', slot: APPOINTMENT_SLOT,
  }));
  http.expectOne(req => req.method === 'POST').flush(
    { code: 'SLOT_UNAVAILABLE' },
    { status: 422, statusText: 'Unprocessable Content' },
  );
  expect(state().operations['op-101'].status).toBe('rejected');
  expect(state().operations['op-101'].message)
    .toBe('SLOT_UNAVAILABLE');
  http.verify();
});

it('GET status pending không được biến unknown thành rejected', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);
  const state = store.selectSignal(bookingFeature.selectBookingState);
  const scope = {
    workspaceId: 'W-A', generation: 7, operationId: 'op-101',
  };

  store.dispatch(SessionActions.contextChanged({
    context: CONTEXT_A,
  }));
  store.dispatch(BookingPageActions.createRequested({
    ...scope, listingId: 'H-101', slot: APPOINTMENT_SLOT,
  }));
  http.expectOne(req => req.method === 'POST').flush(
    'Network uncertainty',
    { status: 0, statusText: 'Unknown Error' },
  );
  expect(state().operations['op-101'].status).toBe('unknown');

  store.dispatch(BookingPageActions.reconcileRequested(scope));
  http.expectOne(req => req.method === 'GET').flush({
    result: 'pending',
    bookingId: null,
    code: null,
  });
  expect(state().operations['op-101'].status).toBe('unknown');
  http.verify();
});
```

**Giới hạn của status 0 trong testing backend:** mô phỏng một `HttpErrorResponse` với status 0 giúp kiểm tra **client classification**. Nó không tạo một sự kiện mạng vật lý và không thể biết server có commit. Nếu muốn mô phỏng network error theo API của Angular test backend hiện dùng, có thể dùng `TestRequest.error(...)` với `ProgressEvent` tương ứng; semantics quan trọng vẫn là outcome unknown.

## 29. Test không tạo hai logical operations cho cùng một lịch chưa rõ

```ts
// Thêm trong describe từ phần 25.
it('unknown op-101 chặn tạo op-102 cho cùng listing và slot', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);
  const state = store.selectSignal(bookingFeature.selectBookingState);

  store.dispatch(SessionActions.contextChanged({
    context: CONTEXT_A,
  }));
  store.dispatch(BookingPageActions.createRequested({
    workspaceId: 'W-A', generation: 7,
    operationId: 'op-101', listingId: 'H-101',
    slot: APPOINTMENT_SLOT,
  }));
  http.expectOne(req => req.method === 'POST').flush(
    'Timeout',
    { status: 504, statusText: 'Gateway Timeout' },
  );
  expect(state().operations['op-101'].status).toBe('unknown');

  const before = state();
  store.dispatch(BookingPageActions.createRequested({
    workspaceId: 'W-A', generation: 7,
    operationId: 'op-102', listingId: 'H-101',
    slot: APPOINTMENT_SLOT,
  }));
  expect(state()).toBe(before); // Reducer no-op.
  expect(state().operations['op-102']).toBeUndefined();
  http.expectNone(req => req.method === 'POST');
  http.verify();
});
```

Nếu người dùng chủ ý muốn **lịch hẹn thứ hai** cho cùng căn hộ và giờ, product/backend phải định nghĩa rõ semantics; ví dụ demo cố ý ngăn trùng theo `listingId + slot` khi đang pending/unknown/confirmed. Đây là quyết định chính sách để minh họa an toàn sau timeout, **không phải luật áp dụng cho mọi ứng dụng**.

## 30. Rời màn hình GET: dọn view không phải lệnh hủy nghiệp vụ

Nếu search state nằm ở root Store nhưng chỉ một SearchPage sở hữu kết quả hiển thị, route leave cần một event **clear** có nghĩa; nếu không, root Effect vẫn có thể giữ GET pending khi component đã biến mất.

```ts
// listing-search-scope.component.ts — ví dụ view có quyền sở hữu
// độc quyền search state (không dùng khi nhiều view chia sẻ search).
import {
  Component,
  DestroyRef,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { SearchPageActions } from './search.actions';
import { searchFeature } from './search.selectors';

@Component({
  selector: 'app-listing-search-scope',
  standalone: true,
  template: `
    <p>Search status: {{ state().status }}</p>
  `,
})
export class ListingSearchScopeComponent {
  private readonly store = inject(Store);
  readonly state = this.store.selectSignal(
    searchFeature.selectSearchState,
  );

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      this.store.dispatch(SearchPageActions.cleared());
    });
  }
}
```

**Hai biến cố khác nhau xảy ra khi rời route:**

1. Component bị destroy → Angular ngừng render view và dọn bindings/listeners thuộc component.
2. Event `SearchPageActions.cleared` → reducer reset state và Effect cancel GET pending.

Nếu không có dòng dispatch, **chỉ việc không render nữa** không có nghĩa root Effect đã unsubscribe GET. Ngược lại, nếu Search feature được chia sẻ giữa hai màn hình, component A không được vô điều kiện clear trạng thái của component B; phải dùng scope owner, route-leave action riêng, reference counting hoặc feature lifecycle có contract.

**Không dùng mẫu clear-on-destroy này cho POST tạo lịch hẹn** nếu mục đích chỉ là đóng view: nó không phải một lệnh hủy booking trên server.

## 31. Khi thật sự muốn hủy operation: cần giao thức với server

Một API cancel được thiết kế có thể nhận:

```http
POST /api/workspaces/W-A/operations/op-101/cancel
Idempotency-Key: cancel-op-101
```

Server phải trả kết quả có ý nghĩa, ví dụ:

```json
{
  "result": "canceled_before_commit",
  "operationId": "op-101"
}
```

hoặc:

```json
{
  "result": "already_committed",
  "operationId": "op-101",
  "bookingId": "booking-501"
}
```

**Điều kiện tiên quyết:** server có khả năng quyết định trạng thái operation **một cách nhất quán** khi cancel và commit đua nhau. Không chỉ thêm route `/cancel` rồi trong handler ghi một flag in-memory mà cho rằng đã hủy job ở queue khác.

### State machine ở server

```mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Processing: worker bắt đầu
    Accepted --> Canceled: server thắng race cancel
    Processing --> Committed: commit thành công
    Processing --> Canceled: hủy an toàn nếu nghiệp vụ cho phép
    Processing --> Rejected: validation/constraint từ chối
    Committed --> [*]
    Canceled --> [*]
    Rejected --> [*]
```

Đây là **mô hình logic**; ứng dụng thực có thể dùng nhiều trạng thái, queue, saga hoặc timeout. Chỉ một chuyển đổi được server **chứng thực thành công** mới cho phép client hiển thị “operation đã hủy”. Nếu request cancel cũng timeout, **kết quả cancel lại có thể unknown**, phải hỏi trạng thái operation.

### ACK `202 Accepted` chưa đủ

`202` thường có nghĩa server nhận yêu cầu xử lý bất đồng bộ, **không** có nghĩa việc hủy đã hoàn tất. Nếu cancel API trả `202`, client nên hiển thị “Đang xử lý yêu cầu hủy” và tiếp tục đọc trạng thái có thẩm quyền; không tự hiển thị `canceled`.

### Cancellation race phải được xử lý nguyên tử

```text
T1: POST create(op-101) đã accepted.
T2: Worker bắt đầu transaction ghi booking.
T3: Client gửi cancel(op-101).
T4: Worker commit booking-501.
T5: Cancel handler thấy trạng thái already_committed.
```

Trong lịch này, **server không được trả “canceled_before_commit”** nếu booking đã commit. Hợp đồng server phải dùng cơ chế tương thích với transaction/queue và resource state (ví dụ compare-and-set, khóa/transaction hoặc state machine có đồng bộ). Chỉ client gửi cancel trước thời gian response **không xác định** ai thắng.

## 32. Đã commit thì “hủy” thường là một operation **bù trừ**

Một lịch hẹn `booking-501` đã được tạo. Người dùng bấm “Hủy lịch”, ứng dụng gọi:

```http
POST /api/workspaces/W-A/viewing-appointments/booking-501/cancel
Idempotency-Key: cancel-booking-501-1
```

Nếu server xác nhận:

```json
{
  "bookingId": "booking-501",
  "status": "canceled"
}
```

thì đây là **mutation mới có tác dụng nghiệp vụ**, không phải `unsubscribe` của request create trước đó. Nó có thể phát sinh điều kiện riêng như hạn hủy, phí, thông báo cho bên liên quan hoặc lịch sử kiểm toán. Trong một số hệ thống không thể hoàn tác hoàn toàn side effect (ví dụ email đã được gửi), chỉ có thể phát thông báo đính chính hoặc tạo nghiệp vụ bù trừ.

### Chọn từ đúng trong hành vi và mã

| Tên hành động | Đúng nghĩa |
| --- | --- |
| `Search Cleared` | Người dùng không xem kết quả cũ nữa. |
| `Search Request Aborted` (nếu instrument) | Subscription/transport GET bị dừng. |
| `Create Outcome Unknown` | Chưa thể xác định server đã tạo lịch hay chưa. |
| `Cancel Requested` | Client đã đề nghị backend hủy operation/booking. |
| `Cancel Accepted/Pending` | Backend đã nhận đề nghị, có thể chưa hoàn tất. |
| `Cancel Confirmed` | Backend xác nhận trạng thái hủy theo contract. |
| `Booking Canceled` | Resource booking đã được server chuyển sang canceled. |

Không đặt tất cả là `CANCELLED` rồi dùng một flag cho UI, network và domain resource. Tên action tốt là một phần bảo vệ nhất quán.

## 33. Idempotency không đồng nghĩa “exactly once” vô điều kiện

Khi lần đầu POST thất bại về mặt quan sát, ứng dụng có thể xem operation là `unknown`. Một retry có thể:

```text
Attempt 1: POST key=op-101 -> server create booking-501
            response mất trên đường về client.
Attempt 2: POST key=op-101 -> server nhận đúng key/payload
            trả lại booking-501 theo contract.
```

Hoặc nếu backend **không hỗ trợ/đã hết hạn idempotency key**, attempt 2 có thể tạo booking-502 — đây là lý do không bấm gửi lại một cách mù quáng.

### Những điều backend cần thỏa thuận

1. Key có phạm vi user/tenant và operation rõ.
2. Cùng key + cùng payload được nhận diện là **cùng logical operation**.
3. Cùng key + payload khác không được âm thầm áp dụng như operation mới.
4. Xử lý đồng thời hai request trùng key một cách nhất quán.
5. Có retention/cửa sổ retry được công bố.
6. Có API truy vấn outcome theo operation ID nếu response có thể mất.
7. Có lịch sử/audit đủ để xử lý tranh chấp trong phạm vi bảo mật.
8. Không coi key là bí mật hoặc authorization token.

### Idempotency theo business key khác operation key

Operation key `op-101` ngăn **retry của cùng một thao tác tạo** sinh trùng. Business rule “một user không được có hai lịch xem cùng căn hộ và giờ” có thể cần **unique constraint riêng** trên server. Một user vô tình tạo hai operation IDs `op-101` và `op-102` vẫn có thể gây duplicate nếu backend chỉ biết idempotency key mà không biết invariant nghiệp vụ.

**Khuyến nghị kỹ thuật cho workflow này:** triển khai cả **idempotency của command** lẫn **ràng buộc tính hợp lệ ở domain/database**, thay vì hy vọng một button disabled trên client là đủ.

## 34. Optimistic UI: có thể dự đoán, không được trình bày như ACK chắc chắn

Một giao diện có thể hiển thị lịch hẹn tạm ngay khi user click, trước khi server xác nhận. Đây là **optimistic update**. Nó không đồng nghĩa dữ liệu đã commit.

```text
UI: "Đang tạo lịch hẹn (tạm tính)"   ← action Create Requested
UI: "Đã xác nhận booking-501"        ← server Create Confirmed
UI: "Không tạo được: slot unavailable"← server Create Rejected
UI: "Chưa xác minh kết quả"          ← timeout/unknown
```

### Điều không nên làm

```ts
// ANTI-PATTERN: optimistic write rồi coi unsubscribe là rollback thật.
store.dispatch(BookingActions.optimisticConfirmed({ bookingId: 'temp' }));

api.create(request).pipe(
  takeUntilDestroyed(destroyRef),
  finalize(() => {
    store.dispatch(BookingActions.rollbackOptimistic());
  }),
).subscribe();
```

Đây là **pseudocode anti-pattern** (action names không thuộc bộ action ví dụ), nhằm chỉ ra vấn đề: `finalize` chạy cả khi thành công, lỗi hoặc unsubscribe; “rollback optimistic view” không phải rollback server, và một rollback không mang operation ID có thể xóa nhầm update mới hơn.

### Cách thiết kế khi cần optimistic

- Gắn optimistic entry với `operationId` và trạng thái **provisional**.
- Server ACK quyết định confirmed/rejected; thiếu ACK → unknown, không nói canceled.
- Rollback local phải target **đúng optimistic entry**, không reset toàn danh sách.
- Với thao tác có nhiều cập nhật xen kẽ, cần version/operation ordering và policy conflict rõ.
- Reconciliation có thể đổi provisional entry sang resource ID thật mà không tạo bản ghi trùng.

**Đối với đặt lịch xem**, một UX conservative hiển thị “Đang xử lý” đến khi confirmed thường dễ bảo vệ nhất quán hơn việc vẽ một lịch hẹn đã tồn tại khi server chưa ACK.

## 35. `If-Match`/ETag và lost updates: một vấn đề khác với hủy

Giả sử người dùng đang sửa booking-501:

```text
Client đọc booking version 4.
Người dùng khác sửa, server lên version 5.
Client gửi PATCH với dữ liệu của version 4.
```

Nếu client ghi đè vô điều kiện, đây là **lost update**. Một API hỗ trợ optimistic concurrency có thể dùng:

```http
PATCH /api/bookings/booking-501
If-Match: "version-4"
Content-Type: application/json

{"note":"Đến trước 5 phút"}
```

Server thấy version đã là 5, trả `412 Precondition Failed` theo contract và không áp dụng update cũ. Client tải version mới rồi hiển thị conflict cho người dùng.

**Hai contract bổ sung cho nhau:**

- `Idempotency-Key`: các retry của **cùng logical command** có tạo thêm tác dụng phụ không?
- `If-Match`/version: command dựa trên **bản dữ liệu cũ** có được phép ghi đè version mới không?

Cả hai đều cần server thực thi. Và dù có `If-Match`, nếu PATCH đã commit nhưng response mất, kết quả client vẫn có thể **unknown**; cần tra cứu version/operation status để reconcile trước khi retry.

## 36. Offline, reload và kết quả không rõ: reconciliation là một luồng riêng

Trong một ứng dụng có thể mất kết nối, operation `op-101` cần được tìm lại sau reload. Một số lựa chọn:

| Cơ chế | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| User bấm “Kiểm tra trạng thái” | Ít operation, UX cho phép can thiệp | Người dùng có thể rời đi. |
| Poll status endpoint có backoff và deadline | Server có operation status đáng tin | Phải có giới hạn, xử lý offline/429. |
| WebSocket/SSE event xác thực | Backend hỗ trợ push outcome | Cần reconnect, dedupe và fallback. |
| Truy vấn danh sách bookings theo user | Không còn biết operation key sau reload | Phải đối chiếu đúng resource và tránh false match. |
| Server push notification/webhook | Operation tồn tại lâu hơn phiên UI | Cần backend queue/authorization/delivery policy. |

### Một state machine client thực tế

```text
sending
 ├── authoritative 201 ───────────────> confirmed
 ├── definitive 422 ──────────────────> rejected
 ├── timeout / network uncertainty ───> unknown
 └── route leaves ────────────────────> sending (owner còn sống)

unknown
 ├── GET status confirmed ────────────> confirmed
 ├── GET status rejected ─────────────> rejected
 ├── GET status pending ──────────────> unknown
 ├── GET status fails ────────────────> unknown
 └── local component destroyed ───────> unknown (backend không đổi)
```

Nếu session logout, client có thể **xóa trạng thái nhạy cảm khỏi Store của session hiện tại** trong khi backend vẫn lưu operation. Khi user đăng nhập lại, quyền và trạng thái operation phải được backend xác định lại. **Không xem việc xóa local state như bằng chứng “đã hủy booking”.**

### Tránh polling vô hạn

Một luồng reconciliation cần policy rõ: retry/backoff, giới hạn attempts/deadline, unsubscribe theo session, không kết thúc UI với một lời xác nhận sai nếu server mãi không rõ. Nếu hết thời gian mà operation còn unknown, hiển thị đường hỗ trợ/hướng xử lý tiếp, **không tự đánh dấu rejected**.

## 37. Marble tests: `switchMap` bỏ GET cũ, `mergeMap` không tự hủy POST

`TestScheduler` không mô phỏng database. Nhưng nó chứng minh **hành vi của RxJS subscription** một cách xác định.

```ts
// cancellation-operators.marble.spec.ts
import { mergeMap, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const makeScheduler = () =>
  new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

it('GET latest wins: r1 unsubscribe khi r2 đến', () => {
  makeScheduler().run(({
    hot, cold, expectObservable, expectSubscriptions,
  }) => {
    const queries$ = hot('-a------b----------|');
    const r1$ = cold('----------x|');
    const r2$ = cold('--y|');

    const results$ = queries$.pipe(
      switchMap(id => id === 'a' ? r1$ : r2$),
    );

    expectObservable(results$).toBe('----------y--------|');
    expectSubscriptions(r1$.subscriptions).toBe('-^------!');
    expectSubscriptions(r2$.subscriptions).toBe('--------^--!');
  });
});

it('hai operation độc lập: mergeMap không hủy inner trước', () => {
  makeScheduler().run(({
    hot, cold, expectObservable, expectSubscriptions,
  }) => {
    const commands$ = hot('-a------b----------|');
    const op1$ = cold('----------x|');
    const op2$ = cold('--y|');

    const outcomes$ = commands$.pipe(
      mergeMap(id => id === 'a' ? op1$ : op2$),
    );

    // B trả kết quả trước nhưng A vẫn còn sống và trả sau.
    expectObservable(outcomes$).toBe('----------yx-------|');
    expectSubscriptions(op1$.subscriptions).toBe('-^----------!');
    expectSubscriptions(op2$.subscriptions).toBe('--------^--!');
  });
});
```

**Ý nghĩa:** hai emissions trong test thứ hai vẫn tới downstream, nhưng nó **không** nói rằng backend đã/không đã commit. Đồng thời không có nghĩa luôn dùng `mergeMap` cho mọi POST: với một mutation phải tuần tự, `concatMap` có thể đúng; với thao tác chỉ nhận một lần khi bận, `exhaustMap` có thể đúng nếu **reducer và UI cùng tuân policy bỏ intent**. Việc chọn flattening operator phải bám hợp đồng nghiệp vụ, không chỉ dựa vào tên HTTP method.

### Vì sao kiểm tra cả `expectSubscriptions`?

Chỉ nhìn output có thể chưa đủ: một operator hoặc một filter downstream có thể **không hiển thị kết quả** trong khi inner source vẫn được subscribe và tiêu tốn tài nguyên. Subscription marbles kiểm tra **mốc bắt đầu/kết thúc observer**, còn backend telemetry mới kiểm tra được công việc thật của server.

## 38. Test logout trong khi POST vẫn ở backend

Một session mới không được nhìn thấy operation nhạy cảm của session cũ. Tuy nhiên, POST đã tới server trước logout có thể vẫn commit.

```ts
// Thêm trong describe từ phần 25.
it('logout/switch scope bỏ local result cũ, không suy rollback', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);
  const state = store.selectSignal(bookingFeature.selectBookingState);

  store.dispatch(SessionActions.contextChanged({
    context: CONTEXT_A,
  }));
  store.dispatch(BookingPageActions.createRequested({
    workspaceId: 'W-A', generation: 7,
    operationId: 'op-101',
    listingId: 'H-101',
    slot: APPOINTMENT_SLOT,
  }));
  const pending = http.expectOne(req => req.method === 'POST');
  expect(state().operations['op-101'].status).toBe('sending');

  // Session owner chuyển sang tài khoản/scope khác.
  store.dispatch(SessionActions.contextChanged({
    context: { workspaceId: 'W-B', generation: 8 },
  }));
  expect(state().operations).toEqual({});
  expect(state().activeCreateId).toBeNull();
  expect(state().context?.workspaceId).toBe('W-B');

  // Trong code demo root Effect không unsubscribe POST theo logout.
  // Đây là policy ví dụ; backend authorization vẫn bắt buộc.
  expect(pending.cancelled).toBeFalse();
  pending.flush(
    { bookingId: 'booking-501' },
    { status: 201, statusText: 'Created' },
  );

  // ACK cũ không làm lộ thông tin W-A trong W-B.
  expect(state().operations).toEqual({});
  http.verify();
});
```

**Đọc đúng:** test cho thấy root Effect có thể nhận result sau khi context đổi, nhưng reducer không commit nó sang scope mới. Tuy nhiên, **server có thể đã tạo booking-501 cho W-A**. Khi người dùng trở lại W-A, cần dùng operation lookup có quyền để biết trạng thái, không giả định W-A không có booking vì Store đã bị reset.

### Có thể chủ động abort POST lúc logout không?

Có, nếu chính sách bảo mật yêu cầu ngừng gửi/nhận network sau khi session bị invalidate. Nhưng lúc đó **outcome server có thể vẫn unknown**. Phải xác định cách lưu/tra cứu operation và scope xác thực về sau; abort transport **không biến thành “server canceled”**. Đây là lựa chọn riêng giữa bảo mật session, quyền tài nguyên và reconciliation.

**Một bẫy RxJS khác:** gọi `unsubscribe()` không buộc `catchError` của inner POST phát ra `Outcome Unknown`. Unsubscribe thường **không tạo error notification**; chuỗi bị dừng và `finalize` có thể chạy. Nếu chính sách chủ động abort mutation, **operation owner** phải ghi nhận bằng chứng “attempt đã bị abort trước khi có ACK” ở scope thích hợp, hoặc lưu thông tin tối thiểu để reconcile sau khi đăng nhập lại. Không tạo outcome giả trong Store của tài khoản mới; trạng thái server vẫn phải được xác minh.

## 39. Một test backend integration cần hỏi những gì?

`HttpTestingController` chỉ mô phỏng HTTP ở phía client; không thể chứng minh transaction server đã commit hoặc đã rollback khi socket đóng. Với API thật hoặc môi trường staging được kiểm soát, nên kiểm thử các kịch bản sau:

| Kịch bản server | Bằng chứng cần thu | Expected contract |
| --- | --- | --- |
| Hai POST cùng idempotency key/payload đồng thời | Hai response + resource count | Tối đa một logical booking theo contract |
| POST commit nhưng response bị cắt | Operation status endpoint sau đó | Confirmed với cùng booking ID |
| POST timeout trước khi có ACK | Status lookup/retry cùng key | Không tạo operation mới vô ý |
| Retry cùng key nhưng payload khác | Response/operation record | Từ chối theo idempotency contract |
| Cancel đến khi operation chưa commit | Server state machine/audit | Canceled **chỉ nếu** cancel thắng race |
| Cancel đến sau khi đã commit | Server state/response | Already committed; có thể chuyển sang cancel booking operation |
| GET status vừa có eventual-consistency lag | Đọc lại sau thời gian nhất quán | Không diễn giải 404 sớm là rejected |
| Đổi tài khoản truy cập operation cũ | Auth server | Không cho đọc/hủy operation ngoài quyền |
| PATCH `If-Match` version cũ | Server state/version | Từ chối conflict, không ghi đè silently |

Để chứng minh server effect “không có hai bookings”, cần kiểm **database/resource count hoặc operation ledger** theo quyền, không chỉ đếm HTTP responses. Với các side effect như email/queue job, cần thêm kiểm tra hệ thống đích hoặc event audit được phép.

**Không dùng production user data để ép tái hiện race** nếu chưa có quy trình kiểm thử/được phép rõ. Những tình huống tạo booking thật có thể ảnh hưởng khách hàng; hãy dùng staging và operation IDs/test accounts riêng.

## 40. Observability: đo đúng điều chắc chắn biết, không đoán

Một trace đủ hữu ích cần có **ID và ba loại thời điểm**:

```text
client.intent        op-101 / W-A / listing H-101 / slot ...
client.http_start    op-101 / attempt 1
client.http_end      op-101 / 504 unknown
client.reconcile     op-101 / GET status
server.op_state      op-101 / confirmed / booking-501
client.commit        op-101 / confirmed (sau GET)
```

Trong trace, `http_end` chỉ nói **request attempt kết thúc tại client**, không phải server operation đã kết thúc. Đừng đặt tên metric kiểu `canceledBookings` chỉ vì HTTP canceled; tách:

| Metric | Định nghĩa đúng |
| --- | --- |
| `search_stale_results_ignored` | Số outcome tìm kiếm bị reducer từ chối vì ID/context khác active. |
| `http_client_aborts` | Số subscription/transport bị abort phía client, nếu có instrumentation hợp lệ. |
| `create_operations_requested` | Số logical commands create có ID mới được chấp nhận. |
| `create_attempts_sent` | Số HTTP attempts (có thể nhiều hơn logical commands khi retry). |
| `create_outcomes_unknown` | Số operation chưa được xác minh sau attempt. |
| `create_confirmed_by_server` | Số operation có chứng cứ server authoritative. |
| `server_cancels_confirmed` | Số operation có ACK hủy thật từ server. |
| `compensations_confirmed` | Số thao tác bù trừ đã được server xác nhận. |

**Bảo mật:** không log credential, token, raw profile cá nhân, nội dung booking nhạy cảm hoặc toàn bộ HTTP body vào NgRx action history chỉ để debug. Correlation IDs cũng cần scope, retention và quyền truy cập phù hợp; idempotency key không phải secret nhưng vẫn có thể liên kết thao tác của người dùng.

### Mối quan hệ với DevTools

NgRx Store DevTools có thể hiện `Create Requested` và `Outcome Unknown`. Nó **không mặc nhiên biết** server đã tạo booking-501 sau khi response 504 bị mất. Network panel có thể cho biết request canceled ở browser, nhưng cũng không chứng minh backend rollback. Cần **server status/audit được ủy quyền** để hoàn thiện bức tranh.

## 41. Hai mươi bốn anti-pattern khi “hủy” reactive work

### Lỗi 1: Đồng nhất `unsubscribe()` với rollback transaction

Unsubscribe kết thúc quan sát/teardown subscription. Nếu server đã commit, unsubscribe không tự tạo SQL rollback hoặc sự kiện bù trừ.

### Lỗi 2: Dùng `switchMap` cho mọi POST vì chỉ muốn “latest wins”

Inner POST trước có thể đã tới server. `switchMap` bỏ response không đảm bảo side effect không xảy ra. Chọn theo contract mutation, không theo ưu tiên UI.

### Lỗi 3: Đặt `takeUntilDestroyed(component)` lên mutation quan trọng rồi coi destroy là hủy

Component và operation có lifecycle khác nhau. Dùng owner phù hợp hoặc cơ chế server reconciliation sau khi view biến mất.

### Lỗi 4: `finalize` tự dispatch `Create Canceled/Rejected`

`finalize` chạy cả khi complete, error, unsubscribe; không có thông tin dứt khoát về server outcome.

### Lỗi 5: Mọi HTTP error đều có nghĩa server chưa thực hiện

504/0/500 có thể xảy ra sau khi commit hoặc khi response bị mất. Model `unknown`, sau đó đọc trạng thái operation.

### Lỗi 6: Retry POST bằng ID mới sau timeout

Server có thể tạo booking trước rồi nhận một logical operation khác. Dùng API status, và retry **cùng key/payload** khi server có idempotency contract.

### Lỗi 7: Tin header `Idempotency-Key` tự bảo vệ mọi hệ thống

Backend phải thực sự thực thi key scope, payload matching, retention và concurrency; client thêm header không đủ.

### Lỗi 8: Cùng idempotency key nhưng đổi listing/slot trong retry

Điều đó không còn là retry của cùng command. Backend phải từ chối key reuse với payload khác; command mới có key mới theo quyền/nghiệp vụ.

### Lỗi 9: Reconcile trả 404 thì kết luận operation chắc chắn không có

Trong hệ eventually consistent, read model có thể chưa cập nhật. Phải có contract xác nhận “not found” cuối cùng, không suy từ status đơn lẻ.

### Lỗi 10: `202 Accepted` của cancel nghĩa hủy đã hoàn tất

202 có thể chỉ xác nhận tiếp nhận công việc. Cần trạng thái `canceled` authoritative hoặc cơ chế báo kết quả.

### Lỗi 11: Cancel race với commit nhưng client tự chọn bên thắng

Client không sở hữu transaction lock/queue state. Server phải quyết định atomically, phản hồi already committed nếu cần.

### Lỗi 12: “Hủy lịch đã đặt” chỉ gọi unsubscribe create request

Booking đã tồn tại cần một **operation cancel booking** độc lập, có quyền và điều kiện nghiệp vụ riêng.

### Lỗi 13: Dùng cùng status `loading/canceled` cho GET UI và POST domain

Search request active và mutation operation có ownership khác nhau. Tách state models và state transitions theo contract.

### Lỗi 14: Lưu response GET r1 muộn vào kết quả r2

Reducer/Signal owner phải guard theo request ID, workspace và query. `switchMap` là một lớp hỗ trợ, không thay thế commit guard.

### Lỗi 15: Dùng `exhaustMap` bỏ POST mới nhưng reducer vẫn đánh dấu nó đang gửi

UI bị kẹt `sending` vì request chưa từng được subscribe. Policy accept/drop phải nhất quán giữa reducer, Effect và nút submit.

### Lỗi 16: Dùng `mergeMap` POST nhưng không có operation correlation

Response có thể đảo thứ tự; outcome r1/r2 phải cập nhật đúng operation ID, không ghi vào một biến `lastBookingId` chung.

### Lỗi 17: Chỉ disable button nhưng không bảo vệ duplicate ở server

Tab khác, reload, retry và client khác vẫn có thể phát POST. Cần idempotency/business constraints phía server.

### Lỗi 18: Optimistic rollback xóa toàn state sau timeout

Một operation có thể đã commit và trong lúc chờ có update khác. Rollback UI phải target đúng optimistic entry/version; unknown cần reconcile.

### Lỗi 19: Đổi user nhưng giữ operation details của account cũ trong root Store

Root Store là lifecycle lâu dài, không phải quyền hiển thị xuyên user. Reset/invalidate và kiểm tra backend auth khi session đổi.

### Lỗi 20: Ngắt root Effect khi rời một route dù nó sở hữu operation dài hạn

Mất kênh nhận ACK, client không biết outcome. Nếu thiết kế cố ý ngắt, bắt buộc có đường reconnect/reconcile; không gọi operation “đã hủy”.

### Lỗi 21: Dùng `AbortController.abort()` rồi nói backend chắc chắn không thấy POST

Abort signal can thiệp request/response ở client; server có thể đã nhận hoặc đưa operation vào queue. Xác nhận qua server status.

### Lỗi 22: Dùng request ID làm token quyền truy cập

ID để correlation/idempotency; quyền tạo, đọc status hoặc cancel operation phải được server xác thực độc lập.

### Lỗi 23: Cho rằng ETag/`If-Match` thay thế idempotency

Version check bảo vệ lost updates; idempotency bảo vệ retry của cùng command. Nhiều hệ thống cần cả hai.

### Lỗi 24: Test chỉ thấy `request.cancelled===true` rồi khẳng định không có side effect

`HttpTestingController` mô phỏng transport client, **không tạo database side effect thật**. Thêm backend integration test/operation ledger ở môi trường được kiểm soát.

## 42. Bài tập thực hành: chọn đúng loại “hủy” trong 12 tình huống

**Dữ kiện chung:** mỗi tình huống **độc lập**; không cộng dồn booking/request IDs hoặc state giữa các ca. Workspace ví dụ W-A/generation 7, căn hộ H-101, slot `2027-01-15T09:00:00+07:00`, operation ID `op-101` và booking ID dự kiến `booking-501`. Chỉ dùng dữ kiện được nêu cho ca đó; một kết quả “unknown” **không tự biến thành** success/rejected nếu ca không cung cấp chứng cứ server.

### Ca A — Hai GET, người dùng chỉ xem kết quả mới

```text
T1 Submitted(r1,"studio")        -> GET r1 pending
T2 Submitted(r2,"2 phòng ngủ")   -> GET r2
T3 Succeeded(r2,[H-202])        -> ready [H-202]
T4 Succeeded(r1,[H-101]) từ cache cũ
```

**Yêu cầu:** vẽ timeline subscriptions với `switchMap` và assert reducer bỏ r1 tại T4. Chỉ rõ **không thể kết luận** server GET r1 chưa chạy.

### Ca B — POST đã gửi, người dùng đóng modal

`POST create(op-101)` đang pending. Component modal destroy, không có ACK nào từ server.

**Yêu cầu:** phân biệt đóng modal và cancel operation. Nếu operation thuộc root owner, trạng thái vẫn `sending`. Nếu transport bị abort, chọn `unknown` khi không có bằng chứng “chưa gửi”; nêu cách tra cứu lại operation.

### Ca C — 504 nhưng lịch hẹn đã được tạo

Attempt 1 của `op-101` trả 504. Một GET `/operations/op-101` sau đó trả `confirmed,booking-501`.

**Yêu cầu:** mô tả `sending → unknown → confirmed`, không tạo op-102; đề xuất unit/HTTP test tương ứng.

### Ca D — Server trả từ chối dứt khoát

API contract bảo đảm HTTP 422 với `code=SLOT_UNAVAILABLE` không tạo booking.

**Yêu cầu:** reducer chuyển `sending → rejected`, clear `activeCreateId`. Phân biệt với 409 không được mô tả rõ.

### Ca E — Cancel request nhận 202

Client gọi cancel operation op-101. Server trả HTTP 202, chưa cung cấp outcome cuối.

**Yêu cầu:** UI hiển thị “đang xử lý yêu cầu hủy”, tiếp tục polling/subscribe trạng thái; **chưa** hiển thị canceled.

### Ca F — Cancel đến sau commit

Server đã tạo booking-501. Cancel operation op-101 trả `already_committed`.

**Yêu cầu:** không sửa state thành “chưa từng đặt”. Nếu người dùng muốn hủy lịch, phát một booking-cancel operation mới; nêu lý do đây là **bù trừ**.

### Ca G — Hai POST retry cùng logical command

Attempt 1 `POST key=op-101` tạo booking-501 nhưng response mất. Attempt 2 dùng **cùng key và payload**; backend có contract idempotency.

**Yêu cầu:** expected tối đa một logical booking, response có thể trả lại booking-501; nêu server phải thực thi điều gì và vì sao header riêng lẻ không đủ.

### Ca H — Một nút “Đặt lại” tạo key mới khi chưa rõ

Sau 504 của op-101, UI tạo op-102 cho cùng H-101/slot.

**Yêu cầu:** reducer của demo từ chối duplicate intent khi op-101 vẫn `unknown`. Đề xuất UX “Kiểm tra trạng thái” và backend unique constraint nếu nghiệp vụ không cho trùng.

### Ca I — Logout giữa POST

W-A/7 gửi op-101. User logout rồi login W-B/8; response cũ `Create Confirmed(op-101,booking-501,W-A/7)` đến.

**Yêu cầu:** không hiển thị W-A booking trong W-B state. Đồng thời không suy rằng backend W-A chưa tạo lịch. Đề xuất cơ chế tra cứu an toàn khi user quay lại W-A.

### Ca J — Optimistic UI và `finalize`

UI hiển thị lịch tạm và dùng `finalize(() => rollback())`.

**Yêu cầu:** liệt kê complete/error/unsubscribe đều chạy finalize; chuyển rollback sang outcome được xác minh theo đúng operation ID. Với timeout chưa rõ, hiển thị provisional/unknown, không khẳng định rejected.

### Ca K — Lost update lúc sửa lịch

Client tải booking version 4, server đã lên version 5. Client gửi PATCH `If-Match:"version-4"`.

**Yêu cầu:** server trả 412 theo contract, không ghi đè v5; giải thích vì sao ETag không thay idempotency key của retry một operation create.

### Ca L — “Canceled” trên Network panel

Chrome DevTools hiển thị POST canceled. Sau đó operation status endpoint authoritative trả `confirmed,booking-501`.

**Yêu cầu:** ghi chính xác hai mệnh đề: **client transport canceled** và **server operation confirmed** có thể đồng thời đúng. Chỉ ra test nào kiểm chứng mỗi mệnh đề.

### Đáp án tự đối chiếu

| Ca | Điều cần khẳng định |
| --- | --- |
| A | GET r1 unsubscribe và stale result no-op; server execution chưa được chứng minh. |
| B | Modal close không phải cancel; thiếu ACK thì không được nói đã hủy server. |
| C | 504 unknown, GET operation status xác nhận booking-501. |
| D | 422/SLOT_UNAVAILABLE là rejected **theo contract được nêu**. |
| E | 202 là yêu cầu cancel đã được nhận, chưa phải canceled. |
| F | Already committed; cancel booking sau đó là operation bù trừ riêng. |
| G | Same key+payload có thể trả cùng booking theo server idempotency contract. |
| H | Không dùng key mới cho cùng lịch chưa rõ; cần check/constraint. |
| I | Session boundary chặn cross-scope UI; backend side effect có thể tồn tại. |
| J | Finalize không phải event rejected; optimistic state cần ID và outcome. |
| K | ETag bảo vệ version; idempotency xử lý retry/duplicate command. |
| L | Transport canceled và server confirmed không mâu thuẫn. |

### Bài tập mở rộng

Thiết kế một **test plan gồm ba tầng** cho một mutation thực tế khác (upload file, gửi thư mời, thanh toán hoặc cập nhật tài liệu):

1. **RxJS:** inner được subscribe/unsubscribe ở thời điểm nào?
2. **NgRx/Signals:** UI hiển thị trạng thái gì khi response không tới, khi đổi scope, khi nhận kết quả cũ?
3. **Server:** làm sao xác minh đã commit, từ chối, hủy thật hoặc bù trừ? Idempotency/version contract ở đâu?

Đừng gọi tầng 1 “đã kiểm thử rollback” nếu chưa có tầng 3. Với thanh toán hoặc thao tác gây hậu quả thật, chỉ thực hành trên **môi trường test** được cấp phép.

## 43. Checklist thiết kế và review một luồng có hủy request

### A. Đặt tên đúng semantics

1. **Ý nghĩa nút Hủy được nêu rõ**: đóng UI, abort transport, server cancel, hay bù trừ?
2. **Không gộp `canceled` ở UI với operation canceled trên server.**
3. **Mỗi HTTP request có owner xác định**: component, feature, session hay root operation.
4. **Request result stale có guard** nếu chỉ kết quả mới nhất được phép hiển thị.
5. **Hủy transport không được coi là rollback** khi không có xác nhận server.
6. **“Không nhận response” không phải bằng chứng rejection**; có thể là outcome unknown.
7. **`finalize` chỉ dọn resource/quan sát kết thúc subscription**, không dispatch business outcome giả.

### B. GET và luồng đọc

8. **Đã chọn policy latest-wins** hay cần lưu nhiều kết quả song song?
9. **`switchMap` áp dụng ở stream intent được chấp nhận**, không ở action duplicate gây hủy GET hợp lệ.
10. **Context/query/requestId đi theo request** và được kiểm tra khi commit.
11. **Stale success và stale failure đều no-op**.
12. **Clear/context leave hủy GET pending khi contract yêu cầu**, kể cả khi không có query mới.
13. **Route/component destruction có tín hiệu cleanup phù hợp** nếu owner GET sống lâu hơn view.
14. **Dedupe replay cùng request ID** nếu action source có thể phát lại.
15. **Test `HttpTestingController.cancelled`**, không suy server chắc chắn ngừng.

### C. Mutation và kết quả chưa rõ

16. **Operation ID tách khỏi request attempt ID** và có scope uniqueness rõ.
17. **Lệnh create có idempotency key** chỉ khi server thực thi contract.
18. **Key reuse cùng payload được kiểm soát**, khác payload bị xử lý rõ.
19. **Retain/expiry của key và cách retry sau reload** được đặc tả.
20. **Root/feature owner của mutation sống đủ lâu** hoặc có đường khôi phục trạng thái trên server.
21. **HTTP network/timeout/5xx mơ hồ → unknown**, không tự gán rejected.
22. **Chỉ definitive server response mới chuyển rejected** theo mã lỗi/hợp đồng cụ thể.
23. **Confirmed cần ACK có resource identity đáng tin**; body bất thường không được xem thành công.
24. **Reconcile GET có xác thực quyền** và giải thích eventual consistency/404.
25. **Pending/unknown không tự cấp phép retry bằng key mới** cho cùng logical operation.
26. **Nếu server cho cancel trước commit**, cần state machine/ACK và xử lý race atomically.
27. **`202 Accepted` của cancel không đồng nghĩa cancel finished**.
28. **Operation đã commit cần bù trừ khi nghiệp vụ cho phép**, không gọi unsubscribe của lệnh cũ.
29. **Business unique constraints** được xử lý riêng bên cạnh idempotency key.
30. **Version/ETag xử lý lost update** khi chỉnh sửa resource đã tồn tại.

### D. Angular, NgRx và bảo mật

31. **Component chỉ đọc/dispatch**, không tự ghi `confirmed` vì button click.
32. **Dọn subscriptions UI đúng lifecycle**, nhưng không tự destroy owner mutation dài hạn.
33. **Cùng workspace nhưng khác generation** được coi là session/scope khác khi policy yêu cầu.
34. **Logout reset dữ liệu nhạy cảm trong Store**; stale result không được hồi sinh vào session mới.
35. **Operation status endpoint và cancel endpoint có backend authorization**, không dựa trên ID khó đoán.
36. **Telemetry phân biệt action, HTTP attempt, server commit và cancel ACK**.
37. **Không log secrets, PII hoặc full booking payload trong DevTools** khi không có lý do/chính sách cho phép.

### E. Kiểm thử

38. **Reducer unit tests** xác minh stale/no-op và các status transitions.
39. **Marble tests** xác minh subscribe/unsubscribe cho operator đã chọn.
40. **HTTP integration tests** xác minh URL, header, cancellation và error classification.
41. **DOM/lifecycle test** chứng minh destroy view không tự xóa operation root.
42. **Test unknown → reconcile → confirmed/rejected** theo response backend giả.
43. **Test duplicate retry/key mới** cho cùng listing/slot chưa xác minh.
44. **Test session boundary** khi outcome cũ đến sau logout/switch context.
45. **Backend integration test** cho commit-before-response-loss, cancel-vs-commit race và idempotency concurrency.
46. **Không dùng sleep ngẫu nhiên** để “hy vọng” timeout/race xuất hiện; dùng fake time và điều khiển responses.
47. **Không khẳng định server semantics từ client mocks**; nêu rõ bằng chứng còn thiếu.

Với một luồng GET thuần, nhiều mục mutation là `N/A`. Với một luồng POST tạo tài nguyên, các mục idempotency/unknown/reconciliation không nên bị bỏ chỉ vì UI đã disable nút sau click.

## 44. Tổng kết: hủy quan tâm khác hủy hậu quả

**Một luồng reactive có ít nhất hai câu hỏi độc lập:**

1. **“Client còn muốn quan sát hoặc hiển thị kết quả này không?”** — Angular Signals, RxJS subscriptions, `switchMap` và NgRx reducer guards có thể quyết định.
2. **“Tác dụng phụ server đã xảy ra hay đã được hủy thật chưa?”** — chỉ backend operation state, ACK và transaction/compensation contract mới xác định.

Những nguyên tắc áp dụng trực tiếp:

- Với **GET tìm kiếm**, dùng `switchMap` để bỏ inner cũ khi request mới được chấp nhận; reducer guard giúp ngăn source khác ghi stale state.
- Với **POST tạo lịch**, đừng coi `unsubscribe`/`AbortController.abort` hoặc rời component là hủy lịch. Nếu chưa có ACK, model trạng thái **unknown** và xác minh theo operation ID.
- Đừng dùng `finalize` để suy ra success/failure/canceled: callback này chỉ biết một subscription kết thúc.
- **Idempotency** giúp retry một logical mutation không tạo trùng theo hợp đồng server; **version/ETag** bảo vệ lost updates; hai việc khác nhau.
- Hủy **operation trước commit** đòi hỏi API cancel và state machine nhất quán; hủy **resource sau commit** thường là mutation bù trừ riêng.
- **Root mutation owner** có thể theo dõi POST sau khi route component biến mất, nhưng phải giữ ranh giới session/quyền và có phương án đối chiếu sau reload.
- **Client tests** chứng minh subscriptions/state/UI; **server tests/audit** mới chứng minh commit, cancel ACK và rollback có thật.

### Tài liệu tham khảo để đối chiếu phiên bản

- [Angular — HttpClient và sử dụng HTTP](https://angular.dev/guide/http).
- [Angular — Kiểm thử HTTP với HttpTestingController](https://angular.dev/guide/http/testing).
- [Angular — Signals](https://angular.dev/guide/signals).
- [Angular — RxJS interop và takeUntilDestroyed](https://angular.dev/ecosystem/rxjs-interop).
- [NgRx Store — Actions, Reducers, Selectors](https://ngrx.io/guide/store).
- [NgRx Effects — side effects và lifecycle](https://ngrx.io/guide/effects).
- [NgRx Store Testing](https://ngrx.io/guide/store/testing).
- [NgRx Operators — concatLatestFrom](https://ngrx.io/api/operators/concatLatestFrom).
- [RxJS — Observable subscriptions](https://rxjs.dev/guide/observable).
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap).
- [RxJS — finalize](https://rxjs.dev/api/operators/finalize).
- [RxJS — TestScheduler / marble testing](https://rxjs.dev/guide/testing/marble-testing).
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController).
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
- [HTTP Conditional Requests — RFC 9110, If-Match](https://www.rfc-editor.org/rfc/rfc9110#section-13.1.1).

Các đường dẫn để người học **đối chiếu API và phiên bản Angular/NgRx/RxJS đang dùng**; code ví dụ dựa trên **hợp đồng backend giả định ở phần 7**, chưa phải một service booking có sẵn. Khi đưa vào project thực, cần kiểm tra authorization, error schema, idempotency retention, server cancel semantics, và chạy test/build thích hợp.

**Nguyên tắc cuối:** đừng hỏi duy nhất **“Observable đã bị hủy chưa?”**. Hãy hỏi thêm: **“UI đã ngừng quan tâm kết quả nào, transport đã dừng tới đâu, operation server đang ở trạng thái nào, và bằng chứng nào đủ để thông báo đã hủy thật?”**. Khi bốn câu hỏi có câu trả lời tách bạch, ứng dụng Angular có thể hủy những luồng đọc không còn cần thiết **mà không đánh mất sự thật về các tác dụng phụ đã gửi**.
