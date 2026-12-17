# Quản lý request, success, failure và cancel theo nghiệp vụ

Trong một ứng dụng Angular quản lý danh mục, người dùng nhập từ khóa, bấm tìm, chuyển tenant, hủy lượt tải hoặc thử lại sau lỗi mạng. Những sự kiện này liên quan cùng một API nhưng **không mang cùng một ý nghĩa**. Một thao tác yêu cầu tìm kiếm chưa phải là kết quả thành công; một HTTP GET thất bại không có nghĩa danh sách thực sự rỗng; việc bỏ đăng ký request cũ không nhất thiết là người dùng chủ động hủy; và việc ngừng chờ một POST không chứng minh backend đã hoàn tác thao tác ghi.

Khi kết hợp **NgRx actions, reducers và Effects**, chúng ta có thể biến các tình huống đó thành **những chuyển trạng thái có hợp đồng rõ**: `requested` → `succeeded` hoặc `failed`, đồng thời có nhánh `cancelRequested` cho nghiệp vụ cho phép hủy. Mỗi lượt được gắn `requestId` và phạm vi dữ liệu để response cũ không được ghi đè trạng thái hiện hành.

Bài học thuộc chương **Action và reducer** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun hướng tới việc tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp của bài là **“Quản lý request, success, failure và cancel theo nghiệp vụ”**.

**Sau bài học, bạn có thể:**

- Diễn đạt request/success/failure/cancel dưới dạng action mang nghĩa nghiệp vụ, không lẫn ý định và kết quả.
- Thiết kế reducer như một state machine thuần, bất biến, có `requestId`/`scope` và quy tắc bỏ qua kết quả cũ.
- Viết Effect với `HttpClient`, `switchMap`, `catchError` và `takeUntil` để ngừng theo dõi GET không còn phù hợp.
- Phân biệt hủy do người dùng, hủy ngầm do một yêu cầu mới, hủy theo vòng đời và **không thể rollback server chỉ bằng unsubscribe**.
- Chọn `switchMap`, `exhaustMap`, `concatMap` hoặc `mergeMap` dựa trên ngữ nghĩa từng nghiệp vụ.
- Kết nối state với Angular `selectSignal` hoặc `AsyncPipe` mà không biến component thành nơi quản lý HTTP tùy tiện.
- Kiểm thử cả **chuyển trạng thái hợp lệ** và **chuyển trạng thái phải bị từ chối** khi response đến muộn.
- Xử lý retry, lỗi xác thực, đổi tenant/session và thao tác ghi có thể đã được server xử lý.

## 1. Ngữ nghĩa trước, tên action sau

Một câu chuyện người dùng có thể phát sinh nhiều sự kiện khác nhau:

~~~text
Người dùng bấm "Tìm"
    |
    +--> Search Requested (ý định bắt đầu)
              |
              +--> GET đang chờ
              |     |
              |     +--> Search Succeeded (server xác nhận kết quả)
              |     +--> Search Failed    (lượt tải không thành công)
              |
              +--> Search Cancel Requested (người dùng chủ động dừng)
              |
              +--> Search Requested mới
                    (lượt cũ bị thay thế ngầm, nếu policy latest-only)
~~~

Đặt tên `searchRequested`, `searchSucceeded`, `searchFailed` và `searchCancelRequested` làm rõ **ai biết được điều gì và tại thời điểm nào**.

| Action/sự kiện | Ai thường phát? | Điều đã được biết chắc | Điều **chưa** được phép khẳng định |
|---|---|---|---|
| `Search Requested` | Component, facade hoặc nghiệp vụ | Có yêu cầu đọc dữ liệu với tham số mới | Dữ liệu đã tải thành công |
| `Search Succeeded` | Effect sau khi nhận và chấp nhận response | API trả kết quả hợp lệ cho một lượt | Response còn thuộc phạm vi hiện hành, nếu chưa kiểm tra identity |
| `Search Failed` | Effect khi GET lỗi/response invalid | Lượt tải bị lỗi có phân loại | Server có kết quả rỗng; user không có quyền trong mọi trường hợp |
| `Search Cancel Requested` | Nút hủy, đổi route, auth coordinator theo hợp đồng | Client không còn muốn chờ lượt đó | Server chắc chắn ngừng xử lý hoặc một transaction đã rollback |
| Yêu cầu mới thay yêu cầu cũ | Thay đổi query/filter/route | Có request identity mới được chọn làm hiện hành | Người dùng đã bấm nút “Hủy” |
| Logout hoặc đổi tenant | Auth/session layer được xác minh | Phạm vi phiên cũ hết hiệu lực tại client | Backend đã xóa mọi dữ liệu phiên cũ trên các hệ thống khác |

**Điểm phân biệt:** `searchCancelRequested` có thể là một **action mang ý định hủy** và đồng thời cập nhật reducer sang trạng thái hủy; không bắt buộc phải có thêm `searchCancelled`. Nếu nghiệp vụ cần xác nhận từ server rằng job đã hủy thật, phải có một **sự kiện xác nhận riêng** (chẳng hạn `CancelSucceeded`) chứ không gọi yêu cầu hủy là xác nhận.

### Sự kiện kỹ thuật và sự kiện miền nghiệp vụ

Có khi người dùng bấm “Đóng popup” và component bị hủy; RxJS unsubscribe một GET. Điều đó có thể **chỉ là cleanup kỹ thuật** chứ không cần một action `Search Cancel Requested` toàn ứng dụng. Ngược lại, nút “Dừng chạy báo cáo” là **một ý định nghiệp vụ** và có thể cần action, log, gọi API hủy job và thông báo kết quả. Đừng phát action Cancel cho mọi `unsubscribe` nếu sản phẩm không coi chúng là một sự kiện nghiệp vụ.

## 2. Mô hình vòng đời: idle, loading, success, failure, cancelled

Một state chỉ có `items: []` và `isLoading: boolean` không đủ để diễn đạt mọi tình huống: mảng rỗng có thể là chưa tải, đang tải, kết quả thực sự rỗng hoặc dữ liệu đã xóa sau khi hủy. Mô hình rõ hơn dùng một trạng thái có ý nghĩa:

~~~typescript
type SearchStatus =
  | 'idle'
  | 'loading'
  | 'success'
  | 'failure'
  | 'cancelled';

interface SearchFailure {
  readonly code:
    | 'network'
    | 'unauthorized'
    | 'forbidden'
    | 'rateLimited'
    | 'server'
    | 'badResponse'
    | 'unknown';
  readonly message: string;
  readonly retryable: boolean;
}
~~~

| Status | Ý nghĩa | `activeRequestId` | Nội dung giao diện |
|---|---|---|---|
| `idle` | Chưa có yêu cầu hoặc đã reset phiên | `null` | “Nhập từ khóa để bắt đầu” |
| `loading` | Có một yêu cầu hiện hành đang được theo dõi | ID duy nhất, khác null | Spinner và mô tả truy vấn |
| `success` | Lượt hiện hành trả dữ liệu thành công | `null` | Danh sách hoặc thông báo rỗng |
| `failure` | Lượt hiện hành thất bại | `null` | Lỗi phù hợp và thao tác thử lại |
| `cancelled` | Có lệnh hủy phù hợp với lượt đang chờ và UI ghi nhận đã ngừng chờ | `null` | “Đã dừng theo dõi lượt tìm kiếm” |

**`cancelled` trong ví dụ này chỉ mô tả quyết định của client đối với GET**, không khẳng định máy chủ chưa đọc request. Đối với job dài hạn trên server, status có thể cần nhiều bước hơn: `cancellationRequested`, `cancelling`, `cancelledConfirmed`, `cancelFailed`.

### Sơ đồ state machine

~~~mermaid
stateDiagram-v2
    [*] --> idle
    idle --> loading: SearchRequested
    loading --> loading: SearchRequested mới
    loading --> success: Succeeded khớp ID/scope
    loading --> failure: Failed khớp ID/scope
    loading --> cancelled: CancelRequested khớp ID/scope
    success --> loading: SearchRequested mới
    failure --> loading: Retry/SearchRequested
    cancelled --> loading: SearchRequested mới
    success --> idle: ScopeChanged/Logout
    failure --> idle: ScopeChanged/Logout
    loading --> idle: ScopeChanged/Logout
    cancelled --> idle: ScopeChanged/Logout
~~~

**Không có mũi tên từ response cũ đến state mới.** Nếu reducer nhận `Succeeded(requestId='A')` nhưng `activeRequestId='B'`, nó phải trả **nguyên state**. Đó là invariant, không phải một state transition.

## 3. Request identity: một lượt tải không chỉ là một URL

Hai GET cùng URL chưa chắc là một lượt giống nhau. Người dùng có thể bấm Refresh hai lần, hoặc cùng `projectId` nhưng đổi tài khoản giữa các lần. Để bảo vệ kết quả, thường cần ít nhất:

- **Request ID:** một định danh duy nhất cho từng lượt, không tái sử dụng khi retry hoặc reload.
- **Scope identity:** user/tenant/workspace hoặc phiên xác thực ảnh hưởng đến quyền đọc.
- **Query identity:** từ khóa, bộ lọc, phân trang và sắp xếp ảnh hưởng dữ liệu trả về.
- **Operation type:** GET đọc có thể bỏ lượt cũ; POST/PATCH ghi cần hợp đồng riêng.

~~~typescript
export interface SearchScope {
  readonly tenantId: string;
  readonly sessionEpoch: number;
}

