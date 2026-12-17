# Ngăn phản hồi cũ ghi đè kết quả của truy vấn mới

Một màn hình tìm kiếm khóa học trong Angular cho phép người dùng nhập liên tục. Họ gõ **`"ang"`**, rồi sửa thành **`"angular"`**. Truy vấn `"angular"` trả về rất nhanh, còn request `"ang"` bị chậm do mạng. Nếu cả hai response đều cập nhật cùng một danh sách, dữ liệu của truy vấn cũ có thể xuất hiện **sau cùng** và ghi đè kết quả đúng của truy vấn mới.

Bài học thuộc chương **HTTP phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING** — tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

Giải pháp trọng tâm là **`switchMap`**: mỗi khi một truy vấn mới được phát vào luồng, RxJS hủy subscription của request đang hoạt động rồi chuyển sang request mới. Tuy nhiên, để làm đúng trên thực tế còn cần xem xét vị trí debounce, trạng thái loading/error, vòng đời component và các trường hợp nguồn không hỗ trợ hủy.

Sau bài học, bạn có thể:

1. Phân biệt **request gửi trước** với **response trả về trước**, và tái hiện lỗi stale response.
2. Dùng `switchMap` để chỉ cho phép HTTP request còn hiệu lực cung cấp kết quả.
3. Hiểu `unsubscribe` đối với `HttpClient`, giới hạn của hủy phía client và sự khác nhau với lọc bằng request ID.
4. Đặt khoảng chờ nhập liệu sao cho **request cũ bị hủy ngay** khi truy vấn mới xuất hiện.
5. Mô hình hóa `idle`, `waiting`, `loading`, `success`, `error` mà không đánh đồng lỗi và danh sách rỗng.
6. Xây dựng một component Angular với Reactive Forms, RxJS, Signals và teardown đúng vòng đời.
7. Kiểm thử **giá trị đầu ra lẫn thời điểm unsubscribe** bằng `TestScheduler` và `HttpTestingController`.
8. Chọn đúng công cụ khi ứng dụng còn dùng `httpResource`, NgRx hoặc một nguồn bất đồng bộ không thể hủy.

## 1. Race condition: request A bắt đầu trước nhưng kết thúc sau B

Giả sử người dùng thực hiện hai lượt tìm:

```text
Thời điểm        0 ms       100 ms      200 ms       650 ms
                 │             │           │            │
Truy vấn         "ang"      "angular"
HTTP A           ├─────────────────────────────────────► A về
HTTP B                         ├──────────► B về
UI đúng                                      B            B
UI có lỗi                                    B            A  ← bị ghi đè!
```

Khi callback của request A chạy cuối cùng, việc gán dữ liệu không kiểm tra nó còn tương ứng với truy vấn hiện tại hay không.

Một implementation dễ mắc lỗi:

```ts
search(query: string): void {
  this.http.get<readonly Course[]>('/api/courses', {
    params: { q: query },
  }).subscribe(courses => {
    this.courses.set(courses);
  });
}
```

Nếu `search('ang')` và `search('angular')` được gọi liên tiếp:

- Mỗi lần gọi `subscribe()` tạo một request HTTP riêng vì `HttpClient` trả Observable **cold**.
- Hai subscription không tự biết request nào có mức ưu tiên cao hơn.
- Request đến sau có thể trả về trước.
- Callback nào chạy cuối cùng sẽ ghi state sau cùng.

Đây là một **race condition ở phía consumer**. API không nhất thiết trả sai; UI đã chấp nhận một kết quả **hết hiệu lực**.

### Bất biến cần bảo vệ

Với chính sách tìm kiếm **latest query wins**:

> Chỉ kết quả của lượt truy vấn **hiện hành** mới được quyền cập nhật trạng thái hiển thị. Khi có truy vấn mới, công việc HTTP cho truy vấn trước không còn được cần đến.

Chính sách này phù hợp với autocomplete, tìm kiếm danh sách, tra cứu địa chỉ, lọc sản phẩm, chuyển bộ lọc hoặc chọn ID để tải chi tiết.

Không áp dụng máy móc cho **mutation** như thanh toán, tạo đơn hàng, ghi dữ liệu quan trọng: hủy subscription không có nghĩa máy chủ hoàn tác việc ghi.

## 2. Tại sao so sánh giá trị cuối chưa đủ để chứng minh đúng?

Có hai mục tiêu khác nhau:

| Mục tiêu | Cần chứng minh | Cơ chế |
| --- | --- | --- |
| **Tính đúng dữ liệu** | A không thể ghi đè kết quả B sau khi B là truy vấn mới | `switchMap`, kiểm tra ID, so sánh identity của lượt tải |
| **Tính đúng vòng đời** | HTTP A không còn được theo dõi/thực hiện khi B xuất hiện | Unsubscribe request A, teardown và kiểm thử `cancelled` |
| **Tính đúng UX** | Loading, lỗi, kết quả rỗng phản ánh lượt B, không phản ánh A | State có tag và cập nhật tại ranh giới truy vấn |
| **Tính đúng resource** | Component bị hủy không giữ HTTP/timer không cần thiết | `takeUntilDestroyed`, `AsyncPipe` hoặc `toSignal` có owner |

Một cách chỉ dùng cờ `latestRequestId` có thể khiến UI hiển thị đúng B nhưng HTTP A **vẫn chạy**. Trường hợp đó chưa thỏa yêu cầu hủy công việc cũ. Ngược lại, `switchMap` cung cấp cả **chỉ nhận dữ liệu từ inner mới** và **unsubscribe inner cũ**, khi toàn bộ công việc nằm trong Observable đó.

Bài test phù hợp cần hỏi cả hai câu: *“Có phát kết quả A sau B không?”* và *“Subscription của request A đã kết thúc lúc nào?”*

## 3. `HttpClient` và ý nghĩa thực tế của `unsubscribe`

`HttpClient.get<T>(...)` trả về một `Observable<T>` **cold**: request thường được gửi khi có subscriber và mỗi subscription độc lập có thể gửi một HTTP request.

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';

export interface Course {
  readonly id: string;
  readonly title: string;
}

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  search(query: string) {
    return this.http.get<readonly Course[]>('/api/courses', {
      params: { q: query },
    });
  }
}
```

Bên gọi có thể hủy subscription:

```ts
const subscription = courseApi.search('angular').subscribe({
  next: courses => console.log(courses),
  error: error => console.error(error),
});

subscription.unsubscribe();
```

Đối với Angular `HttpClient` thông thường, việc hủy subscription khi request còn đang chạy có thể **abort tác vụ HTTP phía client** (tùy transport/backend). Sau khi unsubscribe, observer không còn nhận `next/error/complete` từ subscription đó.

**Điều không được suy ra:** máy chủ chắc chắn đã dừng hoặc hoàn tác mọi công việc. Request có thể đã đến server trước khi client abort. Điều này ít ảnh hưởng tới tính đúng của tìm kiếm GET, nhưng cực kỳ quan trọng với `POST`, `PATCH` và các mutation khác.

### `unsubscribe` không phải là `complete`

```ts
import { NEVER, finalize } from 'rxjs';

const completed = jasmine.createSpy('complete');
const finalized = jasmine.createSpy('finalize');

const sub = NEVER.pipe(
  finalize(finalized),
).subscribe({ complete: completed });

sub.unsubscribe();

expect(finalized).toHaveBeenCalledTimes(1);
expect(completed).not.toHaveBeenCalled();
```

`finalize` chạy khi một subscription kết thúc **hoặc bị hủy**, không phải riêng thành công. Do đó **không dùng `finalize` để quyết định search đã thành công**; nó thích hợp cho cleanup, telemetry theo vòng đời hoặc kết thúc một trạng thái pending nếu bạn đã phân loại kết quả rõ ràng.

## 4. `switchMap`: thay inner subscription khi query mới tới

`switchMap(project)` nhận mỗi giá trị từ nguồn ngoài và tạo một **inner Observable**. Khi nguồn ngoài phát giá trị tiếp theo, nó unsubscribe inner hiện tại trước khi đăng ký inner mới.

```ts
import { switchMap } from 'rxjs';

