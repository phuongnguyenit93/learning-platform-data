# Xử lý lỗi mà không làm mất khả năng nhận input tiếp theo

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**. Bên cạnh việc kết hợp dữ liệu đồng bộ và bất đồng bộ, chúng ta phải quản lý subscription, hủy yêu cầu lỗi thời và kiểm thử các chuyển đổi trạng thái. Ở chương **NgRx ComponentStore**, một lỗi đặc biệt nguy hiểm là **request đầu tiên thất bại, sau đó Effect không còn lắng nghe input mới**.

Bài học tập trung vào đề mục **“Xử lý lỗi mà không làm mất khả năng nhận input tiếp theo”**. Cốt lõi là hiểu **vị trí đặt `catchError` trong RxJS pipeline** và cách `ComponentStore.effect` quản lý luồng input.

Sau bài, bạn có thể:

1. Phân biệt **luồng input của Effect** với **inner Observable của một HTTP request** và hiểu vì sao lỗi ở hai tầng có hệ quả khác nhau.
2. Nhận biết anti-pattern `catchError(... => EMPTY)` đặt **ngoài** `switchMap` khiến Effect hoàn tất sau lỗi đầu tiên.
3. Sử dụng `tapResponse` của `@ngrx/operators` hoặc `catchError` **trong inner Observable** để xử lý lỗi và tiếp tục nhận input sau đó.
4. Mô hình hóa trạng thái `idle/loading/ready/error` cùng error message và ID của lượt request hiện hành trong `ComponentStore`.
5. Tách reducer/updater thuần, selectors/Signals, dịch vụ HTTP và Effect bất đồng bộ.
6. Dùng `defer` để cả lỗi đồng bộ khi tạo request cũng đi qua cơ chế xử lý lỗi của inner.
7. Hiểu lựa chọn `switchMap`, `concatMap`, `exhaustMap` và `mergeMap` theo nghiệp vụ; không dùng chung một operator cho mọi operation.
8. Chống kết quả lỗi thời trong chuỗi **A → B → A** nhờ request ID, ngay cả khi một nguồn kết quả không thể hủy.
9. Tránh đặt `finalize`, `retry` hoặc `tap` sai chỗ khiến loading treo, loading bị tắt nhầm hoặc cả Effect bị đóng.
10. Viết test với `HttpTestingController` chứng minh **503 → error → input mới → success**, test cancellation, input từ Observable, cleanup và các bất biến của state.

> **Quy tắc quan trọng nhất:** Với một `ComponentStore.effect` cần nhận nhiều input trong suốt vòng đời store, hãy **cô lập lỗi của từng công việc bất đồng bộ ở nhánh inner**. Một HTTP request lỗi là **một kết quả nghiệp vụ** cần phản ánh lên state, không phải lý do làm chết toàn bộ luồng lệnh.

## 1. Tình huống thực tế: tìm kiếm một lần lỗi, lần sau không chạy

Một trang tìm khóa học có ô nhập query và nút **Tìm kiếm**:

```text
T0: Người dùng tìm "angular"
T1: GET /api/courses?q=angular → HTTP 503
T2: UI hiển thị "Không tải được..."
T3: Người dùng tìm "rxjs"
T4: Không có GET mới. UI đứng im.
```

Ở T3, người dùng đã gửi một **input mới hợp lệ**. Nếu ứng dụng không có request ở T4, vấn đề không nhất thiết nằm ở backend. Một nguyên nhân phổ biến là **Observable được đăng ký bởi ComponentStore Effect đã kết thúc sau lỗi T1**.

So sánh hành vi cần đạt:

```text
T0: search("angular")
       └── GET angular
               └── 503 → state: error

T1: search("rxjs")
       └── GET rxjs
               └── 200 → state: ready, courses=[...]

T2: search("rxjs")
       └── GET rxjs lại khi user bấm Thử lại
               └── 200 → state: ready
```

Effect phải **sống tiếp** để xử lý T1 và T2, ngay cả khi T0 lỗi.

### 1.1. Không đánh đồng ba chuyện

| Hiện tượng | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- |
| HTTP thất bại | Một request trả error notification | `HttpTestingController` flush 503 |
| State chuyển sang `error` | UI được thông báo lỗi hiện hành | Đọc `status$`/`error$` |
| Effect không nhận input tiếp theo | Luồng nhận lệnh bị complete/error hoặc subscription không còn hoạt động | Trigger input mới và tìm HTTP kế tiếp |

Một UI hiển thị lỗi đúng **chưa chứng minh** luồng Effect còn sống. Phải kiểm thử cả **input sau lỗi**.

### 1.2. Quan hệ giữa Angular, RxJS và ComponentStore

```mermaid
flowchart TD
  UI["Component gọi store.search(query)"] --> IN["Input stream của ComponentStore.effect"]
  IN --> OP["switchMap / concatMap / ..."]
  OP --> HTTP["Inner HTTP Observable"]
  HTTP -->|"next"| OK["Updater → status ready + data"]
  HTTP -->|"error"| ERR["Xử lý lỗi trong inner → status error"]
  OK --> IN
  ERR --> IN
  IN -->|"input tiếp theo"| OP
```

Sơ đồ biểu diễn **một luồng Effect tồn tại trong suốt vòng đời store**, còn HTTP chỉ là **một inner Observable** cho từng lần nhận input. Mũi tên từ `ERR` về `IN` có ý nghĩa logic là **Effect tiếp tục chờ input**, không phải việc reducer tự tạo lại subscription.

## 2. ComponentStore và khái niệm Effect

`ComponentStore<S>` thuộc package **`@ngrx/component-store`**. Nó giúp quản lý state theo scope của một component, một route hoặc một nhóm component mà không cần định nghĩa action/reducer của NgRx Global Store cho mọi tương tác.

Thành phần cơ bản:

- **Initial state:** `super(initialState)` khi tạo store.
- **Selector:** `this.select(...)` tạo Observable dẫn xuất; phiên bản phù hợp còn có `this.selectSignal(...)`.
- **Updater:** `this.updater((state, value) => nextState)` mô tả chuyển trạng thái đồng bộ.
- **Effect:** `this.effect((origin$) => origin$.pipe(...))` sở hữu subscription cho công việc bất đồng bộ.
- **Lifecycle:** subscription do Effect quản lý gắn với `ComponentStore` và được giải phóng khi store bị destroy đúng scope.

### 2.1. Ví dụ tối giản

```ts
import { Injectable } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';

interface CounterState {
  readonly count: number;
}

@Injectable()
export class CounterStore extends ComponentStore<CounterState> {
  constructor() {
    super({ count: 0 });
  }

  readonly count$ = this.select(state => state.count);

  readonly increment = this.updater((state): CounterState => ({
    ...state,
    count: state.count + 1
  }));
}
```

Component dùng:

```ts
// CounterStore phải được provide ở component/route/root phù hợp.
const store = inject(CounterStore);

store.increment();
```

**Updater** không cần HTTP hoặc subscription; nó xử lý state đồng bộ. Nếu cần gọi API, thêm **Effect**, không đặt HTTP trong updater.

### 2.2. `effect` trả gì?

```ts
readonly search = this.effect<string>((query$) =>
  query$.pipe(
    // Mỗi lần gọi this.search(value) tạo một input tại query$.
  )
);
```

`search` là **hàm trigger** (không phải Observable subscription cần component tự subscribe). Thông thường có thể gọi:

```ts
store.search('angular');
store.search('rxjs');
```

Hoặc cấp nguồn Observable:

```ts
const queries$ = new Subject<string>();
store.search(queries$);

queries$.next('angular');
queries$.next('rxjs');
```

Khi truyền Observable, cần đảm bảo **nguồn input không tự kết thúc vì lỗi chưa được xử lý**. Việc Effect xử lý lỗi HTTP đúng không cứu được một `queries$` đã gọi `error(...)` hoặc một nguồn upstream đã complete.

### 2.3. Phân biệt hai subscription

```text
                    ComponentStore instance
                             │
           subscription của Effect generator
                             │
                   origin$ / input stream
                             │
                          switchMap
                             │
                  HTTP inner subscription
```

Nếu **inner** lỗi nhưng được xử lý bên trong, subscription **outer** tiếp tục.

Nếu lỗi thoát ra làm **outer** error, một pipeline đã terminate không thể “hồi sinh” chỉ bằng cách gọi trigger thêm lần nữa. Việc hủy subscription do destroy store là một trường hợp khác: sau destroy không nên cố tiếp tục dùng store instance cũ.

## 3. Vì sao đặt `catchError` sai tầng lại làm Effect ngừng nhận input?

Xem hai pipeline trông gần giống nhau.

### 3.1. Sai: `catchError` bọc cả luồng input

```ts
import {
  EMPTY,
  catchError,
  switchMap,
  tap
} from 'rxjs';

// CHỈ MINH HỌA ANTI-PATTERN:
readonly brokenSearch = this.effect<string>(query$ =>
  query$.pipe(
    switchMap(query =>
      this.api.search(query)
    ),

    tap(courses => {
      this.patchState({ courses });
    }),

    // SAI VỊ TRÍ: bắt lỗi ở ngoài switchMap.
    catchError(error => {
      this.patchState({
        status: 'error',
        error: 'Không tải được khóa học.'
      });

      return EMPTY;
    })
  )
);
```

Khi HTTP A lỗi:

1. Error từ `api.search(A)` đi qua `switchMap` lên **outer pipeline**.
2. `catchError` ở ngoài bắt lỗi và trả `EMPTY`.
3. `EMPTY` **complete** observable thay thế.
4. Kết quả là **subscription của Effect generator đã hoàn tất**.
5. Gọi `brokenSearch('B')` sau đó không bảo đảm có consumer còn nhận input.

Vì thế, câu “đã `catchError` rồi, không có exception” **không đủ**. Cần hỏi: **Observable nào đã bị complete?**

### 3.2. Đúng: bắt lỗi của từng inner HTTP

```ts
readonly healthySearch = this.effect<string>(query$ =>
  query$.pipe(
    switchMap(query =>
      this.api.search(query).pipe(
        tap(courses => {
          this.patchState({
            courses,
            status: 'ready',
            error: null
          });
        }),

        // ĐÚNG: lỗi chỉ kết thúc request hiện hành.
        catchError(() => {
          this.patchState({
            status: 'error',
            error: 'Không tải được khóa học.'
          });

          return EMPTY;
        })
      )
    )
  )
);
```

`EMPTY` trong đoạn này chỉ làm **inner HTTP** hoàn tất mà không phát thêm dữ liệu. `switchMap`/`query$` ngoài vẫn tồn tại và sẵn sàng nhận query B.

