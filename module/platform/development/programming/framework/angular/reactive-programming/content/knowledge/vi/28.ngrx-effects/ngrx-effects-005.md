# Đặt catchError để lỗi một yêu cầu không kết thúc effect lâu dài

Người dùng mở trang tìm khóa học trong Angular, tìm `"angular"` nhưng API trả lỗi HTTP 500. Giao diện cần báo lỗi và cho phép tiếp tục tìm `"rxjs"` mà không phải tải lại trang. Nếu lập trình viên đặt RxJS `catchError` **bên ngoài** `switchMap` của NgRx Effect, effect có thể phát một failure action rồi **complete**, khiến những search actions sau không còn được xử lý.

Bài này giải quyết chủ đề **“Đặt catchError để lỗi một yêu cầu không kết thúc effect lâu dài”** của chương **NgRx Effects**, module **ANGULAR_REACTIVE_PROGRAMMING**. Module học cách tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ, bất đồng bộ; kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

**Nguyên tắc trung tâm:** nếu lỗi của **một request** không được phép kết thúc effect đang lắng nghe **nhiều action**, hãy đặt `catchError` **trong Observable con do `switchMap`, `mergeMap`, `concatMap` hoặc `exhaustMap` trả về**. Lỗi được chuyển thành một giá trị có ý nghĩa (thường là failure action), còn luồng `Actions$` vẫn sống.

Sau bài học, bạn có thể:

1. Phân biệt **RxJS error notification** với **NgRx failure action**.
2. Giải thích cơ chế `catchError` thay stream và lý do catch ở ngoài có thể làm effect complete.
3. Thiết kế action, reducer, service và NgRx Effect có error boundary đúng từng request.
4. Giữ context `query`, `requestId`, loại lỗi cho success/failure và chống stale response.
5. Chọn `switchMap`, `mergeMap`, `concatMap`, `exhaustMap` theo hành vi nghiệp vụ.
6. Dùng `retry`, fallback hoặc `EMPTY` có chính sách; tránh retry mutation mù.
7. Xử lý các nguồn HTTP kết hợp, lỗi mapping, lỗi tạo Observable và audit effect.
8. Phân biệt NgRx Effects error handler với retry từng HTTP request.
9. Kiểm thử **lỗi lần đầu → action tiếp theo vẫn chạy** trên cùng effect subscription.
10. Kiểm thử cancellation, teardown, reducer guard và projector/Signal UI ở các tầng riêng.

## 1. Hai vòng đời: Actions$ và mỗi HTTP request

Một Effect lắng nghe **nhiều action** trong khoảng thời gian dài. Một HTTP Observable thường chỉ sống trong thời gian thực hiện **một request**.

```mermaid
flowchart LR
  U["UI / Router / Form"] --> A["NgRx Actions$"]
  A --> EF["Effect sống lâu"]
  EF --> H["HTTP request theo mỗi action"]
  H --> S["Succeeded action"]
  H --> F["Failed action"]
  S --> R["Reducer / Store"]
  F --> R
  R --> V["Selector / Signal / Template"]
```

| Luồng | Phạm vi mong muốn | Khi request lỗi |
| --- | --- | --- |
| `Actions$` | Dài hạn, xử lý các action tiếp theo | **Không** terminate chỉ do HTTP con lỗi |
| `HttpClient.get()` | Một request cụ thể | Có thể phát `error` terminal |
| Inner của `switchMap` | Mỗi query/ID | Bắt lỗi và hoàn tất inner đó |
| Observable effect output | Nhiều success/failure actions | Tiếp tục nhận action sau lỗi |
| `Store` | Snapshot trạng thái ứng dụng | Nhận failure action như dữ liệu thông thường |

Yêu cầu sản phẩm:

```text
Requested('angular', r1)  → GET A → HTTP 500
Failed('angular', r1)     → Store status='error'

Requested('rxjs', r2)     → GET B → HTTP 200
Succeeded('rxjs', r2)     → Store status='success'
```

Một test chỉ chứng minh `Failed(r1)` được phát **chưa đủ**. Test còn phải chứng minh **GET B có xảy ra sau khi GET A lỗi**.

## 2. RxJS `error` là terminal, failure action thì không

Một Observable có thể kết thúc bằng `complete` hoặc `error`, nhưng không tiếp tục `next` sau terminal notification.

```ts
import { concat, of, throwError } from 'rxjs';

const source$ = concat(
  of('A'),
  throwError(() => new Error('HTTP 500')),
  of('B'),
);

source$.subscribe({
  next: value => console.log('next', value),
  error: error => console.log('error', error.message),
  complete: () => console.log('complete'),
});

// next A
// error HTTP 500
// Không có next B hoặc complete.
```

`catchError` không “chữa” request đã lỗi. Nó **thay Observable lỗi bằng một Observable khác**:

```ts
import { catchError, of, throwError } from 'rxjs';

throwError(() => new Error('HTTP 500')).pipe(
  catchError(() => of('fallback')),
).subscribe({
  next: value => console.log(value), // fallback
  complete: () => console.log('complete'),
});
```

`of('fallback')` phát xong rồi **complete**. Nếu replacement này được đặt ở **outer effect**, toàn bộ luồng Effect có thể complete.

Phân biệt:

```ts
// Error notification: terminal của Observable.
throwError(() => new Error('HTTP 500'));

// Failure action: một object bình thường để effect emit bằng next.
courseSearchActions.failed({
  query: 'angular',
  requestId: 'r1',
  error: {
    code: 'server',
    message: 'Máy chủ tạm thời gặp sự cố.',
    retryable: true,
  },
});
```

Failure action **không làm kết thúc** `Actions$` hay Store. Nó chỉ báo một chuyển trạng thái nghiệp vụ thất bại.

## 3. Anti-pattern: `catchError` nằm sau `switchMap`

Giả định `actions$`, `api` và các action đã được định nghĩa:

```ts
// SAI khi effect phải tiếp tục nghe action sau lỗi.
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(courseSearchActions.requested),
    switchMap(({ query, requestId }) =>
      this.api.search(query).pipe(
        map(courses => courseSearchActions.succeeded({
          query, requestId, courses,
        })),
      ),
    ),

    // Sai phạm vi: catch toàn chuỗi Actions$.
    catchError(() => of(
      courseSearchActions.failed({
        query: 'unknown',
        requestId: 'unknown',
        error: {
          code: 'server',
          message: 'Không thể tải dữ liệu.',
          retryable: true,
        },
      }),
    )),
  ),
);
```

Khi request A lỗi:

1. Inner HTTP A phát error lên `switchMap`.
2. Error tới `catchError` nằm **sau** `switchMap`.
3. `catchError` unsubscribe phần upstream và thay **cả effect stream** bằng `of(Failed(...))`.
4. `of` phát failure action, rồi `complete`.
5. Effect có thể không còn lắng nghe `Actions$` để xử lý request B.

```text
Actions$:       ---A-----------B-------------------->
                   │
GET A:             └---# HTTP 500
Outer catch:           └─Failed(A)─|
Effect output:   -------Failed(A)---|   B bị mất
```

Trong sơ đồ, `#` là error, `|` là complete.

Có hai sai lầm: **làm chết luồng dài hạn** và **mất ngữ cảnh action** nếu catch ngoài phải dựng một failure action với ID chung chung. Nếu application vô tình dựa vào NgRx error handler để resubscribe các effect lỗi chưa bắt, ví dụ trên còn đặc biệt khó phát hiện vì `catchError` đã xử lý error và cho luồng **complete bình thường**.

## 4. Cách đúng: `catchError` nằm trong Observable con

```ts
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(courseSearchActions.requested),

    switchMap(({ query, requestId }) =>
      this.api.search(query).pipe(
        map(courses => courseSearchActions.succeeded({
          query,
          requestId,
          courses,
        })),

        // Đúng: boundary chỉ thuộc request hiện hành.
        catchError((error: unknown) => of(
          courseSearchActions.failed({
            query,
            requestId,
            error: normalizeHttpError(error),
          }),
        )),
      ),
    ),
  ),
);
```

Khi GET A lỗi, `catchError` thay **inner A** bằng `of(Failed(A))` rồi complete **inner A**. `switchMap` phía ngoài vẫn tiếp tục subscribe `Actions$` và có thể tạo inner B.

```text
Actions$:         ---Requested(A)-----Requested(B)------...-->
                             │                │
Inner HTTP A:                └--#             │
Inner replacement:              Failed(A)     │
Inner HTTP B:                                  └--Course B--|
Effect output:     -------Failed(A)---------Succeeded(B)---...
```

**Nguyên tắc nhận diện bằng ngoặc:**

```ts
// ĐÚNG:
switchMap(action =>
  api.call(action).pipe(
    map(result => succeeded(result)),
    catchError(error => of(failed(error))),
  ),
)
```

