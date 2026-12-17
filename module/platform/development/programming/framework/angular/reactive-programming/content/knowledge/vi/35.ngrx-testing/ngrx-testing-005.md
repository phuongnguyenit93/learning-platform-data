# Kiểm tra success, failure, cancel và retry

Một trang Angular có nút **Tìm khóa học**. Người dùng gửi từ khóa `angular`, request GET bắt đầu và UI hiển thị trạng thái tải. Sau đó có bốn nhánh quan trọng:

- **Success:** server trả danh sách khóa học; UI hiển thị các bản ghi thuộc đúng từ khóa.
- **Failure:** server trả HTTP 503 hoặc mất mạng; UI thông báo lỗi, không giả vờ rằng “không có dữ liệu”.
- **Cancel:** người dùng bấm Hủy, đổi ngữ cảnh hoặc nhập một query mới; request không còn cần thiết phải được unsubscribe và kết quả cũ không được phép cập nhật Store.
- **Retry:** sau khi lỗi hoặc đã hủy, người dùng gửi lại **cùng query**; một GET mới phải được thực hiện, ngay cả khi giá trị query không đổi.

Một bộ kiểm thử chỉ kiểm kết quả `courses.length > 0` sau thành công sẽ không phát hiện các lỗi như: request A bị trả chậm ghi đè B, `catchError` làm Effect ngừng hoạt động sau lỗi đầu, nút Hủy chỉ đổi nhãn nhưng HTTP vẫn tải, hoặc `distinctUntilChanged` vô tình chặn Retry cùng query. Bài này thiết kế test kiểm **hợp đồng hành vi** từ action đến reducer, Effect và HTTP.

Bài thuộc chương **Kiểm thử NgRx** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun tập trung vào tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Những ví dụ dưới dùng NgRx Store/Effects làm tuyến chính, kết hợp Angular `HttpTestingController`, `Store.selectSignal` và RxJS `TestScheduler`.

**Phạm vi:** ví dụ TypeScript định hướng Angular standalone, NgRx và RxJS hiện đại. API `/api/tenants/:tenantId/courses` và dữ liệu `Course` là dữ liệu giả lập cho học tập; server vẫn phải xác thực user và kiểm quyền trên mọi request. Các đoạn mã nằm trong các tệp minh họa cùng một feature (không phải yêu cầu thực sự tạo thêm file khi làm bài học). Khi triển khai, xác nhận phiên bản Angular/NgRx/RxJS và test runner của dự án; phần test dùng cú pháp Jasmine `describe/it/expect`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **hợp đồng đầu vào/đầu ra** cho bốn nhánh `success`, `failure`, `cancel` và `retry` trước khi viết tests.
2. Phân biệt `idle`, `loading`, `ready`, `empty`, `error` và `cancelled`; hiểu vì sao `items=[]` không đủ đại diện trạng thái.
3. Viết **reducer unit tests** kiểm request token, query và context/epoch, kể cả khi action success/failure đến muộn.
4. Viết **Effects integration tests** với `provideStore`, `provideEffects`, `provideHttpClientTesting` và `HttpTestingController`.
5. Giữ HTTP pending để assert loading, dùng `flush` cho thành công hoặc lỗi backend, dùng `error` cho lỗi mạng, kiểm `TestRequest.cancelled` khi hủy.
6. Chứng minh **Retry cùng query vẫn gửi GET mới** và Effect tiếp tục nghe command sau failure/cancel.
7. Kiểm latest-wins: khi request B đến trong lúc A pending, A phải bị unsubscribe và không ghi đè B.
8. Kiểm hủy khi logout/đổi tenant, đồng thời biết giới hạn của cancellation phía client và nhu cầu bảo vệ state bằng identity guard.
9. Phân biệt **manual retry** với RxJS `retry({count,delay})`, xây kiểm thử có giới hạn về attempts/backoff và khả năng Cancel khi đang chờ.
10. Dùng `TestScheduler`/`provideMockActions` khi cần test Effect thuần theo timeline, không thay thế các test HTTP wiring và state transitions.
11. Phân biệt NgRx Global Store, NgRx SignalStore và tín hiệu Angular khi xác định owner của request và điểm kiểm thử.
12. Thiết kế test regression có khả năng phát hiện mutation sai operator mà vẫn chịu được refactor hợp lệ.

## 2. Mô hình hành vi: một command, nhiều kết cục

### 2.1. State machine của trang

```text
                     search(query hợp lệ)
             +--------------------------------+
             |                                v
          [idle]                           [loading]
             ^                            /   |    \
             |                   GET 200 /    |     \ GET error
             |                          v     |      v
         clear/logout              [ready/empty]  [error]
             ^                          |           |
             |                          +-----+-----+
             |                                |
             |                     retry/search(query)
             |                                v
             +---------------------------- [loading]
                                              |
                               user cancel -->[cancelled]
                                              |
                                          retry/search
                                              v
                                           [loading]
```

**Định nghĩa theo sản phẩm:**

| Phase | Ý nghĩa | `items` | Có GET đang active? |
| --- | --- | --- | --- |
| `idle` | Chưa có yêu cầu hợp lệ hoặc vừa clear phiên | `[]` | Không |
| `loading` | Một GET hợp lệ đang đợi response | `[]` trong mẫu | Có |
| `ready` | GET trả ít nhất một Course | Danh sách canonical | Không |
| `empty` | GET 200 trả `[]` | `[]` | Không |
| `error` | HTTP/network/validation lỗi | `[]` trong mẫu | Không |
| `cancelled` | Yêu cầu hiện hành bị hủy chủ động | `[]` | Không |

Trong ví dụ này, query mới xóa `items` cũ để tránh ghép dữ liệu query A với nhãn query B. Nếu sản phẩm muốn stale-while-revalidate, phải bổ sung `previousItems`, `previousQuery` và nhãn freshness rõ ràng; không tự coi mảng cũ là kết quả của query mới.

### 2.2. Bảng Given–When–Then — căn cứ để viết tests

| Mã | Given | When | Then |
| --- | --- | --- | --- |
| **T1** | Chưa có ngữ cảnh hợp lệ | Dispatch search | Không HTTP, Store không vào loading |
| **T2** | Context hợp lệ, không request | Search `angular` | `loading`, một GET đúng URL/query |
| **T3** | GET `angular` pending | Flush 200 có Course | `ready`, items đúng, clear pending/error |
| **T4** | GET pending | Flush 200 `[]` | `empty`, không đánh đồng failure |
| **T5** | GET pending | Flush 503 | `error`, message an toàn, không có items |
| **T6** | GET A lỗi | Retry cùng query A | Một GET **mới**, state quay lại loading |
| **T7** | GET A pending | Search query B | A bị hủy; B mới active; chỉ B được commit |
| **T8** | GET pending | Cancel | Client unsubscribes GET; phase cancelled |
| **T9** | Đã cancelled | Retry cùng query | GET mới chạy, không bị chặn |
| **T10** | GET pending | Query thành whitespace | A bị hủy; state về idle, không gửi GET rỗng |
| **T11** | Request user A pending | Logout/chuyển tenant B | Cache A reset, GET A hủy; result cũ không commit |
| **T12** | HTTP A hủy nhưng callback khác đến muộn | Dispatch stale success/failure action | Reducer bỏ action, giữ state hiện hành |
| **T13** | GET lỗi 401/403/429/0 | Flush/error tương ứng | State error với message phù hợp; Retry theo policy |
| **T14** | Component bị destroy | Có HTTP do owner đó sở hữu | Subscription được cleanup đúng scope |

Từ bảng này suy ra ít nhất **ba tầng kiểm thử**:

1. **Reducer:** action đến thì state chấp nhận hay từ chối? Có mutate input hoặc nhận result cũ không?
2. **Effect + HttpClient:** action tạo đúng HTTP? A có bị unsubscribe? 503 có map đúng sang action failure? Retry có tạo GET mới?
3. **Component/Signals:** trạng thái mà người dùng thấy có đồng bộ với Store không? Khi component có quyền sở hữu subscription, destroy có cleanup không?

Không ép mọi test kiểm đủ ba tầng. Mỗi test phải đặt assertions ở **ranh giới phù hợp** để vừa nhanh vừa phát hiện đúng lỗi.

### 2.3. Thống nhất nghĩa của “Cancel”

Trong bài, Cancel có hai hiệu ứng cần kiểm **độc lập**:

- **State transition:** reducer bỏ `activeRequestId`, chuyển `phase='cancelled'`. Nếu result cũ xuất hiện, reducer từ chối.
- **Subscription teardown:** Effect phát `takeUntil` hoặc dùng `switchMap` để unsubscribe inner HTTP còn pending.

`TestRequest.cancelled===true` xác minh teardown phía client; không chứng minh backend đã ngừng xử lý hoặc rollback transaction. Với GET, unsubscribe thường tránh đợi kết quả không cần thiết. Với POST/PATCH, server có thể đã commit dù client ngừng chờ; chính sách hủy mutation khác hoàn toàn.

### 2.4. Manual Retry và retry tự động khác nhau

**Manual Retry** là người dùng bấm nút, tạo `searchRequested` mới và **request ID mới**, kể cả cùng query. **Automatic retry** như `retry({count:2,delay:...})` tự thực hiện thêm attempts trong **một command**. Cần test số attempts và cancellation khác nhau.

```text
Manual:
  request #1 -> 503 -> phase error
  button Retry -> request #2 -> 200 -> phase ready

Automatic:
  command #1 -> HTTP attempt 1 fails
             -> wait backoff
             -> HTTP attempt 2 fails
             -> wait backoff
             -> HTTP attempt 3 succeeds
  -> command #1 completes as ready
```

Không áp automatic retry vô hạn cho POST/PATCH không idempotent. Những ví dụ chính chỉ dùng **manual Retry** để test minh bạch một request cho mỗi command; automatic retry là biến thể riêng ở mục sau.

## 3. Mô hình Course, context và request identity

### 3.1. Kiểu dữ liệu và ngữ cảnh

Tệp `course.model.ts`:

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
}

export interface CourseContext {
  readonly tenantId: string;
  readonly userId: string;
  readonly permissionScope: string;
}

// Key dùng để đối chiếu local state, KHÔNG phải credential.
export function contextKey(context: CourseContext): string {
  return JSON.stringify([
    context.tenantId,
    context.userId,
    context.permissionScope
  ]);
}

export function normalizeQuery(value: string): string {
  return value.trim();
}
```

Đừng nhúng access token vào cache/request key vì token có thể lọt vào log và Devtools. Backend phải suy ra danh tính từ phiên/token đã xác thực, kiểm user có quyền trong tenant đích; truyền `tenantId` trên URL **không tự bảo đảm quyền**.

### 3.2. Vì sao cần `requestId` và `epoch`?

`requestId` phân biệt **hai lần tìm kiếm** trong cùng context, kể cả chúng có query giống nhau. `epoch` đánh dấu **thế hệ context**: khi logout/đổi tenant, epoch tăng và mọi action success/failure từ phiên cũ không hợp lệ.

```text
epoch 3, request 101, q=angular: GET A bắt đầu
epoch 3, request 102, q=rxjs:    B thay A
epoch 4: context chuyển sang user/tenant khác
epoch 4, request 103, q=angular: GET C bắt đầu

response A (epoch 3) đến muộn => KHÔNG ĐƯỢC COMMIT
response B (epoch 3) đến muộn => KHÔNG ĐƯỢC COMMIT
response C (epoch 4) đúng identity => CÓ THỂ COMMIT
```

Mỗi action kết quả phải mang `contextKey` và `epoch` **được chụp lúc request bắt đầu**, không đọc context hiện tại khi response tới rồi “gắn nhãn” cho kết quả cũ.

### 3.3. State shape

Tệp `course-search.state.ts`:

```ts
import type { Course, CourseContext } from './course.model';

export type SearchPhase =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'empty'
  | 'error'
  | 'cancelled';

export interface CourseSearchState {
  readonly context: CourseContext | null;
  readonly epoch: number;
  readonly query: string;
  readonly phase: SearchPhase;
  readonly items: ReadonlyArray<Course>;
  readonly error: string | null;
  readonly activeRequestId: number | null;
}

export function emptySearchState(
  context: CourseContext | null,
  epoch: number
): CourseSearchState {
  return {
    context,
    epoch,
    query: '',
    phase: 'idle',
    items: [],
    error: null,
    activeRequestId: null
  };
}

export const initialSearchState =
  emptySearchState(null, 0);
```

**Bất biến:**

- `phase==='loading'` chỉ khi `activeRequestId!==null`.
- Mỗi phase terminal `ready/empty/error/cancelled/idle` có `activeRequestId===null`.
- `ready` có ít nhất một item; `empty` không có item; `error` có message an toàn.
- Sau logout, `context===null` và `items===[]` ngay, không đợi HTTP.
- Khi response mang epoch/requestID/context không khớp, reducer trả **chính state hiện tại**, không sửa nội dung cũ.

Trong bài, một số assert kiểm state trước/sau `flush` để phát hiện tình trạng loading sai; những bất biến này giúp test không chỉ nhìn UI cuối cùng.

## 4. NgRx actions: sự kiện chứ không phải tên operator

Tệp `course-search.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';
import type { Course, CourseContext } from './course.model';

export const contextSelected = createAction(
  '[Session] Course Context Selected',
  props<{ context: CourseContext }>()
);

export const sessionCleared = createAction(
  '[Session] Cleared'
);

export const searchRequested = createAction(
  '[Course Search] Requested',
  props<{ requestId: number; query: string }>()
);

export const searchSucceeded = createAction(
  '[Courses API] Search Succeeded',
  props<{
    requestId: number;
    query: string;
    epoch: number;
    contextKey: string;
    courses: ReadonlyArray<Course>;
  }>()
);

export const searchFailed = createAction(
  '[Courses API] Search Failed',
  props<{
    requestId: number;
    query: string;
    epoch: number;
    contextKey: string;
    message: string;
  }>()
);

export const searchCancelled = createAction(
  '[Course Search] Cancelled'
);
```

Những action mô tả **điều xảy ra**:

- `searchRequested`: một lệnh tìm kiếm mới, mỗi lần có `requestId` mới.
- `searchSucceeded` và `searchFailed`: kết quả thuộc request và context **đã chụp lúc gọi API**.
- `searchCancelled`: yêu cầu hủy request đang active, **không phải** câu trả lời server rằng request đã rollback.
- `sessionCleared`: dọn state theo phiên; khi có user mới, `contextSelected` sẽ tạo epoch mới.

Action không mang một `Subscription`, `AbortController` hoặc HTTP response object sống lâu vào Store. Metadata của request được biểu diễn bằng primitive/serializable values; HTTP error được chuyển thành message an toàn.

**Điểm cần thử:** hai lần dispatch `searchRequested({query:'angular'})` với `requestId=11` rồi `requestId=12` là **hai command khác nhau**. Đừng dùng `distinctUntilChanged` trên action stream làm mất Retry cùng query.

## 5. Reducer: kiểm kết quả đúng và từ chối kết quả cũ

Tệp `course-search.reducer.ts`:

```ts
import { createReducer, on } from '@ngrx/store';
import { contextKey, normalizeQuery } from './course.model';
import {
  emptySearchState, initialSearchState
} from './course-search.state';
import type { CourseSearchState } from './course-search.state';
import {
  contextSelected, sessionCleared,
  searchRequested, searchSucceeded, searchFailed,
  searchCancelled
} from './course-search.actions';

type ResultIdentity = {
  readonly requestId: number;
  readonly query: string;
  readonly epoch: number;
  readonly contextKey: string;
};

function isCurrentResult(
  state: CourseSearchState,
  result: ResultIdentity
): boolean {
  return state.phase === 'loading' &&
    state.activeRequestId === result.requestId &&
    state.query === result.query &&
    state.epoch === result.epoch &&
    state.context !== null &&
    contextKey(state.context) === result.contextKey;
}

