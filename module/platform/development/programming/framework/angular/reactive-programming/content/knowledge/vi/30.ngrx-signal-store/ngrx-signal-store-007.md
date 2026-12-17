# Thiết kế loading, error và cancellation trong method bất đồng bộ

Người dùng nhập `angular` vào ô tìm kiếm khóa học. Ứng dụng gửi `GET /api/courses?q=angular`; trước khi server phản hồi, họ đổi từ khóa thành `rxjs`. Request đầu vẫn đang chờ, request sau đã bắt đầu. Trong lúc đó, người dùng có thể bấm **Hủy**, rời trang, đăng xuất hoặc gặp lỗi mạng. Nếu một method bất đồng bộ chỉ có dạng `await api.search(query); patchState(...)` mà không có quy tắc trạng thái và vòng đời rõ ràng, UI dễ hiển thị kết quả cũ, spinner không tắt hoặc dữ liệu của phiên trước xuất hiện trở lại.

Với **NgRx SignalStore**, ta có thể tổ chức trạng thái giao diện bằng Angular Signals và viết method cập nhật state thông qua `withMethods`. Khi phương thức cần phối hợp các luồng HTTP, input liên tục và cancellation, `rxMethod` kết hợp **RxJS** là lựa chọn quan trọng. Tuy nhiên, dùng `rxMethod` **không tự quyết định** cách hủy: chính các operator như `switchMap`, `takeUntil`, chính sách request identity và lifetime của Store quyết định hành vi.

Bài thuộc chương **NgRx SignalStore**, mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ta sẽ xây một **CourseSearchStore** tự chứa, quan sát được các trạng thái `idle/loading/success/empty/error/cancelled`, có nút Retry/Cancel, đồng thời kiểm chứng bằng `HttpTestingController`.

**Phiên bản và ngữ cảnh:** ví dụ dùng API `signalStore`, `withState`, `withComputed`, `withMethods`, `patchState` và `rxMethod` của NgRx Signals theo tài liệu hiện hành (NgRx v22 tại thời điểm biên soạn), cùng `tapResponse` từ `@ngrx/operators`. Khi triển khai, dùng phiên bản NgRx/Angular tương thích của dự án; các cách gọi và giới hạn injection context có thể khác ở phiên bản cũ. Endpoint `/api/courses` chỉ là ví dụ, không cần backend thật để chạy unit test có HTTP testing backend.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Thiết kế **một mô hình trạng thái bất đồng bộ có chuyển đổi rõ ràng**, thay vì nhiều boolean `isLoading`, `hasError`, `isCancelled` có thể mâu thuẫn.
2. Viết SignalStore bằng `withState`, `withComputed` và `withMethods`, tách **state**, **dữ liệu dẫn xuất** và **lệnh có side effect**.
3. Xây `rxMethod` với `switchMap` để request tìm kiếm mới **unsubscribe** request cũ, `tapResponse` để cập nhật success/error và `takeUntil` cho hủy chủ động.
4. Phân biệt **hủy subscription**, **ngừng phát kết quả tới UI**, **abort tác vụ mạng nếu hỗ trợ**, và **hủy tác vụ trên server** — bốn ý không tương đương.
5. Xử lý query rỗng, HTTP 200 trả `[]`, HTTP 401/403/429/503, lỗi mạng, Retry cùng query và kết quả trả muộn.
6. Gắn lifetime của Store với component/route hoặc với root injector; không để subscription sống quá phạm vi sở hữu dữ liệu.
7. Phân biệt `rxMethod(value)`, `rxMethod(signal)`, `rxMethod(observable)`, method `async/await` và Promise có/không hỗ trợ `AbortController`.
8. Chọn concurrency policy giữa `switchMap`, `exhaustMap`, `concatMap` và `mergeMap` theo tính chất nghiệp vụ.
9. Kiểm thử transitions và số HTTP request/hủy request bằng `TestBed` + `HttpTestingController`, không chỉ quan sát spinner thủ công.

## 2. Vì sao ba boolean thường không đủ?

Một thiết kế ban đầu dễ xuất hiện:

```ts
interface FragileState {
  readonly isLoading: boolean;
  readonly hasError: boolean;
  readonly isCancelled: boolean;
  readonly courses: ReadonlyArray<Course>;
}
```

State này cho phép nhiều tổ hợp không rõ nghĩa:

```text
isLoading=true,  hasError=true,  isCancelled=true
isLoading=false, hasError=false, isCancelled=false, courses=[]
```

Trường hợp đầu vừa “đang tải”, vừa “lỗi”, vừa “đã hủy”; nếu không có quy tắc ưu tiên rất dễ render ba thông báo cùng lúc. Trường hợp thứ hai không cho biết **chưa từng tìm kiếm** hay **đã tìm kiếm thành công nhưng không có kết quả**.

### 2.1. Một biến pha làm nguồn sự thật

Ta định nghĩa:

```ts
export type SearchPhase =
  | 'idle'
  | 'loading'
  | 'success'
  | 'empty'
  | 'error'
  | 'cancelled';
```

Ý nghĩa:

| Pha | Điều kiện để bước vào | UI phù hợp | Có thể retry? |
| --- | --- | --- | --- |
| `idle` | Chưa có query hợp lệ hoặc đã reset | “Nhập từ khóa để tìm” | Có thể bắt đầu tìm |
| `loading` | Request hợp lệ đang chạy | Spinner và nút Hủy | Có thể hủy; hoặc nhập query mới |
| `success` | Request đã phản hồi mảng có phần tử | Hiển thị danh sách | Có thể refresh cùng query |
| `empty` | HTTP thành công nhưng trả `[]` | “Không có kết quả” | Có thể đổi query/refresh |
| `error` | HTTP thất bại hoặc payload không hợp lệ | Thông báo lỗi và nút Thử lại | Có |
| `cancelled` | Người dùng chủ động hủy tác vụ đang chạy | “Đã hủy” (không gọi là lỗi) | Có |

**Không nhầm trạng thái:** `empty` là một **kết quả thành công rỗng**, không phải `error`; `cancelled` là thao tác chủ động, không nhất thiết là lỗi mạng; `loading` chỉ biểu thị một tác vụ đang do store sở hữu.

### 2.2. Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
  [*] --> idle
  idle --> loading: search(query hợp lệ)
  loading --> success: HTTP 200, dữ liệu có phần tử
  loading --> empty: HTTP 200, dữ liệu rỗng
  loading --> error: HTTP/validation lỗi
  loading --> cancelled: Cancel
  loading --> loading: query mới, request cũ bị hủy
  success --> loading: refresh / query mới
  empty --> loading: refresh / query mới
  error --> loading: retry / query mới
  cancelled --> loading: retry / query mới
  success --> idle: clear / logout
  empty --> idle: clear / logout
  error --> idle: clear / logout
  cancelled --> idle: clear / logout