khác với:

```ts
// SAI:
switchMap(action =>
  api.call(action).pipe(map(result => succeeded(result))),
),
catchError(error => of(failed(error)))
```

Không phải `catchError` “bên ngoài luôn sai” trong mọi bài toán RxJS; nó sai **với mục tiêu giữ một effect lâu dài chạy tiếp sau lỗi của từng request**. Nếu có một luồng kết thúc sau một lần chạy có chủ đích, chính sách có thể khác.

## 5. Mô hình dữ liệu và action thống nhất

Ta thiết kế tính năng tìm khóa học theo query, có `requestId` để định danh **mỗi lượt**.

```ts
// course-search.model.ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'beginner' | 'advanced';
}

export type SearchErrorCode =
  | 'network'
  | 'unauthorized'
  | 'not-found'
  | 'server'
  | 'unknown';

export interface SearchError {
  readonly code: SearchErrorCode;
  readonly message: string;
  readonly retryable: boolean;
}

export type SearchStatus = 'idle' | 'loading' | 'success' | 'error';

export interface SearchState {
  readonly query: string;
  readonly requestId: string | null;
  readonly status: SearchStatus;
  readonly courses: readonly Course[];
  readonly error: SearchError | null;
}
```

Action creators:

```ts
// course-search.actions.ts
import { createActionGroup, emptyProps, props } from '@ngrx/store';
import type { Course, SearchError } from './course-search.model';

export const courseSearchActions = createActionGroup({
  source: 'Course Search',
  events: {
    'Requested': props<{
      query: string;
      requestId: string;
    }>(),
    'Succeeded': props<{
      query: string;
      requestId: string;
      courses: readonly Course[];
    }>(),
    'Failed': props<{
      query: string;
      requestId: string;
      error: SearchError;
    }>(),
    'Cleared': emptyProps(),
  },
});
```

Ví dụ action:

```ts
courseSearchActions.requested({
  query: 'angular',
  requestId: 'r1',
});
```

`requestId` được cấp **ngoài reducer** bởi một UI/facade/service có scope đúng. Nếu Store tồn tại lâu hơn component, không dùng một counter tự reset tại mỗi component mount rồi tạo cùng ID cho những lượt khác nhau. Có thể dùng UUID ở browser hoặc service cấp ID ở phạm vi feature.

Với query chỉ gồm whitespace, ví dụ UI ở phần sau sẽ dispatch `Cleared` thay vì `Requested`. Không phải hệ thống nào cũng chọn chính sách này: API tìm tất cả khi query rỗng là trường hợp hợp lệ nếu được mô tả rõ.

## 6. Reducer: failure là chuyển trạng thái thuần có owner

```ts
// course-search.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { courseSearchActions } from './course-search.actions';
import type { SearchState } from './course-search.model';

export const initialSearchState: SearchState = {
  query: '',
  requestId: null,
  status: 'idle',
  courses: [],
  error: null,
};

export const courseSearchReducer = createReducer(
  initialSearchState,

  on(courseSearchActions.requested,
    (state, { query, requestId }): SearchState => ({
      ...state,
      query,
      requestId,
      status: 'loading',
      courses: [],
      error: null,
    }),
  ),

  on(courseSearchActions.succeeded,
    (state, { requestId, courses }): SearchState =>
      state.requestId !== requestId
        ? state
        : {
            ...state,
            status: 'success',
            courses,
            error: null,
          },
  ),

  on(courseSearchActions.failed,
    (state, { requestId, error }): SearchState =>
      state.requestId !== requestId
        ? state
        : {
            ...state,
            status: 'error',
            courses: [],
            error,
          },
  ),

  on(courseSearchActions.cleared,
    (): SearchState => initialSearchState,
  ),
);
```

Bất biến cần kiểm tra:

- `Requested(r1)` → `loading`, `requestId='r1'`.
- `Failed(r1)` → `error` nhưng **Effect không kết thúc**.
- `Requested(r2)` → `loading`, xóa lỗi cũ.
- `Succeeded(r2)` → `success` và danh sách mới.
- `Failed(r1)` **đến muộn** khi đang loading r2 → trả **chính state cũ** (`no-op`).
- `Cleared` trả về `idle` và không giữ requestId cũ.

Một reducer có guard request ID không tự hủy HTTP cũ. Một `switchMap` hủy HTTP cũng không tự bảo vệ các action đến từ nguồn không chịu cancellation. Hai tầng bổ trợ cho nhau.

## 7. Service `HttpClient` không tự subscribe hoặc dispatch

```ts
// courses-api.service.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Course } from './course-search.model';

@Injectable({ providedIn: 'root' })
export class CoursesApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Course[]> {
    return this.http.get<readonly Course[]>(
      '/api/courses',
      { params: { q: query } },
    );
  }
}
```

`HttpClient.get` trả một **cold Observable**. Mỗi subscription có thể tạo request riêng. `GET` thường phát response một lần rồi complete hoặc error.

- API service không cần `subscribe()` để kết quả về.
- Effect giữ quyền subscribe vào request qua flattening operator.
- Khi unsubscribe trước response, client có thể hủy request đang chờ.
- Cancellation phía client không bảo đảm backend chưa nhận hoặc chưa xử lý yêu cầu.

**Không chuyển nguyên `HttpErrorResponse` vào NgRx state** chỉ vì Error là một object. Nên map lỗi sang payload có kiểu, dễ serialize và không chứa dữ liệu nhạy cảm.

## 8. Chuẩn hóa lỗi HTTP thành payload hữu hạn

```ts
// search-errors.ts
import { HttpErrorResponse } from '@angular/common/http';
import type { SearchError } from './course-search.model';

export function normalizeHttpError(error: unknown): SearchError {
  if (!(error instanceof HttpErrorResponse)) {
    return {
      code: 'unknown',
      message: 'Không thể hoàn thành yêu cầu.',
      retryable: false,
    };
  }

  if (error.status === 0) {
    return {
      code: 'network',
      message: 'Không thể kết nối. Hãy kiểm tra đường truyền.',
      retryable: true,
    };
  }

  if (error.status === 401 || error.status === 403) {
    return {
      code: 'unauthorized',
      message: 'Bạn không có quyền thực hiện thao tác này.',
      retryable: false,
    };
  }

  if (error.status === 404) {
    return {
      code: 'not-found',
      message: 'Không tìm thấy dữ liệu yêu cầu.',
      retryable: false,
    };
  }

  if (error.status >= 500) {
    return {
      code: 'server',
      message: 'Máy chủ tạm thời gặp sự cố.',
      retryable: true,
    };
  }

  return {
    code: 'unknown',
    message: 'Không thể hoàn thành yêu cầu.',
    retryable: false,
  };
}
```

Đây là **chính sách minh họa**. Lỗi `429` cần đọc `Retry-After`/rate-limit policy khi backend có hỗ trợ. `404` của một số API search có thể khác “không có kết quả”; cần tuân thủ hợp đồng thực tế.

Tránh hiển thị raw `error.message` hoặc response body nếu có thông tin kỹ thuật, token hay dữ liệu cá nhân. Log có thể ghi code/status/correlation ID đã được lọc theo chính sách telemetry.

## 9. `createEffect` hoàn chỉnh: catch đúng ranh giới

```ts
// course-search.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';

import { courseSearchActions } from './course-search.actions';
import { CoursesApi } from './courses-api.service';
import { normalizeHttpError } from './search-errors';

@Injectable()
export class CourseSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CoursesApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(courseSearchActions.requested),

      switchMap(({ query, requestId }) =>
        this.api.search(query).pipe(
          map(courses => courseSearchActions.succeeded({
            query, requestId, courses,
          })),
          catchError((error: unknown) => of(
            courseSearchActions.failed({
              query,
              requestId,
              error: normalizeHttpError(error),
            }),
          )),
        ),
      ),
    ),
  );
}
```

Đăng ký ở cấu hình standalone khi Store chưa được khai báo ở nơi khác:

```ts
// app.config.ts — đoạn providers của ví dụ.
import { provideHttpClient } from '@angular/common/http';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { courseSearchReducer } from './course-search.reducer';
import { CourseSearchEffects } from './course-search.effects';

export const appConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState('courseSearch', courseSearchReducer),
    provideEffects(CourseSearchEffects),
  ],
};
```

Không đăng ký Store root lần thứ hai trong một app đã có `provideStore` ở bootstrap. Ví dụ dùng các API Angular/NgRx hiện đại; dự án cần đối chiếu phiên bản dependency đang sử dụng.

### Hợp đồng ngầm của effect

