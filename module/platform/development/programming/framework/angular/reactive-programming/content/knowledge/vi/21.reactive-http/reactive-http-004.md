# Hủy đăng ký HttpClient và kiểm tra giới hạn hủy ở nguồn hoặc máy chủ

Người dùng đang tìm khóa học “Angular”. Trước khi yêu cầu tìm kiếm trả về, họ đổi từ khóa thành “RxJS”. Giao diện phải hiển thị kết quả của **từ khóa mới nhất**, không bị kết quả cũ ghi đè. Trong Angular, cách thường gặp là dùng `switchMap` để unsubscribe HTTP request cũ. Nhưng liệu unsubscribe có bảo đảm request **không đến máy chủ**, máy chủ **ngừng tính toán**, hoặc một lệnh **POST đã được hoàn tác**?

**Không.** Chúng ta phải phân biệt việc consumer ngừng nhận notification, hủy hoạt động truyền tải ở client, khả năng hủy của nguồn dữ liệu, và trạng thái thực tế của công việc ở máy chủ. Đây là trọng tâm của bài học **“Hủy đăng ký HttpClient và kiểm tra giới hạn hủy ở nguồn hoặc máy chủ”**, thuộc chương **HTTP phản ứng** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung vào **Angular Signals, RxJS và NgRx** để tổ chức state và event stream, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vòng đời `HttpClient` Observable: cold, subscribe, `next`, `complete`, `error`, `unsubscribe` và teardown.
2. Phân biệt **unsubscribe**, **abort transport**, **dừng công việc backend** và **hoàn tác nghiệp vụ**.
3. Dùng `switchMap`, `AsyncPipe`, `toSignal`, `takeUntilDestroyed` và `takeUntil` để hủy đúng lúc, đúng chủ sở hữu.
4. Hiểu vì sao `debounceTime` đặt trước `switchMap` có thể trì hoãn việc hủy một request cũ.
5. Giải thích cách `shareReplay` và interceptor/cache thay đổi vòng đời một subscription, đặc biệt `refCount`.
6. Nhận biết giới hạn của Promise/SDK không hỗ trợ abort và dùng request ID/generation guard tại điểm ghi.
7. Xây ví dụ Angular `OnPush` bảo toàn trạng thái tìm kiếm mới nhất, phân biệt lỗi với hủy hợp lệ.
8. Viết test với `HttpTestingController` xác nhận client cancellation, đồng thời xác định cần log/test gì ở máy chủ để **không khẳng định quá mức**.

## 1. Bốn tầng hủy: một lệnh unsubscribe không kiểm soát được tất cả

Hãy nhìn toàn bộ đường đi:

~~~mermaid
flowchart LR
    UI["Component / AsyncPipe / toSignal"]
    SUB["RxJS Subscription"]
    CLIENT["HttpClient backend XHR / Fetch"]
    NET["Network / proxy"]
    SERVER["Server handler"]
    DB["DB / queue / external SDK"]
    UI --> SUB
    SUB --> CLIENT
    CLIENT --> NET
    NET --> SERVER
    SERVER --> DB
    SUB -. "unsubscribe" .-> UI
    CLIENT -. "abort phía client nếu hỗ trợ" .-> NET
    NET -. "tín hiệu đóng kết nối (có thể)" .-> SERVER
    SERVER -. "chỉ hủy nếu chủ động hỗ trợ" .-> DB
~~~

| Tầng | Unsubscribe có thể bảo đảm điều gì? | **Không** tự bảo đảm điều gì? |
| --- | --- | --- |
| **Consumer RxJS** | Subscriber đã đóng không tiếp tục nhận `next` mới từ subscription đó | Công việc bên ngoài Observable đã dừng |
| **Angular HttpClient / client transport** | Với request do `HttpClient` thực sự sở hữu, teardown thường gọi abort ở XHR hoặc `AbortController` ở Fetch backend | Request chưa tới máy chủ; server chưa đọc body; server chưa xử lý |
| **Network/proxy** | Kết nối phía client có thể bị đóng, stream có thể bị cắt | Proxy đã chuyển tín hiệu hủy tới tất cả downstream |
| **Server handler** | Có thể biết client ngắt kết nối nếu framework/protocol thông báo | Handler tự dừng, DB query tự dừng, transaction tự rollback |
| **DB/queue/payment/external service** | Có thể hỗ trợ cancellation riêng theo API của nó | Thao tác đã commit được hoàn tác chỉ vì người dùng rời màn hình |

Ba tuyên bố sau **không tương đương**:

1. “Giao diện không nhận kết quả cũ” — có thể kiểm thử bằng RxJS và state UI.
2. “HTTP client đã hủy request cũ” — có thể kiểm thử subscription/abort và request phía client.
3. “Máy chủ không xử lý hoặc đã hoàn tác request cũ” — cần **bằng chứng server-side** riêng, không suy ra từ hai kết quả trên.

### Timeline minh họa

~~~text
t0: UI subscribe GET /api/courses?q=angular
t1: Client đã gửi request tới reverse proxy/server
t2: Người dùng gõ "rxjs"; switchMap unsubscribe GET angular
t3: Angular hủy request phía client; UI không chờ kết quả angular
t4: Server có thể vẫn đang tính kết quả angular
t5: Client subscribe GET /api/courses?q=rxjs
t6: Server trả kết quả mới, UI hiện kết quả rxjs
~~~

Ở `t4`, backend có thể dừng sớm **nếu** được viết để nhận và truyền tín hiệu hủy. Nó cũng có thể tiếp tục chạy đến hết. Vì vậy, câu đúng là: **unsubscribe bảo vệ consumer và thường tiết kiệm tài nguyên client, nhưng không phải hợp đồng hoàn tác công việc backend**.

## 2. HttpClient Observable là cold: subscribe bắt đầu công việc

Khi gọi `http.get(...)`, Angular thường trả về **cold Observable**. Chỉ tạo biến Observable chưa gửi request; **subscribe** hoặc một consumer tương đương sẽ bắt đầu request.

~~~typescript
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';

interface Course {
  readonly id: number;
  readonly title: string;
}

@Injectable({ providedIn: 'root' })
export class CoursesApi {
  private readonly http = inject(HttpClient);

  search(query: string) {
    // Chỉ tạo Observable; request sẽ bắt đầu lúc được subscribe.
    return this.http.get<readonly Course[]>('/api/courses', {
      params: { q: query }
    });
  }
}
~~~

~~~typescript
// Trong component/service đã inject CoursesApi:
const request$ = api.search('angular');
// Chưa subscribe → chưa có HTTP GET từ riêng request$ này.

const subscription = request$.subscribe({
  next: courses => console.log(courses.length),
  error: error => console.error(error),
  complete: () => console.log('HTTP Observable hoàn tất')
});

// Nếu request đang chạy và owner không còn cần:
subscription.unsubscribe();
~~~

Với một request `HttpClient.get` thông thường:

- Mỗi **subscription độc lập** vào cold HTTP Observable có thể phát sinh một HTTP request riêng.
- Khi phản hồi kết thúc thành công, Observable phát response rồi `complete`; khi gặp lỗi, phát `error`.
- Khi unsubscribe **trước khi hoàn tất**, teardown của HttpClient có thể abort công việc client còn đang chạy.
- Nếu HTTP đã complete rồi, gọi `unsubscribe()` sau đó không có nghĩa “hủy một request đang chạy” — công việc đã hoàn tất.

**Ngoại lệ quan trọng:** interceptor, cache hoặc `shareReplay` có thể chia sẻ producer, trả dữ liệu từ cache hoặc dùng một Observable khác. Lúc đó không được kết luận “một subscribe = một GET” chỉ dựa vào kiểu `Observable`; phải xem nguồn thực tế và cách chia sẻ.

### Vì sao HttpClient thường có khả năng hủy truyền tải?

Angular HttpClient có các HTTP backend khác nhau:

- Với **XHR backend**, cleanup có thể gọi `XMLHttpRequest.abort()` cho request còn mở.
- Với **Fetch backend** (ví dụ cấu hình `provideHttpClient(withFetch())`), việc hủy có thể đi qua `AbortController`/`AbortSignal`.

Đây là khả năng hủy **của transport client do HttpClient điều khiển**. Không phải mọi Observable tạo bằng `new Observable(...)` hoặc mọi wrapper SDK đều có teardown thực sự. Cũng không nên lẫn cơ chế `abortSignal` của Angular Resource `loader` với cấu hình `HttpClient.get`; các API này có hợp đồng riêng.

## 3. subscribe, complete, error và unsubscribe khác nhau thế nào?

~~~mermaid
stateDiagram-v2
    [*] --> NotSubscribed
    NotSubscribed --> Active: subscribe()
    Active --> Completed: next + complete
    Active --> Errored: error
    Active --> Unsubscribed: unsubscribe
    Completed --> [*]
    Errored --> [*]
    Unsubscribed --> [*]
~~~

| Trường hợp | Observer nhận gì? | Teardown? | Diễn giải |
| --- | --- | --- | --- |
| HTTP thành công | `next(response)` rồi `complete` | Có, khi kết thúc subscription | Đã có kết quả HTTP |
| HTTP lỗi | `error(HttpErrorResponse)` | Có | Request thất bại theo kênh lỗi |
| Unsubscribe khi HTTP còn pending | **Không cần** nhận `complete` hoặc `error` | Có, với upstream được kết nối đúng | Consumer chủ động ngừng nhận |
| Unsubscribe sau `complete` | Không có notification mới | Đã hoàn tất | Không còn gì để hủy ở request |
| Observable do `shareReplay` chia sẻ | Tùy số subscriber và `refCount` | Tùy cấu hình | Một người rời đi chưa chắc upstream dừng |