export interface SearchItem {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

export interface SearchFailure {
  readonly code:
    | 'network' | 'unauthorized' | 'forbidden'
    | 'rateLimited' | 'server' | 'badResponse' | 'unknown';
  readonly message: string;
  readonly retryable: boolean;
}

export type SearchStatus =
  | 'idle' | 'loading' | 'success' | 'failure' | 'cancelled';
~~~

`SearchScope` trong ví dụ được thiết lập bởi **auth coordinator đã xác minh phiên**. Không đưa `tenantId` do người dùng tự gõ trực tiếp vào Store rồi coi nó là authorization: backend vẫn phải kiểm tra quyền ở từng HTTP request.

### Vì sao `sessionEpoch` hữu ích?

Giả sử user A đăng xuất rồi đăng nhập lại. `tenantId` có thể vẫn là `'alpha'`, query vẫn là `'angular'`, nhưng **callback của phiên trước** không được phép cập nhật store phiên mới. Khi auth flow thay phiên, `sessionEpoch` tăng, làm kết quả cũ không còn match. Request ID cũng phải là duy nhất trong phạm vi sử dụng; nếu nhiều nơi tạo request, dùng một bộ phát ID chung hoặc ID đủ mạnh thay vì biến đếm dễ trùng giữa hai component.

### Request ID khác correlation ID backend

Request ID dùng trong reducer là **client operation identity**. Header `X-Request-ID` hoặc correlation ID backend có thể giúp tracing nhưng có thể có chính sách khác. Đừng nhầm việc copy một header là đủ để bảo đảm reducer nhận đúng lượt; code phải thực sự kiểm tra identity trong action success/failure.

## 4. Khai báo actions có kiểu rõ bằng createActionGroup

Ví dụ một feature tìm kiếm danh mục được scope theo tenant/session. Định nghĩa trong `catalog-search.actions.ts`:

~~~typescript
import {
  createActionGroup,
  props,
} from '@ngrx/store';

export interface SearchScope {
  readonly tenantId: string;
  readonly sessionEpoch: number;
}

export interface SearchItem {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

export interface SearchFailure {
  readonly code:
    | 'network' | 'unauthorized' | 'forbidden'
    | 'rateLimited' | 'server' | 'badResponse' | 'unknown';
  readonly message: string;
  readonly retryable: boolean;
}

export const CatalogSearchActions = createActionGroup({
  source: 'Catalog Search',
  events: {
    'Scope Changed': props<{
      scope: SearchScope | null;
    }>(),
    'Search Requested': props<{
      requestId: string;
      scope: SearchScope;
      query: string;
    }>(),
    'Search Succeeded': props<{
      requestId: string;
      scope: SearchScope;
      query: string;
      items: readonly SearchItem[];
      totalCount: number;
    }>(),
    'Search Failed': props<{
      requestId: string;
      scope: SearchScope;
      query: string;
      failure: SearchFailure;
    }>(),
    'Search Cancel Requested': props<{
      requestId: string;
      scope: SearchScope;
      reason: 'user' | 'route-exit';
    }>(),
  },
});
~~~

`createActionGroup` tạo các action creator typed: `CatalogSearchActions.scopeChanged`, `searchRequested`, `searchSucceeded`, `searchFailed` và `searchCancelRequested`. Không cần tự ghép chuỗi type rồi gửi object không typed tới Store.

### Tách ý định và kết quả ở tên action

~~~typescript
// Đúng: người dùng chỉ yêu cầu tìm.
store.dispatch(CatalogSearchActions.searchRequested({
  requestId,
  scope,
  query: 'angular',
}));

// Sai về ngữ nghĩa: người dùng click mà tự phát success.
// store.dispatch(CatalogSearchActions.searchSucceeded({
//   requestId, scope, query, items: [],
//   totalCount: 0,
// }));
~~~

`Search Succeeded` trong kiến trúc này là kết quả được phát từ Effect sau khi API response thỏa hợp đồng. Việc action creator có thể được import trong component không phải bảo mật runtime; nó là **quy ước kiến trúc**. Kiểm thử và ranh giới module cần bảo đảm mọi consumer đi theo đúng đường dữ liệu.

### Có cần action “Search Cancelled” riêng?

Với **GET chỉ tồn tại ở client**, `Search Cancel Requested` có thể là đủ: reducer đánh dấu không còn chờ, Effect unsubscribe. Với **job backend có lệnh hủy thực sự**, hãy phân biệt:

~~~text
ReportCancelRequested   Người dùng muốn dừng.
ReportCancelAccepted    API nhận yêu cầu hủy.
ReportCancelled         Server xác nhận job kết thúc ở trạng thái cancelled.
ReportCancelFailed      Server từ chối/không hủy được.
~~~

Không đặt `ReportCancelled` ngay lúc click rồi coi server chắc chắn đã dừng. Điều này đặc biệt quan trọng với công việc tạo hóa đơn, xuất báo cáo lớn hoặc gửi email.

## 5. Reducer là nơi duy nhất áp transition của feature state

Ta dùng một state bất biến; trong ví dụ ưu tiên **xóa kết quả cũ khi bắt đầu query mới** để không vô tình hiển thị danh sách sai. Một sản phẩm muốn giữ stale data trong lúc refresh có thể chọn chính sách khác, nhưng phải giữ `query`/`status` để UI phân biệt.

~~~typescript
// catalog-search.reducer.ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';
import {
  CatalogSearchActions,
  SearchFailure,
  SearchItem,
  SearchScope,
} from './catalog-search.actions';

type SearchStatus =
  | 'idle' | 'loading' | 'success' | 'failure' | 'cancelled';

interface CatalogSearchState {
  readonly scope: SearchScope | null;
  readonly query: string;
  readonly activeRequestId: string | null;
  readonly status: SearchStatus;
  readonly items: readonly SearchItem[];
  readonly totalCount: number | null;
  readonly failure: SearchFailure | null;
}

const initialState: CatalogSearchState = {
  scope: null,
  query: '',
  activeRequestId: null,
  status: 'idle',
  items: [],
  totalCount: null,
  failure: null,
};

function sameScope(
  left: SearchScope | null,
  right: SearchScope | null,
): boolean {
  return left !== null
    && right !== null
    && left.tenantId === right.tenantId
    && left.sessionEpoch === right.sessionEpoch;
}

function isCurrent(
  state: CatalogSearchState,
  requestId: string,
  scope: SearchScope,
  query: string,
): boolean {
  return state.status === 'loading'
    && state.activeRequestId === requestId
    && sameScope(state.scope, scope)
    && state.query === query;
}

export const catalogSearchFeature = createFeature({
  name: 'catalogSearch',
  reducer: createReducer(
    initialState,

    on(CatalogSearchActions.scopeChanged, (_state, { scope }) => ({
      ...initialState,
      scope,
    })),

    on(
      CatalogSearchActions.searchRequested,
      (state, { requestId, scope, query }) => {
        if (!sameScope(state.scope, scope)) {
          return state; // Request không thuộc auth scope hiện hành.
        }

        return {
          ...state,
          query,
          activeRequestId: requestId,
          status: 'loading' as const,
          items: [],
          totalCount: null,
          failure: null,
        };
      }
    ),

    on(
      CatalogSearchActions.searchSucceeded,
      (state, { requestId, scope, query, items, totalCount }) => {
        if (!isCurrent(state, requestId, scope, query)) {
          return state; // Phản hồi cũ/khác phiên bị loại.
        }

        return {
          ...state,
          activeRequestId: null,
          status: 'success' as const,
          items,
          totalCount,
          failure: null,
        };
      }
    ),

    on(
      CatalogSearchActions.searchFailed,
      (state, { requestId, scope, query, failure }) => {
        if (!isCurrent(state, requestId, scope, query)) {
          return state;
        }

        return {
          ...state,
          activeRequestId: null,
          status: 'failure' as const,
          items: [],
          totalCount: null,
          failure,
        };
      }
    ),

    on(
      CatalogSearchActions.searchCancelRequested,
      (state, { requestId, scope }) => {
        if (
          state.status !== 'loading'
          || state.activeRequestId !== requestId
          || !sameScope(state.scope, scope)
        ) {
          return state;
        }

        return {
          ...state,
          activeRequestId: null,
          status: 'cancelled' as const,
          items: [],
          totalCount: null,
          failure: null,
        };
      }
    )
  ),
});
~~~

**Các invariant cần giữ:**

1. Nếu `status === 'loading'`, `activeRequestId` phải khác null; ở các trạng thái terminal, ID được xóa.
2. `SearchSucceeded` hoặc `SearchFailed` **chỉ** được áp khi `requestId`, `scope` và `query` khớp lượt đang chờ.
3. `CancelRequested` cho một ID đã hoàn tất hoặc đã bị thay không thay đổi state.
4. `ScopeChanged` reset state; dữ liệu của phiên trước không được giữ trong `items`.
5. Các transition chỉ tạo object mới; reducer **không gọi HTTP, không subscribe và không tạo requestId bằng thời gian/random**.
6. Success với `items=[]` và `totalCount=0` vẫn là **success**, không phải failure.
7. Lỗi mạng được biểu diễn bằng `failure` có kiểu, không phát một exception từ selector làm UI mất dữ liệu state.

### Vì sao requestId phải do boundary cấp trước reducer?

Reducer cần là **hàm thuần**, có thể chạy lại deterministically từ cùng state/action. Nếu reducer tự gọi `Date.now()` hoặc random để cấp ID, replay qua DevTools hoặc test có thể cho kết quả khác. Owner ở command boundary hoặc workflow khởi tạo request tạo ID rồi **đưa vào action**, để reducer chỉ so khớp giá trị.

### Trường hợp response đến sau khi cancel

~~~text
State: loading(requestId="r-1")
Action: CancelRequested("r-1")
State: cancelled(activeRequestId=null)
Action: Succeeded("r-1") đến muộn
Reducer: isCurrent(...) == false -> giữ nguyên cancelled
~~~

Ngay cả khi một Promise không thể hủy hoặc một worker cũ vẫn phát action, **reducer guard là lớp bảo vệ cuối** cho client state.

## 6. Selector chỉ đọc: UI không tự ghi state theo response

`createFeature` sinh các selector cho field của state như `selectStatus`, `selectActiveRequestId`, `selectScope`, `selectItems` và `selectFailure`. Ta có thể tạo một selector view model:

~~~typescript
// catalog-search.selectors.ts
import { createSelector } from '@ngrx/store';
import { catalogSearchFeature } from './catalog-search.reducer';

export const selectSearchVm = createSelector(
  catalogSearchFeature.selectStatus,
  catalogSearchFeature.selectQuery,
  catalogSearchFeature.selectActiveRequestId,
  catalogSearchFeature.selectItems,
  catalogSearchFeature.selectTotalCount,
  catalogSearchFeature.selectFailure,
  (
    status, query, activeRequestId,
    items, totalCount, failure,
  ) => ({
    status,
    query,
    activeRequestId,
    items,
    totalCount,
    failure,
    isLoading: status === 'loading',
    isEmpty: status === 'success' && items.length === 0,
    canCancel: status === 'loading' && activeRequestId !== null,
    canRetry: status === 'failure',
  })
);
~~~

Selector **không phát HTTP** và không dispatch. Nó chỉ tạo read model từ state. `isEmpty` phải gắn với `success` để tránh nhầm “chưa có dữ liệu” hoặc “đang chờ” với “server trả danh sách rỗng”. Một lần failed có `items=[]` không được tự hiển thị như success empty.

## 7. Mô tả bằng bảng sự kiện để kiểm tra reducer trước khi viết Effect

Một bảng chuyển trạng thái là tiêu chuẩn review tốt:

| State trước | Action | Điều kiện | State sau |
|---|---|---|---|
| `idle` | `ScopeChanged(A)` | Auth scope A đã xác minh | `idle(A)` |
| `idle(A)` | `Requested(r1,A,'ngrx')` | Scope khớp | `loading(r1)` |
| `loading(r1)` | `Requested(r2,A,'rxjs')` | Scope khớp | `loading(r2)`, xóa kết quả r1 |
| `loading(r2)` | `Succeeded(r1,A,'ngrx')` | ID không khớp | **Không đổi** |
| `loading(r2)` | `Failed(r2,A,'rxjs')` | ID/scope/query khớp | `failure` |
| `failure` | `Requested(r3,A,'rxjs')` | Thử lại với ID mới | `loading(r3)` |
| `loading(r3)` | `CancelRequested(r3,A)` | Đúng request | `cancelled` |
| `cancelled` | `Succeeded(r3,A,'rxjs')` | Không còn active ID | **Không đổi** |
| `loading(r4,A)` | `ScopeChanged(B)` | Session thay | `idle(B)`; xóa dữ liệu A |
| `idle(B)` | `Failed(r4,A,'rxjs')` | Phạm vi không khớp | **Không đổi** |

Bảng này trả lời câu hỏi “event nào được quyền ghi?” mà không cần dựa vào thứ tự response HTTP. **Nếu hành vi mong muốn không mô tả được thành bảng**, có thể action hoặc state model còn thiếu một khái niệm (request identity, cancellation stage, retry count, session scope hoặc operation owner).

## 8. Effect: gọi HTTP và chuyển response thành action đúng lượt

Reducer ở trên chưa gửi GET. NgRx Effect là nơi điều phối I/O: lắng nghe `Search Requested`, subscribe HTTP, chuyển response thành `Succeeded`/`Failed`, đồng thời bỏ đăng ký GET khi người dùng hủy, khi scope đổi hoặc khi một yêu cầu mới thay yêu cầu cũ.

Trong ví dụ, API demo:

~~~text
GET /api/tenants/alpha/catalog/search?q=ngrx

HTTP 200:
{
  "items": [
    { "id": "p1", "title": "NgRx Store", "version": 3 },
    { "id": "p2", "title": "Signals với Angular", "version": 1 }
  ],
  "totalCount": 2
}

HTTP 200, không có kết quả:
{ "items": [], "totalCount": 0 }

HTTP 503 hoặc lỗi mạng: phát Search Failed.
~~~

Backend xác thực credential và kiểm tra quyền truy cập tenant thực sự; đường dẫn tenant chỉ là tham số truy vấn, không phải bằng chứng cấp quyền. `totalCount` trong demo là tổng số item phù hợp query theo hợp đồng API, không nhất thiết bằng `items.length` khi có phân trang.

### 8.1. Kiểm tra response thay vì chỉ tin generic TypeScript

~~~typescript
// catalog-search.api.ts
import { SearchItem } from './catalog-search.actions';

export class InvalidSearchResponseError extends Error {
  constructor() {
    super('Payload tìm kiếm không đúng hợp đồng');
    this.name = 'InvalidSearchResponseError';
  }
}

function isItem(value: unknown): value is SearchItem {
  if (value === null || typeof value !== 'object') {
    return false;
  }

  const data = value as Record<string, unknown>;

  return typeof data['id'] === 'string'
    && typeof data['title'] === 'string'
    && typeof data['version'] === 'number'
    && Number.isSafeInteger(data['version']);
}

export function parseSearchResponse(
  response: unknown,
): {
  items: readonly SearchItem[];
  totalCount: number;
} {
  if (response === null || typeof response !== 'object') {
    throw new InvalidSearchResponseError();
  }

  const data = response as Record<string, unknown>;
  const items = data['items'];
  const totalCount = data['totalCount'];

  if (
    !Array.isArray(items)
    || !items.every(isItem)
    || typeof totalCount !== 'number'
    || !Number.isSafeInteger(totalCount)
    || totalCount < items.length
  ) {
    throw new InvalidSearchResponseError();
  }

  return { items, totalCount };
}
~~~

`HttpClient.get<ExpectedType>()` chỉ là **type assertion tại compile time**, không tự validate JSON runtime. Nếu backend trả object sai schema, không được vô tình dispatch `SearchSucceeded` với `items` không phải mảng và khiến selector/template lỗi sau đó. Khi quy mô lớn, có thể dùng schema validator có thư viện chuyên dụng.

### 8.2. Chuyển lỗi HTTP thành failure có ngữ nghĩa

~~~typescript
// catalog-search.errors.ts
import { HttpErrorResponse } from '@angular/common/http';
import { SearchFailure } from './catalog-search.actions';
import { InvalidSearchResponseError } from './catalog-search.api';

export function classifySearchFailure(
  error: unknown,
): SearchFailure {
  if (error instanceof InvalidSearchResponseError) {
    return {
      code: 'badResponse',
      message: 'Dữ liệu phản hồi không hợp lệ.',
      retryable: false,
    };
  }

  if (error instanceof HttpErrorResponse) {
    switch (error.status) {
      case 0:
        return {
          code: 'network',
          message: 'Không kết nối được đến máy chủ.',
          retryable: true,
        };
      case 401:
        return {
          code: 'unauthorized',
          message: 'Phiên đăng nhập cần được xác minh lại.',
          retryable: false,
        };
      case 403:
        return {
          code: 'forbidden',
          message: 'Bạn không có quyền đọc dữ liệu này.',
          retryable: false,
        };
      case 429:
        return {
          code: 'rateLimited',
          message: 'Có quá nhiều yêu cầu. Hãy thử lại sau.',
          retryable: true,
        };
      default:
        if (error.status >= 500) {
          return {
            code: 'server',
            message: 'Dịch vụ tạm thời không sẵn sàng.',
            retryable: true,
          };
        }
    }
  }

  return {
    code: 'unknown',
    message: 'Không thể hoàn tất lượt tìm kiếm.',
    retryable: false,
  };
}
~~~

`HttpErrorResponse.status === 0` thường biểu diễn lỗi mạng/khả năng gửi request từ client; không tự coi đây là lỗi business validation. HTTP 401/403 cần đi theo luồng auth/permission, 429 cần tôn trọng giới hạn tốc độ của hệ thống. `retryable` là **gợi ý UX trong ví dụ**, không phải lệnh tự retry vô hạn; policy retry thực tế có thể phân loại kỹ hơn.

### 8.3. Effect hoàn chỉnh: latest-only + cancel thủ công + reset phiên

~~~typescript
// catalog-search.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
} from '@angular/common/http';
import { Store } from '@ngrx/store';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  filter,
  map,
  merge,
  of,
  switchMap,
  takeUntil,
  withLatestFrom,
} from 'rxjs';
import {
  CatalogSearchActions,
  SearchScope,
} from './catalog-search.actions';
import { catalogSearchFeature } from './catalog-search.reducer';
import { parseSearchResponse } from './catalog-search.api';
import { classifySearchFailure } from './catalog-search.errors';