- Một `Requested` tạo **một inner request**.
- Một HTTP success phát **một `Succeeded`**.
- Một HTTP error phát **một `Failed`** (sau retry nếu có).
- Một `Requested` mới được `switchMap` nhận sẽ hủy inner trước.
- Error được bắt bên trong, không làm effect output complete.
- NgRx sở hữu subscription effect; **không `subscribe()` thủ công trong class**.

## 10. Timeline lỗi lần thứ nhất, thành công lần thứ hai

| Thời điểm | Event | HTTP | Action phát | State |
| --- | --- | --- | --- | --- |
| t0 | `Requested('angular',r1)` | GET A bắt đầu | — | `loading r1` |
| t1 | GET A trả 500 | Inner A error, catch | `Failed(r1)` | `error r1` |
| t2 | `Requested('rxjs',r2)` | GET B bắt đầu | — | `loading r2` |
| t3 | GET B trả 200 | Inner B next/complete | `Succeeded(r2)` | `success r2` |
| t4 | `Requested('signals',r3)` | GET C bắt đầu | — | `loading r3` |

Không có thao tác “khởi động lại effect” giữa t1 và t2; cùng `Actions$` subscription tiếp tục sống.

**Định nghĩa “sống lâu” ở đây không có nghĩa Effect không bao giờ bị hủy.** Khi feature/provider bị destroy hoặc app kết thúc, subscription có thể teardown bình thường. Bài này chỉ yêu cầu **một lỗi của request A không được tự kết thúc khả năng xử lý request B**.

Điều cần kiểm chứng bằng test là **request sau vẫn được xử lý trên cùng subscription effect**.

## 11. Cùng ranh giới lỗi cho bốn flattening operators

`switchMap`, `mergeMap`, `concatMap` và `exhaustMap` đều chuyển một action thành **một inner Observable**. Vị trí `catchError` đúng với mục tiêu giữ effect dài hạn là **trong inner**. Tuy vậy, mỗi operator quyết định **concurrency** khác nhau.

| Operator | Action mới đến khi request cũ còn chạy | Mẫu nghiệp vụ | Điều cần bảo vệ khi lỗi |
| --- | --- | --- | --- |
| `switchMap` | Hủy inner cũ, chọn inner mới | Search, route-driven GET, latest wins | Catch mỗi inner; request lỗi không chấm dứt outer |
| `mergeMap` | Có thể chạy đồng thời | Tải độc lập nhiều entity | Lỗi A không làm hủy B đang chạy |
| `concatMap` | Xếp hàng tuần tự | Queue thao tác theo thứ tự | Lỗi job A không khóa queue B/C |
| `exhaustMap` | Bỏ qua action mới cho đến khi inner xong | Chống double-submit | Inner lỗi phải được catch/complete để lần submit sau có cơ hội |

Mẫu chung:

```ts
actions$.pipe(
  ofType(taskActions.requested),
  flattenOperator(action =>
    api.call(action).pipe(
      map(result => taskActions.succeeded({ result })),
      catchError(error => of(
        taskActions.failed({
          message: normalizeHttpError(error).message,
        }),
      )),
    ),
  ),
);
```

Ở đây `flattenOperator` là ký hiệu minh họa cho **một trong bốn RxJS operators**, không phải tên một hàm RxJS thật. Tên action/API trong snippet thuộc feature task giả định.

**`catchError` xử lý terminal error; flattening operator xử lý chính sách đồng thời.** Chúng không thay thế nhau.

## 12. `mergeMap`: lỗi một thẻ không được hủy thẻ khác

Giả sử dashboard tải độc lập card A và card B:

```ts
readonly loadCard$ = createEffect(() =>
  this.actions$.pipe(
    ofType(dashboardActions.cardRequested),
    mergeMap(({ cardId }) =>
      this.api.loadCard(cardId).pipe(
        map(card =>
          dashboardActions.cardLoaded({ cardId, card }),
        ),
        catchError((error: unknown) => of(
          dashboardActions.cardFailed({
            cardId,
            message: normalizeHttpError(error).message,
          }),
        )),
      ),
    ),
  ),
);
```

`dashboardActions`, `loadCard` và `card` thuộc ví dụ dashboard riêng; chúng không phải các action Course Search ở phần 5.

Dòng thời gian:

```text
Requested(A)  ------- Requested(B) ---------------->
      │                     │
      └─ GET A pending       └─ GET B pending
            │                   │
            # lỗi A              └── success B
            │
            Failed(A)
Effect: ----Failed(A)--------Succeeded(B)----...-->
```

Nếu lỗi A thoát ra **ngoài `mergeMap`**, nó có thể làm outer unsubscribe các inner khác, kể cả B, và đánh mất cơ hội xử lý action mới.

Ngược lại, khi tất cả inner đều có catch, effect có thể đồng thời nhận kết quả độc lập. Reducer phải gắn kết quả theo `cardId`/request owner; không dùng một biến `currentCard` chung cho các inner đồng thời.

### Giới hạn đồng thời

`mergeMap` hỗ trợ giới hạn concurrency qua tham số phù hợp. Trong ứng dụng tải nhiều entity, có thể cần giới hạn request đang chạy để tránh quá tải. Error handling đúng **không tự giải quyết** việc có hàng trăm HTTP song song.

## 13. `concatMap`: lỗi một job không làm đứt hàng đợi

Một hàng đợi đồng bộ dữ liệu cần giữ thứ tự:

```ts
readonly sync$ = createEffect(() =>
  this.actions$.pipe(
    ofType(syncActions.itemQueued),
    concatMap(({ itemId }) =>
      this.api.syncItem(itemId).pipe(
        map(() => syncActions.itemSucceeded({ itemId })),
        catchError(error => of(
          syncActions.itemFailed({
            itemId,
            message: normalizeHttpError(error).message,
          }),
        )),
      ),
    ),
  ),
);
```

Giả sử A, B, C được đưa vào queue:

```text
t0   itemQueued(A)
t1   itemQueued(B)
t2   itemQueued(C)
t3   A lỗi → catchError trả Failed(A) → inner A complete
t4   B bắt đầu
t5   B thành công → Succeeded(B)
t6   C bắt đầu
```

Vì inner A đã chuyển error thành một output hợp lệ và complete, `concatMap` chuyển sang B. Nếu lỗi A terminate outer effect, B và C có thể không bao giờ chạy.

### Khi được phép dùng `EMPTY`

```ts
concatMap(action =>
  api.bestEffortSync(action).pipe(
    catchError(() => EMPTY),
  ),
);
```

`EMPTY` trong inner nghĩa là **bỏ qua output của job lỗi, hoàn thành job đó, rồi tiếp tục queue**. Nó chỉ hợp lý nếu sản phẩm **không cần action thất bại** hoặc đã có kênh quan sát khác.

`EMPTY` sau toàn bộ `concatMap` lại hoàn thành **cả effect** khi có lỗi. Vị trí mới là yếu tố quyết định.

Ngoài ra, `concatMap` có thể giữ queue ngày càng dài khi producer nhanh hơn consumer; phải có backpressure/capacity policy nếu cần, không chỉ thêm `catchError`.

## 14. `exhaustMap`: lỗi phải giải phóng quyền submit

Với nút Lưu, double-click không được tạo hai request đồng thời:

```ts
readonly submit$ = createEffect(() =>
  this.actions$.pipe(
    ofType(formActions.submitRequested),

    exhaustMap(({ payload }) =>
      this.api.submit(payload).pipe(
        map(result => formActions.submitSucceeded({ result })),
        catchError(error => of(
          formActions.submitFailed({
            message: normalizeHttpError(error).message,
          }),
        )),
      ),
    ),
  ),
);
```

`exhaustMap` bỏ qua submit mới khi inner trước còn hoạt động. Khi inner thành công hoặc lỗi **đã được catch rồi complete**, submit tiếp theo có thể được chấp nhận.

**Bẫy:** `catchError(() => NEVER)` trong inner tạo nguồn không phát, không complete. Khi đó `exhaustMap` tưởng inner vẫn bận mãi và liên tục bỏ qua submit mới.

```ts
// SAI để khôi phục request submit:
exhaustMap(action =>
  api.submit(action).pipe(
    catchError(() => NEVER),
  ),
);
```

`NEVER` không phải cách “giữ Effect sống”; nó khiến **inner không bao giờ kết thúc**. Dùng `of(failed(...))` hoặc `EMPTY` có policy rõ.

### Lưu dữ liệu quan trọng không giống GET

Không tùy tiện dùng `switchMap` cho `POST/PATCH`: unsubscribe client khi action mới đến **không bảo đảm backend rollback mutation cũ**. Với thao tác ghi, cần lựa chọn concurrency theo hợp đồng (`exhaustMap`, `concatMap`, `mergeMap`), kiểm soát idempotency/revision và xử lý response muộn.

## 15. `retry`: thử lại chính inner trước khi chuyển thành failure