export const courseSearchReducer = createReducer(
  initialSearchState,

  on(contextSelected, (state, { context }): CourseSearchState =>
    state.context !== null &&
    contextKey(state.context) === contextKey(context)
      ? state
      : emptySearchState(context, state.epoch + 1)
  ),

  on(sessionCleared, (state): CourseSearchState =>
    emptySearchState(null, state.epoch + 1)
  ),

  on(searchRequested, (state, action): CourseSearchState => {
    // Chưa chọn user/tenant: không gửi GET từ ứng dụng.
    if (state.context === null) return state;

    const query = normalizeQuery(action.query);
    if (!query) {
      // Query rỗng là một command reset view.
      return {
        ...state,
        query: '',
        phase: 'idle',
        items: [],
        error: null,
        activeRequestId: null
      };
    }

    return {
      ...state,
      query,
      phase: 'loading',
      items: [],
      error: null,
      activeRequestId: action.requestId
    };
  }),

  on(searchSucceeded, (state, action): CourseSearchState => {
    if (!isCurrentResult(state, action)) return state;

    return {
      ...state,
      items: [...action.courses],
      phase: action.courses.length > 0 ? 'ready' : 'empty',
      error: null,
      activeRequestId: null
    };
  }),

  on(searchFailed, (state, action): CourseSearchState => {
    if (!isCurrentResult(state, action)) return state;

    return {
      ...state,
      items: [],
      phase: 'error',
      error: action.message,
      activeRequestId: null
    };
  }),

  on(searchCancelled, (state): CourseSearchState =>
    state.phase !== 'loading'
      ? state
      : {
          ...state,
          phase: 'cancelled',
          items: [],
          error: null,
          activeRequestId: null
        }
  )
);
```

### 5.1. Phải kiểm những gì ở mỗi reducer test?

Không đủ nếu chỉ viết `expect(result.phase).toBe('ready')`. Một test **success** tốt còn kiểm:

- `items` đúng Course của response và có bản sao mảng, không sửa action payload.
- `error===null`, `activeRequestId===null`.
- Dữ liệu cũ từ request khác không được commit.
- Snapshot state đầu vào không bị mutate.

Một test **failure** tốt kiểm:

- `phase==='error'`, message được giữ, item list rỗng, pending token được clear.
- Lỗi request A **không** biến state của B thành error.
- Reducer **không** cấm lệnh mới sau failure.

Một test **cancel** tốt kiểm:

- `phase==='cancelled'`, pending token bị xóa.
- Action `searchSucceeded` hoặc `searchFailed` đến muộn của request đã hủy phải là **no-op**, không đổi reference/nội dung state.
- Cancel khi không có request active được quy định là no-op.

Một test **retry** tốt kiểm:

- Cùng query nhưng request ID mới được chấp nhận và state đi vào `loading`.
- `error` cũ được xóa trước khi GET retry hoàn tất.
- Thành công retry chuyển sang `ready/empty` và không giữ message lỗi cũ.

### 5.2. Vì sao cần kiểm `epoch` bên cạnh `requestId`?

Trong một ứng dụng, một component có thể khởi tạo bộ đếm request từ 1 khi user A đăng nhập; sau logout, component mới cũng bắt đầu ở 1 cho user B. Nếu response A được dispatch lúc B đang có `requestId=1` và query giống nhau, so ID/query **đơn độc** có thể nhận nhầm dữ liệu A. `epoch` và `contextKey` làm điều kiện từ chối bổ sung.

Reducer không tự xác minh quyền backend. `contextKey` là nhãn trạng thái trong client; việc bảo vệ tài nguyên riêng cần backend authorization và invalidation/reset các tầng cache liên quan khi đổi user hoặc tenant.

### 5.3. Cẩn thận với refactor “đúng về giá trị cuối”

Sai:

```ts
// Anti-pattern: nhận response cũ nhưng vẫn ghi vì cùng ID khóa học.
on(searchSucceeded, (state, { courses }) => ({
  ...state,
  items: courses,
  phase: 'ready'
}));
```

Code này vẫn pass happy-path nhưng có thể ghi đè request B bằng response A. Unit test phải **dispatch A, dispatch B, sau đó dispatch success A**, rồi assert state B còn nguyên.

## 6. API service: tầng HTTP độc lập với reducer

Tệp `course-search.api.ts`:

```ts
import { HttpClient, HttpErrorResponse } from
  '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import type { Course, CourseContext } from './course.model';

function isCourse(value: unknown): value is Course {
  if (typeof value !== 'object' || value === null) {
    return false;
  }
  const item = value as Record<string, unknown>;
  return typeof item['id'] === 'string' &&
    item['id'].trim().length > 0 &&
    typeof item['title'] === 'string';
}

function parseCourseList(
  value: unknown
): ReadonlyArray<Course> {
  if (!Array.isArray(value) || !value.every(isCourse)) {
    throw new Error('Invalid Course[] response');
  }
  const ids = value.map(item => item.id);
  if (new Set(ids).size !== ids.length) {
    throw new Error('Duplicate Course IDs');
  }
  return value;
}

export function toSearchErrorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    switch (error.status) {
      case 0: return 'Không thể kết nối đến máy chủ.';
      case 401: return 'Phiên đăng nhập cần được xác minh lại.';
      case 403: return 'Bạn không có quyền truy cập dữ liệu này.';
      case 404: return 'Không tìm thấy API được yêu cầu.';
      case 429: return 'Quá nhiều yêu cầu. Hãy thử lại sau.';
      default: return error.status >= 500
        ? 'Máy chủ đang gặp sự cố.'
        : 'Không thể tải danh sách khóa học.';
    }
  }
  return 'Dữ liệu trả về không hợp lệ hoặc tải thất bại.';
}

@Injectable({ providedIn: 'root' })
export class CourseSearchApi {
  private readonly http = inject(HttpClient);

  find(
    context: CourseContext,
    query: string
  ): Observable<ReadonlyArray<Course>> {
    const url = '/api/tenants/' +
      encodeURIComponent(context.tenantId) +
      '/courses';

    return this.http.get<unknown>(url, {
      params: { q: query }
    }).pipe(
      map(parseCourseList)
    );
  }
}
```

### 6.1. Một số quy ước cần kiểm

- HTTP 200 với `[]` là **success rỗng**, được map sang `empty`, không phải failure.
- HTTP 503/401/403/429 hoặc mạng lỗi `status=0` là **failure**, không map thành `[]`.
- Trả dữ liệu không đúng schema hoặc IDs trùng gây lỗi validation và thành `searchFailed`; không upsert dữ liệu sai.
- `HttpClient.get<unknown>` diễn tả rõ việc runtime payload chưa được kiểm tra; khai báo `get<Course[]>` một mình **không validate JSON**.
- Service không chạm trực tiếp NgRx Store và không tự set phase; Effect quyết định tạo success/failure action, reducer quyết định có nhận không.

**An toàn:** không render `HttpErrorResponse.error` nguyên văn ra UI hoặc log access token/cookie. Lỗi 401/403 cần có auth/permission policy ở lớp ứng dụng; thông báo UI không thay thế việc server kiểm quyền.

## 7. Effect: thành công/lỗi, latest-wins, Cancel và Retry

Tệp `course-search.effects.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import { concatLatestFrom } from '@ngrx/operators';
import {
  EMPTY, catchError, defer, filter, map,
  of, switchMap, takeUntil, throwIfEmpty
} from 'rxjs';
import { contextKey, normalizeQuery } from './course.model';
import { CourseSearchApi, toSearchErrorMessage }
  from './course-search.api';
import { selectCourseSearchState } from './course-search.selectors';
import {
  contextSelected, sessionCleared,
  searchRequested, searchSucceeded, searchFailed,
  searchCancelled
} from './course-search.actions';

@Injectable()
export class CourseSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(CourseSearchApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(searchRequested),
      // NgRx Actions phát sau khi reducer đã xử lý action.
      concatLatestFrom(() =>
        this.store.select(selectCourseSearchState)
      ),

      switchMap(([action, snapshot]) => {
        const context = snapshot.context;
        const query = normalizeQuery(action.query);

        // Nếu reducer không chấp nhận action,
        // không phát GET từ Effect.
        if (
          context === null ||
          !query ||
          snapshot.phase !== 'loading' ||
          snapshot.activeRequestId !== action.requestId ||
          snapshot.query !== query
        ) {
          return EMPTY;
        }

        // Chụp snapshot, không đọc context hiện hành sau HTTP.
        const keyAtStart = contextKey(context);
        const epochAtStart = snapshot.epoch;

        const stop$ = this.actions$.pipe(
          ofType(
            searchCancelled,
            sessionCleared,
            contextSelected
          ),
          filter(event =>
            event.type !== contextSelected.type ||
            contextKey(event.context) !== keyAtStart
          )
        );

        return defer(() => this.api.find(context, query)).pipe(
          // Service complete mà không emit data: lỗi contract.
          throwIfEmpty(
            () => new Error('Search service emitted no result')
          ),

          map(courses => searchSucceeded({
            requestId: action.requestId,
            query,
            epoch: epochAtStart,
            contextKey: keyAtStart,
            courses
          })),

          catchError(error => of(searchFailed({
            requestId: action.requestId,
            query,
            epoch: epochAtStart,
            contextKey: keyAtStart,
            message: toSearchErrorMessage(error)
          }))),

          // Hủy HTTP pending khi người dùng Cancel, logout,
          // hoặc thực sự đổi context. Không giết outer Actions$.
          takeUntil(stop$)
        );
      })
    )
  );
}
```

### 7.1. Tại sao `catchError` nằm bên trong inner?

Effect phải tiếp tục nghe `searchRequested` sau khi một GET lỗi. Nếu catch ở ngoài toàn `this.actions$.pipe(...)` rồi trả `of(searchFailed(...))`, outer source có thể **complete**, khiến lần Retry tiếp theo không được xử lý. Ở đây `catchError` bắt lỗi của **một request** rồi phát action `searchFailed`; Effect vẫn sống để nhận command mới.

`throwIfEmpty` phân biệt `EMPTY` với HTTP 200 `[]`: một success payload `[]` vẫn có `next([])` rồi complete, còn `EMPTY` complete không phát nên thành lỗi hợp đồng.

### 7.2. Vai trò của `switchMap`

Giữa hai `searchRequested` hợp lệ:

```text
T0: dispatch searchRequested #11, q=angular
    -> reducer phase=loading; GET A
T1: dispatch searchRequested #12, q=rxjs
    -> reducer phase=loading(B)
    -> switchMap unsubscribe GET A
    -> GET B
T2: GET B thành công
    -> searchSucceeded #12
    -> reducer chỉ nhận #12
```

`switchMap` phù hợp cho **GET latest-wins**. Tuy nhiên đây chưa phải toàn bộ bảo vệ: reducer vẫn phải check identity, vì một integration khác có thể dispatch success cũ, hoặc Promise bên ngoài Observable có thể hoàn tất muộn. Không dùng `switchMap` cho POST/PATCH với giả định ngừng subscribe sẽ hoàn tác mutation server.

### 7.3. Vì sao `takeUntil(stop$)` nằm trong inner?

Cancel là thao tác hủy **request hiện tại**, không phải hủy cả Effect. Khi `searchCancelled` phát:

1. Reducer chuyển `loading → cancelled` và xóa `activeRequestId`.
2. `stop$` phát, `takeUntil` unsubscribe GET.
3. Outer `Actions$` vẫn sống; `searchRequested` mới vẫn tạo GET để Retry.

Nếu đặt `takeUntil(stop$)` ngoài `switchMap` trên toàn action stream, Cancel có thể khiến Effect **ngừng nghe vĩnh viễn** trong lifetime hiện tại. Test “Cancel rồi Retry” giúp phát hiện lỗi này.

### 7.4. Phát `contextSelected` giống hệt context cũ

Reducer coi `contextSelected` cùng key là no-op. `stop$` cũng lọc trường hợp này, chỉ hủy khi key mới **khác** key đã chụp; tránh vô cớ hủy GET nếu auth shell phát lại cùng context. Khi role/quyền bị thu hồi, auth coordinator phải phát context mới có `permissionScope` tương ứng hoặc `sessionCleared`, không dựa vào việc access token đổi chuỗi.

### 7.5. Kiểm nguồn lỗi trong `defer`

`defer(() => api.find(...))` làm một exception đồng bộ trong wrapper được đưa vào error channel. `catchError` xử lý cả HTTP error, schema validation error và lỗi đồng bộ từ factory. Nó **không** biến một Promise không hỗ trợ AbortSignal thành task có thể hủy. Nếu có async callback ngoài RxJS, cần request generation/epoch guard tương ứng.

### 7.6. Hợp đồng của một lần Retry

Retry phải phát `searchRequested` mới với ID mới:

```text
GET #11 q=angular -> 503
  Store: phase=error, error=...
User bấm Retry (query vẫn angular)
  dispatch searchRequested #12, q=angular
  Store: phase=loading, error=null
  Effect: GET mới, cùng URL nhưng subscription mới
GET #12 -> 200 [C-101]
  Store: phase=ready, items=[C-101], error=null
```

Không dùng `querySignal.set(querySignal())` để tái phát một intent event. Hai intent cùng payload vẫn là hai sự kiện độc lập; nếu `distinctUntilChanged` được áp trên stream **typing** thì hợp lý, nhưng đừng áp trên nguồn commands chung gồm Retry.

## 8. Selectors, command facade và Angular Signals

### 8.1. Selectors

Tệp `course-search.selectors.ts`:

```ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import type { CourseSearchState } from './course-search.state';

export const selectCourseSearchState =
  createFeatureSelector<CourseSearchState>('courseSearch');

export const selectIsLoading = createSelector(
  selectCourseSearchState,
  state => state.phase === 'loading'
);

export const selectCanRetry = createSelector(
  selectCourseSearchState,
  state => state.context !== null &&
    state.query.length > 0 &&
    state.phase !== 'loading'
);

export const selectCanCancel = createSelector(
  selectCourseSearchState,
  state => state.phase === 'loading'
);
```

Selectors chỉ dẫn xuất dữ liệu, **không gọi HTTP hoặc dispatch action**. Nếu cần một view model union `{kind:'ready',items}`, hãy dùng selector/computed dẫn xuất từ phase; không giữ một bản sao writable thứ hai của cùng state rồi cố sync thủ công.

### 8.2. Command service phát ID nhất quán

Tệp `course-search.commands.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import type { CourseContext } from './course.model';
import {
  contextSelected, sessionCleared,
  searchRequested, searchCancelled
} from './course-search.actions';

@Injectable({ providedIn: 'root' })
export class CourseSearchCommands {
  private readonly store = inject(Store);
  private nextRequestId = 0;

  // Chỉ gọi sau khi auth/tenant owner đã xác minh context.
  setContext(context: CourseContext): void {
    this.store.dispatch(contextSelected({ context }));
  }

  search(query: string): void {
    this.store.dispatch(searchRequested({
      requestId: ++this.nextRequestId,
      query
    }));
  }

  retry(query: string): void {
    // Không dedupe cùng query; đây là command mới.
    this.search(query);
  }

  cancel(): void {
    this.store.dispatch(searchCancelled());
  }

  clearSession(): void {
    this.store.dispatch(sessionCleared());
  }
}
```

Bộ đếm ID nằm trong **một root service**, không tự reset khi page component được dựng lại. Nếu có nhiều command owners, cần một request ID policy chung. Để xử lý user/tenant, reducer vẫn dùng context/epoch nên ngay cả ID bị dùng lại, result sai phiên cũng không được chấp nhận.

### 8.3. Component đọc bằng `Store.selectSignal`

Tệp `course-search.component.ts`:

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import { debounceTime, distinctUntilChanged } from 'rxjs';
import { CourseSearchCommands } from './course-search.commands';
import {
  selectCourseSearchState, selectCanRetry
} from './course-search.selectors';

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <main>
      <h1>Tìm khóa học</h1>
      <input aria-label="Từ khóa" [formControl]="queryControl" />
      <button type="button" (click)="retry()"
              [disabled]="!canRetry()">Thử lại</button>
      <button type="button" (click)="cancel()"
              [disabled]="state().phase !== 'loading'">Hủy</button>
      <button type="button" (click)="clear()">Xóa</button>

      @switch (state().phase) {
        @case ('idle') { <p>Nhập từ khóa để tìm.</p> }
        @case ('loading') { <p role="status">Đang tải...</p> }
        @case ('ready') {
          <ul>
            @for (course of state().items; track course.id) {
              <li>{{ course.title }}</li>
            }
          </ul>
        }
        @case ('empty') { <p>Không có khóa học phù hợp.</p> }
        @case ('error') {
          <p role="alert">{{ state().error }}</p>
        }
        @case ('cancelled') {
          <p>Đã hủy yêu cầu. Có thể thử lại.</p>
        }
      }
    </main>
  `
})
export class CourseSearchComponent {
  private readonly store = inject(Store);
  private readonly commands = inject(CourseSearchCommands);
  private readonly destroyRef = inject(DestroyRef);

  readonly queryControl =
    new FormControl('', { nonNullable: true });
  readonly state =
    this.store.selectSignal(selectCourseSearchState);
  readonly canRetry =
    this.store.selectSignal(selectCanRetry);

  constructor() {
    this.queryControl.valueChanges.pipe(
      debounceTime(300),
      distinctUntilChanged(),
      takeUntilDestroyed()
    ).subscribe(query => this.commands.search(query));

    // Chính sách minh họa: page này là owner duy nhất
    // của active search trong root Store.
    this.destroyRef.onDestroy(() => this.commands.cancel());
  }

  retry(): void {
    this.commands.retry(this.queryControl.value);
  }

  cancel(): void {
    this.commands.cancel();
  }

  clear(): void {
    this.queryControl.setValue('', { emitEvent: false });
    this.commands.search('');
  }
}
```

**Phạm vi owner rất quan trọng:** global NgRx Effect/root Store **không tự destroy** chỉ vì component rời route. Component trên chủ động dispatch Cancel khi destroy vì ta quy ước **chỉ một trang tìm kiếm** sở hữu command này. Nếu nhiều component cùng dùng global search, không được cho component phụ dispatch Cancel làm hủy request của owner khác; cần feature lifecycle coordinator, owner token hoặc route-scoped Store/Effects thích hợp.

### 8.4. Cấu hình NgRx và HttpClient

Tệp `app.config.ts`:

```ts
import type { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { courseSearchReducer } from './course-search.reducer';
import { CourseSearchEffects } from './course-search.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ courseSearch: courseSearchReducer }),
    provideEffects(CourseSearchEffects)
  ]
};
```

`createFeatureSelector('courseSearch')` phải khớp key `provideStore({courseSearch: ...})`. Trong ứng dụng có feature/lazy providers, scope của feature state và Effects phải được cấu hình thống nhất; test về empty/missing feature không nên đánh đồng state chưa đăng ký với GET trả `[]`.

## 9. Reducer tests: success, failure, cancel và retry

Reducer là một **hàm đồng bộ**. Test trực tiếp không cần TestBed, không cần backend, không cần `fakeAsync`. Ta dựng state/action, chạy reducer rồi kiểm state kết quả và đầu vào bất biến. Đây là cách nhanh nhất để bảo vệ logic tiếp nhận kết quả.

### 9.1. Fixtures và helper sinh action kết quả

Tệp `course-search.reducer.spec.ts`:

```ts
import { contextKey } from './course.model';
import type { Course, CourseContext } from './course.model';
import {
  courseSearchReducer
} from './course-search.reducer';
import {
  initialSearchState
} from './course-search.state';
import type { CourseSearchState } from './course-search.state';
import {
  contextSelected, sessionCleared,
  searchRequested, searchSucceeded, searchFailed,
  searchCancelled
} from './course-search.actions';