```

Chuyển `loading → loading` không có nghĩa hai request đang chạy song song. Với `switchMap`, request trước được unsubscribe trước khi request mới bắt đầu. Trong UI, chỉ cần trạng thái cuối cùng `loading` của query hiện hành; không phải hiển thị “đã hủy” của query cũ mỗi lần người dùng gõ ký tự mới.

### 2.3. Những bất biến cần giữ

1. **Một pha chính:** trạng thái luôn thuộc union đã định nghĩa, không có hai giá trị “loading” và “error” xung đột.
2. **Query và dữ liệu cùng identity:** khi query đổi, không thể hiển thị results của query A dưới nhãn query B như thể đã tải xong.
3. **Error thuộc request hiện hành:** error cũ phải được xóa khi request mới bắt đầu.
4. **Hủy chủ động không phải HTTP error:** sau Cancel, state có pha `cancelled` và không bị callback cũ ghi đè.
5. **Request hoàn thành mới commit dữ liệu:** response cũ hoặc response của phiên khác không được thay state hiện tại.
6. **Loading phải có lối thoát:** success, empty, error, cancel hoặc teardown; không dùng Observable không bao giờ phát mà không có policy timeout.
7. **State của user trước không vượt qua session boundary:** Clear/logout dọn data và request cũ, không chỉ ẩn template.

## 3. Những lỗi phổ biến khi viết method bất đồng bộ

### 3.1. Subscribe lồng nhau và mất quyền hủy

```ts
// MINH HỌA SAI, không đặt trong SignalStore thật:
function searchBad(query: string): void {
  patchState(store, { phase: 'loading' });
  api.search(query).subscribe(courses => {
    patchState(store, { courses, phase: 'success' });
  });
}
```

Nếu `searchBad('angular')` rồi `searchBad('rxjs')`, hai subscription tồn tại độc lập. GET `angular` có thể hoàn thành sau GET `rxjs` và **ghi đè dữ liệu mới**. Khi component bị destroy, nếu không lưu và hủy Subscription, HTTP có thể tiếp tục. Nếu HTTP error, callback chỉ có `next` không đưa state về `error` nên spinner có thể đứng mãi.

### 3.2. Chỉ dùng `finally` để tắt spinner chưa đủ

```ts
// MINH HỌA SAI khi hai lời gọi cùng chạy:
async function loadBad(query: string): Promise<void> {
  patchState(store, { phase: 'loading' });
  try {
    const courses = await apiAsPromise.search(query);
    patchState(store, { courses, phase: 'success' });
  } finally {
    patchState(store, { phase: 'idle' });
  }
}
```

Nếu request A hoàn tất trong lúc request B vẫn pending, `finally` của A có thể đặt `idle` và che spinner của B. Hơn nữa, Promise bình thường không bị hủy chỉ vì caller bỏ `await`. Muốn dùng `async/await` an toàn phải có **abort capability và/hoặc token nhận diện request mới nhất**, và quy tắc finalization chỉ cập nhật state khi request còn là chủ sở hữu hiện tại.

### 3.3. Đặt `tap(loading=true)` trước `switchMap` có thể tạo trạng thái chuyển tiếp sai

```ts
// CẦN CẨN TRỌNG khi inner có finalize:
source$.pipe(
  tap(() => patchState(store, { phase: 'loading' })),
  switchMap(query =>
    api.search(query).pipe(
      finalize(() => patchState(store, { phase: 'idle' }))
    )
  )
);
```

Khi query B đến, `tap` đánh dấu loading cho B **trước khi** `switchMap` unsubscribe A. `finalize` của A chạy sau đó có thể chuyển `phase='idle'` trong khi B đã được chọn. Bài sẽ đặt logic **bắt đầu request** bên trong project của `switchMap` (sau khi inner cũ được dọn) và chỉ commit trạng thái terminal cho request còn hợp lệ.

## 4. Chuẩn bị dự án và API giả định

NgRx SignalStore nằm trong `@ngrx/signals`; `rxMethod` thuộc entrypoint `@ngrx/signals/rxjs-interop`. `tapResponse` được import từ `@ngrx/operators`, không phải từ `rxjs/operators`.

### 4.1. Packages và providers

Trong dự án Angular tương thích:

```sh
npm install @ngrx/signals @ngrx/operators
```

Các package `@ngrx/*` nên được chọn theo cùng release line tương thích với Angular/TypeScript. `@angular/common/http` và `rxjs` là các phần của dự án Angular tương ứng. Không chạy lệnh này khi tạo tài liệu; đây là ví dụ để người học chuẩn bị môi trường.

Đăng ký HTTP client ở root:

```ts
// app.config.ts
import type { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';

export const appConfig: ApplicationConfig = {
  providers: [provideHttpClient()]
};
```

### 4.2. Model và API service

Tệp `course.model.ts`:

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly category: string;
}
```

Tệp `courses.api.ts`:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Course } from './course.model';

@Injectable({ providedIn: 'root' })
export class CoursesApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<ReadonlyArray<Course>> {
    return this.http.get<Course[]>('/api/courses', {
      params: { q: query }
    });
  }
}
```

**Hợp đồng giả định:** GET trả một mảng `Course[]` qua một response, sau đó Observable hoàn tất; hoặc trả `HttpErrorResponse` nếu request thất bại. Trong production, type parameter `get<Course[]>` chỉ giúp TypeScript, **không xác thực schema runtime**. Khi backend không đáng tin cậy về định dạng, kiểm tra dữ liệu trong service/adapter trước khi đưa vào Store.

### 4.3. Map lỗi thành thông báo an toàn

Tệp `course-error.ts`:

```ts
import { HttpErrorResponse } from '@angular/common/http';

export function searchErrorMessage(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) {
    return 'Dữ liệu không hợp lệ hoặc đã xảy ra lỗi không xác định.';
  }

  switch (error.status) {
    case 0:
      return 'Không kết nối được máy chủ. Hãy kiểm tra mạng.';
    case 401:
      return 'Phiên đăng nhập cần được xác minh lại.';
    case 403:
      return 'Bạn không có quyền xem dữ liệu này.';
    case 429:
      return 'Quá nhiều yêu cầu. Vui lòng thử lại sau.';
    default:
      return error.status >= 500
        ? 'Máy chủ đang gặp sự cố. Hãy thử lại.'
        : 'Không thể tải khóa học. Hãy thử lại.';
  }
}
```

Không hiển thị nguyên `error.message` hoặc `error.error` từ backend nếu nó có token, email, stack trace, SQL hay dữ liệu riêng tư. Với `401`, auth/session coordinator có thể phải yêu cầu đăng nhập; việc chuyển trang là **trách nhiệm riêng**, không tự thực hiện trong selector/computed.

## 5. Thiết kế state typed trước khi viết `rxMethod`

Tệp `course-search.state.ts`:

```ts
import type { Course } from './course.model';

export type SearchPhase =
  | 'idle'
  | 'loading'
  | 'success'
  | 'empty'
  | 'error'
  | 'cancelled';

export interface CourseSearchState {
  readonly query: string;
  readonly items: ReadonlyArray<Course>;
  readonly phase: SearchPhase;
  readonly error: string | null;
}

export const initialCourseSearchState: CourseSearchState = {
  query: '',
  items: [],
  phase: 'idle',
  error: null
};
```

Trong ví dụ này, khi bắt đầu tìm kiếm mới ta **xóa `items` cũ**. Đây là policy *replace results*, tránh hiện dữ liệu của query A dưới nhãn B. Nếu UX muốn *stale-while-revalidate*, cần thêm `lastCompletedQuery` và nhánh `refreshing` để dữ liệu cũ được ghi nhãn; không chỉ để nguyên `items` rồi vẫn gọi đó là kết quả mới nhất.

### 5.1. Không lưu boolean dẫn xuất nếu đã có pha

Nếu đã có `phase`, đừng tạo thêm ba writable properties `isLoading`, `isEmpty` và `canRetry` rồi cập nhật thủ công trong mỗi method. Dẫn xuất bằng `computed`:

```ts
import { computed } from '@angular/core';

// Trong factory withComputed(({ phase, items }) => ({ ... })):
const isLoading = computed(() => phase() === 'loading');
const resultCount = computed(() => items().length);
const canRetry = computed(() =>
  phase() === 'error' || phase() === 'cancelled'
);
```

Các Signals này phản ứng với state chính. Việc sửa `phase` luôn kéo theo trạng thái spinner/nút Retry nhất quán; không cần code riêng “tắt spinner” ở mọi nhánh.

### 5.2. Discriminated union cho layer view nếu cần chặt hơn

`CourseSearchState` vẫn chứa các field có thể vắng/lỗi, nên consumer có thể đọc `items` khi `phase='loading'`. Với ứng dụng lớn, một selector/computed view model có thể chuyển chúng thành union:

```ts
import type { Course } from './course.model';

export type CourseSearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | {
      kind: 'ready';
      query: string;
      items: ReadonlyArray<Course>;
    }
  | { kind: 'empty'; query: string }
  | { kind: 'error'; query: string; message: string }
  | { kind: 'cancelled'; query: string };
```

Nếu trả `ready`, TypeScript bảo đảm có `items`; nếu trả `error`, UI có thông báo. Mục 6–7 dùng state + derived Signals để đơn giản hóa ví dụ; mục 12 sẽ hướng dẫn bổ sung view model union khi phức tạp hơn.

## 6. SignalStore hoàn chỉnh: loading, error, explicit Cancel và latest-wins

Đây là **mẫu chính của bài**. Tập trung vào GET tìm kiếm: query mới **hủy request cũ**, Cancel dừng request đang chờ, HTTP error không làm hỏng các lần gọi tiếp theo, và Store bị hủy sẽ dọn `rxMethod` theo injection context.

Tệp `course-search.store.ts`:

```ts
import { computed, inject } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import {
  EMPTY, Subject, map, pipe, switchMap, takeUntil
} from 'rxjs';

import { CoursesApi } from './courses.api';
import { searchErrorMessage } from './course-error';
import {
  initialCourseSearchState
} from './course-search.state';
import type {
  CourseSearchState
} from './course-search.state';

export const CourseSearchStore = signalStore(
  withState<CourseSearchState>(initialCourseSearchState),

  withComputed(({ phase, items }) => ({
    isLoading: computed(() => phase() === 'loading'),
    resultCount: computed(() => items().length),
    canCancel: computed(() => phase() === 'loading'),
    canRetry: computed(
      () => phase() === 'error' || phase() === 'cancelled'
    )
  })),

  withMethods((store, api = inject(CoursesApi)) => {
    const cancel$ = new Subject<void>();
    let requestGeneration = 0;

    return {
      search: rxMethod<string>(
        pipe(
          map(input => input.trim()),

          switchMap(query => {
            // switchMap đã unsubscribe inner request trước
            // trước khi bắt đầu projection cho query mới.
            const mine = ++requestGeneration;

            if (query.length === 0) {
              patchState(store, {
                query: '',
                items: [],
                phase: 'idle',
                error: null
              });
              return EMPTY;
            }

            patchState(store, {
              query,
              items: [],             // policy: không hiện data query cũ
              phase: 'loading',
              error: null
            });

            return api.search(query).pipe(
              takeUntil(cancel$),
              tapResponse({
                next: (courses) => {
                  if (mine !== requestGeneration) return;

                  patchState(store, {
                    items: [...courses],
                    phase: courses.length > 0 ? 'success' : 'empty',
                    error: null
                  });
                },
                error: (error: unknown) => {
                  if (mine !== requestGeneration) return;

                  patchState(store, {
                    items: [],
                    phase: 'error',
                    error: searchErrorMessage(error)
                  });
                }
              })
            );
          })
        )
      ),

      cancel(): void {
        if (store.phase() !== 'loading') return;

        // Vô hiệu hóa mọi callback cũ trước khi unsubscribe.
        ++requestGeneration;
        patchState(store, {
          phase: 'cancelled',
          error: null
        });

        // takeUntil hủy inner HTTP; rxMethod vẫn nhận lệnh sau đó.
        cancel$.next();
      },

      clear(): void {
        ++requestGeneration;
        patchState(store, { ...initialCourseSearchState });
        cancel$.next();
      }
    };
  })
);
```

### 6.1. Vì sao `switchMap` bao quanh HTTP, không phải bao quanh `tapResponse`?

Luồng method:

```text
search('angular')
   -> query='angular', phase=loading
   -> GET /api/courses?q=angular [A pending]

search('rxjs')
   -> switchMap unsubscribe GET [A]
   -> query='rxjs', phase=loading, items=[]
   -> GET /api/courses?q=rxjs [B pending]

GET B thành công [{id:'R-1', ...}]
   -> phase=success, items=[R-1], error=null

Callback response A:
   -> không phát vào subscription đã bị hủy
   -> requestGeneration là lớp guard bổ sung
```

`switchMap` giữ **một inner subscription active** đối với stream input search. Khi một query mới tới, nó unsubscribe inner cũ **trước** khi subscribe inner mới; với Angular `HttpClient`, unsubscribe có thể abort request phía client. Nó không cam kết server chưa nhận GET, nhưng kết quả cũ không còn được phân phối vào observer đã bị hủy.

### 6.2. Vì sao bắt đầu loading bên trong projection?

Ngược với pattern `tap(loading=true)` đặt **trước `switchMap`**, callback projection của `switchMap` chạy sau khi inner cũ bị dọn. Vì vậy trạng thái `loading` của B được đặt **sau** cleanup của A. Nếu sau này inner có `finalize`, việc dọn A sẽ không đặt `idle` đè lên loading của B.

Mẫu chính **không** đặt `finalize(() => patchState(store,{phase:'idle'}))` trên mỗi request, vì finalize chạy **cả khi hoàn tất, error và unsubscribe**. Dùng finalize để dọn tài nguyên là hợp lý; dùng nó để quyết định trạng thái nghiệp vụ phải kèm kiểm token và pha hiện tại.

### 6.3. Vì sao cần cả `cancel$` và `requestGeneration`?

`cancel$` thực hiện **hủy subscription đang chờ** qua `takeUntil(cancel$)`. `requestGeneration` là một **epoch/token** giúp callback chỉ cập nhật state nếu nó còn thuộc request hiện hành. Khi Cancel:

1. `requestGeneration` tăng, làm callback cũ không còn quyền commit.
2. `phase` chuyển `cancelled`, không thành `error`.
3. `cancel$.next()` thông báo cho inner HTTP ngừng.
4. Stream của `rxMethod` **không bị destroy**; người dùng có thể `search('rxjs')` sau Cancel.

Nếu muốn Cancel chỉ có tác dụng với request hiện hành, kiểm `store.phase()==='loading'` như ví dụ. Gọi Cancel khi đã `success` hoặc `error` không sửa state nữa.

### 6.4. Vì sao phải bắt HTTP error **bên trong inner**?

`tapResponse` nhận `next` và `error` trong inner Observable, cập nhật state thay vì để lỗi làm hỏng outer `rxMethod`. API `tapResponse` của NgRx hỗ trợ signature object với `next`/`error` và tùy chọn `finalize`; trong các phiên bản hiện hành không nên dùng signature callback positional đã cũ.

Đặt `catchError(() => EMPTY)` sai chỗ ở ngoài `switchMap` có thể hoàn tất toàn nguồn method sau một lỗi, khiến các lần search tiếp theo không còn chạy. `tapResponse` xử lý lỗi cho **một HTTP** rồi cho nguồn input dài hạn tiếp tục.

### 6.5. Query rỗng và kết quả rỗng là hai tình huống khác nhau

`search('   ')`:

```text
input.trim() === ''
-> switchMap hủy GET trước nếu có
-> phase=idle, items=[], error=null
-> KHÔNG gửi HTTP
```

`search('angular')` trả HTTP 200 `[]`:

```text
query='angular'
-> phase=loading
-> HTTP response là một mảng rỗng hợp lệ
-> phase=empty, items=[]
```

**Không hiển thị “Không có khóa học” trước khi request kết thúc.** `items.length===0` đúng ở cả `idle`, `loading`, `empty` và `error`, nên template phải đọc `phase` thay vì chỉ đọc độ dài mảng.

### 6.6. Nguyên tắc một owner cho HTTP

Một instance `CourseSearchStore` sở hữu method `search` và cancellation của nó. Nếu component **vừa gọi `store.search(query)`** vừa gọi trực tiếp `api.search(query).subscribe(...)` cho cùng input, bạn đã tạo **hai HTTP subscriptions** và hai nguồn state. Hãy dùng một owner I/O; các component con đọc Signals và phát method commands, không tự subscribe lại HTTP cold Observable.

## 7. Component thực hành: input thay đổi, nút Cancel, Retry và Clear

SignalStore **không tự được đăng ký vào injector** nếu bạn không khai báo provider. Đối với state của một trang tìm kiếm, cung cấp Store **tại component** thường hợp lý: khi trang bị destroy, method và subscriptions gắn với injector của instance đó được dọn.

Tệp `course-search.component.ts`:

```ts
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  debounceTime, distinctUntilChanged, startWith
} from 'rxjs';
import { CourseSearchStore } from './course-search.store';

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  providers: [CourseSearchStore],
  template: `
    <main>
      <h1>Tìm khóa học</h1>

      <label for="course-query">Từ khóa</label>
      <input
        id="course-query"
        type="search"
        [formControl]="queryControl"
      />

      <button
        type="button"
        (click)="retry()"
        [disabled]="store.isLoading() || !queryControl.value.trim()"
      >
        Tìm lại cùng từ khóa
      </button>

      <button
        type="button"
        (click)="store.cancel()"
        [disabled]="!store.canCancel()"
      >
        Hủy request
      </button>

      <button type="button" (click)="clear()">Xóa tìm kiếm</button>

      @switch (store.phase()) {
        @case ('idle') {
          <p>Nhập từ khóa để bắt đầu.</p>
        }
        @case ('loading') {
          <p role="status">
            Đang tìm "{{ store.query() }}"...
          </p>
        }
        @case ('success') {
          <p>Đã tìm thấy {{ store.resultCount() }} khóa học.</p>
          <ul>
            @for (course of store.items(); track course.id) {
              <li>
                {{ course.title }} — {{ course.category }}
              </li>
            }
          </ul>
        }
        @case ('empty') {
          <p>Không có khóa học phù hợp "{{ store.query() }}".</p>
        }
        @case ('error') {
          <p role="alert">{{ store.error() }}</p>
          <button type="button" (click)="retry()">
            Thử lại
          </button>
        }
        @case ('cancelled') {
          <p>Đã hủy tìm kiếm "{{ store.query() }}".</p>
          <button type="button" (click)="retry()">
            Tiếp tục tìm
          </button>
        }
      }
    </main>
  `
})
export class CourseSearchComponent {
  readonly store = inject(CourseSearchStore);
  readonly queryControl = new FormControl('', {
    nonNullable: true
  });

  constructor() {
    // Constructor thuộc injection context của component.
    // Một binding Observable đủ để chuyển input thành method calls.
    this.store.search(
      this.queryControl.valueChanges.pipe(
        startWith(this.queryControl.value),
        debounceTime(300),
        distinctUntilChanged()
      )
    );
  }

  retry(): void {
    const query = this.queryControl.value.trim();
    if (!query) return;

    // Static input: method vẫn chạy dù query không đổi.
    this.store.search(query);
  }

  clear(): void {
    this.queryControl.setValue('');
    this.store.clear();
  }
}
```

### 7.1. Nút Retry cùng query không phải thay đổi Signal

`distinctUntilChanged()` ở luồng `valueChanges` chỉ bỏ emission khi **người dùng chưa đổi giá trị**. Nhưng người dùng bấm **Thử lại** sau HTTP 503 cần khởi động GET mới **ngay cả khi query vẫn là `angular`**. Vì thế `retry()` gọi `store.search(query)` trực tiếp và mẫu chính **không** đặt `distinctUntilChanged` trên toàn input stream bên trong Store.

Nếu bạn đặt `distinctUntilChanged` trong chính `rxMethod`, lời gọi `search('angular')` sau một lần `search('angular')` có thể bị lọc, làm nút Retry tưởng có tác dụng nhưng không gửi GET. Khi cần hai nguồn khác nhau — gõ query và refresh command — hãy đặt deduplication ở nguồn thích hợp hoặc truyền một command có `refreshToken`.

### 7.2. Vì sao `debounceTime(300)` nằm ở FormControl binding?

Tìm kiếm theo typing thường cần chờ người dùng ngừng gõ một khoảng ngắn để tránh HTTP dồn dập. Nhưng nút **Retry** không cần bị delay 300 ms. Đặt debounce trong nguồn `FormControl.valueChanges` giúp:

- Gõ `a → an → ang` nhanh chỉ tạo request cho giá trị sau khoảng chờ.
- Retry cùng từ khóa tạo request ngay.
- Khi input đổi sang query khác, `rxMethod` áp `switchMap` và hủy GET đang chạy tại thời điểm query mới **thực sự tới method**.

Lưu ý: nếu GET A đang pending và người dùng vừa gõ B, trong **300 ms debounce** A có thể vẫn hoàn tất trước khi B được phát. Nếu yêu cầu nghiệp vụ là **ẩn/hủy A ngay khi người dùng gõ phím đầu tiên**, thiết kế thêm một intent stream dùng để invalidate/hủy ngay khi input thay, đồng thời vẫn debounce việc gửi GET B. Đừng nhầm “query input đã thay” với “method đã nhận query mới”.

### 7.3. Clear và debounce đang pending

`clear()` gọi `queryControl.setValue('')`, làm luồng FormControl nhận query rỗng mới, đồng thời gọi `store.clear()` **ngay lập tức** để reset kết quả và hủy GET đang pending. Query rỗng sau debounce sẽ lại đưa Store về `idle`, nhưng không gửi HTTP.

Nếu bạn chỉ gọi `store.clear()` mà vẫn giữ input hiển thị `angular`, giao diện dễ gây hiểu nhầm rằng từ khóa còn đó nhưng kết quả đã bị xóa. Nếu bạn chỉ xóa FormControl mà không clear Store, HTTP cũ có thể tiếp tục trong khoảng debounce và cập nhật kết quả sai lúc UI trống.

### 7.4. Không gọi `rxMethod` trong Angular template

Sai:

```html
<!-- Anti-pattern: template expression tạo side effect liên tục -->
<p>{{ store.search(queryControl.value) }}</p>
```

Template sẽ không nhận giá trị dữ liệu hữu ích từ `search`: method này **không trả Promise kết quả HTTP**. Nó là một lệnh reactive. Angular có thể đánh giá expression nhiều lần; gọi method trong binding khiến HTTP được kích hoạt ngoài ý định. Template nên gọi `store.search(value)` **trong event handler** hoặc để component tạo **một binding Observable/Signal** duy nhất.

## 8. `rxMethod` nhận giá trị, Signal, Observable và lifecycle ra sao?

`rxMethod` là một function tạo **reactive method** có pipeline RxJS. Khi gọi nó, tùy loại input sẽ có cơ chế khác nhau.

### 8.1. Static input: một invocation rõ nghĩa

```ts
// Trong handler hoặc một method khác:
store.search('angular');
store.search('rxjs');
```

Hai lời gọi tạo hai emission vào nguồn input chung của `rxMethod`. Với `switchMap`, lần hai hủy inner GET từ lần một. **Đừng `await store.search('angular')` như thể nó trả `Course[]`**: static invocation không phải Promise HTTP response.

### 8.2. Signal input: một binding phản ứng

```ts
import { Component, inject, signal } from '@angular/core';
import { CourseSearchStore } from './course-search.store';

@Component({
  selector: 'app-signal-search',
  standalone: true,
  providers: [CourseSearchStore],
  template: `
    <button type="button" (click)="query.set('angular')">
      Angular
    </button>
    <button type="button" (click)="query.set('rxjs')">
      RxJS
    </button>
    <p>Trạng thái: {{ store.phase() }}</p>
  `
})
export class SignalSearchComponent {
  readonly store = inject(CourseSearchStore);
  readonly query = signal('angular');

  constructor() {
    // Được gọi một lần trong injection context.
    this.store.search(this.query);
  }
}
```

NgRx `rxMethod` theo dõi Signal bằng Angular effect. Khi Signal thay và quá trình reactive stabilization chạy, method nhận giá trị mới. Việc gọi `query.set('angular')` lại với cùng giá trị thường không tạo signal change mặc định; nếu muốn **refresh cùng ID**, gọi `store.search(store.query())` từ handler riêng. Angular Signals không phải log bảo đảm phát mọi lần click cùng giá trị.

### 8.3. Observable input: chuyển tiếp emissions

```ts
// Trong constructor component có injection context:
const binding = store.search(
  route.queryParamMap.pipe(
    map(params => params.get('q') ?? ''),
    distinctUntilChanged()
  )
);
```

Lúc này method subscribe Observable đầu vào. Khi route query param đổi, nó chạy lại. Nếu component/route còn được reuse, binding tiếp tục hoạt động. **Không đăng ký cùng một nguồn hai lần** trong constructor và `ngOnInit`, vì có thể tạo hai emission và HTTP trùng nhau.

### 8.4. Hủy binding input khác với hủy HTTP đang chạy

Ở các bản NgRx hiện hành, lời gọi `rxMethod(observable)` hoặc `rxMethod(signal)` có thể trả một reference với `destroy()` để ngừng binding input tương ứng:

```ts
// Trong injection context:
const binding = store.search(query$);

// Khi có yêu cầu ngừng theo dõi nguồn query$:
binding.destroy();
```

**Điểm dễ nhầm:** ngừng subscription của **nguồn input query$** không đồng nghĩa yêu cầu HTTP inner đã phát trước đó chắc chắn bị hủy ngay. Với một `rxMethod` có source stream chung, inner HTTP được quản lý bởi pipeline `switchMap`/`takeUntil` của method. Nếu muốn Cancel request hiện tại, gọi `store.cancel()` của thiết kế chính; nếu chỉ muốn ngừng theo dõi FormControl/Router nhưng để request cuối hoàn thành, `binding.destroy()` có thể phù hợp.

API `rxMethod` cũng có thao tác destroy trên **chính method** (tùy phiên bản). Thao tác đó dọn toàn bộ pipeline, **không dùng như nút Cancel cho một request nếu vẫn cần method hoạt động về sau**. Kiểm API và quy tắc injection context của release dự án.

### 8.5. Injection context là ranh giới quan trọng

Định nghĩa `rxMethod` trong `withMethods` thuộc injection context của SignalStore. Gắn một Observable/Signal input từ component nên thực hiện trong constructor/field initializer có injection context hoặc truyền injector rõ ràng theo API phiên bản. Ở những phiên bản NgRx gần đây, gọi reactive method với Observable/Signal **ngoài injection context** đã bị cảnh báo/deprecate và có thể thành lỗi trong tương lai.

Static invocation `store.search('angular')` từ handler là trường hợp khác: không tự tạo binding reactive cần injector riêng. Không sửa warning bằng cách tạo một Subscription thủ công vĩnh viễn trong root service nếu bản chất nguồn chỉ cần binding thuộc lifecycle component.

## 9. Bốn tầng cancellation: UI, RxJS, network và server

Từ “Cancel” dễ gây hiểu lầm. Hãy phân biệt:

| Tầng | Hành động | Có thể kiểm thử | Không đảm bảo |
| --- | --- | --- | --- |
| **UI state** | `phase='cancelled'` | Assert Signal/state | HTTP đã bị hủy |
| **RxJS subscription** | `takeUntil`/`switchMap` unsubscribe inner | Subscription teardown, `HttpTestingController.cancelled` | Backend đã dừng |
| **Network client** | Abort fetch/XHR khi HTTP backend hỗ trợ | Browser Network, testing backend | Request chưa bao giờ đến server |
| **Backend operation** | Server hủy/từ chối/rollback transaction | Server/API contract và logs có phân quyền | Client unsubscribe tự thực hiện rollback |

Ví dụ người dùng bấm Hủy sau khi POST tạo đơn đã gửi. Client có thể dừng chờ response, nhưng server đã tạo đơn. Không dùng `switchMap` chỉ vì nó hủy inner Observable mà coi như thao tác ghi chưa diễn ra; cần idempotency, operation ID, nghiệp vụ bù trừ/rollback ở server khi được hỗ trợ.

### 9.1. Hủy do input mới

`switchMap` tự unsubscribe GET A khi query B đến. Với flow tìm kiếm, UI đi thẳng `loading(B)`; **không** phát `cancelled(A)` như một trạng thái cuối của cả trang. User muốn xem kết quả mới, không phải thông báo đã hủy query cũ.

### 9.2. Hủy do nút Cancel

`store.cancel()`:

```text
phase=loading, query='angular', HTTP A pending
Cancel click
  -> requestGeneration tăng
  -> phase=cancelled, items=[]
  -> cancel$.next()
  -> takeUntil unsubscribe HTTP A
  -> không có success/error của A đến UI
```

Người dùng có thể thử lại `store.search('angular')` mà không cần tạo Store instance mới. Subject `cancel$` chỉ phát sự kiện, không lưu “đang cancel mãi mãi”; một request mới sau đó vẫn có thể subscribe bình thường.

### 9.3. Hủy do reset/logout

`store.clear()`:

```text
phase=loading / success / error / cancelled
  -> tăng generation
  -> state về initial: query='', items=[], phase=idle, error=null
  -> cancel$.next() hủy HTTP pending
```

Nếu dữ liệu thuộc một phiên user/tenant, session coordinator phải gọi clear hoặc destroy đúng Store owner khi logout/chuyển phiên. Với Store được provide trong root, việc người dùng chuyển route **không** làm root injector tự destroy; cần xử lý reset và cancellation theo auth/route identity.

### 9.4. Hủy do component destroy

Ở `CourseSearchComponent`, `providers:[CourseSearchStore]` tạo một Store instance thuộc phạm vi component. Khi component bị destroy, NgRx `rxMethod` được gắn vào injector/destroy lifecycle và unsubscribes input subscriptions lẫn HTTP inner do method sở hữu. Không cần thêm một `destroy$` Subject chỉ để lặp lại cleanup tự động này.

Nếu có thêm một `http.get(...).subscribe(...)` **ngoài `rxMethod`** trong cùng component, subscription ấy phải được quản lý riêng (`takeUntilDestroyed`, `AsyncPipe`, `toSignal` hoặc explicit teardown). Tự động cleanup của `rxMethod` **không** gom mọi subscription nằm ngoài nó.

### 9.5. Hủy vì timeout hay lỗi không phải Cancel của người dùng

HTTP có thể timeout ở gateway, mất kết nối hoặc nhận HTTP 503. Đây là `error`, không nên tự hiển thị “Đã hủy”. Nếu muốn policy “sau 10 giây không có kết quả”:

```ts
// Ví dụ đặt trong inner HTTP trước tapResponse:
api.search(query).pipe(
  timeout({ first: 10_000 }),
  takeUntil(cancel$),
  tapResponse({
    next: courses => { /* commit result */ },
    error: error => { /* map TimeoutError -> error state */ }
  })
);
```

`TimeoutError` là một lỗi nghiệp vụ/tài nguyên khi vượt thời gian chờ, không tự động là thao tác người dùng Cancel. Nếu sản phẩm muốn phân biệt timeout, thêm phase `'timeout'` hoặc error code cụ thể.

## 10. Chọn đúng operator concurrency cho từng method

Không phải mọi method bất đồng bộ đều nên dùng `switchMap`. Operator quyết định những command liên tiếp sẽ **hủy**, **bỏ qua**, **xếp hàng** hay **chạy song song**.

| Operator | Khi command B đến lúc A pending | Trường hợp thường phù hợp | Nguy cơ nếu dùng sai |
| --- | --- | --- | --- |
| `switchMap` | Unsubscribe A, chuyển sang B | Tìm kiếm, đọc chi tiết theo route, bộ lọc mới nhất | Hủy subscription chờ POST nhưng server có thể đã ghi |
| `exhaustMap` | B bị bỏ qua cho đến khi A xong | Nút Submit chống double-click, login đang xử lý | Người dùng muốn query mới nhưng B bị bỏ mất |
| `concatMap` | B được xếp sau A | Các lệnh tuần tự phải giữ thứ tự, đồng bộ hàng đợi | Queue phình lớn, UI kết quả B chậm vì A |
| `mergeMap` | A và B cùng chạy | Tác vụ độc lập theo nhiều ID, upload nhiều file | Response về đảo thứ tự; một loading boolean là không đủ |

### 10.1. Search / route detail: `switchMap`

```ts
loadByQuery: rxMethod<string>(
  pipe(
    switchMap(query =>
      api.search(query).pipe(
        tapResponse({
          next: courses => { /* commit query tương ứng */ },
          error: error => { /* error state */ }
        })
      )
    )
  )
);
```

Đây là ý tưởng lõi của Store mẫu, nhưng **bản hoàn chỉnh ở mục 6** còn có `patchState` trước HTTP, `cancel$`, token và xử lý query rỗng. Khi hiển thị kết quả của query mới, không giữ dữ liệu cũ không gắn nhãn.

### 10.2. Submit một lần: `exhaustMap`

```ts
submit: rxMethod<SaveDraft>(
  pipe(
    exhaustMap(draft =>
      api.save(draft).pipe(
        tapResponse({
          next: result => { /* state success */ },
          error: error => { /* state error */ }
        })
      )
    )
  )
);
```

Trong ví dụ rút gọn này, `SaveDraft` và `api.save` là service/DTO nghiệp vụ riêng. Với form submit, `exhaustMap` giúp bỏ click tiếp theo khi request đầu còn pending. Nhưng nếu draft B mới quan trọng hơn draft A, `exhaustMap` không phù hợp vì sẽ bỏ B; phải chọn chính sách khác.

**Quan trọng:** `exhaustMap` không cung cấp cơ chế **idempotency trên backend**. Nếu người dùng reload/đổi tab giữa POST, server vẫn có thể nhận lại nhiều lần ở các phiên khác. Mutation cần idempotency key/operation ID khi nghiệp vụ yêu cầu.

### 10.3. Bắt buộc theo thứ tự: `concatMap`

```ts
syncActions: rxMethod<SyncCommand>(
  pipe(
    concatMap(command =>
      api.sync(command).pipe(
        tapResponse({
          next: () => { /* đã đồng bộ command này */ },
          error: error => { /* đánh dấu command lỗi */ }
        })
      )
    )
  )
);
```

`concatMap` hữu ích khi thứ tự A → B là một phần của hợp đồng. Nếu cần hủy toàn bộ queue khi logout, chỉ thêm `takeUntil(cancel$)` **vào từng inner** không nhất thiết loại các command đã được queue trong `concatMap`. Cần có một **epoch/session gate**, dừng/đổi nguồn queue hoặc tổ chức lại command stream để các command cũ không được chạy sau reset.

### 10.4. Nhiều request độc lập: `mergeMap`

```ts
loadCourseById: rxMethod<string>(
  pipe(
    mergeMap(id =>
      api.getById(id).pipe(
        tapResponse({
          next: course => { /* upsert đúng ID */ },
          error: error => { /* error đúng ID */ }
        })
      )
    )
  )
);
```

Nếu mỗi ID có request riêng, state nên có `pendingById` và `errorsById` hoặc entity/request registry, không dùng một `phase` toàn cục dễ bị A hoàn thành trước rồi tắt loading của B. Khi cần giới hạn concurrency, `mergeMap(project, concurrency)` có thể giới hạn số inner subscription đồng thời. Với kết quả nhiều ID, patch state theo ID/operation token để response không ghi sai bản ghi.

### 10.5. Debounce và dedupe không quyết định concurrency

`debounceTime` giảm tần suất input; `distinctUntilChanged` giảm emission trùng giá trị; chúng **không** hủy GET đã bắt đầu nếu không có flattening operator/lifecycle phù hợp. Ngược lại, `switchMap` hủy inner khi nhận input mới, nhưng vẫn có thể gửi nhiều GET nếu input phát quá thường xuyên và không debounce.

Một pipeline tìm kiếm thường kết hợp:

```text
FormControl valueChanges
  -> trim
  -> debounceTime
  -> distinctUntilChanged
  -> rxMethod input
  -> switchMap
  -> HttpClient
  -> tapResponse (next/error)
  -> patchState