`retry` và `catchError` phục vụ hai tầng khác nhau:

- `retry` resubscribe vào **request Observable lỗi** theo giới hạn và lịch chờ.
- `catchError` chuyển **lỗi còn lại sau retry** thành failure action/fallback.

Ví dụ policy GET chỉ retry lỗi mạng và vài lỗi server tạm thời:

```ts
import { HttpErrorResponse } from '@angular/common/http';
import {
  catchError, map, of, retry, switchMap, throwError, timer,
} from 'rxjs';

readonly searchWithRetry$ = createEffect(() =>
  this.actions$.pipe(
    ofType(courseSearchActions.requested),

    switchMap(({ query, requestId }) =>
      this.api.search(query).pipe(
        retry({
          count: 2, // Tối đa hai lần thử lại sau request gốc.
          delay: (error: unknown, retryCount: number) => {
            const allowed =
              error instanceof HttpErrorResponse
              && (
                error.status === 0
                || error.status === 502
                || error.status === 503
                || error.status === 504
              );

            if (!allowed) {
              return throwError(() => error);
            }

            // Backoff đơn giản, có trần.
            const ms = Math.min(
              200 * 2 ** (retryCount - 1),
              2_000,
            );

            return timer(ms);
          },
        }),

        map(courses => courseSearchActions.succeeded({
          query, requestId, courses,
        })),
        catchError(error => of(
          courseSearchActions.failed({
            query,
            requestId,
            error: normalizeHttpError(error),
          }),
        )),
      ),
    ),
  ),
);
```

Thứ tự:

```text
GET → retry (nếu đúng policy) → map(success) → catchError(failed)
```

**Tất cả đặt bên trong `switchMap`.** Nếu query B xuất hiện khi A đang đợi timer retry, `switchMap` hủy luôn timer A và thay bằng GET B.

### Policy retry

| Lỗi | Gợi ý xử lý | Lý do |
| --- | --- | --- |
| `0` / mất mạng | Có thể retry có giới hạn, chú ý offline | Có thể là sự cố tạm |
| `401/403` | Không retry mù; xử lý auth/quyền | Gửi lại cùng request không giải quyết quyền |
| `400/422` | Sửa payload/validation | Lỗi nghiệp vụ |
| `404` | Theo API contract | Không nhất thiết là lỗi tạm |
| `429` | Tôn trọng rate-limit và `Retry-After` | Tránh tăng áp lực lên server |
| `502/503/504` | Có thể retry backoff giới hạn | Thường tạm thời |
| Timeout của mutation | Kiểm tra trạng thái backend, idempotency | Không biết mutation đã thực thi chưa |

**Quan trọng:** `retry` với cold `HttpClient.get` có thể gửi **lại HTTP thật**. Đừng dùng `retry({count:Infinity})` hoặc `retry()` không kiểm soát chỉ để giữ effect sống. Một UI phải có kết quả lỗi cuối cùng hoặc chính sách chờ minh bạch.

## 16. Fallback: `of(failed)`, `EMPTY`, `of(cached)` và `throwError`

`catchError` yêu cầu một **replacement Observable**.

| Replacement **trong inner** | Hành vi | Khi thích hợp |
| --- | --- | --- |
| `of(failed(...))` | Phát failure action rồi complete inner | Mặc định khi Store/UI cần biết lỗi |
| `EMPTY` | Không phát action; complete inner | Best-effort analytics/audit được phép bỏ qua |
| `of(cacheFallbackUsed(...))` | Phát action cho dữ liệu cache | Có chính sách offline/stale được công bố |
| `throwError(() => error)` | Phát error ra boundary cao hơn | Chỉ khi có owner cao hơn xử lý chủ đích |
| `NEVER` | Không phát và không complete | Hiếm khi hợp lý; dễ làm `exhaustMap` bị kẹt |

Phản ví dụ:

```ts
actions$.pipe(
  ofType(loadRequested),
  switchMap(action => api.load(action)),
  catchError(() => EMPTY), // Sai phạm vi: effect sẽ complete.
);
```

`EMPTY` ở **ngoài** không làm một request lỗi “biến mất và tiếp tục”; nó làm cả source output complete sau khi xử lý error.

### “Không tìm thấy kết quả” khác “không tải được”

Sai nếu nghiệp vụ không cho phép:

```ts
this.api.search(query).pipe(
  catchError(() => of([])),
  map(courses => courseSearchActions.succeeded({
    query, requestId, courses,
  })),
);
```

HTTP 500 bị biến thành success với `courses=[]`. Người dùng sẽ nhìn thấy “Không có khóa học” thay vì biết mạng/server đang lỗi.

Nếu muốn trả dữ liệu cache, tạo action riêng `cacheFallbackUsed` kèm `source`, `staleAt` hoặc status hiển thị, không tuyên bố như response server mới.

## 17. `forkJoin`: lỗi bất kỳ nguồn nào có thể phá tổng hợp

Giả sử trang course chi tiết cần GET course và GET lessons:

```ts
readonly loadDetail$ = createEffect(() =>
  this.actions$.pipe(
    ofType(detailActions.requested),

    switchMap(({ id }) =>
      forkJoin({
        course: this.api.getCourse(id),
        lessons: this.api.getLessons(id),
      }).pipe(
        map(({ course, lessons }) =>
          detailActions.succeeded({ id, course, lessons }),
        ),
        // Catch toàn forkJoin, nhưng vẫn ở inner của switchMap.
        catchError(error => of(
          detailActions.failed({
            id,
            message: normalizeHttpError(error).message,
          }),
        )),
      ),
    ),
  ),
);
```

Trong snippet, import `forkJoin`, `map`, `catchError`, `of`, `switchMap` từ `rxjs`; `detailActions` và `api` thuộc feature minh họa.

Nếu bất kỳ HTTP nào error, `forkJoin` error và có thể unsubscribe các nguồn còn chạy; catch inner phát `detailActions.failed` cho entity ID đó. **Action mới vẫn được effect xử lý**.

### Chấp nhận kết quả từng phần

Nếu course chính **bắt buộc**, suggestions **có thể thiếu**:

```ts
switchMap(({ id }) =>
  forkJoin({
    course: this.api.getCourse(id),

    suggestions: this.api.getSuggestions(id).pipe(
      catchError(() => of([] as readonly Course[])),
    ),
  }).pipe(
    map(({ course, suggestions }) =>
      detailActions.succeeded({ id, course, suggestions }),
    ),
    catchError(error => of(
      detailActions.failed({
        id,
        message: normalizeHttpError(error).message,
      }),
    )),
  ),
);
```

Có **hai error boundaries** có chủ đích:

1. Suggestions lỗi → fallback `[]` cho nguồn phụ.
2. Course chính lỗi → failure cho cả trang.

Nếu fallback `[]` khó phân biệt với “không có suggestions”, nên dùng kiểu view model có `suggestionsUnavailable` hoặc action `partialSuccess`. Không âm thầm che mất lỗi dữ liệu quan trọng.

## 18. Lỗi từ `map` và `tap` cũng phải có ranh giới phù hợp

`catchError` bắt những error notification phát **ở phía trước nó** trong cùng pipeline, bao gồm lỗi được ném bởi callback `map`.

```ts
this.api.search(query).pipe(
  map(response => validateCourses(response)),
  map(courses => courseSearchActions.succeeded({
    query, requestId, courses,
  })),
  catchError(error => of(
    courseSearchActions.failed({
      query, requestId, error: normalizeHttpError(error),
    }),
  )),
);
```

Ở đây `validateCourses` là hàm validation domain giả định. Nếu nó throw vì payload không hợp lệ, catch cuối phát `Failed` thay vì làm effect chết. Nhưng error code có thể cần `invalid-response`, khác HTTP `server` — không phân loại tất cả error như status 500.

### Logging trong `tap` có thể làm sai nghiệp vụ

```ts
this.api.search(query).pipe(
  tap(courses => telemetry.recordCount(courses.length)),
  map(courses => courseSearchActions.succeeded({
    query, requestId, courses,
  })),
  catchError(error => of(
    courseSearchActions.failed({
      query, requestId, error: normalizeHttpError(error),
    }),
  )),
);
```

Nếu telemetry `recordCount` throw, effect có thể phát **Search Failed** dù HTTP trả dữ liệu hợp lệ. Cần một logging adapter **best-effort không throw**, hoặc tách logging sang effect khác có boundary riêng. Không dùng `tap` làm nơi subscribe ngầm hoặc cập nhật Store tùy tiện.

### Error ở outer operator không được inner catch bảo vệ

```ts
actions$.pipe(
  ofType(requested),
  map(action => dangerousParse(action.payload)), // Có thể throw.
  switchMap(parsed =>
    api.call(parsed).pipe(
      catchError(error => of(failed(error))),
    ),
  ),
);
```