function sameScope(
  left: SearchScope | null,
  right: SearchScope | null,
): boolean {
  return left !== null
    && right !== null
    && left.tenantId === right.tenantId
    && left.sessionEpoch === right.sessionEpoch;
}

@Injectable()
export class CatalogSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogSearchActions.searchRequested),

      // Reducer đã nhận SearchRequested trước khi Effect xử lý;
      // không thực hiện HTTP cho action thuộc scope khác.
      withLatestFrom(
        this.store.select(catalogSearchFeature.selectScope)
      ),
      filter(([action, currentScope]) =>
        sameScope(action.scope, currentScope)
      ),

      // GET chỉ cần kết quả của request mới nhất.
      switchMap(([action]) => {
        const { requestId, scope, query } = action;

        const cancelled$ = this.actions$.pipe(
          ofType(CatalogSearchActions.searchCancelRequested),
          filter((cancel) =>
            cancel.requestId === requestId
            && sameScope(cancel.scope, scope)
          )
        );

        // Đổi tenant/logout phải hủy inner cũ
        // ngay cả khi chưa có SearchRequested mới.
        const scopeChanged$ = this.actions$.pipe(
          ofType(CatalogSearchActions.scopeChanged)
        );

        const url =
          '/api/tenants/'
          + encodeURIComponent(scope.tenantId)
          + '/catalog/search';

        return this.http.get<unknown>(url, {
          params: { q: query },
        }).pipe(
          map(parseSearchResponse),
          map(({ items, totalCount }) =>
            CatalogSearchActions.searchSucceeded({
              requestId,
              scope,
              query,
              items,
              totalCount,
            })
          ),
          catchError((error: unknown) =>
            of(CatalogSearchActions.searchFailed({
              requestId,
              scope,
              query,
              failure: classifySearchFailure(error),
            }))
          ),
          takeUntil(merge(cancelled$, scopeChanged$))
        );
      })
    )
  );
}
~~~

**Bốn điểm không nên bỏ qua:**

1. `withLatestFrom(selectScope)` giúp tránh **gửi HTTP cho action khác phiên**, không chỉ “sửa lại state trong reducer”. Đây là hai tầng bảo vệ: Effect chặn công việc dư, reducer từ chối commit.
2. Outer `switchMap` nhận **SearchRequested mới hợp lệ** và unsubscribe GET trước. Reducer của action mới đặt `activeRequestId` mới. **Không cần dispatch CancelRequested cho lượt cũ** nếu việc thay thế là một phần ngữ nghĩa latest-only.
3. `takeUntil(cancelled$)` trong inner unsubscribe GET khi nhận **CancelRequested đúng request ID và scope**. Cancel của request khác không được dừng request hiện hành.
4. `takeUntil(scopeChanged$)` unsubscribe GET khi auth scope đổi hoặc logout. Reducer nhận `ScopeChanged` rồi reset private state. **Hủy subscription không tự xóa state Store**; cả hai việc đều cần được thiết kế.

Việc đổi phiên `ScopeChanged` phải được dispatch từ auth coordinator và reset feature **ngay tại boundary xác minh phiên**, không đợi người dùng mở lại trang search.

### Một giới hạn cần nói rõ

`switchMap` ở ví dụ áp chính sách **một request tìm kiếm đang theo dõi trong feature**. Nếu sản phẩm cần đồng thời tìm kiếm ở nhiều tab/tenant trong một Store, không thể dùng một `activeRequestId` duy nhất: phải chuyển sang **cache keyed theo query/scope** hoặc nhiều feature instance, cùng chính sách concurrency theo từng key.

Trong ví dụ Effect, `withLatestFrom` đủ để đọc scope hiện hành; nếu action mới được phát đồng thời khi Store chưa đăng ký feature đúng cách, cần kiểm tra cấu hình/đăng ký. **Không dùng `withLatestFrom` trên một stream chưa bao giờ phát giá trị ban đầu** rồi kỳ vọng Effect chạy; `Store.select` thông thường phát state hiện tại ngay khi subscribe khi Store được cấu hình đúng.

## 9. Đăng ký Store, feature và Effects đúng một lần

Ứng dụng Angular standalone có thể đăng ký:

~~~typescript
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  provideStore,
  provideState,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { catalogSearchFeature } from './catalog-search.reducer';
import { CatalogSearchEffects } from './catalog-search.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(catalogSearchFeature),
    provideEffects(CatalogSearchEffects),
  ],
};
~~~

Nếu ứng dụng đã có `provideStore()` và HTTP client ở root, không thêm lần thứ hai. Trong dự án NgModule, API `StoreModule.forRoot/forFeature` và `EffectsModule.forRoot/forFeature` thực hiện vai trò tương ứng. Đăng ký feature theo route có thể thay đổi vòng đời state; không giả định route-scoped state đã tự reset auth data trong root cache khác.

### Dòng sự kiện end-to-end

~~~mermaid
sequenceDiagram
  participant UI as Angular UI
  participant ST as Store Reducer
  participant FX as NgRx Effect
  participant HTTP as HttpClient
  participant S as Backend
  UI->>ST: ScopeChanged(scope A)
  ST-->>UI: idle(scope A)
  UI->>ST: SearchRequested(r1,A,query)
  ST-->>UI: loading(r1)
  UI->>FX: SearchRequested(r1,A,query)
  FX->>HTTP: GET q=query
  HTTP->>S: Request
  S-->>HTTP: Response
  HTTP-->>FX: validated items
  FX->>ST: SearchSucceeded(r1,A,query,items)
  ST-->>UI: success(items), nếu identity khớp
~~~

Sơ đồ nêu **luồng logic**; thực tế action được dispatch vào cùng Store và Effect cùng lắng nghe nguồn actions theo cơ chế NgRx. Không có hai bản action tách biệt giữa reducer và Effects.

### Vì sao reducer không gọi HttpClient?

Reducer phải là **hàm thuần**: từ một `state` và một `action` cho ra `nextState`; replay cùng input phải ra cùng output. Gọi HTTP, random ID hoặc timeout trong reducer sẽ khiến test/replay/debug không còn xác định. Effect hoặc service command là nơi chứa I/O, reducer bảo vệ transition và status.

## 10. Cancel có ba tầng, đừng dùng một chữ cho mọi thứ

Tình huống A: người dùng bấm “Dừng tìm kiếm” khi GET còn pending. Client có thể hủy subscription, và reducer chuyển trạng thái `cancelled`. Tình huống B: người dùng đã gửi yêu cầu tạo hóa đơn trên server, bấm “Hủy”; công việc có thể đã được server hoàn thành. Hai tình huống **không dùng cùng lời hứa UX**.