**Hãy nhìn dấu ngoặc `.pipe(...)`:** `catchError` phải nằm trong `this.api.search(query).pipe(...)`, không phải gắn cuối `query$.pipe(...)`.

### 3.3. So sánh theo sơ đồ

```text
SAI:
query$ ── switchMap(HTTP) ── catchError(() => EMPTY)
             │
           HTTP lỗi
             └──────────────→ outer complete
                                   ↓
                           input mới không xử lý


ĐÚNG:
query$ ── switchMap(
             HTTP.pipe(
               catchError(() => EMPTY)
             )
           )
             │
           HTTP lỗi → inner complete
             │
             └──────────────→ outer tiếp tục chờ input
```

### 3.4. `catchError(() => of([]))` cũng cần đúng vị trí

```ts
switchMap(query =>
  this.api.search(query).pipe(
    catchError(() => of([] as readonly Course[]))
  )
)
```

Mẫu trên giữ outer stream, nhưng nếu xử lý `[]` như **kết quả tải thành công**, UI có thể hiểu “không có khóa học” thay vì “server lỗi”. Với bài toán phân biệt `empty` và `error`, dùng **state lỗi tường minh**; không biến mọi HTTP 503 thành danh sách rỗng.

### 3.5. `catchError((err, caught) => caught)` ở outer có giải quyết được không?

Không nên xem nó là giải pháp mặc định. Resubscribe outer sau lỗi có thể làm gián đoạn processing, mất emission, kích hoạt lại side effects hoặc tạo vòng lặp lỗi với source phát lại. Cách dễ hiểu hơn là **cô lập lỗi từng inner** và giữ luồng trigger ổn định.

## 4. Xử lý lỗi bằng `tapResponse`

NgRx cung cấp `tapResponse` từ **`@ngrx/operators`** ở các phiên bản hiện hành. Operator này được thiết kế thuận tiện cho side effect `next/error` và xử lý lỗi theo cách không làm pipeline rơi ra vì một HTTP error thông thường.

```ts
import { tapResponse } from '@ngrx/operators';

readonly search = this.effect<string>(query$ =>
  query$.pipe(
    switchMap(query =>
      this.api.search(query).pipe(
        tapResponse({
          next: courses => {
            this.patchState({
              courses,
              status: 'ready',
              error: null
            });
          },
          error: () => {
            this.patchState({
              status: 'error',
              error: 'Không tải được khóa học.'
            });
          }
        })
      )
    )
  )
);
```

Đối với các phiên bản NgRx cũ, `tapResponse` từng có cách import/hàm gọi khác; trước khi dùng trong dự án, hãy đối chiếu phiên bản package đang pin. Ví dụ trong bài dùng cú pháp **object callbacks** của API NgRx hiện hành.

### 4.1. `tapResponse` làm gì?

Về ý tưởng:

- Chạy callback `next` khi inner nhận dữ liệu thành công.
- Chạy callback `error` khi inner lỗi.
- Xử lý error bên trong operator, không mặc định phát error đó làm hỏng outer.
- Có thể hỗ trợ callback `finalize` cho việc cleanup, tùy phiên bản.

**Điều quan trọng không phải tên operator**, mà là **đặt `tapResponse` bên trong inner HTTP** trong `switchMap`.

### 4.2. `tapResponse` không tự cập nhật state

`tapResponse` không biết `CoursesState` của bạn. Nó chỉ gọi callback. Bạn vẫn phải:

- Patch/updater trạng thái `loading` khi request bắt đầu.
- Patch/updater `ready` khi success hợp lệ.
- Patch/updater `error` và error message khi failure hợp lệ.
- Loại response cũ theo policy nếu có nhiều request/writers.
- Chọn RxJS flattening operator đúng nghiệp vụ.

### 4.3. Callback của `tapResponse` cũng phải an toàn

`tapResponse` xử lý error do nguồn Observable phát ra. Nó **không phải giấy phép** để callback `next`/`error` tự ném lỗi không kiểm soát:

```ts
tapResponse({
  next: items => {
    // Nếu biến đổi items ném exception,
    // phải có error policy cho chính lỗi biến đổi.
    this.acceptItems(items);
  },
  error: error => {
    // Handler không nên tự ném tiếp.
    this.recordLoadFailure(toSafeMessage(error));
  }
})
```

Khi cần validate dữ liệu từ API, đưa validation vào inner pipeline và để lỗi validation được xử lý bởi `catchError`/`tapResponse` tại đúng ranh giới. Callback xử lý lỗi nên đơn giản, ít rủi ro ném exception, không gọi thêm nhiều side effects thiếu kiểm soát.

### 4.4. Không nhầm với NgRx Effects

`ComponentStore.effect` nhận input và cập nhật state của **ComponentStore instance**. Nó không tự dispatch `@ngrx/store` actions như NgRx Global Effects. Vì thế không nên giải thích `tapResponse` trong ComponentStore là “tự dispatch action thành công/thất bại”.

## 5. Mô hình hóa state cho một lượt search đang hoạt động

Ta xây ví dụ đầy đủ với khóa học có ID cố định:

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'basic' | 'advanced';
}

export type LoadStatus =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'error';

export interface CoursesState {
  readonly query: string;
  readonly courses: readonly Course[];
  readonly status: LoadStatus;
  readonly activeRequestId: number | null;
  readonly error: string | null;
}

export const initialCoursesState: CoursesState = {
  query: '',
  courses: [],
  status: 'idle',
  activeRequestId: null,
  error: null
};
```

### 5.1. Vì sao cần cả `status` và `error`?

Một mảng rỗng `courses=[]` có thể nghĩa là:

- Chưa từng tìm kiếm.
- Đang chờ request.
- Server đã trả **một kết quả hợp lệ nhưng không có item**.
- Server lỗi và không có dữ liệu cũ.

Không dùng `courses.length === 0` để suy ra lỗi. `status` phân biệt các trạng thái này; `error` lưu thông điệp phù hợp UI.

### 5.2. Vì sao cần `activeRequestId`?

`switchMap` hủy inner cũ **trong chính pipeline đó**, nhưng các nguồn khác có thể dispatch/ghi kết quả:

- Callback từ SDK không hỗ trợ cancel.
- Một Effect khác hoặc code legacy cập nhật state.
- Một Promise vẫn resolve sau khi UI đã chuyển query.
- Một request A cũ trả khi user đã chọn B rồi quay lại A.

Request ID giúp các methods chỉ chấp nhận **lượt request có quyền ghi**. Với cùng state/action, guard có thể được kiểm thử độc lập HTTP.

### 5.3. Các bất biến

1. Khi `status='loading'`, `activeRequestId` khác null.
2. Khi `status!=='loading'`, `activeRequestId=null`.
3. Request mới clear `error` cũ.
4. Success/failure của request ID không khớp phải là **no-op**.
5. Success hợp lệ cập nhật `courses` và chuyển `ready`.
6. Failure hợp lệ chuyển `error`, nhưng không coi failure là `courses=[]` thành công.
7. Khi query thay đổi, UI không được hiển thị dữ liệu query cũ như thể của query mới.
8. State transition đồng bộ không gọi HTTP, không sinh thời gian/ID ngẫu nhiên.

Những bất biến là **policy của ví dụ này**, không phải những field mà `ComponentStore` tự tạo. Với UX khác, bạn có thể giữ dữ liệu stale kèm cờ riêng, nhưng phải biểu diễn rõ ràng.

## 6. Dịch vụ HTTP và thông điệp lỗi an toàn

API giả định:

```text
GET /api/courses?q=angular

HTTP 200:
[
  {"id":"C101","title":"Angular Signals","level":"basic"},
  {"id":"C102","title":"Angular RxJS","level":"advanced"}
]
```

Lỗi có thể là HTTP 503/404, mất kết nối hoặc JSON sai cấu trúc.

### 6.1. API service

```ts
// courses.api.ts

import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse
} from '@angular/common/http';
import { Observable } from 'rxjs';
import { Course } from './courses.models';

@Injectable({ providedIn: 'root' })
export class CoursesApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Course[]> {
    return this.http.get<readonly Course[]>(
      '/api/courses',
      { params: { q: query } }
    );
  }
}

export function safeLoadError(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      return 'Không thể kết nối đến máy chủ.';
    }

    if (error.status === 429) {
      return 'Hệ thống đang giới hạn yêu cầu. Hãy thử lại sau.';
    }

    if (error.status >= 500) {
      return 'Máy chủ đang gặp sự cố. Hãy thử lại.';
    }
  }

  return 'Không thể tải danh sách khóa học.';
}
```

Thông điệp đưa ra UI là giá trị **serializable, có kiểm soát**. Không cho người dùng thấy nguyên `HttpErrorResponse`, stack trace, URL có token hoặc payload chứa dữ liệu nhạy cảm.

### 6.2. TypeScript typing không phải runtime validation

`http.get<readonly Course[]>` chỉ khai báo kiểu dự kiến. Nó **không** kiểm tra JSON server có thật là mảng Course với `id/title/level` hợp lệ.

Với production, hãy xác thực response tại boundary (schema validator, DTO parser), có xử lý lỗi nếu response sai. Đặt bước parse/validate trong **inner Observable** để lỗi validation đi vào cùng đường xử lý với lỗi HTTP.

```ts
// Ý tưởng, validator phải do dự án triển khai.
return this.http.get<unknown>('/api/courses', {
  params: { q: query }
}).pipe(
  map(raw => parseCourses(raw))
);
```

`parseCourses` có thể ném lỗi nếu payload sai. Đó vẫn là lỗi của **lượt request đang xử lý**, không nên làm chết outer search stream.

## 7. Updater thuần giúp tách trạng thái khỏi HTTP

Các transitions được khai báo bằng `this.updater`. Chúng không gọi API và không chạm DOM.

### 7.1. Payload typed

```ts
export interface BeginLoad {
  readonly query: string;
  readonly requestId: number;
}

export interface LoadSucceeded {
  readonly requestId: number;
  readonly courses: readonly Course[];
}