Nếu `dangerousParse` throw **trước `switchMap`**, inner catch chưa có cơ hội xử lý. Giữ outer operators thuần, được validate; hoặc chuyển thao tác dễ lỗi vào inner có boundary riêng.

## 19. `defer`: bao cả lỗi đồng bộ khi tạo Observable con

Đôi khi một service ném exception **trước khi trả Observable**:

```ts
search(query: string): Observable<readonly Course[]> {
  if (!query.trim()) {
    throw new Error('Query rỗng');
  }

  return this.http.get<readonly Course[]>('/api/courses', {
    params: { q: query },
  });
}
```

Lúc `switchMap` gọi `this.api.search(query)` trực tiếp, exception xảy ra **trước khi** `.pipe(catchError(...))` được tạo. Để đặt cả bước khởi tạo HTTP trong error boundary, dùng `defer`:

```ts
import { defer } from 'rxjs';

switchMap(({ query, requestId }) =>
  defer(() => this.api.search(query)).pipe(
    map(courses => courseSearchActions.succeeded({
      query, requestId, courses,
    })),
    catchError(error => of(
      courseSearchActions.failed({
        query, requestId, error: normalizeHttpError(error),
      }),
    )),
  ),
);
```

`defer` gọi factory khi subscription bắt đầu và chuyển exception đồng bộ trong factory thành error notification để catch phía sau xử lý.

Tuy nhiên, **validation query rỗng** vẫn nên xảy ra ở UI/command boundary. `defer` là công cụ làm rõ vòng đời, không phải lý do để service có hành vi throw khó đoán.

## 20. NgRx Effects error handler không phải retry request nghiệp vụ

NgRx có cơ chế xử lý **error chưa được bắt** của effect; tùy phiên bản/cấu hình, error handler mặc định có thể **resubscribe effect** một số lần với giới hạn. Điều này là lớp phòng thủ, không phải hợp đồng “tự động phát failure action rồi retry action đã mất”.

| Cơ chế | Đơn vị tác động | Tác dụng với action gây lỗi |
| --- | --- | --- |
| `catchError` **trong inner** | Riêng request đó | Có thể phát failure action có context |
| `retry` **trong inner** | Resubscribe request lỗi | Có thể thử HTTP đó lại đúng policy |
| Effects error handler | Có thể resubscribe **toàn effect stream** sau lỗi chưa bắt | Không tự dựng failure action hoặc replay action |
| `catchError` ngoài + `of(failed)` | Thay **cả effect output** rồi complete | Có thể mất mọi action tiếp theo |

Vì `Actions` là luồng sự kiện, **resubscribe không có nghĩa replay action đã phát trong lúc không có subscriber**. Nếu handler đạt giới hạn hoặc bị tắt (`useEffectsErrorHandler` theo API phiên bản), effect cũng có thể không tiếp tục.

### Không dùng `catchError((error, caught) => caught)` làm mặc định

```ts
// Dễ gây vòng resubscribe khó kiểm soát:
catchError((error, caught) => caught)
```

Nếu đặt ngoài effect, đoạn này có thể resubscribe outer pipeline nhưng **vẫn mất action gây lỗi**; lỗi đồng bộ liên tục có thể tạo vòng lặp nguy hiểm. Không dùng nó thay cho việc bắt lỗi đúng scope của HTTP.

**Tự hỏi:** lỗi cần xử lý nằm trong **một request**, hay lỗi ảnh hưởng **hệ thống action source**? Nếu là request, catch ngay trong request. Nếu là bug ở Effect outer, sửa bug và để cơ chế giám sát bắt lỗi thay vì giả tạo “retry mãi”.

## 21. `finalize` không có nghĩa request thành công

`finalize` được gọi khi Observable:

- Complete bình thường.
- Error.
- Bị unsubscribe do cancellation.

```ts
import { finalize } from 'rxjs';

this.api.search(query).pipe(
  finalize(() => {
    this.metrics.endRequest(requestId);
  }),
);
```

Với `switchMap`, khi query B đến và hủy HTTP A, `finalize` của A cũng chạy.

**Phản ví dụ:**

```ts
finalize(() => {
  this.store.dispatch(courseSearchActions.succeeded(...));
});
```

Hủy A cũng có thể bị hiểu nhầm là **A thành công**. Đừng dispatch success trong `finalize`.

**Phản ví dụ khác:**

```ts
finalize(() => {
  this.isLoading.set(false);
});
```

Một boolean `isLoading` dùng chung nhiều request có thể bị tắt bởi `finalize` của A trong khi B vẫn đang chạy. Nên để reducer nhận action theo `requestId` chuyển `loading → success/error`, hoặc phát một cancellation action có owner chính xác nếu UX yêu cầu.

### Vị trí `finalize` trước và sau `catchError`

```ts
this.api.search(query).pipe(
  finalize(() => metrics.endHttpAttempt(requestId)),
  map(...),
  catchError(error => of(failed(...))),
);
```

Trong mẫu này, `finalize` đo **HTTP attempt**. Nếu đặt nó sau `catchError`, nó kết thúc khi cả fallback/failure replacement hoàn tất. Cả hai có thể hợp lý tùy metric, nhưng không thay đổi nguyên tắc **catch trong inner**.

## 22. Effect `{ dispatch: false }` cũng có thể bị lỗi

Một effect audit/analytics không dispatch action vẫn là một Observable chịu terminal error contract.

```ts
// AuditEffects: đoạn minh họa trong class có Actions đã inject.
readonly audit$ = createEffect(
  () => this.actions$.pipe(
    ofType(courseSearchActions.succeeded),
    concatMap(action =>
      this.audit.write({
        requestId: action.requestId,
        courseCount: action.courses.length,
      }).pipe(
        catchError(error => {
          this.logger.warn('Ghi audit thất bại', error);
          return EMPTY;
        }),
      ),
    ),
  ),
  { dispatch: false },
);
```

Giả định `audit.write` trả `Observable<void>` và `EMPTY` được import từ RxJS. `catchError(() => EMPTY)` **trong inner audit** cho phép action audit tiếp theo vẫn được xử lý.

Những điều phải xác định:

- `dispatch:false` không tự nuốt lỗi.
- Nếu logger cũng throw, error thứ cấp vẫn có thể đi ra ngoài. Logger best-effort cần an toàn hoặc boundary riêng.
- Nếu audit là bắt buộc theo pháp lý, **không** được âm thầm `EMPTY`; cần queue bền, retry có giới hạn và observability.
- Không log token, payload cá nhân hoặc raw response vượt chính sách.
- Không tự `subscribe()` trong Effect rồi trả một Observable trống; NgRx phải là owner của subscription do `createEffect` cung cấp.

## 23. UI Angular đọc trạng thái bằng `selectSignal`

Effect trả actions, reducer lưu state, UI chỉ **đọc** bằng selector ổn định.

```ts
// course-search.selectors.ts
import { createFeatureSelector } from '@ngrx/store';
import type { SearchState } from './course-search.model';

export const selectSearchState =
  createFeatureSelector<SearchState>('courseSearch');
```

Component standalone:

```ts
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Store } from '@ngrx/store';

import { courseSearchActions } from './course-search.actions';
import { selectSearchState } from './course-search.selectors';

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="course-query">Từ khóa</label>
    <input id="course-query" [formControl]="queryControl" />

    <button type="button" (click)="search()">Tìm</button>
    <button type="button" (click)="clear()">Xóa kết quả</button>

    @switch (searchState().status) {
      @case ('idle') {
        <p>Nhập từ khóa để tìm kiếm.</p>
      }
      @case ('loading') {
        <p>Đang tìm kiếm...</p>
      }
      @case ('error') {
        <p role="alert">{{ searchState().error?.message }}</p>
        <button type="button" (click)="search()">Thử lại</button>
      }
      @case ('success') {
        <p>{{ searchState().courses.length }} khóa học</p>
        <ul>
          @for (course of searchState().courses; track course.id) {
            <li>{{ course.title }}</li>
          }
        </ul>
      }
    }
  `,
})
export class CourseSearchComponent {
  private readonly store = inject(Store);

  readonly queryControl = new FormControl('angular', {
    nonNullable: true,
  });

  // Tạo một Signal từ selector ổn định, không tạo trong template.
  readonly searchState = this.store.selectSignal(selectSearchState);

  search(): void {
    const query = this.queryControl.value.trim();

    if (!query) {
      this.store.dispatch(courseSearchActions.cleared());
      return;
    }

    // UI event trong browser hỗ trợ crypto.randomUUID.
    // Với môi trường khác, dùng service cấp ID có scope phù hợp.
    const requestId = crypto.randomUUID();

    this.store.dispatch(courseSearchActions.requested({
      query, requestId,
    }));
  }

