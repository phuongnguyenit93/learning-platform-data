# Nhận diện HTTP hoặc công việc bị chạy lại do nhiều subscription

Một màn hình Angular chỉ cần danh sách khóa học một lần, nhưng tab Network lại hiển thị **hai hoặc ba request GET giống nhau**. Đôi khi request xuất hiện lại khi người dùng chuyển tab, đóng/mở một nhánh `@if` hoặc khi một component mới được khởi tạo. Trước khi đổ lỗi cho máy chủ, hãy kiểm tra: **đã có bao nhiêu subscription tới nguồn dữ liệu, và chúng có thật sự chia sẻ cùng một nguồn hay không?**

Đây là bài thuộc chương **Chia sẻ và cache** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi học tập của mô-đun là tổ chức trạng thái và sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài này đi từ việc **nhận diện công việc chạy lặp lại** tới các quyết định chia sẻ đúng vòng đời và kiểm chứng số request bằng kiểm thử.

## 1. Mục tiêu

Sau bài học, bạn có thể:

1. Phân biệt một **Observable cold** tạo công việc riêng cho mỗi subscriber với một nguồn **hot** dùng chung sự kiện.
2. Nhìn ra những nguyên nhân phổ biến tạo HTTP trùng: nhiều `subscribe`, nhiều `AsyncPipe`, nhiều lần `toSignal`, gọi phương thức tạo Observable lặp lại hoặc đặt `shareReplay` sai vị trí.
3. Chọn đúng `share`, `shareReplay`, `refCount` và bộ nhớ đệm có vòng đời thích hợp; biết khi nào **chỉ chia sẻ request đang chạy** khác với **cache kết quả đã hoàn tất**.
4. Thiết kế một service Angular cung cấp luồng trạng thái dùng chung, có thao tác refresh, hủy HTTP cũ và xử lý lỗi không làm chết nguồn điều khiển.
5. Đọc đúng giới hạn của cache: tính mới, vô hiệu hóa, danh tính người dùng, lỗi, bộ nhớ và tác vụ ghi.
6. Dùng `HttpTestingController` và `TestScheduler` để đo số lần subscribe, số HTTP request, việc hủy và hành vi replay.

## 2. Một Observable không nhất thiết tương đương một công việc

`Observable<T>` mô tả **cách** lấy hoặc phát dữ liệu. Với nguồn *cold*, gọi `subscribe()` là một lần thực hiện riêng của mô tả đó. Với nguồn *hot*, nhiều subscriber có thể quan sát cùng một tiến trình phát đang diễn ra.

### 2.1. HTTP Angular mặc định là cold

```ts
import { HttpClient } from '@angular/common/http';

interface Course {
  id: string;
  title: string;
}

// Trong service/component đã nhận http: HttpClient:
const courses$ = http.get<Course[]>('/api/courses');

courses$.subscribe(courses => console.log('A', courses));
courses$.subscribe(courses => console.log('B', courses));
// Thông thường có HAI HTTP GET tới /api/courses.
```

`HttpClient.get(...)` trả một Observable **cold**. Tạo `courses$` chưa gửi request; mỗi subscription vào Observable này thông thường bắt đầu một request. Hai subscriber có cùng URL nhưng không tự động dùng chung kết quả.

```text
                                  ┌── subscribe A ── HTTP GET #1 ── response A
http.get('/api/courses') ────────┤
                                  └── subscribe B ── HTTP GET #2 ── response B
```

**Không nên kết luận rằng HTTP chỉ được gọi hai lần vì có hai chỗ gọi `http.get` trong mã.** Một lệnh gọi `http.get` tạo ra một Observable; nếu Observable ấy được subscribe nhiều lần, nó vẫn có thể tạo nhiều request.

### 2.2. Ví dụ thuần RxJS: đếm số lần nguồn thực sự chạy

```ts
import { defer, of } from 'rxjs';

let executions = 0;

const work$ = defer(() => {
  executions++;
  console.log('Chạy công việc lần:', executions);
  return of('Kết quả');
});

work$.subscribe(console.log);
work$.subscribe(console.log);

// Chạy công việc lần: 1
// Kết quả
// Chạy công việc lần: 2
// Kết quả
```

`defer` gọi factory **mỗi khi có subscription**, nên đây là cách dễ thấy ranh giới khởi động công việc. `of` phát đồng bộ rồi hoàn tất; vì thế mỗi subscription tự chạy trọn nguồn.

### 2.3. Nguồn hot có hợp đồng khác

```ts
import { Subject } from 'rxjs';

const events$ = new Subject<number>();

events$.subscribe(value => console.log('A:', value));
events$.subscribe(value => console.log('B:', value));
events$.next(10);
// A: 10
// B: 10
```

Hai subscriber cùng nghe một lần `events$.next(10)`. Tuy nhiên `Subject` **không replay giá trị đã phát trước lúc một subscriber đăng ký**; tạo `Subject` cũng không tự động biến HTTP cold thành request dùng chung. Khi cần chia sẻ HTTP, thường dùng `share` hoặc `shareReplay` tại đúng ranh giới.

## 3. Chẩn đoán một GET bị gửi hai lần

Trước khi sửa mã, hãy xác định **nguồn nào** tạo request và **ai** subscribe vào nó. Một quy trình gọn:

1. Xác định URL, phương thức HTTP, params và thời điểm request phát trong tab Network; phân biệt request `OPTIONS` tiền kiểm CORS với request GET thực tế.
2. Đặt dấu quan sát **trước chỗ chia sẻ** để xem mỗi lần subscribe nguồn và mỗi lần teardown. Đừng chỉ log ở cuối pipeline vì log đó chạy một lần cho mỗi subscriber đầu ra.
3. Kiểm tra template có nhiều `| async` trên cùng Observable cold, hoặc một biểu thức gọi hàm tạo Observable.
4. Kiểm tra component có vừa `toSignal`, vừa `subscribe` thủ công, hoặc nhiều component cùng sử dụng một service nhưng mỗi nơi gọi hàm tạo Observable mới.
5. Kiểm tra retry, refresh, lifecycle và các hành động điều hướng: request mới có thể là **cố ý**, không phải duplication.