```

**Retry cùng query** không nên bị chặn bởi dedupe của nguồn typing. Đây là lý do ví dụ component đặt `distinctUntilChanged` ở form binding, còn lệnh Retry gọi method static.

## 11. Nếu buộc dùng `async/await`: AbortController và request generation

NgRx SignalStore không bắt buộc chỉ dùng RxJS. `withMethods` hỗ trợ method thường, gồm `async` method. Dù vậy, **Promise không có cơ chế unsubscribe tích hợp** giống Observable. Một Promise đã chạy không tự dừng vì biến hoặc component bị hủy.

### 11.1. API dùng fetch và `AbortSignal`

Tệp `courses-fetch.api.ts`:

```ts
import { Injectable } from '@angular/core';
import type { Course } from './course.model';

function isCourse(value: unknown): value is Course {
  if (typeof value !== 'object' || value === null) return false;
  const row = value as Record<string, unknown>;
  return (
    typeof row['id'] === 'string' &&
    typeof row['title'] === 'string' &&
    typeof row['category'] === 'string'
  );
}

@Injectable({ providedIn: 'root' })
export class CoursesFetchApi {
  async search(
    query: string,
    signal: AbortSignal
  ): Promise<ReadonlyArray<Course>> {
    const url = '/api/courses?q=' + encodeURIComponent(query);
    const response = await fetch(url, { signal });

    if (!response.ok) {
      throw new Error('HTTP status ' + response.status);
    }

    const payload: unknown = await response.json();
    if (!Array.isArray(payload) || !payload.every(isCourse)) {
      throw new Error('Invalid Course[] response');
    }
    return payload;
  }
}
```

`fetch` hỗ trợ `AbortSignal` trong browser và các runtime tương thích. Khi server không cùng origin, cần xác định CORS/credentials/CSRF theo chính sách; không nhúng token trực tiếp vào URL. Validator trên chỉ kiểm schema tối thiểu, không kiểm quyền, uniqueness hay dữ liệu nội dung nâng cao.

### 11.2. SignalStore `async load` có abort và token

Tệp `promise-search.store.ts` — đây là **phương án thay thế** Store `rxMethod` ở mục 6, không dùng đồng thời hai nguồn GET cho cùng màn hình:

```ts
import { DestroyRef, inject } from '@angular/core';
import {
  patchState, signalStore, withMethods, withState
} from '@ngrx/signals';
import {
  initialCourseSearchState
} from './course-search.state';
import type { CourseSearchState } from './course-search.state';
import { CoursesFetchApi } from './courses-fetch.api';