### Tầng 1: Cancel ý định/quan sát ở client

Một action `SearchCancelRequested({requestId,scope,reason:'user'})`:

- Cho reducer bỏ `activeRequestId` và đánh dấu `cancelled` nếu lượt đó còn hiện hành.
- Cho Effect `takeUntil` ngừng theo dõi HTTP của lượt đó.
- Không phát `SearchSucceeded` với `[]` để “đóng” request; empty là kết quả hợp lệ, không phải hủy.
- Không được tự thông báo “backend đã hủy công việc”, trừ khi có xác nhận thật.

### Tầng 2: Teardown I/O

Với `HttpClient` dạng Observable, `unsubscribe` thường abort request đang chờ phía client. Nhưng đây là hành vi tốt nhất theo transport, **không có cam kết server chưa nhận GET**. Nếu Effect dùng một Promise không hỗ trợ AbortSignal, unsubscribe Observable wrapper có thể không dừng tác vụ Promise; reducer vẫn cần guard đối với action lỗi thời.

Nếu một inner HTTP complete trước khi Cancel đến, không còn công việc mạng để hủy. Reducer đã đặt `success` và clear `activeRequestId`, nên Cancel với ID cũ bị bỏ qua; không nên đổi dữ liệu đã tải thành `cancelled` chỉ vì một click đến sau.

### Tầng 3: Hủy nghiệp vụ đã bắt đầu trên server

Với xử lý báo cáo bất đồng bộ:

~~~text
POST /reports        -> 202 Accepted {jobId:"j-17"}
POST /reports/j-17/cancel -> 202 Accepted "cancel requested"
GET  /reports/j-17   -> {status:"cancelling"}
GET  /reports/j-17   -> {status:"cancelled"} hoặc {status:"completed"}
~~~

Cần **state machine riêng cho job**:

~~~mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    running --> cancelRequested: User asks cancellation
    queued --> cancelRequested: User asks cancellation
    cancelRequested --> cancelling: Server accepted
    cancelling --> cancelled: Server confirmed
    cancelling --> completed: Job finished before cancellation
    cancelRequested --> running: Server rejected cancellation
    running --> completed
    completed --> [*]
    cancelled --> [*]
~~~

Nếu server từ chối cancel vì job đã hoàn thành, UI phải thể hiện `completed`, không thể sửa action thành `CancelSucceeded` cho vừa mong đợi. Các hệ thống nghiệp vụ khác có quy tắc riêng (queued/running/committed) và cần API/backend idempotency. **Không ép mọi cancel vào một boolean `isCancelled`.**

## 11. Yêu cầu mới thay yêu cầu cũ: có cần action Cancel riêng không?

Trong search latest-only:

~~~text
t=0   SearchRequested(r1, query="ang")
      Reducer: loading(r1)
      Effect: GET ang

t=80  SearchRequested(r2, query="angular")
      Reducer: loading(r2), xóa items r1
      Effect switchMap: unsubscribe GET ang, bắt đầu GET angular

t=120 response ang đến muộn từ một nguồn khác
      Reducer: Succeeded(r1) không match active r2 -> bỏ qua

t=230 response angular thành công
      Reducer: Succeeded(r2) -> success
~~~

Việc thay r1 bằng r2 là **supersede**, không bắt buộc phát `CancelRequested(r1)` vì người dùng không bấm Hủy; reducer đã có `loading(r2)`. Nếu cần telemetry “request r1 superseded”, hãy phát event có ngữ nghĩa riêng ở đúng tầng quan sát, không làm state của r2 bị đổi ngược.

**Không dispatch CancelRequested sau SearchRequested mới mà không gắn đúng ID:** nếu Cancel không có `requestId`, reducer có thể vô tình hủy r2 thay vì r1. Đây là một lý do action hủy phải mang **operation identity**.

### Khi dùng debounce, cancel xảy ra lúc nào?

Nếu tạo action theo pipeline:

~~~typescript
input$.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  map((query) => CatalogSearchActions.searchRequested({
    requestId: newRequestId(),
    scope: currentScope,
    query,
  }))
);
~~~

Trong mã minh họa này, `input$` là Observable chuỗi, `currentScope` là snapshot được xác minh ở command boundary và `newRequestId` tạo ID mới. Nếu dùng một Effect/component dispatch sau debounce, **request mới chỉ đến outer `switchMap` sau khoảng 300 ms**. Trong thời gian đó, GET cũ vẫn có thể hoạt động; UI có thể cần so raw input với query đã request để che kết quả lỗi thời. Nếu yêu cầu hủy ngay khi raw input đổi, có thể dùng outer `switchMap(timer→GET)` hoặc một action `SearchCancelRequested` sớm, nhưng phải xét chính sách với input không hợp lệ/trống. Không nhầm debounce với cancellation tự động tức thì.

## 12. Chọn flattening operator theo loại công việc, không theo thói quen

| Toán tử trong Effect | Khi Request B đến trong lúc A pending | Khi nào hợp lý? | Rủi ro nếu dùng sai |
|---|---|---|---|
| `switchMap` | Unsubscribe A, bắt đầu B | GET tìm kiếm chỉ cần mới nhất | Với POST/PATCH, không đảm bảo A chưa được server ghi |
| `exhaustMap` | B bị bỏ qua cho đến khi A complete | Chặn double-submit hoặc nút Load không muốn queue | B có thể là ý định quan trọng nhưng bị bỏ |
| `concatMap` | B xếp hàng chờ A hoàn tất | Mutation cần giữ thứ tự command | Queue dài, response mới chậm; cần retry/error policy |
| `mergeMap` | A và B chạy song song | Request độc lập, không tranh cùng entity | Race nếu hai mutation cập nhật cùng entity; phải có guard/concurrency |
 
### Với GET latest-only: switchMap

~~~typescript
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(SearchActions.queryChanged),
    switchMap(({ query }) =>
      this.api.search(query).pipe(
        map((items) => SearchActions.searchSucceeded({ query, items })),
        catchError(() =>
          of(SearchActions.searchFailed({ query }))
        )
      )
    )
  )
);
~~~

Đoạn này là **mẫu giản lược với actions/API giả định** để so operator; nó **chưa có requestId/tenant guard**. Với feature production dùng action và reducer đầy đủ ở mục 4–8, không nên sao chép bản giản lược vào app đa phiên.

### Với mutation tuần tự: concatMap

~~~typescript
readonly saveQueue$ = createEffect(() =>
  this.actions$.pipe(
    ofType(EditorActions.saveRequested),
    concatMap(({ commandId, payload }) =>
      this.api.save(payload).pipe(
        map((saved) =>
          EditorActions.saveSucceeded({ commandId, saved })
        ),
        catchError(() =>
          of(EditorActions.saveFailed({ commandId }))
        )
      )
    )
  )
);
~~~

Ví dụ giả định `EditorActions` và `api.save`. `concatMap` giữ thứ tự **đăng ký inner**, nhưng không tự có version check, retry, dedup hoặc xác nhận commit server. Nếu cùng entity có thể bị chỉnh từ thiết bị khác, backend vẫn cần optimistic concurrency (`expectedVersion`/ETag) hoặc chính sách nhất quán phù hợp. Đừng xếp mọi mutation toàn ứng dụng vào một queue chung nếu chúng có thể chạy độc lập.

### Với chặn double-submit: exhaustMap

~~~typescript
readonly submit$ = createEffect(() =>
  this.actions$.pipe(
    ofType(OrderActions.submitRequested),
    exhaustMap(({ commandId, orderId }) =>
      this.api.submit(orderId).pipe(
        map((result) =>
          OrderActions.submitSucceeded({ commandId, result })
        ),
        catchError(() =>
          of(OrderActions.submitFailed({ commandId }))
        )
      )
    )
  )
);
~~~

`exhaustMap` bỏ action B khi A chưa complete, nhưng **reducer vẫn có thể đã nhận B trước Effect**. Nếu reducer đặt `activeCommandId = B` dù Effect bỏ B, UI có thể chờ mãi. Để thống nhất ý nghĩa, command boundary/reducer phải **chặn thay active command khi đang saving** hoặc thiết kế action `submitAttempted` riêng với trạng thái denied/ignored. Đây là ví dụ điển hình cho lý do **chọn operator và thiết kế action/reducer phải được làm cùng nhau**.

### Hủy một PATCH có ngữ nghĩa gì?

Nếu HTTP PATCH bị unsubscribe khi component hủy, **server vẫn có thể đã commit**. Một action `SaveCancelRequested` chỉ được dùng để ngừng chờ ở client nếu sản phẩm cho phép; trạng thái ghi cuối cùng có thể là **unknown** và cần reconcile bằng GET theo entity/version, không tự rollback confirmed state. Thao tác thanh toán/gửi lệnh có thể cần idempotency key và truy vấn trạng thái transaction.

## 13. Angular UI: dispatch intent, đọc state qua selectSignal hoặc AsyncPipe

Component không cần tự subscribe `HttpClient` rồi gọi `items.set(...)`; nó chỉ tạo intent và đọc state NgRx. Ví dụ sử dụng Angular standalone và **NgRx Store có `selectSignal`** (hỗ trợ từ NgRx v16). Với bản Store cũ hơn, dùng `store.select(selectSearchVm)` và `AsyncPipe` thay vì `selectSignal`.

~~~typescript
// catalog-search.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import {
  ReactiveFormsModule,
  FormControl,
} from '@angular/forms';
import { Store } from '@ngrx/store';
import { CatalogSearchActions } from './catalog-search.actions';
import { catalogSearchFeature } from './catalog-search.reducer';
import { selectSearchVm } from './catalog-search.selectors';