### Gắn probe chính xác vào nguồn

```ts
import { defer, finalize, tap } from 'rxjs';

let sourceSubscriptions = 0;

const observedCourses$ = defer(() => {
  const id = ++sourceSubscriptions;
  console.log('[HTTP] bắt đầu subscription nguồn', id);

  return http.get<Course[]>('/api/courses').pipe(
    tap({
      next: () => console.log('[HTTP] đã nhận response cho', id),
      error: error => console.error('[HTTP] lỗi của', id, error)
    }),
    finalize(() => console.log('[HTTP] teardown', id))
  );
});

observedCourses$.subscribe();
observedCourses$.subscribe();
// Hai log "bắt đầu subscription nguồn" => hai lượt subscribe nguồn.
```

`finalize` chạy khi complete, error **hoặc unsubscribe**, nên **một log teardown không chứng minh request lỗi**. Dùng log này trong môi trường phát triển để quan sát vòng đời; tránh ghi response chứa dữ liệu nhạy cảm vào production log.

**Một lưu ý về network:** trình duyệt có thể phục vụ một GET từ HTTP cache, service worker hoặc cache trung gian. Khi đó có hai subscription và hai lần chạy pipeline ở client, dù không nhất thiết có hai lượt đến server. Để kiểm tra số lần thực sự subscribe nguồn Angular, dùng probe và `HttpTestingController`; để đo lượng traffic thực tế, kết hợp dữ liệu network/server.

## 4. Những cách vô tình tạo thêm subscription trong Angular

### 4.1. Hai `AsyncPipe` có thể tạo hai HTTP request

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';

interface Course {
  id: string;
  title: string;
}

@Component({
  selector: 'app-courses-wrong',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <p>Số khóa học: {{ (courses$ | async)?.length }}</p>
    @for (course of (courses$ | async) ?? []; track course.id) {
      <p>{{ course.title }}</p>
    }
  `
})
export class CoursesWrongComponent {
  private readonly http = inject(HttpClient);
  readonly courses$ = this.http.get<Course[]>('/api/courses');
}
```

Trong ví dụ này có **hai vị trí `AsyncPipe`**, mỗi vị trí tự subscribe vào `courses$`. Vì `courses$` là HTTP Observable cold và chưa chia sẻ, thường phát sinh **hai GET**.

Cách sửa khi chỉ một view dùng dữ liệu: subscribe **một lần** và tái sử dụng giá trị trong template.

```ts
@Component({
  selector: 'app-courses-once',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (courses$ | async; as courses) {
      <p>Số khóa học: {{ courses.length }}</p>
      @for (course of courses; track course.id) {
        <p>{{ course.title }}</p>
      }
    }
  `
})
export class CoursesOnceComponent {
  private readonly http = inject(HttpClient);
  readonly courses$ = this.http.get<Course[]>('/api/courses');
}
```

Ở đây chỉ có **một `AsyncPipe`** trong nhánh template nên một subscription tại một thời điểm. Với một HTTP trả `[]`, giá trị mảng rỗng vẫn truthy trong JavaScript nên nhánh `@if` được hiển thị; trường hợp `null`/`undefined` cần thiết kế state riêng.

### 4.2. `toSignal` tự subscribe; đừng tạo nhiều lần

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Hai lời gọi riêng có thể tạo hai subscription vào cùng HTTP cold:
const first = toSignal(courses$, { initialValue: [] as Course[] });
const second = toSignal(courses$, { initialValue: [] as Course[] });
```

`toSignal` **subscribe ngay** khi được gọi trong Angular injection context. Nó không miễn phí và cũng không tự chia sẻ subscription giữa hai lời gọi. Nếu component cần cùng một giá trị ở nhiều vị trí, thường chỉ tạo **một Signal** và đọc nó nhiều lần:

```ts
// Bên trong class component, tại field initializer:
readonly courses = toSignal(this.courses$, {
  initialValue: [] as Course[]
});

// Template có thể đọc courses() nhiều lần mà không tạo thêm subscription.
```

`AsyncPipe` và `toSignal` đều có cơ chế dọn subscription theo vòng đời tương ứng. Nhưng **dọn đúng không đồng nghĩa không từng có request trùng**. Một component vừa `subscribe` để log, vừa tạo `toSignal` từ cùng HTTP cold cũng có thể gây hai request.

### 4.3. Một phương thức có tên “getCached” chưa chắc cache

```ts
// Trong service:
getCourses$() {
  return this.http.get<Course[]>('/api/courses').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}

// Hai lời gọi tạo HAI instance Observable có shareReplay riêng:
const a$ = service.getCourses$();
const b$ = service.getCourses$();
a$.subscribe();
b$.subscribe();
// Thường vẫn có HAI GET.
```

`shareReplay` chia sẻ giữa những subscriber của **cùng một Observable đã được chia sẻ**, không tự chia sẻ giữa những Observable khác nhau do hai lần gọi factory tạo ra. Đây là nguyên nhân rất thường bị bỏ sót.

Tương tự, không nên viết biểu thức kiểu `getCourses$() | async` trong template khi hàm mỗi lần gọi trả Observable mới. Angular có thể gặp một Observable identity mới ở các lần đánh giá biểu thức, từ đó unsubscribe/resubscribe và tạo request lặp. Hãy lưu Observable ở field có danh tính ổn định hoặc tổ chức service giữ một luồng dùng chung.

## 5. `share`: chia sẻ subscription đang hoạt động

`share()` biến một Observable cold thành một nguồn được **multicast** tới các subscriber cùng lúc. Với cấu hình mặc định, nó thường dùng Subject nội bộ và reset khi nguồn error, complete hoặc khi số người nghe giảm về 0.

```ts
import { defer, share, Subject } from 'rxjs';

let executions = 0;

const source$ = defer(() => {
  executions++;
  return new Subject<number>(); // Chỉ minh họa việc tạo nguồn.
});

const shared$ = source$.pipe(share());
const first = shared$.subscribe();
const second = shared$.subscribe();

console.log(executions); // 1: hai subscriber cùng chia sẻ một source.
first.unsubscribe();
second.unsubscribe();
```