export const PromiseSearchStore = signalStore(
  withState<CourseSearchState>(initialCourseSearchState),

  withMethods((store, api = inject(CoursesFetchApi)) => {
    let controller: AbortController | null = null;
    let generation = 0;

    // Async Promise không tự cleanup theo injector như rxMethod.
    // Đăng ký teardown ngay trong factory có injection context.
    inject(DestroyRef).onDestroy(() => {
      ++generation;
      controller?.abort();
      controller = null;
    });

    return {
      async load(raw: string): Promise<void> {
        const query = raw.trim();

        // Vô hiệu hóa callback cũ trước khi abort request trước.
        const mine = ++generation;
        controller?.abort();
        controller = null;

        if (!query) {
          patchState(store, { ...initialCourseSearchState });
          return;
        }

        const mineController = new AbortController();
        controller = mineController;

        patchState(store, {
          query,
          items: [],
          phase: 'loading',
          error: null
        });

        try {
          const courses = await api.search(
            query,
            mineController.signal
          );
          if (mine !== generation) return;

          patchState(store, {
            items: [...courses],
            phase: courses.length > 0 ? 'success' : 'empty',
            error: null
          });
        } catch (error: unknown) {
          if (mine !== generation) return;

          if (error instanceof Error && error.name === 'AbortError') {
            patchState(store, {
              phase: 'cancelled',
              error: null
            });
          } else {
            patchState(store, {
              phase: 'error',
              error: 'Không thể tải khóa học.'
            });
          }
        } finally {
          // Tuyệt đối không xóa controller của request mới hơn.
          if (mine === generation) {
            controller = null;
          }
        }
      },

      cancel(): void {
        if (store.phase() !== 'loading') return;

        ++generation;
        controller?.abort();
        controller = null;
        patchState(store, { phase: 'cancelled', error: null });
      },

      clear(): void {
        ++generation;
        controller?.abort();
        controller = null;
        patchState(store, { ...initialCourseSearchState });
      }
    };
  })
);
```

**Vì sao hai cơ chế?**

- `AbortController` **yêu cầu runtime/network dừng** tác vụ hỗ trợ abort.
- `generation` đảm bảo một callback Promise cũ **không commit** state khi request mới hoặc Cancel đã thay chủ sở hữu.

Abort không bảo đảm server chưa xử lý request, cũng không có tác dụng đối với một Promise **không nhận AbortSignal** hoặc một thư viện bỏ qua signal. Trong trường hợp đó, token vẫn ngăn kết quả cũ sửa UI, nhưng công việc bên ngoài có thể tiếp tục chạy/tiêu tốn tài nguyên.

### 11.3. Destroy injector không tự abort Promise — phải đăng ký teardown

Khác với `rxMethod` có subscription gắn `DestroyRef`, một `async load` đang `await fetch` **không được tự động abort chỉ vì SignalStore instance hết scope**. Vì vậy, Store Promise mẫu **đã đăng ký** `inject(DestroyRef).onDestroy(...)` ngay trong factory `withMethods`:

```ts
inject(DestroyRef).onDestroy(() => {
  ++generation;        // callback cũ không còn quyền patch.
  controller?.abort(); // hủy task có hỗ trợ AbortSignal.
  controller = null;
});
```

Callback chạy lúc injector sở hữu Store bị destroy, không patch state vào view đã bị loại. Với `providers:[PromiseSearchStore]` ở component, đó là khi component bị destroy; với `providedIn:'root'`, thường là khi root application bị destroy, **không phải mỗi lần đổi route**. Có thể tổ chức tương đương qua `withHooks({onDestroy})` nếu phù hợp kiến trúc, nhưng phải bảo đảm hook có quyền truy cập đúng controller/token cần dọn.

### 11.4. Đừng chuyển Observable sang Promise nếu mục tiêu cần cancellation

`firstValueFrom(http.get(...))` trả Promise, nhưng Promise được tạo ra không cung cấp handle unsubscribe cho caller. Nếu bên ngoài `await` không còn quan tâm đến kết quả, không thể kết luận HTTP đã bị hủy. Nếu task có input thay đổi liên tục, `rxMethod` + `switchMap` dễ quản trị hơn; chỉ dùng Promise khi backend API tự hỗ trợ `AbortSignal` hoặc có cơ chế hủy/token rõ ràng.

## 12. View model, refresh, retry và các ca lỗi khó

### 12.1. Chuyển state thành view model có kiểu rõ ràng

Đặt trong `course-search.vm.ts`:

```ts
import type { Course } from './course.model';
import type { CourseSearchState } from './course-search.state';

export type CourseSearchVm =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly query: string;
    }
  | {
      readonly kind: 'ready';
      readonly query: string;
      readonly items: ReadonlyArray<Course>;
    }
  | {
      readonly kind: 'empty';
      readonly query: string;
    }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    }
  | {
      readonly kind: 'cancelled';
      readonly query: string;
    };

export function projectSearchVm(
  state: CourseSearchState
): CourseSearchVm {
  switch (state.phase) {
    case 'idle':
      return { kind: 'idle' };
    case 'loading':
      return { kind: 'loading', query: state.query };
    case 'success':
      return {
        kind: 'ready',
        query: state.query,
        items: state.items
      };
    case 'empty':
      return { kind: 'empty', query: state.query };
    case 'error':
      return {
        kind: 'error',
        query: state.query,
        message: state.error ?? 'Không tải được khóa học.'
      };
    case 'cancelled':
      return { kind: 'cancelled', query: state.query };
  }
}
```

Hàm pure này không dispatch, không gọi HTTP và không phụ thuộc Router. Với một SignalStore lớn, có thể đặt `vm: computed(() => projectSearchVm(getState(store)))` qua `withComputed` (cần import `getState` từ `@ngrx/signals`), nhưng UI chính của bài đọc `phase` trực tiếp để minh họa state. Đừng giữ cả `vm` dưới dạng state writable và các field gốc rồi cập nhật tay hai nơi: đó là dữ liệu dẫn xuất dễ lệch nhau.

### 12.2. Retry same query cần là command, không phải thao tác gán lại state

Không nên:

```ts
// KHÔNG bảo đảm phát event khi query không đổi:
querySignal.set(querySignal());
```

Với Signal equality mặc định, cùng giá trị không phải một thay đổi quan sát được. Retry là **lệnh**, nên gọi `store.search(store.query())` qua button/event. Trong UI ví dụ, `retry()` dùng giá trị đang hiển thị của FormControl, vì đây là nguồn nhập liệu hiện hành.

Nếu server đang rate-limit, không spam retry liên tục; disable nút trong lúc `loading`, báo thời gian thử lại hoặc áp backoff có giới hạn theo header/API policy. Cancel tự nhiên vẫn phải có hiệu lực khi đang backoff.

### 12.3. Backoff có giới hạn cho lỗi tạm thời

Một số lỗi mạng/503 có thể được thử lại tự động, nhưng không phải HTTP 400/401/403. Đoạn dưới là **biến thể của inner Observable** trong `switchMap`, không phải phần chạy đồng thời với GET ở Store mẫu:

```ts
import { HttpErrorResponse } from '@angular/common/http';
import {
  retry, throwError, timer, takeUntil
} from 'rxjs';
import { tapResponse } from '@ngrx/operators';