// query$ là Observable<string> do FormControl, Subject hoặc action tạo.
const results$ = query$.pipe(
  switchMap(query => courseApi.search(query)),
);
```

Timeline:

```mermaid
sequenceDiagram
    participant Q as query$
    participant S as switchMap
    participant A as HTTP A: "ang"
    participant B as HTTP B: "angular"
    participant UI as Subscriber / UI

    Q->>S: next("ang")
    S->>A: subscribe A
    Q->>S: next("angular")
    S->>A: unsubscribe A
    S->>B: subscribe B
    A--xUI: kết quả A không được chuyển tới UI
    B-->>S: next(coursesB)
    S-->>UI: next(coursesB)
```

Một vài chi tiết:

- `switchMap` không xóa mọi request được gửi trong quá khứ; nó hủy **inner subscription đang hoạt động**.
- Nếu A đã hoàn thành và hiển thị trước khi có B, B vẫn có thể xuất hiện sau; để tránh hiểu nhầm, UI nên chuyển ngay sang trạng thái `waiting/loading` khi B xuất hiện.
- Nếu nguồn ngoài `query$` tự complete nhưng inner đang chạy, `switchMap` thông thường đợi inner hoàn thành. Khi component destroy, một operator hủy **toàn pipeline** ở cuối vẫn cần thiết nếu bạn tự subscribe.
- `switchMap` không tự hiển thị loading hay lỗi; bạn phải mô hình hóa các trạng thái này.

### Bốn toán tử bậc cao không thể hoán đổi tùy tiện

| Toán tử | Khi truy vấn mới tới | Hợp với tìm kiếm latest? |
| --- | --- | --- |
| `switchMap` | Hủy inner cũ, chuyển sang inner mới | **Có** |
| `mergeMap` | Cho phép nhiều inner cùng chạy | Không, trừ khi có guard bổ sung |
| `concatMap` | Xếp hàng request mới sau request cũ | Không, vì UI có thể phải chờ kết quả cũ |
| `exhaustMap` | Bỏ qua query mới khi inner đang chạy | Không, vì query mới nhất có thể không được thực hiện |

Với một nút gửi dữ liệu cần chống double-click, `exhaustMap` có thể hợp lý. Với **truy vấn GET thay thế nhau**, `switchMap` thường đúng chính sách nhất.

## 5. Lỗi tinh vi: `debounceTime` đặt trước `switchMap` trì hoãn hủy HTTP cũ

Để giảm request khi gõ nhanh, một pipeline thường được viết:

```ts
// Hợp lệ nếu chỉ cần giảm số request, nhưng có một khoảng chậm khi hủy:
const results$ = query$.pipe(
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(query => courseApi.search(query)),
);
```

`debounceTime(250)` giữ lại truy vấn mới đến khi người dùng ngừng phát giá trị đủ 250 ms. **Trong 250 ms đó, `switchMap` chưa thấy query mới** nên request trước vẫn đang được subscribe.

Ví dụ:

```text
t=0:   "ang" đã tạo HTTP A, đang chạy
t=100: người dùng gõ "angular"
       debounceTime chưa phát "angular" tới switchMap
t=200: HTTP A trả về → UI có thể hiện kết quả "ang"  ← không mong muốn
t=350: debounceTime phát "angular", switchMap mới hủy A/tạo HTTP B
```

Nếu yêu cầu là **ngừng chấp nhận kết quả cũ ngay khi có input mới**, cần điều chỉnh thứ tự xử lý.

### Mẫu hủy ngay, chờ trước khi gửi request mới

```ts
import { concat, map, of, switchMap, timer } from 'rxjs';

type SearchEvent =
  | { readonly kind: 'waiting'; readonly query: string }
  | { readonly kind: 'loaded'; readonly query: string; readonly courses: readonly Course[] };

const events$ = query$.pipe(
  switchMap(query =>
    concat(
      of<SearchEvent>({ kind: 'waiting', query }),
      timer(250).pipe(
        switchMap(() =>
          courseApi.search(query).pipe(
            map((courses): SearchEvent => ({
              kind: 'loaded', query, courses,
            })),
          ),
        ),
      ),
    ),
  ),
);
```

Khi query mới tới, **`switchMap` bên ngoài** hủy toàn bộ nhánh trước: nếu nhánh cũ đang đợi timer thì hủy timer; nếu đã gửi HTTP thì hủy HTTP. Sau đó nhánh mới phát trạng thái `waiting` ngay và chỉ gửi HTTP nếu không bị thay thế trong 250 ms.

Đây là khác biệt quan trọng:

- `debounceTime → switchMap`: giảm số request, nhưng **hủy request cũ có thể bị trì hoãn**.
- `switchMap(query → timer(...).pipe(...))`: **hủy cũ ngay**, vẫn debounce request mới.

Có thể thay `timer` bằng một cơ chế delay có thể hủy khác. Khi dùng cách này, hãy xử lý query rỗng riêng để **không gửi HTTP vô nghĩa**.

## 6. Thiết kế state: đừng để kết quả cũ đội lốt kết quả mới

Một Observable chỉ phát `Course[]` không cho UI biết đang chờ, đã lỗi hay kết quả rỗng. Ta định nghĩa một **discriminated union**:

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
}

export type SearchState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'waiting'; readonly query: string }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly courses: readonly Course[];
    }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    };

export const initialSearchState: SearchState = { kind: 'idle' };
```

Từ state này, template biết:

| `kind` | Đã gửi HTTP? | UI nên làm gì? |
| --- | --- | --- |
| `idle` | Không | Hướng dẫn nhập từ khóa |
| `waiting` | Chưa, đang chờ debounce | Thông báo đang chờ hoặc cho biết query sắp tìm |
| `loading` | Có request mới đang hoạt động | Spinner, skeleton, không khẳng định kết quả cũ thuộc query mới |
| `success` | Response cho query hiện hành đã đến | Hiển thị `courses`; mảng `[]` là **kết quả rỗng thật** |
| `error` | Request hiện hành đã lỗi | Hiển thị lỗi, cho phép sửa query hoặc thử lại |

Nếu yêu cầu giữ danh sách trước trong lúc chờ, hãy thêm trường `previousCourses` hoặc `lastSuccessfulResult` được gắn nhãn **“Kết quả trước đó”**. Không lén giữ array trong state `loading` rồi đặt tiêu đề “Kết quả của `<query mới>`”.

### Giữ trace bằng query và request ID

Một state có thể chứa `query` hoặc `requestId` để truy vết dữ liệu đang đại diện cho lượt nào. Tuy nhiên, **query bằng nhau chưa chắc là cùng một lượt**: người dùng có thể nhấn “Thử lại” với cùng từ khóa. Khi yêu cầu xác định mỗi lượt độc lập, dùng ID lượt request (phần 11).

## 7. Component Angular hoàn chỉnh: Reactive Forms → RxJS → Signal

Ví dụ chính dùng:

- `FormControl.valueChanges`: nguồn sự kiện nhập liệu.
- `switchMap` ở phía **ngoài timer** để hủy nhánh cũ ngay khi query thay đổi.
- `timer(250)`: chỉ khởi tạo HTTP sau khi từ khóa ổn định đủ 250 ms.
- `catchError` bên trong nhánh HTTP: một lỗi không làm chết luồng input.
- `toSignal`: giữ state mới nhất để template và `computed` đọc đồng bộ, tự quản lý subscription theo vòng đời component.
- API giả định `GET /api/courses?q=<query>` và `provideHttpClient()` trong application config.

### 7.1. Code đầy đủ