Ví dụ trên minh họa số lần tạo nguồn; `Subject` nội bộ không tự phát giá trị. Khi cả hai subscriber còn hoạt động, `share` chỉ subscribe một lần vào `source$`.

Với HTTP:

```ts
import { share } from 'rxjs';

const sharedRequest$ = http.get<Course[]>('/api/courses').pipe(
  share()
);

sharedRequest$.subscribe(courses => console.log('A', courses));
sharedRequest$.subscribe(courses => console.log('B', courses));
// Nếu A và B subscribe trước response: dùng chung một HTTP request.
```

Nhưng **`share` không replay giá trị cuối** cho người đến muộn sau khi source đã hoàn tất:

```text
t0: Subscriber A ────────┐
                         ├──── shared HTTP #1 ─── response ── complete
t1: Subscriber B ────────┘
t2: Subscriber C (đến sau complete) ───── HTTP #2 (share reset)
```

`share` phù hợp khi mục tiêu là **khử trùng request đang chạy** mà không cần giữ kết quả sau khi nguồn complete. Đừng coi nó là cache cho người đến sau.

## 6. `shareReplay`: chia sẻ và phát lại giá trị đã có

`shareReplay({ bufferSize: 1, refCount: true })` thường được dùng khi nhiều subscriber cần cùng dữ liệu và subscriber đến sau muốn nhận **giá trị gần nhất**.

```ts
import { shareReplay } from 'rxjs';

const sharedCourses$ = http.get<Course[]>('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

const a = sharedCourses$.subscribe(courses => console.log('A', courses));
const b = sharedCourses$.subscribe(courses => console.log('B', courses));
// A và B cùng chờ: một HTTP GET.

// Sau khi HTTP trả thành công và hoàn tất:
const c = sharedCourses$.subscribe(courses => console.log('C', courses));
// C thường nhận giá trị đã replay, không gửi lại GET.
```

**Hai điều kiện của ví dụ:** (1) mọi subscriber dùng đúng đối tượng `sharedCourses$`; (2) HTTP đã phát ít nhất một giá trị để replay. Với `HttpClient` thông thường, nguồn finite sẽ complete sau response.

### Khác nhau khi một subscriber đến muộn

| Cấu trúc | Người nghe cùng lúc trước response | Người nghe mới sau khi HTTP complete |
| --- | --- | --- |
| `http.get(...)` cold, không chia sẻ | Mỗi người một request | Request mới |
| `http.get(...).pipe(share())` | Chia sẻ request khi subscription chồng nhau | Thường tạo request mới vì mặc định reset khi complete |
| `http.get(...).pipe(shareReplay({ bufferSize: 1, refCount: true }))` | Chia sẻ request đang chạy | Nhận lại dữ liệu đã cache sau complete, với cùng instance Observable |

### `refCount` thực sự làm gì?

`refCount: true` yêu cầu `shareReplay` ngừng subscribe vào nguồn khi **không còn subscriber**, nếu nguồn còn đang hoạt động. Hành vi với request HTTP hữu hạn cần phân biệt:

1. A và B cùng subscribe request X: chỉ một subscription tới nguồn.
2. A unsubscribe khi X đang chờ: B vẫn nghe, request X không bị hủy.
3. B unsubscribe **trước khi X complete**, khiến số subscriber về 0: nguồn được unsubscribe; Angular `HttpClient` có thể abort X. Lần subscribe sau sẽ tạo một request mới.
4. Nếu X đã phát kết quả và **complete**, `shareReplay` mặc định giữ kết quả replay của nguồn complete; subscriber đến sau cùng instance thường nhận cache cũ mà không re-fetch.

```text
Lượt 1:      A subscribe ─┐
                         ├── HTTP X đang chạy
             B subscribe ─┘
             A unsubscribe    (B còn -> X vẫn tiếp tục)
             B unsubscribe    (0 người nghe, X chưa complete -> hủy X)

Lượt 2:      C subscribe ──── HTTP Y mới
             Y response, complete -> buffer giữ dữ liệu để replay cho D
```

**`refCount: true` không phải chính sách TTL**. Nó không có nghĩa “cứ hết người nghe là mọi kết quả HTTP đã complete bị xóa”. Đây là khác biệt quan trọng khi cần kiểm soát thời hạn dữ liệu.

### Nguy cơ khi `refCount: false` với nguồn dài hạn

```ts
import { interval, shareReplay } from 'rxjs';

const ongoing$ = interval(1000).pipe(
  shareReplay({ bufferSize: 1, refCount: false })
);
```

Với nguồn **không tự complete** như `interval`, nếu luồng `ongoing$` từng được subscribe, `refCount: false` có thể giữ source subscription hoạt động dù không còn người nghe. Nó có thể tiêu tốn timer, WebSocket, bộ nhớ hoặc CPU. `refCount: true` thường hợp lý hơn khi muốn dừng công việc dài hạn lúc không còn subscriber, nhưng cần thiết kế lại hành vi khi người nghe quay lại.

## 7. Vị trí đặt `shareReplay` quyết định phần công việc được chia sẻ

Trong luồng tìm kiếm, có thể đặt `shareReplay` sau `switchMap` để chia sẻ cả subscription tới nguồn query và HTTP.

### Dễ sai: chỉ chia sẻ từng inner, còn outer có hai subscription

```ts
const searchResults$ = queryChanges$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', { params: { q: query } }).pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    )
  )
);

searchResults$.subscribe();
searchResults$.subscribe();
```

Ở đây **hai subscription vào `searchResults$`** tạo **hai subscription riêng tới `queryChanges$`**. Khi query phát, mỗi lời gọi `switchMap` tạo một HTTP Observable **khác nhau**, mỗi cái lại có bộ `shareReplay` riêng. Kết quả thường vẫn **hai request cho cùng query**.

### Đúng: chia sẻ kết quả sau khi ghép toàn bộ pipeline

```ts
const searchResults$ = queryChanges$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', { params: { q: query } })
  ),
  shareReplay({ bufferSize: 1, refCount: true })
);

searchResults$.subscribe();
searchResults$.subscribe();
// Khi cả hai đang nghe cùng searchResults$, một subscription nguồn query
// và một HTTP cho mỗi query do pipeline chia sẻ xử lý.
```

