# Subscribe trong getter, template helper hoặc effect tạo lặp

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**: kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Một lỗi đặc biệt khó phát hiện là **tạo subscription trong những đoạn mã Angular có quyền gọi lặp lại** — getter, hàm được template gọi hoặc Signal effect chạy lại khi dependency đổi.

Bài thuộc chương **Mẫu và lỗi thường gặp**, tập trung đúng đề mục **“Subscribe trong getter, template helper hoặc effect tạo lặp”**. Đây không phải lời khuyên “cấm mọi `subscribe()`”. Vấn đề là **ai tạo subscription, vào thời điểm nào, bao nhiêu lần và ai có trách nhiệm đóng nó**.

Sau bài, bạn có thể:

1. Giải thích vì sao getter và template helper có thể được Angular gọi nhiều lần mà không phải những lần người dùng chủ động yêu cầu tải dữ liệu.
2. Phân biệt **gọi Observable factory** với **subscribe thực sự**, cold source với hot source và **trùng request** với **subscription leak**.
3. Nhận biết một getter trả về một `Subscription` hoặc giá trị chưa kịp tải thay vì một read model ổn định.
4. Phát hiện template helper chứa `subscribe`, `dispatch`, `set`, `Promise.then` hoặc side effect khác.
5. Giải thích vì sao `computed` phải là phép dẫn xuất thuần, không dùng để tạo HTTP subscription.
6. Thấy rõ `effect(...)` có thể chạy lại theo Signals được đọc và `subscribe` bên trong **không tự được Angular cleanup**.
7. Sửa effect với `effect((onCleanup) => ...)`, hủy subscription của lần chạy cũ trước khi mở nguồn mới.
8. Phân biệt cleanup **khi dependency đổi** với `takeUntilDestroyed` chỉ xử lý **lúc owner bị destroy**.
9. Ưu tiên `AsyncPipe`/`toSignal` tạo **một lần**, hoặc RxJS `switchMap` để quản lý những nguồn thay đổi theo query/ID.
10. Hiểu giới hạn của `shareReplay`: chia sẻ một luồng đã tạo, không sửa được việc tạo luồng mới trên mỗi lần render.
11. Viết test với fake Observable theo dõi subscribe/unsubscribe, TestBed, HttpTestingController và trường hợp **A → B → A**.
12. Thiết lập checklist review nhằm ngăn duplicate HTTP calls, listeners tồn tại sau khi rời trang, request lỗi thời và báo trạng thái lưu sai.

> **Nguyên tắc xuyên suốt:** Subscription là một **tài nguyên có vòng đời**. Một phương thức có thể được gọi nhiều lần để *đọc dữ liệu* không được âm thầm trở thành *lệnh mở thêm tài nguyên*.

## 1. Triệu chứng nhận biết trước khi xem code

Trong một trang danh sách khóa học, người dùng mở chi tiết C101 và không thay đổi gì. Tuy nhiên DevTools cho thấy:

- Request `GET /api/courses/C101` xuất hiện nhiều lần sau một thao tác giao diện không liên quan.
- Một WebSocket/topic hoặc `Subject` có số listeners tăng khi click, scroll hoặc đổi tab.
- Gõ query A, rồi B nhưng kết quả của A đôi lúc ghi đè B.
- Rời component rồi vẫn thấy callback log hoặc cập nhật một service giữ state cũ.
- Giao diện vừa load xong lại chuyển về loading vì có request không cần thiết.
- Memory tăng sau nhiều lần vào/ra trang; GC không dọn được các subscriptions còn sống.
- Một `effect` chạy lại nhiều lần sau khi thay Signals, trong khi mỗi lần lại tạo một `interval` mới.

Những dấu hiệu này **không chứng minh duy nhất** lỗi subscribe trong getter/helper/effect. HTTP interceptor, retry policy, polling có chủ đích, nhiều component consumers hoặc double action dispatch cũng có thể gây triệu chứng tương tự. Cần **instrument đúng nơi subscription bắt đầu** trước khi kết luận.

### 1.1. Ba đoạn code cần nghi ngờ

```ts
// Getter được template đọc:
get title(): string {
  this.api.watchCourse(this.id()).subscribe(...);
  return this.currentTitle;
}

// Helper được gọi trong danh sách:
titleFor(id: string): string {
  this.api.watchCourse(id).subscribe(...);
  return this.titles[id] ?? '';
}

// Effect phụ thuộc Signal:
private readonly loadEffect = effect(() => {
  this.api.watchCourse(this.id()).subscribe(...);
});
```

Ba đoạn có cùng vấn đề: **không định nghĩa một owner chịu trách nhiệm dọn subscription theo từng lần tạo**.

### 1.2. Không phải mọi duplicate callback đều do cùng nguồn

Giả sử một hot `Subject` gọi `next(X)` **một lần**, nhưng callback `next` của component log X ba lần. Có thể đang có ba subscriptions. Ngược lại, nếu `HttpClient.get` được subscribe ba lần, có thể tạo **ba HTTP requests độc lập** vì `HttpClient` là cold Observable trong sử dụng thông thường.

Cần phân biệt:

| Nguồn | Mỗi subscribe thường làm gì? | Hậu quả khi subscribe lặp |
| --- | --- | --- |
| `HttpClient.get` | Khởi động một HTTP request riêng nếu không được share | Request trùng, tốn mạng/server; thường tự complete |
| `Subject`/hot stream | Gắn thêm một observer vào producer chung | Callback trùng, listeners còn sống |
| `interval`/timer | Bắt đầu lịch emit riêng cho subscriber | Timer/subscription tăng, CPU tăng |
| `fromEvent` | Gắn listener mới theo subscription | Nhiều DOM listeners nếu không unsubscribe |
| `of(...)` | Phát đồng bộ rồi complete | Thường không leak lâu dài nhưng side effect lặp, dễ làm sai flow |
| `shareReplay` một instance | Có thể chia sẻ subscription/cached values | Phụ thuộc cấu hình và lifetime; tạo instance lặp vẫn tách cache |

**Đừng đánh đồng “nhiều HTTP requests” với “memory leak vĩnh viễn”.** Một HTTP Observable đã complete thường tự cleanup, nhưng tạo request không cần thiết vẫn là bug hiệu năng và có thể gây race/side effect.

## 2. Mô hình tinh thần: Observable factory, subscribe và owner

Xem một nguồn giả:

```ts
import { Observable } from 'rxjs';

function watchQuote(id: string): Observable<number> {
  console.info('Tạo Observable cho', id);

  return new Observable<number>(observer => {
    console.info('Subscriber bắt đầu', id);

    const handle = setInterval(() => {
      observer.next(100_000);
    }, 1_000);

    return () => {
      clearInterval(handle);
      console.info('Subscriber kết thúc', id);
    };
  });
}
```

Nếu gọi:

```ts
const quote$ = watchQuote('C101');
```

thì chỉ mới **tạo Observable object**. Với nguồn cold minh họa này, `setInterval` chưa chạy. Khi gọi:

```ts
const sub1 = quote$.subscribe(value => console.log(value));
const sub2 = quote$.subscribe(value => console.log(value));
```

thì có **hai executions của hàm subscribe**, tạo hai timers. Khi gọi:

```ts
sub1.unsubscribe();
sub2.unsubscribe();
```

hai teardown mới chạy.

### 2.1. Bốn câu hỏi kiểm tra một dòng `subscribe`

1. **Ai là producer?** HTTP cold, Subject hot, event listener hay Observable shared?
2. **Subscription được tạo khi nào?** Constructor/field, callback người dùng, getter, change detection hay mỗi rerun effect?
3. **Khi nào không còn cần dữ liệu?** Thay ID, đổi route, đóng dialog, component destroy hay source complete?
4. **Ai gọi teardown?** `AsyncPipe`, `toSignal`, `switchMap`, `effect(onCleanup)`, `takeUntilDestroyed` hay code thủ công?

Nếu không trả lời được câu 4, thiết kế chưa hoàn chỉnh cho một source có thể sống lâu.

### 2.2. “Một lần tạo source” không tự bằng “một subscription”

```ts
readonly course$ = this.api.getCourse('C101');
```

Dù field `course$` chỉ được khởi tạo một lần, nếu bạn gọi:

```ts
course$.subscribe(...);
course$.subscribe(...);
```

thì cold HTTP có thể chạy hai lần. Tính ổn định của **Observable reference** và số lượng **subscribers** là hai vấn đề riêng.

### 2.3. Khi nào `subscribe` thủ công vẫn hợp lý?

Một explicit subscription có thể hợp lý khi mục đích là **side effect gắn với vòng đời rõ ràng** (bridge sang API imperative, telemetry, adapter SDK), ví dụ:

```ts
const sub = notifications$.subscribe(event => {
  analyticsAdapter.record(event);
});

destroyRef.onDestroy(() => sub.unsubscribe());
```

Đoạn trên có giả định `destroyRef` và `notifications$` đã được cung cấp trong context hợp lệ. Việc subscribe **không bị cấm**; vấn đề là nguồn, lifetime, error policy và teardown phải tường minh.

Với dữ liệu dùng để **render template**, `AsyncPipe` hoặc `toSignal` thường là ranh giới tốt hơn so với `subscribe` để copy value sang một property khác.

## 3. Anti-pattern 1 — `subscribe()` bên trong getter

Một getter nhìn như phép đọc thuộc tính, nhưng Angular template có thể gọi nó trong nhiều đợt kiểm tra view.

### 3.1. Code sai minh họa

```ts
import {
  Component,
  inject,
  signal
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-bad-course-title',
  template: `<h3>{{ title }}</h3>`
})
export class BadCourseTitleComponent {
  private readonly api = inject(COURSE_API);

  readonly selectedId = signal('C101');
  private currentTitle = 'Đang tải...';

  get title(): string {
    this.api.watchCourse(this.selectedId())
      .subscribe(course => {
        this.currentTitle = course.title;
      });

    return this.currentTitle;
  }
}
```

Trong ví dụ này, `COURSE_API` là `InjectionToken<CourseApi>` được định nghĩa ở mục 5. Code sai cố ý được tách khỏi kiến trúc đúng để giải thích hậu quả.

### 3.2. Timeline khi template được kiểm tra nhiều lần

```text
Lần template read 1: title getter
    → subscribe C101, trả "Đang tải..."

Lần template read 2: title getter
    → subscribe C101 lần 2

Lần template read 3: title getter
    → subscribe C101 lần 3

Người dùng chọn C202:
Lần template read 4:
    → subscribe C202
    → các subscriptions C101 cũ chưa hề được dọn
```

Không có ràng buộc **“getter chỉ gọi một lần khi HTML xuất hiện”**. Với default change detection, nhiều event khác cũng có thể khiến view được kiểm tra. Với OnPush/Signals, tần suất có thể thấp hơn nhưng getter **vẫn không phải lifecycle hook**.

### 3.3. Ba lỗi độc lập trong getter trên

**Lỗi 1 — resource creation during read:** getter vốn nên trả giá trị, nay mở thêm một side effect.

**Lỗi 2 — asynchronous return:** getter trả `currentTitle` ngay, trong khi HTTP/stream thường emit sau. Return này không chờ `subscribe`.

**Lỗi 3 — no cleanup:** Subscription được tạo không có owner hủy khi selectedId đổi hoặc component destroy.

Một getter như thế có thể “trông chạy đúng” khi nguồn `of(...)` phát đồng bộ; nhưng khi chuyển sang HTTP/hot source, race và leak sẽ lộ ra.

### 3.4. Getter thuần vẫn có thể hợp lệ

```ts
get title(): string {
  return this.course()?.title ?? 'Chưa chọn';
}
```

Đây chỉ là phép đọc một Signal. Tuy vậy, với dẫn xuất đắt tiền chạy trên danh sách lớn, cân nhắc `computed` để memoize thay vì gọi `filter/sort` trong getter trên mỗi lần view check.

Không biến thành quy tắc “mọi getter đều sai”; **getter tạo subscription/side effect mới là anti-pattern**.

## 4. Anti-pattern 2 — template helper gọi API/`subscribe`

Một template helper có thể trông giống utility nhỏ nhưng được thực thi nhiều lần cho mỗi item trong `@for`.

### 4.1. Code sai

```ts
titleFor(id: string): string {
  this.api.watchCourse(id).subscribe(course => {
    this.titles[id] = course.title;
  });

  return this.titles[id] ?? 'Đang tải...';
}
```