```ts
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, concat, distinctUntilChanged,
  map, of, startWith, switchMap, timer,
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type SearchState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'waiting'; readonly query: string }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly courses: readonly Course[];
    }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    };

const IDLE: SearchState = { kind: 'idle' };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="course-query">Tìm khóa học</label>
    <input id="course-query" [formControl]="queryControl" />

    @if (state(); as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập từ khóa để bắt đầu.</p>
        }
        @case ('waiting') {
          <p>Đang chờ nhập xong: {{ vm.query }}</p>
        }
        @case ('loading') {
          <p>Đang tìm: {{ vm.query }}</p>
        }
        @case ('success') {
          <p>Kết quả cho: {{ vm.query }}</p>
          @if (vm.courses.length === 0) {
            <p>Không có khóa học phù hợp.</p>
          } @else {
            <ul>
              @for (course of vm.courses; track course.id) {
                <li>{{ course.title }}</li>
              }
            </ul>
          }
        }
        @case ('error') {
          <p role="alert">
            Không tải được kết quả cho {{ vm.query }}: {{ vm.message }}
          </p>
        }
      }
    }
  `,
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', {
    nonNullable: true,
  });

  private readonly state$ = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (!query) {
        // Hủy nhánh cũ ngay, không gọi HTTP cho query rỗng.
        return of<SearchState>(IDLE);
      }

      return concat(
        // Phát ngay, để UI không trình bày kết quả cũ như query mới.
        of<SearchState>({ kind: 'waiting', query }),
        timer(250).pipe(
          switchMap(() =>
            concat(
              of<SearchState>({ kind: 'loading', query }),
              this.http.get<readonly Course[]>('/api/courses', {
                params: { q: query },
              }).pipe(
                map((courses): SearchState => ({
                  kind: 'success',
                  query,
                  courses,
                })),
                catchError(() => of<SearchState>({
                  kind: 'error',
                  query,
                  message: 'Vui lòng thử lại.',
                })),
              ),
            ),
          ),
        ),
      );
    }),
  );

  // Một bridge, một subscription có vòng đời component.
  readonly state = toSignal(this.state$, { initialValue: IDLE });

  readonly resultCount = computed(() => {
    const current = this.state();
    return current.kind === 'success'
      ? current.courses.length
      : 0;
  });
}
```

### 7.2. Tại sao vị trí operator lại quan trọng?

```text
FormControl.valueChanges
    │
    ▼
startWith + trim + distinctUntilChanged
    │
    ▼
switchMap (đổi query ⇒ hủy toàn nhánh trước NGAY)
    ├── query rỗng ⇒ idle
    │
    └── query hợp lệ
         ├── waiting ngay lập tức
         └── timer(250)
              └── loading
              └── HttpClient GET
                   ├── success với đúng query
                   └── catchError ⇒ error state
    │
    ▼
toSignal(state$)
    │
    ▼
state() / computed() / template
```

- Query mới hủy timer hoặc HTTP cũ **trước** khi đợi 250 ms.
- `startWith('')` tạo trạng thái `idle` ban đầu; không gửi GET rỗng.
- `distinctUntilChanged()` giảm sự kiện trùng do chuẩn hóa input.
- Request lỗi trở thành `kind:'error'`, sau đó một query mới vẫn hoạt động.
- `toSignal` đăng ký **ngay lúc được tạo**, nên không cần `subscribe` thủ công.
- Khi component destroy, `toSignal` tự dọn subscription (chế độ mặc định) và upstream `switchMap` hủy inner còn chạy.

`toSignal` chỉ là cầu nối snapshot; chính **`switchMap`** mới quyết định yêu cầu HTTP nào còn hiệu lực.

### 7.3. Không dùng `requireSync: true` vì pipeline có HTTP

Nguồn có `startWith` có thể phát state ban đầu đồng bộ, nhưng không cần ép `requireSync` trong ví dụ này; `initialValue: IDLE` diễn đạt chính sách UI rõ ràng. Nếu một ngày cấu trúc pipeline thay đổi và không còn phát đồng bộ, `initialValue` vẫn giúp template có state hợp lệ trước response đầu.

Với một `HttpClient.get()` độc lập, **không** dùng `requireSync: true` vì HTTP thường phát bất đồng bộ.

## 8. Khi chỉ cần template: `AsyncPipe` thay cho `toSignal`

Nếu không cần đọc state trong TypeScript hay kết hợp nhiều Signal bằng `computed`, ta có thể công khai Observable `vm$` và đọc qua `AsyncPipe`.

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { CourseSearchFacade } from './course-search.facade';

@Component({
  selector: 'app-course-search-async',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (vm$ | async; as vm) {
      @switch (vm.kind) {
        @case ('idle') { <p>Nhập từ khóa.</p> }
        @case ('loading') { <p>Đang tải...</p> }
        @case ('success') {
          <p>{{ vm.courses.length }} khóa học.</p>
        }
        @case ('error') { <p role="alert">{{ vm.message }}</p> }
        @default { <p>Đang chuẩn bị tìm kiếm...</p> }
      }
    }
  `,
})
export class CourseSearchAsyncComponent {
  private readonly facade = inject(CourseSearchFacade);
  readonly vm$ = this.facade.vm$;
}
```

Snippet trên giả định `CourseSearchFacade` đã công khai `vm$: Observable<SearchState>` cùng hợp đồng như phần 6. `AsyncPipe` tự subscribe/unsubscribe theo view, nhưng nếu nhiều binding `| async` cùng đăng ký vào một nguồn HTTP **cold**, có thể tạo nhiều request.

Đối với component dùng `toSignal` ở phần 7, nhiều lượt đọc `state()` và `resultCount()` **không** tạo nhiều subscription. Nếu chọn Observable làm API public cho nhiều consumer, có thể chia sẻ pipeline bằng `shareReplay` tại owner thích hợp (phần 16).

### Đừng subscribe để render rồi quên cleanup

```ts
// Không nên làm khi chỉ cần render:
this.http.get<readonly Course[]>('/api/courses')
  .subscribe(courses => this.courses.set(courses));
```

Mẫu này có thể hợp lệ **nếu một service chủ động sở hữu subscription và vòng đời rõ ràng**. Nhưng trong template component, `AsyncPipe` hoặc `toSignal` thường đơn giản và ít nguy cơ rò rỉ hơn.

## 9. Nếu tự `subscribe`, đặt `takeUntilDestroyed` ở cuối pipeline

Có lúc component phải thực hiện side effect có kiểm soát ngoài việc render, như gọi command facade, gửi telemetry hoặc cập nhật một state mà nó sở hữu. Khi ấy có thể subscribe thủ công, nhưng cần dọn cả inner HTTP khi destroy.

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, catchError, of, switchMap } from 'rxjs';
import { CourseApi, type Course } from './course-api';

@Component({
  selector: 'app-search-command-host',
  standalone: true,
  template: '',
})
export class SearchCommandHost {
  private readonly destroyRef = inject(DestroyRef);
  private readonly api = inject(CourseApi);
  private readonly queries = new Subject<string>();

  readonly items = signal<readonly Course[]>([]);

  constructor() {
    this.queries.pipe(
      switchMap(query =>
        this.api.search(query).pipe(
          catchError(() => of<readonly Course[]>([])),
        ),
      ),
      // Hủy outer và inner khi component bị destroy.
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(items => this.items.set(items));
  }

  search(query: string): void {
    this.queries.next(query);
  }
}
```

Ví dụ này dùng `[]` để minh họa hủy/lifecycle, **không phải thiết kế lỗi đầy đủ**: trong ứng dụng cần phân biệt API lỗi với kết quả rỗng như state ở phần 6.

### Bẫy khi đặt `takeUntil` sai vị trí