Một lỗi logging thường gặp:

~~~typescript
import { finalize, tap } from 'rxjs';

const request$ = http.get('/api/courses').pipe(
  tap({
    complete: () => console.log('Observable hoàn tất'),
    error: () => console.log('Observable lỗi')
  }),
  finalize(() => console.log('Subscription kết thúc/được teardown'))
);
~~~

`finalize` chạy khi **complete, error hoặc unsubscribe**; do đó log “finalize đã chạy” **không chứng minh** HTTP thành công, cũng không chứng minh server đã hủy transaction. `tap({ complete })` không được gọi chỉ vì unsubscribe.

### Abort chủ động không phải lỗi nghiệp vụ

Khi `switchMap` unsubscribe request cũ, đừng cố ép mọi lần unsubscribe thành một state `error` trên UI. Đó có thể chỉ là hành vi mong đợi khi người dùng thay từ khóa. Ngược lại, một HTTP 500 của request hiện hành cần được trình bày hoặc xử lý như lỗi thật.

**Không trông đợi `catchError` bắt được việc unsubscribe:** hủy subscription không phải một emission lỗi vào cùng subscriber. Với một `fetch` nguyên thủy, abort có thể khiến Promise reject `AbortError`; nhưng consumer của một HttpClient Observable **đã unsubscribe** thường không còn nhận notification lỗi của tác vụ bị hủy.

## 4. Chủ sở hữu subscription: AsyncPipe, toSignal và takeUntilDestroyed

Khi một component cần HTTP, câu hỏi đầu tiên không phải “unsubscribe ở đâu?” mà là **“ai sở hữu subscription và nó sống đến khi nào?”**.

| Cách tiêu thụ | Ai tạo subscription? | Vòng đời/teardown |
| --- | --- | --- |
| `request$ | async` trong template | Angular `AsyncPipe`; unsubscribe khi view bị hủy hoặc Observable reference thay đổi |
| `toSignal(request$, ...)` | Bridge Signals/RxJS | Theo mặc định gắn injection context đã tạo bridge |
| `request$.pipe(takeUntilDestroyed(destroyRef)).subscribe(...)` | Component/service | Hoàn tất theo `DestroyRef` của owner |
| `switchMap` trên nguồn query/route | Operator giữ inner subscription | Unsubscribe inner cũ khi outer có giá trị mới |
| Subscription giữ trong root service | Service dài hạn | Không tự hủy chỉ vì một child rời route |
| `shareReplay` giữa nhiều consumer | Cơ chế chia sẻ một upstream | Phụ thuộc `refCount` và số consumer còn lại |

### AsyncPipe: hủy khi view biến mất

~~~typescript
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { map } from 'rxjs';

@Component({
  selector: 'app-course-count',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let count = (count$ | async);
    @if (count !== null) {
      <p>Số khóa học: {{ count }}</p>
    }
  `
})
export class CourseCountComponent {
  private readonly http = inject(HttpClient);
  readonly count$ = this.http.get<readonly { id: number }[]>(
    '/api/courses'
  ).pipe(map(items => items.length));
}
~~~

Angular `AsyncPipe` subscribe vào `count$`; khi component/view chứa pipe bị hủy, Angular unsubscribe. Dùng `@let` để lấy giá trị và `count !== null` để phân biệt **chưa có emission của AsyncPipe** với **số đếm hợp lệ bằng 0**. Nếu viết `@if (count$ | async; as count)` thì số 0 là falsy, nội dung có thể biến mất dù HTTP thành công; đó là lỗi điều kiện render, không phải lỗi cancellation.

### toSignal: một cầu nối, không tạo lặp

~~~typescript
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';

@Component({
  selector: 'app-course-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Số khóa học: {{ courses().length }}</p>`
})
export class CourseSummaryComponent {
  private readonly http = inject(HttpClient);
  readonly courses = toSignal(
    this.http.get<readonly { id: number }[]>('/api/courses'),
    { initialValue: [] as readonly { id: number }[] }
  );
}
~~~

`toSignal` **subscribe ngay khi được tạo** trong injection context; mặc định dọn subscription khi context đó bị hủy. Không tạo `toSignal` trong getter/template/`computed` nhiều lần: điều đó có thể tạo subscription hoặc request lặp.

Nếu `toSignal` được tạo trong root service thì owner là service root, **không phải** component con đang đọc Signal. Muốn hủy khi rời màn hình, đặt nó ở đúng scope hoặc chuyển sang cơ chế tham chiếu/lifecycle phù hợp.

### takeUntilDestroyed cho side effect thực sự cần subscribe

~~~typescript
import {
  Component, DestroyRef, inject
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-course-audit',
  standalone: true,
  template: `<p>Kiểm tra dữ liệu khóa học.</p>`
})
export class CourseAuditComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  load(): void {
    this.http.get('/api/courses').pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: response => console.log('Đã tải:', response),
      error: error => console.error('Yêu cầu lỗi:', error)
    });
  }
}
~~~

Khi component bị hủy trước khi GET hoàn tất, `takeUntilDestroyed` đóng subscription. Với GET chỉ dùng để render, `AsyncPipe`/`toSignal` có thể đơn giản hơn; manual subscribe thích hợp cho side effect có chủ sở hữu rõ ràng.

**Lưu ý:** `takeUntilDestroyed()` không thay `switchMap`. Nó dọn khi **owner bị hủy**, còn `switchMap` xử lý khi **cùng owner nhận một yêu cầu mới**. Một màn hình tìm kiếm thường cần cả hai chính sách, hoặc dùng `toSignal`/`AsyncPipe` để tự dọn outer stream.

## 5. switchMap: thay request cũ khi input mới tới

`switchMap` là toán tử bậc cao:

1. Outer Observable phát một giá trị, ví dụ query `angular`.
2. `switchMap` tạo một inner Observable, ví dụ `http.get(..., { params: {q} })`.
3. Khi outer phát query `rxjs`, `switchMap` **unsubscribe inner cũ** rồi subscribe inner mới.
4. Inner cũ đã đóng **không còn phát kết quả vào downstream subscriber**, kể cả khi công việc ngoài luồng vẫn tiếp tục.

~~~typescript
import {
  distinctUntilChanged, map, Observable, switchMap
} from 'rxjs';
import { HttpClient } from '@angular/common/http';

interface Course {
  readonly id: number;
  readonly title: string;
}

function searchCourses(
  query$: Observable<string>,
  http: HttpClient
): Observable<readonly Course[]> {
  return query$.pipe(
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query =>
      query.length < 2
        ? new Observable<readonly Course[]>(subscriber => {
            subscriber.next([]);
            subscriber.complete();
          })
        : http.get<readonly Course[]>('/api/courses', {
            params: { q: query }
          })
    )
  );
}
~~~

Nhánh query ngắn có thể viết đơn giản hơn bằng `of([] as readonly Course[])`; ví dụ dùng `new Observable` để cho thấy **cả nhánh không có HTTP cũng là một inner có thể được subscribe/complete**. Quan trọng là một query mới luôn đi qua `switchMap`, nên nó có thể đóng request HTTP cũ kể cả khi query mới không đủ hai ký tự.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant Q as query$ outer
    participant S as switchMap
    participant A as HttpClient GET A
    participant B as HttpClient GET B
    participant UI as UI Subscriber
    U->>Q: "angular"
    Q->>S: A
    S->>A: subscribe GET A
    U->>Q: "rxjs"
    Q->>S: B
    S->>A: unsubscribe A
    S->>B: subscribe GET B
    B-->>S: response B
    S-->>UI: chỉ response B
    Note over A: Server A vẫn có thể tiếp tục làm việc
~~~

### Những toán tử khác không mang cùng chính sách

| Toán tử | Khi có lệnh mới trong lúc HTTP cũ chạy | Ví dụ nghiệp vụ phù hợp |
| --- | --- | --- |
| `switchMap` | Unsubscribe inner cũ, chuyển sang inner mới | Tìm kiếm mới nhất, xem chi tiết theo ID |
| `concatMap` | Xếp hàng, đợi inner cũ complete | Các lệnh có thứ tự, không được bỏ |
| `exhaustMap` | Bỏ lệnh mới trong lúc inner còn chạy | Ngăn bấm gửi trùng khi đang submit |
| `mergeMap` | Cho nhiều inner chạy đồng thời | Các request độc lập, có thể song song |

**Đừng tự động chọn `switchMap` cho POST/PUT/DELETE.** Unsubscribe một request ghi không chứng minh server rollback, và nếu người dùng cần bảo đảm từng lệnh ghi, việc bỏ kết quả hoặc thay thế lệnh có thể sai nghiệp vụ. Hãy chọn chiến lược và cơ chế idempotency phù hợp (xem mục backend bên dưới).

## 6. Đặt debounce ở đâu mới hủy request cũ ngay?

Hai pipeline trông giống nhau nhưng có khác biệt thời điểm.

### Mẫu A: debounce trước switchMap

~~~typescript
import { debounceTime, distinctUntilChanged, switchMap } from 'rxjs';

const results$ = query$.pipe(
  distinctUntilChanged(),
  debounceTime(300),
  switchMap(query =>
    http.get<readonly Course[]>('/api/courses', {
      params: { q: query }
    })
  )
);
~~~