return api.search(query).pipe(
  retry({
    count: 2, // tối đa 2 retry sau lần đầu.
    delay: (error: unknown, attempt: number) => {
      if (
        error instanceof HttpErrorResponse &&
        [400, 401, 403, 404].includes(error.status)
      ) {
        return throwError(() => error);
      }

      const delayMs = 250 * (2 ** (attempt - 1));
      return timer(delayMs);
    }
  }),
  takeUntil(cancel$),
  tapResponse({
    next: courses => { /* cập nhật state nếu request vẫn active */ },
    error: error => { /* state error sau khi hết retry */ }
  })
);
```

Với `count:2`, tổng cộng nhiều nhất **3 HTTP attempts** cho một command nếu lỗi thuộc loại cho phép retry. `takeUntil(cancel$)` ở ngoài phần retry giúp hủy cả HTTP và thời gian chờ timer còn pending. Trong ứng dụng thực, có thể phải xử lý `Retry-After`, jitter và tránh đồng loạt retry gây quá tải. **Không áp retry tự động không giới hạn cho mutation không idempotent**.

### 12.4. Một Observable hoàn tất mà không phát giá trị

HTTP GET chuẩn thường phát **một response rồi complete**, hoặc error. Nhưng nếu service bọc bằng `EMPTY`, `filter` bỏ mọi emission, hoặc interceptor trả Observable complete rỗng, một method chỉ xử lý `next/error` có thể giữ `phase='loading'` mãi.

Giải pháp tùy hợp đồng:

- Nếu **không có kết quả** là một kết quả hợp lệ, service phải phát `[]` (một giá trị), không hoàn tất rỗng.
- Nếu complete rỗng là lỗi giao thức, dùng `defaultIfEmpty`/`throwIfEmpty` bên trong inner rồi map sang `error`.
- Nếu app cần chặn nguồn không bao giờ hoàn tất, đặt `timeout` có giới hạn.

Ví dụ:

```ts
import { throwIfEmpty } from 'rxjs';

api.search(query).pipe(
  throwIfEmpty(() => new Error('Service completed without a result')),
  takeUntil(cancel$),
  tapResponse({
    next: courses => { /* ready hoặc empty */ },
    error: error => { /* error */ }
  })
);
```

**Vị trí operator quan trọng:** ví dụ này đặt `throwIfEmpty` **trước `takeUntil`** để thao tác Cancel tạo completion từ `takeUntil` không bị tự động chuyển thành “Service completed without a result”. Vẫn cần kiểm test nếu thay đổi thứ tự các operator.

Nếu phương thức gọi API có thể **ném lỗi đồng bộ trước khi trả Observable** (khác với HTTP error phát qua Observable), có thể bọc việc gọi bằng `defer` để đưa lỗi vào error channel do `tapResponse` xử lý:

```ts
import { defer, takeUntil } from 'rxjs';
import { tapResponse } from '@ngrx/operators';

return defer(() => api.search(query)).pipe(
  takeUntil(cancel$),
  tapResponse({
    next: courses => { /* commit dữ liệu nếu token hợp lệ */ },
    error: error => { /* commit error nếu token hợp lệ */ }
  })
);
```

`defer` không tạo khả năng hủy thần kỳ cho một Promise hoặc side effect chạy ngoài Observable. Nó chỉ trì hoãn việc gọi factory tới thời điểm subscribe và biến exception đồng bộ của factory thành Observable error. Với `HttpClient.get` chuẩn, HTTP error đã đi qua Observable error channel; đây là lớp phòng vệ khi service wrapper có thể throw đồng bộ.

### 12.5. Stale-while-revalidate phải có identity và nhãn rõ

Store mẫu xóa `items` khi request mới bắt đầu. Nếu UX muốn giữ kết quả cũ trong lúc **refresh cùng query**, cần một model rõ:

```ts
interface RefreshableSearchState {
  readonly query: string;             // query đang yêu cầu.
  readonly lastCompletedQuery: string | null;
  readonly items: ReadonlyArray<Course>;
  readonly phase:
    | 'idle' | 'loading' | 'refreshing'
    | 'success' | 'empty' | 'error';
  readonly error: string | null;
}
```

Khi bắt đầu:

```ts
const canKeepOldData =
  store.lastCompletedQuery() === newQuery &&
  store.items().length > 0;

patchState(store, {
  query: newQuery,
  phase: canKeepOldData ? 'refreshing' : 'loading',
  items: canKeepOldData ? store.items() : [],
  error: null
});
```

Đây là **biến thể kiến trúc**, không thay trực tiếp vào Store mẫu vì nó còn cần mở rộng `cancel()` cho `refreshing`, cập nhật `lastCompletedQuery` khi success và bảo vệ dữ liệu cũ nếu request error/cancel. Không giữ dữ liệu của query A dưới B mà không ghi rõ “kết quả trước”; không giữ cache của user A khi auth chuyển sang user B. Việc hiển thị dữ liệu cũ là **quyết định UX**, không phải một fallback ngầm.

### 12.6. Khôi phục từ lỗi 401/403 và session change

Một search response `401` có thể yêu cầu session coordinator kiểm lại đăng nhập; `403` có thể là thiếu quyền cho feature hiện tại; `429` có thể cần đếm ngược; `503` là sự cố tạm thời. SignalStore có thể giữ `phase='error'` và message an toàn, nhưng **không** tự sửa auth bằng một biến cục bộ tùy tiện.

Một ví dụ luồng logout:

```text
User A authenticated
  -> store.search('private-courses') [GET pending]
  -> auth becomes anonymous
  -> session coordinator calls store.clear()
  -> requestGeneration++ + takeUntil(cancel$)
  -> items=[], query='', phase=idle
  -> route guard / shell handles sign-in screen
```

Tại root Store, phải có chính sách clear/reset khi đổi user/tenant. Nếu Store chỉ được provide ở routed component, navigation có thể destroy nó nhưng auth đổi **trên cùng route** không nhất thiết làm component destroy. Vì vậy, kết hợp lifecycle component **và** session lifecycle mới đầy đủ.

### 12.7. Quan sát lỗi và quyền riêng tư

Trong development, có thể log **mã trạng thái** hoặc **request correlation ID** không chứa PII để tìm lỗi. Không dump nguyên `HttpErrorResponse.error`, toàn request body, access token hoặc toàn SignalStore state vào console/telemetry production. Nếu cần giám sát:

- Đo số request thành công/thất bại theo endpoint pattern, HTTP status.
- Log loại cancellation (query mới, user cancel, logout, destroy) ở mức sự kiện đã sanitize.
- Không báo lỗi “server không có khóa học” chỉ vì người dùng Cancel.
- Không lấy phần thiếu của response đã hủy làm căn cứ kết luận về tài nguyên.

**Một UI đúng trạng thái không chứng minh backend an toàn:** server vẫn phải authorize query theo người dùng/tenant, nhất là khi tham số tìm kiếm có thể do client tự thay đổi.

## 13. Kiểm thử SignalStore + HttpClient: chứng minh loading, error và cancel

`HttpTestingController` cho phép **giữ GET pending**, phát response có kiểm soát hoặc giữ request A khi B xuất hiện để kiểm `cancelled`. Unit/integration tests không cần Chrome DevTools, không cần backend thật và không phụ thuộc animation/spinner.

### 13.1. TestBed dùng HTTP testing backend

Tệp `course-search.store.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CourseSearchStore } from './course-search.store';

describe('CourseSearchStore (rxMethod)', () => {
  let store: InstanceType<typeof CourseSearchStore>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CourseSearchStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(CourseSearchStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('khởi tạo idle, không có GET', () => {
    expect(store.phase()).toBe('idle');
    expect(store.query()).toBe('');
    expect(store.items()).toEqual([]);
    expect(store.error()).toBeNull();
    expect(store.isLoading()).toBeFalse();
    expect(store.canCancel()).toBeFalse();
    http.expectNone(req => req.url === '/api/courses');
  });

  it('search chuyển loading rồi success khi GET có Course', () => {
    store.search('angular');
    expect(store.phase()).toBe('loading');
    expect(store.isLoading()).toBeTrue();
    expect(store.query()).toBe('angular');
    expect(store.items()).toEqual([]);

    const req = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'angular'
    );
    expect(req.request.method).toBe('GET');

    req.flush([
      { id: 'C-101', title: 'Angular', category: 'Framework' }
    ]);

    expect(store.phase()).toBe('success');
    expect(store.isLoading()).toBeFalse();
    expect(store.resultCount()).toBe(1);
    expect(store.items()[0].id).toBe('C-101');
    expect(store.error()).toBeNull();
  });

  it('HTTP 200 trả [] tạo empty, không phải error', () => {
    store.search('no-results');
    expect(store.phase()).toBe('loading');

    http.expectOne(req =>
      req.params.get('q') === 'no-results'
    ).flush([]);

    expect(store.phase()).toBe('empty');
    expect(store.items()).toEqual([]);
    expect(store.error()).toBeNull();
    expect(store.resultCount()).toBe(0);
  });

  it('query toàn khoảng trắng không tạo GET', () => {
    store.search('    ');

    expect(store.phase()).toBe('idle');
    expect(store.query()).toBe('');
    http.expectNone(req => req.url === '/api/courses');
  });

  it('query B hủy HTTP A và chỉ nhận kết quả B', () => {
    store.search('angular');
    const requestA = http.expectOne(request =>
      request.params.get('q') === 'angular'
    );
    expect(requestA.cancelled).toBeFalse();

    store.search('rxjs');

    expect(requestA.cancelled).toBeTrue();
    expect(store.phase()).toBe('loading');
    expect(store.query()).toBe('rxjs');
    expect(store.items()).toEqual([]);

    const requestB = http.expectOne(request =>
      request.params.get('q') === 'rxjs'
    );
    requestB.flush([
      { id: 'C-202', title: 'RxJS', category: 'Library' }
    ]);

    expect(store.phase()).toBe('success');
    expect(store.items().map(course => course.id))
      .toEqual(['C-202']);
  });

  it('Cancel đang loading hủy GET, đánh dấu cancelled', () => {
    store.search('angular');
    const pending = http.expectOne(request =>
      request.params.get('q') === 'angular'
    );

    store.cancel();

    expect(pending.cancelled).toBeTrue();
    expect(store.phase()).toBe('cancelled');
    expect(store.error()).toBeNull();
    expect(store.isLoading()).toBeFalse();
    expect(store.canRetry()).toBeTrue();
    expect(store.items()).toEqual([]);
  });

  it('Cancel khi không loading là no-op', () => {
    store.search('angular');
    http.expectOne(req =>
      req.params.get('q') === 'angular'
    ).flush([]);

    const previousPhase = store.phase();
    store.cancel();
    expect(store.phase()).toBe(previousPhase);
  });

  it('một HTTP 503 tạo error; Retry cùng query vẫn gửi GET', () => {
    store.search('angular');
    http.expectOne(req =>
      req.params.get('q') === 'angular'
    ).flush({ message: 'Unavailable' }, {
      status: 503, statusText: 'Service Unavailable'
    });

    expect(store.phase()).toBe('error');
    expect(store.error()).toContain('Máy chủ');
    expect(store.canRetry()).toBeTrue();

    // Cùng query nhưng command mới phải chạy; không dedupe ở Store.
    store.search('angular');
    expect(store.phase()).toBe('loading');
    expect(store.error()).toBeNull();

    http.expectOne(req =>
      req.params.get('q') === 'angular'
    ).flush([
      { id: 'C-101', title: 'Angular', category: 'Framework' }
    ]);

    expect(store.phase()).toBe('success');
    expect(store.resultCount()).toBe(1);
  });

  it('sau Cancel, method vẫn nhận request mới', () => {
    store.search('angular');
    const pending = http.expectOne(req =>
      req.params.get('q') === 'angular'
    );

    store.cancel();
    expect(pending.cancelled).toBeTrue();

    store.search('rxjs');
    http.expectOne(req =>
      req.params.get('q') === 'rxjs'
    ).flush([
      { id: 'R-1', title: 'Reactive', category: 'RxJS' }
    ]);

    expect(store.phase()).toBe('success');
    expect(store.query()).toBe('rxjs');
  });

  it('Clear khi GET pending hủy request và reset dữ liệu', () => {
    store.search('private');
    const pending = http.expectOne(req =>
      req.params.get('q') === 'private'
    );

    store.clear();

    expect(pending.cancelled).toBeTrue();
    expect(store.phase()).toBe('idle');
    expect(store.items()).toEqual([]);
    expect(store.query()).toBe('');
    expect(store.error()).toBeNull();
  });

  it('nhập query rỗng sau request làm hủy GET trước', () => {
    store.search('angular');
    const pending = http.expectOne(req =>
      req.params.get('q') === 'angular'
    );

    store.search(' ');

    expect(pending.cancelled).toBeTrue();
    expect(store.phase()).toBe('idle');
    http.expectNone(req => req.url === '/api/courses');
  });
});
```

**Lưu ý thứ tự provider:** `provideHttpClient()` phải đứng **trước** `provideHttpClientTesting()`, để testing backend thay cho HTTP backend bình thường. Không cần cung cấp lại `CoursesApi` vì ví dụ service khai báo `providedIn:'root'`. Mỗi `it` có TestBed mới, và `verify` giúp phát hiện request chưa được xử lý ngoài ý muốn.

### 13.2. Test 401/403/429 và lỗi không phải HTTP

Các nhánh lỗi cần kiểm khác biệt với `empty` và `cancelled`:

```ts
it('401 yêu cầu xác minh phiên, không giả làm cancelled', () => {
  store.search('protected');
  http.expectOne(req =>
    req.params.get('q') === 'protected'
  ).flush({ message: 'Not authorized' }, {
    status: 401,
    statusText: 'Unauthorized'
  });

  expect(store.phase()).toBe('error');
  expect(store.error()).toContain('đăng nhập');
});