```ts
// Sai nếu mong dừng cả inner ngay khi stop$ phát:
query$.pipe(
  takeUntil(stop$),
  switchMap(query => api.search(query)),
);

// Đúng cho mục tiêu hủy toàn bộ pipeline:
query$.pipe(
  switchMap(query => api.search(query)),
  takeUntil(stop$),
);
```

Nếu `takeUntil` chỉ làm outer complete **trước** `switchMap`, inner đang chạy có thể được giữ đến khi nó kết thúc. Đặt operator hủy **sau** higher-order operator để hủy cả nhánh đang hoạt động.

Với `takeUntilDestroyed` bên trong constructor có injection context, có thể bỏ tham số `DestroyRef`; truyền `DestroyRef` tường minh thường dễ nhận diện owner và thuận tiện khi code được tái cấu trúc sang method khác.

## 10. `catchError`: lỗi của request mới không được giết luồng query

Một `HttpClient` Observable lỗi sẽ kết thúc subscription HTTP đó. Nếu lỗi lan tới luồng ngoài, màn hình có thể không còn nhận query kế tiếp.

Phản ví dụ:

```ts
const results$ = query$.pipe(
  switchMap(query => api.search(query)),
  // Lỗi được bắt ở cấp toàn pipeline, rồi thay bằng `of([])`.
  catchError(() => of<readonly Course[]>([])),
);
```

Sau khi một request lỗi, `catchError` ở **ngoài** thay phần còn lại bằng Observable `of([])` hữu hạn rồi hoàn thành. Subscriber vào `results$` **không** tiếp tục theo dõi `query$` nữa. Người dùng có thể gõ truy vấn mới nhưng không có GET mới.

Giữ luồng query sống bằng cách xử lý lỗi **trong từng inner**:

```ts
const states$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map((courses): SearchState => ({
        kind: 'success', query, courses,
      })),
      catchError(() => of<SearchState>({
        kind: 'error', query, message: 'Không tải được dữ liệu',
      })),
    ),
  ),
);
```

Một lỗi trở thành **dữ liệu của lượt hiện hành**. Sau đó `switchMap` vẫn có thể nhận query mới.

### Các đường trạng thái độc lập

| Sự kiện | State mới nên là | Có reload tự động? |
| --- | --- | --- |
| Người dùng xóa query | `idle` | Không |
| Bắt đầu nhập query mới | `waiting` | Chỉ sau debounce |
| Bắt đầu HTTP | `loading` | Đang thực hiện |
| HTTP trả `[]` | `success` với `courses: []` | Không |
| HTTP lỗi `500` | `error` | Theo chính sách retry, không coi là `[]` |
| Request A bị hủy bởi B | Không cập nhật UI từ A | B quyết định state mới |
| Component destroy | Không giữ HTTP/timer của component | Không phát state mới cho view đã bị hủy |

Không hiển thị nguyên văn stack trace hoặc dữ liệu nhạy cảm từ lỗi server trong template. Ghi telemetry ở lớp riêng nếu cần, và gắn ngữ cảnh query/request ID mà không thu thập từ khóa nhạy cảm trái mục đích.

## 11. Khi hủy không đủ: request ID để bảo vệ state đa nguồn

`switchMap` bảo vệ thông báo **đi qua chính subscription inner mà nó sở hữu**. Nhưng có những tình huống khác:

- Một thư viện trả Promise hoặc callback không hỗ trợ hủy thực sự.
- Nhiều nguồn khác nhau cùng dispatch thành công/thất bại vào một Store.
- Một refresh thủ công và một luồng tìm kiếm tự động cùng cập nhật state.
- Một action được đưa vào hàng đợi hoặc phát muộn sau khi query đã đổi.

Khi đó cần **guard bằng ID của từng lượt** ngoài cancellation.

### State và action thuần

```ts
interface Course {
  readonly id: string;
  readonly title: string;
}

interface SearchSnapshot {
  readonly requestId: number | null;
  readonly query: string;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly courses: readonly Course[];
  readonly message: string | null;
}

type SearchAction =
  | { readonly type: 'started'; readonly requestId: number; readonly query: string }
  | { readonly type: 'succeeded'; readonly requestId: number; readonly courses: readonly Course[] }
  | { readonly type: 'failed'; readonly requestId: number; readonly message: string }
  | { readonly type: 'cleared' };

const initial: SearchSnapshot = {
  requestId: null,
  query: '',
  status: 'idle',
  courses: [],
  message: null,
};

function reduceSearch(
  previous: SearchSnapshot,
  action: SearchAction,
): SearchSnapshot {
  switch (action.type) {
    case 'cleared':
      return initial;

    case 'started':
      return {
        requestId: action.requestId,
        query: action.query,
        status: 'loading',
        courses: [],
        message: null,
      };

    case 'succeeded':
      if (previous.requestId !== action.requestId) {
        return previous; // Stale response: không thay đổi state.
      }
      return {
        ...previous,
        requestId: null,
        status: 'success',
        courses: action.courses,
        message: null,
      };

    case 'failed':
      if (previous.requestId !== action.requestId) {
        return previous; // Stale failure cũng không được ghi đè.
      }
      return {
        ...previous,
        requestId: null,
        status: 'error',
        message: action.message,
      };
  }
}
```

**Điểm thiết kế:** `requestId` ở đây có ý nghĩa **“request đang chờ”**; khi request thành công nó trở lại `null`. Các action đã hoàn thành có ID cũ vì thế không thể sửa state. Bước `started` cho lượt mới phải được dispatch **trước** khi chờ kết quả của lượt đó.

### Ví dụ timeline với guard

```ts
const afterA = reduceSearch(initial, {
  type: 'started', requestId: 1, query: 'ang',
});

const afterB = reduceSearch(afterA, {
  type: 'started', requestId: 2, query: 'angular',
});

const staleA = reduceSearch(afterB, {
  type: 'succeeded',
  requestId: 1,
  courses: [{ id: 'old', title: 'Cũ' }],
});

console.log(staleA === afterB); // true: không đổi state.

const currentB = reduceSearch(staleA, {
  type: 'succeeded',
  requestId: 2,
  courses: [{ id: 'new', title: 'Đúng' }],
});

console.log(currentB.courses[0].id); // 'new'
```

**Hạn chế:** chỉ so request ID thì **không hủy tài nguyên** của request A. Nếu A vẫn đang chạy, bạn chỉ tránh việc nó ghi đè. Với HTTP GET bằng RxJS, ưu tiên `switchMap` để thực sự unsubscribe A; thêm ID guard khi kiến trúc có **nhiều đường cập nhật state** hoặc nguồn không được quản lý bởi cùng một pipeline.

### Không so sánh chỉ bằng query string

Người dùng có thể tìm `"angular"`, tìm `"rxjs"` rồi **tìm lại `"angular"`**. Response cũ đầu tiên và response mới lần ba có cùng query nhưng là hai lượt khác nhau. So sánh chỉ `query === currentQuery` không đủ phân biệt. Một request ID đơn điệu trong **phạm vi owner** giải quyết tình huống này, miễn không tái sử dụng ID trong khi còn action cũ có thể đến.

## 12. Debounce, retry và thay bộ lọc: ranh giới của “latest”

### 12.1. Khi đổi filter, phải coi đó là truy vấn mới

Đầu vào tìm kiếm có thể gồm nhiều điều kiện:

```ts
interface SearchParams {
  readonly query: string;
  readonly level: 'all' | 'beginner' | 'advanced';
  readonly page: number;
}
```

Cần quyết định một **đại diện truy vấn** từ những trường có ảnh hưởng đến kết quả. Ví dụ:

```ts
const params$ = combineLatest([
  query$,
  level$,
  page$,
]).pipe(
  map(([query, level, page]): SearchParams => ({
    query: query.trim(),
    level,
    page,
  })),
  distinctUntilChanged((a, b) =>
    a.query === b.query &&
    a.level === b.level &&
    a.page === b.page,
  ),
  switchMap(params => api.searchWithParams(params)),
);
```