Giả sử GET A đã bắt đầu. Người dùng gõ B lúc `t=0`, nhưng `debounceTime(300)` **chưa phát B xuống `switchMap` ngay**. Trong khoảng `0–300ms`, GET A **vẫn còn subscription** và có thể trả kết quả A. Mẫu này có thể hoàn toàn chấp nhận được nếu UX muốn giữ kết quả cũ trong lúc đợi; nhưng **không thỏa** yêu cầu “ngay khi gõ từ khóa mới, không được nhận response cũ nữa”.

### Mẫu B: switchMap nhận input trước timer

~~~typescript
import {
  concat, map, Observable, of,
  switchMap, timer
} from 'rxjs';

interface SearchState {
  // Khai báo thật sẽ dùng discriminated union ở mục tiếp theo.
  readonly kind: 'waiting' | 'loading' | 'success' | 'error';
}

function searchImmediatelyCancelling(
  query$: Observable<string>,
  http: HttpClient
) {
  return query$.pipe(
    switchMap(query =>
      concat(
        of<SearchState>({ kind: 'waiting' }),
        timer(300).pipe(
          switchMap(() =>
            http.get<readonly Course[]>('/api/courses', {
              params: { q: query }
            }).pipe(
              map((): SearchState => ({ kind: 'success' }))
            )
          )
        )
      )
    )
  );
}
~~~

Mỗi khi input mới tới **outer `switchMap`**, nó đóng toàn bộ inner đang chờ hoặc đang gửi HTTP trước khi tạo inner mới. Dùng `timer` **bên trong inner** để giữ yêu cầu “có thể hủy ngay” và “chỉ gọi server sau khi đợi 300 ms”.

Ví dụ rút gọn chưa xử lý query quá ngắn, loading và HTTP error — mục 7 sẽ hoàn thiện. Điểm quan trọng là **hủy request cũ xảy ra ở outer ngay khi có input mới**, không sau khi debounce xong.

### Timeout và retry cũng không được quên teardown

`timeout` có thể khiến một request quá hạn bị unsubscribe (qua operator) rồi báo lỗi timeout cho subscriber đang hoạt động. `retry` có thể lên lịch subscribe lại. Nếu người dùng rời màn hình, cả subscription HTTP và timer retry phải được dọn theo owner; nếu dùng RxJS ở service, hãy xác định nơi subscribe và nơi teardown.

**Không hiểu nhầm timeout như lời khẳng định server đã dừng.** Client chờ quá lâu rồi hủy cũng chỉ thay đổi hợp đồng ở phía client.

## 7. Component Angular OnPush hoàn chỉnh: chọn kết quả mới nhất

Ta xây màn hình tìm kiếm với các yêu cầu:

- FormControl giữ input, giao diện cập nhật ngay khi nhập.
- Query dưới hai ký tự dẫn tới trạng thái `idle`, không gửi HTTP.
- Query hợp lệ phát `waiting`, chờ 300 ms, phát `loading` rồi gửi HTTP.
- Input mới đóng ngay inner cũ, **không** đợi 300 ms mới hủy.
- Trả dữ liệu thành công thành `success`, mảng rỗng vẫn là thành công.
- Một HTTP lỗi được chuyển thành `error` mà **không làm chết luồng** tìm kiếm.
- Tạo **một `toSignal` bridge**, dọn subscription khi component bị hủy.

### Trạng thái hiển thị phải rõ nghĩa

~~~typescript
// search-state.ts
export interface Course {
  readonly id: number;
  readonly title: string;
}

export type SearchState =
  | { kind: 'idle' }
  | { kind: 'waiting'; query: string }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string; message: string };
~~~

Một `success(items: [])` là kết quả hợp lệ, khác với HTTP lỗi. “Đã hủy A vì người dùng đang tìm B” **không cần trở thành state lỗi A**; giao diện ngay lập tức chuyển qua trạng thái của B.

### Component

~~~typescript
// course-search.component.ts
import { HttpClient } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, concat, distinctUntilChanged, map,
  of, startWith, switchMap, timer
} from 'rxjs';
import { Course, SearchState } from './search-state';

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search">Tìm khóa học</label>
    <input id="search" type="search" [formControl]="queryControl" />

    @if (state(); as current) {
      @switch (current.kind) {
        @case ('idle') {
          <p>Nhập ít nhất hai ký tự.</p>
        }
        @case ('waiting') {
          <p role="status">
            Chờ 300 ms trước khi tìm "{{ current.query }}"...
          </p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ current.query }}"...</p>
        }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
        }
        @case ('success') {
          <p>Kết quả cho "{{ current.query }}":</p>
          <ul>
            @for (course of current.items; track course.id) {
              <li>{{ course.title }}</li>
            } @empty {
              <li>Không tìm thấy khóa học.</li>
            }
          </ul>
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });

  private readonly state$ = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    map(raw => raw.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({ kind: 'idle' });
      }

      // Outer switchMap đã nhận và hủy inner cũ NGAY khi query đổi.
      return concat(
        of<SearchState>({ kind: 'waiting', query }),
        timer(300).pipe(
          switchMap(() => concat(
            of<SearchState>({ kind: 'loading', query }),
            this.http.get<readonly Course[]>(
              '/api/courses', { params: { q: query } }
            ).pipe(
              map((items): SearchState => ({
                kind: 'success', query, items
              })),
              catchError(() => of<SearchState>({
                kind: 'error',
                query,
                message: 'Không tải được khóa học. Hãy thử lại.'
              }))
            )
          ))
        )
      );
    })
  );

  readonly state = toSignal(this.state$, {
    initialValue: { kind: 'idle' } as SearchState
  });
}
~~~

Ứng dụng phải cung cấp HTTP provider (ví dụ `provideHttpClient()`). Endpoint `/api/courses` là API giả định; loader/auth/query key phải khớp với backend thật.

### Vì sao component này không phải tự unsubscribe thủ công?

`toSignal` subscribe một lần vào `state$` trong injection context của component. Khi component bị hủy, bridge đóng subscription outer và mọi inner của `switchMap`, bao gồm timer đang đợi hoặc HttpClient request đang thực thi. **Không thêm subscribe riêng** chỉ để thực hiện cùng request cho một giá trị hiển thị.

Trong một màn hình dùng `AsyncPipe` thay vì `toSignal`, lifecycle của pipe cũng có thể quản lý subscription; không cần chuyển sang Signal chỉ vì ứng dụng dùng Angular Signals ở nơi khác.

### Vì sao code vẫn có hai cấp switchMap?

- **Outer `switchMap`:** thay toàn bộ “công việc tìm kiếm cho query A” bằng “công việc cho query B”.
- **Inner `switchMap` sau `timer`:** chuyển emission duy nhất của timer thành chuỗi loading + HTTP.

Inner không phải lệnh hủy độc lập. Khi outer đóng inner, toàn bộ các subscription con vẫn được teardown. Có thể viết tương đương bằng các toán tử khác, nhưng cách trên giúp ranh giới “input mới đóng cả lượt tìm kiếm cũ” rõ ràng.

### Timeline khi gõ nhanh

~~~text
t=000 ms: nhập "angular"; state=waiting angular.
t=300 ms: GET angular bắt đầu; state=loading angular.
t=350 ms: đổi thành "rxjs"; GET angular bị unsubscribe ngay;
          state=waiting rxjs; không chờ tới 650 ms mới hủy A.
t=650 ms: GET rxjs bắt đầu; state=loading rxjs.
t=700 ms: GET rxjs trả dữ liệu; state=success rxjs.

Không có phản hồi angular được phép ghi lên state sau t=350 ms.
Đây KHÔNG chứng minh server đã dừng xử lý request angular.
~~~

**Giới hạn khác:** `distinctUntilChanged` loại event query đã chuẩn hóa không đổi. Nếu cần nút **Làm mới** vẫn gửi request cho cùng từ khóa, phải đưa intent refresh thành event khác thay vì mong `valueChanges` phát lại cùng chuỗi. Đừng biến một state Signal hay FormControl thành “event log” cho những lệnh cần xử lý mỗi lần.

## 8. takeUntil đặt sai vị trí có thể bỏ sót inner đang chạy

`takeUntil` kết thúc subscription của **phần pipeline phía trước nó** khi notifier phát. Với higher-order operator như `switchMap`, vị trí `takeUntil` rất quan trọng.

~~~typescript
import { Subject, switchMap, takeUntil } from 'rxjs';

// Mẫu cần tránh nếu muốn đóng cả HTTP đang chạy khi destroy$ phát:
const problematic$ = query$.pipe(
  takeUntil(destroy$),
  switchMap(query =>
    http.get('/api/courses', { params: { q: query } })
  )
);

// Mẫu an toàn hơn cho toàn bộ chain:
const safe$ = query$.pipe(
  switchMap(query =>
    http.get('/api/courses', { params: { q: query } })
  ),
  takeUntil(destroy$)
);
~~~

Trong ví dụ, `query$` và `destroy$` là những Observable đã được khai báo ở scope phù hợp. Đặt `takeUntil(destroy$)` **trước** `switchMap` chỉ khiến outer hoàn tất; `switchMap` có thể tiếp tục chờ **inner đang hoạt động** đến khi nó hoàn tất. Đặt `takeUntil` **sau** `switchMap` khiến một emission từ notifier đóng subscription của toàn bộ chuỗi, bao gồm inner đang chạy.

Với Angular hiện đại:

~~~typescript
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Trong component/service có injection context:
const destroyRef = inject(DestroyRef);

query$.pipe(
  switchMap(query =>
    http.get('/api/courses', { params: { q: query } })
  ),
  takeUntilDestroyed(destroyRef)
).subscribe(result => console.log(result));
~~~

Ví dụ thứ hai minh họa vị trí toán tử trong một component/service: `query$` và `http` phải là các dependency hiện hữu. Không đặt `takeUntilDestroyed` vào một factory được dùng ngoài injection context mà không truyền `DestroyRef`.

**Không kết luận “đã dùng `takeUntil` nên mọi công việc cũ dừng”.** Nếu inner Observable bọc một Promise không abort được hoặc tự tạo side effect độc lập, việc unsubscribe có thể chặn notification nhưng không dừng công việc nền.

## 9. shareReplay: một người unsubscribe không chắc request chung bị hủy

Để tránh nhiều request giống nhau khi nhiều consumer đăng ký cùng Observable, lập trình viên thường dùng `shareReplay`.

~~~typescript
import { shareReplay } from 'rxjs';

// Được tạo MỘT LẦN trong facade/service thích hợp.
const courses$ = http.get<readonly Course[]>('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Ở cấu hình này:

- Subscriber A subscribe: upstream HttpClient bắt đầu.
- Subscriber B subscribe vào **cùng instance `courses$`**: cùng chia sẻ upstream đang hoạt động.
- A unsubscribe nhưng B vẫn subscribe: request **không bị hủy chỉ vì A rời đi**.
- Khi B — subscriber cuối cùng — unsubscribe **trước khi HTTP hoàn tất**, `refCount: true` khiến upstream cũng được unsubscribe; với HttpClient thông thường, request phía client có thể abort.

### So sánh refCount

| Cấu hình | Sau khi tất cả consumer unsubscribe trong lúc HTTP pending | Hệ quả |
| --- | --- | --- |
| `shareReplay({ bufferSize: 1, refCount: true })` | Thường unsubscribe upstream | Có thể abort HTTP client |
| `shareReplay({ bufferSize: 1, refCount: false })` | Upstream có thể tiếp tục cho tới completion | Request vẫn chạy để cache response dù UI không còn chờ |
| Không chia sẻ, mỗi consumer gọi `http.get` riêng | Mỗi subscription sở hữu request riêng | Hủy A không tác động request B |

**Cảnh báo:** `shareReplay` chia sẻ trong phạm vi **một Observable instance**. Nếu mỗi component gọi một factory tạo `http.get(...).pipe(shareReplay(...))` mới, các instance đó vẫn có thể thực hiện những request khác nhau. Ngoài ra, `shareReplay` **không tự cung cấp TTL, invalidation theo user/tenant hay chính sách cache dữ liệu nhạy cảm**.

### Ví dụ test hai subscriber

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient, HttpClient } from '@angular/common/http';
import {
  provideHttpClientTesting, HttpTestingController
} from '@angular/common/http/testing';
import { shareReplay } from 'rxjs';

it('chỉ abort request chia sẻ khi refCount về 0', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });
  const http = TestBed.inject(HttpClient);
  const testing = TestBed.inject(HttpTestingController);

  const shared$ = http.get('/api/courses').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  const a = shared$.subscribe();
  const b = shared$.subscribe();
  const req = testing.expectOne('/api/courses');

  a.unsubscribe();
  expect(req.cancelled).toBeFalse(); // B vẫn cần request.

  b.unsubscribe();
  expect(req.cancelled).toBeTrue(); // Không còn subscriber.

  testing.verify({ ignoreCancelled: true });
});
~~~

Test này xác minh **teardown của HTTP ở client** khi subscriber cuối cùng rời đi. Nó không thể chứng minh server đã nhận sự kiện đóng kết nối hoặc hủy được truy vấn cơ sở dữ liệu.

### Khi refCount false thật sự còn làm việc sau khi UI rời

~~~typescript
it('refCount false có thể giữ request dù không còn consumer', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });
  const http = TestBed.inject(HttpClient);
  const testing = TestBed.inject(HttpTestingController);

  const shared$ = http.get('/api/courses').pipe(
    shareReplay({ bufferSize: 1, refCount: false })
  );

  const subscription = shared$.subscribe();
  const req = testing.expectOne('/api/courses');

  subscription.unsubscribe();
  expect(req.cancelled).toBeFalse();

  req.flush([]); // Producer vẫn có thể hoàn tất và giữ cache replay.
  testing.verify();
});
~~~

Test trên giả định `TestBed` đã được cấu hình với `provideHttpClient()` và `provideHttpClientTesting()` như ví dụ ngay trước đó. Không dùng `refCount: false` chỉ để “tránh request bị hủy” nếu ứng dụng không có yêu cầu cache/nguồn sống dài hạn rõ ràng.

## 10. Interceptor và wrapper: giới hạn hủy nằm ở nguồn thật

Angular HTTP interceptor thường nhận request và trả về Observable từ `next(request)`. Nếu interceptor giữ nguyên chuỗi subscription và teardown, việc unsubscribe phía consumer có thể lan tới backend HTTP.

~~~typescript
import { HttpInterceptorFn } from '@angular/common/http';
import { finalize } from 'rxjs';

export const requestLifecycleInterceptor: HttpInterceptorFn =
  (req, next) => {
    const startedAt = performance.now();
    return next(req).pipe(
      finalize(() => {
        const elapsedMs = performance.now() - startedAt;
        console.log('Chuỗi HTTP kết thúc/đóng:', req.url, elapsedMs);
      })
    );
  };
~~~

Đây là ví dụ dành cho browser có `performance.now()`; trong SSR, thay bằng clock/telemetry adapter phù hợp. Log `finalize` **không đủ** để phân loại success, error, cancel, càng không phải log server đã hủy. Muốn phân biệt lý do kết thúc, cần theo dõi thêm terminal notifications và nguyên nhân unsubscribe ở cấp caller.

### Interceptor có thể làm thay đổi semantics

Một interceptor tự tạo cache, shared Observable, background refresh, Promise hoặc subscription side effect **ngoài `next(req)`** có thể tiếp tục làm việc sau khi caller đã unsubscribe. Vì thế, khi debug “đã hủy view mà request vẫn chạy”, hãy xem:

1. Consumer có thật sự unsubscribe chưa?
2. `switchMap` có đang đóng đúng inner HTTP không?
3. Có `shareReplay({ refCount: false })`, cache service hoặc subscriber khác đang giữ upstream không?
4. Interceptor có tạo **side subscription** không liên kết teardown với Observable trả về không?
5. Nguồn thực có phải `HttpClient` backend, hay một Promise/SDK wrapper không hủy được?

**Không sửa bằng cách gọi `unsubscribe()` tùy tiện ở nhiều lớp**. Hãy xác định owner và kiểm tra đường teardown từ consumer đến upstream. Khi có cache ngắn hạn, chủ đích giữ request hoàn tất để tái sử dụng có thể hợp lệ — chỉ cần tránh gọi đó là “HTTP đã hủy”.

## 11. Nguồn không hỗ trợ abort: hủy notification không đồng nghĩa dừng Promise

Một SDK cũ có thể chỉ cung cấp Promise:

~~~typescript
interface LegacySdk {
  lookupCourse(id: number): Promise<Course>;
}
~~~

Khi code biến Promise thành Observable bằng `from(promise)`, RxJS unsubscribe **ngăn emission tới observer đã đóng**, nhưng không làm Promise bên trong tự ngừng thực thi.

~~~typescript
import { from, Subject, switchMap } from 'rxjs';

declare const legacySdk: LegacySdk;
const selectedId$ = new Subject<number>();

const course$ = selectedId$.pipe(
  switchMap(id => from(legacySdk.lookupCourse(id)))
);

const subscription = course$.subscribe(course => {
  console.log('Dữ liệu của ID mới nhất:', course.id);
});

selectedId$.next(1);
selectedId$.next(2); // Observer không nhận kết quả cũ của ID 1.

// Promise cho ID 1 vẫn có thể tiếp tục thực thi ở phía SDK/server.
subscription.unsubscribe();
~~~

Với cách viết thuần và không có side effect bên ngoài Observable, `switchMap` vẫn có thể bảo vệ **subscriber** khỏi emission của Promise cũ. Nhưng nếu SDK **tự cập nhật store/cache**, ghi local state trong `then` ở chỗ khác hoặc gửi lệnh server, unsubscribe không điều khiển được những thao tác ấy.

### Chặn kết quả cũ ở điểm ghi bằng generation token

~~~typescript
import {
  ChangeDetectionStrategy, Component, DestroyRef,
  inject, signal
} from '@angular/core';

interface Course {
  readonly id: number;
  readonly title: string;
}

// Adapter được ứng dụng cung cấp qua DI.
export abstract class LegacyCourseSdk {
  abstract lookupCourse(id: number): Promise<Course>;
}

type CourseState =
  | { kind: 'idle' }
  | { kind: 'loading'; id: number }
  | { kind: 'ready'; id: number; course: Course }
  | { kind: 'error'; id: number; message: string };