  clear(): void {
    this.store.dispatch(courseSearchActions.cleared());
  }
}
```

Bấm **Thử lại** với cùng query tạo **một `requestId` mới**. Đừng vô tình chặn retry bằng `distinctUntilChanged((a,b)=>a.query===b.query)` trên stream các actions có ý nghĩa **mỗi lần click**.

### `Cleared` không tự hủy request

Effect phần 9 chỉ nghe `requested`, còn `cleared` chỉ tác động reducer. Nhờ `requestId=null`, một result cũ phát sau `cleared` không cập nhật state. Tuy nhiên request HTTP cũ **có thể vẫn chạy**.

Nếu sản phẩm cần hủy request **ngay khi clear**:

```ts
// Một lựa chọn: cancel inner khi có Cleared.
switchMap(({ query, requestId }) =>
  this.api.search(query).pipe(
    map(courses => courseSearchActions.succeeded({
      query, requestId, courses,
    })),
    catchError(error => of(
      courseSearchActions.failed({
        query, requestId, error: normalizeHttpError(error),
      }),
    )),
    takeUntil(this.actions$.pipe(
      ofType(courseSearchActions.cleared),
    )),
  ),
);
```

Snippet cần import `takeUntil` từ RxJS. Đặt `takeUntil` ở **inner** để một clear hủy đúng request hiện tại mà không làm complete effect outer. Hủy request không phát failure giả cho người dùng.

Nếu logout, route leave hoặc feature destroy cũng cần cancel, mỗi event cần **policy owner** tương tự, không dùng một notifier toàn cục thiếu scope.

## 24. Test quan trọng nhất: HTTP A lỗi, HTTP B vẫn thành công

Dùng `provideMockActions` và `HttpTestingController`. Test không cần Store thật vì nó đo **output Observable của Effect**. Chú ý **giữ cùng một subscription Effect** trong cả hai lượt.

```ts
// course-search.effects.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import type { Action } from '@ngrx/store';
import { Subject, Subscription } from 'rxjs';

import { courseSearchActions } from './course-search.actions';
import { CourseSearchEffects } from './course-search.effects';
import { CoursesApi } from './courses-api.service';

describe('CourseSearchEffects', () => {
  let actions$: Subject<Action>;
  let effects: CourseSearchEffects;
  let httpMock: HttpTestingController;
  let subscription: Subscription;

  beforeEach(() => {
    actions$ = new Subject<Action>();

    TestBed.configureTestingModule({
      providers: [
        CoursesApi,
        CourseSearchEffects,
        provideHttpClient(),
        provideHttpClientTesting(),
        provideMockActions(() => actions$.asObservable()),
      ],
    });

    effects = TestBed.inject(CourseSearchEffects);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    subscription?.unsubscribe();
    actions$.complete();
    httpMock.verify();
  });

  it('lỗi A nhưng cùng effect subscription vẫn xử lý B', () => {
    const emitted: Action[] = [];

    subscription = effects.search$.subscribe(action =>
      emitted.push(action),
    );

    actions$.next(courseSearchActions.requested({
      query: 'angular',
      requestId: 'r1',
    }));

    const requestA = httpMock.expectOne(req =>
      req.method === 'GET'
      && req.url === '/api/courses'
      && req.params.get('q') === 'angular',
    );

    requestA.flush('Server unavailable', {
      status: 500,
      statusText: 'Internal Server Error',
    });

    expect(emitted.length).toBe(1);
    expect(emitted[0].type).toBe(
      courseSearchActions.failed.type,
    );

    const failed = emitted[0] as ReturnType<
      typeof courseSearchActions.failed
    >;

    expect(failed.requestId).toBe('r1');
    expect(failed.error.code).toBe('server');

    // KHÔNG tạo subscription Effect mới.
    actions$.next(courseSearchActions.requested({
      query: 'rxjs',
      requestId: 'r2',
    }));

    const requestB = httpMock.expectOne(req =>
      req.method === 'GET'
      && req.url === '/api/courses'
      && req.params.get('q') === 'rxjs',
    );

    requestB.flush([{
      id: 'B',
      title: 'RxJS căn bản',
      level: 'beginner',
    }]);

    expect(emitted.length).toBe(2);
    expect(emitted[1].type).toBe(
      courseSearchActions.succeeded.type,
    );

    const succeeded = emitted[1] as ReturnType<
      typeof courseSearchActions.succeeded
    >;

    expect(succeeded.requestId).toBe('r2');
    expect(succeeded.courses.map(c => c.id)).toEqual(['B']);
  });
});
```

**Nếu đặt catch ngoài `switchMap`**, test này có thể thất bại ở `httpMock.expectOne` của B, vì Effect đã complete sau failure A.

### Vì sao một test chỉ có failure là chưa đủ?

```text
Test yếu:  Requested A → 500 → expect Failed(A)  → PASS
Test mạnh: Requested A → 500 → expect Failed(A)
           Requested B → 200 → expect Succeeded(B) → PASS
```

Anti-pattern catch ngoài có thể **vẫn pass test yếu**. Vì thế điều kiện “request sau vẫn hoạt động” phải là assertion bắt buộc của chủ đề.

## 25. Test cancellation: A bị hủy khi B đến

Một HTTP **error** khác với một HTTP **bị unsubscribe** bởi `switchMap`.

- A error → inner catch phát `Failed(A)`.
- A bị B thay thế → inner A unsubscribe; thông thường **không có `Failed(A)`**.

Thêm test vào suite phần 24:

```ts
it('B hủy HTTP A mà không phát Failed(A)', () => {
  const emitted: Action[] = [];

  subscription = effects.search$.subscribe(action =>
    emitted.push(action),
  );

  actions$.next(courseSearchActions.requested({
    query: 'angular',
    requestId: 'r1',
  }));

  const requestA = httpMock.expectOne(req =>
    req.url === '/api/courses'
    && req.params.get('q') === 'angular',
  );

  expect(requestA.cancelled).toBeFalse();

  actions$.next(courseSearchActions.requested({
    query: 'rxjs',
    requestId: 'r2',
  }));

  // Ngay tại action B, subscription HTTP A bị hủy.
  expect(requestA.cancelled).toBeTrue();

  const requestB = httpMock.expectOne(req =>
    req.url === '/api/courses'
    && req.params.get('q') === 'rxjs',
  );

  requestB.flush([{
    id: 'B',
    title: 'RxJS',
    level: 'beginner',
  }]);

  expect(emitted.length).toBe(1);
  expect(emitted[0].type).toBe(
    courseSearchActions.succeeded.type,
  );
});
```

`expect(requestA.cancelled)` kiểm tra **vòng đời HTTP**. Kiểm tra `emitted` xác nhận **ý nghĩa action output**. Đừng gọi `flush` trên request đã bị hủy để mô phỏng response trái với subscription đã đóng.

**Test đầy đủ** cần cả hai loại assertion. Một reducer guard request ID có thể giấu dữ liệu cũ ở UI mà request cũ vẫn tiếp tục tiêu thụ tài nguyên; đó là lỗi lifecycle khác.

## 26. Marble test: Effect outer tiếp tục sau inner error

`TestScheduler` cho phép mô phỏng thời gian RxJS mà không cần HTTP thật.

Dữ kiện:

- Action A ở frame 0.
- Request A lỗi ở frame 2.
- Action B ở frame 5.
- Request B trả dữ liệu ở frame 8, complete frame 9.
- Source action complete ở frame 12 **chỉ để test có giới hạn**; trong app, `Actions$` thường sống dài hạn.

```ts
import { catchError, map, of, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('catch inner: HTTP A lỗi nhưng B vẫn được xử lý', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const actions$ = hot('a----b------|', {
      a: { id: 'A' },
      b: { id: 'B' },
    });

    const requestA$ = cold('--#', undefined, new Error('A lỗi'));
    const requestB$ = cold('---x|', { x: 'B thành công' });

    const output$ = actions$.pipe(
      switchMap(({ id }) =>
        (id === 'A' ? requestA$ : requestB$).pipe(
          map(value => `${id}:success:${value}`),
          catchError(() => of(`${id}:failed`)),
        ),
      ),
    );

    expectObservable(output$).toBe('--f-----s---|', {
      f: 'A:failed',
      s: 'B:success:B thành công',
    });

    expectSubscriptions(requestA$.subscriptions).toBe('^-!');
    expectSubscriptions(requestB$.subscriptions).toBe('-----^---!');
  });
});
```

Marble:

```text
Actions$:       a----b------|
HTTP A:         --#
HTTP B:              ---x|
Effect output:  --f-----s---|
```

- `expectObservable` chứng minh **hai action kết quả** được phát.
- `expectSubscriptions` chứng minh thời điểm subscribe/teardown của inner.
- Việc A error không làm mất subscription outer trước B.

Nếu thay bằng catch ở ngoài:

```ts
const wrong$ = actions$.pipe(
  switchMap(({ id }) =>
    id === 'A' ? requestA$ : requestB$,
  ),
  catchError(() => of('failed')),
);
```

`wrong$` phát `'failed'` rồi complete sau A, không chờ B. Có thể viết marble riêng cho phiên bản sai để làm regression test khi refactor.

## 27. Test reducer: lỗi r1 và kết quả r2 không lẫn nhau

Kiểm thử reducer thuần không cần Angular `TestBed`:

```ts
import {
  courseSearchReducer,
  initialSearchState,
} from './course-search.reducer';
import { courseSearchActions } from './course-search.actions';