export interface LoadFailed {
  readonly requestId: number;
  readonly message: string;
}
```

### 7.2. Bắt đầu request

```ts
readonly beginLoad = this.updater((
  state,
  { query, requestId }: BeginLoad
): CoursesState => ({
  ...state,
  query,

  // Query khác: không coi items cũ là kết quả của query mới.
  // Cùng query: giữ items cũ khi retry nhưng vẫn hiển thị loading.
  courses: query === state.query ? state.courses : [],

  status: 'loading',
  activeRequestId: requestId,
  error: null
}));
```

Khi retry cùng query, ta giữ courses đã có trước đó. Nhưng ở một UX quan trọng, có thể muốn dùng field `isStale` hoặc `lastSuccessfulQuery` để phân biệt dữ liệu đang được refresh. Chính sách phải rõ, không tự gắn nhãn “mới nhất” cho dữ liệu chưa được xác nhận.

### 7.3. Success hợp lệ

```ts
readonly acceptSuccess = this.updater((
  state,
  { requestId, courses }: LoadSucceeded
): CoursesState => {
  if (
    state.status !== 'loading' ||
    state.activeRequestId !== requestId
  ) return state;

  return {
    ...state,
    courses: [...courses],
    status: 'ready',
    activeRequestId: null,
    error: null
  };
});
```

`[...courses]` sao chép mảng ngoài để tránh giữ reference mutable của payload do một service khác tái sử dụng. Trong ví dụ, `Course` chỉ chứa primitive fields; nếu có object lồng nhau, phải có chiến lược bất biến/validation phù hợp.

### 7.4. Failure hợp lệ

```ts
readonly acceptFailure = this.updater((
  state,
  { requestId, message }: LoadFailed
): CoursesState => {
  if (
    state.status !== 'loading' ||
    state.activeRequestId !== requestId
  ) return state;

  return {
    ...state,
    status: 'error',
    activeRequestId: null,
    error: message

    // Dữ liệu cùng query trước đó có thể được giữ.
  };
});
```

Không xóa `courses` khi failure nếu policy là **giữ dữ liệu đã có của cùng query trong lúc retry**. Nếu đang query mới, `beginLoad` đã xóa danh sách cũ để không trộn kết quả.

### 7.5. Reset

```ts
readonly resetSearch = this.updater(
  (_state): CoursesState => initialCoursesState
);
```

Reset làm mọi request trước đó **mất quyền ghi**, vì `status` trở về idle và `activeRequestId=null`. Nó không tự cancel HTTP; nếu cần cancel thật, phải xử lý thêm ở pipeline.

## 8. ComponentStore hoàn chỉnh: lỗi không làm mất input tiếp theo

Mã dưới đây ghép model, API, updaters và Effect thành một store. Các kiểu `Course`, `CoursesState`, `BeginLoad`, `LoadSucceeded` và `LoadFailed` được hiểu là đã khai báo/export như các mục 5–7.

```ts
// courses.store.ts

import { Injectable, inject } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import { defer, switchMap } from 'rxjs';
import { tapResponse } from '@ngrx/operators';

import {
  Course,
  CoursesState,
  BeginLoad,
  LoadSucceeded,
  LoadFailed,
  initialCoursesState
} from './courses.models';

import {
  CoursesApi,
  safeLoadError
} from './courses.api';

@Injectable()
export class CoursesStore extends ComponentStore<CoursesState> {
  private readonly api = inject(CoursesApi);
  private sequence = 0;

  constructor() {
    super(initialCoursesState);
  }

  // Observable selectors — component dùng AsyncPipe.
  readonly query$ = this.select(state => state.query);
  readonly courses$ = this.select(state => state.courses);
  readonly status$ = this.select(state => state.status);
  readonly error$ = this.select(state => state.error);
  readonly courseCount$ = this.select(
    state => state.courses.length
  );

  readonly beginLoad = this.updater((
    state,
    { query, requestId }: BeginLoad
  ): CoursesState => ({
    ...state,
    query,
    courses: query === state.query ? state.courses : [],
    status: 'loading',
    activeRequestId: requestId,
    error: null
  }));

  readonly acceptSuccess = this.updater((
    state,
    { requestId, courses }: LoadSucceeded
  ): CoursesState => {
    if (
      state.status !== 'loading' ||
      state.activeRequestId !== requestId
    ) return state;

    return {
      ...state,
      courses: courses.map(course => ({ ...course })),
      status: 'ready',
      activeRequestId: null,
      error: null
    };
  });

  readonly acceptFailure = this.updater((
    state,
    { requestId, message }: LoadFailed
  ): CoursesState => {
    if (
      state.status !== 'loading' ||
      state.activeRequestId !== requestId
    ) return state;

    return {
      ...state,
      status: 'error',
      activeRequestId: null,
      error: message
    };
  });

  readonly resetSearch = this.updater(
    (_state): CoursesState => initialCoursesState
  );

  readonly search = this.effect<string>(query$ =>
    query$.pipe(
      switchMap(rawQuery => {
        const query = rawQuery.trim();
        const requestId = ++this.sequence;

        this.beginLoad({ query, requestId });

        return defer(() => this.api.search(query)).pipe(
          tapResponse({
            next: courses => {
              this.acceptSuccess({ requestId, courses });
            },

            error: error => {
              this.acceptFailure({
                requestId,
                message: safeLoadError(error)
              });
            }
          })
        );
      })
    )
  );
}
```

### 8.1. Đọc luồng một lần tìm kiếm

```text
search("angular")
    │
    ▼
origin$ nhận input
    │
    ▼
switchMap tạo requestId = 1
    │
    ├── beginLoad(query="angular", requestId=1)
    │        └── status="loading", error=null
    │
    └── defer(() => api.search("angular"))
             ├── HTTP 200 → acceptSuccess(r1, items)
             │               └── status="ready"
             │
             └── HTTP 503 → acceptFailure(r1, message)
                             └── status="error"

outer origin$ vẫn chờ search("rxjs") hoặc retry("angular")
```

Mỗi request thành công hay thất bại đều kết thúc **nhánh inner hiện hành**. Effect **không cần được khởi tạo lại** sau HTTP 503.

### 8.2. Tại sao có `defer`?

`HttpClient.get(...)` thông thường trả cold Observable; việc tạo request thường không ném exception đồng bộ. Nhưng service adapter có thể:

- Validate query và ném lỗi.
- Lấy config/tenant sai trạng thái.
- Tạo URL với dữ liệu không hợp lệ.
- Gọi code mapping có thể throw trước khi trả Observable.

Nếu `this.api.search(query)` ném **trước khi inner Observable tồn tại**, lỗi có thể thoát khỏi callback `switchMap` và làm hỏng outer Effect.

`defer(() => this.api.search(query))` đưa việc gọi service vào lúc subscribe **bên trong inner Observable**. Khi factory throw, RxJS chuyển nó thành error notification để `tapResponse`/`catchError` bên trong xử lý.

### 8.3. Tại sao request ID được tạo trong Effect?

`++this.sequence` là biến mutable **thuộc instance store**, không nằm trong updater. Updater nhận request ID đã có để xử lý một phép chuyển trạng thái xác định.

Nếu cần request ID duy nhất xuyên nhiều instances, SSR requests, tab hoặc server workflow, dùng chiến lược identity có scope phù hợp. `sequence=1` trong hai store instances không làm chúng là cùng một request.

### 8.4. Tại sao guard ngay trong updaters?

`switchMap` ngăn những giá trị từ inner đã unsubscribe đi tiếp trong pipeline đó, nhưng **guard** còn bảo vệ state khi có nguồn kết quả khác hoặc thao tác reset.

Updaters trả **nguyên state** khi request ID không khớp. Nhờ vậy test có thể chứng minh response cũ không làm đổi state mà không cần HTTP thật.

### 8.5. Tại sao bắt lỗi không xóa `courses`?

Nếu người dùng **retry cùng query**, UI có thể giữ danh sách cũ và báo lỗi cập nhật. Nếu người dùng chuyển **query mới**, `beginLoad` đã xóa data query trước. Đây là một policy đơn giản; sản phẩm thật có thể cần `lastSuccessfulQuery`/`stale`/`refreshing` để UI minh bạch hơn.

### 8.6. Có gì không được đảm bảo?

Code này:

- **Không** tự retry HTTP sau lỗi; input mới hoặc một lệnh retry mới sẽ tạo request.
- **Không** tự làm server rollback khi client unsubscribe.
- **Không** tự có TTL/cache theo query.
- **Không** đảm bảo request ID duy nhất toàn ứng dụng.
- **Không** tự validate JSON runtime.
- **Không** hủy HTTP cũ khi chỉ gọi `resetSearch()` mà không phát input mới.
- **Không** xử lý hai operation độc lập `load` và `save` song song theo hai status riêng.

Những giới hạn này là có chủ đích để tập trung vào **lỗi không giết input stream**.

## 9. Biến thể dùng `catchError` thay `tapResponse`

Nếu dự án muốn dùng RxJS thuần, cùng ý tưởng có thể biểu đạt bằng `tap` và `catchError`:

```ts
import {
  EMPTY,
  catchError,
  defer,
  switchMap,
  tap
} from 'rxjs';

readonly searchWithCatch = this.effect<string>(query$ =>
  query$.pipe(
    switchMap(rawQuery => {
      const query = rawQuery.trim();
      const requestId = ++this.sequence;

      this.beginLoad({ query, requestId });

      return defer(() => this.api.search(query)).pipe(
        tap(courses => {
          this.acceptSuccess({ requestId, courses });
        }),

        catchError(error => {
          this.acceptFailure({
            requestId,
            message: safeLoadError(error)
          });

          return EMPTY;
        })
      );
    })
  )
);
```

**Chỉ sử dụng một trong hai Effect `search` hoặc `searchWithCatch` trong ứng dụng thật**. Đoạn này là biến thể thay thế, không phải thêm hai pipelines cho cùng một nút tìm kiếm.

### 9.1. `EMPTY` ở inner nghĩa là gì?

Khi HTTP lỗi:

1. `catchError` ghi trạng thái lỗi hợp lệ.
2. Nó thay inner error bằng `EMPTY`.
3. Inner complete.
4. Outer `query$` tiếp tục nhận những trigger tiếp theo.

Không có item giả được đưa vào data list. UI nhìn thấy `status='error'` và `error`.

### 9.2. Nếu cần trả một result union

Một biến thể có thể map response thành `Result` với hai nhánh:

```ts
type LoadResult =
  | { kind: 'success'; courses: readonly Course[] }
  | { kind: 'failure'; message: string };