const userA: CourseContext = {
  tenantId: 'T-1',
  userId: 'U-1',
  permissionScope: 'courses:read'
};

const userB: CourseContext = {
  tenantId: 'T-2',
  userId: 'U-2',
  permissionScope: 'courses:read'
};

const course: Course = {
  id: 'C-101',
  title: 'Angular Signals'
};

function activeContext(
  context: CourseContext = userA
): CourseSearchState {
  return courseSearchReducer(
    initialSearchState,
    contextSelected({ context })
  );
}

function started(
  state: CourseSearchState,
  requestId: number,
  query: string
): CourseSearchState {
  return courseSearchReducer(
    state,
    searchRequested({ requestId, query })
  );
}

function successFor(
  state: CourseSearchState,
  courses: ReadonlyArray<Course>
) {
  if (state.context === null ||
      state.activeRequestId === null) {
    throw new Error('Fixture requires a pending request');
  }
  return searchSucceeded({
    requestId: state.activeRequestId,
    query: state.query,
    contextKey: contextKey(state.context),
    epoch: state.epoch,
    courses
  });
}

function failureFor(
  state: CourseSearchState,
  message: string
) {
  if (state.context === null ||
      state.activeRequestId === null) {
    throw new Error('Fixture requires a pending request');
  }
  return searchFailed({
    requestId: state.activeRequestId,
    query: state.query,
    contextKey: contextKey(state.context),
    epoch: state.epoch,
    message
  });
}

// Chỉ dùng với plain objects/arrays của fixture.
// Không coi đây là deep-freeze tổng quát cho Map/Set/Date.
function deepFreezePlain<T>(value: T): T {
  if (
    value !== null &&
    typeof value === 'object' &&
    !Object.isFrozen(value)
  ) {
    Object.freeze(value);
    for (const child of Object.values(value)) {
      deepFreezePlain(child);
    }
  }
  return value;
}
```

Các `it` sau nằm trong cùng tệp và dùng các fixtures trên. Dùng `structuredClone` khi test runner hỗ trợ; nếu không có, clone fixture bằng factory riêng. Không dùng JSON serialize để clone state có `Date`, `Map` hoặc kiểu đặc biệt vì sẽ mất thông tin kiểu.

### 9.2. T1: không có context thì không tạo pending

```ts
describe('courseSearchReducer: success/failure/cancel/retry', () => {
  it('không context thì không nhận search command', () => {
    const before = initialSearchState;

    const after = courseSearchReducer(
      before,
      searchRequested({ requestId: 1, query: 'angular' })
    );

    expect(after).toBe(before);
    expect(after.phase).toBe('idle');
    expect(after.activeRequestId).toBeNull();
    expect(after.items).toEqual([]);
  });
});
```

Đây là một bất biến của reducer; chưa chứng minh Effect không gửi GET. Điều đó sẽ được kiểm ở `HttpTestingController`. Tách hai ranh giới để tìm lỗi nhanh hơn.

### 9.3. T2–T3: loading rồi success có dữ liệu

```ts
it('success chỉ nhận đúng request và không mutate state đầu vào', () => {
  const pending = deepFreezePlain(started(
    activeContext(), 11, 'angular'
  ));
  const stateBefore = structuredClone(pending);
  const action = deepFreezePlain(
    successFor(pending, [course])
  );
  const actionBefore = structuredClone(action);

  expect(pending.phase).toBe('loading');
  expect(pending.error).toBeNull();
  expect(pending.activeRequestId).toBe(11);

  const after = courseSearchReducer(pending, action);

  expect(after.phase).toBe('ready');
  expect(after.query).toBe('angular');
  expect(after.items).toEqual([course]);
  expect(after.items).not.toBe(action.courses);
  expect(after.error).toBeNull();
  expect(after.activeRequestId).toBeNull();

  // Input và action payload không đổi.
  expect(pending).toEqual(stateBefore);
  expect(action).toEqual(actionBefore);
  expect(after).not.toBe(pending);
});
```

Test chỉ `expect(after.items).toEqual([course])` có thể pass khi reducer sửa mảng trên state cũ. `deepFreezePlain` và snapshot trước/sau bổ sung bảo đảm reducer không mutate input.

### 9.4. T4: success rỗng là empty, không phải error

```ts
it('GET thành công trả [] là empty', () => {
  const pending = started(activeContext(), 12, 'none');
  const after = courseSearchReducer(
    pending,
    successFor(pending, [])
  );

  expect(after.phase).toBe('empty');
  expect(after.items).toEqual([]);
  expect(after.error).toBeNull();
  expect(after.activeRequestId).toBeNull();
});
```

`phase='empty'` và `phase='error'` đều có `items=[]` nhưng khác về ý nghĩa và UI. Vì thế test phải assert `phase`, không chỉ assert độ dài danh sách.

### 9.5. T5: failure giữ message, xóa pending

```ts
it('failure chuyển error và giữ nguyên input state', () => {
  const pending = deepFreezePlain(
    started(activeContext(), 13, 'angular')
  );
  const before = structuredClone(pending);
  const action = deepFreezePlain(
    failureFor(pending, 'Máy chủ đang gặp sự cố.')
  );

  const after = courseSearchReducer(pending, action);

  expect(after.phase).toBe('error');
  expect(after.query).toBe('angular');
  expect(after.items).toEqual([]);
  expect(after.error).toBe('Máy chủ đang gặp sự cố.');
  expect(after.activeRequestId).toBeNull();
  expect(pending).toEqual(before);
});
```

Không tự tạo lại một `Error`/`HttpErrorResponse` mutable bên trong Store state. NgRx actions thường nên serializable; API error thô được map thành message/code an toàn ở biên Effect.

### 9.6. T6: manual Retry cùng query xóa lỗi cũ

```ts
it('Retry cùng query dùng ID mới và vẫn vào loading', () => {
  const request1 = started(activeContext(), 21, 'angular');
  const failed = courseSearchReducer(
    request1,
    failureFor(request1, 'Máy chủ đang gặp sự cố.')
  );
  expect(failed.phase).toBe('error');

  const retryPending = started(failed, 22, 'angular');
  expect(retryPending.phase).toBe('loading');
  expect(retryPending.query).toBe('angular');
  expect(retryPending.error).toBeNull();
  expect(retryPending.activeRequestId).toBe(22);

  const retrySuccess = courseSearchReducer(
    retryPending,
    successFor(retryPending, [course])
  );

  expect(retrySuccess.phase).toBe('ready');
  expect(retrySuccess.items).toEqual([course]);
  expect(retrySuccess.error).toBeNull();
});
```

Test reducer bảo vệ **chuyển trạng thái** của Retry; test HTTP ở mục 10 phải bảo vệ **GET mới thật sự được phát**. Không đánh đồng hai việc.

### 9.7. T8: Cancel ngăn response muộn

```ts
it('Cancel bỏ pending; cả success và failure cũ bị từ chối', () => {
  const pending = started(activeContext(), 31, 'angular');
  const lateSuccess = successFor(pending, [course]);
  const lateFailure = failureFor(pending, 'Lỗi cũ');

  const cancelled = courseSearchReducer(
    pending,
    searchCancelled()
  );

  expect(cancelled.phase).toBe('cancelled');
  expect(cancelled.activeRequestId).toBeNull();
  expect(cancelled.items).toEqual([]);
  expect(cancelled.error).toBeNull();

  const afterOldSuccess = courseSearchReducer(
    cancelled, lateSuccess
  );
  const afterOldFailure = courseSearchReducer(
    cancelled, lateFailure
  );

  expect(afterOldSuccess).toBe(cancelled);
  expect(afterOldFailure).toBe(cancelled);
});

it('Cancel khi không loading là no-op theo policy', () => {
  const state = activeContext();
  expect(courseSearchReducer(state, searchCancelled()))
    .toBe(state);
});
```

Nếu chỉ assert `phase==='cancelled'` mà không thử dispatch success cũ, một reducer thiếu identity guard vẫn có thể chuyển ngược sang `ready` sau khi user đã Hủy.

### 9.8. T7: B mới khiến result A không còn hợp lệ

```ts
it('response A tới sau khi B bắt đầu không được ghi đè B', () => {
  const a = started(activeContext(), 41, 'angular');
  const staleA = successFor(a, [course]);
  const b = deepFreezePlain(started(a, 42, 'rxjs'));
  const before = structuredClone(b);

  const afterLateA = courseSearchReducer(b, staleA);

  expect(afterLateA).toBe(b);
  expect(afterLateA).toEqual(before);
  expect(afterLateA.phase).toBe('loading');
  expect(afterLateA.query).toBe('rxjs');
  expect(afterLateA.activeRequestId).toBe(42);
  expect(afterLateA.items).toEqual([]);
});
```

**Tại sao cần cả `toBe` và `toEqual`?** `toBe(b)` bảo vệ no-op trả lại reference hiện tại. `toEqual(before)` bảo vệ dữ liệu b không bị mutate rồi vẫn trả cùng reference. Một bug “xóa array cũ rồi return state” có thể qua được `toBe` nhưng không qua snapshot/freeze.

### 9.9. T10: query rỗng reset view

```ts
it('query whitespace đưa UI về idle, result cũ bị từ chối', () => {
  const pending = started(activeContext(), 51, 'angular');
  const oldSuccess = successFor(pending, [course]);

  const reset = courseSearchReducer(
    pending,
    searchRequested({ requestId: 52, query: '   ' })
  );

  expect(reset.phase).toBe('idle');
  expect(reset.query).toBe('');
  expect(reset.activeRequestId).toBeNull();
  expect(reset.items).toEqual([]);
  expect(courseSearchReducer(reset, oldSuccess)).toBe(reset);
});
```

Trong Effect, action whitespace vẫn đi qua `switchMap` để unsubscribe inner HTTP trước đó, sau đó trả `EMPTY` (không phát GET mới). Phải kiểm hành vi này bằng HTTP integration test riêng.

### 9.10. T11–T12: đổi context, response cũ có ID trùng

```ts
it('đổi user/tenant reset state và từ chối action phiên cũ', () => {
  const pendingA = started(activeContext(userA), 1, 'angular');
  const oldResult = successFor(pendingA, [course]);

  const stateB = courseSearchReducer(
    pendingA,
    contextSelected({ context: userB })
  );

  expect(stateB.context).toEqual(userB);
  expect(stateB.epoch).toBe(pendingA.epoch + 1);
  expect(stateB.phase).toBe('idle');
  expect(stateB.items).toEqual([]);
  expect(stateB.activeRequestId).toBeNull();

  // Cố tình tái sử dụng ID và query để chứng minh
  // context/epoch vẫn từ chối response A.
  const pendingB = started(stateB, 1, 'angular');
  const afterOldA = courseSearchReducer(
    pendingB, oldResult
  );

  expect(afterOldA).toBe(pendingB);
  expect(afterOldA.phase).toBe('loading');
  expect(afterOldA.items).toEqual([]);
  expect(afterOldA.context).toEqual(userB);
});

it('logout xóa cache và vô hiệu hóa kết quả chờ', () => {
  const pending = started(activeContext(userA), 61, 'private');
  const oldSuccess = successFor(pending, [course]);
  const cleared = courseSearchReducer(
    pending, sessionCleared()
  );

  expect(cleared.context).toBeNull();
  expect(cleared.epoch).toBe(pending.epoch + 1);
  expect(cleared.phase).toBe('idle');
  expect(cleared.items).toEqual([]);
  expect(courseSearchReducer(cleared, oldSuccess))
    .toBe(cleared);
});
```

### 9.11. Test dạng bảng: mọi pha terminal không còn pending ID

```ts
it('các terminal states có activeRequestId=null', () => {
  const base = activeContext();
  const a = started(base, 71, 'angular');
  const b = started(base, 72, 'rxjs');

  const terminalStates = [
    base,
    courseSearchReducer(a, successFor(a, [course])),
    courseSearchReducer(a, successFor(a, [])),
    courseSearchReducer(a, failureFor(a, 'Lỗi')),
    courseSearchReducer(b, searchCancelled())
  ];

  for (const state of terminalStates) {
    expect(state.phase).not.toBe('loading');
    expect(state.activeRequestId).toBeNull();
  }
});
```

Table-driven test này bổ sung một **bất biến chung**. Nó không thay thế từng test nhánh ở trên vì có thể pass nếu reducer đặt `activeRequestId=null` nhưng map nhầm `error` thành `empty`.

## 10. Integration tests: NgRx Store + Effects + HttpClient

Đây là phần quan trọng nhất để xác minh **action thực sự tạo HTTP, response thực sự đi qua Effect và reducer, còn Cancel thực sự unsubscribe**. Sử dụng `HttpTestingController` thay backend thật, nhưng không fake cả Store/Effect nên có thể bắt lỗi dependency injection, action mapping và subscription.

### 10.1. TestBed, provider thứ tự và helper match request

Tệp `course-search.effects.integration.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { CourseSearchEffects } from './course-search.effects';
import { courseSearchReducer } from './course-search.reducer';
import { selectCourseSearchState } from './course-search.selectors';
import { contextKey } from './course.model';
import type { CourseContext } from './course.model';
import {
  contextSelected, sessionCleared, searchRequested,
  searchSucceeded, searchCancelled
} from './course-search.actions';

const contextA: CourseContext = {
  tenantId: 'T-1',
  userId: 'U-1',
  permissionScope: 'courses:read'
};

const contextB: CourseContext = {
  tenantId: 'T-2',
  userId: 'U-2',
  permissionScope: 'courses:read'
};