it('403 là lỗi quyền, không phải empty', () => {
  store.search('restricted');
  http.expectOne(req =>
    req.params.get('q') === 'restricted'
  ).flush({ message: 'Forbidden' }, {
    status: 403,
    statusText: 'Forbidden'
  });

  expect(store.phase()).toBe('error');
  expect(store.error()).toContain('quyền');
  expect(store.items()).toEqual([]);
});

it('429 thông báo giảm tốc độ request', () => {
  store.search('fast');
  http.expectOne(req =>
    req.params.get('q') === 'fast'
  ).flush({ message: 'Rate limited' }, {
    status: 429,
    statusText: 'Too Many Requests'
  });

  expect(store.phase()).toBe('error');
  expect(store.error()).toContain('Quá nhiều');
});
```

**Các `it` trong mục 13.2 phải được đặt trong cùng `describe` của 13.1** để dùng chung `store`, `http`, `beforeEach` và `afterEach`. Việc tách nhóm ở tài liệu giúp giải thích, không có nghĩa chúng chạy độc lập nếu copy đoạn mà không có scope test.

### 13.3. Kết luận được và không được từ `cancelled`

Trong test:

```ts
expect(pending.cancelled).toBeTrue();
```

đây là chứng cứ **HTTP subscription phía client đã bị unsubscribe/cancel**. Nó không chứng minh backend thực sự ngừng xử lý request. Đừng thay test này bằng “không thấy success action trong NgRx Devtools”: SignalStore không tự tạo một NgRx global Store action timeline cho mỗi `patchState`, và thiếu response có thể có nhiều nguyên nhân.

## 14. Kiểm thử component lifetime, Promise và thời gian ảo

Các test mục 13 chứng minh method/HTTP theo lệnh tĩnh. Với một component thật, còn cần xác nhận input Observable được bind đúng **một lần**, debounce hoạt động, và component destroy khiến SignalStore component-scoped dọn HTTP.

### 14.1. Test Reactive Forms debounce và component destroy

Tệp `course-search.component.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import { CourseSearchComponent } from './course-search.component';

describe('CourseSearchComponent', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));

  it('typing debounce chỉ gửi một GET khi người dùng dừng gõ', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    fixture.detectChanges();
    const page = fixture.componentInstance;

    page.queryControl.setValue('ang');
    tick(100);
    page.queryControl.setValue('angular');
    tick(299);
    http.expectNone(req => req.url === '/api/courses');

    tick(1);
    const request = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'angular'
    );

    expect(page.store.phase()).toBe('loading');
    request.flush([
      { id: 'C-101', title: 'Angular', category: 'Framework' }
    ]);
    fixture.detectChanges();

    expect(page.store.phase()).toBe('success');
    expect(fixture.nativeElement.textContent)
      .toContain('Angular');
    fixture.destroy();
  }));

  it('component destroy hủy GET của component-scoped Store', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    fixture.detectChanges();
    const page = fixture.componentInstance;

    page.queryControl.setValue('angular');
    tick(300);
    const pending = http.expectOne(req =>
      req.params.get('q') === 'angular'
    );

    expect(pending.cancelled).toBeFalse();
    fixture.destroy();
    expect(pending.cancelled).toBeTrue();
  }));

  it('nút Clear reset Store ngay, không chờ debounce', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    fixture.detectChanges();
    const page = fixture.componentInstance;

    page.queryControl.setValue('angular');
    tick(300);
    const pending = http.expectOne(req =>
      req.params.get('q') === 'angular'
    );

    page.clear();
    expect(pending.cancelled).toBeTrue();
    expect(page.store.phase()).toBe('idle');
    expect(page.queryControl.value).toBe('');

    tick(300); // emission rỗng được debounce, không GET.
    http.expectNone(req => req.url === '/api/courses');
    fixture.destroy();
  }));
});
```

`fakeAsync/tick` giả lập debounce timer, không cần chờ 300 ms thật. Để test code đúng trong môi trường zoneless hoặc bản Angular khác, xác minh test setup tương ứng. Các ví dụ này dùng Angular test environment với fakeAsync thông thường.

**Chi tiết thời gian:** sau `setValue('ang')` và `tick(100)`, timer đầu bị thay bởi query `angular`. `tick(299)` chưa đủ 300 ms của query mới, nên không có GET; `tick(1)` mới phát emission vào `rxMethod`.

### 14.2. Promise không hỗ trợ abort vẫn phải bị chặn bởi token

Nếu backend library trả Promise nhưng bỏ qua AbortSignal, `controller.abort()` không thực sự dừng công việc. Test cần xác minh state không bị sửa bởi **lời hứa cũ hoàn tất muộn**.

Tệp `promise-search.store.spec.ts`:

```ts
import { TestBed } from '@angular/core/testing';
import type { Course } from './course.model';
import { CoursesFetchApi } from './courses-fetch.api';
import { PromiseSearchStore } from './promise-search.store';

it('Cancel giữ cancelled dù Promise cũ không chịu dừng', async () => {
  let resolveRequest!: (value: ReadonlyArray<Course>) => void;
  let observedSignal!: AbortSignal;

  const search = jasmine.createSpy('search').and.callFake(
    (_query: string, signal: AbortSignal) => {
      observedSignal = signal;
      return new Promise<ReadonlyArray<Course>>(resolve => {
        resolveRequest = resolve;
      });
    }
  );

  TestBed.configureTestingModule({
    providers: [
      PromiseSearchStore,
      { provide: CoursesFetchApi, useValue: { search } }
    ]
  });

  const store = TestBed.inject(PromiseSearchStore);
  const completion = store.load('angular'); // Không await khi pending.
  expect(store.phase()).toBe('loading');

  store.cancel();
  expect(observedSignal.aborted).toBeTrue();
  expect(store.phase()).toBe('cancelled');

  // Một fake API cố ý vẫn resolve sau khi bị abort.
  resolveRequest([
    { id: 'C-OLD', title: 'Kết quả cũ', category: 'Fake' }
  ]);
  await completion;

  expect(store.phase()).toBe('cancelled');
  expect(store.items()).toEqual([]);
});
```

Đây là lý do hai phần `AbortController` và `generation` không trùng nhiệm vụ. Trong một API hỗ trợ AbortSignal thật, Promise có thể reject bằng `AbortError`; trong fake này nó vẫn resolve, nhưng token đảm bảo callback cũ không cập nhật UI. Test không chứng minh server rollback.

### 14.3. Test hủy khi injector bị destroy cho phương án Promise

Tệp `promise-search.destroy.spec.ts`:

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { CoursesFetchApi } from './courses-fetch.api';
import { PromiseSearchStore } from './promise-search.store';

@Component({
  standalone: true,
  template: '',
  providers: [PromiseSearchStore]
})
class PromiseHostComponent {
  readonly store = inject(PromiseSearchStore);
}

it('DestroyRef abort task của Promise-scoped Store', () => {
  let signal!: AbortSignal;
  const fakeApi = {
    search: jasmine.createSpy('search').and.callFake(
      (_query: string, nextSignal: AbortSignal) => {
        signal = nextSignal;
        return new Promise(() => {
          // Cố ý pending mãi nếu không có lifecycle cancel.
        });
      }
    )
  };

  TestBed.configureTestingModule({
    imports: [PromiseHostComponent],
    providers: [
      { provide: CoursesFetchApi, useValue: fakeApi }
    ]
  });

  const fixture = TestBed.createComponent(PromiseHostComponent);
  void fixture.componentInstance.store.load('angular');

  expect(signal.aborted).toBeFalse();
  fixture.destroy();
  expect(signal.aborted).toBeTrue();
});
```

Fake Promise này cố ý không resolve và không có HTTP thật. Test chứng minh `DestroyRef` gọi `abort()`, **không** chứng minh một Promise không hợp tác sẽ tự complete; Promise không nhận signal vẫn có thể pending. Trong production, service nên bảo đảm có timeout hoặc khả năng hủy thực nếu tài nguyên không thể pending vô hạn.

### 14.4. Marble test cho `switchMap`: kiểm nguồn bị unsubscribe

Với RxJS thuần, có thể kiểm **subscription timeline** thay vì chỉ assert một danh sách giá trị:

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('switchMap bỏ kết quả cũ và unsubscribe inner A', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const queries = hot('-a---b-----|');
    const requestA = cold('------x|', { x: 'A' });
    const requestB = cold('--y|', { y: 'B' });

    const output = queries.pipe(
      switchMap(query => query === 'a' ? requestA : requestB)
    );

    expectObservable(output).toBe('-------y---|', { y: 'B' });
    expectSubscriptions(requestA.subscriptions).toBe('-^---!');
    expectSubscriptions(requestB.subscriptions).toBe('-----^--!');
  });
});
```

Trong ví dụ, query A phát tại frame 1; trước khi request A kịp phát dữ liệu, query B phát tại frame 5 khiến A bị unsubscribe. B phát `y` tại frame 7. Test marble chứng minh semantics **RxJS operator**, còn test `HttpTestingController` ở mục 13 chứng minh effect đó thực sự tác động đến HTTP client.

## 15. Cách review và chẩn đoán lỗi bất đồng bộ trong SignalStore

### 15.1. SignalStore khác NgRx Global Store ở chỗ nào?

`@ngrx/store` tổ chức global state bằng actions, reducers, selectors và Effects. `@ngrx/signals` SignalStore tổ chức state và method trên một injectable store, dùng `patchState` và Signals để cập nhật/đọc. Một method `rxMethod` **không tự động dispatch action vào global NgRx Store**.

Điều này ảnh hưởng cách debug:

| Cần tìm | Công cụ phù hợp |
| --- | --- |
| `phase`/`items` của SignalStore hiện tại | Angular DevTools, test SignalStore, log an toàn |
| Input query nào tạo HTTP? | FormControl/Router observable tests, browser Network |
| Request A có thật sự canceled? | `HttpTestingController`, teardown/subscription test |
| Một reducer trong global NgRx Store nhận action gì? | NgRx Store Devtools |
| Thời gian và thứ tự operator RxJS | `TestScheduler`/marble tests |
| Quyền truy cập và transaction server | Backend/API test, logs được phân quyền |

Không tạo một global Store chỉ để xem mọi thay đổi local Signal. Nếu tính năng cần state dùng chung nhiều màn hình và action-level audit, cân nhắc global NgRx Store. Nếu chủ yếu là state của một feature/page, component-scoped SignalStore với phương thức reactive thường đủ.

### 15.2. Khi nào chọn resource thay vì method?

Angular `resource`, `rxResource` hoặc NgRx resource integrations có thể hữu ích khi dữ liệu **được dẫn xuất hoàn toàn từ params Signals** và muốn một abstraction declarative cho status/value/reload. Ngược lại, `rxMethod` phù hợp khi cần:

- Phân biệt **event command** Retry/Cancel/Submit với giá trị hiện tại của Signal.
- Chọn concurrency operator cụ thể.
- Gộp nhiều nguồn Observable và cancel$.
- Điều phối side effect, debounce và mapping error vào state nghiệp vụ.

Các Resource APIs đã phát triển qua các bản Angular/NgRx; khi dùng, kiểm tài liệu phiên bản thực và quyết định **một owner I/O**. Đừng đặt một `resource` tự GET và một `rxMethod` cũng GET cùng endpoint khi cùng param đổi mà không có cache/dedupe.

### 15.3. Test không thể thay bằng UI spinner thủ công

Thấy spinner tắt không chứng minh HTTP đã abort. Cần kiểm:

1. **Input:** đúng query nào được phát vào method?
2. **HTTP:** đúng một GET cho request hiện hành, request cũ có bị canceled không?
3. **State:** phase đổi theo success/error/cancel, items/error không trộn identity.
4. **Lifecycle:** component destroy hoặc logout dọn subscription và state.
5. **Server:** authorization, idempotency và lỗi nghiệp vụ được kiểm ở backend nếu có tác vụ ghi.

Khi test lỗi HTTP, hãy giữ GET pending **trước khi flush** để chứng minh state `loading`. Nếu flush ngay trước khi assert, bạn có thể bỏ qua một implementation không bao giờ hiển thị loading đúng cách.

### 15.4. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm hoặc sửa |
| --- | --- | --- |
| Loading không tắt sau HTTP 500 | Không bắt error; outer stream bị lỗi hoặc data flow kẹt | `tapResponse`/`catchError` bên trong inner, test 503 và retry |
| Loading tắt khi request mới vẫn pending | `finalize` của request A patch `loading=false` cho B | Bắt đầu loading trong `switchMap`; guard request identity trước khi patch terminal |
| Gõ query B nhưng UI hiện kết quả A | Nested `subscribe`, `mergeMap` không có policy, hoặc giữ stale không nhãn | `switchMap` và xóa data khi identity đổi |
| Bấm Hủy mà HTTP vẫn pending | Chỉ set `phase='cancelled'`, không unsubscribe inner | `cancel$` + `takeUntil`, test `request.cancelled` |
| Hủy xong không tìm kiếm lại được | Gọi `rxMethod.destroy()` để Cancel một request | Dùng `store.cancel()`, giữ method source sống |
| Ngừng binding input nhưng GET cuối vẫn chạy | `binding.destroy()` chỉ dọn nguồn Observable input | Gọi `cancel()` nếu mục tiêu là abort inner hiện tại |
| Component đã hủy nhưng request vẫn chạy | Store root thay vì component-scoped; HTTP ngoài `rxMethod` | Đặt provider đúng scope hoặc teardown theo owner |
| Promise trả kết quả sau logout | Promise không abort, không guard generation | AbortSignal + token; clear/reset khi auth đổi |
| Chuyển query nhưng HTTP vẫn từ khóa cũ 300 ms | Input được debounce trước khi method thấy query mới | Cần invalidate intent ngay khi typing nếu UX yêu cầu |
| Nút Retry cùng query không gửi GET | `distinctUntilChanged` nằm trong method command stream | Chỉ dedupe form input; Retry gọi static method |
| Gõ input rỗng vẫn gọi GET | Không trim/check query | Chuẩn hóa input; empty query chuyển `idle` không GET |
| Không có kết quả nhưng UI báo lỗi | Diễn giải HTTP 200 `[]` là error | `empty` riêng |
| HTTP 503 bị hiểu “Không có kết quả” | Catch error trả `[]` rồi coi là success | Map 503 sang `error`; giữ error message |
| Sau Cancel lại xuất hiện Error | Abort bị map thành HTTP error hoặc callback cũ commit | Patch cancelled, token guard, test fake Promise |
| Cancel không tác dụng khi đang retry timer | `takeUntil` đặt sai scope chỉ hủy một attempt | Đặt cancellation trên toàn chuỗi retry inner |
| Loader kẹt vì service complete rỗng | Chỉ xử lý `next/error`, không có next | `throwIfEmpty`/`defaultIfEmpty` theo contract |
| Thấy nhiều GET dù chỉ một input | Có nhiều binding/cold subscription cùng service | Một owner; không gọi method trong getter/template |
| Signal input bị bỏ mất click cùng giá trị | Signal equality/stabilization gom thay đổi | Click là command riêng, không `set(sameValue)` |
| User B thấy dữ liệu user A | Root Store/cache không reset trên auth change | Clear/destroy theo session, phân cache theo tenant |
| `tapResponse` error handler ném lỗi khác | Hàm map error không an toàn hoặc rethrow không xử lý | Map error thuần, không throw trong error callback |
| Search ngừng hoạt động sau lỗi đầu | `catchError` đặt ngoài outer stream và hoàn tất `rxMethod` | Catch trong inner HTTP, test request sau lỗi |
| Error message hiển thị raw token | Render `HttpErrorResponse.error` trực tiếp | Chuyển sang thông báo an toàn, không log PII |
| NgRx Devtools không có `patchState` | SignalStore khác global `@ngrx/store` | Dùng công cụ/test tương ứng; tích hợp instrumentation riêng khi thật cần |

### 15.5. Review concurrency bằng kịch bản thời gian

Với mỗi method mới, yêu cầu tác giả trả lời:

```text
1. Nếu command A đến rồi B đến trước khi A kết thúc:
   - A có bị hủy, bỏ qua B, queue B hay chạy đồng thời?