const result$ = defer(() => api.search(query)).pipe(
  map((courses): LoadResult => ({
    kind: 'success',
    courses
  })),

  catchError((error): Observable<LoadResult> =>
    of({
      kind: 'failure',
      message: safeLoadError(error)
    })
  )
);
```

Cách này có thể phù hợp với code cần xử lý **một result type tường minh**. Nhưng vẫn cần đăng ký updater phù hợp cho mỗi `kind`; không biến failure thành success ngầm.

### 9.3. Không đặt `catchError` trên Observable input của người dùng nếu không cần

```ts
readonly search = this.effect<string>(query$ =>
  query$.pipe(
    // ...
    catchError(() => EMPTY) // Sai scope khi muốn sống sau lỗi inner.
  )
);
```

Một catch ở ngoài có thể hữu ích cho **lỗi thật sự của outer pipeline** có chính sách restart riêng, nhưng **không** thay thế inner error handling cho từng request.

## 10. Phân loại lỗi và tránh nhầm lỗi với danh sách rỗng

HTTP 200 với `[]` là một **success hợp lệ**. HTTP 503 là **failure**. Lỗi validate JSON cũng là failure hoặc protocol error, không phải “không tìm thấy khóa học”.

| Kết quả | State phù hợp | UI gợi ý |
| --- | --- | --- |
| HTTP 200 trả `[C101,C202]` | `ready`, courses có 2 item | Render danh sách |
| HTTP 200 trả `[]` | `ready`, courses=[] | “Không có kết quả” |
| HTTP 503 | `error`, message an toàn | Cảnh báo và nút Thử lại |
| HTTP 0/network | `error` | Kiểm tra kết nối |
| HTTP 429 | `error`; retry policy theo `Retry-After` nếu API hỗ trợ | Thông báo giới hạn |
| JSON sai schema | `error` | Thông báo dữ liệu không hợp lệ |
| Request bị hủy do query mới | Request cũ không ghi error | Tiếp tục loading query mới |
| Store bị destroy | Subscription được cleanup | Không còn UI owner để cập nhật |

### 10.1. UI không nên phụ thuộc vào Error object nguyên bản

Không đưa raw `HttpErrorResponse` vào một field state dành cho template rồi dump ra người dùng. Nó có cấu trúc phức tạp, có thể chứa URL/header/thông tin nhạy cảm, không phù hợp cho log/persistence hoặc hiển thị nguyên văn.

Một state error hữu dụng có thể mở rộng:

```ts
interface UiError {
  readonly kind:
    | 'network'
    | 'rate-limit'
    | 'server'
    | 'invalid-response'
    | 'unknown';

  readonly message: string;
}
```

Nhưng không cần dựng một error model phức tạp nếu UI chỉ cần message. Quan trọng là **lỗi được biểu diễn như dữ liệu**, không bị phép xử lý RxJS làm mất subscription.

### 10.2. Thông báo lỗi ẩn chi tiết nhưng không làm mất khả năng debug

Có thể gửi các trường kỹ thuật không nhạy cảm tới logging/observability service với quy tắc privacy thích hợp. Side effect logger phải có error policy riêng; nếu logger cũng throw trong callback xử lý lỗi, Effect có thể bị phá sau khi bạn đã cố catch HTTP error.

### 10.3. Error callback có thể tạo lỗi mới

```ts
catchError(error => {
  // Nếu parser/notification/logger này ném lỗi,
  // đó là một error mới từ error handler.
  this.logger.record(error);
  return EMPTY;
})
```

Không mặc định coi `catchError` là tấm lá chắn cho mọi lỗi do chính handler ném ra. Dùng helper thuần robust `safeLoadError` và adapter ghi log không ném, hoặc isolate lỗi logging để bảo toàn luồng điều khiển.

## 11. Chọn operator để mỗi input có chính sách đúng

Vị trí `catchError` phải được đặt trong inner của flattening operator **bất kể chọn operator nào**.

### 11.1. Ma trận điều phối

| Operator | Khi input mới đến mà inner cũ chưa xong | Khi phù hợp | Cảnh báo |
| --- | --- | --- | --- |
| `switchMap` | Unsubscribe inner cũ; lắng kết quả mới nhất | GET search/query mới nhất | Không rollback server mutation |
| `concatMap` | Xếp hàng input, chạy tuần tự | Lưu bản nháp cần thứ tự | Có thể chậm nếu request treo; cần timeout |
| `exhaustMap` | Bỏ input mới khi đang chạy | Chống double-submit cùng lệnh | Có thể bỏ lệnh mới có nghĩa |
| `mergeMap` | Cho inner chạy đồng thời, có thể giới hạn | GET độc lập theo ID | Kết quả có thể đến đảo thứ tự, cần key/ID |
| `tap` | Không flatten inner | Side effect đồng bộ | Không tự chờ Promise/Observable |

### 11.2. `switchMap` cho tìm kiếm latest

```text
query A: GET A đang chờ
query B: unsubscribe GET A, bắt đầu GET B
query C: unsubscribe GET B, bắt đầu GET C
```

Trong ví dụ chính, mỗi request mới gọi `beginLoad` với request ID mới. HTTP cũ bị unsubscribe trong pipeline; nếu có callback khác đi đến updater thì ID guard vẫn chặn.

### 11.3. `concatMap` cho lệnh có thứ tự

```ts
readonly saveDraft = this.effect<SaveCommand>(commands$ =>
  commands$.pipe(
    concatMap(command =>
      defer(() => api.save(command)).pipe(
        tapResponse({
          next: saved => this.acceptSaved(saved),
          error: err => this.acceptSaveError(err)
        })
      )
    )
  )
);
```

Đoạn này minh họa concurrency policy; `SaveCommand`, `api` và updater là các hợp đồng được feature save triển khai riêng. **Không** bê `status` của GET search sang dùng chung cho nhiều lệnh save chạy xếp hàng mà không có mô hình queue.

Với `concatMap`, khi inner của lệnh đầu lỗi, nếu lỗi được xử lý **trong inner**, queue vẫn có thể chạy lệnh kế tiếp. Nếu lỗi thoát ra outer, cả queue có thể dừng.

### 11.4. `exhaustMap` cho lệnh cần chống gửi lặp

```ts
readonly submit = this.effect<SubmitCommand>(commands$ =>
  commands$.pipe(
    exhaustMap(command =>
      defer(() => api.submit(command)).pipe(
        tapResponse({
          next: result => this.acceptSubmit(result),
          error: err => this.acceptSubmitError(err)
        })
      )
    )
  )
);
```

Khi đang submit, input mới bị **bỏ qua** theo thiết kế, không phải vì Effect đã chết. Khi inner hoàn tất (thành công **hoặc lỗi đã được handle**), input mới lại được chấp nhận.

**Phân biệt:** `exhaustMap` bỏ lệnh trong lúc bận là behavior được chọn; outer Effect không còn nhận input sau lỗi là bug.

### 11.5. `mergeMap` cho request độc lập

```ts
readonly loadById = this.effect<string>(ids$ =>
  ids$.pipe(
    mergeMap(id =>
      defer(() => api.loadById(id)).pipe(
        tapResponse({
          next: item => this.acceptItem(id, item),
          error: err => this.acceptItemError(id, err)
        })
      ),
      4 // giới hạn tối đa 4 request đồng thời
    )
  )
);
```

Với nhiều request song song, **một cờ `loading` duy nhất** có thể không đủ. Cần metadata theo ID hoặc counter in-flight; dùng một request ID toàn store có thể bỏ nhầm kết quả hợp lệ của các request khác nhau.

## 12. Retry không được làm outer Effect chết hoặc lặp vô hạn

Có hai loại “thử lại”:

1. **User retry:** người dùng bấm nút; ComponentStore Effect nhận **input mới**.
2. **Automatic retry:** RxJS tự subscribe lại một inner HTTP theo policy.

### 12.1. User retry

```ts
store.search('angular'); // r1 lỗi 503
store.search('angular'); // r2 là request mới
```

Với Effect đúng, **query string giống nhau vẫn có thể retry**. Nếu bạn tự thêm `distinctUntilChanged()` trực tiếp vào origin$:

```ts
query$.pipe(
  distinctUntilChanged(),
  switchMap(query => ...)
)
```

thì lần input `'angular'` thứ hai có thể **không** đến HTTP, vì chuỗi bằng nhau. Đây là lỗi khác với “Effect chết”.

Muốn vừa giảm request trùng do gõ phím vừa có **retry rõ ràng**, dùng input dạng command:

```ts
interface SearchCommand {
  readonly query: string;
  readonly force: boolean;
}
```

hoặc tách `searchQuery` và `retry` với một owner nhận policy chung.

### 12.2. Automatic retry có giới hạn

```ts
import {
  retry,
  throwError,
  timer
} from 'rxjs';