describe('Course Search: HTTP success/failure/cancel/retry', () => {
  let store: Store;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ courseSearch: courseSearchReducer }),
        provideEffects(CourseSearchEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    // Bỏ qua cancel đã chủ động, nhưng vẫn ASSERT cancel trong từng test.
    http.verify({ ignoreCancelled: true });
  });

  function setContext(
    context: CourseContext = contextA
  ): void {
    store.dispatch(contextSelected({ context }));
  }

  function search(requestId: number, query: string): void {
    store.dispatch(searchRequested({ requestId, query }));
  }

  function expectGet(tenant: string, query: string) {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url ===
        '/api/tenants/' + tenant + '/courses' &&
      req.params.get('q') === query
    );
  }

  function expectNoCourseGet(): void {
    http.expectNone(req =>
      req.method === 'GET' &&
      req.url.endsWith('/courses')
    );
  }

  // Các it của mục 10 nằm bên trong describe này.
});
```

**Quy tắc provider:** `provideHttpClient()` phải đứng trước `provideHttpClientTesting()` để testing backend thay HTTP backend thông thường. Test uses cùng feature key `courseSearch` với selector. `expectOne` sẽ fail nếu có 0 hoặc hơn 1 request phù hợp, nhờ đó phát hiện duplicate GET.

**Không match URL sai:** khi HTTP có query params, `expectOne('/api/tenants/T-1/courses')` so URL đầy đủ có thể không match `...?q=angular`. Predicate dùng `req.url`, `req.method` và `req.params.get('q')` tách biệt, tránh test xanh/đỏ giả do URL matcher.

### 10.2. T1: không có context thì không có GET

```ts
it('không có context -> không gửi GET', () => {
  const state = store.selectSignal(selectCourseSearchState);

  search(1, 'angular');

  expect(state().phase).toBe('idle');
  expect(state().context).toBeNull();
  expect(state().activeRequestId).toBeNull();
  expectNoCourseGet();
});
```

Điểm kiểm khác reducer unit test: đây là **Effects thực + HTTP testing backend**. Một Effect lỗi có thể bỏ qua reducer guard và vẫn gửi GET; test này sẽ bắt request ngoài ý muốn.

### 10.3. T2–T3: giữ GET pending để kiểm loading, rồi flush 200

```ts
it('success: pending là loading, 200 có Course thành ready', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);

  search(11, 'angular');

  // Assert trước khi trả HTTP: UI/Store thật sự loading.
  expect(state().phase).toBe('loading');
  expect(state().query).toBe('angular');
  expect(state().items).toEqual([]);
  expect(state().activeRequestId).toBe(11);

  const request = expectGet('T-1', 'angular');
  expect(request.request.method).toBe('GET');
  expect(request.cancelled).toBeFalse();

  request.flush([
    { id: 'C-101', title: 'Angular Signals' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items).toEqual([
    { id: 'C-101', title: 'Angular Signals' }
  ]);
  expect(state().activeRequestId).toBeNull();
  expect(state().error).toBeNull();
});
```

Nếu flush trước mọi assertion, một implementation quên đặt `loading` có thể vẫn trả `ready` và làm test xanh. **Trạng thái trung gian khi request pending** là phần không thể thiếu của contract.

### 10.4. T4: HTTP 200 `[]` chuyển empty

```ts
it('200 [] -> empty, không phải failure', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);

  search(12, 'no-results');
  const request = expectGet('T-1', 'no-results');
  expect(state().phase).toBe('loading');

  request.flush([]);

  expect(state().phase).toBe('empty');
  expect(state().items).toEqual([]);
  expect(state().error).toBeNull();
  expect(state().activeRequestId).toBeNull();
});
```

Không nên tự coi mọi HTTP 404 là “tìm kiếm không có kết quả”. Trong API contract minh họa, **200 `[]`** mới đại diện cho không khớp; 404 là lỗi endpoint/resource cho tới khi backend có hợp đồng khác.

### 10.5. T5: 503 tạo failure, không giữ spinner

```ts
it('HTTP 503 -> error, thông báo an toàn', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);
  search(13, 'angular');
  expect(state().phase).toBe('loading');

  expectGet('T-1', 'angular').flush(
    { message: 'Internal stack trace - do not show' },
    {
      status: 503,
      statusText: 'Service Unavailable'
    }
  );

  expect(state().phase).toBe('error');
  expect(state().error).toBe('Máy chủ đang gặp sự cố.');
  expect(state().error).not.toContain('stack trace');
  expect(state().items).toEqual([]);
  expect(state().activeRequestId).toBeNull();
});
```

Ở đây `flush` mô phỏng **response HTTP backend với status không thành công**. Test không cần `catchError` spy; nó kiểm rằng user/Store nhận failure và Effect phát đúng action mapping.

### 10.6. T6: HTTP 503 rồi Retry cùng query phát GET mới

```ts
it('failure -> Retry cùng query -> loading -> success', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);
  search(21, 'angular');

  expectGet('T-1', 'angular').flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  expect(state().phase).toBe('error');
  expect(state().error).not.toBeNull();

  // Cùng query, request ID mới. Đây là command khác.
  search(22, 'angular');

  expect(state().phase).toBe('loading');
  expect(state().error).toBeNull();
  expect(state().activeRequestId).toBe(22);

  const retry = expectGet('T-1', 'angular');
  expect(retry.cancelled).toBeFalse();

  retry.flush([
    { id: 'C-101', title: 'Angular Signals' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items[0].id).toBe('C-101');
  expect(state().activeRequestId).toBeNull();
});
```

Test này bắt hai lỗi:

1. `catchError` bị đặt sai scope khiến outer Effect ngừng nghe sau lỗi đầu.
2. `distinctUntilChanged` bị đặt trên action stream làm lệnh Retry cùng query bị bỏ.

### 10.7. T7: query B hủy A khi A chưa có response

```ts
it('latest-wins: GET A bị unsubscribe, B là kết quả duy nhất', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);

  search(31, 'angular');
  const requestA = expectGet('T-1', 'angular');
  expect(requestA.cancelled).toBeFalse();

  search(32, 'rxjs');

  expect(requestA.cancelled).toBeTrue();
  expect(state().phase).toBe('loading');
  expect(state().query).toBe('rxjs');
  expect(state().activeRequestId).toBe(32);
  expect(state().items).toEqual([]);

  const requestB = expectGet('T-1', 'rxjs');
  requestB.flush([
    { id: 'C-202', title: 'RxJS Operators' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().query).toBe('rxjs');
  expect(state().items.map(c => c.id)).toEqual(['C-202']);
  expect(state().error).toBeNull();
});
```

`requestA.cancelled===true` chỉ nói về subscription của `HttpClient` phía client, **không** nói backend đã ngừng xử lý. Không cố `flush` một `TestRequest` đã cancelled để “mô phỏng A vẫn về”: khi muốn chứng minh reducer từ chối một success action lỗi thời, dùng **reducer unit test** ở mục 9.8.

### 10.8. T8–T9: Cancel hủy GET, rồi Retry vẫn chạy

```ts
it('Cancel -> HTTP canceled; cùng query Retry vẫn thành công', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);

  search(41, 'angular');
  const pending = expectGet('T-1', 'angular');

  store.dispatch(searchCancelled());

  expect(pending.cancelled).toBeTrue();
  expect(state().phase).toBe('cancelled');
  expect(state().activeRequestId).toBeNull();
  expect(state().error).toBeNull();

  search(42, 'angular');
  expect(state().phase).toBe('loading');

  expectGet('T-1', 'angular').flush([
    { id: 'C-101', title: 'Angular' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items[0].id).toBe('C-101');
});
```

**Phân biệt hai tầng:** state `cancelled` có thể đúng ngay cả khi HTTP chưa bị abort vì một Effect bug; vì vậy test còn kiểm `pending.cancelled`. Ngược lại, nếu HTTP đã unsubscribe mà reducer không xóa active token, action result từ nguồn khác vẫn có thể commit; unit test còn kiểm stale result.

### 10.9. T10: input trắng hủy GET cũ, không gửi GET mới

```ts
it('query rỗng hủy HTTP cũ và trở về idle', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);

  search(51, 'angular');
  const pending = expectGet('T-1', 'angular');

  search(52, '   ');

  expect(pending.cancelled).toBeTrue();
  expect(state().phase).toBe('idle');
  expect(state().query).toBe('');
  expect(state().activeRequestId).toBeNull();
  expectNoCourseGet();
});
```

Nếu chỉ dùng `filter(query => !!query)` trên action stream, việc nhập rỗng có thể không tới `switchMap` nên GET A vẫn pending và UI vẫn là kết quả của A. Test này sẽ phát hiện thiếu reset.

### 10.10. T11: đổi user/tenant hủy GET và xóa dữ liệu phiên trước

```ts
it('chuyển tenant hủy A, chỉ dữ liệu B xuất hiện', () => {
  setContext(contextA);
  const state = store.selectSignal(selectCourseSearchState);
  const epochA = state().epoch;

  search(61, 'angular');
  const pendingA = expectGet('T-1', 'angular');

  setContext(contextB);

  expect(pendingA.cancelled).toBeTrue();
  expect(state().context).toEqual(contextB);
  expect(state().epoch).toBe(epochA + 1);
  expect(state().phase).toBe('idle');
  expect(state().items).toEqual([]);

  search(62, 'angular');
  expectGet('T-2', 'angular').flush([
    { id: 'B-1', title: 'Khóa học tenant B' }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items.map(course => course.id))
    .toEqual(['B-1']);
  expect(state().context).toEqual(contextB);
});
```

**Quan trọng:** backend phải kiểm quyền cho `/api/tenants/T-1/courses` và `/api/tenants/T-2/courses`. Client test chỉ chứng minh request cũ bị hủy và state cũ không còn hiển thị; **không** chứng minh A/B đã được xác thực hay server đúng quyền.

### 10.11. T12: result action từ A không ghi state B

```ts
it('stale success action bị từ chối sau context change', () => {
  setContext(contextA);
  const state = store.selectSignal(selectCourseSearchState);

  search(71, 'angular');
  const epochA = state().epoch;
  const pendingA = expectGet('T-1', 'angular');

  setContext(contextB);
  expect(pendingA.cancelled).toBeTrue();

  // Tái sử dụng cả requestId/query để thử context+epoch guard.
  search(71, 'angular');
  const pendingB = expectGet('T-2', 'angular');

  store.dispatch(searchSucceeded({
    requestId: 71,
    query: 'angular',
    epoch: epochA,
    contextKey: contextKey(contextA),
    courses: [{ id: 'A-OLD', title: 'Dữ liệu riêng A' }]
  }));

  expect(state().phase).toBe('loading');
  expect(state().items).toEqual([]);
  expect(state().context).toEqual(contextB);
  expect(pendingB.cancelled).toBeFalse();

  pendingB.flush([
    { id: 'B-1', title: 'Dữ liệu riêng B' }
  ]);
  expect(state().phase).toBe('ready');
  expect(state().items.map(c => c.id)).toEqual(['B-1']);
});
```

Test cố tình dispatch action cũ ngoài Effect để kiểm lớp **result acceptance**. Trong ứng dụng thực, command service phải cấp ID theo policy, và auth/session coordinator phải xóa các cache/persisted dữ liệu liên quan khi đổi quyền. Không dùng việc action đã bị từ chối trong Store làm bằng chứng service worker/CDN cache cũng đã clear.

### 10.12. Logout khi request pending

```ts
it('logout hủy GET, reset phiên và bỏ kết quả cũ', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);

  search(81, 'private');
  const pending = expectGet('T-1', 'private');

  store.dispatch(sessionCleared());

  expect(pending.cancelled).toBeTrue();
  expect(state().context).toBeNull();
  expect(state().items).toEqual([]);
  expect(state().phase).toBe('idle');
  expect(state().activeRequestId).toBeNull();
  expectNoCourseGet();
});
```

### 10.13. T13: lỗi mạng status 0 khác lỗi HTTP 503

```ts
it('mất mạng status 0 -> error riêng, không complete Effect', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);

  search(91, 'angular');
  const request = expectGet('T-1', 'angular');

  request.error(new ProgressEvent('network error'));

  expect(state().phase).toBe('error');
  expect(state().error)
    .toBe('Không thể kết nối đến máy chủ.');

  // Sau network failure vẫn cho command mới.
  search(92, 'rxjs');
  expectGet('T-1', 'rxjs').flush([]);
  expect(state().phase).toBe('empty');
});
```

`request.error(...)` mô phỏng lỗi mạng. Backend `503` dùng `request.flush(body,{status:503,statusText:'...'})`. Dùng đúng phương thức giúp test còn phân biệt `HttpErrorResponse.status=0` với lỗi HTTP trả status thật.

### 10.14. 401, 403, 429 và lỗi 404 theo hợp đồng API

```ts
const httpFailures = [
  {
    status: 401,
    statusText: 'Unauthorized',
    contains: 'đăng nhập'
  },
  {
    status: 403,
    statusText: 'Forbidden',
    contains: 'quyền'
  },
  {
    status: 429,
    statusText: 'Too Many Requests',
    contains: 'Quá nhiều'
  },
  {
    status: 404,
    statusText: 'Not Found',
    contains: 'API'
  }
] as const;

for (const [index, item] of httpFailures.entries()) {
  it('HTTP ' + item.status + ' tạo failure phù hợp', () => {
    setContext();
    const state = store.selectSignal(selectCourseSearchState);

    search(100 + index, 'angular');
    expectGet('T-1', 'angular').flush(
      { debug: 'Do not show raw backend error' },
      { status: item.status, statusText: item.statusText }
    );

    expect(state().phase).toBe('error');
    expect(state().error).toContain(item.contains);
    expect(state().items).toEqual([]);
    expect(state().activeRequestId).toBeNull();
  });
}
```

Các `it` trong mục 10.14 đặt **bên trong cùng `describe`** của 10.1 để dùng helper `setContext`, `search`, `expectGet` và `store`. Không đặt vòng `for` rời rạc ngoài scope có những helper đó.

### 10.15. Dữ liệu 200 không hợp lệ cũng phải thành failure

```ts
it('payload không phải Course[] không được nhận làm success', () => {
  setContext();
  const state = store.selectSignal(selectCourseSearchState);

  search(111, 'angular');
  expectGet('T-1', 'angular').flush([
    { id: 'C-101', title: 'Một Course' },
    { id: 'C-101', title: 'ID bị trùng' }
  ]);

  expect(state().phase).toBe('error');
  expect(state().error).toContain('không hợp lệ');
  expect(state().items).toEqual([]);
  expect(state().activeRequestId).toBeNull();
});
```

Một HTTP 200 chỉ là thành công ở **tầng transport**. Nếu payload vi phạm contract và adapter ném lỗi, Effect phát `searchFailed`. Không chèn dữ liệu sai rồi hy vọng selector sửa hộ.

### 10.16. Context được chọn lặp không nên hủy GET

```ts
it('reselect cùng context là no-op, không cancel HTTP', () => {
  setContext(contextA);
  const state = store.selectSignal(selectCourseSearchState);
  search(121, 'angular');
  const pending = expectGet('T-1', 'angular');
  const epochBefore = state().epoch;

  setContext({ ...contextA });

  expect(state().epoch).toBe(epochBefore);
  expect(state().phase).toBe('loading');
  expect(pending.cancelled).toBeFalse();

  pending.flush([{ id: 'C-101', title: 'Angular' }]);
  expect(state().phase).toBe('ready');
});
```

Test này kiểm đồng thời reducer no-op và `stop$` lọc đúng context selection trùng. Nếu Effect hủy mọi GET mỗi khi shell phát lại context giống hệt, request có thể mất response và state kẹt loading.

### 10.17. Cách diễn giải `verify({ignoreCancelled:true})`

`http.verify({ignoreCancelled:true})` chỉ xác nhận **không còn request chưa được match** (ngoại trừ cancelled theo option). Nó **không thay**:

```ts
expect(pending.cancelled).toBeTrue();
```

Ở mỗi test cần Cancel, bắt buộc assert cờ này. Không dùng flag ignoreCancelled để che một HTTP còn pending nhưng test chưa kiểm hết. Với request đã match bởi `expectOne`, trách nhiệm của test là `flush` nó hoặc kiểm rõ nó bị hủy theo nghiệp vụ.

## 11. Test Effect cô lập bằng `provideMockActions` và `TestScheduler`

Không phải mọi test Effect đều cần cả Store thật và HttpClient testing backend. Khi mục tiêu là **thứ tự actions/notifications theo virtual time**, có thể inject `Actions` giả từ `provideMockActions`, một `MockStore` có trạng thái xác định và API giả trả cold Observable.

**Lưu ý giới hạn:** `MockStore` không tự chạy reducer mỗi khi `actions$` giả phát một action. Vì vậy test cô lập phải đặt **snapshot store đúng với từng thời điểm**; nếu không, `concatLatestFrom` có thể đọc state chưa có `activeRequestId` và Effect trả `EMPTY`, khiến test “không có output” tưởng là đã kiểm Cancel.

### 11.1. Hợp đồng error action và outer stream sống

Tệp `course-search.effects.marble.spec.ts`:

```ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import {
  provideMockStore
} from '@ngrx/store/testing';
import {
  provideMockActions
} from '@ngrx/effects/testing';
import { TestScheduler } from 'rxjs/testing';
import type { Observable } from 'rxjs';

import { CourseSearchEffects } from './course-search.effects';
import { CourseSearchApi } from './course-search.api';
import type { CourseSearchState } from './course-search.state';
import { contextKey } from './course.model';
import {
  searchRequested, searchFailed
} from './course-search.actions';

const ctx = {
  tenantId: 'T-1',
  userId: 'U-1',
  permissionScope: 'courses:read'
};

const pendingState: CourseSearchState = {
  context: ctx,
  epoch: 3,
  query: 'angular',
  phase: 'loading',
  items: [],
  error: null,
  activeRequestId: 11
};

it('HTTP error được chuyển thành failure action trong Effect', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const actions$: Observable<Action> = hot('-a------|', {
      a: searchRequested({ requestId: 11, query: 'angular' })
    });

    const apiSpy = {
      find: jasmine.createSpy('find').and.returnValue(
        cold('--#', {}, new Error('offline'))
      )
    };

    TestBed.configureTestingModule({
      providers: [
        CourseSearchEffects,
        provideMockActions(() => actions$),
        provideMockStore({
          initialState: { courseSearch: pendingState }
        }),
        { provide: CourseSearchApi, useValue: apiSpy }
      ]
    });

    const effects = TestBed.inject(CourseSearchEffects);

    expectObservable(effects.load$).toBe('---f----|', {
      f: searchFailed({
        requestId: 11,
        query: 'angular',
        epoch: 3,
        contextKey: contextKey(ctx),
        message: 'Dữ liệu trả về không hợp lệ hoặc tải thất bại.'
      })
    });
  });
});
```

Ở đây `searchRequested` phát tại frame 1, API cold `--#` lỗi frame 3, Effect phát `searchFailed` tại frame 3; mock `Actions$` complete frame 8. Test chỉ quan sát **output action**, không phải reducer state. Nếu adapter trả `HttpErrorResponse` thật thay vì Error thường, message sẽ theo status mapping; expected phải phù hợp payload lỗi.

### 11.2. Test subscription Cancel bằng nguồn cold

```ts
it('Cancel unsubscribe cold API, không phát success/failure', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$: Observable<Action> = hot('-a---c----|', {
      a: searchRequested({ requestId: 11, query: 'angular' }),
      c: searchCancelled()
    });

    const apiPending = cold('-------x|', {
      x: [{ id: 'C-101', title: 'Angular' }]
    });

    TestBed.configureTestingModule({
      providers: [
        CourseSearchEffects,
        provideMockActions(() => actions$),
        provideMockStore({
          initialState: { courseSearch: pendingState }
        }),
        {
          provide: CourseSearchApi,
          useValue: { find: () => apiPending }
        }
      ]
    });

    const effects = TestBed.inject(CourseSearchEffects);

    // Không có result action; chỉ outer complete ở frame 10.
    expectObservable(effects.load$).toBe('----------|');
    expectSubscriptions(apiPending.subscriptions)
      .toBe('-^---!');
  });
});
```

Marble `-^---!` diễn tả API subscribe frame 1, unsubscribe frame 5 khi Cancel đến; `apiPending` đáng ra phát data frame 8 nhưng không còn subscriber. Bài test này kiểm **operator/lifecycle RxJS ở Effect**, không xác nhận HttpClient URL hoặc backend; test tích hợp `HttpTestingController` bổ sung phần đó.

### 11.3. Không dùng `MockStore` cho sai mục tiêu

Với luồng:

```text
searchRequested #11
searchFailed #11
searchRequested #12
searchSucceeded #12
```