2. Nếu HTTP A lỗi:
   - Method còn nhận C không? Error về state nào?
3. Nếu response trống:
   - empty hay error hay idle?
4. Nếu user Cancel:
   - HTTP, timer retry và callbacks còn sống không?
5. Nếu component destroy:
   - Ai unsubscribe? Scope của Store là component hay root?
6. Nếu logout/user change:
   - Có reset cache và chặn request phiên cũ không?
7. Nếu user bấm Retry cùng tham số:
   - Có bị dedupe vô ý không?
8. Nếu request không bao giờ complete:
   - Có timeout, Cancel hoặc owner teardown không?
```

Đây là **hợp đồng hành vi** của một method bất đồng bộ. Nếu những câu hỏi này chưa có câu trả lời, việc viết code ngắn bằng `rxMethod` không đủ chứng minh implementation đúng.

### 15.6. SSR, hydration và ownership

Trong Angular SSR, service cấp root có thể có scope khác với điều bạn suy từ một browser SPA. Không dùng module-global biến giữ user-specific `Course[]` hay request token rồi chia sẻ cho những SSR requests khác nhau. Các backend data của người dùng cần được phân theo request/session; không serialize secret vào HTML/hydration payload.

Nếu code dùng `fetch` trực tiếp, kiểm runtime SSR có API đó và policy cookie/credentials/CORS. Với `HttpClient` Angular, test chế độ server/client riêng nếu ứng dụng SSR thực sự dùng. Không coi `AbortController` phía client là cơ chế authorization.

## 16. Bài tập thực hành

### Bài 1 — Phân loại state

Một Store có `items=[]`. Lần lượt:

1. Chưa có query.
2. Đã gửi GET `angular` nhưng chưa có response.
3. GET `angular` trả 200 với `[]`.
4. GET `angular` trả 503.
5. Người dùng bấm Hủy khi GET pending.

Hãy ghi `phase`, `error` và nội dung UI cho mỗi tình huống. Vì sao không thể chỉ kiểm `items.length===0`?

### Bài 2 — Sửa nested `subscribe`

Cho code:

```ts
search(query: string): void {
  patchState(store, { phase: 'loading' });
  api.search(query).subscribe(courses => {
    patchState(store, { items: courses, phase: 'success' });
  });
}
```

Liệt kê ít nhất bốn lỗi/rủi ro và viết cấu trúc `rxMethod` dùng `switchMap`, `tapResponse`, `takeUntil(cancel$)` để sửa.

### Bài 3 — A trả chậm hơn B

Timeline:

```text
T0 search('angular') -> HTTP A
T1 search('rxjs')    -> HTTP B
T2 HTTP B trả [{id:'R-1'}]
T3 HTTP A trả [{id:'A-1'}]
```

Với `switchMap`, dữ liệu cuối phải là gì, request nào bị unsubscribe? Test `HttpTestingController` nên assert điều gì ngoài `store.items()`?

### Bài 4 — Nút Cancel chỉ thay boolean

Một developer viết `cancel() { patchState(store,{phase:'cancelled'}) }` nhưng HTTP vẫn đang tải. Tại sao chỉ thay phase là chưa đủ? Viết thứ tự hủy có `requestGeneration` và `cancel$.next()`, nêu khác biệt giữa client unsubscribe và server hủy tác vụ.

### Bài 5 — Retry cùng từ khóa

Người dùng gọi `search('angular')` và nhận 503, sau đó bấm Retry `angular`. Nếu toàn pipeline có `distinctUntilChanged()`, điều gì có thể xảy ra? Thiết kế `valueChanges` với debounce/dedupe nhưng Retry không bị chặn.

### Bài 6 — Finalize gây sai loading

Cho:

```ts
inputs$.pipe(
  tap(() => patchState(store, { phase: 'loading' })),
  switchMap(query =>
    api.search(query).pipe(
      finalize(() => patchState(store, { phase: 'idle' }))
    )
  )
);
```

Phân tích thứ tự sự kiện khi query A đang pending rồi query B đến. Cần đặt cập nhật loading ở đâu và vì sao finalize không thể đặt idle vô điều kiện?

### Bài 7 — Chọn concurrency operator

Chọn `switchMap`, `exhaustMap`, `concatMap` hoặc `mergeMap` cho:

1. Tìm kiếm khóa học theo từ khóa mới nhất.
2. Submit form chống double click.
3. Đồng bộ 3 thay đổi phải giữ thứ tự.
4. Tải thumbnail của 5 Course độc lập.

Nêu một rủi ro của từng lựa chọn.

### Bài 8 — Promise không chịu cancel

Một thư viện trả Promise không nhận `AbortSignal`. Người dùng gọi load A rồi load B, A có thể resolve sau B. Chỉ dùng `await`/`try-finally` có đủ không? Thiết kế `generation` và điều kiện commit để không rò kết quả A, đồng thời giải thích giới hạn về tài nguyên.

### Bài 9 — DestroyRef và phạm vi Store

So sánh:

```ts
@Component({ providers: [CourseSearchStore] })
class PageA {}