Hãy đặt toán tử chia sẻ ở ranh giới thực sự muốn chia sẻ. `shareReplay` sau `switchMap` cũng có nghĩa subscriber đến muộn có thể nhận **kết quả query trước** trước khi có response mới; giao diện phải biết kết quả đó gắn với query nào. Nếu cần trạng thái `loading`/`success` có khóa query, hãy cache cả state có ngữ cảnh hoặc quản lý cache theo khóa.

### `tap` trước hoặc sau chia sẻ

```ts
const shared$ = http.get<Course[]>('/api/courses').pipe(
  tap(() => console.log('Nguồn đã nhận dữ liệu')),
  shareReplay({ bufferSize: 1, refCount: true }),
  tap(() => console.log('Một subscriber nhận dữ liệu'))
);
```

`tap` **trước `shareReplay`** chạy theo các lần phát của subscription nguồn: thường một lần cho một HTTP response chung. `tap` **sau `shareReplay`** chạy một lần **cho mỗi subscriber** nhận giá trị, kể cả khi nhận từ replay cache. Số log từ một `tap` không đúng vị trí có thể khiến bạn tưởng là nhiều request.

## 8. Angular hoàn chỉnh: một service chia sẻ dữ liệu và hỗ trợ refresh

Yêu cầu: nhiều component có thể dùng dữ liệu khóa học; chỉ một HTTP khi cùng lắng nghe; lần làm mới chủ động phải tạo dữ liệu mới; HTTP đang chạy bị thay thế thì kết quả cũ không cập nhật state; lỗi một request không kết thúc luồng chờ refresh.

Thay vì gọi `http.get` trong mỗi component, tạo **một Observable ổn định** trong service. Sử dụng `Subject` để thông báo refresh, `switchMap` để chuyển sang HTTP mới và `shareReplay` **cuối pipeline** để các subscriber chia sẻ cả quá trình.

### 8.1. Service giữ một luồng state duy nhất

Giả định backend `GET /api/courses` trả JSON `Course[]` và ứng dụng đã đăng ký `provideHttpClient()`.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Subject, catchError, map, of, shareReplay,
  startWith, switchMap
} from 'rxjs';

export interface Course {
  id: string;
  title: string;
}

export type CoursesState =
  | { status: 'loading'; courses: Course[] }
  | { status: 'success'; courses: Course[] }
  | { status: 'error'; courses: Course[]; message: string };

@Injectable({ providedIn: 'root' })
export class CoursesStore {
  private readonly http = inject(HttpClient);
  private readonly refreshRequested$ = new Subject<void>();