```html
@for (id of courseIds(); track id) {
  <p>{{ titleFor(id) }}</p>
}
```

Nếu có **20 IDs** và helper được gọi trong **5 lượt kiểm tra view**, code có thể thử mở **100 subscriptions**. Đây là phép nhân minh họa (20 × 5), không phải một cam kết Angular luôn gọi helper đúng 5 lần.

### 4.2. Vì sao lỗi khó thấy ở màn hình nhỏ?

- Với một item và HTTP trả nhanh, giao diện có thể vẫn đúng.
- Source hoàn tất sớm làm không thấy leak lâu dài nhưng request trùng vẫn tồn tại.
- HTTP cache/interceptor/proxy có thể giảm network thực nhưng không bảo đảm không có side effects khác.
- Component OnPush có thể giảm số lượt check, khiến lỗi hiếm hơn chứ không biến helper thành điểm tạo subscription hợp lệ.
- Test chỉ assert text cuối không cho biết đã có 2 hay 20 HTTP requests.

### 4.3. Không dùng `dispatch`/`signal.set` để “đồng bộ” trong helper

```ts
// Cũng sai trong đường đọc template:
get selectedCount(): number {
  this.store.dispatch(CoursesActions.ensureLoaded());
  return this.selectedIds().length;
}
```

Đây là một ví dụ khác của **command phát sinh từ read path**. Ngay cả khi không có `subscribe`, nó vẫn có thể dispatch lặp vì getter bị gọi lặp.

Các lệnh có side effect nên phát sinh từ **event handler, controlled effect hoặc lifecycle có owner**, không từ hàm format/lookup được template yêu cầu đọc.

### 4.4. Helper thuần có thể dùng nhưng không nên làm việc quá đắt

```ts
formatLevel(level: 'basic' | 'advanced'): string {
  return level === 'basic' ? 'Cơ bản' : 'Nâng cao';
}
```

Hàm thuần đơn giản này không mở resource nên không có leak. Nhưng một helper:

```ts
visibleCourses(): readonly Course[] {
  return this.courses().filter(...).sort(...);
}
```

dù không subscribe vẫn tạo arrays/sort mỗi lần được gọi. Dùng `computed`/NgRx selector cho phép tính đắt, và dùng `@for (...; track id)` để hỗ trợ identity DOM. `track` không ngăn được phép lọc lặp bên trên.

## 5. Hợp đồng dữ liệu dùng cho các ví dụ sửa lỗi

Để dễ tự chạy test, ta định nghĩa cùng một data model cho nhiều tình huống.

### 5.1. Model, API và DI token

```ts
// course-api.port.ts

import { InjectionToken } from '@angular/core';
import { Observable } from 'rxjs';

export interface Course {
  readonly id: string;
  readonly title: string;
}

export interface CourseApi {
  watchCourse(id: string): Observable<Course>;
  searchCourses(query: string): Observable<readonly Course[]>;
}

export const COURSE_API =
  new InjectionToken<CourseApi>('Course API');
```

`watchCourse` đại diện nguồn **có thể sống lâu** (ví dụ feed cập nhật khóa học). `searchCourses` đại diện truy vấn HTTP có thể complete. Đó là **port giả định**, không phải API có thật; test sẽ dùng adapter giả.

### 5.2. Ba mẫu dữ liệu cố định

| ID | Title |
| --- | --- |
| C101 | Angular Signals |
| C202 | RxJS Operators |
| C303 | NgRx Store |

```ts
// course-fixtures.ts

import { Course } from './course-api.port';

export const C101: Course = {
  id: 'C101',
  title: 'Angular Signals'
};

export const C202: Course = {
  id: 'C202',
  title: 'RxJS Operators'
};

export const C303: Course = {
  id: 'C303',
  title: 'NgRx Store'
};
```

Những IDs này chỉ là dữ liệu học tập. Khi chuyển thành app thật, nguồn ID, quyền truy cập và cách đồng bộ state phải theo domain cụ thể.

## 6. Cách sửa 1 — cung cấp một Observable ổn định cho `AsyncPipe`

Nếu dữ liệu dùng để render, hãy **khai báo luồng ở một vị trí ổn định** và để Angular template quản lý subscription.

### 6.1. Ví dụ component chỉ cần một khóa học

```ts
import {
  Component,
  inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { COURSE_API } from './course-api.port';

@Component({
  standalone: true,
  selector: 'app-course-title',
  imports: [AsyncPipe],
  template: `
    @if (course$ | async; as course) {
      <h3>{{ course.title }}</h3>
    } @else {
      <p>Chưa có dữ liệu.</p>
    }
  `
})
export class CourseTitleComponent {
  private readonly api = inject(COURSE_API);

  // Ổn định theo vòng đời instance:
  readonly course$ = this.api.watchCourse('C101');
}
```

`AsyncPipe` subscribe vào `course$` khi template dùng nó, cập nhật view khi nhận giá trị, và unsubscribe khi view bị destroy hoặc Observable reference gắn với pipe đổi.

### 6.2. Một Observable ổn định không có nghĩa HTTP được share cho mọi consumer

Nếu hai chỗ template dùng hai `AsyncPipe` riêng trên **một cold Observable**, vẫn có thể có **hai subscriptions** và do đó hai HTTP requests. Ở ví dụ chỉ có **một** pipe instance.

Khi cần nhiều fields, unwrap **một lần**:

```html
@if (course$ | async; as course) {
  <h3>{{ course.title }}</h3>
  <span>Mã: {{ course.id }}</span>
}
```

Không viết lặp:

```html
<h3>{{ (course$ | async)?.title }}</h3>
<span>{{ (course$ | async)?.id }}</span>
```

rồi mặc định có một subscriber. `AsyncPipe` được dùng hai vị trí có thể là **hai pipe instances**. Nếu có nhiều consumers thực sự độc lập, cân nhắc chia sẻ upstream theo đúng lifetime ở mục 13.

### 6.3. Nếu ID thay đổi, đừng tạo Observable trong getter

Sai:

```ts
get course$(): Observable<Course> {
  return this.api.watchCourse(this.selectedId());
}
```

Đây không phải `subscribe` trực tiếp nhưng **mỗi lần getter trả một Observable reference mới**. `AsyncPipe` có thể unsubscribe source trước và subscribe source mới khi binding identity đổi, gây reconnect hoặc HTTP trùng.

Cách đúng là tạo **một Observable lâu dài có khả năng chuyển inner source**, như `toObservable(selectedId) + switchMap` hoặc một RxJS input stream khác. Không tạo factory trong render getter.

### 6.4. `AsyncPipe` tự unsubscribe, không tự hủy công việc server

Với HTTP Angular, unsubscribe thường hủy request phía client. Nếu server đã hoàn tất mutation, việc hủy phía client không đảm bảo rollback. Với Promise-wrapped Observable, unsubscribe có thể ngăn callback tới subscriber nhưng không thể hủy Promise gốc.

## 7. Cách sửa 2 — `switchMap` cho ID/query đổi

Một trang có `selectedId` hoặc search query thay đổi phải xác định **chính sách concurrency**. Với UI chỉ cần dữ liệu **mới nhất**, `switchMap` thường là lựa chọn đúng.

### 7.1. Luồng `FormControl.valueChanges` có owner ổn định