describe('CourseSearch reducer', () => {
  it('failed(r1) rồi requested(r2) rồi succeeded(r2)', () => {
    const loadingR1 = courseSearchReducer(
      initialSearchState,
      courseSearchActions.requested({
        query: 'angular', requestId: 'r1',
      }),
    );

    expect(loadingR1.status).toBe('loading');

    const errorR1 = courseSearchReducer(
      loadingR1,
      courseSearchActions.failed({
        query: 'angular',
        requestId: 'r1',
        error: {
          code: 'server',
          message: 'Lỗi máy chủ.',
          retryable: true,
        },
      }),
    );

    expect(errorR1.status).toBe('error');

    const loadingR2 = courseSearchReducer(
      errorR1,
      courseSearchActions.requested({
        query: 'rxjs', requestId: 'r2',
      }),
    );

    expect(loadingR2.status).toBe('loading');
    expect(loadingR2.error).toBeNull();

    const successR2 = courseSearchReducer(
      loadingR2,
      courseSearchActions.succeeded({
        query: 'rxjs',
        requestId: 'r2',
        courses: [{
          id: 'B', title: 'RxJS', level: 'beginner',
        }],
      }),
    );

    expect(successR2.status).toBe('success');
    expect(successR2.courses.map(c => c.id)).toEqual(['B']);
    expect(successR2.error).toBeNull();
  });

  it('failure quá hạn không sửa state hiện hành', () => {
    const loadingR2 = courseSearchReducer(
      initialSearchState,
      courseSearchActions.requested({
        query: 'rxjs', requestId: 'r2',
      }),
    );

    const lateFailure = courseSearchReducer(
      loadingR2,
      courseSearchActions.failed({
        query: 'angular',
        requestId: 'r1',
        error: {
          code: 'server',
          message: 'Lỗi thuộc r1',
          retryable: true,
        },
      }),
    );

    expect(lateFailure).toBe(loadingR2);
  });
});
```

Unit test reducer chứng minh guard `requestId` và transitions, **không** tự chứng minh Effect còn hoạt động sau một error. Vì thế cần cả test effect phần 24 hoặc marble phần 26.

## 28. Trường hợp biên: lỗi, hủy, retry và nhiều owner

### 28.1. Người dùng retry cùng query

Nếu đặt:

```ts
ofType(courseSearchActions.requested),
distinctUntilChanged((a, b) => a.query === b.query),
```

thì nút **Thử lại** cùng query có thể bị bỏ qua. Một search action có nghĩa **một yêu cầu mới**; hãy phân biệt intent click/retry với bộ lọc giống nhau. `distinctUntilChanged` theo query thường phù hợp cho form value stream, không nhất thiết đúng cho request action stream.

### 28.2. Error sau khi component đã bị destroy

NgRx Effect có thể sống dài hơn component. Khi component destroy, `takeUntilDestroyed` trong component không tự hủy HTTP do effect ở feature/global scope sở hữu. Cần action cancel hoặc quản lý feature lifecycle riêng nếu request phải dừng khi route leave.

### 28.3. Logout khi đang retry

Yêu cầu thuộc tài khoản cũ không được ghi vào Store của phiên mới. Có thể `takeUntil(logout$)` trong inner và reset state theo auth scope, đồng thời giữ request ID/tenant guard ở reducer. Không chỉ dựa vào việc người dùng đã rời màn hình.

### 28.4. Lỗi API 200 nhưng payload sai

Validator/domain mapper có thể throw trong inner và được catch, nhưng nên phân biệt `invalid-response` với `network/server` trong error model production. Không gán mọi exception thành HTTP 500.

### 28.5. Lỗi của logger trong `catchError`

Nếu hàm log gọi trong catch lại throw, failure action có thể không được emit. Cần logging adapter best-effort an toàn hoặc tách side effect ra luồng riêng. Không làm mất failure nghiệp vụ vì telemetry thất bại.

### 28.6. A → B → A

Guard chỉ so `query` hoặc entity ID có thể không đủ: cùng `'angular'` ở lượt r1 và r3 là **hai request khác nhau**. `requestId` hoặc generation được cấp ngoài reducer và truyền suốt action giúp từ chối response cũ.

### 28.7. Hai HTTP độc lập cùng lỗi

Với `mergeMap`, catch mỗi inner để lỗi một tác vụ không hủy tác vụ khác. Với `forkJoin`, phân biệt toàn workflow thất bại và nguồn phụ có thể fallback. Không dùng một catch ở outer để “dọn hết lỗi”.

### 28.8. `finalize` không phải successful completion

Cả cancel, error và complete đều gọi `finalize`; metric có thể ghi `settled`, nhưng state thành công chỉ được phát trong nhánh `next` có dữ liệu hợp lệ.

### 28.9. `EMPTY` trong outer pipeline

Một `catchError(() => EMPTY)` đặt sau flattening operator hoàn thành effect sau lỗi. Đó không phải bảo vệ cho effect dài hạn.

### 28.10. NgRx ErrorHandler có thể resubscribe

Nếu lỗi thật sự thoát khỏi effect, framework có thể thử đăng ký lại theo cấu hình; nó **không replay action thất bại**. Mục tiêu vẫn là lỗi request được chuyển thành failure action **trong inner**.

## 29. Bảng sai lầm thường gặp và checklist

| Sai lầm | Hậu quả | Thay thế |
| --- | --- | --- |
| `catchError` sau `switchMap` rồi `of(failed)` | Effect có thể complete | Đặt catch trong `api.call(...).pipe(...)` |
| `catchError` ngoài với `EMPTY` | Không lắng nghe action tiếp theo | `EMPTY` trong inner chỉ khi được phép bỏ qua lỗi |
| Chỉ test failure đầu tiên | Không biết effect đã chết | Test request lỗi rồi request tiếp theo thành công |
| Biến HTTP 500 thành success với `[]` | Hiểu nhầm lỗi là “không có kết quả” | Failure action hoặc fallback có nhãn |
| `throwError` từ inner không được catch | Có thể terminate effect | Failure action ở error boundary đúng |
| `NEVER` khi `exhaustMap` lỗi | Không bao giờ nhận submit sau | Inner hoàn thành qua failure/EMPTY |
| `retry` không giới hạn | Quá tải server, UI treo | Count/backoff/loại lỗi rõ |
| Retry PATCH không idempotency | Lệnh ghi có thể bị thực thi lặp | Server concurrency/idempotency |
| Chỉ dùng NgRx error handler mặc định | Action gây lỗi có thể mất | Catch request trong inner |
| `catchError((_,caught)=>caught)` ở outer | Resubscribe khó kiểm soát, vòng lặp | Xử lý lỗi theo từng inner |
| `finalize` dispatch succeeded | Cancel cũng thành công giả | Success ở `map(response)` |
| `finalize` tắt loading global | A cancel có thể tắt loading B | Reducer status có request ID |
| Không giữ ID trong failure | Lỗi A ghi đè trạng thái B | Action failure có ID/generation |
| `mergeMap` error thoát ngoài | Có thể hủy request độc lập khác | Catch mỗi inner |
| `concatMap` error ngoài | Queue sau lỗi không chạy | Catch mỗi job |
| Logging `tap` throw | Success HTTP bị đổi thành failure | Log an toàn hoặc effect riêng |
| `dispatch:false` mà không catch audit | Audit effect có thể chết | Error boundary inner |
| Service throw trước khi trả Observable | Inner catch chưa hoạt động | Validate trước hoặc dùng `defer` |
| Comparator chặn retry cùng query | User không thể thử lại | Tách intent retry khỏi value dedupe |
| Chỉ kiểm tra state cuối | Không biết HTTP cũ còn chạy | Thêm `TestRequest.cancelled` |
| Test reducer thay cho test effect | Không đo lifetime Actions | Test Effect cùng subscription qua nhiều requests |

### Checklist trước khi merge

- [ ] Effect lắng nghe action dài hạn đã xác định rõ **inner request error boundary**.
- [ ] `catchError` nằm trong mỗi Observable của flattening operator.
- [ ] Khi cần báo lỗi, catch trả **failure action** có `requestId`/entity/query.
- [ ] `map(success)` chỉ chạy khi response hợp lệ; lỗi không bị tráo thành empty success.
- [ ] Reducer giữ `status/error/data` bất biến và guard result quá hạn.
- [ ] `switchMap`, `mergeMap`, `concatMap`, `exhaustMap` được chọn theo concurrency.
- [ ] `retry` có giới hạn, backoff, phân loại status và policy mutation.
- [ ] `finalize` chỉ dùng cleanup/metric với ngữ nghĩa phù hợp.
- [ ] Error trong mapper và khởi tạo inner có boundary nếu có khả năng throw.
- [ ] Không dựa vào NgRx resubscribe để cứu HTTP lỗi nghiệp vụ.
- [ ] Có test HTTP A lỗi **rồi** HTTP B thành công trên **cùng subscription effect**.
- [ ] Có test B hủy A khi dùng latest-wins, kiểm `requestA.cancelled`.
- [ ] Có test reducer bỏ qua failure của requestId cũ.
- [ ] Có test marble output và subscription nếu timing/concurrency phức tạp.
- [ ] Không có `subscribe()` thủ công trong Effect tạo ra vòng đời ẩn.
- [ ] Error payload không chứa raw secret/token/cá nhân vượt policy.

## 30. Bài tập: Effect phải tiếp tục chạy sau HTTP 500

Ứng dụng có route `/courses`, `CourseSearchComponent` và các action:

```text
Requested({query, requestId})
Succeeded({query, requestId, courses})
Failed({query, requestId, error})
Cleared()
```

API:

```text
GET /api/courses?q=angular
GET /api/courses?q=rxjs
```

Dữ liệu thực hành:

- Request `r1` query `'angular'` trả lỗi HTTP `500`.
- Sau lỗi r1, request `r2` query `'rxjs'` trả `200` với `[{id:'B',title:'RxJS',level:'beginner'}]`.
- Request `r3` query `'signals'` đang pending; người dùng gửi `r4` query `'ngrx'` **trước khi r3 trả lời**.
- Theo chính sách **latest wins**, request r3 phải bị unsubscribe khi r4 đến.
- Các ca là **độc lập**, trừ những ca có nêu chuỗi r1→r2 hoặc r3→r4. Không lấy state của ca này làm mặc định cho ca khác.

| Ca | Sự kiện | Kết quả cần kiểm tra |
| --- | --- | --- |
| A | Outer catch, r1 trả 500 | Có thể phát failure rồi complete; r2 không được xử lý |
| B | Inner catch, r1 trả 500 | Phát `Failed(r1)`, effect vẫn lắng nghe Actions |
| C | Sau B, r2 trả 200 | Phát `Succeeded(r2)` **trên cùng subscription** |
| D | r3 pending, phát r4 | `requestR3.cancelled` bằng true |
| E | Reducer đang loading r4 nhận `Failed(r3)` | Trả nguyên state r4 |
| F | GET 503 hai lần, lần ba thành công | Retry có giới hạn, cuối cùng success |
| G | GET 401 | Không retry liên tiếp, phát lỗi quyền |
| H | `concatMap`: job A lỗi, B đang chờ | B vẫn được thực thi |
| I | `mergeMap`: card A lỗi, card B pending | B không bị cancel vì A lỗi |
| J | `exhaustMap`: submit lỗi | Inner kết thúc để chấp nhận submit mới |
| K | `forkJoin`: course thành công, suggestions lỗi | Policy fallback nguồn phụ nếu cho phép |
| L | Audit best-effort lỗi | Không làm chết effect chính |
| M | `finalize` chạy khi r3 bị cancel | Không phát success giả cho r3 |
| N | Logout trong lúc retry | Không ghi kết quả phiên cũ vào Store mới |

### Nhiệm vụ

1. Giải thích bằng lời tại sao outer `catchError(() => of(failed))` có thể kết thúc effect.
2. Sửa thành `switchMap(action => api.call(action).pipe(map(...), catchError(...)))`.
3. Viết `normalizeHttpError(error: unknown)` trả payload thuần.
4. Viết reducer có trạng thái `idle/loading/success/error` và guard request ID.
5. Viết test `HttpTestingController` phát r1, flush 500, rồi phát r2, flush 200, **không subscribe effect lần hai**.
6. Viết test `TestRequest.cancelled` cho r3→r4.
7. Dùng `TestScheduler` chứng minh A error rồi B success.
8. Chọn policy retry GET với count/backoff; giải thích tại sao không retry 401.
9. Phân biệt retry HTTP với resubscribe toàn effect của framework.
10. Nêu một trường hợp hợp lệ dùng `catchError(() => EMPTY)` bên trong một effect không dispatch.
11. Viết phiên bản `forkJoin` với suggestions tùy chọn nhưng course bắt buộc.
12. Chọn operator cho tìm kiếm, queue lưu, dashboard tải song song và submit chống double-click.
13. Giải thích tại sao telemetry ném lỗi không nên biến HTTP success thành failure.
14. Viết test reducer từ chối `Failed(r1)` khi state đang `requestId='r2'`.
15. Đề xuất cách hủy request khi action `Cleared` hoặc logout xuất hiện.
16. Giải thích vì sao `finalize` không được hiểu là thành công.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Outer catch thay **cả effect output** bằng `of` có kết thúc, làm mất subscription Actions.
2. Inner catch chỉ hoàn tất request lỗi, outer stream vẫn tiếp tục nhận action.
3. Map HTTP 0/401/404/5xx thành code/message/retryable có kiểu, không lưu raw Error vào Store.
4. Requested → loading; Succeeded/Failed chỉ nhận đúng requestId; Cleared → idle.
5. Sau `Failed(r1)` trên subscription ban đầu, gửi `Requested(r2)` và xác nhận HTTP B cùng `Succeeded(r2)`.
6. `switchMap` unsubscribe r3 khi r4 đến; không phát Failed(r3) chỉ do cancel.
7. Marble output có failure A rồi success B và outer complete chỉ khi test source complete.
8. `retry({count,delay})` trong inner trước catch; 401 cần auth xử lý.
9. Retry inner phát lại HTTP cụ thể; NgRx error handler có thể resubscribe toàn effect nhưng không replay action đã mất.
10. Ghi audit best-effort được phép bỏ lỗi, tiếp tục xử lý audit event tiếp theo.
11. Catch suggestions bên trong nhánh suggestions; catch tổng `forkJoin` bên trong outer flattening.
12. Tìm kiếm → `switchMap`; queue → `concatMap`; độc lập song song → `mergeMap`; tránh double-click → `exhaustMap`.
13. Telemetry là side effect phụ, nên có adapter an toàn/error boundary riêng.
14. `requestId` khác → reducer trả `previous`.
15. `takeUntil` trong inner theo cancel/logout và guard state theo owner.
16. `finalize` chạy cả complete/error/unsubscribe, nên không thể đánh dấu succeeded.

</details>

## Ghi nhớ

**`catchError` quyết định lỗi được giới hạn ở đâu.** Trong NgRx Effects, `Actions$` là luồng dài hạn; HTTP theo từng action là luồng con. Bắt lỗi **bên trong** `switchMap`, `mergeMap`, `concatMap` hoặc `exhaustMap` để lỗi của **một request** trở thành failure action hoặc fallback có chính sách, thay vì thay cả effect output rồi complete. Chọn concurrency operator đúng nghiệp vụ; thêm `retry` có giới hạn trong inner nếu phù hợp; dùng reducer guard `requestId` chống kết quả cũ, và không xem `finalize` như success. Đừng dựa vào error handler mặc định của NgRx để replay request đã mất. **Test quan trọng nhất:** request đầu lỗi, effect phát failure, request tiếp theo vẫn được xử lý **trên cùng subscription**; thêm test HTTP cancellation và marble teardown khi cần.

## Tham khảo chính thức

- [NgRx — Effects](https://ngrx.io/guide/effects): action streams, tạo effect, xử lý HTTP và lỗi.
- [NgRx — Effects lifecycle](https://ngrx.io/guide/effects/lifecycle): error handler, resubscription và lifecycle.
- [NgRx — Testing effects](https://ngrx.io/guide/effects/testing): `provideMockActions` và effect testing.
- [NgRx — Actions](https://ngrx.io/guide/store/actions): `createActionGroup`, action payload và event modeling.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): cold Observables, HTTP error và cancellation.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `TestRequest.cancelled`.
- [Angular — Signals](https://angular.dev/guide/signals): dẫn xuất trạng thái để render.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): thay Observable khi nhận error.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy inner khi source phát giá trị mới.
- [RxJS — retry](https://rxjs.dev/api/operators/retry): retry với số lần và policy.
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler): kiểm thử thời gian ảo và subscriptions.