`MockStore` có state cố định `activeRequestId=11` sẽ **không tự đổi sang 12** khi action #12 xuất hiện. Nếu muốn test cả transitions, ưu tiên **Store thật + reducer + Effects** (mục 10), hoặc mô phỏng `mockStore.setState(...)` theo đúng các mốc cần kiểm. Không viết một marble test “Cancel rồi Retry” nhưng để MockStore ở snapshot cũ rồi kết luận Retry bị lỗi.

Ngược lại, test Effect cô lập hữu ích khi cần kiểm **error mapping**, **request timing** hoặc **inner unsubscribe** mà không muốn khởi tạo toàn feature. `provideMockActions` cho phép cung cấp Observable giả; `TestScheduler` điều khiển nó. Khi dùng Jasmine, tạo `TestScheduler` mới cho mỗi test để các subscriptions không rò giữa ca.

## 12. Retry tự động: số attempts, backoff và Cancel trong lúc đợi

Các mục trước dùng **manual Retry**. RxJS `retry` là một cơ chế khác: nó unsubscribe hoặc đợi sau lỗi rồi **resubscribe nguồn** để thực hiện attempts tiếp theo. Với HTTP cold Observable, resubscribe có thể tạo HTTP request mới; vì vậy test cần kiểm **số attempts, độ trễ và chính sách lỗi**.

### 12.1. Helper retry có giới hạn

Tệp `transient-retry.ts`:

```ts
import {
  HttpErrorResponse
} from '@angular/common/http';
import {
  Observable, SchedulerLike, defer,
  retry, throwError, timer
} from 'rxjs';

export interface RetryPolicy {
  readonly maxRetries: number;
  readonly baseDelayMs: number;
  readonly scheduler: SchedulerLike;
}

function canRetryAutomatically(error: unknown): boolean {
  if (!(error instanceof HttpErrorResponse)) return false;
  return error.status === 0 ||
    error.status === 429 ||
    error.status === 502 ||
    error.status === 503 ||
    error.status === 504;
}

export function withTransientRetry<T>(
  request: () => Observable<T>,
  policy: RetryPolicy
): Observable<T> {
  return defer(request).pipe(
    retry({
      count: policy.maxRetries,
      delay: (error, retryNumber) => {
        if (!canRetryAutomatically(error)) {
          return throwError(() => error);
        }
        const ms = policy.baseDelayMs *
          2 ** (retryNumber - 1);
        return timer(ms, policy.scheduler);
      }
    })
  );
}
```

**Giả định policy:** chỉ retry lỗi mạng/transient (0, 429, 502, 503, 504), không retry tự động lỗi 400/401/403/404. Trong thực tế, `429` có thể kèm `Retry-After`, và cần giới hạn backoff tối đa, jitter, tổng timeout, policy endpoint và yêu cầu bảo mật. `maxRetries=2` nghĩa là **một attempt ban đầu + tối đa hai lần thử lại = ba attempts**, không phải hai tổng cộng.

### 12.2. Test tự động retry theo virtual time

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { TestScheduler } from 'rxjs/testing';
import { of, throwError } from 'rxjs';
import { withTransientRetry } from './transient-retry';

it('2 lần retry sau 503, attempt thứ ba mới thành công', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  let attempts = 0;

  scheduler.run(({ expectObservable }) => {
    const result = withTransientRetry(
      () => {
        attempts++;
        return attempts < 3
          ? throwError(() => new HttpErrorResponse({
              status: 503,
              statusText: 'Service Unavailable'
            }))
          : of('ok');
      },
      { maxRetries: 2, baseDelayMs: 2, scheduler }
    );

    // Attempt 1: frame 0, attempt 2: frame 2,
    // attempt 3: frame 6 (delay 2 + 4), emit+complete.
    expectObservable(result).toBe('------(x|)', { x: 'ok' });
  });

  expect(attempts).toBe(3);
});
```

Đoạn này kiểm **số lần gọi request và mốc thời gian**, không assert chuỗi source có `retry`. Nếu implementation đổi sang logic retry khác nhưng giữ tối đa ba attempts và delays 2/4 frames, hợp đồng vẫn đúng.

### 12.3. Lỗi không được retry tự động

```ts
it('403 không tự retry; fail sau attempt đầu', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  let attempts = 0;
  const forbidden = new HttpErrorResponse({
    status: 403,
    statusText: 'Forbidden'
  });

  scheduler.run(({ expectObservable }) => {
    const result = withTransientRetry(
      () => {
        attempts++;
        return throwError(() => forbidden);
      },
      { maxRetries: 4, baseDelayMs: 2, scheduler }
    );

    // Đồng bộ error ở frame 0; không có backoff attempts.
    expectObservable(result).toBe('#', undefined, forbidden);
  });

  expect(attempts).toBe(1);
});
```

Test dùng **một instance `HttpErrorResponse` cố định** làm expected error, tránh phải dựa vào so khớp message hoặc thời gian khởi tạo Error. Contract được bảo vệ: `403` không tự retry, output là error ngay và chỉ có một attempt.

### 12.4. Cancel khi đang chờ backoff

```ts
it('unsubscribe trong backoff ngăn attempt tiếp theo', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  let attempts = 0;

  scheduler.run(({ expectObservable }) => {
    const result = withTransientRetry(
      () => {
        attempts++;
        return throwError(() => new HttpErrorResponse({
          status: 503,
          statusText: 'Unavailable'
        }));
      },
      { maxRetries: 5, baseDelayMs: 10, scheduler }
    );

    // Subscribe frame 0, unsubscribe frame 3,
    // retry timer đầu phải đợi tới frame 10.
    expectObservable(result, '^--!').toBe('');
  });

  expect(attempts).toBe(1);
});
```

**Vị trí cancellation:** khi đưa `withTransientRetry` vào Effect, áp `takeUntil(cancel$)` **bên ngoài toàn chuỗi retry** để hủy cả HTTP và timer đang đợi. Nếu chỉ gắn `takeUntil` vào một attempt inner rồi retry ở ngoài, cancellation có thể bị hiểu nhầm thành completion hoặc còn queued retries. Test Cancel trong thời gian backoff là một ca cần có khi sản phẩm bật retry tự động.

### 12.5. Retry policy phải là một quyết định về nghiệp vụ

Không áp máy móc chính sách của GET cho một mutation:

- **GET idempotent** thường thích hợp retry transient có giới hạn, nhưng cần tránh request storm.
- **POST tạo đơn/thanh toán** có thể đã được server xử lý trước khi kết nối đứt; retry không có idempotency key có thể tạo duplicate.
- **401/403** thường cần auth/permission handling, không spam retry.
- **429** có thể yêu cầu tôn trọng `Retry-After` và giảm tần suất; không tự động retry ngay mỗi 2 ms trong production.
- **Cancel** trong backoff phải chặn attempts tương lai, dù UI đã chuyển trạng thái cancelled.

Nếu sản phẩm chỉ hỗ trợ manual Retry, **đừng tự bổ sung retries** làm số HTTP attempts tăng mà không ghi nhận trong acceptance criteria.

## 13. Component tests: nút Cancel/Retry và vòng đời Angular

Reducer/Effect tests không trực tiếp kiểm template. Component có thể nối nhầm nút Retry với `cancel()`, disable nút dù state đã error hoặc tạo thêm subscriptions từ getter. Với một trang Angular thực, cần một số integration tests ở boundary UI.

### 13.1. TestBed cho component standalone

Tệp `course-search.component.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { CourseSearchComponent }
  from './course-search.component';
import { CourseSearchEffects }
  from './course-search.effects';
import { courseSearchReducer }
  from './course-search.reducer';
import {
  contextSelected
} from './course-search.actions';
import { selectCourseSearchState }
  from './course-search.selectors';

describe('CourseSearchComponent UI contract', () => {
  let store: Store;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseSearchComponent],
      providers: [
        provideStore({ courseSearch: courseSearchReducer }),
        provideEffects(CourseSearchEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
    store.dispatch(contextSelected({
      context: {
        tenantId: 'T-1',
        userId: 'U-1',
        permissionScope: 'courses:read'
      }
    }));
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  function expectAngularGet() {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/tenants/T-1/courses' &&
      req.params.get('q') === 'angular'
    );
  }

  // Các it sau đặt trong describe này.
});
```

### 13.2. Typing debounce: loading phải xuất hiện trước HTTP response

```ts
it('typing 300ms gửi GET, loading rồi ready trong UI', fakeAsync(() => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  fixture.detectChanges();
  const page = fixture.componentInstance;
  const state = store.selectSignal(selectCourseSearchState);

  page.queryControl.setValue('ang');
  tick(100);
  page.queryControl.setValue('angular');
  tick(299);

  http.expectNone(req => req.url.endsWith('/courses'));

  tick(1);
  const pending = expectAngularGet();
  expect(pending.cancelled).toBeFalse();
  expect(state().phase).toBe('loading');
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Đang tải');

  pending.flush([{ id: 'C-101', title: 'Angular Signals' }]);

  expect(state().phase).toBe('ready');
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Angular Signals');
  fixture.destroy();
}));
```

Sau khi set `ang` và đợi 100ms, query `angular` thay thế timer cũ. Đợi tiếp 299ms chưa đủ debounce 300ms của query mới, nên chưa có GET; `tick(1)` mới tạo request. Test này kiểm **thời điểm UX quy định**, không đòi xem source có chính xác chữ `debounceTime`.

### 13.3. Nút Retry sau HTTP 503

```ts
it('UI Retry cùng query gửi một GET khác', () => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  fixture.detectChanges();
  const page = fixture.componentInstance;
  const state = store.selectSignal(selectCourseSearchState);

  // Không tạo emission typing, vì test tập trung vào click Retry.
  page.queryControl.setValue('angular', { emitEvent: false });
  page.retry();

  expectAngularGet().flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  expect(state().phase).toBe('error');

  fixture.detectChanges();
  const retryButton = fixture.nativeElement
    .querySelectorAll('button')[0] as HTMLButtonElement;
  expect(retryButton.disabled).toBeFalse();

  retryButton.click();
  expect(state().phase).toBe('loading');

  expectAngularGet().flush([
    { id: 'C-101', title: 'Angular Signals' }
  ]);
  expect(state().phase).toBe('ready');
  expect(state().error).toBeNull();
  fixture.destroy();
});
```

Điểm xác minh: **nút UI thật** phát command mới qua facade, không bị `distinctUntilChanged` của input typing chặn. Test reducer về Retry không thể phát hiện lỗi template handler nối sai; test component bổ sung đúng ranh giới đó.

### 13.4. Nút Cancel dừng HTTP còn pending

```ts
it('click Cancel chuyển cancelled và unsubscribe GET', () => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  fixture.detectChanges();
  const page = fixture.componentInstance;
  const state = store.selectSignal(selectCourseSearchState);

  page.queryControl.setValue('angular', { emitEvent: false });
  page.retry();
  const pending = expectAngularGet();

  fixture.detectChanges();
  const cancelButton = fixture.nativeElement
    .querySelectorAll('button')[1] as HTMLButtonElement;
  expect(cancelButton.disabled).toBeFalse();
  cancelButton.click();

  expect(pending.cancelled).toBeTrue();
  expect(state().phase).toBe('cancelled');
  expect(state().activeRequestId).toBeNull();
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Đã hủy');
  fixture.destroy();
});
```

Nếu test chỉ kiểm chuỗi “Đã hủy”, một implementation có thể pass dù HTTP còn đang chạy. `pending.cancelled===true` bảo vệ yêu cầu teardown tại đúng boundary.

### 13.5. Component destroy: root Effect không tự biến mất

```ts
it('destroy trang phát Cancel, hủy HTTP của trang', () => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  const page = fixture.componentInstance;
  const state = store.selectSignal(selectCourseSearchState);

  page.queryControl.setValue('angular', { emitEvent: false });
  page.retry();
  const pending = expectAngularGet();

  expect(pending.cancelled).toBeFalse();
  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
  expect(state().phase).toBe('cancelled');
});
```

Trong ví dụ này, component **chủ động** dispatch Cancel trong `DestroyRef.onDestroy`; nếu bỏ callback đó, root Effects vẫn có thể giữ HTTP pending vì root Store/Effect không thuộc lifecycle của component. **Không kết luận mọi root Effects đều phải hủy khi một component destroy**: đây là hợp đồng ownership của trang mẫu. Nếu nhiều màn hình chia sẻ GET, cần lifecycle manager có owner token.

### 13.6. Clear phải hủy ngay, không chờ debounce

```ts
it('Clear tức thời reset view và không GET với query rỗng', fakeAsync(() => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  const page = fixture.componentInstance;
  const state = store.selectSignal(selectCourseSearchState);

  page.queryControl.setValue('angular', { emitEvent: false });
  page.retry();
  const pending = expectAngularGet();

  page.clear();

  expect(pending.cancelled).toBeTrue();
  expect(state().phase).toBe('idle');
  expect(state().query).toBe('');
  expect(page.queryControl.value).toBe('');
  expect(state().items).toEqual([]);

  tick(300);
  http.expectNone(req => req.url.endsWith('/courses'));
  fixture.destroy();
}));
```

Test này bảo vệ khác biệt giữa **event Hủy/Xóa** cần tác động ngay và `debounceTime` chỉ áp trên **typing**. Clear gọi `setValue('', {emitEvent:false})` để không tạo command rỗng bị trễ khác.

### 13.7. Môi trường zoneless và timing tools

`fakeAsync/tick` ở trên minh họa test environment có zone-based fake timers. Với Angular zoneless hoặc môi trường test mới, cần chọn timing utilities tương ứng thay vì giả định `fakeAsync` luôn hỗ trợ mọi scheduler. Logic RxJS thuần có thể test bằng `TestScheduler.run`, giúp không phụ thuộc vào DOM/Zone. Với `HttpTestingController.flush` không có debounce/timer, thường không cần fakeAsync.

Không trộn `jasmine.clock()`, `TestScheduler.run`, `fakeAsync` và timer thật trong cùng một test nếu không có lý do rõ ràng; có thể gây timing flakiness, đặc biệt trong CI.

## 14. NgRx SignalStore: cùng bốn nhánh, cách quan sát khác

Global `@ngrx/store` dùng action/reducer/Effects. NgRx SignalStore dùng `withState`, `withMethods`, `patchState` và có thể dùng `rxMethod`. Bốn hành vi success/failure/cancel/retry vẫn phải được kiểm; điểm quan sát là **Signals và HTTP**, không phải một global action timeline cho mỗi `patchState`.

### 14.1. Một Store nhỏ để minh họa

Tệp `signal-course-search.store.ts` — đây là **biến thể thay thế**, không dùng đồng thời với global Store làm hai owner GET cho cùng màn hình:

```ts
import { DestroyRef, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  patchState, signalStore, withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import {
  EMPTY, Subject, pipe, switchMap, takeUntil
} from 'rxjs';

import type { Course } from './course.model';

type SignalPhase =
  | 'idle' | 'loading' | 'ready'
  | 'empty' | 'error' | 'cancelled';

interface SignalSearchState {
  readonly query: string;
  readonly phase: SignalPhase;
  readonly items: ReadonlyArray<Course>;
  readonly error: string | null;
}

const initialSignalState: SignalSearchState = {
  query: '',
  phase: 'idle',
  items: [],
  error: null
};

export const SignalCourseSearchStore = signalStore(
  withState<SignalSearchState>(initialSignalState),

  withMethods((store, http = inject(HttpClient)) => {
    const cancel$ = new Subject<void>();
    let generation = 0;

    inject(DestroyRef).onDestroy(() => {
      ++generation;
      cancel$.next();
      cancel$.complete();
    });

    return {
      search: rxMethod<string>(
        pipe(
          switchMap(raw => {
            const query = raw.trim();
            const mine = ++generation;
            if (!query) {
              patchState(store, { ...initialSignalState });
              return EMPTY;
            }

            patchState(store, {
              query,
              phase: 'loading',
              items: [],
              error: null
            });

            return http.get<Course[]>('/api/courses', {
              params: { q: query }
            }).pipe(
              takeUntil(cancel$),
              tapResponse({
                next: courses => {
                  if (mine !== generation) return;
                  patchState(store, {
                    items: courses,
                    phase: courses.length ? 'ready' : 'empty',
                    error: null
                  });
                },
                error: () => {
                  if (mine !== generation) return;
                  patchState(store, {
                    items: [],
                    phase: 'error',
                    error: 'Không tải được khóa học.'
                  });
                }
              })
            );
          })
        )
      ),

      cancel(): void {
        if (store.phase() !== 'loading') return;
        ++generation;
        patchState(store, {
          phase: 'cancelled',
          error: null
        });
        cancel$.next();
      },

      clear(): void {
        ++generation;
        patchState(store, { ...initialSignalState });
        cancel$.next();
      }
    };
  })
);
```

Trong `switchMap`, query rỗng trả `EMPTY` — Observable **complete mà không phát value** — đồng thời reset phase về `idle`. Điều này khác hoàn toàn HTTP 200 có body `[]`: HTTP success rỗng **có một next chứa mảng rỗng**, nên state trở thành `empty`. Không dùng `[]` để giả làm response thành công khi chỉ muốn dừng request.

`rxMethod` dùng stream nội bộ được gắn vào lifetime của Store. `cancel$` dừng inner HTTP mà không destroy method, nên lần `store.search('angular')` tiếp theo vẫn hoạt động. `generation` đảm bảo callback không còn là owner không patch state; với Promise ngoài RxJS cần token/AbortSignal riêng.

### 14.2. Kiểm thử SignalStore trực tiếp từ Signals

Tệp `signal-course-search.store.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SignalCourseSearchStore }
  from './signal-course-search.store';