  // Field được tạo một lần cho mỗi instance CoursesStore.
  readonly state$ = this.refreshRequested$.pipe(
    startWith(void 0),
    switchMap(() =>
      this.http.get<Course[]>('/api/courses').pipe(
        map((courses): CoursesState => ({
          status: 'success',
          courses
        })),
        catchError(() => of<CoursesState>({
          status: 'error',
          courses: [],
          message: 'Không tải được danh sách khóa học.'
        })),
        startWith({
          status: 'loading',
          courses: []
        } as CoursesState)
      )
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  refresh(): void {
    this.refreshRequested$.next();
  }
}
```

**Đọc pipeline theo thứ tự:**

1. `refreshRequested$` là nguồn sự kiện điều khiển. `startWith(void 0)` bổ sung lần tải đầu **khi có subscriber đầu tiên**, không phải khi service được inject.
2. `switchMap` thay thế request cũ khi refresh mới đến. Với `HttpClient`, hủy subscription sẽ yêu cầu abort request còn chạy phía client; nó không hoàn tác một thao tác ghi đã đến server (ví dụ này chỉ dùng GET).
3. `startWith(loading)` nằm **trong inner HTTP**, vì thế mỗi lần refresh phát trạng thái loading trước response.
4. `catchError` cũng nằm **trong inner**, đổi HTTP lỗi thành `error` rồi inner complete. Nguồn `refreshRequested$` ngoài vẫn hoạt động để người dùng thử lại.
5. `shareReplay` ở **cuối cùng**, nên hai component subscribe `state$` đồng thời chỉ tạo một subscription vào cả luồng refresh và HTTP.
6. `refCount: true` cho phép dừng nguồn refresh/HTTP khi không còn người nghe. Khi người nghe quay lại sau khi tất cả rời đi, luồng nguồn chưa complete có thể được subscribe lại và `startWith` kích hoạt tải mới. Đây là chính sách **khi có người dùng thì tải**, không phải cache xuyên toàn bộ vòng đời ứng dụng.

**Lưu ý:** `CoursesStore` được khai báo `providedIn: 'root'` để các component nhận cùng instance trong phạm vi root injector. Nếu một component/route tự khai báo `providers: [CoursesStore]`, nó có thể tạo service instance khác, mỗi instance có pipeline và cache riêng. Cùng class service không đồng nghĩa cùng instance.

### 8.2. Component dùng `toSignal` một lần

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { CoursesStore, CoursesState } from './courses.store';

@Component({
  selector: 'app-courses',
  standalone: true,
  template: `
    <button type="button" (click)="reload()">Làm mới</button>

    @if (state(); as current) {
      @switch (current.status) {
        @case ('loading') { <p>Đang tải khóa học...</p> }
        @case ('error') { <p role="alert">{{ current.message }}</p> }
        @case ('success') {
          <p>Có {{ current.courses.length }} khóa học.</p>
        }
      }

      @for (course of current.courses; track course.id) {
        <p>{{ course.title }}</p>
      } @empty {
        @if (current.status === 'success') {
          <p>Không có khóa học.</p>
        }
      }
    }
  `
})
export class CoursesComponent {
  private readonly store = inject(CoursesStore);
  readonly state = toSignal(this.store.state$, {
    initialValue: {
      status: 'loading',
      courses: []
    } as CoursesState
  });

  reload(): void {
    this.store.refresh();
  }
}
```

`toSignal` tạo **một subscription** từ component này tới `CoursesStore.state$` và tự dọn theo vòng đời component. Nếu component khác dùng cùng service cũng subscribe `state$`, hai component sẽ chia sẻ request nhờ `shareReplay` trong service. Template có thể đọc `state()` nhiều lần mà không tạo subscription HTTP mới.

### 8.3. Có nên gọi `refresh()` khi chưa có subscriber?

Không có subscriber thì `refCount: true` ngắt pipeline nguồn, còn `Subject` không lưu sự kiện. Nếu gọi `refresh()` lúc chưa ai nghe, sự kiện đó bị bỏ; khi subscriber đầu tiên xuất hiện, `startWith(void 0)` vẫn tạo một lần tải mới. Đây là hành vi hợp lệ cho mô hình **refresh dành cho view đang hoạt động**.

Nếu bài toán cần hàng đợi refresh tồn tại khi không có view, cache xuyên navigation, hoặc đồng bộ nền, nên dùng một store/service có trạng thái và vòng đời được thiết kế riêng; không mặc định kỳ vọng `Subject + shareReplay` cung cấp điều đó.

## 9. Chia sẻ HTTP khác với thiết kế cache lâu dài

Chia sẻ một request đang chạy chưa phải là toàn bộ bài toán cache. Một hệ thống cache phải trả lời: **khóa cache là gì, dữ liệu được giữ bao lâu, ai có thể đọc, khi nào vô hiệu hóa và lúc refresh thất bại phải làm gì?**

| Nhu cầu | Cấu trúc gợi ý | Điều phải xác định |
| --- | --- | --- |
| Hai nơi xem cùng một GET đang pending | `share()` hoặc `shareReplay(...)` trên cùng instance | Có cần replay sau complete? |
| Widget xuất hiện muộn vẫn cần giá trị gần nhất | `shareReplay({ bufferSize: 1, refCount: true })` | Giá trị cũ còn hợp lệ đến khi nào? |
| Mỗi lần bấm “Làm mới” phải gửi GET mới | `refresh$.pipe(startWith(...), switchMap(httpGet), shareReplay(...))` | Hủy request cũ hay chờ request cũ? |
| Cache riêng theo từ khóa hoặc ID | `Map<key, Observable<Result>>` do service quản lý | Eviction, TTL, race, quyền truy cập |
| Dữ liệu dùng chung toàn feature | NgRx Store/selectors hoặc service trạng thái có lifecycle rõ | Action refresh, stale/loading/error, cleanup |

### 9.1. Cache theo khóa: giữ đúng danh tính Observable

Ví dụ rút gọn trong một service Angular:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class CourseDetailCache {
  private readonly http = inject(HttpClient);
  private readonly entries = new Map<string, Observable<Course>>();

  getById(id: string): Observable<Course> {
    const existing = this.entries.get(id);
    if (existing) return existing;

    const request$ = this.http
      .get<Course>('/api/courses/' + encodeURIComponent(id))
      .pipe(
        shareReplay({ bufferSize: 1, refCount: true })
      );

    this.entries.set(id, request$);
    return request$;
  }

  invalidate(id: string): void {
    this.entries.delete(id);
  }

  clear(): void {
    this.entries.clear();
  }
}
```

Nếu A và B cùng gọi `getById('c1')`, Map trả cùng Observable cho cả hai. Chúng có thể chia sẻ HTTP pending và nhận cache sau complete. Nếu gọi `invalidate('c1')`, **lần gọi `getById` sau** sẽ tạo Observable mới. Điều này không tự unsubscribe những subscriber **đã giữ Observable cũ**.

**Hạn chế cố ý của ví dụ:** đây là cache đơn giản để học **danh tính và invalidation**, chưa có TTL/giới hạn kích thước/kiểm soát auth. `Map` giữ tham chiếu đến mọi ID đã tra, có thể tăng bộ nhớ không giới hạn nếu không dọn. Với HTTP lỗi, `shareReplay` có thể reset để lần subscribe sau thử lại, nhưng **Map vẫn giữ tham chiếu Observable**; chính sách retry/invalidate phải được thiết kế tường minh.

### 9.2. TTL không phải `windowTime`

`shareReplay({ bufferSize: 1, windowTime: 60_000, refCount: true })` giới hạn **thời gian giá trị được lưu trong bộ replay**. Nó **không tự tạo một HTTP GET mới** sau 60 giây. Với nguồn HTTP đã complete, subscriber đến sau khi giá trị cũ hết cửa sổ replay có thể gặp **complete mà không nhận giá trị**, chứ không phải được refresh.

Muốn TTL thực sự, service phải quyết định **khi nào thay Observable cache bằng một Observable mới**, hoặc phát sự kiện refresh vào một pipeline chung. Phân biệt:

- **Replay window:** một giá trị còn được phát lại cho người đến muộn trong bao lâu.
- **TTL/invalidation:** khi nào kết quả không còn hợp lệ và cần gọi lại nguồn.
- **Stale-while-revalidate:** có được hiển thị dữ liệu cũ trong khi request mới chạy hay không.

Chúng là ba chính sách khác nhau; chỉ thêm một operator không giải quyết đồng thời cả ba.

### 9.3. Dữ liệu người dùng và phân quyền

Không dùng một cache chung theo URL đơn giản cho dữ liệu có phụ thuộc danh tính tài khoản, tenant, ngôn ngữ hoặc quyền. Nếu người A đăng xuất rồi người B đăng nhập, một Observable cache từ trước có thể tiếp tục replay dữ liệu của A. Cần **phân vùng khóa cache theo ngữ cảnh phù hợp**, xóa khi đổi phiên và không giữ dữ liệu nhạy cảm lâu hơn cần thiết.

`shareReplay` còn giữ **tham chiếu object**. Nếu code phía sau đột biến một mảng/object lấy từ cache, subscriber khác có thể quan sát dữ liệu bị sửa ngoài ý muốn. Coi state nhận được là immutable; khi cần chỉnh sửa, tạo bản sao hoặc dùng reducer thuần.

## 10. Dọn subscription, hủy HTTP và ranh giới nguồn

### 10.1. Ai hủy, ai vẫn được nhận kết quả?

Với `shareReplay({ bufferSize: 1, refCount: true })`, mỗi người nghe có subscription **riêng tới đầu ra dùng chung**. Unsubscribe một người không hủy nguồn nếu còn người khác. Chỉ khi không còn người nghe (và nguồn còn sống) mới giải phóng nguồn theo `refCount`.

```ts
const shared$ = http.get<Course[]>('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

const a = shared$.subscribe();
const b = shared$.subscribe();

a.unsubscribe();
// B còn nghe -> HTTP vẫn có thể tiếp tục.

b.unsubscribe();
// Nếu HTTP chưa complete -> refCount về 0, HTTP bị unsubscribe/abort.
```

Nếu HTTP đã hoàn tất trước khi A/B unsubscribe, cache replay của `shared$` có thể vẫn còn cho subscriber mới; lúc đó không còn request đang chạy để abort.

### 10.2. Khi nguồn là Promise

```ts
import { from, shareReplay } from 'rxjs';

const promise = fetch('/api/courses')
  .then(response => response.json());

const sharedPromise$ = from(promise).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

`fetch` đã được gọi **trước** khi `from(promise)` tạo Observable; `shareReplay` không đẩy thời điểm khởi chạy về lúc subscribe. Nếu tất cả subscriber unsubscribe, RxJS có thể ngừng chuyển kết quả tới họ, nhưng **Promise/fetch gốc không tự bị abort** nếu không có `AbortSignal`. Dùng Angular `HttpClient` Observable trực tiếp khi muốn teardown đến HTTP.

### 10.3. Chia sẻ không có nghĩa phải cache mọi thao tác ghi

Đối với GET dữ liệu có thể đọc lại, chia sẻ/caching thường hợp lý với chính sách freshness. Đối với POST tạo đơn, lưu thay đổi hoặc thanh toán, không nên “thêm `shareReplay` để chống double submit” như một giải pháp nghiệp vụ. Hai người thao tác có thể chủ đích gửi hai lệnh khác nhau; đồng thời hai click lặp cũng có thể gây tác dụng phụ trên server.

Khi cần chặn click lặp, cân nhắc `exhaustMap` cho một lần gửi đang chạy, khóa nút tại UI và **idempotency key phía server** nếu nghiệp vụ yêu cầu không tạo giao dịch trùng. `shareReplay` chỉ chia sẻ kết quả giữa subscriber của cùng một Observable, không bảo đảm chỉ có một giao dịch được ghi lên server trong mọi điều kiện.

## 11. NgRx: Store dùng chung state, Effects điều khiển nguồn HTTP

Trong NgRx, một **selector** đọc trạng thái đã có trong Store. Nhiều component cùng chọn một phần state **không tự đồng nghĩa có nhiều HTTP request**, vì selector không tự khởi động I/O. HTTP thường nằm ở **Effects**, được kích hoạt từ action.

### Ví dụ Effect chỉ chịu trách nhiệm tải một lượt

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

export const coursesLoadRequested = createAction(
  '[Courses Page] Load Requested'
);
export const coursesLoadSucceeded = createAction(
  '[Courses API] Load Succeeded',
  props<{ courses: Course[] }>()
);
export const coursesLoadFailed = createAction(
  '[Courses API] Load Failed',
  props<{ message: string }>()
);

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(coursesLoadRequested),
    switchMap(() =>
      this.http.get<Course[]>('/api/courses').pipe(
        map(courses => coursesLoadSucceeded({ courses })),
        catchError(() => of(coursesLoadFailed({
          message: 'Không tải được khóa học.'
        })))
      )
    )
  ));
}
```

Trong ví dụ, một `coursesLoadRequested` làm Effect tạo một HTTP. Nếu **hai component đều dispatch action load**, vẫn có thể tạo hai lần bắt đầu xử lý (hoặc request trước bị `switchMap` hủy rồi request sau khởi động). Dùng Store để chia sẻ state **không tự loại bỏ dispatch trùng**. Cần thiết kế quy tắc load khi state đang `loading`/`loaded`, phân biệt `refresh` với `initial load`, và quyết định có skip, share hay thay thế request.

NgRx có thể giữ dữ liệu đã tải và cho nhiều selector tiêu thụ mà không cần mỗi component gọi HTTP riêng. Khi một Effect có lỗi, `catchError` nên nằm trong request inner để nguồn action vẫn hoạt động cho lần tải sau.

## 12. Kiểm thử HTTP thực sự chạy bao nhiêu lần

Để tránh chẩn đoán bằng cảm giác, Angular cung cấp `HttpTestingController`. Test có thể assert **số request HTTP cold**, **request chia sẻ** và **việc hủy khi hết subscriber**.

### 12.1. Hai subscription vào một HTTP cold tạo hai request

```ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