@Component({
  selector: 'app-catalog-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search-query">Từ khóa</label>
    <input
      id="search-query"
      [formControl]="queryControl"
      type="search"
    />

    <button type="button" (click)="search()">
      Tìm kiếm
    </button>

    @if (vm(); as state) {
      @if (state.canCancel) {
        <button type="button" (click)="cancel()">
          Dừng lượt tìm này
        </button>
      }

      @switch (state.status) {
        @case ('idle') {
          <p>Nhập từ khóa và bấm Tìm.</p>
        }
        @case ('loading') {
          <p role="status">
            Đang tìm "{{ state.query }}"...
          </p>
        }
        @case ('success') {
          <p>
            Kết quả cho "{{ state.query }}":
            {{ state.totalCount }} mục.
          </p>

          @if (state.isEmpty) {
            <p>Không có dữ liệu khớp.</p>
          } @else {
            <ul>
              @for (item of state.items; track item.id) {
                <li>{{ item.title }}</li>
              }
            </ul>
          }
        }
        @case ('failure') {
          <p role="alert">
            {{ state.failure?.message }}
          </p>
          @if (state.canRetry && state.failure?.retryable) {
            <button type="button" (click)="retry()">
              Thử lại
            </button>
          }
        }
        @case ('cancelled') {
          <p role="status">
            Đã dừng theo dõi lượt tìm kiếm.
          </p>
        }
      }
    }
  `,
})
export class CatalogSearchComponent {
  private readonly store = inject(Store);

  readonly queryControl = new FormControl('', {
    nonNullable: true,
  });

  readonly vm = this.store.selectSignal(selectSearchVm);
  readonly scope = this.store.selectSignal(
    catalogSearchFeature.selectScope
  );

  // Demo chỉ một instance trong feature.
  // Production nhiều producer: dùng RequestIdFactory chung.
  private requestSequence = 0;

  search(): void {
    const scope = this.scope();
    const query = this.queryControl.value.trim();

    if (scope === null || query.length < 2) {
      return;
    }

    this.dispatchSearch(query, scope);
  }

  retry(): void {
    const current = this.vm();
    const scope = this.scope();

    if (
      scope === null
      || current.status !== 'failure'
      || current.query.length < 2
    ) {
      return;
    }

    // Luôn tạo ID mới cho một lượt thử lại.
    this.dispatchSearch(current.query, scope);
  }

  cancel(): void {
    const scope = this.scope();
    const current = this.vm();

    if (
      scope === null
      || current.status !== 'loading'
      || current.activeRequestId === null
    ) {
      return;
    }

    this.store.dispatch(
      CatalogSearchActions.searchCancelRequested({
        requestId: current.activeRequestId,
        scope,
        reason: 'user',
      })
    );
  }

  private dispatchSearch(
    query: string,
    scope: { tenantId: string; sessionEpoch: number },
  ): void {
    this.requestSequence += 1;

    const requestId =
      scope.sessionEpoch + ':'
      + this.requestSequence;

    this.store.dispatch(CatalogSearchActions.searchRequested({
      requestId,
      scope,
      query,
    }));
  }
}
~~~

**Ý nghĩa của cấu trúc:**

- `queryControl` là **draft input cục bộ**, chưa cần đưa từng ký tự vào NgRx Store.
- `search()` tạo `Search Requested` chứa snapshot query/scope/ID; không gọi HTTP trong component.
- `retry()` dùng truy vấn đã thất bại, phát **request mới với ID mới**, không phát lại `SearchSucceeded`.
- `cancel()` chỉ có hiệu lực với `activeRequestId` đang loading; nó không cố hủy lượt đã hoàn tất hoặc lượt của phiên khác.
- `selectSearchVm` tạo read-only view model. Component không có `set` trên Store state.
- `scopeChanged` phải do **auth coordinator** dispatch sau xác thực/đổi tenant; không cho component tự cấp tenant quyền truy cập.

**Giới hạn của ví dụ ID:** `sessionEpoch + requestSequence` chỉ hợp lệ khi đúng **một producer component** phát request cho feature trong phiên. Nếu có nhiều component và cùng session epoch, chúng có thể tạo ID trùng. Ứng dụng thực nên dùng ID generator scoped ở feature/command service, hoặc ID ngẫu nhiên đủ duy nhất, rồi thống nhất nguồn cấp ID trong mọi producer. `requestId` không phải token bảo mật.

### Đọc cùng state qua Observable

Nếu dự án dùng `@ngrx/store` trước v16 hoặc component muốn kết hợp RxJS:

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';
import { selectSearchVm } from './catalog-search.selectors';

@Component({
  selector: 'app-catalog-status-observable',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as state) {
      <p>Trạng thái: {{ state.status }}</p>
      @if (state.status === 'failure') {
        <p role="alert">{{ state.failure?.message }}</p>
      }
    }
  `,
})
export class CatalogStatusObservableComponent {
  private readonly store = inject(Store);

  readonly vm$ = this.store.select(selectSearchVm);
}
~~~

`AsyncPipe` tự quản lý subscription theo vòng đời view. Với `selectSignal`, template gọi `vm()` và không cần `AsyncPipe` để đọc Signal. **Hai cách đọc cùng một Store**, không tạo hai nguồn dữ liệu. Việc chọn Signal hay Observable **không làm thay đổi** semantics hủy HTTP trong Effect hoặc guard của reducer.

## 14. Retry theo nghiệp vụ: lần mới, lỗi cũ, ID mới

Khi GET thất bại, UI cần quyết định người dùng có thể thử lại hay phải giải quyết auth/permission.

| Lỗi | Policy ví dụ | Action phù hợp |
|---|---|---|
| Không có mạng, HTTP status 0 | Cho thử lại có kiểm soát | `SearchRequested` mới |
| HTTP 503 | Thử lại hữu hạn hoặc nút Retry | `SearchRequested` mới |
| HTTP 429 | Tôn trọng rate limit/Retry-After | Có thể hiển thị retry sau thời gian cho phép |
| HTTP 401 | Đi theo auth/session flow | Không tự lặp GET vô hạn |
| HTTP 403 | Báo thiếu quyền, không tiếp tục spam server | Không tự retry |
| Response sai schema | Ghi nhận lỗi hợp đồng/API | Không xem như empty |
| Query người dùng không hợp lệ | Validation trước dispatch | Không tạo request vô nghĩa |

`retryable` trong `SearchFailure` là thông tin UI. Nếu sản phẩm cần retry tự động, logic nên nằm trong Effect **bên trong Observable HTTP**, để cancellation của request hiện hành có thể unsubscribe cả timer chờ retry.

~~~typescript
import { HttpErrorResponse } from '@angular/common/http';
import {
  retry,
  timer,
} from 'rxjs';

// Ví dụ phần giữa của inner HTTP GET,
// đặt TRƯỚC catchError chuyển thành action failure:
retry({
  count: 2,
  delay: (error: unknown, attempt: number) => {
    const transient =
      error instanceof HttpErrorResponse
      && (error.status === 0
        || error.status === 429
        || error.status >= 500);

    if (!transient) {
      throw error;
    }

    // Hai lần retry, backoff minh họa: 400ms rồi 800ms.
    return timer(attempt * 400);
  },
})
~~~

Đoạn này minh họa một policy retry có giới hạn; nó chưa đọc `Retry-After`, chưa thêm jitter và chỉ nên áp khi API/UX cho phép. Chỉ dùng cho GET idempotent theo hợp đồng. Đối với POST có thể tạo giao dịch, retry mù có thể tạo **duplicate writes**; cần idempotency key và theo dõi kết quả server.

### Retry thủ công không được giữ requestId cũ

Một request ID đã ở terminal state không được tái sử dụng cho lượt mới, kể cả khi query giống hệt. Nếu tái sử dụng, một callback cũ cùng ID/query/scope có thể vượt guard reducer. `retry()` ở component cấp ID mới; trong hệ thống nhiều producer, ID đến từ một factory tập trung.

### Error state có cần giữ dữ liệu cũ?

Có hai lựa chọn thông dụng:

- **Clear-on-request:** như reducer ví dụ, xóa `items` ngay khi search mới bắt đầu. Không có nguy cơ UI hiển thị dữ liệu truy vấn trước như hiện hành.
- **Stale-while-revalidate:** giữ `items` cũ nhưng ghi rõ `dataQuery`/`dataScope` và trạng thái refreshing. Template chỉ trình bày stale data với nhãn đúng. Nếu scope/user thay, phải reset dữ liệu riêng tư ngay.

Không dùng `items.length===0` để suy “server không có gì” khi `status==='failure'`. Chỉ có `success` với mảng rỗng mới là một kết quả truy vấn rỗng được xác nhận.

## 15. Scope đổi, route exit, logout: cancel và reset không phải cùng một hành động

Một request được tạo khi user A đang ở tenant Alpha:

~~~text
scope = { tenantId: "alpha", sessionEpoch: 12 }
requestId = "req-81"
query = "ngrx"

t=0   SearchRequested(req-81,scope 12)
t=50  User logout, auth coordinator dispatch ScopeChanged(null)
t=80  B đăng nhập tenant Alpha, sessionEpoch=13
t=110 Một callback cũ của scope 12 trả dữ liệu
~~~

Cần hai chuyển đổi đồng thời:

1. `ScopeChanged(null)` xóa mọi dữ liệu riêng tư và `activeRequestId` trong reducer, đặt status `idle`.
2. Effect đang có request bị `takeUntil(scopeChanged$)` unsubscribe. Nếu callback nào đó vẫn cố phát action, reducer guard `sessionEpoch` từ chối.

**Đừng chỉ unsubscribe rồi bỏ quên dữ liệu đã lưu trong Store.** `Store` root vẫn có thể giữ `items` đã tải trước đó, cho dù không còn subscription UI nào. Ngược lại, reset Store không tự buộc một Promise bất kỳ ngừng chạy. Hai cơ chế bổ sung cho nhau.

### Route exit khác logout

Khi rời riêng trang tìm kiếm nhưng vẫn cùng session:

- Nếu feature state thuộc **route scope**, DI và Store registration có thể được dọn theo lifecycle route; cần xét version/cấu hình thực tế.
- Nếu state thuộc root/feature dùng chung, việc rời route **không mặc nhiên có nghĩa phải hủy mọi GET**, vì có thể một consumer khác còn dùng.
- Nếu nghiệp vụ muốn hủy theo route, dispatch `SearchCancelRequested({requestId,scope,reason:'route-exit'})` từ owner có teardown phù hợp; không dựa vào component bất kỳ đoán ID cũ.

Một `DestroyRef.onDestroy`/`takeUntilDestroyed` trong component có thể dọn subscription **do component tạo**, nhưng không tự dọn NgRx Effect root đang subscribe Actions. Trong ví dụ, Effect có `takeUntil(cancelled$)` và `scopeChanged$` để phản ứng theo action có chủ đích.

### Ai được phát ScopeChanged?

Chỉ **auth/session coordinator** sau khi đã xác thực đăng nhập/đăng xuất/đổi tenant nên dispatch `scopeChanged`. Component con không nên có quyền tùy ý ghi `scope` dựa trên một text field người dùng nhập. Và dù action trong frontend được thiết kế chặt, **backend luôn phải xác thực credential/authorization** ở endpoint; action reducer không phải hàng rào bảo mật.

## 16. Thiết kế reducer như state machine và tránh boolean đối nghịch

Một anti-pattern thường gặp:

~~~typescript
// PHẢN VÍ DỤ:
interface BadSearchState {
  isLoading: boolean;
  isSuccess: boolean;
  isFailure: boolean;
  isCancelled: boolean;
  items: SearchItem[];
}

// Hoàn toàn có thể vô tình tạo state mâu thuẫn:
// isLoading=true, isSuccess=true, isCancelled=true.
~~~

Một trường `status` union như bài này dễ review hơn và có thể suy ra các cờ presentation qua selector. Tuy vậy, một reducer state machine vẫn phải chú ý tính hợp lệ của payload:

- `totalCount` phải là số có nghĩa, không âm và tối thiểu bằng số item đã trả (nếu API quy định như vậy).
- `query` phải là snapshot của lượt được gửi, không đọc input hiện hành trong callback.
- `failure` chỉ tồn tại ở `failure`, trừ khi thiết kế stale-error có quy tắc rõ.
- `activeRequestId` chỉ tồn tại ở `loading`.
- `scopeChanged` reset thông tin riêng tư và các optimistic overlays liên quan nếu có.
- Các response không match identity trả **đúng cùng reference state**, giúp selector memoization không tính lại vô ích.

### Cách mô hình hóa chặt hơn bằng discriminated union

Một feature phức tạp có thể dùng union ở cấp state:

~~~typescript
interface BaseState {
  readonly scope: SearchScope | null;
}

type StrictSearchState =
  | (BaseState & { readonly status: 'idle' })
  | (BaseState & {
      readonly status: 'loading';
      readonly query: string;
      readonly requestId: string;
    })
  | (BaseState & {
      readonly status: 'success';
      readonly query: string;
      readonly items: readonly SearchItem[];
      readonly totalCount: number;
    })
  | (BaseState & {
      readonly status: 'failure';
      readonly query: string;
      readonly failure: SearchFailure;
    })
  | (BaseState & {
      readonly status: 'cancelled';
      readonly query: string;
    });
~~~