describe('SignalCourseSearchStore: four branches', () => {
  let store: InstanceType<typeof SignalCourseSearchStore>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        SignalCourseSearchStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    store = TestBed.inject(SignalCourseSearchStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));

  function expectGet(query: string) {
    return http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === query
    );
  }

  it('success và empty là hai trạng thái khác nhau', () => {
    store.search('angular');
    expect(store.phase()).toBe('loading');
    expectGet('angular').flush([{ id: 'C-101', title: 'Angular' }]);
    expect(store.phase()).toBe('ready');
    expect(store.items().length).toBe(1);

    store.search('none');
    expectGet('none').flush([]);
    expect(store.phase()).toBe('empty');
    expect(store.items()).toEqual([]);
  });

  it('HTTP failure không làm rxMethod ngừng nhận Retry', () => {
    store.search('angular');
    expectGet('angular').flush(
      { message: 'Unavailable' },
      { status: 503, statusText: 'Service Unavailable' }
    );
    expect(store.phase()).toBe('error');

    store.search('angular');
    expect(store.phase()).toBe('loading');
    expectGet('angular').flush([{ id: 'C-101', title: 'Angular' }]);
    expect(store.phase()).toBe('ready');
  });

  it('Cancel hủy GET; Retry cùng query vẫn chạy', () => {
    store.search('angular');
    const pending = expectGet('angular');
    store.cancel();

    expect(pending.cancelled).toBeTrue();
    expect(store.phase()).toBe('cancelled');

    store.search('angular');
    expectGet('angular').flush([]);
    expect(store.phase()).toBe('empty');
  });
});
```

NgRx SignalStore không tự tạo global NgRx action cho mỗi `patchState`, vì vậy không dùng `provideMockActions` như công cụ duy nhất để test bốn nhánh của nó. Đọc `store.phase()`/`store.items()` và dùng HttpTestingController cho GET/cancel.

### 14.3. Scope của SignalStore vẫn cần test

Khi Store được cung cấp bằng `providers:[SignalCourseSearchStore]` trong một routed component, injector destroy sẽ dọn subscription của `rxMethod` và callback `DestroyRef`. Nếu Store là root scoped, navigation của một component **không tự destroy Store**.

Trong ứng dụng, test bằng component host có provider riêng, tạo GET pending, `fixture.destroy()` rồi expect `pending.cancelled===true`. Chỉ assert không có exception khi destroy chưa đủ chứng minh teardown.

## 15. Các đường biên khiến bốn test happy-path chưa đủ

### 15.1. `EMPTY` khác HTTP 200 `[]`

`CourseSearchApi.find` thông thường emit **một mảng** rồi complete hoặc error. Một wrapper sai có thể trả RxJS `EMPTY`: complete không có `next`. Nếu Effect chỉ có `map(success)`/`catchError(failure)`, nó không nhận next hay error và Store có thể **kẹt loading**.

Effect mẫu đã dùng `throwIfEmpty` để biến completion không phát giá trị thành lỗi hợp đồng:

```ts
defer(() => this.api.find(context, query)).pipe(
  throwIfEmpty(
    () => new Error('Search service emitted no result')
  ),
  map(courses => searchSucceeded({ /* captured identity */ })),
  catchError(error => of(searchFailed({ /* ... */ })))
);
```

**Thứ tự operator:** `throwIfEmpty` đứng **trước `takeUntil(stop$)`**, để Cancel không bị lẫn với lỗi “service completed without a result”. Trong test riêng, thay API bằng fake trả `EMPTY`:

```ts
import { EMPTY } from 'rxjs';
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { CourseSearchApi } from './course-search.api';
import { CourseSearchEffects } from './course-search.effects';
import { courseSearchReducer } from './course-search.reducer';
import { selectCourseSearchState }
  from './course-search.selectors';
import {
  contextSelected, searchRequested
} from './course-search.actions';

it('API complete mà không emit -> failure, không kẹt loading', () => {
  TestBed.configureTestingModule({
    providers: [
      provideStore({ courseSearch: courseSearchReducer }),
      provideEffects(CourseSearchEffects),
      { provide: CourseSearchApi, useValue: { find: () => EMPTY } }
    ]
  });

  const store = TestBed.inject(Store);
  const state = store.selectSignal(selectCourseSearchState);
  store.dispatch(contextSelected({
    context: {
      tenantId: 'T-1', userId: 'U-1',
      permissionScope: 'courses:read'
    }
  }));
  store.dispatch(searchRequested({
    requestId: 1, query: 'angular'
  }));

  expect(state().phase).toBe('error');
  expect(state().error).not.toBeNull();
  expect(state().activeRequestId).toBeNull();
});
```

Test này thuộc **một TestBed riêng**, không đặt bên trong `describe` ở mục 10 nếu trước đó đã tạo HTTP backend thật rồi mới override API. Nên cô lập mock providers trong từng suite.

### 15.2. `NEVER`: không có response thì chỉ Cancel/timeout mới giải phóng chờ

`NEVER` không next, không error và không complete. Với Effect mẫu **chưa bật timeout**, phase sẽ duy trì `loading` cho tới khi Cancel/search B/context change. Đây là hành vi cần được **định nghĩa** trong contract. Nếu sản phẩm yêu cầu timeout 10 giây, phải thêm `timeout({ first: 10_000 })` vào inner (và test bằng virtual scheduler), không mong tự có timeout mặc định.

Một test pure RxJS cho vòng đời cancellation:

```ts
import { NEVER, finalize, Subject, takeUntil } from 'rxjs';

it('Cancel unsubscribe một nguồn NEVER', () => {
  const cancel$ = new Subject<void>();
  let teardownCount = 0;
  const values: unknown[] = [];

  const subscription = NEVER.pipe(
    takeUntil(cancel$),
    finalize(() => teardownCount++)
  ).subscribe(value => values.push(value));

  expect(teardownCount).toBe(0);
  cancel$.next();

  expect(subscription.closed).toBeTrue();
  expect(teardownCount).toBe(1);
  expect(values).toEqual([]);
});
```

Test kiểm subscription teardown, không kiểm toàn bộ NgRx wiring; muốn chứng minh `searchCancelled` thực sự chạm tới HTTP, dùng integration test mục 10.8.

### 15.3. `finalize` có thể phá loading khi A bị hủy để chạy B

Đây là anti-pattern phổ biến:

```ts
// Sai: cleanup A có thể ghi đè trạng thái request B.
actions$.pipe(
  ofType(searchRequested),
  tap(() => patchState(store, { phase: 'loading' })),
  switchMap(action =>
    api.find(action.query).pipe(
      finalize(() => patchState(store, { phase: 'idle' }))
    )
  )
);
```

Thứ tự khi B tới:

```text
T0 B đi qua tap -> phase=loading
T1 switchMap unsubscribe A
T2 finalize(A) -> phase=idle
T3 B đang HTTP pending, nhưng UI có thể không loading!
```

Thay vì đặt idle vô điều kiện trong `finalize`, hãy để **reducer xử lý terminal state từ action success/failure/cancel**, và đặt loading khi `searchRequested` được reducer chấp nhận. Kết quả action A sẽ bị guard theo identity; teardown A không được patch state B.

**Test phải bắt lỗi tại T3**: dispatch B, giữ HTTP B pending, assert state vẫn `loading(B)`; đừng chỉ flush B rồi assert cuối cùng `ready`, vì bug spinner có thể chỉ xuất hiện trong khoảng chờ.

### 15.4. Cancel không nhất thiết tạo `complete` tới observer

Một `Observable` có thể kết thúc theo ba cách: `complete`, `error` hoặc **consumer unsubscribe**. `finalize` chạy với cả ba, nhưng unsubscribe không tự gọi callback `complete` của observer.

```ts
import { Observable, finalize } from 'rxjs';

it('unsubscribe dọn nguồn, không giả lập observer.complete', () => {
  let teardownCount = 0;
  let completeCount = 0;
  let finalizeCount = 0;

  const source$ = new Observable<number>(subscriber => {
    subscriber.next(1);
    return () => { teardownCount++; };
  });

  const subscription = source$.pipe(
    finalize(() => finalizeCount++)
  ).subscribe({
    next: () => {},
    complete: () => { completeCount++; }
  });

  subscription.unsubscribe();
  expect(teardownCount).toBe(1);
  expect(finalizeCount).toBe(1);
  expect(completeCount).toBe(0);
});
```

NgRx reducer chỉ chuyển `cancelled` vì có **action `searchCancelled`**, không suy ra Cancel từ `complete` của HTTP. Nếu network bị abort do query B thay A mà không có explicit Cancel, state chuyển `loading(B)` chứ không phải `cancelled(A)`.

### 15.5. Retry do route/context đã đổi

Một lỗi 503 thuộc user A có thể xuất hiện trước khi user logout; sau logout, nút Retry còn hiển thị do component chưa reset. Command Retry phải kiểm **context hiện hành** và server vẫn phải authorize. Trong reducer mẫu, thiếu context khiến `searchRequested` bị bỏ. Khi context B đã active, Retry của cùng text query tạo GET cho B, không được lấy cache/error/result cũ của A.

Test cần ít nhất:

1. A search pending.
2. `sessionCleared` → HTTP A cancelled, state không còn items/error.
3. Dispatch Retry trước khi có context → **không GET**.
4. `contextSelected(B)` rồi Retry → GET cho tenant B.
5. Stale action A dù mang cùng request ID/query không commit.

Nếu Store persist dữ liệu user, phải xét localStorage/IndexedDB/Service Worker/SSR cache và quyền tenant riêng; test reducer không tự xóa được tất cả các tầng ấy.

### 15.6. Error mapping của HTTP 401/403/429

HTTP 401 có thể yêu cầu login lại; 403 là thiếu quyền; 429 là rate-limit. UI test cần kiểm **không lộ nội dung error thô**, nhưng có thể kiểm một message/code phù hợp. Tầng auth/session coordinator (không phải Effect search tự động redirect tùy tiện) quyết định xử lý đăng nhập, refresh token hoặc logout theo chính sách.

Nếu HTTP interceptor đã tự refresh token và retry một request 401, integration test có thể quan sát nhiều HTTP attempts. Khi đó test phải nêu rõ **ai sở hữu retry**: interceptor hay Effect, tránh cả hai tự retry làm request nhân lên.

### 15.7. Backend hủy xử lý không thể suy ra từ `cancelled`

`pending.cancelled===true` chứng minh HttpClient subscription bị hủy phía client. Server có thể đã nhận request, xử lý và ghi log. Với GET, đó là chi phí; với mutation, đó có thể là thay đổi nghiệp vụ. Các yêu cầu idempotency, transactional consistency, rollback và authorization cần backend/API tests, không kiểm đủ bằng NgRx Store tests.

### 15.8. Dữ liệu stale từ Promise không hợp tác AbortSignal

Không phải mọi API async đều trả Observable có teardown đúng. Một Promise không hỗ trợ abort có thể resolve sau khi user đã Cancel. Reducer `isCurrentResult` vẫn từ chối action cũ nếu identity không khớp.

Ví dụ deferred Promise:

```ts
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(yes => { resolve = yes; });
  return { promise, resolve };
}

it('callback Promise cũ không được commit khi generation đổi', async () => {
  const slow = deferred<string>();
  let generation = 1;
  let value: string | null = null;

  const pending = (async () => {
    const mine = generation;
    const result = await slow.promise;
    if (mine === generation) value = result;
  })();

  generation = 2; // Cancel hoặc request/context mới.
  slow.resolve('result A');
  await pending;

  expect(value).toBeNull();
});
```

Test chỉ chứng minh token guard bảo vệ state; Promise gốc vẫn chạy. Nếu API hỗ trợ `AbortController`, bổ sung test `signal.aborted===true` và test adapter tôn trọng AbortSignal. Không ghi rằng “đã hủy Promise” chỉ vì callback bỏ kết quả.

## 16. Hành vi concurrency: không chọn operator theo thói quen

Mỗi bài toán có hợp đồng khác khi hai command đến gần nhau. `switchMap` đúng với GET tìm kiếm latest-wins nhưng có thể sai với hành động lưu dữ liệu.

| Nghiệp vụ | Khi A pending, B tới | Operator thường phù hợp | Test bắt buộc |
| --- | --- | --- | --- |
| Tìm kiếm query mới nhất | Hủy subscription A, chạy B ngay | `switchMap` | A canceled, B ready, stale A không commit |
| Submit một form chống double-click | B bị bỏ khi A chưa hoàn tất | `exhaustMap` | Chỉ một HTTP khi A pending |
| Lệnh đồng bộ cần giữ thứ tự | B chờ A hoàn tất | `concatMap` | Không chạy B trước khi A complete |
| Tải nhiều item độc lập | A và B cùng chạy | `mergeMap` | Response gắn đúng ID, giới hạn concurrency |

### 16.1. Test hành vi latest-wins không phụ thuộc tên `switchMap`

```ts
import { TestScheduler } from 'rxjs/testing';
import {
  Observable, map, switchAll, switchMap
} from 'rxjs';

type Latest = (
  inputs$: Observable<string>,
  find: (query: string) => Observable<string>
) => Observable<string>;

const latestImplementations: ReadonlyArray<{
  name: string;
  run: Latest;
}> = [
  {
    name: 'switchMap',
    run: (inputs, find) =>
      inputs.pipe(switchMap(query => find(query)))
  },
  {
    name: 'map+switchAll',
    run: (inputs, find) =>
      inputs.pipe(
        map(query => find(query)),
        switchAll()
      )
  }
];

for (const implementation of latestImplementations) {
  it(implementation.name + ' hủy A để nhận B', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const commands = hot('-a---b--------|', {
        a: 'A', b: 'B'
      });
      const requestA = cold('-------x|', { x: 'old A' });
      const requestB = cold('--y|', { y: 'new B' });

      const result = implementation.run(
        commands,
        q => q === 'A' ? requestA : requestB
      );

      expectObservable(result).toBe('-------y------|', {
        y: 'new B'
      });
      expectSubscriptions(requestA.subscriptions)
        .toBe('-^---!');
      expectSubscriptions(requestB.subscriptions)
        .toBe('-----^--!');
    });
  });
}
```

Hai cách triển khai khác nhau cùng được chấp nhận vì **đều đáp ứng contract**: GET A subscribe frame 1, bị hủy frame 5 khi B tới, B phát ở frame 7. Test không đếm các operators bằng spy hoặc ép source chứa một chuỗi `pipe` chính xác.

Đây là test **thuần RxJS** cho flattening, không kiểm API URL/HTTP thật; phần `HttpTestingController` ở mục 10 mới kiểm wiring từ action đến HttpClient.

### 16.2. Test bỏ submit trùng với `exhaustMap`

Giả sử hợp đồng nghiệp vụ là “khi đang submit, bỏ các click khác”:

```ts
import { Observable, exhaustMap } from 'rxjs';

function submitOnceUntilFinished(
  clicks$: Observable<string>,
  submit: (id: string) => Observable<string>
): Observable<string> {
  return clicks$.pipe(exhaustMap(id => submit(id)));
}