interface Course {
  id: string;
  title: string;
}

it('không share thì có hai GET', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);

  const cold$ = http.get<Course[]>('/api/courses');
  const a = cold$.subscribe();
  const b = cold$.subscribe();

  const requests = controller.match('/api/courses');
  expect(requests.length).toBe(2);
  requests.forEach(request => request.flush([]));

  a.unsubscribe();
  b.unsubscribe();
  controller.verify();
});
```

Trong test, `controller.match` lấy và đánh dấu các request phù hợp đã được xử lý bởi controller. Điều được kiểm chứng là hai lần subscribe nguồn cold tạo hai `TestRequest` riêng, không chỉ hai callback.

### 12.2. `shareReplay` giữ một request cho hai subscriber

```ts
import { shareReplay } from 'rxjs';

it('shareReplay dùng một GET và replay cho người đến muộn', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);

  const shared$ = http.get<Course[]>('/api/courses').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
  const first: Course[][] = [];
  const second: Course[][] = [];
  const late: Course[][] = [];

  const a = shared$.subscribe(courses => first.push(courses));
  const b = shared$.subscribe(courses => second.push(courses));

  // Nếu có hai request trùng, expectOne sẽ thất bại.
  const request = controller.expectOne('/api/courses');
  request.flush([{ id: 'c1', title: 'Angular' }]);

  const c = shared$.subscribe(courses => late.push(courses));
  controller.expectNone('/api/courses'); // Không có GET mới.

  expect(first[0][0].id).toBe('c1');
  expect(second[0][0].id).toBe('c1');
  expect(late[0][0].id).toBe('c1');

  a.unsubscribe();
  b.unsubscribe();
  c.unsubscribe();
  controller.verify();
});
```

HTTP đã complete sau `flush`; với cùng đối tượng `shared$`, subscriber C nhận giá trị replay và không tạo request mới.

### 12.3. Hai người nghe; chỉ hủy request khi người cuối cùng rời đi

```ts
it('refCount hủy request pending khi không còn ai nghe', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);

  const shared$ = http.get<Course[]>('/api/courses').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  const a = shared$.subscribe();
  const b = shared$.subscribe();
  const requestA = controller.expectOne('/api/courses');

  a.unsubscribe();
  expect(requestA.cancelled).toBeFalse(); // B vẫn nghe.

  b.unsubscribe();
  expect(requestA.cancelled).toBeTrue();  // Hết người nghe.

  // Do request chưa complete, subscriber mới khởi động HTTP mới.
  const c = shared$.subscribe();
  const requestB = controller.expectOne('/api/courses');
  requestB.flush([]);

  c.unsubscribe();
  controller.verify({ ignoreCancelled: true });
});
```

Test này cho thấy **chia sẻ nguồn** và **quản lý vòng đời nguồn** là hai khía cạnh liên quan nhưng khác nhau. Nếu dùng `refCount: false` với một nguồn dài hạn, không thể kỳ vọng request/source được dừng khi số người nghe về 0.

## 13. Kiểm thử RxJS bằng `TestScheduler`: đếm subscription thật

Với `TestScheduler`, ta mô phỏng nguồn cold có lịch phát `---a|`. Hai `expectObservable` đối với nguồn cold chưa chia sẻ sẽ tạo **hai lần subscribe nguồn**. Khi dùng `share` cho cùng instance, chúng chỉ tạo **một lần subscribe nguồn** nếu cùng nghe chồng thời gian.

```ts
import { share } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('không share thì có hai subscription vào cold source', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('---a|', { a: 'data' });

    expectObservable(source$).toBe('---a|', { a: 'data' });
    expectObservable(source$).toBe('---a|', { a: 'data' });

    expectSubscriptions(source$.subscriptions).toBe([
      '^---!',
      '^---!'
    ]);
  });
});