@Component({
  selector: 'app-legacy-course',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (state(); as current) {
      @switch (current.kind) {
        @case ('idle') { <p>Chưa chọn khóa học.</p> }
        @case ('loading') { <p>Đang tải...</p> }
        @case ('error') { <p role="alert">{{ current.message }}</p> }
        @case ('ready') { <h2>{{ current.course.title }}</h2> }
      }
    }
  `
})
export class LegacyCourseComponent {
  private readonly sdk = inject(LegacyCourseSdk);
  private readonly destroyRef = inject(DestroyRef);
  private generation = 0;
  private active = true;

  readonly state = signal<CourseState>({ kind: 'idle' });

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.active = false;
      this.generation++; // Vô hiệu hóa mọi callback còn chờ.
    });
  }

  async select(id: number): Promise<void> {
    const myGeneration = ++this.generation;
    this.state.set({ kind: 'loading', id });

    try {
      const course = await this.sdk.lookupCourse(id);
      if (!this.active || myGeneration !== this.generation) return;
      this.state.set({ kind: 'ready', id, course });
    } catch {
      if (!this.active || myGeneration !== this.generation) return;
      this.state.set({
        kind: 'error',
        id,
        message: 'Không tải được dữ liệu.'
      });
    }
  }
}
~~~

Lưu ý:

- `generation` tăng khi request mới được bắt đầu và khi component bị hủy.
- Callback Promise chỉ có quyền `state.set(...)` khi ticket của nó vẫn là ticket mới nhất **và owner còn sống**.
- Trường hợp A → B → A được xử lý theo **thứ tự request**, không chỉ so sánh ID. Kết quả A cũ không được ghi đè A mới dù ID giống nhau.
- Đây là **gating kết quả**, không phải cancellation thực của SDK Promise. CPU/server có thể vẫn thực hiện công việc cũ.
- Nếu SDK có API abort riêng, nên tận dụng thêm; generation guard vẫn hữu ích ở ranh giới không tin cậy hoặc khi có nhiều writer.

### Test Promise không hủy được: A → B → A

Ví dụ sau dùng ba Promise do test điều khiển. Kết quả A cũ và B đến muộn, nhưng **chỉ A mới nhất** được phép cập nhật `state`:

~~~typescript
import { TestBed } from '@angular/core/testing';
import {
  LegacyCourseComponent, LegacyCourseSdk
} from './legacy-course.component';

interface Course {
  readonly id: number;
  readonly title: string;
}

function deferredCourse() {
  let resolve!: (value: Course) => void;
  const promise = new Promise<Course>(res => { resolve = res; });
  return { promise, resolve };
}

it('giữ kết quả request mới nhất dù ID quay về A', async () => {
  const jobs: Array<{
    id: number;
    resolve: (value: Course) => void;
  }> = [];

  const sdk: LegacyCourseSdk = {
    lookupCourse: (id: number) => {
      const job = deferredCourse();
      jobs.push({ id, resolve: job.resolve });
      return job.promise;
    }
  };
  TestBed.configureTestingModule({
    providers: [{ provide: LegacyCourseSdk, useValue: sdk }]
  });

  const fixture = TestBed.createComponent(LegacyCourseComponent);
  const component = fixture.componentInstance;

  const oldA = component.select(1);
  const oldB = component.select(2);
  const newA = component.select(1);
  expect(jobs.map(job => job.id)).toEqual([1, 2, 1]);

  jobs[0].resolve({ id: 1, title: 'A cũ' });
  jobs[1].resolve({ id: 2, title: 'B đến muộn' });
  await Promise.all([oldA, oldB]);
  expect(component.state()).toEqual({ kind: 'loading', id: 1 });

  jobs[2].resolve({ id: 1, title: 'A mới' });
  await newA;
  expect(component.state()).toEqual({
    kind: 'ready',
    id: 1,
    course: { id: 1, title: 'A mới' }
  });

  fixture.destroy();
});
~~~

Test chứng minh **quyền ghi state** chứ không chứng minh ba Promise đã bị dừng: thật ra test chủ động resolve cả ba. Đó chính là giới hạn quan trọng khi nguồn không có API abort. Nếu SDK có side effect độc lập ở bên trong, cần xác thực hậu quả của nó bằng test/backend riêng; guard trong component chỉ bảo vệ `state.set` của component.

## 12. Máy chủ nhìn thấy điều gì khi browser bỏ request?

Khi client hủy HTTP, tùy giao thức, framework, proxy và thời điểm, server có thể:

1. Chưa nhận request: không có handler tương ứng.
2. Đã nhận header/body và đang xử lý: socket bị đóng hoặc tín hiệu disconnect xuất hiện.
3. Đã chuyển tác vụ vào DB/queue: client ngắt kết nối **không tự truyền** tới tác vụ downstream.
4. Đã commit mutation: không có cách “undo” chỉ nhờ client unsubscribe.
5. Đã trả xong response: việc unsubscribe phía client lúc sau không liên quan tới request đã hoàn tất.

### Tín hiệu close có thể dùng để hủy hợp tác

Pseudo-code Node/Express dưới đây minh họa ý tưởng truyền **AbortSignal** từ vòng đời response tới tác vụ downstream:

~~~typescript
// Minh họa Node/Express; app, reportService và logger
// được định nghĩa trong server. Không phải Angular code.
app.get('/api/report/:id', async (req, res) => {
  const controller = new AbortController();

  res.on('close', () => {
    // 'close' có thể phát khi response hoàn tất bình thường.
    // Chỉ coi là bất thường khi response chưa kết thúc ghi.
    if (!res.writableEnded) {
      controller.abort();
      logger.info('Client response closed before completion', {
        id: req.params.id
      });
    }
  });

  try {
    const result = await reportService.generate(req.params.id, {
      signal: controller.signal
    });

    if (controller.signal.aborted || res.destroyed) return;
    res.json(result);
  } catch (error) {
    if (controller.signal.aborted) return;
    logger.error('Report failed', error);
    if (!res.headersSent && !res.destroyed) {
      res.status(500).json({ message: 'Report failed' });
    }
  }
});
~~~

**Điều kiện để ví dụ thực sự tiết kiệm tài nguyên:** `reportService.generate` và các driver/giai đoạn phía sau **phải chủ động quan sát `signal` và biết dừng an toàn**. Truyền một `AbortSignal` tới hàm không hỗ trợ nó **không tự có tác dụng**. Một proxy có thể buffer request hoặc giữ kết nối upstream dù browser đã rời; khi đó handler server không chắc nhận được disconnect ngay.

Không gọi `controller.abort()` để tự động rollback transaction nghiệp vụ: phần thay đổi đã commit phải được xử lý bằng logic giao dịch/compensation theo domain. Nếu đang ở giữa một DB transaction có API cancel, phải đánh giá trạng thái transaction và cách driver phản ứng trước khi coi nó là “đã rollback”.

### Đặc biệt với upload

Một request upload có thể đã gửi đầy đủ body tới server trước khi người dùng nhấn Hủy; việc client unsubscribe sau đó không chứng minh file tạm/server job chưa được tạo. Hệ thống upload lớn thường cần **upload ID, API hủy hoặc xóa phần tạm, TTL và đối soát** riêng.

## 13. GET đọc dữ liệu và POST/PUT/DELETE: chọn chính sách hủy khác nhau

Với **GET tìm kiếm**, kết quả cũ thường không còn hữu ích khi người dùng đổi từ khóa. `switchMap` giúp bảo vệ UI và giảm công việc client.

Với **lệnh ghi**, phải hỏi thêm:

- Nếu client mất kết nối sau khi gửi request, server có thể đã ghi xong chưa?
- Người dùng bấm hai lần liên tiếp có phải hai lệnh riêng biệt không?
- Gửi lại request có tạo duplicate không?
- Nếu request bị hủy ở browser, UI có được hiển thị “chưa lưu” chắc chắn không?
- Khi người dùng quay lại, cần **truy vấn trạng thái authoritative** ở server không?

| Loại thao tác | Chính sách phía client có thể cân nhắc | Bảo vệ thêm ở server |
| --- | --- | --- |
| GET tìm kiếm theo query | `switchMap`, hủy request cũ | Optional backend cancellation; cache theo key |
| GET xem chi tiết theo ID | `switchMap` hoặc Resource theo tham số | Xác thực/ủy quyền từng ID |
| Bấm Submit khi đang xử lý | `exhaustMap`, vô hiệu hóa nút | Idempotency key, unique constraint, trạng thái lệnh |
| Ghi các thay đổi cần đúng thứ tự | `concatMap` hoặc command queue | Version/ETag, transaction hoặc conflict detection |
| Upload/long-running job | API job ID, dừng/cancel riêng | Job cancellation/cooperative cleanup |
| Thanh toán | Không dựa vào unsubscribe để rollback | Idempotency và đối soát trạng thái giao dịch |

### Idempotency key là chính sách riêng

Khi client gửi một lệnh có thể bị retry do timeout/connection loss, một **idempotency key** ổn định cho **cùng logical command** giúp backend nhận biết lần thử lại. Backend phải lưu/kiểm tra key với scope và thời hạn phù hợp, đồng thời trả về trạng thái đã xử lý thay vì thực hiện nghiệp vụ lần nữa.

**Không tạo một idempotency key mới cho mỗi lần retry của cùng lệnh** nếu yêu cầu là “chỉ thực hiện một lần”. Ngược lại, hai lệnh nghiệp vụ thực sự độc lập cần identity khác nhau. Cơ chế này thuộc về giao thức client–server; bản thân RxJS không tự cung cấp tính đúng đắn giao dịch.

### Khi hủy một POST, có thể kết luận gì?

Chỉ biết subscription phía client đã đóng và có thể request phía client bị abort. Ta **chưa biết** server đã commit hay chưa; đừng tự động hiển thị “thất bại chắc chắn” hay gửi lại lệnh ngay nếu backend không idempotent. Cần đọc trạng thái lệnh từ server hoặc áp dụng giao thức đối soát phù hợp.

## 14. Phân biệt lỗi, hủy và stale result trong state UI

Trong reactive programming, ba tình huống này thường bị gộp sai:

| Tình huống | Ý nghĩa | UI nên làm gì? |
| --- | --- | --- |
| HTTP 503 của request **đang là mới nhất** | Lỗi thật của tác vụ hiện hành | Hiển thị lỗi/khả năng thử lại |
| Request A bị unsubscribe vì query B | Hủy hợp lệ do thay yêu cầu | Chuyển trạng thái sang B; không bật cảnh báo lỗi A |
| Promise A vẫn chạy xong sau B | Công việc cũ hoàn tất muộn | Bỏ kết quả A bằng generation/request ID |
| Server đã commit POST nhưng browser mất kết nối | Kết quả commit chưa rõ ở client | Truy vấn trạng thái; idempotent retry nếu hợp đồng cho phép |
| Component bị hủy | Owner UI không còn | Cleanup subscription/timer, không commit state của instance cũ |

Một `catchError(() => of([]))` trong tìm kiếm che mất khác biệt **kết quả thành công rỗng** và **lỗi mạng**. Discriminated union `SearchState` ở mục 7 giữ chúng tách biệt. Khi đổi query, outer `switchMap` thay thế inner nên cancellation không cần giả lập thành `error`.

**Tín hiệu loading cũng phải thuộc request hiện hành.** Đừng đặt `loading.set(false)` trong `finalize` của từng HTTP cũ rồi vô tình tắt spinner của HTTP mới. Nếu quản lý state bằng các writer thủ công, hãy gắn loading/error/result với `requestId` hoặc đưa trạng thái vào **chính inner của `switchMap`** như ví dụ đầy đủ.

## 15. Test trực tiếp unsubscribe trên một HttpClient request

`HttpTestingController` cung cấp `TestRequest.cancelled` để xác minh **phía client đã hủy subscription vào request**. Đây là test đúng tầng để trả lời “teardown từ consumer đã đến HttpClient chưa?”.

~~~typescript
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

describe('HttpClient unsubscribe', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('đánh dấu request cancelled khi unsubscribe trước response', () => {
    const http = TestBed.inject(HttpClient);
    const testing = TestBed.inject(HttpTestingController);
    const values: unknown[] = [];

    const subscription = http.get('/api/courses').subscribe({
      next: value => {
        // Test chủ yếu xác minh không có emission sau khi unsubscribe.
        values.push(value);
      }
    });

    const req = testing.expectOne('/api/courses');
    expect(req.cancelled).toBeFalse();

    subscription.unsubscribe();
    expect(req.cancelled).toBeTrue();
    expect(values).toEqual([]);

    // Chỉ bỏ qua các request được xác nhận đã cancelled.
    testing.verify({ ignoreCancelled: true });
  });

  it('unsubscribe sau complete không thu hồi response đã nhận', () => {
    const http = TestBed.inject(HttpClient);
    const testing = TestBed.inject(HttpTestingController);
    const results: unknown[] = [];

    const subscription = http.get('/api/courses').subscribe(value => {
      results.push(value);
    });
    const req = testing.expectOne('/api/courses');
    expect(req.cancelled).toBeFalse(); // Trước response.
    req.flush([{ id: 1 }]);

    expect(results).toEqual([[{ id: 1 }]]);

    subscription.unsubscribe(); // Sau complete; không retroactively abort.
    expect(results).toEqual([[{ id: 1 }]]);
    testing.verify();
  });
});
~~~

**Giải thích `HttpTestingController.verify`:** `verify()` kiểm tra các request còn đang được bộ kiểm thử ghi nhận là chưa xử lý. `verify({ ignoreCancelled: true })` cho phép bỏ qua request đã được hủy. Không nên dùng `ignoreCancelled: true` để che những request không mong muốn đang còn pending; với những test đặc biệt cần chứng minh request cũ hủy, hãy **assert trực tiếp `req.cancelled === true`**.

Trong test đầu, `values` là một mảng mutable dành riêng cho kiểm thử. Không cần ép kiểu, vì test đang chủ đích ghi nhận mọi emission của observer để xác nhận không có response sau khi unsubscribe.

### Những gì test này chưa xác nhận

- Không có server thật trong `HttpTestingController`.
- Không chứng minh browser thật đã dùng XHR hay Fetch backend nào trong production.
- Không có bằng chứng về proxy, server handler, DB transaction hoặc queue.
- Không khẳng định chi phí CPU đã được tiết kiệm trên server.

Vì vậy kết luận chuẩn của test là: **“Khi unsubscribe trước khi flush response, HttpClient testing backend ghi nhận request bị canceled.”**

## 16. Test switchMap: kết quả A không ghi đè B

Ta tạo một luồng query đồng bộ bằng `Subject` để quan sát rõ thứ tự subscription, không cần timer thật.

~~~typescript
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Subject, switchMap } from 'rxjs';

interface Course {
  readonly id: number;
  readonly title: string;
}

it('switchMap đóng A và chỉ phát kết quả của B', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const http = TestBed.inject(HttpClient);
  const testing = TestBed.inject(HttpTestingController);
  const query$ = new Subject<string>();
  const received: (readonly Course[])[] = [];

  const subscription = query$.pipe(
    switchMap(q => http.get<readonly Course[]>(
      '/api/courses', { params: { q } }
    ))
  ).subscribe(items => received.push(items));

  query$.next('angular');
  const first = testing.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'angular'
  );
  expect(first.cancelled).toBeFalse();

  query$.next('rxjs');
  expect(first.cancelled).toBeTrue();

  const second = testing.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'rxjs'
  );
  second.flush([{ id: 2, title: 'RxJS' }]);

  expect(received).toEqual([
    [{ id: 2, title: 'RxJS' }]
  ]);
  subscription.unsubscribe();
  testing.verify({ ignoreCancelled: true });
});
~~~

**Tại sao so cả URL lẫn query param?** `HttpRequest.url` chỉ chứa phần URL không có query string; `HttpRequest.params.get('q')` đọc query param theo request. Test chỉ kiểm tra `request.url === '/api/courses'` có thể khớp nhầm request cho từ khóa khác; test ở đây xác nhận chính xác A và B.

Không nên cố gọi `first.flush(...)` sau khi request đã canceled để “giả lập response trễ”: bộ kiểm thử HTTP có thể từ chối flush request đã canceled. Trong hệ thống thật, phần việc backend cũ vẫn có thể hoàn tất nhưng **observer đã đóng không nhận response đó**. Nếu một Promise hoặc SDK có side effect độc lập, hãy kiểm thử **generation guard** ở điểm ghi như mục 11.

## 17. Test component hoàn chỉnh: timer, lỗi và destroy

Các test sau áp dụng cho `CourseSearchComponent` ở mục 7, sử dụng `fakeAsync`/`tick` để điều khiển timer 300 ms và `HttpTestingController` để điều khiển HTTP.

~~~typescript
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  fakeAsync, TestBed, tick
} from '@angular/core/testing';
import { CourseSearchComponent } from './course-search.component';

describe('CourseSearchComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('đóng request cũ ngay khi query mới tới', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const testing = TestBed.inject(HttpTestingController);
    const component = fixture.componentInstance;
    fixture.detectChanges();

    component.queryControl.setValue('angular');
    expect(component.state()).toEqual({
      kind: 'waiting', query: 'angular'
    });

    tick(299);
    testing.expectNone(req => req.url === '/api/courses');
    tick(1);

    const first = testing.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'angular'
    );
    expect(component.state()).toEqual({
      kind: 'loading', query: 'angular'
    });

    component.queryControl.setValue('rxjs');
    expect(first.cancelled).toBeTrue(); // KHÔNG chờ 300 ms nữa.
    expect(component.state()).toEqual({
      kind: 'waiting', query: 'rxjs'
    });

    tick(300);
    const second = testing.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'rxjs'
    );
    second.flush([{ id: 20, title: 'RxJS nâng cao' }]);

    expect(component.state()).toEqual({
      kind: 'success',
      query: 'rxjs',
      items: [{ id: 20, title: 'RxJS nâng cao' }]
    });

    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .toContain('RxJS nâng cao');

    fixture.destroy();
    testing.verify({ ignoreCancelled: true });
  }));

  it('lỗi hiện hành không giết nguồn input', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const testing = TestBed.inject(HttpTestingController);
    const component = fixture.componentInstance;
    fixture.detectChanges();

    component.queryControl.setValue('angular');
    tick(300);
    testing.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'angular'
    ).flush('Service unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });
    expect(component.state().kind).toBe('error');

    component.queryControl.setValue('rxjs');
    tick(300);
    testing.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'rxjs'
    ).flush([]);
    expect(component.state()).toEqual({
      kind: 'success', query: 'rxjs', items: []
    });

    fixture.destroy();
    testing.verify();
  }));

  it('destroy trong lúc chờ timer không phát HTTP', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const testing = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.queryControl.setValue('signals');
    tick(200);
    fixture.destroy(); // toSignal unsubscribe, timer được dọn.
    tick(100);

    testing.expectNone(req => req.url === '/api/courses');
    testing.verify();
  }));

  it('destroy trong lúc GET pending làm client request cancelled', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const testing = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.queryControl.setValue('ngrx');
    tick(300);
    const req = testing.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'ngrx'
    );

    fixture.destroy();
    expect(req.cancelled).toBeTrue();
    testing.verify({ ignoreCancelled: true });
  }));
});
~~~

**Giới hạn môi trường:** `fakeAsync` thường phụ thuộc test setup có Zone.js; ở ứng dụng zoneless hay runner dùng fake timers khác, thay bằng cách kiểm soát clock phù hợp, không suy đoán Angular scheduler. Test Angular có giá trị khi nó xác minh **đúng request/query, đúng thời điểm và đúng teardown**; nó vẫn không thể kiểm chứng tác vụ server.

## 18. Marble test: chính sách switchMap không cần Angular

Muốn kiểm tra thuần RxJS, dùng `TestScheduler` để kiểm soát notification bằng virtual time. Ví dụ A phát trước nhưng chưa kịp hoàn tất thì B tới:

~~~typescript
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('marble: request A bị unsubscribe khi B đến', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const query$ = hot('a-b----|', { a: 'A', b: 'B' });
    const a$ = cold('----x|', { x: 'old' });
    const b$ = cold('--y|', { y: 'new' });

    const result$ = query$.pipe(
      switchMap(query => query === 'A' ? a$ : b$)
    );

    // B tại frame 2, y tại frame 4; A chưa phát x ở frame 4.
    expectObservable(result$).toBe('----n--|', { n: 'new' });
    expectSubscriptions(a$.subscriptions).toBe('^-!');
    expectSubscriptions(b$.subscriptions).toBe('--^--!');
  });
});
~~~

Đọc marble:

- Outer A bắt đầu ở frame 0.
- Outer B xuất hiện frame 2; subscription A bị đóng tại frame 2.
- Nếu không bị hủy, A sẽ phát ở frame 4, nhưng observer không nhận kết quả đó.
- Inner B phát ở frame 4 và hoàn tất frame 5.
- Outer complete frame 7, nên toàn chuỗi complete ở frame 7.

Đây là **kiểm thử notification và subscription**, hoàn toàn độc lập với Angular HTTP backend. Nó làm rõ hợp đồng toán tử, nhưng không thử hủy network thật hay công việc server.

## 19. Kiểm chứng giới hạn phía server: cần bằng chứng từ nhiều nguồn

Một lần thấy chữ **(canceled)** trên tab Network của DevTools chưa đủ để kết luận server hủy xử lý. Với yêu cầu hiệu năng hoặc tính đúng đắn backend, hãy dùng request ID/correlation ID xuyên suốt các tầng và thu thập những dấu hiệu khác nhau.

| Điều cần chứng minh | Bằng chứng thích hợp | Không nên suy ra |
| --- | --- | --- |
| Consumer đã unsubscribe | Counter `finalize`, subscription.closed, marble test | Server đã ngừng chạy |
| HttpClient testing backend đánh dấu hủy | `TestRequest.cancelled === true` | Browser production đã abort qua mạng |
| Browser thật đóng request client | Browser network trace, Performance/Fetch/XHR instrumentation | Server không nhận request |
| Server có quan sát disconnect | Server log close/aborted kèm request ID | Handler và DB đã dừng hết |
| Tác vụ downstream đã dừng sớm | Log/service metric nhận AbortSignal, driver cancel acknowledgment | Transaction đã rollback nếu không kiểm tra |
| Mutation đã commit hay chưa | DB transaction log, command status endpoint, event/audit log | Quyết định theo `unsubscribe` phía browser |
| Client không hiện stale data | Test `switchMap` và state/request ID guard | Không có chi phí backend nào phát sinh |

### Kịch bản kiểm thử tích hợp end-to-end

Giả sử backend có endpoint báo cáo tốn 5 giây CPU và có correlation ID:

1. Gửi GET A với ID `rA`; server ghi log “received rA”.
2. Đợi server bắt đầu tính báo cáo A.
3. Từ UI, chuyển sang GET B rồi hủy subscription A.
4. Quan sát client: A không làm đổi state UI; nếu dùng `HttpClient`, request A có thể hiển thị canceled.
5. Quan sát server: `rA` có nhận sự kiện response close không?
6. Quan sát service/DB: công việc A có kiểm tra `AbortSignal` và thực sự dừng sớm không?
7. Lặp lại khi đặt reverse proxy/CDN ở giữa; so sánh vì disconnect có thể được truyền khác nhau.
8. Nếu thay GET bằng lệnh ghi, kiểm tra **commit status** thực tế và retry bằng idempotency key; không suy đoán từ trạng thái network.

### Phân biệt “công việc hoàn tất nhưng response không đến”

Backend có thể hoàn tất công việc A **sau khi client không còn nghe**. Trong trường hợp GET, hậu quả thường là phí tài nguyên không cần thiết; trong POST, có thể là mutation đã commit nhưng browser không biết. Đây là lý do hệ thống phải tách **khả năng hủy transport**, **tính hiệu quả của cancellation trên server** và **ngữ nghĩa giao dịch**.

## 20. NgRx Effects: chọn cancellation theo action

Trong ứng dụng dùng NgRx, một Effect có thể phản ứng với action tìm kiếm và dùng `switchMap`:

~~~typescript
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import {
  coursesSearchRequested,
  coursesSearchSucceeded,
  coursesSearchFailed
} from './courses.actions';
import { CoursesApi } from './courses-api';

export const searchCoursesEffect = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(CoursesApi)
  ) => actions$.pipe(
    ofType(coursesSearchRequested),
    switchMap(({ query }) =>
      api.search(query).pipe(
        map(items => coursesSearchSucceeded({ query, items })),
        catchError(() => of(coursesSearchFailed({
          query,
          message: 'Không tìm kiếm được.'
        })))
      )
    )
  ),
  { functional: true }
);
~~~

`switchMap` ngăn kết quả request tìm kiếm đã unsubscribe phát action success/error xuống cùng Effect. Với request GET, đây thường là hợp đồng phù hợp. Nếu có **nhiều Effects** hoặc SDK bên ngoài tự dispatch action, reducer có thể cần thêm `requestId` để bảo vệ điểm commit:

~~~typescript
// Pseudocode logic reducer: action mang requestId được tạo
// ở lúc phát request, không tạo mới cho mỗi response.
on(coursesSearchSucceeded, (state, action) => {
  if (action.requestId !== state.activeRequestId) {
    return state; // Kết quả cũ không có quyền ghi.
  }
  return {
    ...state,
    status: 'success',
    courses: action.items
  };
});
~~~

**Lưu ý:** snippet reducer là **biến thể có requestId**, không ghép nguyên xi với `coursesSearchSucceeded` ở Effect trước nếu action đó chưa khai báo trường `requestId`. Trong ứng dụng thật, phải thêm requestId nhất quán vào action requested/succeeded/failed và state. Mục đích ở đây là minh họa **gate tại điểm ghi** khi cancellation không thể bao trùm toàn bộ writer.

### Nút lưu không nhất thiết dùng switchMap

Với action “Lưu” là một mutation, `exhaustMap` có thể phù hợp để chặn click trùng trong lúc đang lưu; `concatMap` phù hợp khi từng lệnh ghi cần thực hiện tuần tự; `mergeMap` phù hợp nếu các lệnh độc lập. Dù chọn operator nào, backend vẫn cần hợp đồng idempotency/version phù hợp. **Không có toán tử RxJS nào tự cung cấp giao dịch chính xác một lần trên server.**

## 21. HttpResource, Resource và giới hạn tương tự

Ở những ứng dụng Angular dùng API Resource, request có thể được điều phối theo Signal tham số:

~~~typescript
import { Component, signal } from '@angular/core';
import { httpResource } from '@angular/common/http';

interface Course {
  readonly id: number;
  readonly title: string;
}

@Component({
  selector: 'app-course-resource',
  standalone: true,
  template: `
    @if (course.hasValue()) {
      <h2>{{ course.value().title }}</h2>
    } @else if (course.status() === 'error') {
      <p role="alert">Không tải được khóa học.</p>
    }
  `
})
export class CourseResourceComponent {
  readonly courseId = signal<number | undefined>(undefined);

  readonly course = httpResource<Course>(() => {
    const id = this.courseId();
    return id === undefined
      ? undefined
      : '/api/courses/' + String(id);
  });
}
~~~

`httpResource` dùng HTTP stack Angular và có cơ chế thay/hủy công việc theo tham số; `resource` dùng Promise loader với `abortSignal`; `rxResource` dùng Observable stream. Tuy vậy, giới hạn **“abort client không tự rollback server”** vẫn giữ nguyên.

**Không đọc `resource.value()` vô điều kiện khi Resource ở trạng thái `error`.** Dùng `hasValue()` trước khi đọc; `value()` có thể ném khi Resource lỗi. Resource phù hợp cho GET phản ứng theo tham số, còn mutations thường được điều phối bằng command/HTTP method chuyên biệt với chính sách lưu, retry và idempotency.

## 22. Các lỗi triển khai thường gặp

| Nhận định/cách làm | Vấn đề | Cách sửa |
| --- | --- | --- |
| “Unsubscribe nghĩa là backend đã dừng.” | Chỉ chắc chắn consumer ngừng nghe; server có thể còn chạy | Tách các tầng, đo server riêng |
| “`finalize` chạy nghĩa là request đã hủy.” | `finalize` cũng chạy khi complete/error | Theo dõi nguyên nhân kết thúc riêng |
| “`catchError` bắt được unsubscribe.” | Unsubscribe không phải error notification | Mô hình cancel là transition riêng nếu cần |
| “HttpClient Observable tự gửi request khi gọi get.” | Cold request thường chưa chạy nếu chưa subscribe | Xác định consumer |
| “Hai subscribe luôn chia sẻ một HTTP.” | Cold Observable có thể gửi hai request | Dùng chung instance, `shareReplay` khi cần |
| “Một người hủy shared$ thì request chung hủy.” | Subscriber khác có thể còn giữ upstream | Kiểm tra refCount và số subscriber |
| “`shareReplay` luôn hủy upstream khi view rời.” | `refCount: false` có thể giữ request | Chọn refCount đúng chủ đích |
| Đặt `debounceTime` trước `switchMap` nhưng muốn hủy ngay | Event mới tới switchMap chậm | Đặt timer bên trong inner của outer switchMap |
| Đặt `takeUntil` trước `switchMap` | Inner có thể tiếp tục khi outer complete | Đặt takeUntil cuối chain muốn hủy |
| Dùng `switchMap` cho mọi POST | Có thể bỏ qua kết quả của mutation đã commit | Chọn operator theo nghiệp vụ; idempotency |
| Cho rằng `from(Promise)` tạo abort | Promise vẫn chạy | Gate kết quả + API cancel nếu có |
| Để Promise cũ tự `store.set` | Stale state sau A → B → A | Generation/requestId guard tại điểm ghi |
| Trong `finalize` cũ luôn `loading=false` | Spinner của request mới bị tắt | State theo request ID hoặc inner stream |
| `catchError(() => of([]))` ở mọi HTTP | Che khác biệt lỗi và kết quả rỗng | Discriminated union success/error |
| Test chỉ gọi `http.verify({ ignoreCancelled: true })` | Không chứng minh request cụ thể bị hủy | Assert `TestRequest.cancelled` |
| Test hủy HttpClient rồi kết luận DB rollback | Không có server thật trong HttpTestingController | Integration test/server audit riêng |
| Server truyền AbortSignal vào hàm không kiểm tra nó | Tác vụ downstream vẫn chạy | Hỗ trợ cooperative cancellation thật |
| Chọn key cache không theo user/tenant | Dễ tái sử dụng dữ liệu sai ngữ cảnh | Phân vùng cache và reset khi đổi identity |
| Retry POST sau timeout mà không idempotency | Có thể ghi trùng | Trạng thái command + idempotency key |

## 23. Checklist triển khai HTTP phản ứng an toàn

Khi cần “hủy request cũ”:

1. **Phân loại tác vụ:** GET đọc hay command POST/PUT/DELETE? Có side effect server không?
2. **Xác định owner:** template `AsyncPipe`, `toSignal`, component, feature service hay root service?
3. **Kiểm tra nguồn thật:** `HttpClient` cold, shared/cache `shareReplay` hay SDK Promise không abort?
4. **Chọn điểm thay thế:** `switchMap` cần nhận event mới ngay hay sau debounce? Có refresh cùng query không?
5. **Chọn lifecycle:** khi view destroy, chain có teardown toàn bộ inner không? `takeUntilDestroyed` có đứng sau higher-order operator không?
6. **Tách trạng thái UI:** idle/waiting/loading/success/error, không báo lỗi cho hủy hợp lệ.
7. **Bảo vệ điểm ghi:** nếu nhiều writer hoặc SDK không abort, dùng generation/request ID và kiểm tra đúng identity.
8. **Đánh giá sharing:** `refCount` và subscriber khác có khiến request còn chạy không?
9. **Đánh giá server:** proxy có truyền disconnect? Handler/DB có hỗ trợ cancellation hợp tác không?
10. **Đánh giá mutation:** idempotency key, command status và đối soát server sau timeout/disconnect.
11. **Kiểm thử theo tầng:** marble cho operator, HttpTestingController cho client, browser/network cho transport và backend logs cho server.
12. **Không khẳng định quá dữ kiện:** hủy subscription thành công **không đồng nghĩa** giao dịch server chưa thực hiện.

## 24. Bài tập thực hành: search, tải chi tiết và lệnh đăng ký học

**Bối cảnh:** ứng dụng Angular có danh sách khóa học, ô tìm kiếm và nút **Đăng ký học**. Các endpoint:

~~~text
GET  /api/courses?q=angular
GET  /api/courses/:id
POST /api/enrollments
GET  /api/enrollments/commands/:commandId
~~~

Giả định:

- Khi nhập từ khóa mới, **request GET cũ phải không còn quyền cập nhật UI ngay lập tức**.
- Chỉ gửi GET tìm kiếm nếu từ khóa dài từ hai ký tự; đợi 250 ms trước khi gửi.
- Màn hình đóng khi GET đang chờ phải dọn timer và subscription.
- Khi chuyển khóa A → B, chỉ hiển thị chi tiết B.
- Nhấn **Đăng ký học** là **một command có side effect**. Mất kết nối không đủ để biết đã commit hay chưa.
- Backend hỗ trợ `commandId` và idempotency theo tài khoản cho lệnh đăng ký.
- Một SDK phụ trợ chỉ trả Promise và không hỗ trợ abort; kết quả muộn không được ghi đè state mới.

### Nhiệm vụ

1. Vẽ chuỗi `query$ → switchMap → timer(250) → HttpClient GET` sao cho outer thấy event mới trước timer.
2. Mô hình state tìm kiếm bằng union phân biệt `idle`, `waiting`, `loading`, `success` và `error`.
3. Tạo component `OnPush` dùng `toSignal` hoặc `AsyncPipe`; giải thích ai unsubscribe khi component bị hủy.
4. So sánh `shareReplay({ bufferSize: 1, refCount: true })` với `refCount: false` khi hai tab đang dùng chung một request.
5. Viết test `HttpTestingController` xác nhận A bị `cancelled` khi query B tới.
6. Viết test destroy khi timer chưa hết: không có GET được tạo sau khi view hủy.
7. Dùng generation token hoặc requestId để ngăn kết quả Promise A ghi đè B.
8. Mô tả cách server xác nhận trạng thái thực của lệnh `POST /api/enrollments` khi browser mất kết nối, không auto-retry tùy tiện.
9. Đề xuất instrumentation để phân biệt **client abort** với **backend job thật sự dừng**.

### Gợi ý tự đối chiếu

~~~mermaid
flowchart TD
    QUERY["Input mới"] --> SWITCH["Outer switchMap"]
    SWITCH -->|"hủy inner cũ ngay"| CANCEL["Unsubscribe timer / GET cũ"]
    SWITCH --> WAIT["timer(250)"]
    WAIT --> HTTP["GET query mới"]
    HTTP --> STATE["success hoặc error"]
    STATE --> UI["Angular OnPush view"]
    COMMAND["Click Đăng ký"] --> ENROLL["Command stream riêng"]
    ENROLL --> SERVER["Server idempotency + command status"]
    SERVER --> VERIFY["Đối soát khi kết nối không chắc chắn"]
~~~

Đồ thị chia tách hai loại công việc: GET tìm kiếm có thể thay thế **theo query**, còn command đăng ký học không được tự coi là “chưa xảy ra” chỉ vì consumer unsubscribe. Khi dùng `switchMap` cho GET, chính sách hủy request B không ảnh hưởng tính đúng đắn của một POST có owner và định danh command khác.

Kiểm tra tư duy với ba phát biểu:

- “`req.cancelled === true` chứng minh HttpTestingController ghi nhận hủy request phía client” — **đúng trong phạm vi test**.
- “`req.cancelled === true` chứng minh server không xử lý POST” — **sai**.
- “`switchMap` cùng requestId guard có thể ngăn state UI nhận kết quả cũ trong những mô hình phù hợp” — **đúng**, nhưng không tự làm transaction server rollback.

## Tài liệu tham khảo

- [Angular: HTTP client — Making requests](https://angular.dev/guide/http/making-requests) — Observable từ HttpClient, subscribe và hủy request.
- [Angular: Testing HTTP requests](https://angular.dev/guide/http/testing) — `HttpTestingController`, `TestRequest` và `verify`.
- [Angular: RxJS interoperability with Signals](https://angular.dev/ecosystem/rxjs-interop) — `toSignal` và lifecycle.
- [Angular: HttpResource](https://angular.dev/guide/http/http-resource) — HTTP đọc phản ứng theo tham số.
- [RxJS: switchMap](https://rxjs.dev/api/operators/switchMap) và [RxJS: shareReplay](https://rxjs.dev/api/operators/shareReplay) — chính sách thay inner và sharing.

## Tổng kết

**Hủy đăng ký HttpClient là một thao tác trên subscription của consumer.** Với HTTP Observable thông thường, teardown được truyền tới backend XHR/Fetch của Angular nên request phía client có thể bị abort; `switchMap` giúp đóng request cũ khi đầu vào mới tới; `AsyncPipe`, `toSignal` và `takeUntilDestroyed` giúp dọn đúng vòng đời component. Nhưng khả năng hủy phụ thuộc **nguồn thực**, cách chia sẻ bằng `shareReplay`, interceptor và việc SDK có hỗ trợ abort hay không. **Không suy ra backend đã dừng, DB đã rollback hoặc POST chưa commit chỉ vì client unsubscribe.** Hãy kiểm thử RxJS notification, `TestRequest.cancelled` và cleanup ở frontend; đồng thời dùng log/correlation ID, cancellation hợp tác, idempotency và đối soát ở backend khi yêu cầu nghiệp vụ đòi hỏi.