return defer(() => this.api.search(query)).pipe(
  retry({
    count: 2,
    delay: (error, attempt) => {
      if (!isTransient(error)) {
        return throwError(() => error);
      }

      return timer(attempt * 500);
    }
  }),

  tapResponse({
    next: courses => {
      this.acceptSuccess({ requestId, courses });
    },
    error: error => {
      this.acceptFailure({
        requestId,
        message: safeLoadError(error)
      });
    }
  })
);
```

`isTransient` là helper thuần theo hợp đồng API, ví dụ chỉ 503/timeout/network lỗi mới nên retry. **Lưu ý:** code là biến thể của inner trong Effect mục 8, không thêm song song một HTTP chain khác.

- `count:2` nghĩa là tối đa **hai lần retry sau lần thử đầu**, không phải tổng hai attempt.
- Delay ví dụ là 500ms, 1000ms; production có thể cần exponential backoff, jitter, `Retry-After` và deadline.
- `retry` đặt **trước `tapResponse`/`catchError`** để error cuối mới chuyển state.
- `switchMap` unsubscribe inner thì các timer retry của inner cũng bị hủy theo subscription.
- Không retry vô hạn hoặc retry mọi HTTP 4xx.
- Không tự động retry POST/PUT không idempotent mà thiếu server idempotency.

### 12.3. Retry cả lỗi parse/validation có thể không hợp lý

Nếu server trả JSON sai schema hoặc client code có bug, retry lại y hệt request nhiều lần có thể không giúp gì. Tách lỗi transient khỏi lỗi permanent trước khi áp dụng retry.

### 12.4. Deadline và status

Nếu HTTP/SDK không bao giờ complete, `loading` có thể treo. Có thể dùng `timeout` **bên trong inner**, rồi xử lý timeout như một lỗi có policy rõ. Đừng dùng timeout như bằng chứng rằng server chưa thực hiện tác vụ.

## 13. `finalize` chạy cả khi hủy, không chỉ khi lỗi

`finalize` là operator được gọi khi inner kết thúc do:

- Complete thành công.
- Error.
- Unsubscribe/cancellation.

Do đó đoạn sau dễ gây lỗi trong luồng đồng thời:

```ts
// DỄ SAI khi có nhiều request:
finalize(() => {
  this.patchState({ status: 'idle' });
})
```

Nếu request A bị hủy do input B mới, một callback cleanup cũ có thể sửa trạng thái đang thuộc B, tùy cách pipeline được tổ chức. Nếu request thành công rồi cập nhật `ready`, một `finalize` vô điều kiện có thể lập tức đặt lại thành `idle`, làm mất trạng thái thành công.

### 13.1. Đúng: cleanup theo request ID và ý nghĩa thao tác

```ts
private finishTransportIfCurrent(requestId: number): void {
  const state = this.get();

  if (
    state.status === 'loading' &&
    state.activeRequestId === requestId
  ) {
    // Ví dụ: nếu transport kết thúc mà chưa có success/failure,
    // chuyển sang trạng thái canceled hoặc idle theo policy.
    this.patchState({
      status: 'idle',
      activeRequestId: null
    });
  }
}
```

Đoạn này là helper minh họa. Trong store chính, success/failure đã chuyển `status` và clear ID. Khi request mới B đã thay A, guard ID ngăn finalize A sửa status B.

**Nhưng** nếu business có trạng thái `cancelled` riêng, hãy mô hình hóa `status='cancelled'` thay vì thầm xóa loading. `finalize` không phân biệt được thành công và hủy nếu bạn không lưu thêm ngữ cảnh; không dùng nó để hiển thị toast “đã hoàn tất thành công”.

### 13.2. Thứ tự `switchMap` có ý nghĩa

Với `switchMap`, khi input B đến, inner A thường được unsubscribe trước khi projector B tạo inner mới. Do đó nhiều ví dụ tưởng như finalize A không thể làm B bị ảnh hưởng. Tuy nhiên khi có **nhiều pipelines**, callbacks ngoài RxJS hoặc shared state khác, không nên lấy thứ tự tình cờ ấy làm hợp đồng chung. Guard identity vẫn là thiết kế dễ bảo trì hơn.

### 13.3. Không đưa mã cleanup có thể throw vào `finalize`

Nếu logger/toast/cleanup trong `finalize` tự ném, nó có thể tạo lỗi mới và phá pipeline. Giữ cleanup tối thiểu, isolate side effect ngoại vi và test trường hợp cancellation.

## 14. Lỗi đồng bộ xảy ra trước khi inner HTTP được tạo

Một trong những lỗi khó phát hiện nhất là error được ném **ngay trong projection callback của `switchMap`**, không phải do HTTP phát ra.

### 14.1. Ví dụ dễ sai

```ts
readonly searchBrokenBySyncThrow = this.effect<string>(
  query$ => query$.pipe(
    switchMap(query =>
      this.api.search(query).pipe(
        catchError(() => EMPTY)
      )
    )
  )
);
```

Nếu `this.api.search(query)` **ném lỗi đồng bộ trước khi trả về Observable**, RxJS chưa có inner `.pipe(catchError(...))` để xử lý. Error có thể thoát ra và terminate outer.

### 14.2. Dùng `defer` làm ranh giới an toàn

```ts
readonly searchSafe = this.effect<string>(
  query$ => query$.pipe(
    switchMap(query =>
      defer(() => this.api.search(query)).pipe(
        catchError(error => {
          this.recordError(safeLoadError(error));
          return EMPTY;
        })
      )
    )
  )
);
```

`defer` gọi factory khi inner được subscribe; nếu factory throw, nó chuyển throw thành **error notification từ inner**. Bây giờ `catchError` nằm đúng tầng có thể bắt.

Ví dụ ở đây giả định `recordError` là method/updater không ném. Nếu `recordError` lại ném, bạn vẫn cần error policy cho chính callback ấy.

### 14.3. Lỗi từ xử lý dữ liệu cũng cần bắt trong inner

```ts
switchMap(query =>
  defer(() => this.api.search(query)).pipe(
    map(raw => validateAndNormalizeCourses(raw)),
    tap(courses => this.acceptCourses(courses)),
    catchError(error => {
      this.acceptError(safeLoadError(error));
      return EMPTY;
    })
  )
)
```

Lỗi `validateAndNormalizeCourses` ném sẽ được `catchError` xử lý vì `map` nằm **trước catchError trong cùng inner chain**. Tránh gọi validator có thể throw **trước** khi tạo inner.

## 15. Component Angular hiển thị lỗi và cho input mới

Component chỉ inject store và gửi lệnh. Nó không cần tự subscribe HTTP hay tạo thêm một Subject trung gian cho mỗi button click.

```ts
// courses-search.component.ts

import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { CoursesStore } from './courses.store';

@Component({
  selector: 'app-courses-search',
  standalone: true,
  imports: [AsyncPipe],
  providers: [CoursesStore],
  template: `
    <h2>Tìm khóa học</h2>

    <label>
      Từ khóa
      <input #keyword type="search" value="angular" />
    </label>

    <button type="button" (click)="search(keyword.value)">
      Tìm kiếm
    </button>

    <button type="button" (click)="retry()">
      Thử lại
    </button>

    @if (store.status$ | async; as status) {
      @if (status === 'loading') {
        <p>Đang tải...</p>
      }

      @if (status === 'error') {
        <p role="alert">
          {{ store.error$ | async }}
        </p>
      }

      @if (status === 'ready') {
        <p>Đã tải thành công.</p>
      }
    }

    <p>Số khóa học: {{ store.courseCount$ | async }}</p>

    @for (course of (store.courses$ | async) ?? []; track course.id) {
      <article>
        <h3>{{ course.title }}</h3>
        <p>{{ course.level }}</p>
      </article>
    } @empty {
      @if ((store.status$ | async) === 'ready') {
        <p>Không có kết quả phù hợp.</p>
      }
    }
  `
})
export class CoursesSearchComponent {
  readonly store = inject(CoursesStore);

  private lastQuery = '';

  search(raw: string): void {
    this.lastQuery = raw.trim();
    this.store.search(this.lastQuery);
  }

  retry(): void {
    // Retry là một input mới, dù query string không đổi.
    this.store.search(this.lastQuery);
  }
}
```

### 15.1. Vì sao không tự `subscribe()` ở component?

`this.store.search(query)` là trigger của `ComponentStore.effect`; nó không yêu cầu:

```ts
// KHÔNG CẦN:
this.store.search(query).subscribe();
```

`search` không được thiết kế là một Observable trả về để component subscribe thủ công. Lấy Observable từ `store.courses$`/`status$` và dùng `AsyncPipe` để template quản lý subscription.

### 15.2. Vì sao vẫn cho bấm tìm query mới khi đang loading?

Ví dụ dùng `switchMap` cho GET latest. Nếu disable nút tìm suốt `loading`, user không thể đổi ý trong lúc request A chậm. Điều đó có thể là policy hợp lệ ở một số màn hình, nhưng với search mới nhất ta cho phép B thay A.

### 15.3. Nút Retry phải dùng query đã thử

Nếu UI có `input` đã thay nhưng chưa submit, retry cần rõ nghĩa: **thử lại request lỗi gần nhất** hay **tìm từ khóa hiện đang gõ**? Trong ví dụ, `lastQuery` là query đã submit. Với production, có thể lấy `query` từ store (qua Signal selector phiên bản phù hợp), tránh hai nguồn sự thật nếu state được thay từ nguồn khác.

### 15.4. Provider scope

`providers: [CoursesStore]` tại component tạo instance Store thuộc component ấy. Khi component bị destroy, store và Effect subscriptions được teardown. Nếu muốn chia sẻ một Store giữa các child routes/components, provide ở route/ancestor injector; nếu ứng dụng dùng root store, cần cân nhắc dữ liệu private, stale cache và lifecycle dài hơn.

Không đăng ký cùng Store ở cả parent và child nếu bạn mong chúng **chia sẻ một state**: hai provider tokens cùng class ở hai injector levels có thể tạo **hai instances khác nhau**.

### 15.5. Có thể đọc bằng Signal không?

Trong các phiên bản NgRx ComponentStore có `selectSignal`:

```ts
readonly status = this.selectSignal(state => state.status);
readonly error = this.selectSignal(state => state.error);
```

Khi đó template đọc `store.status()`/`store.error()`. Nhưng `selectSignal` không tự khắc phục inner HTTP error: phần Effect vẫn phải xử lý đúng. Đối chiếu API với phiên bản NgRx/Angular dự án đang dùng; ví dụ chính sử dụng Observable selectors + `AsyncPipe` để dễ kiểm thử các emissions.


## 16. Kiểm thử HTTP 503 rồi nhận input mới

Đây là **bài kiểm thử bắt buộc** để chứng minh mục tiêu: sau HTTP 503, người dùng vẫn gửi input mới và store tiếp tục nhận kết quả. Các ca dưới đây dùng Jasmine, Angular TestBed và `HttpTestingController`. Mỗi test khởi tạo store instance mới.

### 16.1. Cấu hình TestBed

```ts
// courses.store.spec.ts

import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

import { CoursesStore } from './courses.store';