it('click B trong lúc A pending bị bỏ; C sau đó chạy', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  const sent: string[] = [];

  scheduler.run(({ hot, cold, expectObservable }) => {
    const clicks = hot('-a-b----c------|', {
      a: 'A', b: 'B', c: 'C'
    });
    const result = submitOnceUntilFinished(clicks, id => {
      sent.push(id);
      return cold('----x|', { x: id });
    });

    expectObservable(result).toBe('-----a------c--|', {
      a: 'A', c: 'C'
    });
  });

  expect(sent).toEqual(['A', 'C']);
});
```

Đây là test theo **business concurrency policy**. Nếu người dùng có quyền sửa form và muốn submit B sau A, `exhaustMap` có thể **bỏ mất dữ liệu mới**; khi ấy contract nên là queue/cancel/replace khác và test phải đổi. `exhaustMap` cũng không cung cấp idempotency toàn hệ thống: backend vẫn phải xử lý duplicate transaction từ tab/thiết bị khác nếu nghiệp vụ cần.

### 16.3. Queue và parallel cần trạng thái theo từng operation

Với `concatMap`:

- B không được subscribe khi A chưa complete.
- Nếu A lỗi, phải quy định: dừng queue hay ghi lỗi A rồi tiếp tục B? `catchError` phải ở đúng scope.
- Khi logout, hàng đợi command phiên cũ phải bị vô hiệu hóa; hủy inner hiện tại **không tự chứng minh** mọi command đã queue được loại.

Với `mergeMap`:

- A và B có thể hoàn thành đảo thứ tự.
- Không dùng một `loading:boolean` chung cho nhiều IDs: A hoàn thành trước có thể tắt spinner của B.
- Test theo `pendingById`/`operationId` và `mergeMap(project, concurrency)` khi cần giới hạn số HTTP cùng lúc.

Thay `switchMap` bằng `mergeMap` trong bài tìm kiếm nên khiến test latest-wins **fail**, nhưng thay trong bài thumbnail độc lập có thể đúng. Test phải phản ánh hợp đồng, không áp cùng operator cho mọi loại command.

## 17. Ma trận kiểm thử NgRx để tránh bỏ sót

### 17.1. Bốn nhánh ở ba tầng

| Hành vi | Reducer unit test | Effect + HTTP integration | Component/Signals |
| --- | --- | --- | --- |
| Success có dữ liệu | `ready`, items, clear pending | Một GET, flush 200, action được áp | UI hiển thị Course |
| Success rỗng | `empty` khác `error` | Flush 200 `[]` | Hiện “Không có kết quả” |
| Failure 503 | `error`, message, clear pending | Flush 503; không giữ loading | Hiện cảnh báo an toàn |
| Retry sau failure | ID mới, loading, xóa error cũ | GET mới dù query giống nhau | Nút Retry hoạt động |
| Cancel | `cancelled`, bỏ pending | `pending.cancelled===true` | Nút Hủy và trạng thái |
| Retry sau Cancel | ID mới, loading | GET mới sau unsubscribe | UI không kẹt |
| A→B latest-wins | Stale A bị reject | HTTP A canceled, GET B | Loading/ready thuộc B |
| Reset query rỗng | `idle`, xóa query/items | Hủy A, không GET rỗng | Xóa input ngay |
| Context switch | Xóa data A, tăng epoch | Hủy GET A, GET B dùng URL B | Không hiển thị data A |
| Network error | `error` | `request.error(ProgressEvent)` | Cảnh báo phù hợp |
| Invalid payload | `error`, không upsert | Parse error từ response 200 | Không hiển thị giả success |
| Destroy owner | Theo policy Cancel/reset | HTTP teardown | Fixture.destroy có hiệu lực |

### 17.2. Điều gì thuộc scope của test nào?

**Unit reducer:** không có HTTP, chứng minh state acceptance, no mutation, no stale overwrite. Không chứng minh subscription đã unsubscribe.

**Effect-only marble:** kiểm action stream, timing, subscribe/unsubscribe cold API. MockStore cố định không tự chạy reducer.

**HTTP integration:** kiểm request thật của HttpClient **ở phía client**, URL/query, status, retry, cancellation. Không chứng minh backend authorization hay rollback mutation.

**Component:** kiểm FormControl, nút bấm, DOM và destroy; không dùng để kiểm mọi nhánh reducer thuần.

**Backend/API/E2E:** kiểm quyền tenant/user, idempotency, transaction, ETag/revision và các tầng cache. Không cố thay chúng bằng một `store.selectSignal()` test.

### 17.3. Test tốt nên thất bại với lỗi thực tế nào?

Một phương pháp đánh giá nhanh là thử *mutation testing theo tư duy*:

| Thay đổi sai trong implementation | Test cần fail |
| --- | --- |
| Đổi `switchMap` thành `mergeMap` | A không canceled, có thể ghi đè B |
| Bỏ `catchError` trong inner | Retry sau 503 không chạy |
| Bỏ `takeUntil(stop$)` | Cancel chỉ đổi UI nhưng GET vẫn pending |
| Bỏ guard `activeRequestId` | Stale success A được nhận vào B |
| Bỏ `epoch/contextKey` | Action user A có thể vào state user B |
| Đặt `distinctUntilChanged` lên tất cả commands | Retry cùng query không tạo GET |
| Bỏ xử lý query whitespace | GET rỗng/HTTP A không bị hủy |
| Map lỗi HTTP thành `[]` | 503 bị hiển thị “Không có kết quả” |
| Dùng `finalize` patch idle vô điều kiện | Spinner B tắt khi A teardown |
| Bỏ callback destroy Cancel trong page-owned root Effect | HTTP vẫn pending sau route leave |
| Dùng `retry({count:Infinity})` | GET storm và không có trạng thái failure terminal |

Nếu bộ test vẫn pass khi thay đổi sai trên vi phạm contract, suite cần bổ sung case/assertion ở đúng ranh giới. Ngược lại, một refactor hợp lệ từ `switchMap` sang `map + switchAll` với teardown tương đương **không nên tự động làm test fail** chỉ vì tên operator đổi.

## 18. Bảng lỗi thường gặp khi viết và chạy test

| Triệu chứng | Nguyên nhân | Cách sửa/kiểm |
| --- | --- | --- |
| Test success xanh nhưng UI không bao giờ loading | Flush trước khi assert state trung gian | Giữ GET pending rồi assert loading |
| Retry cùng query không có GET mới | `distinctUntilChanged` đặt trong commands chung | Dedupe typing, Retry phải là event |
| Sau HTTP 503 Effect không nhận action tiếp | `catchError` kết thúc outer `Actions$` | Catch trong inner, test failure→retry |
| Cancel đổi label nhưng GET còn chạy | Chỉ reducer patch, không unsubscribe | `takeUntil` + `TestRequest.cancelled` |
| `verify({ignoreCancelled:true})` xanh dù quên assert Cancel | Flag không thay assertion | Assert `pending.cancelled===true` |
| `expectNone('/api/courses')` không phát hiện URL có query | Matcher quá hẹp | Dùng predicate `req.url`/`req.params` |
| Query B vẫn hiển thị A | `mergeMap` hoặc thiếu request token | `switchMap` và reducer identity guard |
| GET A cancelled nhưng stale action vẫn sửa Store | Chỉ bảo vệ Effect, không bảo vệ reducer | Test dispatch action A muộn |
| Cancel xong Retry không chạy | `takeUntil` đặt trên outer source hoặc destroy Effect | Chỉ hủy inner, test Cancel→Retry |
| 200 `[]` bị coi là lỗi | Không phân biệt empty và failure | Test phase empty riêng |
| 503 bị coi là empty | `catchError(() => of([]))` | Map failure action, không giả success |
| Service `EMPTY` làm spinner kẹt | Không có next/error, chỉ complete | `throwIfEmpty` hoặc contract `defaultIfEmpty` |
| Service `NEVER` khiến loading vô hạn | Không có timeout/Cancel | Chính sách timeout/lifecycle riêng |
| Network error test dùng `flush(503)` | Nhầm lỗi mạng status 0 và HTTP status | `request.error(ProgressEvent)` |
| HTTP success nhưng items sai ID | Không validate payload / mapping | Test invalid response và IDs |
| Nút Retry disabled dù đã error | Selector/DOM binding sai | Component test click button |
| Component destroy nhưng HTTP vẫn pending | Effect root không có route ownership | Dispatch Cancel ở đúng owner |
| User B thấy data user A | Reset/session scope thiếu | Context+epoch, test switch |
| Same-context event vô cớ hủy GET | `stop$` hủy trên mọi contextSelected | Lọc key khác, test no-op |
| Action A trùng ID/query B được nhận | Chỉ guard ID/query | Thêm context/epoch |
| Test Effect mock không phát GET | MockStore chưa có pending snapshot | Seed MockStore đúng hoặc dùng Store thật |
| Marble test ghi sai frame | Hot/cold hoặc complete syntax sai | Diễn giải frame và dùng TestScheduler |
| Test timeout phải đợi 10s thật | Không inject virtual scheduler | TestScheduler.run/fakeAsync theo boundary |
| Test flaky khi chạy suite | Shared state, timer thật, unsub không dọn | Fixture riêng, scheduler riêng, verify |
| Test kỳ vọng server rollback khi Cancel | Nhầm client unsubscribe với transaction | Backend idempotency/rollback tests |
| Test đếm tên operators | Bám implementation hơn behavior | Given–When–Then, values+subscriptions |

### 18.1. Quy trình chẩn đoán test thất bại

1. **Lỗi ở input:** action nào được dispatch, query đã normalize chưa, request ID có mới không?
2. **Lỗi ở HTTP:** endpoint/method/params đúng chưa? Có bao nhiêu request pending? Có bị canceled không?
3. **Lỗi ở Effect:** catchError nằm trong inner không? `takeUntil` có hủy đúng request? Có double subscription?
4. **Lỗi ở reducer:** state có context/epoch/activeRequestId đúng không? Result A bị reject chưa?
5. **Lỗi ở selector/UI:** có đọc đúng feature key, đúng phase và đúng các điều kiện enable Retry/Cancel không?
6. **Lỗi ở timing:** fakeAsync clock/TestScheduler frame có đúng contract, hay test đang dựa vào thời gian thật?
7. **Lỗi ở test fixture:** đã khởi tạo context chưa? MockStore có cập nhật state khi dispatch action giả không?
8. **Lỗi ở backend giả:** đang dùng `flush([])` (success) hay `error(...)` (network)? Chúng khác nhau.

Đừng “chữa” test bằng cách thêm `tick(1000)` tùy tiện hoặc bỏ assertion `cancelled`. Hãy xác định **hợp đồng bị vi phạm ở đâu** và điều khiển thời gian/response một cách deterministic.

## 19. Bài tập thực hành

### Bài 1 — Viết Given–When–Then cho success

Người dùng U-1 ở tenant T-1 tìm `angular`. Backend trả HTTP 200:

```json
[
  {"id":"C-101","title":"Angular Signals"},
  {"id":"C-102","title":"RxJS trong Angular"}
]
```

Hãy mô tả state trước GET, trong khi GET pending và sau `flush`; chỉ ra URL/query, request ID và những field phải được xóa khi success. Nêu assertions đủ để phân biệt implementation đúng với implementation “không bao giờ đặt loading”.

### Bài 2 — Empty khác failure

Giả sử GET `q=none` trả HTTP 200 `[]`; GET `q=angular` trả HTTP 503. Cả hai có `items=[]`. Vì sao test `expect(items).toEqual([])` là chưa đủ? Viết ít nhất bốn assertions phân biệt hai kết cục ở Store.

### Bài 3 — Lỗi HTTP 503 rồi Retry cùng query

Timeline:

```text
T0 search(requestId=11, query='angular') -> GET A
T1 GET A: HTTP 503
T2 user click Retry
T3 search(requestId=12, query='angular') -> GET B
T4 GET B: HTTP 200 [C-101]
```

Viết expected state qua T0–T4. Nếu pipeline đặt `distinctUntilChanged` trên mọi `searchRequested` chỉ theo query, test nào phải fail? Nếu `catchError` kết thúc outer Effect ở T1, test nào phải fail?

### Bài 4 — Cancel thực sự hay chỉ đổi UI?

Một reducer xử lý `searchCancelled` đúng, nhưng Effect quên `takeUntil`. Khi user bấm Hủy lúc GET pending, state lập tức thành `cancelled`. Vì sao test chỉ assert phase cancelled sẽ xanh giả? Hãy viết đoạn kiểm với `HttpTestingController` và nêu giới hạn của `TestRequest.cancelled`.

### Bài 5 — Cancel rồi Retry

Lúc `requestId=20` đang pending, user Cancel. Sau đó Retry cùng query phát `requestId=21`. Hãy nêu những điều phải chứng minh ở **reducer** và ở **Effect/HTTP**. Lỗi gì xảy ra nếu `takeUntil` nằm ngoài `switchMap`?

### Bài 6 — A trả chậm hơn B

Hai GET cùng context:

```text
T0 search(31, 'angular'): GET A pending
T1 search(32, 'rxjs'):    GET B pending
T2 GET B trả [{id:'R-1',title:'RxJS'}]
T3 Một adapter cũ dispatch searchSucceeded(requestId=31)
```

Expected `query/items/phase` cuối là gì? Tại T1 cần assert HTTP A thế nào? Tại T3 cần unit test reducer thế nào? Vì sao không nên cố `flush` vào TestRequest A đã cancelled?

### Bài 7 — Query rỗng làm reset

User đang có GET `angular` pending rồi xóa hết input. Trong UI, lệnh Clear cần có hiệu lực ngay dù typing có debounce 300 ms. Thiết kế handler và expected state/HTTP; nêu test nào kiểm rằng không có GET với query rỗng.

### Bài 8 — Chuyển user/tenant khi request còn pending

User A gửi GET `id=1,q=angular` ở epoch 3, sau đó logout. User B đăng nhập, cũng gửi GET `id=1,q=angular` ở epoch 5. Result A tới muộn. Hãy viết identity fields và reducer guard cần có, tạo một unit test từ chối result A, rồi nêu integration test cần thêm.

### Bài 9 — 401, 403, 429, status 0

Hãy phân biệt lỗi unauthorized, forbidden, rate-limit và network:

1. Test nào dùng `flush(...,{status:401})`?
2. Test nào dùng `request.error(new ProgressEvent(...))`?
3. Những lỗi nào thường không tự retry vô hạn?
4. Tại sao không render `HttpErrorResponse.error` nguyên văn?

### Bài 10 — Retry tự động tối đa hai lần

`retry({count:2})` và policy backoff 100 ms rồi 200 ms. HTTP attempts 1 và 2 trả 503, attempt 3 thành công. Hãy tính số HTTP attempts và tổng thời gian chờ tối thiểu trước attempt 3. Viết test virtual time chứng minh đúng số lần; phân biệt manual Retry với retry operator.

### Bài 11 — Hủy trong backoff

GET attempt 1 lỗi 503; retry timer sẽ phát sau 500 ms. User Cancel ở mốc 200 ms. Nếu cancellation bọc đúng toàn chuỗi retry, còn HTTP attempt 2 không? Hãy viết test với `TestScheduler` và test gì cần kiểm tại Store khi người dùng Cancel.

### Bài 12 — `EMPTY`, `NEVER` và HTTP 200 `[]`

Một API wrapper đôi lúc complete không emit, đôi lúc không complete. Hãy nêu:

- Trạng thái mong đợi với HTTP 200 body `[]`.
- Nếu wrapper trả `EMPTY`, `throwIfEmpty` giải quyết vấn đề gì?
- Nếu wrapper trả `NEVER`, cần timeout/Cancel như thế nào?
- Có được xem Cancel là error “Service emitted no result” không?

### Bài 13 — Loading sai bởi `finalize` của A

Code có dạng:

```ts
actions$.pipe(
  tap(() => setLoading(true)),
  switchMap(action =>
    api.find(action.query).pipe(
      finalize(() => setLoading(false))
    )
  )
);
```

A đang pending, B đến. Hãy mô tả thứ tự `tap(B) → unsubscribe(A) → finalize(A)`, nêu sai lệch UI và sửa. Test phải assert gì **trước** khi flush B?

### Bài 14 — Component destroy và Store scope

`CourseSearchEffects` được provide ở root, `CourseSearchComponent` bị destroy khi người dùng đổi route. Có đảm bảo HTTP đang pending bị unsubscribe không? Nếu không, đề xuất policy owner và test fixture. So sánh với SignalStore component-scoped có `rxMethod`.

### Bài 15 — Refactor-resilient test suite

Nhóm phát triển đổi implementation GET từ `switchMap` sang `map + switchAll` nhưng giữ behavior. Một test cũ kiểm source text chứa `switchMap` và fail. Đề xuất **ma trận 3 tầng** test cho bốn nhánh success/failure/cancel/retry, thêm latest-wins, context switch, 200 `[]`, EMPTY/NEVER và timeout. Nêu ba implementation sai mà suite phải phát hiện, cùng ít nhất hai thứ suite **không nên đòi giống nhau** sau refactor.

## 20. Đáp án và gợi ý tự đối chiếu

### Bài 1 — Success phải đi qua loading

Với context A, dispatch `searchRequested({requestId:11,query:'angular'})`. **Trước request**: phase `idle`. **Sau dispatch/trước flush**: phase `loading`, query `angular`, `activeRequestId=11`, `items=[]`, `error=null`. HTTP phải là một GET:

```text
GET /api/tenants/T-1/courses?q=angular
```

Sau `flush([{id:'C-101',...},{id:'C-102',...}])`: phase `ready`, đúng hai items, `activeRequestId=null`, `error=null`. Assertions quan trọng:

```ts
search(11, 'angular');
expect(state().phase).toBe('loading');
expect(state().activeRequestId).toBe(11);

const pending = expectGet('T-1', 'angular');
pending.flush([
  { id: 'C-101', title: 'Angular Signals' },
  { id: 'C-102', title: 'RxJS trong Angular' }
]);

expect(state().phase).toBe('ready');
expect(state().items.map(c => c.id))
  .toEqual(['C-101', 'C-102']);
expect(state().error).toBeNull();
expect(state().activeRequestId).toBeNull();
```

`search`, `state` và `expectGet` là helper của integration test mục 10. Đoạn này không đứng độc lập ngoài `describe` khi chưa khai báo helper. Assert `loading` khi GET còn pending mới phân biệt implementation đúng với implementation chỉ gán ready ở cuối.

### Bài 2 — Empty và failure

HTTP 200 `[]`:

```ts
expect(state().phase).toBe('empty');
expect(state().items).toEqual([]);
expect(state().error).toBeNull();
expect(state().activeRequestId).toBeNull();
```

HTTP 503:

```ts
expect(state().phase).toBe('error');
expect(state().items).toEqual([]);
expect(state().error).toBe('Máy chủ đang gặp sự cố.');
expect(state().activeRequestId).toBeNull();
```

Chỉ `items=[]` không cho biết có query chưa, đang loading, đã tải rỗng, đã hủy hay đang lỗi. UI cần **phase**.

### Bài 3 — Failure rồi Retry cùng query

```text
T0: phase=loading, query=angular, requestId=11, error=null
T1: phase=error,   query=angular, requestId=null, error!=null
T2: dispatch searchRequested #12, query vẫn angular
T3: phase=loading, requestId=12, error=null
    Một GET mới cùng URL được gửi.