Với union này, TypeScript buộc nhánh `loading` có `requestId` và nhánh `failure` có `failure`. Đổi lại, `createFeature` và selector có thể cần được viết chủ động hơn để đọc field chỉ có trong một số variant. Không có một kiểu state tốt cho mọi dự án: **chọn mức chặt phù hợp team**, nhưng phải nêu invariant và kiểm thử nó.

### Không phát Success rồi tự biến thành Failed

Một callback HTTP 200 với payload lỗi schema **không được dispatch `Succeeded` rồi chờ template crash**. Effect phải validate response trước khi tạo action. Nếu response hợp đồng có `ok:false` ở HTTP 200, parse function cần xử lý theo đặc tả của API, không chỉ dựa trên status code.

### Kết quả bất đồng bộ không bao giờ là quyền ghi vô điều kiện

Bất kỳ response nào cũng mang về một **đề nghị cập nhật state**. Reducer là chốt cuối cùng so scope, request ID, query và status hiện hành. Điều này càng quan trọng nếu có nguồn không chịu `unsubscribe` hoặc có Effect khác cùng phát action success.

## 17. Unit test reducer: trạng thái đúng và kết quả cũ phải bị bỏ qua

Reducer là hàm thuần; có thể kiểm tra hầu hết quy tắc quan trọng mà **không cần tạo component hoặc HTTP**. Các test dưới đây dùng Jasmine/Jest-style `describe/it/expect` và cùng feature từ mục 5.

### 17.1. Chuẩn bị reducer và scope cố định

~~~typescript
// catalog-search.reducer.spec.ts
import { catalogSearchFeature } from './catalog-search.reducer';
import {
  CatalogSearchActions,
  SearchScope,
} from './catalog-search.actions';

const reducer = catalogSearchFeature.reducer;

const scopeA: SearchScope = {
  tenantId: 'alpha',
  sessionEpoch: 5,
};

const scopeB: SearchScope = {
  tenantId: 'beta',
  sessionEpoch: 6,
};

function initializedFor(scope: SearchScope) {
  return reducer(
    undefined,
    CatalogSearchActions.scopeChanged({ scope })
  );
}

describe('catalogSearchFeature reducer', () => {
  // Các test sau đặt trong describe này.
});
~~~

### 17.2. Requested → Succeeded: không gọi success trước kết quả thật

~~~typescript
it('chuyển loading sang success khi ID/scope/query khớp', () => {
  const initial = initializedFor(scopeA);

  const loading = reducer(
    initial,
    CatalogSearchActions.searchRequested({
      requestId: 'r-1',
      scope: scopeA,
      query: 'angular',
    })
  );

  expect(loading.status).toBe('loading');
  expect(loading.activeRequestId).toBe('r-1');
  expect(loading.items).toEqual([]);
  expect(loading.totalCount).toBeNull();

  const ready = reducer(
    loading,
    CatalogSearchActions.searchSucceeded({
      requestId: 'r-1',
      scope: scopeA,
      query: 'angular',
      items: [
        { id: 'p1', title: 'Angular', version: 2 },
      ],
      totalCount: 1,
    })
  );

  expect(ready.status).toBe('success');
  expect(ready.activeRequestId).toBeNull();
  expect(ready.items[0]?.title).toBe('Angular');
  expect(ready.totalCount).toBe(1);
  expect(ready.failure).toBeNull();
});
~~~

Nếu server trả HTTP 200 với danh sách rỗng, action success vẫn nên là success:

~~~typescript
it('success với mảng rỗng không biến thành failure', () => {
  const loading = reducer(
    initializedFor(scopeA),
    CatalogSearchActions.searchRequested({
      requestId: 'r-empty',
      scope: scopeA,
      query: 'not-found',
    })
  );

  const empty = reducer(
    loading,
    CatalogSearchActions.searchSucceeded({
      requestId: 'r-empty',
      scope: scopeA,
      query: 'not-found',
      items: [],
      totalCount: 0,
    })
  );

  expect(empty.status).toBe('success');
  expect(empty.items).toEqual([]);
  expect(empty.failure).toBeNull();
});
~~~

### 17.3. Failure chỉ gắn với lượt hiện hành

~~~typescript
it('chuyển lỗi 503 thành failure có type và không báo empty', () => {
  const loading = reducer(
    initializedFor(scopeA),
    CatalogSearchActions.searchRequested({
      requestId: 'r-2',
      scope: scopeA,
      query: 'ngrx',
    })
  );

  const failed = reducer(
    loading,
    CatalogSearchActions.searchFailed({
      requestId: 'r-2',
      scope: scopeA,
      query: 'ngrx',
      failure: {
        code: 'server',
        message: 'Dịch vụ không sẵn sàng.',
        retryable: true,
      },
    })
  );

  expect(failed.status).toBe('failure');
  expect(failed.activeRequestId).toBeNull();
  expect(failed.failure?.code).toBe('server');
  expect(failed.items).toEqual([]);
  expect(failed.totalCount).toBeNull();
});
~~~

### 17.4. Success của A không thể ghi đè request B

~~~typescript
it('bỏ qua success của request cũ sau request mới', () => {
  const a = reducer(
    initializedFor(scopeA),
    CatalogSearchActions.searchRequested({
      requestId: 'r-a',
      scope: scopeA,
      query: 'ang',
    })
  );

  const b = reducer(
    a,
    CatalogSearchActions.searchRequested({
      requestId: 'r-b',
      scope: scopeA,
      query: 'angular',
    })
  );

  const staleA = reducer(
    b,
    CatalogSearchActions.searchSucceeded({
      requestId: 'r-a',
      scope: scopeA,
      query: 'ang',
      items: [{ id: 'p-old', title: 'Cũ', version: 1 }],
      totalCount: 1,
    })
  );

  // Không chỉ bằng giá trị: cùng reference vì reducer bỏ qua.
  expect(staleA).toBe(b);
  expect(staleA.activeRequestId).toBe('r-b');
  expect(staleA.items).toEqual([]);
});
~~~

### 17.5. Cancel chỉ hủy đúng request và không đảo ngược success

~~~typescript
it('cancel đúng r-b, rồi bỏ qua result r-b đến muộn', () => {
  const b = reducer(
    initializedFor(scopeA),
    CatalogSearchActions.searchRequested({
      requestId: 'r-b',
      scope: scopeA,
      query: 'angular',
    })
  );

  const wrongCancel = reducer(
    b,
    CatalogSearchActions.searchCancelRequested({
      requestId: 'r-a',
      scope: scopeA,
      reason: 'user',
    })
  );

  expect(wrongCancel).toBe(b);

  const cancelled = reducer(
    b,
    CatalogSearchActions.searchCancelRequested({
      requestId: 'r-b',
      scope: scopeA,
      reason: 'user',
    })
  );

  expect(cancelled.status).toBe('cancelled');
  expect(cancelled.activeRequestId).toBeNull();

  const late = reducer(
    cancelled,
    CatalogSearchActions.searchSucceeded({
      requestId: 'r-b',
      scope: scopeA,
      query: 'angular',
      items: [{ id: 'late', title: 'Late', version: 1 }],
      totalCount: 1,
    })
  );

  expect(late).toBe(cancelled);
  expect(late.items).toEqual([]);
});
~~~

Nếu success đã hoàn tất trước khi nút Cancel được xử lý, reducer đang ở `success`, `activeRequestId=null`, nên Cancel phải bị bỏ qua. Không chuyển một kết quả đã xác nhận thành trạng thái cancelled chỉ vì click đến sau.

### 17.6. Đổi tenant/logout reset và chặn callback cũ

~~~typescript
it('ScopeChanged reset state và từ chối response của phiên cũ', () => {
  const loadingA = reducer(
    initializedFor(scopeA),
    CatalogSearchActions.searchRequested({
      requestId: 'r-10',
      scope: scopeA,
      query: 'private',
    })
  );

  const afterLogout = reducer(
    loadingA,
    CatalogSearchActions.scopeChanged({ scope: null })
  );

  expect(afterLogout.status).toBe('idle');
  expect(afterLogout.items).toEqual([]);
  expect(afterLogout.scope).toBeNull();
  expect(afterLogout.activeRequestId).toBeNull();

  const loggedIntoB = reducer(
    afterLogout,
    CatalogSearchActions.scopeChanged({ scope: scopeB })
  );

  const lateFromA = reducer(
    loggedIntoB,
    CatalogSearchActions.searchSucceeded({
      requestId: 'r-10',
      scope: scopeA,
      query: 'private',
      items: [{ id: 'a', title: 'A', version: 1 }],
      totalCount: 1,
    })
  );

  expect(lateFromA).toBe(loggedIntoB);
  expect(lateFromA.scope).toEqual(scopeB);
});
~~~

Cần thêm test cho trường hợp **cùng tenant nhưng sessionEpoch khác**; vì `sameScope` kiểm tra cả epoch nên result phiên cũ vẫn bị bỏ qua. Test backend authorization độc lập vẫn cần thiết: reducer guard không cấp hay thu hồi quyền phía server.

### 17.7. Requested sai scope không được làm đổi state

~~~typescript
it('không nhận request thuộc scope khác', () => {
  const initial = initializedFor(scopeB);

  const invalidRequest = reducer(
    initial,
    CatalogSearchActions.searchRequested({
      requestId: 'other-tenant',
      scope: scopeA,
      query: 'test',
    })
  );

  expect(invalidRequest).toBe(initial);
});
~~~

Điều này kiểm tra **lớp bảo vệ của reducer**. Effect tương ứng cũng có `withLatestFrom(scope)` để không gửi HTTP nếu action không thuộc phiên đang được xác minh.

## 18. Test Effect + HttpTestingController: HTTP thật sự bị ngừng theo dõi

Reducer test đảm bảo state không bị ghi sai, nhưng **không chứng minh network đã được unsubscribe**. Dùng `HttpTestingController` để kiểm tra hành vi Effect, API response và cancellation của `HttpClient`.

### 18.1. Setup TestBed

~~~typescript
// catalog-search.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  provideStore,
  provideState,
  Store,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { CatalogSearchEffects } from './catalog-search.effects';
import { catalogSearchFeature } from './catalog-search.reducer';
import {
  CatalogSearchActions,
  SearchScope,
} from './catalog-search.actions';

describe('CatalogSearchEffects', () => {
  const scope: SearchScope = {
    tenantId: 'alpha',
    sessionEpoch: 12,
  };

  let store: Store;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideState(catalogSearchFeature),
        provideEffects(CatalogSearchEffects),
      ],
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);

    store.dispatch(CatalogSearchActions.scopeChanged({ scope }));
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các it(...) sau đặt trong describe này.
});
~~~

Các test giả định Angular/NgRx versions hỗ trợ `provideStore`, `provideState` và `provideEffects`. Với dự án NgModule/NgRx cũ, cần thay provider setup theo API phiên bản đang dùng, nhưng **các bất biến về action/reducer/cancellation không đổi**. Nếu runner xử lý Effect scheduling bất đồng bộ, dùng test scheduler/fixture settle theo phiên bản tương ứng thay vì `sleep` theo đồng hồ thật.

### 18.2. Success, loading và payload được validate