describe('CoursesStore Effect error recovery', () => {
  let store: CoursesStore;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CoursesStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(CoursesStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('HTTP 503 không ngăn input mới sau đó', () => {
    store.search('angular');

    const first = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'angular'
    );

    expect(first.request.method).toBe('GET');

    first.flush('Service Unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    expect(store.get().status).toBe('error');
    expect(store.get().error).toBe(
      'Máy chủ đang gặp sự cố. Hãy thử lại.'
    );
    expect(store.get().activeRequestId).toBeNull();

    // Đây mới là assert chứng minh Effect còn nhận input.
    store.search('rxjs');

    const second = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'rxjs'
    );

    second.flush([
      {
        id: 'C202',
        title: 'RxJS Operators',
        level: 'advanced'
      }
    ]);

    expect(store.get().query).toBe('rxjs');
    expect(store.get().status).toBe('ready');
    expect(store.get().error).toBeNull();
    expect(store.get().courses.map(item => item.id))
      .toEqual(['C202']);
  });
});
```

**Vì sao test này có giá trị?** Nếu `catchError(() => EMPTY)` bị đặt ở outer pipeline, request đầu có thể đưa state sang `error` như mong đợi, khiến test chỉ kiểm tra error **vẫn xanh**. Chỉ khi `store.search('rxjs')` sau đó và `http.expectOne(...)` bắt được GET mới, ta mới có bằng chứng về **khả năng tiếp tục nhận input**.

### 16.2. Trạng thái không bị mắc kẹt ở loading

```ts
it('loading được clear khi HTTP lỗi', () => {
  store.search('angular');

  expect(store.get().status).toBe('loading');
  expect(store.get().activeRequestId).not.toBeNull();

  http.expectOne(req =>
    req.params.get('q') === 'angular'
  ).flush('Service Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  expect(store.get().status).toBe('error');
  expect(store.get().activeRequestId).toBeNull();
});
```

Nếu callback lỗi chỉ log nhưng không cập nhật status, UI có thể hiển thị “Đang tải…” mãi mãi dù request đã kết thúc. Khả năng nhận input tiếp theo và khả năng **thể hiện trạng thái đúng** là hai yêu cầu riêng.

### 16.3. Test lại cùng query sau lỗi

```ts
it('retry cùng query sau lỗi vẫn tạo GET mới', () => {
  store.search('angular');

  http.expectOne(req =>
    req.params.get('q') === 'angular'
  ).flush('Service Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  expect(store.get().status).toBe('error');

  // Input giống hệt nhưng là một ý định retry mới.
  store.search('angular');

  const retry = http.expectOne(req =>
    req.params.get('q') === 'angular'
  );

  expect(store.get().status).toBe('loading');
  expect(store.get().error).toBeNull();

  retry.flush([]);

  expect(store.get().status).toBe('ready');
  expect(store.get().courses).toEqual([]);
  expect(store.get().error).toBeNull();
});
```

Kết quả `[]` sau retry là **thành công rỗng**, không phải lỗi. Test này còn phát hiện tình huống `distinctUntilChanged()` đặt sai trong origin$ khiến retry cùng query bị bỏ qua.

### 16.4. HTTP 200 với danh sách rỗng không phải lỗi

```ts
it('200 với [] là ready, không phải error', () => {
  store.search('empty');

  http.expectOne(req =>
    req.params.get('q') === 'empty'
  ).flush([]);

  expect(store.get().status).toBe('ready');
  expect(store.get().courses).toEqual([]);
  expect(store.get().error).toBeNull();
});
```

Một feature tốt không chuyển `status='error'` chỉ vì có 0 item, và cũng không chuyển HTTP 503 thành 200 `[]` giả.

## 17. Kiểm thử lỗi đồng bộ khi tạo inner Observable

Một service có thể **ném exception đồng bộ** trước khi trả Observable. Mẫu dùng `defer` trong Effect chính bảo vệ cả trường hợp này.

### 17.1. Fake API có một lỗi đồng bộ

```ts
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { CoursesApi } from './courses.api';
import { CoursesStore } from './courses.store';

describe('CoursesStore synchronous API factory error', () => {
  let store: CoursesStore;

  beforeEach(() => {
    const fakeApi = {
      search: jasmine.createSpy('search')
        .and.callFake((query: string) => {
          if (query === 'bad-query') {
            throw new Error('Invalid adapter configuration');
          }

          return of([
            {
              id: 'C101',
              title: 'Angular Signals',
              level: 'basic' as const
            }
          ]);
        })
    };

    TestBed.configureTestingModule({
      providers: [
        CoursesStore,
        {
          provide: CoursesApi,
          useValue: fakeApi
        }
      ]
    });

    store = TestBed.inject(CoursesStore);
  });

  it('synchronous throw được handle, input mới vẫn chạy', () => {
    store.search('bad-query');

    expect(store.get().status).toBe('error');
    expect(store.get().activeRequestId).toBeNull();

    store.search('angular');

    expect(store.get().status).toBe('ready');
    expect(store.get().courses.map(item => item.id))
      .toEqual(['C101']);
  });
});
```

`api.search('bad-query')` ném trước khi có HTTP Observable. `defer(() => this.api.search(query))` chuyển lỗi ấy thành error notification **trong inner**, nhờ đó `tapResponse` vẫn xử lý và outer input stream tiếp tục.

**Phạm vi:** ví dụ này kiểm tra lỗi service factory, **không** giả lập HTTP transport. Test HTTP 503 đã nằm ở mục 16.

### 17.2. Khi không có GET mới, cần phân biệt nguyên nhân

- `this.api.search(query)` có đang gọi **ngoài `defer`** rồi throw trước inner `.pipe(...)` không?
- `catchError` có đặt **cuối `query$.pipe(...)`** không?
- `safeLoadError` hoặc error updater có đang tự throw không?
- Có `tap`/`map` nằm ngoài inner có thể throw không?
- Source Observable truyền vào `store.search(input$)` có tự error/complete không?
- Store injector có bị destroy giữa hai lần trigger không?
- Có `distinctUntilChanged`, `exhaustMap` hay `filter` đang **cố tình bỏ input** không?
- Có provider thứ hai tạo một Store instance khác không?

Không vội quy mọi trường hợp “không có HTTP mới” cho riêng lỗi `catchError`.

## 18. Kiểm thử cancellation và response sai thứ tự

Bài học về khả năng nhận input tiếp theo cần đi cùng **chính sách hủy request cũ**. Nếu người dùng đổi query A → B mà HTTP A về muộn và ghi đè B, Effect vẫn “sống” nhưng state sai.

### 18.1. `switchMap` unsubscribe GET cũ

```ts
it('query mới hủy HTTP cũ và lấy kết quả mới', () => {
  store.search('angular');

  const requestA = http.expectOne(req =>
    req.params.get('q') === 'angular'
  );

  store.search('rxjs');

  expect(requestA.cancelled).toBeTrue();

  const requestB = http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  requestB.flush([
    {
      id: 'C303',
      title: 'RxJS nâng cao',
      level: 'advanced'
    }
  ]);

  expect(store.get().query).toBe('rxjs');
  expect(store.get().status).toBe('ready');
  expect(store.get().courses.map(item => item.id))
    .toEqual(['C303']);
});
```

`TestRequest.cancelled` mô tả việc unsubscribe ở HTTP testing backend, **không** chứng minh backend production đã dừng xử lý hoặc mutation server rollback.

### 18.2. Không `flush` một request đã bị hủy

`HttpTestingController` không được thiết kế để giả lập “HTTP vẫn phát tới subscriber sau unsubscribe” bằng cách flush `TestRequest` canceled. Muốn chứng minh state guard trước callback từ SDK không hủy được hoặc code khác, hãy **gọi updater trực tiếp** trong unit test.

### 18.3. A → B → A với request identity

```ts
// courses.updaters.spec.ts
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { CoursesApi } from './courses.api';
import { CoursesStore } from './courses.store';

describe('CoursesStore request identity', () => {
  let store: CoursesStore;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CoursesStore,
        {
          provide: CoursesApi,
          useValue: { search: () => of([]) }
        }
      ]
    });

    store = TestBed.inject(CoursesStore);
  });

  it('A cũ không ghi đè A mới dù cùng query', () => {
    store.beginLoad({ query: 'angular', requestId: 1 });
    store.beginLoad({ query: 'rxjs', requestId: 2 });
    store.beginLoad({ query: 'angular', requestId: 3 });

    const beforeLate = store.get();

    store.acceptSuccess({
      requestId: 1,
      courses: [
        {
          id: 'C101',
          title: 'Angular CŨ',
          level: 'basic'
        }
      ]
    });

    store.acceptFailure({
      requestId: 2,
      message: 'Lỗi từ B cũ'
    });

    expect(store.get()).toBe(beforeLate);
    expect(store.get().status).toBe('loading');
    expect(store.get().activeRequestId).toBe(3);

    store.acceptSuccess({
      requestId: 3,
      courses: [
        {
          id: 'C101',
          title: 'Angular MỚI',
          level: 'advanced'
        }
      ]
    });

    expect(store.get().status).toBe('ready');
    expect(store.get().courses[0].title).toBe('Angular MỚI');
    expect(store.get().courses[0].level).toBe('advanced');
  });

  it('reset vô hiệu hóa success cũ', () => {
    store.beginLoad({ query: 'angular', requestId: 11 });
    store.resetSearch();

    const reset = store.get();

    store.acceptSuccess({
      requestId: 11,
      courses: [
        {
          id: 'C101',
          title: 'Response cũ',
          level: 'basic'
        }
      ]
    });

    expect(store.get()).toBe(reset);
    expect(store.get().status).toBe('idle');
    expect(store.get().courses).toEqual([]);
  });
});
```

Nếu chỉ so `state.query === 'angular'`, request A1 cũ có thể được nhận khi người dùng quay về A3. Cần so **lượt request** chứ không chỉ so text query.

## 19. Input Observable vẫn sống sau một lỗi HTTP

`ComponentStore.effect` có thể nhận một giá trị hoặc một Observable làm nguồn trigger. Với input Observable, có thêm tầng upstream cần quản lý.

### 19.1. `Subject` phát input mới sau HTTP 503

```ts
import { Subject } from 'rxjs';