Khi level hoặc page đổi, nhánh GET trước bị hủy. Nếu chỉ theo dõi query mà bỏ qua filter, UI có thể nhận response của một tổ hợp điều kiện cũ.

Ở snippet này, `combineLatest`, `distinctUntilChanged`, `map`, `switchMap` được import từ `rxjs`, còn `query$`, `level$`, `page$`, `api` do ứng dụng cung cấp. Mỗi nguồn cần phát ít nhất một giá trị để `combineLatest` bắt đầu; nếu là state hiện tại, `BehaviorSubject`, `startWith` hoặc Signal interop có thể cung cấp giá trị ban đầu.

### 12.2. Cùng query nhưng người dùng nhấn “Thử lại”

`distinctUntilChanged()` sẽ bỏ qua giá trị trùng liên tiếp. Vì vậy không nên buộc người dùng sửa query rồi gõ lại mới retry được.

Có thể tách **query thay đổi** và **event retry**:

```ts
import {
  Subject, distinctUntilChanged, map, merge, of, startWith,
  switchMap,
} from 'rxjs';

const retryRequested = new Subject<void>();

const queryChanged$ = queryControl.valueChanges.pipe(
  startWith(queryControl.value),
  map(query => query.trim()),
  distinctUntilChanged(),
);

const retry$ = retryRequested.pipe(
  map(() => queryControl.value.trim()),
);

const searchTriggers$ = merge(queryChanged$, retry$);

// Không đặt distinctUntilChanged() sau merge nếu cần retry cùng query!
const result$ = searchTriggers$.pipe(
  switchMap(query => query
    ? api.search(query)
    : of<readonly Course[]>([])),
);
```

Đây là minh họa phần trigger, chưa chứa state `waiting/error` đầy đủ; hãy đưa `searchTriggers$` vào pipeline có tag như phần 7. Mỗi lần bấm Retry là **một sự kiện mới** dù payload query giống nhau.

### 12.3. `debounceTime` vs `distinctUntilChanged`

- `debounceTime(250)` dựa vào **thời gian im lặng** giữa các event.
- `distinctUntilChanged()` dựa vào **giá trị liền trước đã đi qua operator**.
- Hai cơ chế không thay thế lẫn nhau.
- Nếu `distinctUntilChanged` nằm **trước** `switchMap`, cùng query sẽ không tạo HTTP mới; retry phải được biểu diễn riêng.
- Nếu debounce nằm **trước** `switchMap`, cancellation của HTTP cũ bị trì hoãn như phần 5.

## 13. Test với `TestScheduler`: chứng minh unsubscribe đúng frame

Marble testing là cách trực tiếp kiểm tra **khi nào** một inner Observable được đăng ký và hủy, thay vì chỉ so output cuối.

Các helper của `TestScheduler.run(...)`:

| Helper | Dùng để làm gì? |
| --- | --- |
| `hot(...)` | Mô phỏng nguồn event phát độc lập subscription, như query của người dùng |
| `cold(...)` | Mô phỏng request bắt đầu phát từ lúc được subscribe |
| `expectObservable(...)` | Kiểm tra thông báo `next/complete/error` ở thời điểm ảo |
| `expectSubscriptions(...)` | Kiểm tra khoảng subscribe/unsubscribe của nguồn hoặc inner |

### 13.1. Test `switchMap` hủy request A khi B tới

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('bị query B thay thế thì request A unsubscribe tại frame B', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    // A: frame 0; B: frame 4; outer complete: frame 11.
    const queries$ = hot('a---b------|', {
      a: 'A',
      b: 'B',
    });

    // Request cần 6 frame mới phát rồi complete frame 7.
    const requestA$ = cold('------x|', { x: 'result A' });
    const requestB$ = cold('------y|', { y: 'result B' });

    const results$ = queries$.pipe(
      switchMap(query =>
        query === 'A' ? requestA$ : requestB$,
      ),
    );

    // Kết quả A dự định phát ở frame 6, nhưng đã bị hủy frame 4.
    // B bắt đầu frame 4, phát frame 10 và hoàn thành frame 11.
    expectObservable(results$).toBe('----------y|', {
      y: 'result B',
    });

    // Assertion về vòng đời; chỉ kiểm tra output sẽ bỏ sót điều này.
    expectSubscriptions(requestA$.subscriptions).toBe('^---!');
    expectSubscriptions(requestB$.subscriptions).toBe('----^------!');
  });
});
```

Điểm cốt lõi:

```text
frame        0 1 2 3 4 5 6 7 8 9 10 11
query$       A       B             |
request A    ^-------!   (không có x)
request B            ^-----------y  !
result$                             y  |
```

Ký hiệu `^` là subscribe, `!` là unsubscribe/teardown. `expectSubscriptions` chứng minh đúng thời điểm dừng inner A; một cách chỉ lọc kết quả A theo ID nhưng không hủy request sẽ không đáp ứng assertion này.

### 13.2. Test `debounceTime` đặt trước `switchMap` khác mẫu hủy ngay

Ý tưởng cho một test bổ sung:

1. Cho HTTP A bắt đầu ở frame 0 và dự kiến phát ở frame 3.
2. Query B xuất hiện ở frame 1.
3. Với `debounceTime(5)` **trước** `switchMap`, B chỉ đến `switchMap` ở frame 6, nên A vẫn được nhận ở frame 3.
4. Với `switchMap(query => timer(5).pipe(...))`, khi B xuất hiện frame 1, nhánh A bị hủy **ngay frame 1** dù B chưa gửi HTTP.
5. Dùng `expectSubscriptions` để chứng minh hai thời điểm hủy khác nhau.

Khi viết test cụ thể, lưu ý yêu cầu “A đã được khởi động tại frame 0” và “debounce upstream” có thể mâu thuẫn nếu dùng cùng một nguồn từ đầu. Có thể bắt đầu A qua một phát nguồn trước khoảng thời gian test hoặc dùng `startWith`/warm-up để làm rõ rằng **A đã active trước khi B tới**. Mục tiêu là so sánh đúng hai kịch bản, không giả lập một request chưa từng được subscribe.

## 14. `HttpTestingController`: kiểm tra HTTP cũ thật sự bị cancel

Marble test chứng minh quy tắc operator; `HttpTestingController` kiểm tra integration với Angular `HttpClient` và subscription của component.

### 14.1. Test không debounce: truy vấn B hủy HTTP A ngay

Để cô lập cơ chế cancellation, ta dùng một host đơn giản không có timer.

```ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TestBed } from '@angular/core/testing';
import { Subject, catchError, map, of, switchMap } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type SearchResult =
  | { readonly kind: 'idle' }
  | { readonly kind: 'success'; readonly query: string; readonly courses: readonly Course[] }
  | { readonly kind: 'error'; readonly query: string };

@Component({
  selector: 'app-search-test-host',
  standalone: true,
  template: '',
})
class SearchTestHost {
  private readonly http = inject(HttpClient);
  readonly queries = new Subject<string>();

  private readonly results$ = this.queries.pipe(
    switchMap(query =>
      this.http.get<readonly Course[]>('/api/courses', {
        params: { q: query },
      }).pipe(
        map((courses): SearchResult => ({
          kind: 'success', query, courses,
        })),
        catchError(() => of<SearchResult>({ kind: 'error', query })),
      ),
    ),
  );

  readonly state = toSignal(this.results$, {
    initialValue: { kind: 'idle' } as SearchResult,
  });
}