```ts
// course-search.component.ts

import {
  Component,
  inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import {
  FormControl,
  ReactiveFormsModule
} from '@angular/forms';
import {
  Observable,
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

import {
  COURSE_API,
  Course
} from './course-api.port';

type SearchView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'ready';
      readonly query: string;
      readonly courses: readonly Course[];
    }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    };

@Component({
  standalone: true,
  selector: 'app-course-search',
  imports: [AsyncPipe, ReactiveFormsModule],
  template: `
    <input
      type="text"
      [formControl]="search"
      aria-label="Tìm khóa học"
    />

    @if (view$ | async; as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập từ khóa để tìm khóa học.</p>
        }
        @case ('loading') {
          <p>Đang tải kết quả cho {{ vm.query }}...</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
        @case ('ready') {
          <p>Tìm thấy {{ vm.courses.length }} mục.</p>

          @for (course of vm.courses; track course.id) {
            <p>{{ course.title }}</p>
          }
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly api = inject(COURSE_API);

  readonly search = new FormControl('', {
    nonNullable: true
  });

  readonly view$: Observable<SearchView> =
    this.search.valueChanges.pipe(
      startWith(this.search.value),

      map(value => value.trim()),
      debounceTime(250),
      distinctUntilChanged(),

      switchMap(query => {
        if (!query) {
          return of<SearchView>({ kind: 'idle' });
        }

        return this.api.searchCourses(query).pipe(
          map((courses): SearchView => ({
            kind: 'ready',
            query,
            courses
          })),

          catchError(() =>
            of<SearchView>({
              kind: 'error',
              query,
              message: 'Không thể tải danh sách khóa học.'
            })
          ),

          startWith({
            kind: 'loading',
            query
          } as SearchView)
        );
      })
    );
}
```

### 7.2. Vì sao pipeline này không tạo subscription trên mỗi template read?

`view$` là field được khởi tạo **một lần trên component instance**. Template dùng một `AsyncPipe` trên `view$`; `AsyncPipe` quản lý outer subscription. Khi query đổi, `switchMap` quản lý từng **inner subscription** được tạo bởi `api.searchCourses(query)`.

`debounceTime` giới hạn nhịp query sau khi người dùng dừng gõ; nó không thay thế cancellation. Hai khái niệm có trách nhiệm khác nhau.

### 7.3. `catchError` phải được đặt trong inner nếu outer còn phải sống

Nếu query A lỗi, người dùng vẫn cần gõ query B:

```ts
switchMap(query =>
  this.api.searchCourses(query).pipe(
    catchError(() =>
      of<readonly Course[]>([])
    )
  )
)
```

Cách bắt lỗi **trong inner** cho phép outer `valueChanges` tiếp tục nhận query mới. Nhưng trả `[]` khiến UI khó phân biệt “HTTP error” với “thành công nhưng không có kết quả”; ở phiên bản hoàn chỉnh dùng `SearchView` có discriminated union `kind:'error'`.

Đưa `catchError(() => EMPTY)` **bên ngoài** `switchMap` có thể khiến outer stream complete sau lỗi đầu tiên, mất khả năng nhận input tiếp theo.

### 7.4. `switchMap` không phù hợp cho mọi nghiệp vụ

- **Tìm kiếm/preview/đọc latest:** `switchMap` phù hợp khi kết quả cũ không còn giá trị.
- **Ghi phiên bản cần giữ thứ tự:** `concatMap` nếu mỗi lệnh đều phải được server thực thi tuần tự.
- **Tác vụ độc lập cho từng ID:** `mergeMap` có thể phù hợp nếu xử lý concurrency/stale guard đúng.
- **Chống bấm submit lặp trong lúc đang xử lý:** `exhaustMap` có thể bỏ input mới, nên **không** dùng tùy tiện cho autosave.

Operator không sửa được subscription tạo lặp trong getter nếu một pipeline mới vẫn được dựng trên mỗi lần đọc.

### 7.5. Chi tiết về `startWith` và trạng thái loading

Trong pipeline trên, `startWith({kind:'loading'})` nằm **trong inner**, nên mỗi query không rỗng có trạng thái loading trước khi API response. Với `of(...)` đồng bộ, loading và ready có thể phát trong cùng lượt subscribe; với HTTP, UI thường có thời gian hiển thị loading. Test không nên mặc định loading luôn được vẽ thành một frame riêng.

## 8. Cách sửa 3 — `toSignal` được tạo một lần trong injection context

Với Angular Signals, nhiều component muốn template đọc `view()` thay vì `view$ | async`. `toSignal` là bridge từ Observable tới Signal, nhưng phải tôn trọng **vòng đời tạo subscription**.

### 8.1. Chuyển luồng Observable ổn định sang Signal

```ts
import {
  Component,
  inject
} from '@angular/core';
import {
  toObservable,
  toSignal
} from '@angular/core/rxjs-interop';
import {
  signal
} from '@angular/core';
import {
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

import { COURSE_API, Course } from './course-api.port';

type CourseState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'ready'; readonly course: Course }
  | { readonly kind: 'error'; readonly message: string };

@Component({
  standalone: true,
  selector: 'app-course-signal',
  template: `
    @switch (courseState().kind) {
      @case ('idle') { <p>Chưa chọn khóa học.</p> }
      @case ('ready') { <p>Đã có dữ liệu.</p> }
      @case ('error') { <p role="alert">Lỗi tải.</p> }
    }
  `
})
export class CourseSignalComponent {
  private readonly api = inject(COURSE_API);
  private readonly _selectedId = signal<string | null>(null);

  readonly selectedId = this._selectedId.asReadonly();

  // toObservable được tạo ở field initializer có DI context.
  private readonly selectedId$ =
    toObservable(this._selectedId);

  // toSignal được tạo MỘT LẦN, không trong getter/computed.
  readonly courseState = toSignal(
    this.selectedId$.pipe(
      switchMap(id => {
        if (id === null) {
          return of<CourseState>({ kind: 'idle' });
        }

        return this.api.watchCourse(id).pipe(
          map((course): CourseState => ({
            kind: 'ready',
            course
          })),

          catchError(() =>
            of<CourseState>({
              kind: 'error',
              message: 'Không tải được khóa học.'
            })
          )
        );
      })
    ),
    { initialValue: { kind: 'idle' } as CourseState }
  );

  select(id: string | null): void {
    this._selectedId.set(id);
  }
}
```

### 8.2. Hai tầng lifecycle

- `toObservable(this._selectedId)` chuyển trạng thái Signal hiện hành thành Observable input; có scheduling/coalescing theo Angular stabilization.
- `switchMap` unsubscribe feed cũ khi Observable ID phát ID mới.
- `toSignal` subscribe outer một lần và gắn teardown với injection context sở hữu component theo mặc định.
- Khi component bị destroy, subscription do `toSignal` nắm được teardown, kéo theo inner đang active.

Không suy từ code này rằng mọi trạng thái ID trung gian trước một lượt Angular stabilization đều được emit. Signals biểu diễn **giá trị hiện hành**, không phải event queue cho tất cả các lần set.

### 8.3. Anti-pattern: `toSignal` trong getter

```ts
// SAI: mỗi lần getter được đọc tạo một subscription/Signal.
get currentCourse() {
  return toSignal(this.api.watchCourse(this.selectedId()));
}
```

Ngoài rủi ro tạo lặp, `toSignal` còn cần injection context hợp lệ hoặc `Injector` explicit. Getter template thông thường không phải nơi phù hợp để tạo reactive interop resource; Angular có thể báo lỗi nếu bị tạo trong reactive context hoặc không có injection context.

### 8.4. Anti-pattern: `toSignal` trong `computed`

```ts
// SAI về kiến trúc; Angular có bảo vệ runtime đối với
// các tác vụ reactive không phù hợp trong computed.
readonly broken = computed(() =>
  toSignal(this.api.watchCourse(this.selectedId()))
);
```

`computed` phải dẫn xuất **đồng bộ và thuần** từ những Signals mà nó đọc. Nó không phải factory tạo subscription khi được đánh giá lại. Khi cần RxJS interop, tạo bridge một lần trong injection context hoặc thiết kế Observable rồi dùng `switchMap` như ở trên.

### 8.5. Không tạo toSignal lặp lại trong render path

Đây là câu hỏi review hữu ích: “`toSignal` nằm ở field initializer/constructor/lifecycle ổn định hay nằm ở getter, helper, template function, `computed` hay mỗi lần user gõ?”

Nếu nguồn cần thay query, **thay giá trị bên trong luồng đã được tạo**, không dựng một `toSignal` mới cho mỗi query.

## 9. Anti-pattern 3 — `effect` chạy lại và mở subscription không cleanup

Một Signal effect là một **reaction**: nó có thể chạy lại khi Signals đã đọc thay đổi. Một subscription mới mỗi lần effect run sẽ tồn tại nếu không có teardown riêng.

### 9.1. Code sai điển hình

```ts
@Component({
  standalone: true,
  selector: 'app-bad-course-effect',
  template: `<p>{{ course()?.title ?? 'Chưa có' }}</p>`
})
export class BadCourseEffectComponent {
  private readonly api = inject(COURSE_API);

  readonly selectedId = signal('C101');
  readonly course = signal<Course | null>(null);

  private readonly watchEffect = effect(() => {
    this.api.watchCourse(this.selectedId())
      .subscribe(value => {
        this.course.set(value);
      });
  });
}
```

Timeline:

```text
Effect run 1: selectedId = C101 → subscribe C101
Effect run 2: selectedId = C202 → subscribe C202
Effect run 3: selectedId = C303 → subscribe C303

Không có subscription nào được explicitly unsubscribe
khi dependency đổi. Owner destroy cũng không tự dọn
những subscriptions được subscribe thủ công như thế.
```

### 9.2. Angular tự cleanup **effect**, không tự đoán mọi resource bên trong

Angular quản lý lifetime của `effect` theo injection context. Nhưng một RxJS `Subscription` tự tạo trong body **không được tự động gắn owner** nếu bạn không đăng ký cleanup. Đừng hiểu `effect` như một `switchMap` ẩn.

### 9.3. Getter, template helper và effect có cùng gốc vấn đề nhưng khác trigger

| Nơi mở subscription | Vì sao lặp? | Owner đúng |
| --- | --- | --- |
| Getter trong template | Template đọc lại khi view được kiểm tra | Chuyển sang field Observable/Signal và AsyncPipe/toSignal |
| Helper trong `@for` | Mỗi item/mỗi lần view check | Tạo dữ liệu view model trước, không subscribe trong helper |
| `computed` | Reevaluate khi dependency invalidates và bị đọc | Không tạo subscription trong computed; dùng bridge riêng |
| `effect` | Dependency được đọc thay đổi làm effect rerun | `onCleanup` per-run hoặc RxJS switching bên ngoài |
| Handler bấm nút | User trigger nhiều lần | Chọn concurrency + ownership; có thể hợp lệ nếu có policy |

## 10. Sửa effect bằng `onCleanup` theo từng lần chạy

Nếu sự kiện bên ngoài thực sự cần subscription riêng tương ứng với selected ID, `effect((onCleanup) => ...)` là một cách hợp lệ.

### 10.1. Component tự chứa với cleanup

```ts
// course-watch-effect.component.ts

import {
  Component,
  effect,
  inject,
  signal
} from '@angular/core';

import {
  COURSE_API,
  Course
} from './course-api.port';

@Component({
  standalone: true,
  selector: 'app-course-watch-effect',
  template: `
    <p>Khóa học: {{ course()?.title ?? 'Chưa có' }}</p>
    <p>Trạng thái: {{ status() }}</p>
  `
})
export class CourseWatchEffectComponent {
  private readonly api = inject(COURSE_API);

  private readonly _selectedId =
    signal<string | null>(null);
  private readonly _course = signal<Course | null>(null);
  private readonly _status =
    signal<'idle' | 'watching' | 'error'>('idle');

  readonly selectedId = this._selectedId.asReadonly();
  readonly course = this._course.asReadonly();
  readonly status = this._status.asReadonly();

  private readonly watchEffect = effect((onCleanup) => {
    const id = this._selectedId();

    // Không để item cũ hiện dưới ID mới.
    this._course.set(null);

    if (id === null) {
      this._status.set('idle');
      return;
    }

    this._status.set('watching');

    const sub = this.api.watchCourse(id).subscribe({
      next: course => {
        // Guard thêm khi có callback trễ giữa set và rerun:
        if (this._selectedId() !== id) return;
        if (course.id !== id) return;

        this._course.set(course);
      },

      error: () => {
        // Không hiển thị lỗi cũ cho ID mới:
        if (this._selectedId() !== id) return;
        this._status.set('error');
      }
    });

    onCleanup(() => {
      sub.unsubscribe();
    });
  });

  selectCourse(id: string | null): void {
    this._selectedId.set(id);
  }
}
```

### 10.2. Vì sao cleanup gắn với **lần chạy**?

Mỗi lần body effect chạy với ID hiện hành, nó tạo `sub` và đóng `sub` đó trong callback `onCleanup`. Khi ID đổi và Angular đồng bộ effects:

```text
setup C101  → subscription C101
ID = C202
cleanup C101 → unsubscribe C101
setup C202   → subscription C202

owner destroy
cleanup C202 → unsubscribe C202
không có setup nào tiếp theo
```

Không cần một mảng mutable `allSubscriptions` để giữ mọi resource đến cuối đời component.

### 10.3. Vì sao chỉ dùng `takeUntilDestroyed` trong body effect chưa đủ?

```ts
// Không đủ khi nguồn phải thay theo ID:
effect(() => {
  api.watchCourse(selectedId())
    .pipe(takeUntilDestroyed(destroyRef))
    .subscribe();
});
```

Mỗi lần effect chạy sẽ tạo một subscription mới, nhưng `takeUntilDestroyed` chỉ gắn các subscriptions với **owner destruction**, không tự hủy mỗi subscription cũ khi **selectedId đổi**. Từ C101 sang C202, cả hai có thể sống đến lúc component destroy.

Để thay source per-ID, dùng `onCleanup` hoặc thiết kế một pipeline `selectedId$ → switchMap(...)`.

### 10.4. Callback cleanup phải được **đăng ký sau setup thành công**

```ts
const sub = api.watchCourse(id).subscribe(...);

onCleanup(() => sub.unsubscribe());
```

Nếu adapter `watchCourse` có thể throw đồng bộ trước khi trả Observable, cần xử lý lỗi setup; callback cleanup chưa có `sub` để đóng. Với resource setup nhiều bước, đăng ký cleanup ngay khi tạo được từng tài nguyên để giảm nguy cơ leak nếu bước sau thất bại.

### 10.5. Vì sao có guard ID ngay cả khi đã unsubscribe?

Giữa lúc code gọi `_selectedId.set('C202')` và lúc effect rerun/cleanup được thực thi, một hot stream có thể phát thêm callback C101. Guard `this._selectedId() !== id` ngăn giá C101 ghi state của C202 trong cửa sổ này.

Với Promise/SDK không thực sự cancel, cần guard **request generation** còn mạnh hơn, nhất là khi chuyển A → B → A. Một phép so ID đơn độc có thể nhận nhầm request A cũ là hợp lệ vì ID đã quay về A.

### 10.6. Không đọc state phụ ngoài ý muốn trong effect

`effect` theo dõi các Signals được đọc **đồng bộ trong body lần chạy hiện hành**. Nếu logger/helper cũng đọc một Signal `debugLevel()` trong body, việc thay debugLevel có thể khiến effect reconnect ngoài ý muốn.

Dùng `untracked(() => logger.log(...))` cho những incidental reads không phải dependency; **không** bọc ID/tenant/auth scope bằng untracked nếu chúng thực sự quyết định nguồn.

## 11. `DestroyRef.onDestroy`, `takeUntilDestroyed` và `onCleanup` khác nhau

Ba công cụ có phạm vi rõ ràng:

| Công cụ | Đóng khi ID đổi? | Đóng khi owner destroy? | Nên dùng khi |
| --- | --- | --- | --- |
| `effect(onCleanup)` | **Có**, trước rerun | **Có**, khi effect owner destroy | Resource được tạo theo lần effect run |
| `DestroyRef.onDestroy` | Không | Có | Resource sống đúng toàn vòng đời owner |
| `takeUntilDestroyed(destroyRef)` | Không tự động | Có | RxJS subscription cố định theo owner |
| `switchMap` | Có, khi outer phát input mới | Nếu outer unsubscribe | Inner sources phụ thuộc Observable input |
| `AsyncPipe` | Khi observable binding đổi hoặc view destroy | Có | Template dùng Observable |
| `toSignal` | Phụ thuộc nội bộ pipeline được cấp | Có theo owner mặc định | Observable → Signal bridge tạo một lần |
| RxJS `finalize` | Khi subscription bị unsubscribe/complete/error | Nếu subscription được đóng | Cleanup/counters theo lifetime subscription |

### 11.1. Cẩn thận anti-pattern chỉ đăng ký onDestroy trong effect

```ts
// SAI cho resource gắn mỗi lần effect chạy:
effect(() => {
  const id = selectedId();
  const sub = api.watchCourse(id).subscribe();

  destroyRef.onDestroy(() => sub.unsubscribe());
});
```

Các `onDestroy` callbacks tích lũy, chỉ thực thi cuối đời. Trong lúc ID đổi, mọi subscriptions trước vẫn sống.

### 11.2. Một subscription cố định theo owner thì sao?

```ts
const destroyRef = inject(DestroyRef);

notifications$.pipe(
  takeUntilDestroyed(destroyRef)
).subscribe(notification => {
  externalTelemetry.send(notification);
});
```

Ví dụ này **có thể hợp lý** nếu `notifications$` là một source duy nhất cho toàn vòng đời owner, telemetry side effect có chủ ý, error policy đã được thiết kế và subscription tạo ở constructor/field/init đúng một lần. Không cần buộc mọi thứ qua `effect`.

### 11.3. `finalize` không có nghĩa “request thành công”

`finalize` chạy khi subscription **complete**, **error** hoặc **unsubscribe**. Nếu đặt:

```ts
finalize(() => status.set('success'))
```

thì hủy request cũ cũng có thể báo success sai. Dùng `next/error` và state machine theo policy, và cần guard không để callback/teardown của request cũ ghi đè status request mới.

## 12. Error handling và nguồn sống lâu

Một nguyên nhân khiến developers đưa `subscribe` vào getter là “muốn có kết quả ngay, lỗi thì thử lại ở lần getter tiếp theo”. Cách này không kiểm soát retry hay network.

### 12.1. HTTP error nên là event của luồng được quản lý

```ts
type LoadState<T> =
  | { readonly kind: 'loading' }
  | { readonly kind: 'ready'; readonly data: T }
  | { readonly kind: 'error'; readonly message: string };
```

Có thể xây `Observable<LoadState<T>>` bằng `switchMap`, `map`, `catchError` và `startWith`. Component hiển thị theo `kind` thay vì tạo thêm request bất cứ khi nào một getter được đọc.

### 12.2. Outer `catchError` dễ làm mất input mới

```ts
// Sai nếu outer cần tiếp tục nhận search input:
input$.pipe(
  switchMap(q => api.searchCourses(q)),
  catchError(() => EMPTY)
);
```

Sau lần request A error, outer có thể complete với `EMPTY`, không xử lý B nữa. Đặt catch **bên trong inner** nếu mục tiêu là cô lập lỗi cho mỗi request, như mẫu ở mục 7.

### 12.3. Retry phải là một intent, không phải một lượt render

`distinctUntilChanged` trên query typing giảm request trùng, nhưng một nút **Thử lại** với cùng query cần trigger riêng. Không dựa vào getter bị đọc lại để “tự retry” — đó là retry không có giới hạn hoặc điều kiện rõ ràng.

### 12.4. `retry` tự subscribe lại theo policy; không liên quan getter

`retry({count:2,delay:...})` có thể subscribe lại inner HTTP khi error nếu lỗi phù hợp. Nhưng bạn phải cân nhắc tính idempotent và tác dụng backend; không dùng retry mù cho thao tác ghi có thể đã commit.

## 13. `shareReplay` giúp chia sẻ luồng, không chữa factory tạo lặp

Một biện pháp thường được thử sau khi thấy duplicate HTTP là `shareReplay(1)`. Nó chỉ có ích khi **các subscribers dùng cùng một Observable instance đã share**.

### 13.1. Dùng `shareReplay` trên field ổn định

```ts
import { shareReplay } from 'rxjs';

export class StableCourseFacade {
  private readonly api = inject(COURSE_API);

  readonly sharedCourse$ = this.api.watchCourse('C101').pipe(
    shareReplay({
      bufferSize: 1,
      refCount: true
    })
  );
}
```

Trong cùng một instance `StableCourseFacade`, những subscribers đồng thời có thể dùng chung subscription upstream; subscriber đến sau có thể nhận lại giá trị buffered theo hợp đồng của operator.

**Phạm vi cache** phụ thuộc lifetime facade, nguồn complete/error và cách chia sẻ. `refCount:true` giúp unsubscribe upstream khi không còn downstream subscribers trong các trường hợp thích hợp, nhưng không tự là TTL, cache theo ID hoặc reset sau logout.

### 13.2. Anti-pattern: share trong getter

```ts
// VẪN SAI:
get course$() {
  return this.api.watchCourse('C101').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Mỗi lần gọi getter tạo một pipeline mới với **bộ nhớ đệm và ownership riêng**. Hai AsyncPipe đọc getter không nhất thiết chia sẻ cùng một instance, nên vẫn có thể gây HTTP trùng.

### 13.3. Cache theo khóa là một vấn đề khác

Nếu cần lấy `C101` và `C202` cùng lúc hoặc cache theo user/tenant, phải có key bao gồm identity và chính sách invalidation. Đặt `shareReplay` một lần trên observable của C101 không tự trở thành cache đa ID.

Một Map cache không giới hạn có thể giữ dữ liệu lỗi thời hoặc dữ liệu tenant khác sau logout. Cần xác định phạm vi DI, TTL, eviction, stale policy và bảo mật.

### 13.4. `AsyncPipe` có thể được ưu tiên hơn share không cần thiết

Với một component chỉ cần hiện một VM, unwrap một lần:

```html
@if (vm$ | async; as vm) {
  <h2>{{ vm.title }}</h2>
  <p>{{ vm.subtitle }}</p>
  <span>{{ vm.status }}</span>
}
```

Một AsyncPipe trên một Observable ổn định thường đơn giản hơn tạo shareReplay chỉ để tránh nhiều pipe instances. Chỉ thêm share khi có nhiều consumers thực sự cần cùng upstream work.


## 14. Chọn ranh giới subscription theo mục đích

Không có một công thức thay thế `subscribe` dùng cho mọi component. Hãy chọn theo **loại source và owner**.

| Nhu cầu | Mẫu thường phù hợp | Vì sao |
| --- | --- | --- |
| Template hiển thị một Observable | Field `vm$` ổn định + `AsyncPipe` | Angular quản lý subscribe/unsubscribe của view |
| Template hiển thị Observable dưới dạng Signal | `toSignal(vm$, ...)` tạo một lần | Một bridge được sở hữu bởi injector |
| Selected ID thay liên tục, chỉ cần latest | `selectedId$ → switchMap(api.watch)` | Hủy inner cũ khi input mới đến |
| Signal ID thay, nguồn ngoài cần per-run subscription | `effect((onCleanup)=>...)` | Cleanup trước rerun và khi owner destroy |
| Luồng telemetry sống suốt component | `takeUntilDestroyed(destroyRef)` | Owner destroy là điểm kết thúc |
| Chuỗi ghi cần tuần tự | `concatMap` trong event stream ổn định | Giữ lệnh theo thứ tự, không tạo stream trong getter |
| Submit không muốn chạy đồng thời | `exhaustMap` theo policy rõ | Bỏ trigger mới trong lúc xử lý |
| Cần share một HTTP result cho nhiều consumers | Một shared Observable instance + `shareReplay` có phạm vi | Tránh subscription trùng trên cùng instance |
| Tính một giá trị từ các Signals | `computed` thuần | Không tạo resource và có memoization |
| Đọc dữ liệu từ NgRx Store | `createSelector` + `store.select/selectSignal` | Dẫn xuất thuần, memoized |

### 14.1. Vòng đời dữ liệu và vòng đời command là hai khái niệm

`selectedId` là **state hiện hành**; nó có thể thay nhiều lần nhưng UI chỉ cần kết quả tương ứng ID mới nhất. Một click **Lưu** là **command** có ý nghĩa độc lập; không được âm thầm bỏ chỉ vì có một command mới hơn, trừ khi nghiệp vụ cho phép.

Chọn `switchMap` cho mọi Observable không tự tránh được antipattern. Trước tiên phải đảm bảo **luồng input/pipeline tồn tại ổn định**, sau đó mới chọn concurrency operator đúng nghiệp vụ.

### 14.2. Khi nào cần `shareReplay` ngoài `AsyncPipe`?

Nếu hai components thực sự cùng dùng một expensive cold HTTP source qua facade, việc chia sẻ có thể hợp lý. Nhưng nếu component chỉ cần một màn hình hiển thị VM, có thể unwrap một lần ở template, đơn giản hơn tạo cache toàn cục.

Nếu làm cache, câu hỏi tiếp theo không phải “dùng bufferSize 1 hay 2” mà là: **cache có scope user/tenant nào, invalidation khi nào, bao nhiêu entries, có giữ dữ liệu sau logout không?**

## 15. NgRx Store, selectors và Effects: cùng bài toán ownership

NgRx tổ chức dữ liệu khác local component state, nhưng anti-pattern tương tự nếu dùng read path để mở subscriptions hoặc dispatch actions.

### 15.1. Projector không được gọi `subscribe`

```ts
import { createSelector } from '@ngrx/store';

// SAI — projector đang tạo side effect:
const selectCourseTitleBad = createSelector(
  selectSelectedId,
  id => {
    api.watchCourse(id).subscribe(...);
    return 'Đang tải...';
  }
);
```

Một selector được gọi từ nhiều consumers hoặc được tính lại theo input, không phải nơi có quyền mở HTTP/Socket. Projector phải **thuần**, nhận input values và trả derived value.

Đúng:

```ts
const selectSelectedCourseTitle = createSelector(
  selectSelectedCourse,
  course => course?.title ?? 'Chưa chọn'
);
```

Nguồn `selectSelectedCourse` đọc entity từ state do reducer/Effect cập nhật, không gọi API.

### 15.2. Đừng dispatch load trong template getter

```ts
// SAI:
get selectedCourse() {
  this.store.dispatch(CoursesActions.loadSelected());
  return this.store.selectSignal(selectSelectedCourse)();
}
```

Mỗi lần getter được đọc có thể dispatch lặp. Việc tạo `selectSignal(...)` lặp trong getter cũng là một sự thiết lập bridge/đối tượng reactive không cần thiết.

Đúng hơn:

```ts
readonly selectedCourse = this.store.selectSignal(
  selectSelectedCourse
);

onOpenDetail(): void {
  this.store.dispatch(CoursesActions.detailOpened());
}
```

Đây là ví dụ đặt command ở **event handler** có tên. Một NgRx Effect có thể lắng nghe `detailOpened` và gọi API, rồi đưa success/failure về reducer. Component không bắt API chạy trong đường đọc template.

### 15.3. NgRx Effect được định nghĩa một lần, inner được quản lý bằng flattening operator

```ts
// courses.effects.ts — ví dụ kiến trúc

import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import {
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

import { COURSE_API } from './course-api.port';
import { CoursesActions } from './courses.actions';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(COURSE_API);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CoursesActions.searchRequested),

      switchMap(({ query }) =>
        this.api.searchCourses(query).pipe(
          map(courses =>
            CoursesActions.searchSucceeded({
              query,
              courses
            })
          ),

          catchError(() =>
            of(
              CoursesActions.searchFailed({
                query,
                message: 'Không tải được.'
              })
            )
          )
        )
      )
    )
  );
}
```

`CoursesActions` được định nghĩa tại feature trong file ví dụ khác; đây là **mẫu kiến trúc**, không ngầm tạo một action group bên ngoài phạm vi bài. Kết nối `searchRequested/succeeded/failed` với reducers theo thiết kế của ứng dụng.

`createEffect` thiết lập **một effect source** theo lifecycle NgRx. Khi action query mới đến, `switchMap` quản lý inner HTTP. Không gọi `createEffect` từ template helper hoặc getter.

### 15.4. Angular Signal `effect` khác NgRx Effects

- Angular `effect` theo dõi Signals đã đọc trong body và có `onCleanup` per-run.
- NgRx Effects phản ứng với Actions Observable và dùng RxJS operators để điều khiển inner subscriptions.
- Cả hai cần được tạo ở **vị trí lifecycle ổn định**.
- Không xem Angular `effect(() => subscribe())` là tương đương `actions$.pipe(switchMap(...))` nếu không có cleanup.

### 15.5. Selector memoization không chữa lỗi subscription bên ngoài

Nếu một component đã subscribe ba lần vào `store.select(selector)` từ getter, `createSelector` có thể memoize **kết quả project**, nhưng vẫn có ba downstream subscriptions/observers. Đừng dùng memoization của selector như bằng chứng mọi subscriptions đã được quản lý.

## 16. Instrumentation: đếm subscribe và unsubscribe thực sự

Để điều tra, đếm **execution của nguồn** và **teardown**, không chỉ đếm số lần method trả về Observable.

### 16.1. `defer` phân biệt factory với subscription

```ts
import {
  Observable,
  defer,
  finalize
} from 'rxjs';

function traceSubscriptions<T>(
  label: string,
  sourceFactory: () => Observable<T>
): Observable<T> {
  return defer(() => {
    console.info('[subscribe]', label);

    return sourceFactory().pipe(
      finalize(() => {
        console.info('[teardown]', label);
      })
    );
  });
}
```

Bên ngoài `defer`, tạo một Observable mới không nhất thiết khởi chạy producer. Bên trong `defer` chạy **khi subscribe**; `finalize` chạy khi inner complete/error/unsubscribe.

### 16.2. Đừng coi mọi `finalize` là destroy

Nếu HTTP complete bình thường, finalize vẫn chạy. Nếu HTTP error, finalize vẫn chạy. Nếu `switchMap` hủy HTTP cũ, finalize cũng chạy.

Instrumentation chỉ cho biết **subscription kết thúc**, không tự phân loại nguyên nhân. Nếu cần biết cancel vs complete/error, thêm state/notifications/`tap` theo nhu cầu diagnostic.

### 16.3. Ghi lý do hủy khi cần

```ts
type CloseReason =
  | 'complete'
  | 'error'
  | 'unsubscribe';

function observeLifecycle<T>(
  label: string,
  source$: Observable<T>
): Observable<T> {
  return new Observable<T>(observer => {
    let reason: CloseReason = 'unsubscribe';

    const sub = source$.subscribe({
      next: value => observer.next(value),

      error: error => {
        reason = 'error';
        observer.error(error);
      },

      complete: () => {
        reason = 'complete';
        observer.complete();
      }
    });

    return () => {
      sub.unsubscribe();
      console.debug(label, 'closed:', reason);
    };
  });
}
```

Đây chỉ là **diagnostic helper**, không phải code bắt buộc của production. Nó đơn giản hóa loại nguyên nhân cho trường hợp subscription bình thường; với source đồng bộ/exception trong callback, cần thử kỹ với implementation thật và chỉ bật tracing khi điều tra. Đừng log dữ liệu riêng tư hoặc secrets.

### 16.4. Mốc kiểm tra khi rời trang

Giữ một bộ đếm `opened`/`closed` cho source có thể sống dài:

```text
Vào màn hình  → opened tăng 1
Đổi C101→C202 → closed tăng 1, opened tăng 1
Rời màn hình  → closed tăng 1

Sau khi owner destroy:
opened === closed
```

Bất biến này chỉ có nghĩa khi mọi subscriptions tạo bởi **owner đó** được tính, không trộn với các subscriptions root/global được phép sống lâu. Một Observable HTTP tự complete cũng làm closed tăng trước khi component rời trang.

## 17. Fake API chủ động phát sự kiện và ghi nhận teardown

Để kiểm thử antipattern getter/effect, dùng một fake hot source **không tự complete**, nhằm quan sát tài nguyên bị giữ khi chưa gọi unsubscribe.

### 17.1. RecordingCourseApi

```ts
// recording-course-api.ts

import {
  Observable,
  Subject,
  of
} from 'rxjs';

import {
  Course,
  CourseApi
} from './course-api.port';

export class RecordingCourseApi implements CourseApi {
  readonly opened: string[] = [];
  readonly closed: string[] = [];
  readonly searchCalls: string[] = [];

  private readonly channels =
    new Map<string, Subject<Course>>();

  private channelFor(id: string): Subject<Course> {
    let channel = this.channels.get(id);

    if (!channel) {
      channel = new Subject<Course>();
      this.channels.set(id, channel);
    }

    return channel;
  }

  watchCourse(id: string): Observable<Course> {
    return new Observable<Course>(observer => {
      // Đếm khi subscriber THỰC SỰ kết nối.
      this.opened.push(id);

      const sub = this.channelFor(id).subscribe(observer);

      return () => {
        this.closed.push(id);
        sub.unsubscribe();
      };
    });
  }

  searchCourses(query: string): Observable<readonly Course[]> {
    this.searchCalls.push(query);

    // Chỉ phục vụ các tests không quan tâm tới HTTP.
    return of([]);
  }

  emit(course: Course): void {
    this.channelFor(course.id).next(course);
  }

  // Chỉ sử dụng khi dọn tài nguyên của test cố ý tạo leak.
  completeAll(): void {
    for (const channel of this.channels.values()) {
      channel.complete();
    }
  }
}
```

### 17.2. Vì sao không dùng `of(C101)` cho test cleanup?

`of(C101)` phát rồi complete **ngay trong subscription**, nên teardown xảy ra trước khi bạn đổi selectedId. Một test chỉ đo `closed` sau khi đổi ID sẽ không biết cleanup do Angular hay do source đã complete.

`RecordingCourseApi.watchCourse` giữ stream mở qua `Subject` đến khi subscriber gọi unsubscribe hoặc test đóng channel. Đây là setup thích hợp để chứng minh nguồn cũ còn lắng nghe hay đã bị ngắt.

### 17.3. Một fake mới cho mỗi test

Trong mỗi `beforeEach` tạo `new RecordingCourseApi()` để `opened/closed` không tích lũy từ những test khác. Không dùng singleton fake root qua nhiều tests rồi suy diễn “đã có ba subscriptions từ một lượt render”.

### 17.4. Sau khi test antipattern cố ý leak, phải dọn giả lập

Test bad behavior có thể cố ý để `closed=[]` sau `fixture.destroy()`, nhằm chứng minh Angular không tự đóng manual subscription. **Sau khi đã assert**, gọi `api.completeAll()` để giải phóng những observers thuộc fake và tránh state test giữ lại listeners trong quá trình test runner chạy tiếp.

`completeAll()` lúc đó chỉ phục vụ **teardown cuối test**, không được gọi trước assertion để giả vờ getter đã unsubscribe đúng.

## 18. Jasmine/TestBed: test bắt getter subscribe lặp

Một test component chỉ assert text cuối có thể pass dù getter mở nhiều subscriptions. Test dưới đây đo **nguyên nhân**.

### 18.1. Test duplicate subscribers khi change detection chạy lại

```ts
// bad-course-title.component.spec.ts

import {
  TestBed
} from '@angular/core/testing';

import {
  BadCourseTitleComponent
} from './bad-course-title.component';

import {
  COURSE_API
} from './course-api.port';

import {
  RecordingCourseApi
} from './recording-course-api';

describe('BadCourseTitleComponent anti-pattern', () => {
  it('mỗi lần đọc getter lại mở thêm subscription', () => {
    const api = new RecordingCourseApi();

    TestBed.configureTestingModule({
      imports: [BadCourseTitleComponent],
      providers: [
        { provide: COURSE_API, useValue: api }
      ]
    });

    const fixture = TestBed.createComponent(
      BadCourseTitleComponent
    );

    fixture.detectChanges();

    const countAfterFirstRead = api.opened.length;

    expect(countAfterFirstRead).toBeGreaterThan(0);

    // Component dùng default change detection; lần check mới
    // có thể đọc lại getter và tạo subscription mới.
    fixture.detectChanges();

    expect(api.opened.length)
      .toBeGreaterThan(countAfterFirstRead);

    // Source fake chưa complete, getter không giữ Subscription.
    expect(api.closed).toEqual([]);

    fixture.destroy();

    // Angular không tự đóng manual subscribe của getter.
    expect(api.closed).toEqual([]);

    // Chỉ cleanup TEST để không giữ fake observers qua ca sau.
    api.completeAll();
  });
});
```

### 18.2. Test này nhằm chứng minh anti-pattern, không phải code được khuyến khích

Đây là một **negative demonstration** cho lớp học. Production không nên giữ `BadCourseTitleComponent` như một behavior cần duy trì. Sau khi refactor, thay test trên bằng invariant **“một owner chỉ có một subscription cần thiết”** và **“sau owner destroy, closed tăng tương ứng”**.

### 18.3. Tránh assert một số lần render tuyệt đối

Angular versions và test modes có thể kiểm tra view số lần khác nhau. `expect(api.opened.length).toBe(2)` quá gắn với implementation của change detection. Kiểm tra **mối quan hệ** giữa hai lần chủ động `fixture.detectChanges()` là đủ để làm lộ lỗi trong ví dụ.

### 18.4. Source sync có thể gây lỗi khác

Nếu fake `watchCourse` trả `of(C101)` ngay, callback sẽ set `currentTitle` trong lúc getter đang được template đọc. Tùy lifecycle, Angular dev mode có thể phát hiện expression changed sau khi checked; đây là một lý do khác không tạo side effect trong getter. Dùng fake stream không phát trong test trên để tập trung vào subscription count, không trộn với change detection consistency.

### 18.5. Test sau refactor: AsyncPipe chỉ giữ một subscription cần thiết

Đối chiếu negative test bằng `CourseTitleComponent` ở mục 6. Component này có `readonly course$` ổn định, template chỉ dùng một `AsyncPipe`:

```ts
it('AsyncPipe không subscribe lại chỉ vì detectChanges', () => {
  const api = new RecordingCourseApi();

  TestBed.configureTestingModule({
    imports: [CourseTitleComponent],
    providers: [
      { provide: COURSE_API, useValue: api }
    ]
  });

  const fixture = TestBed.createComponent(
    CourseTitleComponent
  );

  fixture.detectChanges();

  expect(api.opened).toEqual(['C101']);
  expect(api.closed).toEqual([]);

  fixture.detectChanges();

  // Một subscription vẫn dùng lại Observable field cũ.
  expect(api.opened).toEqual(['C101']);
  expect(api.closed).toEqual([]);

  fixture.destroy();

  // Angular sở hữu subscription của AsyncPipe.
  expect(api.closed).toEqual(['C101']);
});
```

Bổ sung imports `CourseTitleComponent`, `COURSE_API`, `RecordingCourseApi` và `TestBed` từ các file đã giới thiệu khi đưa test này thành một spec riêng. Ca này sử dụng **một AsyncPipe** và hot fake chưa complete để kết quả teardown có ý nghĩa.

## 19. Test effect đã sửa: C101 → C202 → C101

Đây là bài kiểm thử quan trọng vì **chỉ kiểm kết quả cuối không bắt được listener cũ chưa hủy**.

### 19.1. Test rerun và teardown

```ts
// course-watch-effect.component.spec.ts

import {
  TestBed
} from '@angular/core/testing';

import {
  CourseWatchEffectComponent
} from './course-watch-effect.component';

import {
  COURSE_API
} from './course-api.port';

import {
  RecordingCourseApi
} from './recording-course-api';

import {
  C101,
  C202
} from './course-fixtures';

describe('CourseWatchEffectComponent cleanup', () => {
  let api: RecordingCourseApi;

  beforeEach(() => {
    api = new RecordingCourseApi();

    TestBed.configureTestingModule({
      imports: [CourseWatchEffectComponent],
      providers: [
        { provide: COURSE_API, useValue: api }
      ]
    });
  });

  it('hủy cũ trước khi mở nguồn mới, kể cả A→B→A', () => {
    const fixture = TestBed.createComponent(
      CourseWatchEffectComponent
    );

    fixture.detectChanges();
    TestBed.tick();

    const component = fixture.componentInstance;

    // Ban đầu null, không có subscription.
    expect(api.opened).toEqual([]);

    component.selectCourse('C101');
    TestBed.tick();

    expect(api.opened).toEqual(['C101']);
    expect(api.closed).toEqual([]);

    api.emit(C101);
    expect(component.course()).toEqual(C101);

    component.selectCourse('C202');
    TestBed.tick();

    expect(api.opened).toEqual(['C101', 'C202']);
    expect(api.closed).toEqual(['C101']);
    expect(component.course()).toBeNull();

    // C101 đã bị unsubscribe, không được ghi state.
    api.emit({
      id: 'C101',
      title: 'Kết quả C101 đã lỗi thời'
    });

    expect(component.course()).toBeNull();

    api.emit(C202);
    expect(component.course()).toEqual(C202);

    component.selectCourse('C101');
    TestBed.tick();

    expect(api.opened)
      .toEqual(['C101', 'C202', 'C101']);

    expect(api.closed)
      .toEqual(['C101', 'C202']);

    // Đổi sang ID C101 lần thứ hai tạo một owner mới.
    api.emit(C101);
    expect(component.course()).toEqual(C101);

    fixture.destroy();

    expect(api.closed)
      .toEqual(['C101', 'C202', 'C101']);
  });
});
```

### 19.2. Những invariants được assert

1. ID null ban đầu → không subscribe.
2. C101 → đúng một subscription C101.
3. Đổi sang C202 → **đóng C101 trước**, mở C202.
4. C101 phát tiếp → không ghi state khi C202 được chọn.
5. Trở lại C101 → đóng C202, mở **subscription C101 mới**.
6. Hủy fixture → đóng **subscription C101 hiện hành**.

Kết quả C101 sau lần quay lại là giá trị hợp lệ nếu do **subscription C101 mới** nhận. Không dùng một biến Boolean theo ID để kết luận mọi kết quả C101 trước đó đều hợp lệ.

### 19.3. Vì sao không chỉ so `opened.length===3`?

Nếu code mở C101 lần thứ hai nhưng vẫn giữ subscription C101 cũ, `opened.length` cũng có thể là 3 trong khi `closed` chỉ chứa C202. Test phải kiểm tra **cặp opened/closed** theo trình tự và thử emit sau cancellation.

### 19.4. Tránh trộn kiểm thử Angular effect và HTTP cùng lúc khi chưa cần

`RecordingCourseApi` là fake Observable rõ ràng. Nó giúp xác minh lifecycle effect với `TestBed.tick()` mà không phải đồng thời cấu hình HTTP testing, backend, network timing và timeout. Kiểm tra HttpClient cancellation ở bài test khác đúng tầng.

## 20. Test một ID không đổi và owner destroy

### 20.1. Same ID không buộc effect rerun

```ts
it('select cùng ID không tạo subscription mới', () => {
  const fixture = TestBed.createComponent(
    CourseWatchEffectComponent
  );

  fixture.detectChanges();
  TestBed.tick();

  const component = fixture.componentInstance;

  component.selectCourse('C101');
  TestBed.tick();

  expect(api.opened).toEqual(['C101']);

  component.selectCourse('C101');
  TestBed.tick();

  expect(api.opened).toEqual(['C101']);
  expect(api.closed).toEqual([]);

  fixture.destroy();

  expect(api.closed).toEqual(['C101']);
});
```

Angular `signal` dùng equality mặc định tương đương `Object.is`. Một primitive string được set lại bằng cùng giá trị không tự làm Signal invalidates. Nếu dùng object identity mới `{id:'C101'}`, có thể dẫn tới rerun; muốn coi “cùng ID” là không đổi, normalize key hoặc thiết lập equality policy có ý nghĩa.

### 20.2. Chọn null ngừng nguồn

```ts
it('chọn null đóng nguồn và không mở source null', () => {
  const fixture = TestBed.createComponent(
    CourseWatchEffectComponent
  );

  fixture.detectChanges();
  TestBed.tick();

  const component = fixture.componentInstance;

  component.selectCourse('C202');
  TestBed.tick();

  component.selectCourse(null);
  TestBed.tick();

  expect(api.opened).toEqual(['C202']);
  expect(api.closed).toEqual(['C202']);
  expect(component.course()).toBeNull();
  expect(component.status()).toBe('idle');

  fixture.destroy();
});
```

### 20.3. Owner bị destroy không tự gọi `complete` của hot Subject

Khi `fixture.destroy()` làm `onCleanup` gọi `unsubscribe`, `RecordingCourseApi` ghi `closed=['C202']`. Fake `Subject` vẫn có thể được dùng bởi các subscribers khác; không nên gọi `subject.complete()` trong cleanup của một component nếu producer là shared source.

### 20.4. Sau destroy, không gọi component như API lâu dài

Bạn có thể emit một event từ fake sau khi fixture đã destroy để xác minh callback cũ không còn ghi state, nhưng đó chỉ là test instrumentation. Đừng thiết kế production consumer giữ reference tới component đã hủy rồi tiếp tục gọi methods của nó.

## 21. Test `toSignal` tạo một subscription có owner

Sau khi đã thử `effect(onCleanup)`, hãy chứng minh kiến trúc thay thế `toSignal` + `switchMap` cũng có đúng lifecycle.

### 21.1. Test theo lựa chọn ID

```ts
// course-signal.component.spec.ts

import { TestBed } from '@angular/core/testing';

import { CourseSignalComponent } from './course-signal.component';
import { COURSE_API } from './course-api.port';
import { RecordingCourseApi } from './recording-course-api';
import { C101, C202 } from './course-fixtures';

it('toSignal/switchMap đóng inner cũ và owner cuối', () => {
  const api = new RecordingCourseApi();

  TestBed.configureTestingModule({
    imports: [CourseSignalComponent],
    providers: [
      { provide: COURSE_API, useValue: api }
    ]
  });

  const fixture = TestBed.createComponent(
    CourseSignalComponent
  );

  fixture.detectChanges();
  TestBed.tick();

  const component = fixture.componentInstance;

  component.select('C101');
  TestBed.tick();

  expect(api.opened).toEqual(['C101']);

  api.emit(C101);

  expect(component.courseState()).toEqual({
    kind: 'ready',
    course: C101
  });

  component.select('C202');
  TestBed.tick();

  expect(api.closed).toEqual(['C101']);
  expect(api.opened).toEqual(['C101', 'C202']);

  api.emit(C202);

  expect(component.courseState()).toEqual({
    kind: 'ready',
    course: C202
  });

  fixture.destroy();

  expect(api.closed).toEqual(['C101', 'C202']);
});
```

### 21.2. Vì sao không assert từng `set` liên tiếp tạo một inner?

`toObservable(signal)` có cơ chế đồng bộ/stabilization của Angular. Nếu bạn set C101, C202, C303 trước khi Angular phát phiên bản ổn định cho `selectedId$`, không có cam kết mọi ID trung gian đều đi qua `switchMap`.

Nếu nghiệp vụ cần xử lý **mọi command**, dùng một event Observable thay vì chỉ Signal chứa giá trị hiện hành. Bài test trên **flush giữa các lần select** để kiểm tra từng transition riêng.

### 21.3. `toSignal` không thay thế policy error/loading

Ví dụ `CourseSignalComponent` có `kind:'idle'/'ready'/'error'` nhưng chưa khai báo loading. Khi áp dụng thực tế, bổ sung `startWith({kind:'loading'})` trong inner hoặc state machine khác, tránh giữ dữ liệu C101 trong thời gian đang tải C202 nếu yêu cầu UI phải clear.

## 22. HttpTestingController: duplicate request và hủy request cũ

Với HTTP cold, số lượng GET là dấu hiệu rất rõ của subscription tạo lặp. Nhưng tốt nhất tách **logic concurrency** ra một facade có một query stream ổn định và dùng HttpTestingController để kiểm tra actual request cancellation.

### 22.1. Facade tìm kiếm không mở HTTP trong getter

```ts
// http-course-search.facade.ts

import {
  Injectable,
  inject
} from '@angular/core';
import {
  HttpClient
} from '@angular/common/http';
import {
  Observable,
  Subject,
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

import { Course } from './course-api.port';

export type HttpSearchResult =
  | {
      readonly kind: 'ready';
      readonly query: string;
      readonly courses: readonly Course[];
    }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    };

@Injectable()
export class HttpCourseSearchFacade {
  private readonly http = inject(HttpClient);

  // Một command stream của facade instance.
  private readonly queriesSubject = new Subject<string>();

  readonly results$: Observable<HttpSearchResult> =
    this.queriesSubject.pipe(
      switchMap(query =>
        this.http.get<readonly Course[]>(
          '/api/courses',
          { params: { query } }
        ).pipe(
          map((courses): HttpSearchResult => ({
            kind: 'ready',
            query,
            courses
          })),

          catchError(() =>
            of<HttpSearchResult>({
              kind: 'error',
              query,
              message: 'Không tải được khóa học.'
            })
          )
        )
      )
    );

  search(query: string): void {
    this.queriesSubject.next(query);
  }
}
```

`'/api/courses'` là **endpoint giả định chỉ cho ví dụ test**, không là endpoint đã xác minh ở repository. Facade cố tình **không subscribe trong getter**; một consumer subscribe vào `results$` một lần, còn `search(...)` phát một command.

**Thứ tự subscribe quan trọng:** `queriesSubject` là `Subject` không replay. Nếu gọi `search()` **trước** khi `results$` có subscriber, command sẽ bị bỏ lỡ. Trong bài test, `results$.subscribe(...)` luôn chạy trước `facade.search(...)`. Với UI thực, có thể cần một trigger state/command khác nếu thao tác tìm kiếm phải được ghi nhận trước khi view subscribe.

### 22.2. Test HTTP A bị hủy khi query B xuất hiện

```ts
// http-course-search.facade.spec.ts

import { TestBed } from '@angular/core/testing';
import {
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

import {
  HttpCourseSearchFacade,
  HttpSearchResult
} from './http-course-search.facade';

import { C202 } from './course-fixtures';

describe('HttpCourseSearchFacade', () => {
  let facade: HttpCourseSearchFacade;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        HttpCourseSearchFacade
      ]
    });

    facade = TestBed.inject(HttpCourseSearchFacade);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('B hủy GET A, chỉ B cập nhật output', () => {
    const results: HttpSearchResult[] = [];

    // Trong TEST, explicit subscription là hợp lệ,
    // vì test có owner và unsubscribe ở cuối.
    const sub = facade.results$.subscribe(result => {
      results.push(result);
    });

    facade.search('angular');

    const reqA = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('query') === 'angular'
    );

    facade.search('rxjs');

    expect(reqA.cancelled).toBeTrue();

    const reqB = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('query') === 'rxjs'
    );

    reqB.flush([C202]);

    expect(results).toEqual([{
      kind: 'ready',
      query: 'rxjs',
      courses: [C202]
    }]);

    sub.unsubscribe();
  });
});
```

### 22.3. Đây là test request cancellation của client, không phải server rollback

`reqA.cancelled===true` xác nhận Angular HTTP testing request A đã bị cancel ở client subscription. Nó không tự xác nhận server đã ngừng tính toán hoặc hủy mutation.

Với GET tìm kiếm, thường kết quả A đã lỗi thời nên `switchMap` là hợp lý. Với POST/PUT, cancellation và retry cần policy nghiệp vụ khác.

### 22.4. Test lỗi A không làm mất query B

```ts
it('HTTP 503 của A không giết stream nhận B', () => {
  const results: HttpSearchResult[] = [];

  const sub = facade.results$.subscribe(result => {
    results.push(result);
  });

  facade.search('angular');

  const reqA = httpMock.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('query') === 'angular'
  );

  reqA.flush(
    { message: 'Service unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(results).toEqual([{
    kind: 'error',
    query: 'angular',
    message: 'Không tải được khóa học.'
  }]);

  facade.search('rxjs');

  const reqB = httpMock.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('query') === 'rxjs'
  );

  reqB.flush([C202]);

  expect(results).toEqual([
    {
      kind: 'error',
      query: 'angular',
      message: 'Không tải được khóa học.'
    },
    {
      kind: 'ready',
      query: 'rxjs',
      courses: [C202]
    }
  ]);

  sub.unsubscribe();
});
```

**Điều được kiểm tra:** `catchError` nằm ở inner của `switchMap`, nên outer `queriesSubject` tiếp tục nhận B sau một HTTP error của A. Nếu outer catch trả `EMPTY` rồi complete toàn stream, request B có thể không bao giờ được tạo.

### 22.5. `HttpTestingController.expectOne` không chứng minh chỉ có một subscriber ở mọi nơi

`expectOne` chứng minh số request **matching** tại thời điểm assert; có thể còn request khác không match và `verify` sẽ phát hiện nếu còn outstanding. Nếu một HTTP đã complete hoặc bị tiêu thụ bởi phần khác trước assertion, cần thiết kế test phù hợp. Khi mục đích là “không trùng GET”, assert đúng endpoint/params và kiểm tra request count trong cùng time window.

## 23. Promise/SDK không cancel được: A → B → A cần generation guard

Với Promise hoặc third-party SDK, unsubscribe từ wrapper Observable có thể không thực sự ngừng công việc đã khởi phát. Giả sử:

```text
A1 bắt đầu tải C101
B2 bắt đầu tải C202
A3 bắt đầu tải C101

A1 trả muộn sau A3
```

Một check `currentId === 'C101'` **không đủ**, vì current ID đã quay về C101. Phải xác nhận callback thuộc **phiên request hiện hành**, không chỉ cùng khóa.

### 23.1. Mẫu với AbortController + phiên bản request

```ts
import {
  Component,
  effect,
  InjectionToken,
  inject,
  signal
} from '@angular/core';
import { Course } from './course-api.port';

interface AsyncCourseApi {
  read(
    id: string,
    signal: AbortSignal
  ): Promise<Course>;
}

export const ASYNC_COURSE_API =
  new InjectionToken<AsyncCourseApi>('Async Course API');

// Khi chạy app/test cần provide implementation cho token này.
@Component({
  standalone: true,
  template: `<p>{{ course()?.title ?? 'Chưa có' }}</p>`
})
export class AsyncCourseComponent {
  private readonly api = inject(ASYNC_COURSE_API);
  private readonly selectedId = signal<string | null>(null);

  readonly course = signal<Course | null>(null);
  readonly error = signal<string | null>(null);

  private generation = 0;

  private readonly requestEffect = effect((onCleanup) => {
    const id = this.selectedId();
    const run = ++this.generation;

    this.course.set(null);
    this.error.set(null);

    if (id === null) return;

    const controller = new AbortController();
    let active = true;

    onCleanup(() => {
      active = false;
      controller.abort();
    });

    void this.api.read(id, controller.signal)
      .then(result => {
        if (!active) return;
        if (this.generation !== run) return;
        if (this.selectedId() !== id) return;
        if (result.id !== id) return;

        this.course.set(result);
      })
      .catch(() => {
        if (!active) return;
        if (this.generation !== run) return;

        this.error.set('Không tải được khóa học.');
      });
  });

  select(id: string | null): void {
    this.selectedId.set(id);
  }
}
```

### 23.2. Đừng dựa vào `abort` như bảo đảm backend đã dừng

- API phải hỗ trợ `AbortSignal` thì `abort()` mới có tác dụng tới transport.
- Promise có thể vẫn resolve/reject sau signal hủy.
- `active=false` ngăn callback của một effect run đã cleanup ghi state.
- `generation` phân biệt các lần chạy dù ID trùng nhau (A1 và A3).
- Backend đã ghi dữ liệu trước abort vẫn có thể đã commit; cần idempotency/version guard ở server nếu nghiệp vụ đòi hỏi.

### 23.3. Test deferred Promise

```ts
interface Deferred<T> {
  readonly promise: Promise<T>;
  resolve(value: T): void;
  reject(reason: unknown): void;
}

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}
```

Một test Angular async cho A1 → B2 → A3:

1. Fake `read` trả `deferredA1.promise`, `deferredB2.promise`, `deferredA3.promise` theo thứ tự calls.
2. Select C101, `TestBed.tick()`; capture `AbortSignal` A1.
3. Select C202, tick; assert A1 aborted.
4. Select C101, tick; assert B2 aborted, A3 còn active.
5. Resolve A1 **sau khi** A3 đã bắt đầu; đợi microtasks thích hợp; assert `course()` chưa nhận dữ liệu A1.
6. Resolve A3; đợi microtasks; assert `course()` chứa C101 mới.
7. Destroy fixture; assert A3 aborted và callbacks muộn không ghi state.

Không dùng wall-clock `setTimeout` để suy ra Promise đã flush. `TestBed.tick()` đồng bộ effects/change detection nhưng không phải công cụ tự động điều khiển mọi native Promise; dùng `await`/fixture stability theo Angular testing environment.

### 23.4. Điểm có thể cải thiện ở mẫu giáo dục

Trong một ứng dụng lớn, nên đóng gói logic cancellation/result thành service/resource hoặc RxJS stream phù hợp thay vì lặp `generation` trong nhiều components. Nếu API hỗ trợ Observable cancellation tốt, `switchMap` đơn giản hơn. Nếu ứng dụng cần **server ordering** cho writes, client generation guard chỉ ngăn stale UI writes, không thay transaction/idempotency.

## 24. Những điều không thể kết luận chỉ từ output đúng

Một component có thể hiển thị đúng C202 nhưng vẫn giữ subscriptions C101. Một HTTP facade có thể trả dữ liệu đúng từ `shareReplay` nhưng đang giữ cache quá lâu. Một NgRx selector có thể memoize tốt nhưng được subscribe nhiều lần qua các getters.

Vì vậy, phân biệt:

| Assertion | Chứng minh điều gì? | Không tự chứng minh |
| --- | --- | --- |
| `expect(component.course()).toEqual(C202)` | Dữ liệu hiện hành đúng tại thời điểm assert | C101 subscription đã hủy |
| `expect(api.closed).toContain('C101')` | Fake ghi nhận một teardown cho C101 | Không còn callback khác ghi state |
| `expect(opened).toEqual(['C101','C202'])` | Hai nguồn đã mở theo thứ tự | C101 đã đóng đúng hạn |
| `expect(reqA.cancelled).toBeTrue()` | HTTP client request A được cancel | Backend rollback |
| `expect(results).toEqual([B])` | Observer chỉ nhận result B | Không có request khác đang chạy |
| `expect(fixture.destroy()).toBe...` | Không nên assert return value void | Subscription thật sự đã dọn |
| `expect(spy).toHaveBeenCalledTimes(1)` | Method spy được gọi một lần | Một Observable không bị subscribe nhiều lần |
| `expect(api.closed.length).toBe(api.opened.length)` | Các subscriptions của fake trong scope đã đóng | Không có cache/global owner khác còn sống |

### 24.1. Đừng kiểm tra lifetime của root service bằng component destroy

Nếu `CourseApi`/facade là `providedIn:'root'` và giữ một source shared toàn application, việc component con bị destroy không bắt buộc upstream bị đóng trong mọi thiết kế; còn tùy `shareReplay/refCount`, số subscribers và scope.

Cần test **đúng owner** của subscription đang xem xét. Nếu cần per-page lifecycle, provide facade ở component/route scope hoặc dùng explicit start/stop policy.

## 25. Quy trình chẩn đoán lỗi thực tế

Khi thấy network duplicate hoặc callback chạy sau destroy:

1. **Xác định nơi tạo subscription.** Tìm các đường read template/getter/helper/computed/effect và `.subscribe(` liên quan.
2. **Đếm thực tế.** Dùng fake source có `opened/closed` hoặc `defer/finalize`, không chỉ đếm số Observable factories.
3. **Ghi các triggers.** Mở màn hình, gọi `fixture.detectChanges()`, đổi ID, đổi layout, logout, rời route.
4. **Phân biệt producer.** HTTP cold cần kiểm tra số requests; Subject/Socket cần kiểm tra số active observers.
5. **Xác định owner.** Component, directive, route injector, root service hay một Event handler session?
6. **Chọn sửa.** Observable field + AsyncPipe, toSignal một lần, switchMap inner, effect onCleanup hoặc subscription owner cụ thể.
7. **Viết test regressions.** Đổi ID hai lần, A → B → A, same ID, null, owner destroy và HTTP error rồi input mới.
8. **Kiểm tra dữ liệu sau cancellation.** Nguồn cũ không được ghi state của nguồn mới.
9. **Kiểm tra HTTP/network.** Nếu test endpoint/query, dùng `HttpTestingController` ở đúng tầng.
10. **Kiểm tra scope/cache.** `shareReplay` có refCount/invalidation, không leak dữ liệu hoặc giữ nguồn lâu hơn yêu cầu.

### 25.1. Ma trận triệu chứng và hướng sửa

| Triệu chứng | Vị trí cần xem | Thử nhanh | Sửa thường gặp |
| --- | --- | --- | --- |
| GET lặp sau mỗi CD | Getter/helper trả Observable hoặc subscribe | Gọi `fixture.detectChanges()` lần 2 | Field ổn định + AsyncPipe/toSignal |
| Mỗi card mở một GET | Helper bên trong `@for` | Đếm requests theo card ID | Prefetch/store view model |
| Giá cũ ghi sau khi đổi ID | Effect subscribe không cleanup | Emit nguồn A sau chọn B | `onCleanup` hoặc `switchMap` + guard |
| Listeners sống sau destroy | Manual subscription không teardown | `fixture.destroy()` rồi đọc `closed` | `takeUntilDestroyed`/`onCleanup` theo owner |
| Chỉ đóng khi destroy, không khi ID đổi | `takeUntilDestroyed` trong rerun effect | Thay ID hai lần trước destroy | Per-run `onCleanup` |
| Hai AsyncPipe tạo hai GET | Template unwrap một Observable ở nhiều vị trí | HttpTestingController đếm | Unwrap một lần hoặc share hợp lý |
| Getter với `shareReplay` vẫn duplicate | Mỗi read dựng pipeline mới | So Observable references và GET | Shared instance ở field |
| HTTP 503 làm search chết | `catchError` đặt outer | A lỗi, B mới không tạo request | Inner `catchError` |
| Query same value không retry | `distinctUntilChanged` chặn trigger | Bấm Retry cùng query | Tách retry event |
| A1 ghi đè A3 (cùng ID) | Chỉ guard theo ID | Deferred Promise A→B→A | Generation token/active guard |
| Không thấy cleanup component | Service thuộc root scope | Xác minh DI provider | Scope đúng hoặc stop method |
| UI chậm dù request không lặp | Helper filter/sort mỗi CD | Profiler/call-count | `computed`/NgRx selector thuần |

### 25.2. Nhìn một dòng code không đủ

Đoạn:

```ts
this.api.watchCourse(id).subscribe(...);
```

không tự chứng minh bug. Nếu nó nằm trong một command handler chỉ chạy một lần với subscription được quản lý bằng `onCleanup`/`takeUntilDestroyed` và error policy đầy đủ, có thể hợp lệ. Ngược lại, cùng dòng trong getter có thể tạo tài nguyên không giới hạn theo số lần đọc.

**Review theo context, không đánh giá chỉ dựa vào từ khóa `subscribe`.**

## 26. Bài tập thực hành

Các tình huống A–N dưới đây dùng dữ liệu giả định `C101/C202/C303` ở mục 5. **Mỗi ca độc lập**; tạo mới fake `RecordingCourseApi`, fixture, Store/Facade và bộ đếm. Không cộng subscriptions/requests giữa các ca. Đề bài tập trung vào **chính sách ownership và cleanup**, không yêu cầu gọi backend thật.

### 26.1. Ca A — getter bị đọc ba lần

Một component dùng:

```ts
get title() {
  api.watchCourse(selectedId()).subscribe(...);
  return cachedTitle;
}
```

Template đọc getter ba lần khi selectedId luôn C101 và source là hot fake chưa complete.

**Yêu cầu:** dự đoán `opened/closed` trước destroy và sau destroy, giải thích tại sao không có owner cho subscriptions. Đề xuất sửa bằng một field Observable ổn định và `AsyncPipe`.

### 26.2. Ca B — helper trong `@for`

Template có 12 cards, gọi `titleFor(id)` một lần mỗi card trên mỗi lượt CD. Giả định có **4 lượt check** và helper subscribe ở mỗi lần gọi.

**Yêu cầu:** tính số lần subscribe theo giả định, đề xuất cách đưa title vào card VM **trước** khi render. Không coi số lượt CD cố định là contract của Angular.

### 26.3. Ca C — `AsyncPipe` dùng hai lần

Một component có cùng cold `course$` nhưng template dùng hai biểu thức `(course$ | async)` khác nhau.

**Yêu cầu:** giải thích vì sao có thể có hai subscriptions và cách unwrap một lần. Nếu muốn hai consumers độc lập, đề xuất shared instance có đúng lifetime.

### 26.4. Ca D — `toSignal` trong getter

```ts
get currentCourse() {
  return toSignal(api.watchCourse(selectedId()));
}
```

**Yêu cầu:** chỉ ra hai vấn đề: mỗi lần getter tạo bridge/resource mới và injection context/reactive-context restrictions. Viết cách thay bằng field `toSignal` tạo một lần.

### 26.5. Ca E — effect không cleanup

```ts
effect(() => {
  api.watchCourse(selectedId()).subscribe(...);
});
```

Chọn C101, tick; chọn C202, tick; chọn C303, tick. Nguồn hot chưa complete.

**Yêu cầu:** giải thích active subscriptions trước destroy, viết `onCleanup` và test đóng nguồn cũ khi rerun.

### 26.6. Ca F — `takeUntilDestroyed` đặt trong effect rerun

```ts
effect(() => {
  api.watchCourse(selectedId())
    .pipe(takeUntilDestroyed(destroyRef))
    .subscribe();
});
```

**Yêu cầu:** cho biết subscriptions C101/C202 được đóng khi ID đổi hay khi owner destroy, và tại sao đây chưa phải policy latest-only.

### 26.7. Ca G — effect có cleanup đúng

Chạy `CourseWatchEffectComponent`:

1. Chọn C101, tick.
2. Emit C101.
3. Chọn C202, tick.
4. Emit C101 một lần nữa.
5. Emit C202.
6. Destroy fixture.

**Yêu cầu:** assert arrays `opened/closed` và state sau từng bước.

### 26.8. Ca H — A → B → A

Chọn C101, tick; C202, tick; C101, tick. Sau mỗi lần change, nguồn hot không tự complete.

**Yêu cầu:** assert `opened=['C101','C202','C101']`, `closed=['C101','C202']` trước destroy và array `closed` cuối sau destroy. Tại sao phải phân biệt C101 subscription thứ nhất và thứ hai?

### 26.9. Ca I — cùng ID không reconnect

Chọn C101, tick; chọn C101 lần nữa, tick.

**Yêu cầu:** giải thích Signal default equality, assert không có subscription thứ hai, chỉ một teardown sau destroy.

### 26.10. Ca J — HTTP latest-only

Facade nhận query `angular` rồi `rxjs` trước khi response đầu về.

**Yêu cầu:** dùng `provideHttpClient()/provideHttpClientTesting()`; assert request A canceled, request B được flush, output chỉ có B. Không khẳng định backend đã rollback.

### 26.11. Ca K — HTTP A lỗi nhưng B vẫn chạy

Query A trả HTTP 503; sau đó query B trả C202 thành công.

**Yêu cầu:** đặt `catchError` ở inner, assert B vẫn tạo GET. Giải thích vì sao outer `catchError(() => EMPTY)` có thể dừng input stream.

### 26.12. Ca L — `shareReplay` trong getter

Một getter trả:

```ts
return api.watchCourse('C101').pipe(
  shareReplay({bufferSize:1,refCount:true})
);
```

Đọc getter hai lần rồi subscribe cả hai Observables.

**Yêu cầu:** phân biệt “hai Observable instances” với “hai subscribers của cùng shared instance”, giải thích tại sao vẫn có hai upstream subscriptions trong giả định này.

### 26.13. Ca M — Promise A1/B2/A3

Fake SDK trả deferred Promises: A1 cho C101, B2 cho C202, A3 cho C101. A1 resolve **sau** khi A3 đã bắt đầu.

**Yêu cầu:** dùng active/generation guard và AbortSignal, assert result A1 không được ghi thành result hiện hành của A3. Nếu API bỏ qua AbortSignal, điều gì vẫn bảo vệ state?

### 26.14. Ca N — root owner vs component owner

Một root-provided facade có shared subscription; component con dùng facade rồi bị destroy.

**Yêu cầu:** không mặc định upstream root subscription phải đóng. Đề xuất owner scope hoặc stop/refCount policy phù hợp. Nêu test nào chứng minh component không còn subscription riêng.

### 26.15. Yêu cầu code và kiểm chứng

1. Viết `CourseApi` và `COURSE_API` với `watchCourse`/`searchCourses`.
2. Tạo `RecordingCourseApi` với `opened/closed` và `emit(...)`.
3. Viết một negative test chứng minh getter mở subscription lặp.
4. Refactor component dùng `AsyncPipe` hoặc `toSignal` một lần.
5. Viết `CourseWatchEffectComponent` có `onCleanup`.
6. Test C101 → C202 → C101, same ID, null và owner destroy.
7. Test output **và** teardown; không chỉ test title cuối.
8. Viết một HTTP facade với `switchMap`, catch error trong inner.
9. Test HTTP cancellation và 503→query mới.
10. Giải thích vì sao `takeUntilDestroyed` không dọn subscription per-rerun.
11. Cho biết nơi `shareReplay` phải được khởi tạo để thật sự share upstream.
12. Với Promise, thiết kế phiên bản request guard.
13. Nêu policy/cache scope nếu có root facade phục vụ nhiều components.
14. Không dùng `setTimeout` thật để chờ Angular effect trong unit test; đồng bộ bằng TestBed theo version.
15. Không coi việc viết Markdown là đã chạy build hoặc test source code trong repository.

## 27. Tự đối chiếu bài tập

| Ca | Kết quả chính |
| --- | --- |
| A | Ba lượt getter read có thể mở 3 subscriptions C101; không có cleanup tự động của manual subscriptions |
| B | 12 × 4 = **48** lần subscribe theo giả định; không là contract CD của Angular |
| C | Hai AsyncPipe instances có thể tạo hai subscriptions với cold source; unwrap một lần |
| D | `toSignal` không được tạo trong getter; dùng field trong injection context |
| E | C101/C202/C303 cùng còn mở nếu effect không cleanup; thêm `onCleanup` |
| F | `takeUntilDestroyed` per-run chỉ đóng ở owner destroy, không hủy C101 khi chọn C202 |
| G | Sau C101→C202: opened=[C101,C202], closed=[C101]; destroy đóng C202 |
| H | opened=[C101,C202,C101], closed trước destroy=[C101,C202], sau destroy có C101 thứ hai |
| I | Set cùng primitive ID không rerun với default equality; một open/close |
| J | HTTP A bị cancel khi B đến; output chỉ B |
| K | Inner error được catch thành error result; B tiếp tục chạy |
| L | Share pipeline mới mỗi getter read không share cache chung |
| M | Active/generation guard chặn A1 dù current ID trở lại C101 |
| N | Root owner có thể sống sau child destroy; test phải đúng DI/scope |

**Mỗi ca độc lập:** không tính tổng 3 subscriptions của ca A với 48 subscriptions của ca B, cũng không cộng HTTP requests ca J/K. Con số trong bảng là kỳ vọng theo điều kiện giả định của từng ca.

## 28. Checklist review trước khi merge

- [ ] Không có `subscribe()` hoặc `Promise.then` gây side effect bên trong getter/template helper.
- [ ] Không có `store.dispatch(...)`, `signal.set(...)` hay API call trong pure read selector/projector.
- [ ] Không tạo `toSignal` trong `computed`, getter hoặc render path.
- [ ] Một `Observable` dùng để render được tạo ở lifecycle ổn định.
- [ ] Nếu cùng cold source xuất hiện qua nhiều `AsyncPipe`, đã kiểm tra duplicate subscriptions.
- [ ] Dùng `@if (vm$ | async; as vm)` hoặc shared stream khi phù hợp, không tự lạm dụng `shareReplay`.
- [ ] Nếu shareReplay, pipeline được tạo một lần, có buffer/refCount/scope/invalidation policy.
- [ ] Nếu source phụ thuộc Signal ID, `effect(onCleanup)` dọn lần cũ trước rerun.
- [ ] Không nhầm `takeUntilDestroyed` (destroy owner) với per-ID cleanup.
- [ ] Nếu outer là Observable input, có flattening operator đúng concurrency policy.
- [ ] Với HTTP search latest-only, dùng `switchMap` và bắt lỗi trong inner.
- [ ] HTTP error không làm outer input stream chết ngoài ý muốn.
- [ ] Lệnh retry cùng query không bị `distinctUntilChanged` vô tình bỏ.
- [ ] Với writes, đã phân biệt client unsubscribe với server commit/rollback.
- [ ] Với Promise/SDK không cancel được, có active/request generation guard.
- [ ] Có test A→B→A nếu ID có thể quay lại trong khi request cũ còn tồn tại.
- [ ] Test được số lần **subscribe thật** (không chỉ số lần gọi factory).
- [ ] Test được **teardown** khi dependency đổi và owner destroy.
- [ ] Test source cũ emit sau khi đã chọn ID mới mà state không stale.
- [ ] Test cùng primitive ID không reconnect khi không có intent refresh.
- [ ] Test null/no-selection branch không mở source `'null'`.
- [ ] Fake source giữ stream mở khi test cleanup, không chỉ dùng `of(...)` tự complete.
- [ ] Negative demonstration test tự giải phóng fake observers sau assertion.
- [ ] Owner DI scope đúng root/route/component; không kỳ vọng root chết theo child.
- [ ] Không khẳng định mỗi Angular CD đều chạy đúng số lần tuyệt đối trên mọi version.
- [ ] Không dựa vào wall-clock sleep để đồng bộ effects hoặc HTTP.
- [ ] Có HttpTestingController test riêng nếu cần xác nhận client cancellation/endpoint.
- [ ] Không coi `finalize` là success callback.
- [ ] Không chỉ kiểm title hiển thị đúng rồi tuyên bố không có leak.
- [ ] Không log dữ liệu cá nhân/credentials khi instrument subscriptions.
- [ ] Không giả định AsyncPipe hoặc toSignal tự giải quyết backend idempotency.
- [ ] Code mới không clone/recreate Observables trong getters hoặc template functions.
- [ ] NgRx selectors thuần; NgRx Effects thiết lập một lần và xử lý inner subscriptions đúng.
- [ ] Test phù hợp Angular/RxJS/NgRx package versions đã pin.

## 29. Tài liệu tham khảo và phạm vi

Tài liệu API chính thức hữu ích để kiểm tra phiên bản và lifecycle:

- [Angular — Signals / effect cleanup](https://angular.dev/guide/signals#effect-cleanup-functions)
- [Angular — effect API](https://angular.dev/api/core/effect)
- [Angular — AsyncPipe](https://angular.dev/api/common/AsyncPipe)
- [Angular — RxJS Interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — toSignal](https://angular.dev/api/core/rxjs-interop/toSignal)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [Angular — Testing](https://angular.dev/guide/testing)
- [Angular — HttpClient Testing](https://angular.dev/guide/http/testing)
- [RxJS — Subscription](https://rxjs.dev/guide/subscription)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [NgRx — Store Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — Effects](https://ngrx.io/guide/effects)

Bài dùng cách viết hiện hành với Angular standalone components, control flow `@if`/`@for`, Signals, RxJS và NgRx. Chi tiết API, version hỗ trợ `TestBed.tick`/`provideHttpClientTesting`/`selectSignal`, kiểu `shareReplay` và compiler checks có thể thay đổi theo package versions; phải đối chiếu **Angular/RxJS/NgRx đã pin** khi chuyển các snippets vào source thật. Một số đoạn là **anti-pattern có chủ ý** và không được copy vào production.

Các dữ liệu khóa học C101/C202/C303, URL `/api/courses` và các feeds là ví dụ giả. Khi ghép nhiều snippets thành file TypeScript/spec hoàn chỉnh, thêm imports/providers, chọn test runner tương ứng và thiết lập initial state chính xác. Bài này mới hoàn thành **soạn Markdown tại STEP 4**; chưa chạy build/tests hay vòng QA nội dung chuyên sâu của STEP 6.

## Ghi nhớ

- **Getter/template helper là đường đọc**, không phải chủ sở hữu subscription; tạo side effect trong đó có thể mở nguồn nhiều lần mỗi khi Angular check view.
- **`computed` dùng để dẫn xuất thuần**, không để subscribe hay tạo `toSignal` mới; các phép lọc đắt dùng computed/NgRx selector để memoize.
- **Angular `effect` tự có lifecycle nhưng không tự dọn manual `subscribe`**. Nếu mở resource trong mỗi lần effect chạy, phải dùng `onCleanup` per-run.
- **`takeUntilDestroyed` chỉ kết thúc theo owner**, không tự hủy subscriptions cũ khi Signal ID đổi; `switchMap` hoặc `onCleanup` xử lý thay nguồn.
- **`AsyncPipe`/`toSignal` hữu ích khi tạo ở một chỗ ổn định**, không ngăn duplicate subscriptions nếu vẫn dựng lại cold stream mỗi lần render.
- **`shareReplay` chỉ chia sẻ các subscribers của cùng Observable instance**, và cần cache scope/invalidation chính xác.
- **Test cả output lẫn subscriptions**: dữ liệu hiện đúng không chứng minh source cũ đã được hủy.
- **HTTP cancel không phải server rollback**; Promise/SDK có thể hoàn thành sau abort, nên cần active/generation guard cho A→B→A.
- **Bắt lỗi ở inner** nếu outer input stream phải tiếp tục nhận query/lệnh mới.
- **Thiết kế subscription theo owner và nghiệp vụ**: render, state, async requests, command stream và teardown có trách nhiệm khác nhau.