it('Observable input vẫn nhận giá trị sau HTTP lỗi', () => {
  const queries$ = new Subject<string>();
  store.search(queries$);

  queries$.next('angular');

  http.expectOne(req =>
    req.params.get('q') === 'angular'
  ).flush('Service Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  expect(store.get().status).toBe('error');

  queries$.next('rxjs');

  const next = http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  next.flush([
    {
      id: 'C202',
      title: 'RxJS',
      level: 'advanced'
    }
  ]);

  expect(store.get().status).toBe('ready');
  expect(store.get().query).toBe('rxjs');

  queries$.complete();
});
```

Nó khác việc gọi `store.search('angular')` rồi `store.search('rxjs')`: test chứng minh **cùng một subscription vào Observable input** có thể sống qua lỗi inner HTTP.

### 19.2. Nếu `queries$` tự error thì sao?

```ts
const queries$ = new Subject<string>();

queries$.next('angular');
queries$.error(new Error('Upstream input failed'));

// Sau một terminal error, Subject không phát tiếp next.
queries$.next('rxjs');
```

Đây là quy tắc **Observable terminal events**. Xử lý lỗi HTTP trong inner ComponentStore Effect **không thể hồi sinh chính Subject đã error/complete**. Với input từ Router, Form hoặc WebSocket, hãy xử lý/reconnect ở **tầng upstream** và không gọi `subject.error` chỉ để biểu diễn một HTTP 503.

### 19.3. Input Observable vs retry command

Nếu input do `valueChanges` của FormControl, việc filter trùng query có thể hợp lý cho **gõ phím**. Nhưng thao tác **Thử lại** cùng query cần một intent riêng. Có thể thiết kế:

```ts
interface SearchIntent {
  readonly query: string;
  readonly reason: 'typing' | 'retry' | 'refresh';
}
```

Sau đó debounce/dedup input `typing`, nhưng không bỏ những intent `retry`. Không đưa mọi event qua một `distinctUntilChanged()` chung chỉ so query string.

## 20. Lifecycle: rời component và teardown Effect

### 20.1. Component-scoped provider

```ts
import { Component, inject } from '@angular/core';
import { CoursesStore } from './courses.store';

@Component({
  standalone: true,
  selector: 'app-search-host',
  template: '',
  providers: [CoursesStore]
})
class SearchHostComponent {
  readonly store = inject(CoursesStore);
}
```

Khi Angular destroy instance component và injector sở hữu `CoursesStore`, ComponentStore có thể teardown các subscription của Effect theo lifecycle được quản lý bởi store.

### 20.2. Test destroy trong lúc HTTP còn pending

```ts
describe('ComponentStore lifecycle', () => {
  it('destroy component unsubscribe HTTP pending', () => {
    TestBed.configureTestingModule({
      imports: [SearchHostComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    const http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(
      SearchHostComponent
    );

    fixture.componentInstance.store.search('angular');

    const request = http.expectOne(req =>
      req.params.get('q') === 'angular'
    );

    fixture.destroy();

    expect(request.cancelled).toBeTrue();
    http.verify({ ignoreCancelled: true });
  });
});
```

Đây là test cho **component provider scope**. Nếu Store được cung cấp ở root, destroy component **không** destroy root Store. Không áp dụng kỳ vọng teardown này cho một root Store vẫn đang sống.

### 20.3. Hai providers có thể tạo hai stores

```text
Route providers: [CoursesStore]
    └── CoursesPageComponent providers: [CoursesStore]
           └── ChildComponent inject(CoursesStore)
```

Hai lần provide có thể tạo **hai instances**. User gọi search trên một Store nhưng template đọc Store khác sẽ trông như mất input. Xác định **một provider owner** trong phạm vi state muốn chia sẻ.

### 20.4. Không nhầm hủy client với rollback server

Unsubscribe GET thường ngừng theo dõi/cancel client request, nhưng một Promise hoặc mutation POST/PUT có thể vẫn hoàn tất ở backend. Với dữ liệu có side effect server, cần idempotency/ack và conflict policy tương ứng.

### 20.5. ComponentStore không cần Global NgRx Store

`@ngrx/component-store` được cung cấp như service qua Angular DI, không phải feature reducer của `@ngrx/store`. Không cần `provideStore()` chỉ để `CoursesStore extends ComponentStore` hoạt động. Hai mô hình có thể cùng tồn tại trong một app.


## 21. Chẩn đoán khi “sau lỗi không gọi API nữa”

Trước khi thêm retry vô hạn hoặc khởi tạo lại ComponentStore, cần xác định **nơi pipeline ngừng tiến triển**.

### 21.1. Điều tra theo từng tầng

1. **Input có được phát?** Hàm trigger `store.search(...)` được gọi thật hay button bị disable?
2. **Đúng Store instance?** UI và command có inject cùng instance/ngữ cảnh DI không?
3. **Operator có cố ý bỏ input?** `distinctUntilChanged` chặn retry cùng query? `exhaustMap` đang bận? `filter` trả false?
4. **HTTP mới có được subscribe?** `HttpTestingController.expectOne` hoặc Network inspector có thấy GET?
5. **Vị trí handler lỗi?** `catchError`/`tapResponse` nằm ở **inner** hay **outer**?
6. **Có synchronous throw?** Validator/query mapping/API adapter throw trước khi inner được tạo?
7. **Error handler tự throw?** Logger, notification, parser, state updater có tạo exception mới không?
8. **Nguồn input đã complete/error?** `Subject`, WebSocket adapter hay event stream?
9. **Store đã bị destroy?** Component/route injector sở hữu Store còn sống không?
10. **Queue đang kẹt?** `concatMap` đợi một inner chưa bao giờ complete, cần timeout/recovery?
11. **HTTP có trả nhưng state không đổi?** Request ID guard loại kết quả; kiểm tra source và active ID.
12. **State đổi nhưng UI không phản ánh?** Selector, AsyncPipe, Signals equality hoặc provider instance.

### 21.2. Timeline quan sát có thể kiểm chứng

```text
trigger received  query=angular   requestId=1
HTTP subscribed   query=angular   requestId=1
HTTP failed       status=503      requestId=1
state transitioned to error       requestId=1

trigger received  query=rxjs      requestId=2
HTTP subscribed   query=rxjs      requestId=2
HTTP succeeded    items=1         requestId=2
state transitioned to ready       requestId=2
```

Khi gỡ lỗi, log nên **tối thiểu hóa dữ liệu**: không in access token, cookie, form private, URL có secret hoặc raw response nhạy cảm. Logging là side effect có error policy riêng, không được vô tình làm chết luồng đang điều tra.

### 21.3. Không đoán từ một thông báo trên UI

“Có toast 503” chỉ chứng minh một error callback được gọi. Nó không chứng minh:

- Catch đã ở tầng đúng.
- Input subscription còn sống.
- Loading được clear.
- HTTP mới vẫn được subscribe.
- Retry cùng query không bị lọc.
- Updater bảo vệ kết quả cũ.

Vì thế, test quan trọng nhất phải mô phỏng **ít nhất hai input liên tiếp**, trong đó input đầu thất bại.

## 22. Các anti-pattern thường gặp

### 22.1. Outer `catchError(() => EMPTY)`

```ts
origin$.pipe(
  switchMap(...),
  catchError(() => EMPTY)
);
```

Sau error, Observable thay thế có thể complete **cả generator**. Với lỗi HTTP thông thường, đưa handler vào inner.

### 22.2. `tapResponse` đặt ngoài `switchMap`

```ts
// KHÔNG phù hợp nếu cần cô lập lỗi từng request:
query$.pipe(
  switchMap(query => api.search(query)),
  tapResponse({ next: ..., error: ... })
);
```

Nó có thể xử lý lỗi bằng cách hoàn tất **toàn outer pipeline**. Dùng `api.search(query).pipe(tapResponse(...))` trong callback flattening.

### 22.3. Tạo subscription con trong `tap`

```ts
// Không nên:
readonly search = this.effect<string>(query$ =>
  query$.pipe(
    tap(query => {
      this.api.search(query).subscribe();
    })
  )
);
```

Subscription con không thuộc flattening/cancellation policy rõ, khó teardown và handle lỗi. Dùng `switchMap`/`concatMap`/`mergeMap`/`exhaustMap`.

### 22.4. Catch rồi không đổi trạng thái

```ts
catchError(() => EMPTY)
```

Có thể giữ Effect sống nhưng để UI kẹt `loading`. Error path cần chuyển `status='error'`, clear active request ID và cung cấp retry.

### 22.5. Dùng `of([])` để che mọi lỗi

HTTP 200 `[]` là thành công rỗng; HTTP 503 là lỗi. Nếu đều được chuyển thành `ready, []`, UX và observability mất khả năng phân biệt.

### 22.6. Error handler tiếp tục throw

Logger, parser hoặc toast trong `catchError` có thể ném lỗi mới. Error handler phải đủ robust hoặc isolate side effect phụ.

### 22.7. Retry tất cả lỗi vô hạn

Không retry vô hạn 400/401/403, lỗi schema hoặc mutation không idempotent. Dùng giới hạn, delay, loại lỗi và server policy rõ ràng.

### 22.8. Tưởng `switchMap` hủy mọi công việc server

Unsubscribe điều khiển subscription/client, không chắc hoàn tác backend. Với save/payment, chọn concurrency và idempotency thích hợp.

### 22.9. `distinctUntilChanged` chặn retry cùng query

Hai input `search('angular')` có thể là hai **ý định người dùng khác nhau**. Dùng command intent hoặc đường retry tách biệt.

### 22.10. `exhaustMap` bỏ input mới nhưng lại bị hiểu là Effect chết

`exhaustMap` **cố ý bỏ** input khi đang có inner hoạt động. Chọn nó khi policy cho phép bỏ lệnh, không dùng cho search newest.

### 22.11. `finalize` tự đặt `status='idle'`

Finalize chạy cả complete, error và unsubscribe. Nếu luôn reset status, có thể xóa kết quả `ready` hoặc làm sai request hiện hành. Guard ID và dùng state machine đúng.

### 22.12. Lưu raw Error object trong state

Đừng đổ nguyên HttpErrorResponse/stack/headers vào template hoặc state dùng cho persistence. Lưu error kind/message an toàn.

### 22.13. Đặt HTTP trong selector hoặc updater

```ts
// SAI về trách nhiệm:
readonly courses$ = this.select(state => {
  this.api.search(state.query).subscribe();
  return state.courses;
});
```

Selector phải thuần, updater phải đồng bộ. HTTP thuộc Effect/repository.

### 22.14. Component giữ bản sao writable không cần thiết

```ts
// Anti-pattern nếu chỉ cần đọc state:
this.store.courses$.subscribe(items => {
  this.localItems.set(items);
});
```

Đây là hai nguồn state và một subscription thủ công không cần thiết. Dùng `AsyncPipe` hoặc Signal selector.

### 22.15. Test chỉ kiểm tra lỗi hiện ra

Một test `status='error'` sau 503 **không bắt được outer đã complete**. Phải assert HTTP mới thực sự được subscribe sau input tiếp theo.

### 22.16. Gộp nhiều request độc lập vào một `activeRequestId`

Một ID phù hợp cho search latest, nhưng không phù hợp một lúc tải nhiều ID trong `mergeMap`. Với nhiều jobs, dùng status map theo ID/query hoặc bộ đếm in-flight.

### 22.17. Xem `resetSearch` là hủy HTTP

Reset chỉ làm response cũ mất quyền ghi. Nếu request vẫn pending, nó có thể tiếp tục tiêu tốn network. Test cancellation riêng.

### 22.18. Không có guard cho callbacks ngoài stream

Nếu một Promise/SDK callback vẫn trả sau khi người dùng đổi query, `patchState({courses:old})` vô điều kiện có thể ghi đè dữ liệu mới. Updater guard request ID giúp bảo vệ state.

## 23. Bài tập thực hành

Ứng dụng Angular có màn **Tìm khóa học** với `CoursesStore extends ComponentStore<CoursesState>`. API giả định:

```text
GET /api/courses?q=<query>
```

Không yêu cầu server thật; dùng `HttpTestingController` hoặc mock API. Dữ liệu mẫu:

```json
{
  "angular": [
    { "id": "C101", "title": "Angular Signals", "level": "basic" },
    { "id": "C102", "title": "Angular RxJS", "level": "advanced" }
  ],
  "rxjs": [
    { "id": "C202", "title": "RxJS Operators", "level": "advanced" }
  ],
  "empty": []
}
```

Các ca bên dưới **độc lập**. Mỗi ca tạo store instance mới và chỉ xét các input của ca đó.

### 23.1. Ca A — HTTP 503 rồi nhận input mới

1. Trigger `search('angular')`.
2. Flush HTTP 503.
3. Assert `status='error'`, có error message, `activeRequestId=null`.
4. Trigger `search('rxjs')`.
5. Flush HTTP 200 trả C202.
6. Assert `status='ready'`, `error=null`, `courses=[C202]`.

**Yêu cầu:** thử chuyển `catchError` ra outer và chứng minh test bắt được việc GET B không được subscribe.

### 23.2. Ca B — retry cùng query

1. `search('angular')` trả HTTP 503.
2. `search('angular')` lần nữa.
3. HTTP lần thứ hai trả C101/C102.

**Kỳ vọng:** hai GET riêng đến cùng query theo hai lần trigger; lần sau thành công, count = **2**. Không dùng `distinctUntilChanged` làm mất ý định retry.

### 23.3. Ca C — thành công rỗng

1. `search('empty')`.
2. Flush HTTP 200 với `[]`.

**Kỳ vọng:** `status='ready'`, `courses=[]`, `error=null`. UI hiển thị “Không có kết quả”, không phải “Không kết nối được server”.

### 23.4. Ca D — đổi query khi HTTP còn pending

1. `search('angular')`, request A còn chờ.
2. `search('rxjs')`.
3. Assert request A bị unsubscribe/cancel ở HTTP testing backend.
4. Flush request B trả C202.

**Kỳ vọng:** UI chỉ hiển thị C202 và query hiện hành là `rxjs`. Không flush request A đã canceled để giả lập race.

### 23.5. Ca E — A → B → A và request ID

Test updaters độc lập với HTTP:

1. `beginLoad({query:'angular',requestId:1})`.
2. `beginLoad({query:'rxjs',requestId:2})`.
3. `beginLoad({query:'angular',requestId:3})`.
4. `acceptSuccess({requestId:1,courses:[C101 cũ]})`.
5. `acceptFailure({requestId:2,message:'Lỗi cũ'})`.
6. `acceptSuccess({requestId:3,courses:[C101 mới]})`.

**Kỳ vọng:** hai callback cũ không thay state; request ID 3 được nhận. Cùng query text A **không** đồng nghĩa cùng lượt request.

### 23.6. Ca F — service throw đồng bộ

1. Mock `CoursesApi.search('bad-query')` **throw trước khi trả Observable**.
2. Trigger `search('bad-query')`.
3. Assert state error.
4. Trigger `search('angular')`.
5. Mock trả `of([C101])`.

**Kỳ vọng:** outer Effect vẫn sống nhờ `defer` và catch ở inner.

### 23.7. Ca G — input đến từ Subject

1. Tạo `const inputs$ = new Subject<string>()`.
2. Gọi `store.search(inputs$)`.
3. Emit `angular`, flush 503.
4. Emit `rxjs`, flush 200.

**Kỳ vọng:** cùng input subscription tiếp tục xử lý sau HTTP error. Không gọi `inputs$.error` để báo HTTP 503.

### 23.8. Ca H — destroy component scope

1. Host component có `providers:[CoursesStore]`.
2. Tạo component và gọi `search('angular')`.
3. HTTP còn pending.
4. Destroy fixture.

**Kỳ vọng:** GET được unsubscribe trong HTTP testing backend. Đừng đòi một root Store đang sống có cùng behavior.

### 23.9. Ca I — chọn concurrency operator

Cho ba nghiệp vụ:

1. Search GET chỉ quan tâm query cuối.
2. Lưu bản nháp PUT cần xử lý đúng thứ tự.
3. Chặn double-submit khi submit hiện hành đang chạy.

**Nhiệm vụ:** chọn `switchMap`, `concatMap`, `exhaustMap` tương ứng; giải thích vì sao cả ba vẫn cần inner error handling và vì sao unsubscribe một PUT không phải rollback server.

### 23.10. Ca J — lỗi từ logger trong error handler

1. Trigger HTTP 503.
2. Logger mock throw.
3. Bản Effect chưa isolate logger có thể lỗi.
4. Sửa adapter/error handler để không throw ra outer.
5. Trigger query mới và assert GET mới vẫn được subscribe.

**Yêu cầu:** không biến lỗi logger thành HTTP failure mới hoặc xóa nhầm trạng thái đã có.

### 23.11. Yêu cầu lập trình

1. Định nghĩa `Course`, `CoursesState` và initial state typed.
2. Tạo `CoursesStore extends ComponentStore<CoursesState>`, `@Injectable()`, `super(initialState)`.
3. Viết `beginLoad`, `acceptSuccess`, `acceptFailure`, `resetSearch` dưới dạng updater thuần.
4. Không gọi HTTP trong updater; guard bằng request ID.
5. Viết Effect `search` với `switchMap` và **inner `tapResponse`** hoặc inner `catchError`.
6. Dùng `defer` để cả service factory sync throw được xử lý.
7. Expose `courses$`, `status$`, `error$`; component dùng `AsyncPipe`.
8. Viết test A–J độc lập, không dùng sleep thời gian thật để “chữa” scheduling.
9. Phân biệt cancellation HTTP với state guard.
10. Giới hạn retry tự động theo loại lỗi.
11. Đảm bảo retry cùng query là một input hợp lệ.
12. Viết một đoạn giải thích vì sao `catchError(() => EMPTY)` ở outer khác với ở inner.

### 23.12. Bảng tự đối chiếu

| Ca | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| A | 503 cho A → 200 cho B | Error rồi ready; B được gọi |
| B | 503 A → retry A | Hai GET cùng query; count = 2 |
| C | 200 `[]` | Ready, không có item, không error |
| D | A pending → B | A canceled trong test, chỉ B hiển thị |
| E | A1 → B2 → A3 | Chỉ request ID 3 có quyền ghi |
| F | Adapter throw sync → input mới | Error rồi request mới chạy |
| G | Subject emit A, 503, emit B | Cùng input stream tiếp tục |
| H | Destroy component provider | Pending HTTP unsubscribed |
| I | Search/save/submit | `switchMap/concatMap/exhaustMap` đúng policy |
| J | Logger throw | Isolate lỗi để Effect còn nhận input |

**Các ca A–J độc lập**; không cộng course count hoặc request count giữa các ca. Các mã C101/C102/C202 là dữ liệu minh họa, không đại diện dữ liệu production.

## 24. Checklist trước khi merge

- [ ] `ComponentStore.effect` nhận input từ trigger hoặc Observable ở đúng scope.
- [ ] HTTP inner có error handling **bên trong flattening operator**.
- [ ] Không dùng outer `catchError(() => EMPTY)` cho lỗi request thông thường.
- [ ] Nếu dùng `tapResponse`, đặt trong `api.call(...).pipe(...)`, không ở outer.
- [ ] Nếu adapter có thể throw đồng bộ, dùng `defer` hoặc ranh giới tương đương.
- [ ] Error handler không tự throw; logger/toast có isolation riêng.
- [ ] Status phân biệt idle/loading/ready/error.
- [ ] HTTP 200 `[]` là success rỗng, không phải error.
- [ ] Failure path clear active ID/loading đúng.
- [ ] Request mới clear lỗi cũ đúng UX.
- [ ] Updaters thuần, immutable, không tự gọi HTTP hoặc làm side effect.
- [ ] Request ID guard chặn callbacks cũ, kể cả A → B → A.
- [ ] `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` được chọn theo nghiệp vụ.
- [ ] Không dùng `switchMap` cho mutation khi backend idempotency/rollback chưa rõ.
- [ ] Nút Retry cùng query không bị `distinctUntilChanged` chặn.
- [ ] Automatic retry có giới hạn, delay, phân loại lỗi, deadline.
- [ ] Không dùng `finalize` đặt loading=false vô điều kiện.
- [ ] Component dùng `AsyncPipe`/`selectSignal`, không tạo subscription copy state.
- [ ] Provider scope rõ, không inject nhầm Store instance khác.
- [ ] Destroy Store làm Effect subscriptions cleanup; root Store có lifecycle riêng.
- [ ] HTTP cancellation, stale-result guard và server rollback được phân biệt.
- [ ] Observable input upstream có recovery policy nếu nó có thể error.
- [ ] Test HTTP 503 rồi **input mới có GET mới**, không chỉ test error state.
- [ ] Test retry cùng query, success rỗng, cancellation, A-B-A và sync throw.
- [ ] Test destroy provider scope và input từ Subject khi có use case.
- [ ] Không log raw token, response private hoặc lỗi nhạy cảm.
- [ ] Chưa coi Markdown kỹ thuật hoàn thành là đã chạy code build/QA học thuật.

## 25. Nguồn tham khảo và phạm vi phiên bản

Các ví dụ minh họa API của **NgRx ComponentStore** và Angular/RxJS:

- [NgRx ComponentStore — Tổng quan](https://ngrx.io/guide/component-store)
- [NgRx ComponentStore — Effect](https://ngrx.io/guide/component-store/effect)
- [NgRx ComponentStore — Updater](https://ngrx.io/guide/component-store/updater)
- [NgRx ComponentStore — Select](https://ngrx.io/guide/component-store/read)
- [NgRx Operators — tapResponse](https://ngrx.io/guide/operators/operators)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [Angular — HttpClient Testing](https://angular.dev/guide/http/testing)

Package versions của Angular, NgRx và RxJS thay đổi theo thời gian. Cần đối chiếu API và import path với **dependencies thực tế của dự án** trước khi copy code. Trong các bản NgRx hiện hành, `tapResponse` thường dùng từ `@ngrx/operators`; với dự án cũ, cần kiểm tra phiên bản được pin.

`GET /api/courses`, danh sách khóa học và mã ID trong bài là **dữ liệu giả định để học**, không phải API đã được xác thực. Những snippet `it(...)` rải ở phần kiểm thử là các ca bổ sung vào `describe`/TestBed setup tương ứng, cần ghép imports/helpers khi đưa thành file spec duy nhất.

## Ghi nhớ

- **Lỗi một HTTP request không được kết thúc cả luồng nhận input của `ComponentStore.effect`.**
- **Đặt `tapResponse`/`catchError` bên trong inner `switchMap/concatMap/mergeMap/exhaustMap`** để một inner lỗi rồi kết thúc, outer vẫn tiếp tục nhận input.
- **`catchError(() => EMPTY)` ở outer có thể làm generator complete** và mất input tiếp theo; ở inner, nó chỉ kết thúc request đó.
- **`defer` xử lý cả trường hợp service adapter throw đồng bộ**, đưa lỗi vào inner có catch.
- **Lỗi là state**, không đồng nghĩa mảng dữ liệu rỗng; updater cần đặt error, clear active ID và hỗ trợ retry.
- **`switchMap` chọn GET mới nhất**, nhưng không thay request ID guard hoặc quyền quản lý backend; `concatMap` và `exhaustMap` phù hợp nghiệp vụ khác.
- **Retry cùng query vẫn phải nhận input mới** nếu người dùng yêu cầu; tránh `distinctUntilChanged` đặt sai.
- **`finalize` chạy trên complete/error/unsubscribe**; cleanup của request cũ không được phá request mới.
- **Test quan trọng nhất là 503 → input mới → HTTP mới → ready.** Test chỉ kiểm tra error chưa đủ chứng minh Effect vẫn hoạt động.
- **Subscription lifecycle thuộc Store provider scope**, còn chính sách lỗi và dữ liệu thuộc feature/application.