it('hủy request A ngay khi B tới; chỉ nhận kết quả B', () => {
  TestBed.configureTestingModule({
    imports: [SearchTestHost],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const httpMock = TestBed.inject(HttpTestingController);
  const fixture = TestBed.createComponent(SearchTestHost);
  const host = fixture.componentInstance;

  host.queries.next('ang');
  const requestA = httpMock.expectOne(request =>
    request.url === '/api/courses'
    && request.params.get('q') === 'ang',
  );

  expect(requestA.cancelled).toBeFalse();

  host.queries.next('angular');

  // Assertion lifecycle: A đã bị unsubscribe, không chỉ bị ẩn kết quả.
  expect(requestA.cancelled).toBeTrue();

  const requestB = httpMock.expectOne(request =>
    request.url === '/api/courses'
    && request.params.get('q') === 'angular',
  );

  requestB.flush([{ id: 'B', title: 'Angular nâng cao' }]);

  const current = host.state();
  expect(current.kind).toBe('success');

  if (current.kind === 'success') {
    expect(current.query).toBe('angular');
    expect(current.courses.map(course => course.id)).toEqual(['B']);
  }

  fixture.destroy();
  httpMock.verify();
});
```

Có **hai loại assertion**:

- `requestA.cancelled === true`: subscription HTTP A đã bị hủy do `switchMap`.
- `host.state().query === 'angular'`: UI chỉ giữ dữ liệu của truy vấn B.

Không cần và không nên cố `requestA.flush(...)` **sau khi đã hủy** chỉ để chứng minh kết quả cũ sẽ bị bỏ qua. Với request đã hủy, test nên tập trung xác nhận `cancelled`.

### 14.2. Test dọn request khi component destroy

Dùng lại `SearchTestHost`:

```ts
it('destroy component làm request đang chạy bị hủy', () => {
  TestBed.configureTestingModule({
    imports: [SearchTestHost],
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });

  const httpMock = TestBed.inject(HttpTestingController);
  const fixture = TestBed.createComponent(SearchTestHost);

  fixture.componentInstance.queries.next('rxjs');
  const request = httpMock.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'rxjs',
  );

  expect(request.cancelled).toBeFalse();

  fixture.destroy();

  // toSignal tự teardown theo vòng đời component.
  expect(request.cancelled).toBeTrue();
  httpMock.verify();
});
```

Nếu chỉ kiểm tra “không thấy text mới sau destroy”, bài test vẫn có thể pass khi request không được cleanup. `TestRequest.cancelled` chứng minh **subscription HTTP được giải phóng**.

### 14.3. Test lỗi rồi truy vấn tiếp vẫn sống

```ts
it('lỗi A không làm chết luồng query, B vẫn tạo HTTP mới', () => {
  TestBed.configureTestingModule({
    imports: [SearchTestHost],
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });

  const mock = TestBed.inject(HttpTestingController);
  const fixture = TestBed.createComponent(SearchTestHost);
  const host = fixture.componentInstance;

  host.queries.next('ang');
  const first = mock.expectOne(req =>
    req.params.get('q') === 'ang',
  );

  first.flush(
    { message: 'Server unavailable' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  expect(host.state().kind).toBe('error');

  host.queries.next('angular');
  const second = mock.expectOne(req =>
    req.params.get('q') === 'angular',
  );
  second.flush([{ id: 'A', title: 'Angular' }]);

  expect(host.state().kind).toBe('success');

  fixture.destroy();
  mock.verify();
});
```

`catchError` nằm trong từng inner nên request lỗi không kết thúc subscription của `queries` và không ngăn B bắt đầu.

## 15. Test pipeline có timer 250 ms mà không chờ mạng thật

Component đầy đủ ở phần 7 có `timer(250)`. Để test, cần một bộ điều khiển thời gian có khả năng tiến clock ảo. Trong dự án Angular dùng **Zone.js testing**, có thể dùng `fakeAsync`/`tick`; môi trường zoneless nên cân nhắc `TestScheduler` hoặc cơ chế kiểm soát thời gian tương thích cấu hình test.

### Kịch bản với `fakeAsync` trong môi trường hỗ trợ Zone.js

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';

it('hủy HTTP đang chạy trước khi chờ debounce của query mới', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CourseSearchComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });

  const fixture = TestBed.createComponent(CourseSearchComponent);
  const component = fixture.componentInstance;
  const mock = TestBed.inject(HttpTestingController);

  component.queryControl.setValue('ang');
  expect(component.state().kind).toBe('waiting');

  tick(250);
  const requestA = mock.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'ang',
  );
  expect(component.state().kind).toBe('loading');

  // Ngay khi query B đến, A phải bị hủy — KHÔNG chờ thêm 250 ms.
  component.queryControl.setValue('angular');
  expect(requestA.cancelled).toBeTrue();
  expect(component.state().kind).toBe('waiting');

  // B chưa gửi HTTP cho tới khi timer B kết thúc.
  mock.expectNone(req =>
    req.url === '/api/courses' && req.params.get('q') === 'angular',
  );

  tick(250);

  const requestB = mock.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'angular',
  );
  requestB.flush([{ id: 'B', title: 'Angular nâng cao' }]);

  expect(component.state().kind).toBe('success');
  expect(component.resultCount()).toBe(1);

  fixture.destroy();
  mock.verify();
}));
```

Test này bắt ba sự kiện riêng:

1. `ang` đã thật sự gửi HTTP sau 250 ms.
2. `angular` đến **hủy ngay HTTP A**, dù B vẫn đang đợi timer.
3. Sau 250 ms tiếp theo, HTTP B mới được tạo và có thể hoàn thành.

Nếu test chỉ `tick(500)` rồi kiểm tra danh sách, nó có thể bỏ qua lỗi cancellation của request A. Do đó, assertion **ở chính thời điểm input B tới** là giá trị cốt lõi.

### Các test phụ nên có

- Query rỗng ngay lúc khởi tạo **không gửi request**.
- Query đổi trước khi đủ 250 ms: timer cũ bị hủy và không gửi HTTP A.
- `GET` trả `[]`: state `success` với mảng rỗng, không phải `error`.
- `GET` lỗi: state `error`, sau đó query khác vẫn tìm được.
- Component destroy trước khi timer hết: không gửi GET.
- Component destroy khi GET đang chờ: `TestRequest.cancelled === true`.

## 16. `shareReplay`, cache và nguy cơ gửi nhiều request ngoài ý muốn

Khi hai consumer đọc **cùng một pipeline HTTP lạnh** bằng hai subscription riêng, có thể có hai request. Chẳng hạn:

```ts
const response$ = http.get<readonly Course[]>('/api/courses');

response$.subscribe();
response$.subscribe();
// Thông thường là hai GET độc lập.
```

Với `toSignal` ở phần 7, tạo **một Signal** rồi dùng nhiều `computed` và template sẽ không tự phát sinh subscriber mới vào HTTP.

Nếu một facade cần công khai Observable cho nhiều consumer, cân nhắc:

```ts
import { shareReplay } from 'rxjs';

// Thuộc tính của một facade duy nhất.
readonly vm$ = this.searchStateSource$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`searchStateSource$` là Observable trạng thái được định nghĩa một lần. `shareReplay` cho các subscriber dùng chung một upstream, nhận lại state gần nhất và dọn upstream khi consumer cuối rời trong lúc nguồn còn chạy.

**Những giới hạn:**

- Nếu `createSearch$()` trả một Observable mới ở **mỗi lời gọi**, thêm `shareReplay` bên trong hàm không tự chia sẻ giữa các lần gọi.
- Nếu source là HTTP đã complete thành công, `shareReplay` có thể giữ kết quả cache cho subscriber muộn; chính sách refresh/invalidation cần được định nghĩa riêng.
- `tap(...)` **trước** điểm share chạy theo upstream; `tap(...)` **sau** điểm share chạy theo consumer, có thể log nhiều lần.
- Không dùng `shareReplay` như một cơ chế đảm bảo không bao giờ có request cũ: **nó không thay thế `switchMap`**.

### Cache theo từ khóa có thể tạo ra một loại stale khác

Một cache key chỉ dựa vào `query` mà bỏ qua filter/page/language có thể trả sai tập dữ liệu. Cache có thời gian sống quá dài có thể trả thông tin cũ dù request nào cũng được hủy đúng.

Hãy phân biệt:

- **Stale do race:** response cũ ghi đè truy vấn mới.
- **Stale do cache:** truy vấn đúng nhưng dữ liệu lưu lại đã hết hạn.
- **Stale do state:** loading/error chưa làm sạch hoặc gắn nhãn dữ liệu cũ.

Mỗi loại cần một cơ chế kiểm soát riêng.

## 17. Tích hợp Signals, `httpResource` và NgRx

### 17.1. `httpResource` phản ứng với tham số Signal

Nếu ứng dụng đã dùng API `httpResource` trong phiên bản Angular hỗ trợ, có thể mô hình hóa nguồn GET phụ thuộc Signal query:

```ts
import { httpResource } from '@angular/common/http';
import { Component, signal } from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
}

@Component({
  selector: 'app-resource-search',
  standalone: true,
  template: `
    @if (courses.isLoading()) {
      <p>Đang tải...</p>
    }

    @if (courses.error()) {
      <p role="alert">Không tìm được dữ liệu.</p>
    }

    @if (courses.hasValue()) {
      <ul>
        @for (course of courses.value(); track course.id) {
          <li>{{ course.title }}</li>
        }
      </ul>
    }
  `,
})
export class ResourceSearchComponent {
  readonly query = signal('');

  readonly courses = httpResource<readonly Course[]>(() => {
    const value = this.query().trim();

    // Không gửi request khi query rỗng.
    return value
      ? { url: '/api/courses', params: { q: value } }
      : undefined;
  });

  changeQuery(query: string): void {
    this.query.set(query);
  }
}
```

`httpResource` quản lý các lượt **đọc dữ liệu** theo tham số phản ứng; khi tham số thay đổi, request cũ không còn là nguồn dữ liệu đang được theo dõi và request mới được thực hiện theo lifecycle resource. Nó có API `isLoading()`, `error()`, `hasValue()`, `value()` và `reload()`.

Lưu ý:

- `httpResource` là công cụ **đọc**. Không đặt `POST/PATCH` vào request/loader phản ứng để tạo mutation từ các lần thay query.
- Một Signal có thể **gom nhiều lần set đồng bộ** trước khi cơ chế phản ứng ổn định. Nếu cần xử lý từng ký tự hoặc từng event, luồng `FormControl.valueChanges` bên RxJS có ngữ nghĩa sự kiện rõ hơn.
- Để debounce theo đúng yêu cầu “hủy cũ ngay khi input đổi”, phải kiểm tra kỹ chính sách thời gian/parameter update. Không mặc định `debounceTime → toSignal → httpResource` hủy HTTP ngay khi người dùng gõ, vì Signal query đã debounce **chưa đổi** trong khoảng chờ.
- Với ứng dụng đang dùng API Angular phiên bản cũ hơn, hãy kiểm tra khả năng hỗ trợ `httpResource` và chữ ký API theo phiên bản dự án.

### 17.2. NgRx Effect cho tìm kiếm

NgRx cũng áp dụng nguyên lý tương tự. Một Effect lắng nghe action thay đổi truy vấn và dùng `switchMap` cho GET:

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';

import { CourseApi } from './course-api';
import { catalogActions } from './catalog.actions';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CourseApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(catalogActions.searchRequested),
      switchMap(({ query }) =>
        this.api.search(query).pipe(
          map(courses =>
            catalogActions.searchSucceeded({ query, courses }),
          ),
          catchError(() =>
            of(catalogActions.searchFailed({ query })),
          ),
        ),
      ),
    ),
  );
}
```

Ở đây `catalogActions` là nhóm action được định nghĩa ở feature, `CourseApi.search` trả Observable HTTP. Effect không tự `subscribe`: NgRx quản lý subscription của Effect theo vòng đời Effects runtime.

Nếu cần hủy request **ngay khi** action `searchRequested` mới đến nhưng chỉ bắt đầu GET sau 250 ms, áp dụng cùng mẫu `switchMap` ngoài + `timer(250)` trong inner thay vì đặt debounce upstream làm trì hoãn cancellation.

**Một nguồn chân lý:** Nếu Store giữ danh sách tìm kiếm, component nên đọc selector hoặc Signal từ Store; không tạo một `BehaviorSubject` độc lập khác tự cập nhật từ cùng HTTP nếu không có chính sách sở hữu rõ ràng.

### 17.3. Signal hiển thị không phải lịch sử mọi response

`toSignal(results$)` giữ **giá trị mới nhất**. `computed` hoặc `effect` không bảo đảm chạy một lần cho **mọi lần `next` đồng bộ**. Nếu muốn đo từng request A/B thành công/hủy hay logging request lifecycle, làm ở RxJS/Effect với context của request, không dùng Signal snapshot làm bộ đếm mọi sự kiện.

## 18. Chẩn đoán lỗi thực tế và checklist trước khi merge

Khi UI bất ngờ hiển thị dữ liệu của query cũ, kiểm tra theo thứ tự:

1. **Nguồn truy vấn là gì?** `FormControl.valueChanges`, `Subject`, Signal interop hay action NgRx? Query mới có thật sự được phát không?
2. **Có nhiều subscription độc lập không?** Có một callback `subscribe` cũ vẫn gọi `.set()` ngoài pipeline `switchMap` mới?
3. **Operator nào đang flatten HTTP?** `mergeMap`, `concatMap`, `exhaustMap` có được dùng thay `switchMap` không?
4. **Có debounce upstream không?** Query đã đổi trong UI nhưng `switchMap` chưa nhận vì `debounceTime` vẫn đang chờ?
5. **Có gắn nhãn state đúng query không?** Một kết quả cũ được giữ làm “previous results” có bị trình bày như “current results”?
6. **Lỗi HTTP được xử lý ở đâu?** `catchError` ngoài cùng có làm chết stream sau request lỗi đầu?
7. **Resource có owner không?** Component destroy có hủy timer và HTTP đang hoạt động?
8. **Có request ID guard khi cần không?** Nhiều nguồn cùng cập nhật state hoặc Promise không thể hủy có vượt ngoài quyền sở hữu của `switchMap`?
9. **`distinctUntilChanged` có chặn retry cùng query không?** Nút thử lại có event riêng?
10. **Có cache/read model khác?** `shareReplay`, HTTP cache, Store selector hoặc state copied ở component có giữ snapshot hết hạn?
11. **Test có xác nhận unsubscribe thật không?** `expectSubscriptions` hoặc `TestRequest.cancelled`?
12. **Có nhầm GET với mutation không?** `switchMap` phù hợp với tìm kiếm đọc; hủy một lệnh ghi không bảo đảm rollback trên server.

### Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/sửa |
| --- | --- | --- |
| Kết quả `"ang"` xuất hiện sau `"angular"` | Hai HTTP độc lập cùng cập nhật state | Gom vào `query$.pipe(switchMap(...))` |
| Bản cũ lóe lên trong 250 ms chờ B | `debounceTime` đứng trước `switchMap` | Đưa timer vào inner của `switchMap` ngoài |
| Một lần HTTP lỗi, nhập lại không hoạt động | `catchError` ở ngoài toàn pipeline | Bắt lỗi trong inner HTTP |
| Click Retry cùng query không gửi GET | `distinctUntilChanged` đã lọc | Retry event riêng sau nhánh distinct |
| Component destroy vẫn còn GET | Subscription tự quản thiếu cleanup | `takeUntilDestroyed` cuối pipeline hoặc `toSignal` |
| Hai widget tạo hai GET cùng URL | Observable HTTP lạnh có 2 subscriber | Một Signal chung hoặc `shareReplay` đúng scope |
| GET không thấy nhưng UI vẫn hiện dữ liệu cũ | State giữ kết quả gần nhất | Gắn nhãn “kết quả trước”, phát `waiting/loading` kịp lúc |
| Kết quả cuối đúng nhưng server vẫn xử lý A | Chỉ kiểm request ID, không unsubscribe | `switchMap`, kiểm `TestRequest.cancelled` |
| Filter đổi mà kết quả sai | Bộ khóa query thiếu filter/page | Tạo params đầy đủ, compare theo các field có ý nghĩa |
| Thao tác ghi bị bỏ qua/không rõ kết quả | Dùng `switchMap` cho POST/PATCH | Thiết kế command, retry/idempotency và concurrency riêng |

### Checklist kiểm thử tối thiểu

- [ ] Query B đến khi A đang chạy → HTTP A bị hủy **ngay thời điểm B đến**.
- [ ] A không bao giờ ghi đè state B sau khi B đã là truy vấn hiện hành.
- [ ] Query đổi trong khoảng chờ → timer cũ bị hủy và không gửi HTTP không cần thiết.
- [ ] Query rỗng → `idle`, không gửi GET.
- [ ] HTTP trả `[]` → `success`, không bị nhầm là error.
- [ ] HTTP lỗi → `error`, query tiếp theo vẫn hoạt động.
- [ ] Component destroy → subscription đang chạy bị teardown.
- [ ] Không tạo nhiều HTTP do nhiều lần `toSignal`/`AsyncPipe` ngoài ý định.
- [ ] Có retry event khi query giống hệt lần trước.
- [ ] Nếu dùng ID guard, stale success **và** stale error đều là no-op.
- [ ] Nếu có filter/page, request mới được xác định bằng **toàn bộ params**.
- [ ] Nếu có cache, đã định nghĩa lúc nào nó được invalidated.

## 19. Bài tập thực hành: tìm kiếm khóa học khi mạng trả lời đảo thứ tự

Một màn hình có:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
}

type Query = string;
```

Các tình huống **độc lập**, không được cộng dồn thời gian giữa các tình huống:

| Trường hợp | Input và HTTP | Yêu cầu kiểm chứng |
| --- | --- | --- |
| A | `"ang"` ở t=0, `"angular"` ở t=100; A trả t=450, B trả t=250 | UI cuối chỉ giữ B |
| B | A đã gửi trước đó; B xuất hiện tại t=100 nhưng chờ debounce 250 ms; A trả t=200 | Nếu muốn hủy ngay, không được nhận A sau t=100 |
| C | Query `"angular"` → HTTP `500`; sau đó nhập `"rxjs"` → HTTP `200` | Luồng input vẫn sống, UI sau cùng là kết quả RxJS |
| D | Người dùng xóa query khi HTTP A đang chờ | HTTP A bị unsubscribe, state `idle` |
| E | Component bị destroy khi GET đang chạy | `TestRequest.cancelled === true` |
| F | `"angular"` → `"rxjs"` → `"angular"` | Request đầu và cuối không được nhầm vì cùng query string |
| G | Query thay trước khi đủ 250 ms | Timer cũ bị hủy, không gửi request cho query đã bị thay |
| H | Nhiều component dùng cùng `vm$` | Không gửi duplicate HTTP ngoài ý muốn |

### Yêu cầu

1. Vẽ timeline cho trường hợp A và giải thích tại sao request được gửi trước có thể hoàn thành sau.
2. Viết `query$.pipe(switchMap(query => api.search(query)))`. Nêu chính xác khi nào A bị unsubscribe.
3. Giải thích vì sao `debounceTime(250)` trước `switchMap` chưa đáp ứng yêu cầu B.
4. Viết pipeline `switchMap(query => concat(of(waiting), timer(250).pipe(...HTTP...)))` để vừa hủy ngay vừa giảm GET.
5. Tạo `SearchState` có tag `idle/waiting/loading/success/error`, phân biệt kết quả rỗng thật và lỗi.
6. Dùng Reactive Forms và `toSignal` để hiển thị `state()` trong Angular, tránh tự subscribe chỉ để render.
7. Viết `TestScheduler` test có `expectSubscriptions` chứng minh A bị hủy khi B tới.
8. Viết `HttpTestingController` test: tạo A, phát B, assert `requestA.cancelled`, sau đó `flush` B và kiểm tra state.
9. Viết test error 500 rồi retry hoặc query mới và xác nhận stream không bị complete.
10. Nếu nguồn là Promise không thể hủy, đề xuất `requestId` guard để stale success/error không ghi state.
11. Khi chuyển trang, mô tả owner subscription và phương án teardown.
12. Nếu dùng NgRx, đặt `switchMap` ở Effect và data state ở reducer/selector thế nào để không tạo hai nguồn chân lý?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Thứ tự bắt đầu không đảm bảo thứ tự kết thúc. Nếu mỗi `subscribe` tự `.set()` cùng state, callback A trả muộn có thể ghi đè B.
2. `switchMap` unsubscribe A **khi query B được phát vào chính operator**. Không cần chờ response A.
3. Trong thời gian debounce, B chưa tới `switchMap`, nên A vẫn có thể phát; đưa timer vào inner để outer nhận query B ngay.
4. `switchMap` ngoài hủy toàn bộ nhánh A; `timer(250)` bên trong đợi đủ thời gian mới tạo HTTP B.
5. `success + []` là kết quả hợp lệ; `error` có message riêng; `waiting/loading` không hiển thị kết quả cũ như kết quả mới.
6. `toSignal` đăng ký một lần theo vòng đời component. `computed` đọc snapshot mới nhất mà không tạo thêm HTTP.
7. Với A frame 0, B frame 4, inner A dự kiến phát frame 6: `expectSubscriptions(requestA.subscriptions).toBe('^---!')`.
8. `requestA.cancelled === true` chứng minh teardown; `state().query === 'angular'` chứng minh dữ liệu của B.
9. `catchError` phải ở inner HTTP để lỗi không làm chết outer query stream.
10. Tạo ID tăng dần ở lớp điều phối; `requestId` của response khác ID đang chờ thì reducer trả `previous`.
11. `toSignal` hoặc `AsyncPipe` có cleanup tự động theo owner; manual `subscribe` cần `takeUntilDestroyed`/teardown tương đương.
12. Effect xử lý HTTP, action `searchSucceeded/searchFailed` cập nhật Store qua reducer; component đọc selector/Signal từ Store.

</details>

## Ghi nhớ

**Ngăn phản hồi cũ ghi đè kết quả mới đòi hỏi cả tính đúng dữ liệu lẫn quản lý subscription.** Với HTTP tìm kiếm trong Angular, `switchMap` thường là lựa chọn chính: query mới hủy inner request cũ và chỉ chuyển kết quả từ request đang hiệu lực. Nếu yêu cầu **hủy ngay khi người dùng gõ**, đừng để `debounceTime` đứng trước `switchMap` làm trì hoãn việc này; hãy đưa khoảng chờ vào nhánh inner. `catchError` nên nằm trong từng request, state nên phân biệt `idle/waiting/loading/success/error`, và subscription phải có owner theo vòng đời component. Khi nguồn không thể hủy hoặc nhiều nguồn cùng cập nhật state, **request ID guard** bổ sung khả năng từ chối stale result, nhưng **không thay thế hủy HTTP**. Hãy kiểm thử đồng thời **output**, **`TestRequest.cancelled`** và **`expectSubscriptions`**.

## Tham khảo

- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): `HttpClient` Observable, subscription, request cancellation và lỗi HTTP.
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing): `HttpTestingController`, `TestRequest.cancelled` và cách kiểm tra request.
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable`, injection context và cleanup.
- [Angular — Reactive data fetching with httpResource](https://angular.dev/guide/http/http-resource): tài nguyên GET phản ứng theo tham số Signal.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): thay inner Observable và unsubscribe khi nguồn ngoài phát mới.
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler): thời gian ảo và kiểm thử marble.