~~~typescript
it('SearchRequested -> GET -> SearchSucceeded đúng request', () => {
  store.dispatch(CatalogSearchActions.searchRequested({
    requestId: 'req-1',
    scope,
    query: 'angular',
  }));

  const pending = http.expectOne((req) =>
    req.method === 'GET'
    && req.url === '/api/tenants/alpha/catalog/search'
    && req.params.get('q') === 'angular'
  );

  expect(
    store.selectSignal(catalogSearchFeature.selectStatus)()
  ).toBe('loading');

  pending.flush({
    items: [
      { id: 'p1', title: 'Angular', version: 3 },
    ],
    totalCount: 1,
  });

  expect(
    store.selectSignal(catalogSearchFeature.selectStatus)()
  ).toBe('success');

  expect(
    store.selectSignal(catalogSearchFeature.selectItems)()
  ).toEqual([
    { id: 'p1', title: 'Angular', version: 3 },
  ]);
});
~~~

Nếu HTTP 200 trả `{items:'not-an-array'}`, `parseSearchResponse` ném `InvalidSearchResponseError` và `catchError` chuyển thành `SearchFailed` với `badResponse`. Điều này cần test riêng nếu backend contract có rủi ro thay đổi.

### 18.3. CancelRequested hủy GET đúng ID

~~~typescript
it('cancel GET hiện hành và chuyển state thành cancelled', () => {
  store.dispatch(CatalogSearchActions.searchRequested({
    requestId: 'req-cancel',
    scope,
    query: 'rxjs',
  }));

  const pending = http.expectOne((req) =>
    req.params.get('q') === 'rxjs'
  );

  expect(pending.cancelled).toBeFalse();

  store.dispatch(CatalogSearchActions.searchCancelRequested({
    requestId: 'req-cancel',
    scope,
    reason: 'user',
  }));

  expect(pending.cancelled).toBeTrue();

  expect(
    store.selectSignal(catalogSearchFeature.selectStatus)()
  ).toBe('cancelled');
});
~~~

**Không cố `flush` một `TestRequest` đã được hủy.** Mock HTTP có thể báo lỗi khi flush request cancelled. Trong test này, `pending.cancelled===true` chính là điều muốn kiểm tra; `ignoreCancelled:true` ở `afterEach` là có chủ đích. Nếu cần test action cũ vẫn cố dispatch sau cancel, **unit test reducer** ở mục 17.5 chính xác hơn.

### 18.4. SearchRequested mới hủy GET cũ, không làm B cancelled

~~~typescript
it('request B thay request A bằng switchMap', () => {
  store.dispatch(CatalogSearchActions.searchRequested({
    requestId: 'req-a',
    scope,
    query: 'ang',
  }));

  const pendingA = http.expectOne((req) =>
    req.params.get('q') === 'ang'
  );

  store.dispatch(CatalogSearchActions.searchRequested({
    requestId: 'req-b',
    scope,
    query: 'angular',
  }));

  expect(pendingA.cancelled).toBeTrue();

  const pendingB = http.expectOne((req) =>
    req.params.get('q') === 'angular'
  );

  expect(
    store.selectSignal(
      catalogSearchFeature.selectActiveRequestId
    )()
  ).toBe('req-b');

  pendingB.flush({ items: [], totalCount: 0 });

  expect(
    store.selectSignal(catalogSearchFeature.selectStatus)()
  ).toBe('success');

  expect(
    store.selectSignal(catalogSearchFeature.selectItems)()
  ).toEqual([]);
});
~~~

Bảng transition cho thấy `req-a` **không cần** một CancelRequested để B tiếp tục. `switchMap` dọn inner A, action B đã cập nhật active ID trong reducer, và success B được chấp nhận.

### 18.5. HTTP 503 trở thành failure và cho thử lại