it('share thì hai người nghe cùng chia sẻ source', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('---a|', { a: 'data' });
    const shared$ = source$.pipe(share());

    expectObservable(shared$).toBe('---a|', { a: 'data' });
    expectObservable(shared$).toBe('---a|', { a: 'data' });

    expectSubscriptions(source$.subscriptions).toBe('^---!');
  });
});
```

Ký hiệu `^` nghĩa là subscribe, `!` là unsubscribe/kết thúc subscription, `-` là một frame ảo và `|` là complete. Cả hai test đều có **hai subscriber ở đầu ra**, nhưng test thứ hai chỉ có **một subscription tới nguồn cold**. Đây là mức kiểm chứng trực tiếp hơn việc chỉ so sánh giá trị phát ra.

Với nguồn hot, hai subscriber luôn có thể nhận cùng lần phát mà **không cần `share`**; khác biệt quan trọng là nguồn có được tạo lại khi subscribe và có replay dữ liệu cho người đến muộn hay không.

## 14. Checklist khi gặp request chạy lặp lại

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và sửa |
| --- | --- | --- |
| Một màn hình tải cùng GET hai lần | Hai `AsyncPipe`, `toSignal` + `subscribe`, hoặc hai subscriber của HTTP cold | Đếm subscription và dùng một binding/Signal hoặc share ổn định |
| Đã thêm `shareReplay` nhưng vẫn hai GET | Hàm được gọi hai lần, mỗi lần tạo Observable mới | Lưu một instance `shared$` hoặc Map theo khóa ở service |
| Thêm `shareReplay` trong `switchMap` nhưng nhiều GET cho một query | Nhiều outer subscription tạo inner riêng | Đặt chia sẻ **sau** pipeline cần chia sẻ |
| Mở màn hình lại sau khi rời đi thì request mới | `refCount: true` đã dừng nguồn khi không còn view | Xác định có muốn giữ cache xuyên navigation hay tải mới |
| Subscriber muộn chỉ nhận dữ liệu cũ | `shareReplay` replay cache sau source complete | Có refresh/TTL/invalidation tường minh |
| Dữ liệu quá cũ dù có `windowTime` | Replay window không tự gọi lại GET | Thay cache entry hoặc phát sự kiện refresh |
| Request không dừng khi không còn view | `refCount: false` với nguồn vô hạn, hoặc có subscriber khác | Kiểm các người nghe, teardown và vòng đời service |
| Nhiều log `tap` nhưng chỉ một GET | `tap` nằm **sau** chỗ multicast, chạy cho từng subscriber | Đặt probe trước `shareReplay` nếu cần đếm nguồn |
| Cùng URL nhưng khác tài khoản vẫn thấy dữ liệu cũ | Cache không phân chia theo auth/tenant | Phân vùng khóa và xóa cache khi chuyển phiên |
| Click “Tải lại” tạo GET mới | Đây có thể là refresh chủ động | Phân biệt request cố ý với request do subscriber trùng |
| Một request bị gửi lặp khi mạng lỗi | `retry` subscribe lại nguồn HTTP theo cấu hình | Đếm cả lần retry; đặt giới hạn và chỉ retry lỗi phù hợp |
| Hai HTTP GET có URL tương tự | Có thể khác params, headers, interceptor, service worker | So sánh request thực tế và ngữ cảnh trước khi gom cache |

Khi định nghĩa “trùng”, cần xét cả **HTTP method, URL, query params, body, headers ảnh hưởng kết quả, identity người dùng và thời điểm**. Hai URL giống nhau không nhất thiết đại diện cho một yêu cầu nghiệp vụ giống nhau.

## 15. Bài tập tự luyện

### Bài 1 — Đếm nguồn được subscribe

Cho:

```ts
let calls = 0;
const source$ = defer(() => {
  calls++;
  return of(calls);
});