T4: phase=ready, items=[C-101], requestId=null, error=null
```

`distinctUntilChanged` đặt trên toàn `searchRequested` có thể loại lệnh thứ hai, khiến `expectGet` của Retry fail. `catchError` đặt sai scope làm outer Effect complete sau T1, cũng khiến `expectGet` thứ hai fail dù reducer có thể tự vào loading. Integration test phải kiểm **cả state loading và HTTP mới**, không chỉ một trong hai.

### Bài 4 — Cancel phải có HTTP teardown

Reducer update đúng `cancelled` nhưng thiếu `takeUntil` thì GET vẫn pending. Test:

```ts
search(11, 'angular');
const pending = expectGet('T-1', 'angular');
store.dispatch(searchCancelled());

expect(state().phase).toBe('cancelled');
expect(state().activeRequestId).toBeNull();
expect(pending.cancelled).toBeTrue();
```

`TestRequest.cancelled` chỉ chứng minh subscription phía client đã bị unsubscribe; không chứng minh server dừng GET hoặc rollback mutation.

### Bài 5 — Cancel rồi Retry

**Reducer:** Cancel #20 xóa active ID, giữ phase cancelled; request #21 cùng query vào loading với ID 21; success #20 tới muộn bị bỏ; success #21 hợp lệ chuyển ready/empty.

**Effect:** Cancel #20 khiến HTTP cũ `cancelled===true`; request #21 tạo GET mới; outer Actions$ vẫn sống. Nếu `takeUntil` đặt **ngoài `switchMap`**, Cancel có thể complete toàn Effect khiến GET #21 không bao giờ được gửi; HTTP integration test Cancel→Retry sẽ fail.

### Bài 6 — B thay A và stale result

Sau T2: `query='rxjs'`, `items=[R-1]`, `phase='ready'`. T3 phát action success của A phải bị reducer từ chối, nên state **vẫn như T2**. Ở T1, assert:

```ts
expect(requestA.cancelled).toBeTrue();
expect(state().phase).toBe('loading');
expect(state().query).toBe('rxjs');
```

Tại T3, reducer unit test:

```ts
const afterLateA = courseSearchReducer(
  stateAfterB,
  oldSuccessA
);
expect(afterLateA).toBe(stateAfterB);
```

`stateAfterB` và `oldSuccessA` là fixtures của đề. Đừng flush một `TestRequest` đã cancel; NgRx action từ nguồn không hợp tác nên được mô phỏng **ở reducer boundary**.

### Bài 7 — Clear tức thời

Handler:

```ts
clear(): void {
  queryControl.setValue('', { emitEvent: false });
  commands.search('');
}
```

Reducer về `idle`, xóa `query/items/error/pending`. Effect `switchMap` nhận command whitespace, unsubscribe GET trước rồi trả `EMPTY`. Test:

```ts
const pending = expectGet('T-1', 'angular');
commands.search('');
expect(pending.cancelled).toBeTrue();
expect(state().phase).toBe('idle');
http.expectNone(req =>
  req.method === 'GET' &&
  req.url.endsWith('/courses')
);
```

Đừng chỉ gán `query=''` trên UI mà không dispatch một command đủ để cancel HTTP.

### Bài 8 — Context/epoch chống ID trùng phiên

Identity:

```ts
interface Identity {
  requestId: number;
  query: string;
  contextKey: string;
  epoch: number;
}
```

Reducer chỉ nhận response khi **requestId, query, contextKey, epoch đều khớp** active state; phase còn loading. Sau `sessionCleared`, epoch tăng; khi B đăng nhập tiếp tục tăng. Action A epoch 3, context key A phải bị từ chối dù ID/query trùng B. Unit test:

```ts
const afterLateA = courseSearchReducer(
  pendingB,
  searchSucceeded({
    requestId: 1,
    query: 'angular',
    epoch: 3,
    contextKey: contextKey(userA),
    courses: [{ id: 'A-OLD', title: 'Riêng A' }]
  })
);
expect(afterLateA).toBe(pendingB);
```

Integration test giữ GET A pending, logout/context B, assert A canceled; GET B độc lập và không render Course A. Backend/API test vẫn phải xác minh B không thể đọc dữ liệu tenant A bằng cách sửa URL.

### Bài 9 — Status codes và quyền

401/403/429 dùng `request.flush(body,{status,statusText})` để mô phỏng **backend error**. Lỗi mạng status 0 dùng `request.error(new ProgressEvent('network error'))`. Không tự retry vô hạn 401/403; 429 phải tôn trọng rate limit/Retry-After theo policy. Dù 503 thường có thể retry có giới hạn, không bảo đảm backend sẵn sàng ngay lần kế tiếp.

Không render `HttpErrorResponse.error` raw vì nó có thể chứa stack traces, dữ liệu riêng, tokens hoặc thông tin nội bộ; Effect map sang message/code an toàn.

### Bài 10 — Retry tự động hai lần

`count=2` → **tối đa 3 attempts**. Với backoff 100 ms rồi 200 ms, attempt 3 bắt đầu **sớm nhất sau 300 ms** kể từ lỗi attempt 1, nếu bỏ qua thời gian thực hiện HTTP/timer scheduling khác. Test với `TestScheduler` có thể scale thời gian xuống 1/2 frames và assert:

```ts
expect(attempts).toBe(3);
// Nếu delay 2 và 4 frame:
expectObservable(result).toBe('------(x|)', { x: 'ok' });
```

**Manual Retry** phát action mới khi user bấm; **automatic retry** resubscribe cùng command, không tự tạo một `searchRequested` mới cho mỗi attempt. Bộ test phải biết chính sách nào đang được bật.

### Bài 11 — Cancel giữa backoff

Nếu retry timer 500ms nhưng Cancel ở 200ms và `takeUntil` bao **toàn pipeline retry**, timer bị unsubscribe, không có attempt 2. Một marble test:

```ts
const result$ = withTransientRetry(
  () => flakyHttp$,
  { maxRetries: 5, baseDelayMs: 500, scheduler }
).pipe(takeUntil(cancel$));

// Cancel trước khi timer retry hoàn tất.
// Kiểm số times request source được subscribe vẫn = 1.
```

Trong Store, Cancel phải xóa active ID và chuyển cancelled, không giữ spinner; action cũ về muộn bị reject. Không suy server rollback chỉ vì client đã cancel.

### Bài 12 — Ba kiểu không có Course

- HTTP 200 `[]` → có một `next([])`, Effect dispatch `searchSucceeded`, reducer phase `empty`.
- `EMPTY` → không có `next`, nên `throwIfEmpty` chuyển thành `searchFailed`/`error` theo contract adapter.
- `NEVER` → không có next/error/complete; cần Cancel, timeout hoặc owner destroy. Không tự “complete” nếu chưa có policy.
- `Cancel` → `takeUntil` unsubscribe request, **không phải lỗi “service emitted no result”**. Đặt `throwIfEmpty` bên trong `takeUntil` và test explicit Cancel không phát failure.

### Bài 13 — `finalize` và loading

Thứ tự B tới:

```text
tap(B)                 -> loading = true
switchMap unsubscribe A
finalize(A)            -> loading = false
HTTP B đang pending    -> UI sai vì spinner tắt
```

Giải pháp: reducer cập nhật loading khi nhận command B, còn `success/failure/cancelled` của **request hợp lệ** mới đổi phase terminal. Không patch idle vô điều kiện khi A finalize. Test giữ B pending, assert `state.phase==='loading'` và `query==='B'` **trước khi flush B**; nếu chỉ assert ready sau flush, có thể bỏ sót bug.

### Bài 14 — Component root Effect và scope

Không có bảo đảm tự động: root Effect còn sống sau component destroy. Nếu **page là owner duy nhất**, đăng ký `DestroyRef.onDestroy(() => commands.cancel())` như mục 8.3. Test tạo GET pending, `fixture.destroy()`, assert HTTP canceled và phase cancelled.

Với **SignalStore component-scoped** `providers:[SignalCourseSearchStore]`, `rxMethod` có lifecycle theo Store injector; test host destroy và check request cancelled. Nếu root-scoped SignalStore, route destroy cũng không tự hủy Store root. Nếu nhiều components share search, cần owner token/route coordinator để một component không cancel nhầm request của component khác.

### Bài 15 — Ma trận kiểm thử sau refactor

| Tầng | Hợp đồng | Test |
| --- | --- | --- |
| Reducer | Success có Course → ready | State transition + input immutability |
| Reducer | 200 `[]` → empty | Empty khác error |
| Reducer | Failure → error | Message, clear pending |
| Reducer | Cancel chặn stale success/failure | Identity guard |
| Reducer | Context A result không vào B | Epoch/context key |
| Effect/HTTP | Một command → một GET đúng URL/query | `expectOne` + params |
| Effect/HTTP | Cancel HTTP pending | `TestRequest.cancelled` |
| Effect/HTTP | B thay A, A unsubscribed | A→B race |
| Effect/HTTP | HTTP 503 rồi Retry same query | GET mới, Effect sống |
| Effect/HTTP | API `EMPTY`/`NEVER` | Error/timeout/Cancel policy |
| Component | UI loading/ready/empty/error | DOM khi request pending và sau response |
| Component | Nút Retry/Cancel hoạt động | Click handler + GET count |
| Component | Destroy cleanup theo owner | Fixture.destroy + canceled |

Ba thay đổi sai cần bị phát hiện: bỏ `takeUntil` làm Cancel không hủy HTTP; đưa `distinctUntilChanged` vào commands chặn Retry; bỏ identity guard làm stale A ghi đè B. Ngoài ra, bỏ catch inner phải khiến test HTTP 503→Retry fail.

**Hai điều không nên khóa khi refactor:** tên/số lượng operators trong source; số lần nội bộ `patchState` hoặc cách tách helpers khi observable behavior không đổi. Ngược lại, nếu sản phẩm quy định **debounce 300 ms**, **cancellation** và **error recovery**, những yêu cầu này vẫn phải được giữ và tests được phép fail nếu bị thay đổi.

## 21. Tổng kết và checklist kiểm thử

### 21.1. Bốn nhánh không chỉ là bốn giá trị state

Một bộ test đầy đủ cần xác nhận **trạng thái**, **HTTP side effect**, **lifecycle** và **tính hợp lệ của kết quả**:

1. **Success** — GET đúng URL/params; trong lúc pending phải loading; HTTP 200 có Course chuyển ready, `[]` chuyển empty; error và active request token được clear.
2. **Failure** — HTTP 503/network/validation tạo error, không biến thành empty; message an toàn; Effect vẫn có thể nhận command tiếp theo.
3. **Cancel** — Store chuyển cancelled/xóa active token; Effect unsubscribe HTTP đang pending; action result cũ không thể commit; Cancel không phải backend rollback.
4. **Retry** — tạo request ID mới và GET mới dù query giống hệt; lỗi cũ được clear khi retry bắt đầu; sau failure hoặc Cancel outer Effect vẫn sống.

Đối với user/tenant-specific data, thêm chiều **context/epoch**: từ chối action cũ của A sau khi B đã active, kể cả request ID và query có vẻ trùng nhau.

### 21.2. Sơ đồ các ranh giới kiểm thử

```mermaid
flowchart TD
  UI[UI: search / retry / cancel / clear] --> CMD[Commands / actions]
  CMD --> RED[NgRx Reducer]
  CMD --> EFF[NgRx Effects]
  EFF --> HTTP[HttpClient GET]
  HTTP --> EFF
  EFF --> RES[success / failure actions]
  RES --> RED
  RED --> SEL[Selectors / Store.selectSignal]
  SEL --> UI

  A[Reducer unit tests] -.-> RED
  B[Effects and HTTP tests] -.-> EFF
  B -.-> HTTP
  C[Component tests] -.-> UI
  D[Marble tests] -.-> EFF
```

Điểm chính:

- **Reducer** quyết định result action có được nhận vào state không.
- **Effect** quyết định subscribe/unsubscribe HTTP và map success/failure.
- **Component/Signals** quyết định phản hồi người dùng và lifetime owner.
- **Backend** quyết định quyền, dữ liệu canonical và transaction; những điều ấy không được suy hoàn toàn từ client tests.

### 21.3. Checklist trước khi merge

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Từng phase có định nghĩa rõ? | `idle/loading/ready/empty/error/cancelled` không bị trộn |
| Test success có assert loading lúc GET pending? | Có, trước `flush` |
| Có test 200 `[]`? | Phân biệt `empty` và `error` |
| HTTP 503 có map thành failure đúng không? | UI message an toàn, không giữ spinner |
| Network status 0 có test riêng? | Có `request.error(ProgressEvent)` |
| Retry cùng query tạo GET mới? | ID mới, `expectOne` thấy request mới |
| Error có giết outer Effect không? | Test 503→Retry thành công |
| Cancel có unsubscribe HTTP không? | `pending.cancelled===true` |
| Cancel rồi Retry còn hoạt động? | GET mới sau Cancel |
| Query B có hủy A? | A canceled, B loading/ready |
| Stale result action A có bị reducer bỏ? | Identity guard và unit test |
| Logout/đổi tenant có reset cache? | Dữ liệu A biến mất trước GET B |
| Trùng request ID/query nhưng khác context có bị từ chối? | Epoch/context guard |
| Query whitespace có hủy request cũ mà không GET mới? | Có test Reset/Clear |
| `EMPTY` khác `[]` và `NEVER`? | Có policy/error/timeout hoặc Cancel |
| Retry tự động có giới hạn attempts/backoff? | Có tests thời gian ảo khi bật |
| Nút UI/DestroyRef đúng owner? | Component fixture + HTTP teardown |
| HTTP matcher đúng khi URL có query parameters? | Predicate method/url/params |
| Test `MockStore` có snapshot đúng? | Có, hoặc dùng Store thật |
| Test không chỉ spy tên operators? | Assertions dựa behavior |
| Các tests có tính deterministic? | Fake backend, virtual time, không sleep thật |

### 21.4. Một test không cần chứng minh tất cả, nhưng suite cần đầy đủ

`expect(state.phase).toBe('cancelled')` là test hữu ích cho reducer. Nó không cần tự chứng minh HttpClient đã dừng. Ngược lại, `expect(pending.cancelled).toBeTrue()` xác nhận HTTP teardown nhưng không chứng minh action từ nguồn khác không thể ghi đè Store. **Gộp đúng các tầng bổ trợ nhau** mới đạt hợp đồng toàn tính năng.

Khi refactor một Effect sang cách cài đặt khác, hãy hỏi: người dùng và hệ thống được bảo đảm điều gì? Nếu vẫn nhận đúng data, đúng error, đúng quyền, hủy đúng request và Retry hoạt động, các test hành vi nên tiếp tục pass. Nếu chỉ vì thay tên `switchMap` thành một cấu trúc tương đương mà test fail, test đang bảo vệ **implementation**, không phải **hợp đồng**.

### 21.5. Kết luận

**Kiểm thử success, failure, cancel và retry của NgRx không dừng ở bốn nhánh reducer.** Cần đặt các mốc bất đồng bộ dưới quyền kiểm soát: giữ HTTP pending, flush success/error, cancel subscription, dispatch action lỗi thời, retry cùng query và chuyển session khi request đang bay. Với cách đó, suite vừa phát hiện race condition vừa cho phép cải tiến implementation mà không đánh mất hành vi đã cam kết.

## Tài liệu tham khảo

- [NgRx — Effects](https://ngrx.io/guide/effects): `createEffect`, `ofType`, flattening và xử lý lỗi trong inner stream.
- [NgRx — Testing Effects](https://ngrx.io/guide/effects/testing): cách test effect và đưa `Actions` giả vào môi trường.
- [NgRx — provideMockActions](https://ngrx.io/api/effects/testing/provideMockActions): cung cấp action Observable/factory khi test Effect cô lập.
- [NgRx — Store](https://ngrx.io/guide/store): actions, reducers, selectors và Store.
- [NgRx — Testing Store](https://ngrx.io/guide/store/testing): `MockStore`, `provideMockStore` và kiểm thử Store.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): memoized selectors và state dẫn xuất.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withMethods`, `patchState` và lifecycle.
- [NgRx — RxJS integration](https://ngrx.io/guide/signals/rxjs-integration): `rxMethod` và reactive method inputs.
- [NgRx — tapResponse](https://ngrx.io/api/operators/tapResponse): xử lý `next/error` trong inner observable.
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing): `provideHttpClientTesting`, `HttpTestingController`, `flush`, `error`, `verify` và cancelled requests.
- [Angular — HttpTestingController API](https://angular.dev/api/common/http/testing/HttpTestingController): `expectOne`, `expectNone`, `match` và `verify({ignoreCancelled})`.
- [Angular — HttpClient](https://angular.dev/guide/http/making-requests): HTTP Observables và unsubscribe.
- [Angular — Signals](https://angular.dev/guide/signals): Signal state và derived values.
- [Angular — RxJS interoperability](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và `takeUntilDestroyed`.
- [Angular — Testing](https://angular.dev/guide/testing): TestBed, runner/test environment và kiểm thử component.
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms): `FormControl.valueChanges`.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): `TestScheduler.run`, `hot`, `cold` và `expectSubscriptions`.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-wins và unsubscribe inner.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): teardown khi notifier emit.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): recover error trong long-lived streams.
- [RxJS — retry](https://rxjs.dev/api/operators/retry): giới hạn attempts và delay.
- [RxJS — timeout](https://rxjs.dev/api/operators/timeout): kết thúc chờ khi quá hạn.
- [RxJS — throwIfEmpty](https://rxjs.dev/api/operators/throwIfEmpty): completion không phát giá trị.
- [RxJS — finalize](https://rxjs.dev/api/operators/finalize): callback trên complete/error/unsubscribe.
- [MDN — HTTP status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status): phân biệt backend errors, quyền và rate limiting.