~~~typescript
it('lỗi 503 tạo failure với code server', () => {
  store.dispatch(CatalogSearchActions.searchRequested({
    requestId: 'req-fail',
    scope,
    query: 'ngrx',
  }));

  const pending = http.expectOne((req) =>
    req.params.get('q') === 'ngrx'
  );

  pending.flush(
    { message: 'Service unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(
    store.selectSignal(catalogSearchFeature.selectStatus)()
  ).toBe('failure');

  const failure = store.selectSignal(
    catalogSearchFeature.selectFailure
  )();

  expect(failure?.code).toBe('server');
  expect(failure?.retryable).toBeTrue();

  // Retry phát ID mới, không tái dùng req-fail.
  store.dispatch(CatalogSearchActions.searchRequested({
    requestId: 'req-retry',
    scope,
    query: 'ngrx',
  }));

  http.expectOne((req) =>
    req.params.get('q') === 'ngrx'
  ).flush({ items: [], totalCount: 0 });

  expect(
    store.selectSignal(catalogSearchFeature.selectStatus)()
  ).toBe('success');
});
~~~

`catchError` nằm trong inner HTTP của `switchMap`, nên lỗi GET A không làm Effect ngừng lắng nghe các request B về sau.

### 18.6. ScopeChanged hủy GET và reset dữ liệu riêng tư

~~~typescript
it('đổi scope hủy request A và reset Store', () => {
  store.dispatch(CatalogSearchActions.searchRequested({
    requestId: 'req-private',
    scope,
    query: 'secret',
  }));

  const pending = http.expectOne((req) =>
    req.params.get('q') === 'secret'
  );

  store.dispatch(CatalogSearchActions.scopeChanged({
    scope: null,
  }));

  expect(pending.cancelled).toBeTrue();

  expect(
    store.selectSignal(catalogSearchFeature.selectStatus)()
  ).toBe('idle');
  expect(
    store.selectSignal(catalogSearchFeature.selectItems)()
  ).toEqual([]);
  expect(
    store.selectSignal(catalogSearchFeature.selectScope)()
  ).toBeNull();
});
~~~

Test giả định auth coordinator dispatch `ScopeChanged(null)` đúng lúc logout. Đây là kiểm thử **client isolation**; quyền truy cập backend cần kiểm thử API riêng.

### 18.7. Khi nào không dùng ignoreCancelled?

Trong các test không chủ động hủy request, gọi `http.verify()` mặc định để phát hiện request bị bỏ quên. `http.verify({ignoreCancelled:true})` trong setup ở đây phục vụ những test có huỷ chủ đích; một suite thực có thể tách nhóm test cancel và nhóm test success/failure để dùng strict verify khác nhau. Không dùng lựa chọn này nhằm che một sai sót teardown.

## 19. Tình huống nâng cao: cancel, cache, nhiều consumer và thao tác ghi

### 19.1. Cùng query không có nghĩa cùng request

~~~text
Request r1: query="angular", tenant="alpha", sessionEpoch=10
Request r2: query="angular", tenant="alpha", sessionEpoch=10

r2 có thể là một lần Refresh mới.
Nếu r1 đến muộn, reducer không được cập nhật state đang chờ r2.
~~~

Chỉ so query là không đủ. Ngược lại, nếu sản phẩm phải tải **nhiều tab độc lập đồng thời**, mô hình một `activeRequestId` cho toàn feature cũng không đủ: cần state keyed theo tab/query/scope hoặc mỗi feature instance có một owner riêng.

### 19.2. Hai consumer đọc Store không nhất thiết cần hai GET

Component header và component list có thể cùng đọc `selectSearchVm` bằng `Store.selectSignal` hoặc `AsyncPipe`. Một selector đọc state **không tự phát HTTP**; request nằm trong Effect lắng nghe `SearchRequested`.

Nhưng nếu cả hai component đều dispatch `SearchRequested` khi khởi tạo, Effect có thể thấy hai yêu cầu. Đây là bài toán **ownership của intent**, có thể giải quyết bằng facade/feature coordinator, kiểm tra cache hoặc điều kiện chỉ khởi tải một lần. Không dùng `shareReplay` như một giải pháp thay thế việc xác định người có quyền phát request.

### 19.3. Cache kết quả riêng tư cần key theo phiên

Cache keyed chỉ bằng `q='angular'` có thể không phù hợp nếu API trả kết quả khác theo tenant hoặc quyền. Query key nên xét các trường ảnh hưởng kết quả: normalized query, filters, page, sort, locale, tenant và session/authorization policy. Khi logout hoặc đổi tenant, phải reset/invalidate private cache. `shareReplay` không tự hiểu ranh giới đăng xuất.

### 19.4. Hủy một request ghi có thể để lại kết quả chưa xác định

~~~text
t=0   SubmitRequested(cmd-1)
t=40  POST /orders được gửi
t=60  User đóng màn hình -> client unsubscribe
t=80  Backend commit đơn thành công
t=130 Client không có callback HTTP success
~~~

Ở đây client **không biết chắc** đơn đã được tạo hay chưa. Nếu báo “chưa gửi đơn” rồi tự động retry POST không có idempotency, hệ thống có thể tạo trùng.

Thiết kế an toàn hơn: cấp `commandId`/idempotency key theo hợp đồng API; backend kiểm soát thực thi idempotent; UI biểu diễn `pending/unknown` khi mất kết nối; sau đó đối chiếu trạng thái bằng GET. Chỉ công bố kết quả đã hoàn thành khi có bằng chứng từ backend.

### 19.5. Hủy job trên server là workflow có xác nhận

Với API tạo báo cáo trả `202 Accepted` và API cancel cũng trả `202 Accepted`, trạng thái phía client không thể nhảy thẳng từ `running` sang `cancelled` chỉ vì nút Hủy được bấm. `202` thường nghĩa là **server đã tiếp nhận yêu cầu**, không đảm bảo công việc đã hoàn thành hoặc đã hủy.

~~~text
ReportCancelRequested  -> lệnh hủy được gửi
ReportCancelAccepted   -> server đã nhận yêu cầu
ReportStatusReceived   -> server báo "cancelling"
ReportStatusReceived   -> server báo "cancelled" hoặc "completed"
~~~

Nếu job hoàn thành trước lúc cancel, backend có thể trả `completed`. Reducer phải phản ánh kết quả đó, dù người dùng đã yêu cầu hủy.

### 19.6. Bảo mật không thể do reducer đảm nhiệm một mình

`requestId`, `scope` và `sessionEpoch` là hàng rào **tính nhất quán phía client**, không phải quyền truy cập thực sự. Mỗi endpoint backend vẫn phải xác thực credential và tenant membership. Khi session đổi, áp dụng đồng thời reset Store, hủy request cũ và guard late action. Không đưa token, dữ liệu khách hàng hoặc query nhạy cảm vào log analytics chỉ để debug.

## 20. Bài thực hành: thiết kế chu kỳ tải và hủy cho trung tâm hỗ trợ

Có hai workflow độc lập trong cùng ứng dụng Angular:

**A — Tìm phiếu hỗ trợ:**

- User đã xác minh thuộc `tenantId='alpha'`, `sessionEpoch=8`.
- `GET /api/tenants/alpha/tickets?q=<query>&page=<page>` trả `{items:Ticket[],totalCount:number}`.
- Người dùng nhập từ khóa, chọn trang rồi nhấn Tìm; chỉ kết quả GET mới nhất được phép cập nhật.
- HTTP 200 với `items=[]` là success rỗng; HTTP 503 là failure.
- Nút **Dừng tìm** chỉ yêu cầu **client ngừng theo dõi GET đang pending**.
- Logout/đổi tenant xóa dữ liệu cũ và ngăn callback đến muộn.

**B — Tạo báo cáo trên server:**

- `POST /api/reports` trả `202 Accepted {jobId}`.
- Người dùng bấm **Yêu cầu dừng** sau khi job chạy.
- `POST /api/reports/:jobId/cancel` trả `202 Accepted` nếu đã nhận yêu cầu.
- `GET /api/reports/:jobId` cuối cùng xác nhận job `completed` hoặc `cancelled`.
- User bấm Hủy không được xem như bằng chứng job thật sự dừng.

### Phần A — Thiết kế actions và state

Hãy định nghĩa typed actions `TicketSearchRequested`, `TicketSearchSucceeded`, `TicketSearchFailed`, `TicketSearchCancelRequested` và `ScopeChanged`. Mỗi action response cần giữ `requestId`, `scope`, `query` và `page` theo hợp đồng API. State tối thiểu phải biểu diễn loading, dữ liệu đã xác nhận, failure và cancelled. Thiết kế reducer **từ chối** action của request hoặc phiên cũ.

Đối với workflow B, xác định sự khác nhau giữa `ReportCancelRequested`, `ReportCancelAccepted` và `ReportCancelledConfirmed`. Nếu server trả job completed, reducer sẽ cập nhật status thế nào?

### Phần B — Phân tích timeline

| Mốc | Sự kiện |
|---|---|
| t=0 ms | Scope Alpha epoch 8; `Requested(r1,q='ang',page=1)` |
| t=40 ms | `Requested(r2,q='angular',page=1)` |
| t=70 ms | Một callback cũ `Succeeded(r1)` vẫn cố dispatch |
| t=90 ms | Người dùng `CancelRequested(r2)` |
| t=110 ms | Một callback cũ `Failed(r2)` vẫn cố dispatch |
| t=150 ms | `Requested(r3,q='ngrx',page=2)` |
| t=210 ms | `Succeeded(r3,items=[],totalCount=0)` |
| t=250 ms | User logout: `ScopeChanged(null)` |
| t=290 ms | Callback cũ cố phát `Succeeded(r3)` |

**Câu hỏi:**

1. Sau t=40 ms, request nào là active? `switchMap` phải làm gì với GET cũ?
2. Tại t=70 ms, reducer có được ghi `Succeeded(r1)` vào state mới không?
3. Tại t=90 ms, `cancelled` biểu thị điều gì; nó có bằng chứng server chưa nhận GET không?
4. Tại t=110 ms, failure r2 có được thay cancelled thành failure không?
5. Tại t=210 ms, status chính xác là `success` hay `failure`?
6. Tại t=250 ms, phải reset những trường nào?
7. Tại t=290 ms, vì sao `requestId` và `sessionEpoch` cùng quan trọng?
8. Cùng query `'ngrx'` nếu user bấm Refresh tạo r4, callback r3 có được ghi state r4 không?

### Phần C — Chọn toán tử cho từng loại thao tác

1. Với GET search latest-only, chọn `switchMap` hay `concatMap`?
2. Với POST tạo report, dùng `exhaustMap` để bỏ double-submit có hợp lý? Reducer phải làm gì nếu action thứ hai bị bỏ?
3. Với bản nháp cần lưu lần lượt, `concatMap` có lợi ích nào và vẫn thiếu bảo đảm gì từ server?
4. Dùng `switchMap` cho POST rồi unsubscribe có bảo đảm POST cũ chưa commit không?
5. Nhận `202 Accepted` cho API cancel report có được lập tức đánh dấu `cancelled` không?

### Phần D — Kiểm thử

Đề xuất test cho tám yêu cầu sau: Requested → loading; Success với danh sách rỗng; HTTP 503 → typed failure; response cũ sau request mới; Cancel đúng ID và kết quả sau cancel bị bỏ qua; ScopeChanged reset state; `HttpTestingController` xác nhận request A bị canceled khi B đến; job cancel 202 chỉ vào trạng thái “đã yêu cầu hủy”.

### Hướng dẫn tự đối chiếu

- **t=0:** `loading(r1)`. **t=40:** `loading(r2)`; Effect có thể unsubscribe GET r1.
- **t=70:** Succeeded(r1) bị reducer bỏ qua vì ID không còn active; giữ `loading(r2)`.
- **t=90:** CancelRequested đúng r2 → `cancelled`, active ID null; Effect ngừng theo dõi GET r2. Điều đó không chứng minh backend chưa từng nhận GET.
- **t=110:** Failed(r2) bị bỏ qua vì state không còn loading.
- **t=150:** `loading(r3)`; nếu API có page, **page cũng phải thuộc query identity**, không được chỉ so từ khóa như ví dụ đơn giản mục 5.
- **t=210:** `success` với `items=[]` và `totalCount=0`; đây là dữ liệu server trả thành công.
- **t=250:** `idle(scope=null)`, xóa private items, failure, totalCount, active ID và state phiên cũ.
- **t=290:** success thuộc scope/session trước bị từ chối.
- **Refresh r4:** r3 không thể ghi r4 dù cùng query, vì request ID khác.
- **POST tạo job:** `exhaustMap` chỉ phù hợp nếu cả command boundary/reducer biết bỏ lượt mới khi đang pending; backend vẫn cần idempotency nếu thao tác có thể retry.
- **Cancel server job:** 202 chỉ là accepted; nếu server sau đó báo completed, reducer không được bịa ra cancelled.

**Điểm mấu chốt của bài thực hành:** một action có ý nghĩa chính xác cho **tình huống cụ thể**, còn một status chỉ được cập nhật khi reducer có đủ thông tin chứng minh transition đó hợp lệ.

## 21. Bảng lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Nút Hủy làm dữ liệu thành success rỗng | Cancel bị biến thành `Succeeded(items=[])` | Tạo trạng thái cancelled/idle riêng |
| GET A trả sau B và ghi đè B | Reducer không có request identity | `requestId/scope/query` guard |
| Cancel A lại hủy B | Cancel không mang ID hoặc Effect không lọc đúng | `takeUntil` theo ID và scope |
| User B còn thấy dữ liệu user A | Unsubscribe nhưng không reset Store | ScopeChanged reset + session guard |
| Effect vẫn gửi GET cho tenant cũ | Reducer từ chối nhưng Effect chưa gate HTTP | `withLatestFrom(selectScope)` và filter |
| Spinner không tắt khi HTTP lỗi | Inner HTTP không chuyển error sang action | `catchError` trong inner, `SearchFailed` |
| HTTP 200 payload sai làm view crash | Tin generic `http.get<T>` là runtime validation | Parse schema trước Succeeded |
| HTTP 503 hiển thị “Không có kết quả” | Chuyển lỗi thành `[]` | Typed failure riêng với empty success |
| Bấm Retry mà GET không chạy mới | Tái dùng ID hoặc không phát Requested | Cấp ID mới cho retry |
| Hai component đồng thời tạo hai GET | Nhiều nơi cùng dispatch khởi tải | Xác định command owner/dedup |
| ExhaustMap bỏ B nhưng UI loading B mãi | Reducer vẫn nhận action B | Đồng nhất chính sách bỏ attempt |
| ConcatMap khiến tìm kiếm chậm | Xếp hàng mọi query | SwitchMap cho latest-only GET |
| SwitchMap “hủy” thanh toán nhưng server vẫn commit | Nhầm unsubscribe với rollback | API idempotency + reconciliation |
| API cancel job 202 nhưng UI báo đã hủy | Coi accepted là terminal | Cần server-confirmed status |
| Cancel sau success xóa dữ liệu đã tải | Reducer không kiểm tra active/status | Cancel chỉ hợp lệ ở loading |
| Cùng query nhưng response cũ vẫn lọt | Chỉ so query, không so requestId | Mỗi lượt ID duy nhất |
| Failure A tắt loading B | Failure không guard như Success | So khớp ID/scope/query |
| Scope đổi không làm query result đổi | Thiếu scope trong query identity | Scope + request guard |
| Reducer tự tạo ID bằng Date.now | Mất tính thuần/replay | Cấp ID ở boundary, đưa vào action |
| Signal template không cập nhật | Reducer mutate object/selector sai | Immutable state + selector đúng |
| 401 bị retry vô hạn | Retry không phân loại lỗi | Auth flow riêng, retry có giới hạn |
| Promise cũ vẫn làm hỏng state | Side effect không chịu cancel | Bỏ side effect và guard reducer |
| Nhiều component cùng cấp ID '1' | Bộ đếm riêng từng component | ID factory chung/unique ID |
| GET cũ chưa hủy trong lúc debounce | Debounce trước switchMap | Hiểu timing, che stale view/cancel sớm |

Để debug, hãy theo dõi chuỗi `Requested → HTTP → Succeeded/Failed` bằng ID không nhạy cảm. Không log access token, nội dung phiếu cá nhân hoặc query có PII tùy tiện. Kiểm tra reducer trace và HTTP teardown **riêng**, vì một state đúng chưa chắc chứng minh network đã hủy.

## 22. Checklist trước khi bàn giao feature

- [ ] Actions phân biệt rõ Request, Success, Failure, CancelRequested?
- [ ] Đã xác định “cancel” là ngừng chờ GET ở client hay hủy job server cần xác nhận?
- [ ] Có request ID duy nhất cho mỗi lượt, không sinh trong reducer?
- [ ] Scope user/tenant/session và query identity đủ để ngăn response cũ?
- [ ] Reducer từ chối Success/Failure không đúng ID/scope/query/status?
- [ ] State có idle/loading/success/failure/cancelled hoặc mô hình nghiệp vụ tương đương?
- [ ] Empty success khác biệt với error và cancelled?
- [ ] Reducer thuần, bất biến, không có HTTP/subscription?
- [ ] ScopeChanged reset private data và active request khi logout?
- [ ] Effect không phát HTTP cho action sai scope?
- [ ] HttpClient response được parse/validate trước khi phát Succeeded?
- [ ] HTTP error được phân loại, không giả thành danh sách rỗng?
- [ ] CatchError được đặt trong inner để Effect còn nhận request sau lỗi?
- [ ] SwitchMap chỉ dùng cho latest-only, có chính sách khác cho POST/PATCH?
- [ ] Cancel chỉ unsubscribe đúng ID/scope, không hủy request mới?
- [ ] Đổi session hủy GET và reset Store; không coi unsubscribe là reset dữ liệu?
- [ ] Retry có ID mới, backoff giới hạn, không retry mù 401/403?
- [ ] Debounce và thời điểm cancel đã được phân tích theo thứ tự toán tử?
- [ ] Job server có phân biệt CancelRequested, Accepted và server-confirmed Cancelled?
- [ ] POST/PATCH có chiến lược version/idempotency/reconciliation khi cần?
- [ ] Component dispatch intent và đọc selector; không tự copy Store sang writable khác?
- [ ] Tests bao phủ các transition dương và đặc biệt **stale actions phải bị bỏ qua**?
- [ ] Tests HttpTestingController bao phủ HTTP cancel, failure và scope change?
- [ ] Backend xác thực quyền; frontend reducer guard không được coi là authorization?

**Ghi nhớ:** `Requested` biểu diễn **ý định**, `Succeeded/Failed` biểu diễn **kết quả của lượt còn hợp lệ**, còn `CancelRequested` biểu diễn **mong muốn dừng theo hợp đồng nghiệp vụ**. `switchMap/takeUntil` điều phối subscription; reducer có `requestId/scope/query` bảo vệ tính đúng của Store; backend xác nhận trạng thái nghiệp vụ thật, đặc biệt với thao tác ghi và job dài. Cùng một cấu trúc action/reducer rõ ràng giúp Angular Signals, RxJS và NgRx cộng tác mà không tạo kết quả ảo do request cũ đến muộn.

### Tài liệu tham khảo

- [NgRx — Actions](https://ngrx.io/guide/store/actions)
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Store testing](https://ngrx.io/guide/store/testing)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — takeUntilDestroyed](https://angular.dev/ecosystem/rxjs-interop/take-until-destroyed)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap)
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap)
- [RxJS — retry](https://rxjs.dev/api/operators/retry)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)
- [MDN — HTTP 202 Accepted](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/202)
- [MDN — HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409)