source$.subscribe(console.log);
source$.subscribe(console.log);
```

`calls` bằng bao nhiêu? Nếu thêm `share()` thành một `shared$` rồi subscribe **lần lượt sau khi subscription trước đã hoàn tất đồng bộ**, có chắc `calls` chỉ bằng 1 không? Vì sao?

### Bài 2 — Template Angular

Một component có `courses$ = http.get<Course[]>('/api/courses')`. Template hiển thị `(courses$ | async)?.length` và dùng `courses$ | async` lần nữa trong vòng lặp. Hãy dự đoán số request khi view khởi tạo. Viết lại template chỉ dùng một `AsyncPipe`.

### Bài 3 — Danh tính Observable

Giải thích vì sao đoạn này vẫn có thể gọi hai HTTP:

```ts
getCached$() {
  return http.get('/api/courses').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}

getCached$().subscribe();
getCached$().subscribe();
```

Đề xuất cách sửa bằng **field service** và cách mở rộng thành **Map theo ID**.

### Bài 4 — Phân biệt `share` và `shareReplay`

A và B subscribe trước khi HTTP trả response; C subscribe **sau khi HTTP đã complete**. Với `share()` và `shareReplay({ bufferSize: 1, refCount: true })`, C có nhận response cũ không? Có request mới không? Giả sử cả ba dùng cùng một instance Observable.

### Bài 5 — Unsubscribe và refCount

A và B cùng nghe một HTTP được chia sẻ với `shareReplay({ bufferSize: 1, refCount: true })`. A unsubscribe khi request chưa hoàn tất; B vẫn còn. Request có bị hủy không? Sau đó B cũng unsubscribe trước response: điều gì xảy ra? Nếu C đến sau, có request mới không?

### Bài 6 — Refresh và trạng thái lỗi

Thiết kế service có nút “Làm mới”, nhiều component cùng dùng một `state$` và vẫn có thể refresh sau một request lỗi. Bạn đặt `catchError` ở trong hay ngoài `switchMap`? Đặt `shareReplay` ở vị trí nào? Nếu người dùng bấm refresh hai lần sát nhau, request cũ xử lý thế nào?

### Bài 7 — Cache và người dùng

Một cache dùng `Map<string, Observable<UserProfile>>` với khóa là `'/api/profile'`. Người A đăng xuất và người B đăng nhập. Vì sao cache này có thể gây lộ thông tin? Nêu cách đặt khóa và cơ chế invalidation phù hợp. Vì sao `windowTime` không đủ để đảm bảo có HTTP mới khi TTL hết hạn?

### Gợi ý tự đối chiếu

1. Ban đầu `calls = 2`. Với `share()`, vì `of` complete **đồng bộ** và `share` mặc định reset khi complete, subscription thứ hai đến sau có thể khởi chạy nguồn lần nữa; muốn chia sẻ **kết quả đã complete**, dùng `shareReplay` trên một instance.
2. Hai `AsyncPipe` tương ứng hai subscription; thường hai HTTP. Dùng `@if (courses$ | async; as courses) { ... }` rồi đọc biến `courses` ở các vị trí.
3. Hai lần gọi hàm tạo hai instance `shareReplay` riêng. Giữ `readonly courses$ = http.get(...).pipe(shareReplay(...))` ở service, hoặc Map trả cùng Observable cho cùng ID.
4. `share` mặc định reset khi complete, C thường tạo HTTP mới; `shareReplay` giữ response đã complete và replay cho C mà không GET mới (với cùng instance).
5. A rời đi nhưng B còn nên HTTP vẫn tiếp tục. Khi B cũng rời đi trước complete, `refCount` về 0 và HTTP được unsubscribe/abort; C đến sau khởi động HTTP mới.
6. Catch HTTP trong inner `switchMap` để nguồn refresh ngoài vẫn sống. Đặt `shareReplay` **sau** toàn pipeline; `switchMap` hủy request cũ khi refresh mới xuất hiện.
7. Khóa URL chung có thể làm B nhận profile A từ cache. Phân vùng cache theo phiên/người dùng, xóa khi logout/đổi tài khoản, và giới hạn quyền truy cập. `windowTime` chỉ giới hạn replay, không tự gọi lại API.

## 16. Ghi nhớ

**Một Observable cold có thể chạy lại công việc cho mỗi subscription.** Với Angular `HttpClient`, điều đó thường có nghĩa thêm một HTTP request. `share` chia sẻ công việc đang hoạt động; `shareReplay` còn lưu giá trị để phát lại cho người nghe đến muộn. Cả hai chỉ có tác dụng với **cùng một instance Observable** và tại **đúng vị trí trong pipeline**.

Khi sửa duplication, hãy tách ba câu hỏi:

1. **Có bao nhiêu người đang subscribe và họ có dùng cùng một nguồn không?**
2. **Ta cần chia sẻ request pending, replay kết quả đã hoàn tất, hay cache có TTL/invalidation thật sự?**
3. **Khi không còn ai nghe, lỗi xảy ra hoặc người dùng nhấn refresh, HTTP và cache phải có vòng đời ra sao?**

Chỉ khi trả lời cả ba, ứng dụng mới tránh được request trùng mà không vô tình giữ dữ liệu quá cũ, rò rỉ subscription hoặc hiển thị thông tin sai người dùng. Để xác minh, dùng `HttpTestingController` đếm request và `TestScheduler` kiểm số lần subscribe nguồn — không chỉ đếm log ở subscriber.

## Tài liệu tham khảo

- [RxJS — Observable](https://rxjs.dev/guide/observable): subscription, nguồn cold và vòng đời.
- [RxJS — Subject](https://rxjs.dev/guide/subject): multicast và hành vi nguồn hot.
- [RxJS — share](https://rxjs.dev/api/operators/share): chia sẻ subscription nguồn.
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay): replay buffer và `refCount`.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): thay thế request cũ khi có tín hiệu mới.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): `TestScheduler` và subscription marble.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): Observable HTTP cold, mỗi subscription và hủy request.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và vòng đời subscription.
- [Angular — AsyncPipe](https://angular.dev/api/common/AsyncPipe): subscribe và unsubscribe trong template.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và kiểm thử số request.
- [NgRx — Effects](https://ngrx.io/guide/effects): luồng action và thực thi tác vụ bất đồng bộ.