const GlobalSearchStore = signalStore(
  { providedIn: 'root' },
  withState(initialCourseSearchState)
);
```

Khi rời route, Store nào thường được destroy? Cần xử lý gì nếu root Store đang có GET nhạy cảm và user logout khi component vẫn còn active?

### Bài 10 — Hủy binding input

`store.search(query$)` trả một binding ref; developer gọi `binding.destroy()` và kết luận GET hiện tại đã bị abort. Kết luận ấy có chắc chắn không? Phân biệt input source subscription và inner HTTP subscription, chọn lệnh phù hợp.

### Bài 11 — 200 rỗng, 404 và 503

Endpoint tìm kiếm trả `200 []`, `404` (API không hỗ trợ query), hoặc `503`. Với Store mẫu, state nên chuyển thế nào? Có thể tự coi mọi `404` là “Không có khóa học” không? Nếu backend định nghĩa `404` như “không có kết quả”, cần sửa contract ở tầng nào?

### Bài 12 — Debounce và người dùng bấm Cancel

User đang xem kết quả A, bắt đầu gõ B, nhưng `debounceTime(300)` chưa phát B vào `rxMethod`; request A vẫn pending. Nếu yêu cầu UX “chỉ cần gõ ký tự mới là A phải bị hủy ngay”, bạn cần thêm event gì để cancel ngay và vẫn debounce việc gửi GET B?

### Bài 13 — Test không bao giờ hoàn tất

Một service trả `NEVER` hoặc `EMPTY` thay vì `Course[]`. Vì sao spinner có thể kẹt trong phương án chỉ có `next/error`? Đề xuất timeout và `throwIfEmpty`/`defaultIfEmpty`, giải thích sự khác biệt giữa “complete rỗng” và “response chứa mảng rỗng”.

### Bài 14 — Logout khi GET đang pending

User A đang tìm khóa học riêng, rồi logout; user B đăng nhập trên cùng route. Nêu sequence tối thiểu để không cho response A hiển thị: hủy, tăng generation, clear state, auth gate, query/new request identity của B. Test nào chứng minh HTTP A đã unsubscribe?

### Bài 15 — Ba tầng kiểm thử

Thiết kế:

1. Unit test cho `projectSearchVm` khi `phase='error'`.
2. Integration test `HttpTestingController` cho Cancel và Retry.
3. Test `DestroyRef` cho Promise-based store.

Nêu mục tiêu/chứng cứ mỗi test, không được tuyên bố rằng một test ở client chứng minh backend đã rollback.

## 17. Đáp án và gợi ý tự đối chiếu

### Bài 1 — Phân loại state

1. Chưa có query: `phase='idle'`, `error=null`, UI hướng dẫn nhập từ khóa.
2. GET pending: `phase='loading'`, `error=null`, UI spinner/Cancel; `items=[]` không có nghĩa không tìm thấy.
3. HTTP 200 `[]`: `phase='empty'`, `error=null`, UI “Không có kết quả”.
4. HTTP 503: `phase='error'`, `error` là thông báo an toàn, UI Retry.
5. Bấm Hủy: `phase='cancelled'`, `error=null`, UI có thể cho tìm lại.

`items.length===0` ở cả năm tình huống nên không đủ thông tin để vẽ giao diện đúng.

### Bài 2 — Sửa nested subscription

Ít nhất bốn rủi ro: không hủy GET cũ khi query đổi; response cũ ghi đè response mới; không xử lý lỗi; thiếu teardown; Cancel chỉ có thể đổi UI nếu không giữ Subscription; nhiều nguồn subscribe HTTP gây request trùng.

Cấu trúc sửa:

```ts
load: rxMethod<string>(
  pipe(
    switchMap(query => {
      patchState(store, {
        query, phase: 'loading', items: [], error: null
      });
      return api.search(query).pipe(
        takeUntil(cancel$),
        tapResponse({
          next: courses => patchState(store, {
            phase: courses.length ? 'success' : 'empty',
            items: courses,
            error: null
          }),
          error: error => patchState(store, {
            phase: 'error',
            error: searchErrorMessage(error)
          })
        })
      );
    })
  )
);
```

Đây là **khung ý tưởng**, chưa có token và kiểm query rỗng; phiên bản áp dụng đầy đủ phải dùng Store mẫu mục 6.

### Bài 3 — A trả chậm hơn B

Khi B đến, `switchMap` unsubscribe GET A. Nếu B thành công, state cuối là `query='rxjs'`, `items=[R-1]`, `phase='success'`. Trong `HttpTestingController`, giữ A pending rồi gọi search B, kiểm `requestA.cancelled===true` trước khi flush B. Không cố `flush` một TestRequest đã bị cancel để giả lập response A; muốn chứng minh nguồn không hợp tác trả muộn thì dùng Promise fake + token test ở mục 14.2.

### Bài 4 — Cancel cần teardown thật

Chỉ `patchState({phase:'cancelled'})` làm UI đổi nhưng HTTP vẫn chạy; callback có thể ghi đè thành `success` sau đó. Thứ tự an toàn: kiểm pha loading, tăng generation, patch cancelled, `cancel$.next()` để `takeUntil` unsubscribe. `HttpTestingController.cancelled` xác nhận client teardown, không xác nhận backend hủy transaction.

### Bài 5 — Retry cùng từ khóa

Nếu `distinctUntilChanged` nằm ở method stream chung, hai invocation giống nhau có thể bị coi là trùng, làm Retry không phát GET. Đặt `debounceTime(300)` + `distinctUntilChanged()` ở `FormControl.valueChanges` cho typing; ở nút Retry gọi `store.search(query)` **static** để gửi command mới ngay.

### Bài 6 — Sai thứ tự loading/finalize

`tap` đặt loading B trước khi `switchMap` unsubscribe A. Khi dọn A, `finalize` đặt idle dù B đang chuẩn bị bắt đầu. Sửa bằng cách đặt `patchState(loading)` **trong projection `switchMap`**, sau teardown của A; terminal state do `next/error` của request hiện hành quản lý. Nếu dùng finalize patch state, phải kiểm token và tình trạng hiện tại, không đặt idle vô điều kiện.

### Bài 7 — Chọn concurrency

1. Search → `switchMap`, vì query mới nhất quan trọng nhất; rủi ro nếu dùng cho POST là client hủy nhưng server vẫn có thể commit.
2. Submit chống double click → `exhaustMap`, bỏ click B trong lúc A pending; rủi ro khi B là nội dung thực sự mới thì B bị bỏ.
3. Đồng bộ theo thứ tự → `concatMap`, B đợi A; rủi ro queue tích tụ hoặc còn command cũ sau logout nếu không có policy reset.
4. Thumbnail độc lập → `mergeMap`, nhiều request cùng lúc; rủi ro vượt concurrency và một boolean loading không đại diện cho nhiều ID.

Không chọn theo thói quen; chọn theo ý nghĩa nghiệp vụ của các command chồng lên nhau.

### Bài 8 — Promise không hỗ trợ abort

`await` và `finally` không dừng Promise cũ, `finally` của A thậm chí có thể tắt loading của B. Dùng:

```ts
let generation = 0;
async function load(query: string) {
  const mine = ++generation;
  patchState(store, { phase: 'loading' });
  try {
    const courses = await library.search(query);
    if (mine !== generation) return;
    patchState(store, {
      items: courses,
      phase: courses.length ? 'success' : 'empty'
    });
  } catch (error) {
    if (mine !== generation) return;
    patchState(store, { phase: 'error' });
  }
}
function cancel() {
  ++generation; // Chặn patch của Promise cũ.
  patchState(store, { phase: 'cancelled' });
}
```

Khung này **chỉ bảo vệ state**, chưa hủy tác vụ gốc. Nếu API có `AbortSignal`, bổ sung `AbortController` như mục 11 và cleanup khi destroy. Nếu không, công việc bên ngoài vẫn có thể chạy và tiêu tài nguyên.

### Bài 9 — Store scope

Component `providers:[CourseSearchStore]` có instance gắn lifecycle component, nên destroy component thường dọn `rxMethod`/HTTP của nó. Store `providedIn:'root'` tồn tại suốt vòng đời root application, không tự destroy mỗi khi đổi route. Với root store chứa dữ liệu riêng, auth coordinator phải gọi `clear()`/cancel khi logout hoặc chuyển tenant, không chỉ che component. NgRx SignalStore không tự đảm bảo quyền truy cập API.

### Bài 10 — Hủy input binding

`binding.destroy()` dừng nguồn `query$` phát thêm input vào `rxMethod`; inner HTTP **đã bắt đầu** có thể vẫn chạy vì method source chung còn sống. Nếu muốn abort request hiện tại, gọi `store.cancel()` đã gắn `takeUntil(cancel$)`. Nếu muốn destroy toàn method, cần hiểu rằng về sau nó sẽ không tiếp tục xử lý input; không dùng destroy toàn method cho Retry thông thường.

### Bài 11 — 200 rỗng, 404, 503

`200 []` → `empty`, một kết quả hợp lệ. `404` từ search endpoint theo hợp đồng minh họa → `error` (không tự kết luận “không có Course”), vì endpoint bình thường trả `[]` cho không khớp. `503` → `error`/Retry. Nếu backend định nghĩa rõ `404` là “không có kết quả”, cần chuyển đổi từ transport response sang domain result **tại API adapter/service** rồi phát mảng rỗng hợp lệ, đồng thời ghi rõ contract và test. Không suy bằng `items=[]`.

### Bài 12 — Debounce chưa hủy ngay

Ngay khi `FormControl.valueChanges` phát raw input B, một nhánh **intent** có thể gọi `store.cancel()` hoặc invalidate generation **ngay**, trong khi nhánh gửi GET B dùng `debounceTime(300)`. Ví dụ tạo hai luồng từ cùng form với ownership rõ, một cho invalidate và một cho search; phải tránh cancel nhầm GET B do emission từ nguồn chậm hoặc do trùng subscriptions. Nếu chỉ yêu cầu kết quả đúng khi query đã debounce, Store mẫu đủ; nếu cần hủy ngay khi typing, test riêng khoảng 300 ms này.

### Bài 13 — Nguồn rỗng và nguồn không bao giờ hoàn tất

`EMPTY` complete mà không `next/error`; `NEVER` không phát cũng không complete, nên `phase='loading'` có thể kẹt. Dùng `throwIfEmpty` nếu complete rỗng là vi phạm hợp đồng; `defaultIfEmpty([])` nếu complete rỗng được coi là thành công rỗng; `timeout` nếu nguồn có thể pending vô hạn. HTTP 200 `[]` **có một next chứa mảng rỗng**, không giống complete rỗng.

### Bài 14 — Logout A và đăng nhập B

Khi auth đổi: dừng command cần quyền, tăng request generation, hủy HTTP A qua `cancel$` hoặc destroy Store owner, clear items/query/error, xóa cache/persisted data liên quan đến A, xác định auth B rồi mới phát request B với query/session identity đúng. Test giữ A pending, logout/clear, assert `requestA.cancelled===true` và state `idle/items=[]`; sau đó request B phải có một GET độc lập. Client cancellation không thay server authorization.

### Bài 15 — Ba tầng kiểm thử

1. **Unit `projectSearchVm`:** đưa state có `phase='error'`, `query='x'`, `error='Network error'`, expect VM `{kind:'error',query:'x',message:'Network error'}`; không cần TestBed/HTTP.
2. **HTTP integration:** TestBed + `provideHttpClientTesting`, gọi search, giữ request pending, Cancel, expect `cancelled`; gọi lại cùng query và flush 200 để assert `success`; chứng minh lifecycle HTTP client và Store transitions.
3. **Promise lifecycle:** cung cấp fake API với AbortSignal, tạo component-scoped `PromiseSearchStore`, bắt request pending, destroy fixture, expect signal `aborted===true`; vẫn không chứng minh backend đã dừng.

## 18. Tổng kết và quy trình triển khai

**Một method bất đồng bộ đúng không chỉ “có loading và catchError”, mà phải xác định ai sở hữu request, khi nào kết quả còn hợp lệ, và hủy ở tầng nào.**

### 18.1. Những nguyên tắc cần nhớ

1. **Một phase chính** như `idle/loading/success/empty/error/cancelled` tránh các boolean xung đột. `isLoading`, `canRetry` được suy từ `phase` bằng `computed`.
2. **State có identity:** query hiện tại và items phải cùng ngữ cảnh; khi query thay, không giữ results cũ dưới nhãn query mới mà không ghi chú stale.
3. **`rxMethod` là reactive command**, không phải Promise trả dữ liệu. Giá trị tĩnh, Signal và Observable input có cách bind khác nhau; không gọi trong template expression.
4. **`switchMap`** phù hợp GET latest-wins; **`takeUntil`** nhận Cancel/reset; **`tapResponse`** cập nhật success/error bên trong inner để method tiếp tục sống sau lỗi.
5. **Loading được set sau khi inner cũ dọn**, terminal state chỉ do request đang active quyết định. Không dùng `finalize` đặt idle vô điều kiện.
6. **Cancellation có nhiều tầng:** đổi UI, unsubscribe Observable, abort network và rollback server là những điều khác nhau.
7. **Promise phải có token và cleanup rõ:** `AbortController` nếu API hỗ trợ; `DestroyRef`/hooks nếu Promise còn chạy khi owner destroy.
8. **Concurrency theo nghiệp vụ:** `switchMap` hủy cũ, `exhaustMap` bỏ mới, `concatMap` xếp hàng, `mergeMap` chạy song song; không thay thế lẫn nhau máy móc.
9. **Scope đúng:** component-scoped Store được dọn cùng component; root Store cần reset theo route/session khi chứa dữ liệu nhạy cảm.
10. **Test theo ranh giới:** unit tests cho view model, `HttpTestingController` cho request/cancel/status, marble tests cho operator, server tests cho quyền và mutation.

### 18.2. Sơ đồ kiểm soát request

```text
FormControl / Router / UI command
                |
                v
        debounce / normalize
                |
                v
           rxMethod input
                |
                v
        switchMap(query mới)
           |             |
           |             +-- unsubscribe inner GET cũ
           v
        requestGeneration++
        patchState(loading)
                |
                v
        HttpClient GET inner
           |        |
           |        +<---- cancel$.next() / takeUntil
           |
     next / error
           |
           v
     token còn hợp lệ?
       |          |
       no         yes
       |          |
    bỏ qua     patchState
               success/empty/error
                    |
                    v
             Angular Signals UI
```

### 18.3. Checklist trước khi đưa feature vào ứng dụng

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Input có được chuẩn hóa và rỗng có ý nghĩa gì? | Query rỗng không gửi HTTP |
| Có phân biệt success rỗng và lỗi? | `empty` khác `error` |
| Có cần latest-wins, queue, drop hay concurrency? | Chọn operator đúng theo hợp đồng |
| HTTP error có làm method ngừng nghe command mới? | Catch/tapResponse trong inner, test retry |
| Cancel có unsubscribe HTTP? | `takeUntil`/operator + `HttpTestingController.cancelled` |
| Callback lỗi thời có sửa state được không? | Không; switchMap và token guard |
| Retry cùng query có phát request? | Có; không bị dedupe nhầm |
| Component destroy có cleanup? | Store provider scope / DestroyRef test |
| Logout có xóa dữ liệu user trước? | Clear/cancel theo session boundary |
| Lỗi backend có lộ PII/token? | Message an toàn, logging có kiểm soát |
| Promise không nhận AbortSignal thì sao? | Token chặn UI, nhận biết task gốc vẫn chạy |
| Có unit/integration/marble tests? | Kiểm transitions, HTTP và subscriptions riêng |

Không cần gắn mọi tính năng vào global NgRx Store để quản trị một ô tìm kiếm; SignalStore component-scoped với `rxMethod` có thể đủ gọn. Nhưng **gọn không đồng nghĩa bỏ qua cancellation**. Tài liệu và tests phải mô tả được chính xác chuyện gì xảy ra khi query đổi, HTTP lỗi, người dùng Hủy hoặc component hết vòng đời.

## Tài liệu tham khảo

- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `signalStore`, `withState`, `withComputed`, `withMethods`, `patchState`, async methods và `rxMethod`.
- [NgRx — RxJS Integration](https://ngrx.io/guide/signals/rxjs-integration): reactive methods nhận static value, Signal hoặc Observable, injection context và lifecycle.
- [NgRx — rxMethod API](https://ngrx.io/api/signals/rxjs-interop/rxMethod): chữ ký reactive method và cách quản lý nguồn input.
- [NgRx — tapResponse API](https://ngrx.io/api/operators/tapResponse): signature object `next/error/finalize` và xử lý lỗi inner.
- [NgRx — Signals overview](https://ngrx.io/guide/signals): phân biệt NgRx Signals/SignalStore và global state.
- [NgRx — SignalStore Lifecycle](https://ngrx.io/guide/signals/signal-store#lifecycle-hooks): provider scope và `withHooks` khi cần.
- [NgRx — Store](https://ngrx.io/guide/store): global Store actions/reducers/selectors, khác với SignalStore methods.
- [Angular — Signals](https://angular.dev/guide/signals): Signal change, computed, effect và stabilization.
- [Angular — Dependency injection](https://angular.dev/guide/di): scope của provider và injection context.
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef): callback cleanup khi injector/owner destroy.
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms): `FormControl`, `valueChanges` và binding input.
- [Angular — HttpClient](https://angular.dev/guide/http/making-requests): cold Observable và unsubscribe request.
- [Angular — HTTP Testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`, `flush` và `cancelled`.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy inner cũ theo input mới.
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap): bỏ input khi một inner còn active.
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap): xử lý các inner theo hàng đợi.
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap): chạy concurrent inner streams.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): hoàn tất inner khi notifier phát.
- [RxJS — retry](https://rxjs.dev/api/operators/retry): retry có giới hạn và delay.
- [RxJS — timeout](https://rxjs.dev/api/operators/timeout): chuyển việc chờ vô hạn thành lỗi theo thời hạn.
- [RxJS — Marble Testing](https://rxjs.dev/guide/testing/marble-testing): kiểm timing và subscriptions bằng `TestScheduler`.
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController): abort fetch/request phía client.









