# Quản lý side effect tại ranh giới rõ thay vì trong template

Một component Angular có thể hiển thị dữ liệu đúng nhưng vẫn gửi HTTP lặp lại, ghi log liên tục, tự lưu biểu mẫu nhiều lần hoặc làm tăng số subscription chỉ vì giao diện được kiểm tra lại. Nguyên nhân thường không phải do RxJS “chạy sai”, mà vì **công việc có tác dụng phụ (*side effect*) đã bị đặt vào nơi vốn được đánh giá để dựng giao diện**: biểu thức template, getter, hoặc phép tính trạng thái tưởng như thuần.

Bài thuộc chương **RxJS trong Angular** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun tập trung tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ và bất đồng bộ; kiểm soát đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Bài này hướng dẫn **đặt side effect ở ranh giới có chủ đích**: event handler và command, service/facade, Observable do RxJS quản lý, Angular `effect` khi đồng bộ với hệ thống ngoài, hoặc NgRx Effects khi dùng Store.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phép tính **thuần** với side effect, kể cả side effect khởi động ngầm khi subscribe vào HTTP Observable cold.
2. Nhận ra các biểu thức template, getter và `computed` có thể được đánh giá lại, nên không phải nơi thích hợp để gọi HTTP, tạo subscription hoặc thay đổi dữ liệu.
3. Tách **ý định của người dùng** (input, click) khỏi **thực thi I/O** và **trạng thái hiển thị** bằng một ranh giới service/facade rõ ràng.
4. Sử dụng `AsyncPipe`, `toSignal`, `takeUntilDestroyed`, `switchMap`, `exhaustMap` và `catchError` để quản lý đúng subscription, hủy và lỗi.
5. Giải thích khi nào Angular `computed`, Angular `effect`, RxJS `tap` và NgRx Effects là lựa chọn phù hợp — và khi nào không nên dùng chúng.
6. Kiểm thử rằng việc render hoặc đọc Signal lặp lại **không tạo thêm request**, một sự kiện mới hủy công việc cũ và một lệnh ghi không bị thực thi hai lần vì nhiều subscriber.

## 2. Side effect là gì?

Một hàm **thuần** chỉ phụ thuộc vào đầu vào và trả về kết quả, không thay đổi thế giới bên ngoài. Gọi lại với cùng đầu vào không làm phát sinh tác dụng ngoài ý muốn:

```ts
interface Course {
  id: string;
  title: string;
}

function filterCourses(courses: Course[], query: string): Course[] {
  const normalized = query.trim().toLowerCase();
  return courses.filter(course =>
    course.title.toLowerCase().includes(normalized)
  );
}
```

Ngược lại, side effect có thể là:

- Gửi HTTP, ghi vào IndexedDB/localStorage hoặc gọi một SDK bên ngoài.
- Gửi event analytics, log nghiệp vụ, thực hiện thanh toán hoặc phát một lệnh thay đổi dữ liệu.
- Thêm event listener, mở WebSocket, khởi động timer hoặc tạo subscription mới.
- Thay đổi trạng thái ngoài phạm vi của một phép tính thuần, như sửa một biến dùng chung hay thay đổi tiêu đề trang.

Không phải mọi side effect đều xấu. Ứng dụng cần chúng để giao tiếp với thế giới bên ngoài. **Vấn đề là chúng xảy ra lúc nào, do ai sở hữu, có chạy lại không và được dọn ra sao.**

### Một request và một Observable là hai khái niệm khác nhau

```ts
import { HttpClient } from '@angular/common/http';

// Trong service/component có http: HttpClient:
const courses$ = http.get<Course[]>('/api/courses');
// Chỉ tạo mô tả Observable, chưa gửi request.

const subscription = courses$.subscribe({
  next: courses => console.log(courses)
});
// Subscribe mới khởi động HTTP.

subscription.unsubscribe();
// Hủy subscription; nếu HTTP còn chạy, Angular yêu cầu abort request.
```

`HttpClient.get` trả về Observable cold: mỗi subscription thông thường bắt đầu **một HTTP riêng**. Vì vậy, một biểu thức tạo Observable có thể chưa gọi HTTP ngay, nhưng vẫn là điểm nguy hiểm nếu nó được đánh giá lại và bị `AsyncPipe` subscribe lặp.

## 3. Vì sao template không phải ranh giới chạy công việc?

Angular đánh giá biểu thức binding để xác định cần hiển thị gì. Quá trình này có thể diễn ra nhiều lần theo vòng đời component, tương tác, thay đổi Signal, cơ chế change detection và các sự kiện khác. **Không nên giả định biểu thức nội suy, getter hoặc hàm được gọi từ template chỉ được thực thi một lần.**

### 3.1. Anti-pattern: gọi hàm tạo HTTP Observable trong binding

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

@Component({
  selector: 'app-courses-wrong',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <p>Số khóa học: {{ (loadCourses() | async)?.length }}</p>
  `
})
export class CoursesWrongComponent {
  private readonly http = inject(HttpClient);

  loadCourses(): Observable<Course[]> {
    return this.http.get<Course[]>('/api/courses');
  }
}
```

Mỗi lần Angular đánh giá `loadCourses()`, hàm tạo **một Observable khác**. `AsyncPipe` theo dõi tham chiếu Observable; khi thấy nguồn thay đổi, nó có thể unsubscribe nguồn cũ rồi subscribe nguồn mới. Vì HTTP cold bắt đầu khi subscribe, cách viết này có thể tạo request lặp, thậm chí hủy request cũ trước khi kết quả được hiển thị.

**Không sửa bằng cách “tăng thời gian debounce” hoặc “gọi `detectChanges` ít hơn”**. Vấn đề thiết kế là *danh tính nguồn không ổn định* và công việc I/O bị gắn với đánh giá template.

### 3.2. Anti-pattern: gây tác dụng phụ trong getter hoặc interpolation

```ts
// KHÔNG NÊN:
get viewCount(): number {
  analytics.track('courses_viewed'); // Có thể gửi nhiều event.
  return this.courses.length;
}

// Template không nên gọi hàm ghi dữ liệu:
// {{ saveDraft() }}
```

Getter/biểu thức hiển thị không mang ý nghĩa “người dùng đã xem đúng một lần” hay “người dùng đã yêu cầu lưu”. Nếu cần đo một event tương tác, hãy gắn nó vào **sự kiện tương ứng có ý nghĩa nghiệp vụ** hoặc một ranh giới lifecycle được định nghĩa rõ.

### 3.3. Cách dùng template đúng

**Binding để đọc dữ liệu** là hợp lý:

```html
<p>{{ state().status }}</p>
<p>Có {{ state().courses.length }} khóa học.</p>
<button type="button" (click)="reload()">Làm mới</button>
```

Trong đó `state()` là một Signal đã được tạo một lần và `reload()` là **event handler**. Đây là khác biệt quan trọng:

- Biểu thức `{{ state().courses.length }}` chỉ đọc và tính dữ liệu hiển thị.
- `(click)="reload()"` chỉ được thực thi khi event click thực sự được phát. Nó được phép chuyển **ý định** sang một command có side effect ở service/facade.
- Handler không nên để template tự quyết định chi tiết HTTP, retry, chuyển lỗi hoặc hủy request. Các quyết định đó thuộc một ranh giới có chủ sở hữu rõ ràng.

**Không có quy tắc tuyệt đối “template không được có event handler”.** Quy tắc là *không đặt side effect vào nơi được đánh giá để render*, còn event binding là cửa vào hợp lệ của hành động người dùng.

## 4. Kiến trúc luồng một chiều: trạng thái vào template, ý định ra command

Một cấu trúc dễ theo dõi trong Angular:

```text
                 [Angular template]
                 đọc state() / AsyncPipe
                          ^
                          | ViewState (pure data)
                    [toSignal / state$]
                          ^
                          | map / catchError / startWith
                     [Facade / Store]
                          ^
                          | kết quả HTTP / Promise / timer
                 [HttpClient / SDK]

Người dùng -> (input)/(click) -> event handler -> facade.search()/save()
                                            -> stream điều khiển (Subject/Signal/action)
                                            -> switchMap / exhaustMap / concatMap
                                            -> nguồn I/O
```

Ranh giới đề xuất theo chức năng:

| Nơi đặt mã | Việc nên làm | Việc không nên làm |
| --- | --- | --- |
| Template | Hiển thị `state()`, `computed()`, binding và event handler | Khởi tạo HTTP, subscribe, ghi storage trong interpolation/getter |
| Hàm thuần / `computed` | Dẫn xuất giá trị hiển thị, sắp xếp/lọc dữ liệu từ state | Gọi HTTP, dispatch action, ghi Signal khác hay lưu dữ liệu |
| Component handler | Kiểm tra event và chuyển ý định sang command | Chứa nhiều nhánh HTTP/retry/subscription không quản lý |
| Service/facade | Cung cấp Observable/Signal state, định nghĩa command, sở hữu pipeline I/O | Để nhiều component vô tình tạo các nguồn riêng nếu muốn dùng chung |
| RxJS pipeline | Điều khiển thời gian, concurrency, hủy, lỗi, chuyển response thành state | Tạo nested subscribe hoặc đặt side effect nghiệp vụ phụ thuộc vào số người nghe |
| NgRx Effects | Chạy tác vụ ngoài Store theo action, phát action kết quả | Thực hiện I/O trong reducer hoặc selector |

**Chủ sở hữu side effect** phải rõ: ai khởi động, ai có thể thay đổi/hủy, khi nào hoàn tất, và sự kiện nào đại diện cho lỗi. Một command có thể là một phương thức trên facade, một action NgRx, hay một phương thức service có hợp đồng rõ; không bắt buộc mọi ứng dụng đều phải dùng NgRx.

## 5. Ví dụ Angular hoàn chỉnh: tìm kiếm với facade và Signal

Yêu cầu:

1. Template **không gọi API** và không tạo subscription.
2. Khi người dùng nhập từ khóa, component chuyển chuỗi sang facade; từ khóa dưới hai ký tự chuyển về `idle`.
3. Query đủ dài phát `loading`, đợi 250 ms rồi gửi HTTP.
4. Query mới phải hủy timer/HTTP cũ ngay, kể cả query mới rỗng.
5. HTTP thành công rỗng phát `empty`; thành công có dữ liệu phát `success`; lỗi phát `error` nhưng lần nhập tiếp theo vẫn hoạt động.
6. Nhiều lần đọc `state()` trong template không tạo thêm request.

Giả định Angular đã cấu hình `provideHttpClient()` và API `GET /api/courses?q=...` trả về mảng `Course[]`.

### 5.1. Facade: command và pipeline xử lý I/O

Tệp `courses-search.facade.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Subject, catchError, distinctUntilChanged, map,
  of, shareReplay, startWith, switchMap, timer
} from 'rxjs';

export interface Course {
  id: string;
  title: string;
}

export type SearchState =
  | { status: 'idle'; query: string; courses: Course[] }
  | { status: 'loading'; query: string; courses: Course[] }
  | { status: 'empty'; query: string; courses: Course[] }
  | { status: 'success'; query: string; courses: Course[] }
  | {
      status: 'error';
      query: string;
      courses: Course[];
      message: string;
    };

export const idleSearchState: SearchState = {
  status: 'idle',
  query: '',
  courses: []
};

@Injectable()
export class CoursesSearchFacade {
  private readonly http = inject(HttpClient);
  private readonly queries$ = new Subject<string>();

  // Chỉ tạo một Observable state$ cho một instance facade.
  readonly state$ = this.queries$.pipe(
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({
          status: 'idle',
          query,
          courses: []
        });
      }

      return timer(250).pipe(
        switchMap(() =>
          this.http.get<Course[]>('/api/courses', {
            params: { q: query }
          })
        ),
        map((courses): SearchState =>
          courses.length === 0
            ? { status: 'empty', query, courses: [] }
            : { status: 'success', query, courses }
        ),
        catchError(() => of<SearchState>({
          status: 'error',
          query,
          courses: [],
          message: 'Không thể tải danh sách khóa học.'
        })),
        startWith({
          status: 'loading',
          query,
          courses: []
        } as SearchState)
      );
    }),
    // Nếu có nhiều consumer của state$ trong cùng facade,
    // vẫn chỉ một pipeline subscribe vào nguồn query và HTTP.
    shareReplay({ bufferSize: 1, refCount: true })
  );

  search(rawQuery: string): void {
    this.queries$.next(rawQuery);
  }
}
```

Điểm đáng chú ý: `search(...)` **chỉ phát ý định**. Nó không gọi HTTP trực tiếp; pipeline đã định nghĩa khi nào yêu cầu bắt đầu, khi nào hủy, khi nào phát state. Facade `@Injectable()` sẽ được cung cấp ở **phạm vi component** dưới đây, nên hai trang tìm kiếm độc lập không làm chung query của nhau. Nếu muốn state chia sẻ toàn feature, đặt phạm vi provider và cache theo thiết kế phù hợp.

### 5.2. Component: tiếp nhận event và cung cấp state cho template

Tệp `course-search.component.ts`:

```ts
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  CoursesSearchFacade,
  idleSearchState
} from './courses-search.facade';

@Component({
  selector: 'app-course-search',
  standalone: true,
  providers: [CoursesSearchFacade],
  template: `
    <label>
      Tìm khóa học
      <input type="search" (input)="onInput($event)" />
    </label>

    @if (state(); as current) {
      @switch (current.status) {
        @case ('idle') {
          <p>Nhập ít nhất hai ký tự.</p>
        }
        @case ('loading') {
          <p>Đang tìm "{{ current.query }}"...</p>
        }
        @case ('empty') {
          <p>Không có kết quả cho "{{ current.query }}".</p>
        }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
        }
        @case ('success') {
          <p>Tìm thấy {{ resultCount() }} khóa học.</p>
        }
      }

      @for (course of current.courses; track course.id) {
        <p>{{ course.title }}</p>
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly facade = inject(CoursesSearchFacade);

  // toSignal subscribe một lần trong injection context của component.
  readonly state = toSignal(this.facade.state$, {
    initialValue: idleSearchState
  });

  // computed chỉ dẫn xuất state; không đọc HTTP hay tự ghi state.
  readonly resultCount = computed(() => this.state().courses.length);

  onInput(event: Event): void {
    if (event.target instanceof HTMLInputElement) {
      this.facade.search(event.target.value);
    }
  }
}
```

Template có thể đọc `state()`, `current.courses` và `resultCount()` nhiều lần mà không tạo Observable hoặc subscription mới. Event handler chỉ được gọi bởi event input. Dữ liệu I/O và việc hủy request nằm trong facade, không nằm trong biểu thức render.

### 5.3. Đọc timeline của một lần nhập

| Sự kiện | Hành vi tại ranh giới |
| --- | --- |
| Nhập `"angular"` | Handler gọi `facade.search`; `switchMap` phát `loading` rồi khởi tạo timer 250 ms |
| Hết 250 ms, query chưa đổi | HTTP A được subscribe; request thực sự bắt đầu |
| Nhập `"rxjs"` khi HTTP A còn chạy | `switchMap` ngoài unsubscribe nhánh A và khởi động timer cho query mới; Angular yêu cầu abort A |
| HTTP B trả `[]` | Facade phát state `empty` (không phải lỗi) |
| HTTP B lỗi | Facade phát state `error`; nguồn sự kiện `queries$` vẫn sống để nhận lần tìm kiếm sau |
| Nhập `"x"` | Nhánh cũ bị hủy nếu còn chạy; phát `idle` mà không gửi HTTP |
| Component bị hủy | `toSignal` dọn subscription, kéo theo `shareReplay(refCount:true)` và HTTP còn chạy nếu không có consumer khác |

Đặt điều kiện `query.length < 2` **bên trong** `switchMap`, không đặt `filter(query.length >= 2)` trước đó. Nếu lọc bỏ query ngắn ở ngoài, nó không đến `switchMap` để hủy request cũ. Đây là ví dụ điển hình: **một sự kiện không cần gọi HTTP mới vẫn có thể cần điều khiển vòng đời HTTP cũ**.

## 6. Đọc dữ liệu trong template: `AsyncPipe` và `toSignal`

Nếu chưa cần Signal, có thể dùng `AsyncPipe` để subscribe một Observable có **danh tính ổn định**:

```html
@if (state$ | async; as current) {
  <p>Trạng thái: {{ current.status }}</p>
}
```

`AsyncPipe` unsubscribe khi view bị hủy hoặc binding chuyển sang một Observable khác. Nhưng **mỗi lần xuất hiện `| async` là một pipe instance/subscription**; nếu HTTP Observable cold được dùng ở hai vị trí, có thể tạo hai request. Có thể bind một lần vào biến template hoặc chia sẻ nguồn thích hợp.

`toSignal` cũng tạo subscription khi được gọi. Vì vậy hãy lưu kết quả:

```ts
// Nên làm ở field khởi tạo trong injection context:
readonly state = toSignal(this.facade.state$, {
  initialValue: idleSearchState
});

// Không nên gọi toSignal(...) lặp lại khi render hoặc trong computed.
```

Đọc một Signal nhiều lần **không tương đương** tạo nhiều subscription. Nếu Observable dùng để tạo Signal phát bất đồng bộ, `initialValue` giúp template có state rõ ràng từ đầu. Trường hợp nguồn phát đồng bộ chắc chắn khi subscribe có thể cân nhắc `requireSync`, nhưng không bật tùy tiện trên HTTP vì HTTP không phát đồng bộ.

## 7. `computed` để dẫn xuất, Angular `effect` để đồng bộ hệ thống ngoài

`computed` là phép tính dẫn xuất từ Signal. Nó được memoize theo phụ thuộc phản ứng và **phải xem như một phép tính thuần**:

```ts
import { computed, signal } from '@angular/core';

const courses = signal<Course[]>([]);
const keyword = signal('');

const visibleCourses = computed(() => {
  const q = keyword().trim().toLowerCase();
  return courses().filter(c => c.title.toLowerCase().includes(q));
});
```

Không gọi `http.get(...).subscribe()`, gửi analytics, sửa Signal khác hoặc ghi storage trong `computed`. Khi dependency đổi, phép tính có thể được tính lại; một `computed` cũng có thể không được đánh giá nếu không có người đọc. Nó không phải cơ chế chạy một command chắc chắn.

### Angular `effect` có tên “effect” nhưng không phải công cụ thay thế mọi pipeline HTTP

Angular `effect` được thiết kế để **đồng bộ trạng thái Signal với một hệ thống mang tính imperative**. Ví dụ, đồng bộ tiêu đề tài liệu qua service `Title`:

```ts
import { Component, effect, inject, signal } from '@angular/core';
import { Title } from '@angular/platform-browser';

@Component({
  selector: 'app-page-heading',
  standalone: true,
  template: `
    <h1>{{ heading() }}</h1>
    <button (click)="heading.set('Khóa học nâng cao')">
      Đổi tiêu đề
    </button>
  `
})
export class PageHeadingComponent {
  private readonly title = inject(Title);
  readonly heading = signal('Danh sách khóa học');

  private readonly syncTitle = effect(() => {
    // Đồng bộ giá trị Signal ra một dịch vụ imperative.
    this.title.setTitle(this.heading());
  });
}
```

`effect` chạy theo cơ chế lập lịch của Angular khi dependency thay đổi và được gắn với injection context. Nó có thể chạy lại nhiều lần trong vòng đời component. **Không dùng `effect` để gửi POST mỗi khi change detection chạy, không giả định effect chỉ chạy một lần, và không dùng effect để đẩy trạng thái từ Signal này sang Signal khác khi `computed` giải quyết được.**

Các ví dụ hợp lý khác: phối hợp với thư viện biểu đồ imperative, cập nhật một API bên ngoài cần được đồng bộ theo trạng thái, hoặc lưu một tùy chọn vào storage **có kiểm soát**. Nếu side effect tự đăng ký listener/timer, hãy dùng cơ chế cleanup của Angular effect hoặc quản lý nguồn bằng RxJS; đừng để subscription không có chủ sở hữu.

### Chú ý SSR và môi trường trình duyệt

Không truy cập trực tiếp `window`, `document` hoặc `localStorage` trong một getter/template dùng chung mà không xét môi trường chạy. Với SSR, những đối tượng trình duyệt có thể không tồn tại. Sử dụng các API Angular phù hợp (`DOCUMENT`, kiểm tra platform, render callbacks khi cần DOM) và xác định thời điểm khôi phục dữ liệu. Side effect thao tác DOM hoặc storage còn liên quan đến hydration, quyền riêng tư và khả năng chạy trên server.

## 8. `tap` là nơi quan sát luồng, không phải phép màu đảm bảo thực thi đúng một lần

Trong RxJS, `tap` cho phép chạy callback khi có `next`, `error` hoặc `complete` mà không biến đổi dữ liệu phát ra. Nó hữu ích để chẩn đoán, đo lường vòng đời hoặc phối hợp một side effect có chủ đích. Nhưng **`tap` vẫn nằm trong pipeline của subscription**; số lần callback chạy phụ thuộc vào số lần subscribe, retry, replay và vị trí của `tap`.

### 8.1. Đọc pipeline với `tap`

```ts
import { tap, map } from 'rxjs';

const titles$ = http.get<Course[]>('/api/courses').pipe(
  tap({
    next: courses => console.debug('HTTP trả', courses.length, 'khóa học'),
    error: error => console.error('HTTP lỗi', error),
    complete: () => console.debug('HTTP hoàn tất')
  }),
  map(courses => courses.map(course => course.title))
);
```

Không đặt `console.log` hoặc phát analytics trong getter template để tìm lỗi render. Gắn `tap` tại ranh giới nguồn và biết rõ có bao nhiêu người subscribe. Khi triển khai thực tế, không log dữ liệu nhạy cảm và có thể tắt logging ở môi trường production.

### 8.2. `tap` trước và sau `shareReplay` có số lần gọi khác nhau

```ts
import { shareReplay, tap } from 'rxjs';

const shared$ = http.get<Course[]>('/api/courses').pipe(
  tap(() => console.log('Một response của nguồn HTTP')),
  shareReplay({ bufferSize: 1, refCount: true }),
  tap(() => console.log('Một subscriber nhận giá trị'))
);

shared$.subscribe();
shared$.subscribe();
```

Nếu hai subscriber cùng lắng nghe trước response, `tap` **trước** `shareReplay` thường chạy một lần khi HTTP phát; `tap` **sau** `shareReplay` chạy hai lần vì có hai người nhận. Subscriber đến muộn nhận replay còn có thể làm `tap` sau chia sẻ chạy thêm, dù **không có request mới**.

Đây là lý do **không nên dùng một `tap` ở phía UI để ghi giao dịch, gửi email hoặc tính phí**. Các side effect nghiệp vụ phải được đặt ở lệnh có danh tính và chính sách thực thi rõ ràng, không dựa trên giả định chỉ có một người subscribe.

### 8.3. Tránh nested subscription làm mất quản lý vòng đời

```ts
// KHÔNG NÊN: mỗi kết quả A tự tạo subscription B nằm ngoài chuỗi gốc.
courseIds$.subscribe(id => {
  http.get<Course>('/api/courses/' + id).subscribe(course => {
    console.log(course);
  });
});
```

Unsubscribe subscription ngoài **không tự động hủy** những subscription HTTP đã tạo thủ công bên trong. Ngoài ra, lỗi và thứ tự xử lý của các request trở nên khó quan sát.

Thay bằng higher-order operator có hợp đồng rõ:

```ts
import { concatMap, map } from 'rxjs';

const courseTitles$ = courseIds$.pipe(
  concatMap(id =>
    http.get<Course>('/api/courses/' + encodeURIComponent(id))
  ),
  map(course => course.title)
);
```

`concatMap` chạy các HTTP con tuần tự, nên thích hợp khi từng ID cần được xử lý theo thứ tự. Nếu chỉ cần kết quả của ID mới nhất, dùng `switchMap`; nếu các ID độc lập có thể chạy song song, cân nhắc `mergeMap` với giới hạn concurrency.

## 9. Ranh giới của thao tác ghi: command, `exhaustMap` và kết quả nghiệp vụ

Việc **GET để hiển thị** khác với **POST để tạo dữ liệu**. Một GET có thể bị hủy để bỏ kết quả cũ; một POST có thể đã tác động lên server trước khi client unsubscribe. Do đó, không dùng `switchMap`/`shareReplay` một cách máy móc để “ngăn giao dịch trùng”.

Ví dụ người dùng bấm nút gửi đánh giá khóa học. Yêu cầu là **bỏ các lần bấm tiếp theo trong khi lần gửi đang chạy**, nhưng cho phép gửi lại sau khi lần trước hoàn tất. `exhaustMap` phù hợp với chính sách này:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Subject, catchError, exhaustMap, map, of,
  shareReplay, startWith
} from 'rxjs';

export interface Feedback {
  courseId: string;
  rating: number;
}

export type SubmissionState =
  | { status: 'saving' }
  | { status: 'success' }
  | { status: 'error'; message: string };

@Injectable()
export class FeedbackFacade {
  private readonly http = inject(HttpClient);
  private readonly submitRequests$ = new Subject<Feedback>();

  readonly result$ = this.submitRequests$.pipe(
    exhaustMap(payload =>
      this.http.post<void>('/api/feedback', payload).pipe(
        map((): SubmissionState => ({ status: 'success' })),
        catchError(() => of<SubmissionState>({
          status: 'error',
          message: 'Không gửi được đánh giá.'
        })),
        startWith({ status: 'saving' } as SubmissionState)
      )
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  submit(feedback: Feedback): void {
    this.submitRequests$.next(feedback);
  }
}
```

Một component sử dụng facade này có thể tạo `toSignal(this.facade.result$, { initialValue: ... })` **một lần**, sau đó gọi `facade.submit(...)` trong handler của nút Lưu. Cần có **ít nhất một subscription đang hoạt động** để Subject chuyển lệnh vào pipeline; trong mô hình trên, `toSignal` cung cấp subscription đó.

Nếu người dùng nhấn hai lần khi HTTP A vẫn chưa hoàn tất, `exhaustMap` bỏ lần thứ hai. Sau khi A complete (hoặc catch lỗi thành state rồi complete), lần nhấn mới được phép khởi động HTTP tiếp. Lựa chọn khác:

| Yêu cầu nghiệp vụ | Chiến lược | Điều cần chú ý |
| --- | --- | --- |
| Tìm kiếm chỉ cần query mới nhất | `switchMap` | Hủy request cũ phía client, bỏ kết quả cũ |
| Ngăn bấm gửi chồng nhau | `exhaustMap` | Bỏ các click xảy ra khi request hiện tại còn chạy |
| Mỗi lệnh phải thực hiện theo thứ tự | `concatMap` | Các lệnh được xếp hàng; có thể tăng backlog |
| Nhiều công việc độc lập có thể song song | `mergeMap` | Có thể cần giới hạn concurrency |

**Giới hạn quan trọng:** `exhaustMap` là chính sách tại client trong một lần đăng ký. Nó không bảo đảm *exactly once* nếu có nhiều tab, retry, mất mạng hoặc nhiều instance ứng dụng. Với thanh toán, đặt hàng hoặc thao tác không thể lặp, cần **idempotency key và ràng buộc duy nhất phía server**. Không dùng một cache Observable để thay cho hợp đồng nghiệp vụ.

### Lệnh phải có kết quả riêng

Không nên thiết kế command kiểu “gọi `subscribe` mà không bao giờ thể hiện trạng thái”. Với thao tác ghi, UI cần biết `saving/success/error` và có thể cần hiển thị ID giao dịch do server trả về. Có thể:

- Cung cấp `result$`/Signal trạng thái như ví dụ.
- Trả một Observable kết quả cho caller có trách nhiệm subscribe/hủy rõ ràng.
- Dispatch action NgRx và để reducer cập nhật trạng thái feature.

Điều quan trọng là **một vị trí sở hữu việc thực hiện I/O**, còn các nơi khác quan sát kết quả.

## 10. Quản lý subscription ở đúng vòng đời

Đưa I/O ra khỏi template mới chỉ giải quyết **vị trí khởi tạo**; ta vẫn cần biết **ai hủy subscription**.

| Cách tiêu thụ | Ai quản lý vòng đời? | Lưu ý |
| --- | --- | --- |
| `state$ | async` trong template | `AsyncPipe` subscribe/unsubscribe theo view/binding |
| `toSignal(state$)` trong component | Angular tự dọn subscription theo injection context mặc định | Chỉ tạo một Signal cho cùng mục đích, tránh tạo lặp |
| `observable$.pipe(takeUntilDestroyed(...)).subscribe(...)` | `DestroyRef` của component/directive/service tương ứng | Thích hợp khi thực sự phải gọi API imperative |
| `subscribe` thủ công với Subscription tự lưu | Người viết phải dọn rõ ràng | Dễ bị quên hoặc hủy thiếu nhánh con |
| NgRx Effect | NgRx Effects infrastructure quản lý subscription action | Xử lý lỗi trong inner để Effect vẫn nhận action mới |

### Nếu bắt buộc subscribe để gọi API imperative

Ví dụ một component cần đồng bộ tiêu đề nhận từ Observable vào Angular `Title`, nhưng không chuyển Observable thành Signal:

```ts
import {
  Component, DestroyRef, inject
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Title } from '@angular/platform-browser';
import { Observable } from 'rxjs';

@Component({
  selector: 'app-title-bridge',
  standalone: true,
  template: `<p>Tiêu đề được đồng bộ từ luồng bên ngoài.</p>`
})
export class TitleBridgeComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly title = inject(Title);
  private readonly source = inject(ExternalHeadingService);

  constructor() {
    this.source.headings$.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(heading => this.title.setTitle(heading));
  }
}
```

Ở ví dụ, `ExternalHeadingService` đại diện cho một service có sẵn cung cấp `headings$: Observable<string>`. `takeUntilDestroyed(this.destroyRef)` giúp subscription dừng cùng component; không cần tự triển khai `ngOnDestroy`. Đây là side effect **có chủ sở hữu cụ thể**, không phải thao tác bị giấu trong getter/template.

Với pipeline có higher-order operator, hãy kiểm tra **vị trí đặt `takeUntilDestroyed`**. Nếu đặt nó trước `switchMap`, tín hiệu hủy có thể chỉ làm outer complete trong khi inner vẫn chạy. Khi muốn ngừng cả timer/HTTP và inner, thường đặt `takeUntilDestroyed` **sau** operator làm phẳng.

### Lỗi và hủy là hai điều khác nhau

```ts
import { catchError, finalize, of } from 'rxjs';

const request$ = http.get<Course[]>('/api/courses').pipe(
  catchError(() => of<Course[]>([])),
  finalize(() => console.debug('Request kết thúc hoặc bị hủy'))
);
```

`catchError` xử lý `error`; `finalize` chạy sau `complete`, `error` hoặc `unsubscribe`. Khi `switchMap` hủy HTTP cũ, `finalize` của request cũ vẫn chạy dù HTTP không báo lỗi. Không ghi state `error` chỉ vì một request bị hủy hợp lệ.

**Cẩn thận:** `catchError(() => of([]))` trong ví dụ ngắn vừa rồi chỉ minh họa ranh giới lỗi. Với UI thực, trả state `error` rõ ràng thường tốt hơn để phân biệt lỗi kết nối và kết quả thành công rỗng.

## 11. Khi dùng NgRx: Effects là ranh giới I/O, reducer/selector phải thuần

Với một feature nhiều component chia sẻ dữ liệu, NgRx tách ba trách nhiệm:

- **Action** diễn tả một sự kiện hoặc ý định (ví dụ “người dùng yêu cầu tải khóa học”).
- **Reducer và selector** xử lý/truy xuất state **đồng bộ và thuần**, không khởi động HTTP.
- **Effect** nghe action, xử lý HTTP/SDK, phát action thành công hoặc thất bại.

### 11.1. Định nghĩa action và Effect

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

export const searchCourses = createAction(
  '[Courses Page] Search Requested',
  props<{ query: string }>()
);
export const searchSucceeded = createAction(
  '[Courses API] Search Succeeded',
  props<{ query: string; courses: Course[] }>()
);
export const searchFailed = createAction(
  '[Courses API] Search Failed',
  props<{ query: string; message: string }>()
);

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchCourses),
    switchMap(({ query }) =>
      this.http.get<Course[]>('/api/courses', {
        params: { q: query }
      }).pipe(
        map(courses => searchSucceeded({ query, courses })),
        catchError(() => of(searchFailed({
          query,
          message: 'Không thể tìm kiếm khóa học.'
        })))
      )
    )
  ));
}
```

`catchError` nằm **trong request** để lỗi một lần tìm kiếm không làm Effect ngừng nghe `Actions` về sau. `switchMap` dùng chính sách mới nhất thắng — phù hợp với tìm kiếm. Reducer xử lý `searchSucceeded/searchFailed` và selector đọc state để template render.

### 11.2. Component chỉ dispatch ý định

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-search-button',
  standalone: true,
  template: `
    <button type="button" (click)="search('angular')">
      Tìm Angular
    </button>
  `
})
export class SearchButtonComponent {
  private readonly store = inject(Store);

  search(query: string): void {
    this.store.dispatch(searchCourses({ query }));
  }
}
```

Một event handler có thể dispatch action; **không dispatch action trong selector, reducer, `computed` hoặc getter template**. Điều này bảo đảm hành động gắn với ý định hoặc event xác định, không phụ thuộc số lần Angular render.

**Đừng hiểu sai “dùng Store là không có request trùng”:** nhiều component dispatch cùng action vẫn có thể kích hoạt Effect nhiều lần. Cần chính sách `loading/loaded`, phân biệt refresh, hoặc điều phối action nếu nghiệp vụ không muốn chạy lại. Cũng không có lý do dùng NgRx cho một component nhỏ nếu một facade đã đủ rõ ràng.

## 12. Kiểm thử Angular: render lại không khởi động HTTP mới

Kiểm thử cần chứng minh **hành vi**, không chỉ kiểm tra code có từ khóa `shareReplay`. Với `CourseSearchComponent` và `CoursesSearchFacade` ở mục 5, ta phải chứng minh:

1. Khởi tạo component và render nhiều lần **không tạo HTTP** khi chưa có query.
2. Một lần input hợp lệ làm đúng **một HTTP** sau 250 ms.
3. Render thêm sau khi request bắt đầu hoặc hoàn tất không gửi HTTP mới.
4. Query mới hủy request cũ; query ngắn có thể hủy request dù không gọi HTTP mới.

### 12.1. Kiểm thử nhiều lần change detection

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { CourseSearchComponent } from './course-search.component';

it('render lặp không tạo thêm request', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CourseSearchComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const fixture = TestBed.createComponent(CourseSearchComponent);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  fixture.detectChanges();
  http.expectNone('/api/courses');

  const input = fixture.nativeElement.querySelector('input')
    as HTMLInputElement;

  input.value = 'angular';
  input.dispatchEvent(new Event('input', { bubbles: true }));

  expect(fixture.componentInstance.state().status).toBe('loading');
  fixture.detectChanges();
  fixture.detectChanges();

  tick(249);
  http.expectNone('/api/courses');
  tick(1);

  const request = http.expectOne(req =>
    req.url === '/api/courses'
    && req.params.get('q') === 'angular'
  );

  fixture.detectChanges();
  fixture.detectChanges();
  http.expectNone('/api/courses'); // Không tạo request phụ.

  request.flush([{ id: 'c1', title: 'Angular căn bản' }]);
  expect(fixture.componentInstance.state().status).toBe('success');

  fixture.detectChanges();
  http.expectNone('/api/courses');

  fixture.destroy();
  http.verify();
}));
```

**Điểm chứng minh:** request chỉ do event input đi vào facade và timer điều khiển, không do `fixture.detectChanges()` hay việc đọc `state()`. Nếu thay bằng `loadCourses() | async` tạo nguồn mới trong template, phép thử đếm request có thể phát hiện hành vi lặp.

### 12.2. Kiểm thử query ngắn vẫn hủy HTTP cũ

```ts
it('query mới ngắn hủy HTTP cũ mà không gọi HTTP khác', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CourseSearchComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const fixture = TestBed.createComponent(CourseSearchComponent);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  const input = fixture.nativeElement.querySelector('input')
    as HTMLInputElement;

  input.value = 'angular';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  tick(250);
  const oldRequest = http.expectOne('/api/courses?q=angular');

  input.value = 'a';
  input.dispatchEvent(new Event('input', { bubbles: true }));

  expect(oldRequest.cancelled).toBeTrue();
  expect(fixture.componentInstance.state().status).toBe('idle');
  http.expectNone('/api/courses');

  input.value = 'rxjs';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  tick(250);
  const nextRequest = http.expectOne('/api/courses?q=rxjs');
  nextRequest.flush([]);
  expect(fixture.componentInstance.state().status).toBe('empty');

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
}));
```

Đây là kiểm thử về **vòng đời**: việc bỏ kết quả cũ và hủy request đang chạy quan trọng hơn việc chỉ đếm số giá trị phát ra. Với `from(Promise)` của SDK không có cancellation, `switchMap` vẫn bỏ giá trị cũ, nhưng không tự dừng Promise gốc; cần cơ chế `AbortSignal` hoặc API cancel của nguồn để hủy thật sự.

## 13. Kiểm thử RxJS: một side effect nguồn, nhiều subscriber

Một sai lầm khác là để business side effect ở pipeline rồi subscribe ở hai nơi. `TestScheduler` có thể kiểm tra **số subscription tới nguồn cold**; phép thử giúp phân biệt nhiều người nghe với nhiều lượt thực thi.

```ts
import { shareReplay, tap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('hai subscriber cùng lúc chỉ chạy side effect nguồn một lần', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  let sourceNextCount = 0;

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('---a|', { a: 'data' });
    const shared$ = source$.pipe(
      tap(() => sourceNextCount++),
      shareReplay({ bufferSize: 1, refCount: true })
    );

    expectObservable(shared$).toBe('---a|', { a: 'data' });
    expectObservable(shared$).toBe('---a|', { a: 'data' });
    expectSubscriptions(source$.subscriptions).toBe('^---!');
  });

  expect(sourceNextCount).toBe(1);
});
```

Phép thử chứng minh `tap` **trước `shareReplay`** chạy theo số lần phát của source chung, không theo số subscriber đầu ra. Nó **không chứng minh side effect nghiệp vụ được thực thi exactly-once trong mọi tình huống**: nguồn có thể được subscribe lại sau lỗi/hủy, retry có thể gửi request mới, và server có thể đã thực hiện thao tác trước khi client mất kết nối.

### Test cho command thực thi I/O

Với facade `FeedbackFacade`, nên có test kiểm tra:

1. Tạo một subscription vào `result$` trước khi gửi command.
2. Gửi `submit(A)` hai lần liên tiếp trong khi HTTP A đang pending; `HttpTestingController.expectOne` xác nhận chỉ có **một POST pending**.
3. Hoàn tất A bằng `flush(...)`; kiểm tra state `success`.
4. Gửi `submit(B)` khi A đã complete; lúc này có **một POST B mới**.
5. Nếu POST A trả lỗi, state là `error` và command mới vẫn hoạt động.

Với thao tác thực sự có thể làm thay đổi dữ liệu server, test frontend chỉ chứng minh **chính sách điều phối client**. Các ràng buộc chống ghi trùng vẫn phải được kiểm ở API/server.

## 14. Những lỗi kiến trúc thường gặp

| Dấu hiệu hoặc cách viết | Tại sao rủi ro | Cách tổ chức tốt hơn |
| --- | --- | --- |
| `{{ load() | async }}` với `load()` tạo HTTP Observable mới | Binding có thể đánh giá lại và thay nguồn; tạo request lặp | Lưu Observable/Signal ổn định trên component hoặc facade |
| Getter thực hiện analytics hay sửa state | Getter không biểu thị một event nghiệp vụ duy nhất | Chuyển side effect sang handler/command hoặc lifecycle boundary |
| `computed(() => http.get(...).subscribe())` | Phép dẫn xuất trở thành I/O, dễ chạy lại và khó cleanup | `computed` chỉ tính giá trị; service/facade quản lý HTTP |
| Mỗi vị trí template một `AsyncPipe` trên HTTP cold | Nhiều subscription có thể gửi nhiều GET | Một binding hoặc `shareReplay` cùng instance phù hợp |
| Gọi `toSignal` lặp lại | Mỗi lần gọi tạo subscription riêng | Tạo một Signal rồi đọc nhiều lần |
| `subscribe` lồng trong `subscribe` | Inner khó hủy, khó gom lỗi và thứ tự | Dùng `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` |
| `tap` ghi nghiệp vụ khi có nhiều subscriber | Callback có thể chạy theo số người nghe hoặc retry | Định nghĩa command có sở hữu và semantics thực thi rõ |
| Catch HTTP ở ngoài `switchMap` của luồng lâu dài | Lỗi đầu có thể kết thúc cả luồng input/action | Catch bên trong từng HTTP, phát state lỗi |
| `filter` query ngắn trước `switchMap` | Query ngắn không đến nơi hủy request cũ | Xử lý query ngắn **trong** `switchMap` |
| Dùng `shareReplay` trong hàm tạo nguồn mỗi lần gọi | Mỗi Observable có cache riêng, vẫn tạo request trùng | Một instance ổn định hoặc Map theo khóa |
| `effect` chuyển Signal này sang Signal kia bằng `set` | Dễ tạo vòng phụ thuộc/cập nhật không cần thiết | Dùng `computed` cho state dẫn xuất |
| `effect` gọi POST khi dependency đổi | Thực thi lại theo lịch Signal, không gắn command có danh tính | Handler/command stream hoặc NgRx Effects |
| `refCount:false` trên nguồn vô hạn | Nguồn có thể vẫn chạy khi không còn người nghe | Quyết định refCount và phạm vi vòng đời phù hợp |
| Coi hủy HTTP đồng nghĩa hoàn tác thao tác ghi | Server có thể đã xử lý | Idempotency, xác minh trạng thái server |
| Đặt service tại mỗi component nhưng mong chia sẻ toàn app | Mỗi provider scope có instance và nguồn I/O riêng | Xác định đúng phạm vi provider/store/cache |

## 15. Bài tập thực hành

### Bài 1 — Có bao nhiêu HTTP request?

Cho component:

```ts
readonly courses$ = this.http.get<Course[]>('/api/courses');
```

Template dùng `courses$ | async` hai lần tại hai vị trí. Dự đoán số subscription vào HTTP cold. Sau đó giải thích sự khác nhau giữa (a) bind một lần vào biến template, (b) đặt `shareReplay({ bufferSize: 1, refCount: true })` trên **cùng instance** `courses$`.

### Bài 2 — Tìm side effect bị đặt sai chỗ

Đoạn mã dưới có những vấn đề nào?

```ts
get totalPrice(): number {
  this.analytics.track('cart_opened');
  this.http.post('/api/audit', { event: 'cart_opened' }).subscribe();
  return this.cartItems.reduce((sum, item) => sum + item.price, 0);
}
```

Viết lại để `totalPrice` là phép tính thuần; event mở giỏ được ghi tại một ranh giới xác định và không phụ thuộc số lần getter được đọc.

### Bài 3 — Chọn chiến lược cho từng command

Chọn `switchMap`, `exhaustMap`, `concatMap` hoặc `mergeMap`:

1. Tìm kiếm theo từ khóa, chỉ hiển thị kết quả query mới nhất.
2. Nút gửi đánh giá không được tạo POST chồng nhau khi người dùng nhấn nhanh.
3. Hàng đợi thay đổi cấu hình phải được xử lý theo thứ tự.
4. Tải metadata của các khóa học độc lập, có thể chạy tối đa ba request đồng thời.

### Bài 4 — Chỉnh `computed` và Angular `effect`

Một `computed` vừa tính `visibleCourses` vừa gọi `localStorage.setItem` để lưu bộ lọc. Hãy tách lại: phép tính nào thuộc `computed`, việc đồng bộ nào nên đặt ở ranh giới imperative? Cần lưu ý điều gì khi ứng dụng chạy SSR?

### Bài 5 — Kiểm tra hủy request cũ

Người dùng nhập `angular`, HTTP A đang chờ, sau đó xóa còn `a`. Nếu pipeline đặt `filter(query.length >= 2)` trước `switchMap`, A có bị hủy vì sự kiện này không? Hãy sửa pipeline và viết phép thử `HttpTestingController` assert `requestA.cancelled === true`.

### Bài 6 — NgRx và request trùng

Hai component khác nhau cùng dispatch `searchCourses({ query: 'angular' })`. Có thể có mấy request? Việc hai component đọc cùng selector có tự khởi tạo HTTP không? Đề xuất chính sách tránh request không cần thiết mà vẫn cho phép người dùng bấm “Làm mới”.

### Bài 7 — Kiểm thử render nhiều lần

Viết một test Angular tạo component tìm kiếm, gọi `fixture.detectChanges()` ba lần mà chưa phát input; assert không có HTTP. Sau khi phát đúng một input và qua thời gian debounce, assert chỉ một HTTP. Đây là cách kiểm chứng lỗi gì về template và subscription?

### Gợi ý tự đối chiếu

1. Hai `AsyncPipe` thường tạo hai subscription vào HTTP cold, nên có thể có hai GET. Bind một lần giảm số subscription; dùng `shareReplay` trên cùng instance chia sẻ request và có thể replay kết quả về sau.
2. Getter đang vừa gửi analytics vừa POST mỗi lần được đọc; chuyển thành `computed`/hàm thuần tính tổng tiền, còn event mở giỏ do handler/lifecycle command chủ động phát và service xử lý. Với thao tác ghi, cần ràng buộc nghiệp vụ không trùng.
3. Lần lượt: `switchMap`, `exhaustMap`, `concatMap`, `mergeMap` với concurrency bằng 3. Mỗi lựa chọn phản ánh hợp đồng xử lý event, không chỉ “cho chạy bất đồng bộ”.
4. `computed` chỉ lọc danh sách theo keyword; đồng bộ storage có thể dùng Angular `effect` với kiểm tra browser và cơ chế cleanup khi cần, hoặc command nếu chỉ muốn lưu sau một hành động xác định.
5. Không: query ngắn bị loại trước `switchMap` nên A tiếp tục. Đưa điều kiện vào trong `switchMap` để mọi query mới đều có thể hủy nhánh trước; kiểm tra `cancelled` bằng HTTP testing.
6. Selector chỉ đọc state, không tự gọi HTTP. Hai action có thể làm Effect xử lý hai lần, tùy operator mà request đầu bị hủy, chạy song song hoặc bị bỏ qua; cần chính sách state `loading/loaded`, phân biệt force-refresh và có thể dedupe theo query.
7. Test tương tự mục 12.1. Nó bắt được anti-pattern tạo Observable trong binding và lỗi subscription mới phát sinh do render/change detection.

## 16. Ghi nhớ

**Template biểu đạt giao diện, không sở hữu công việc I/O.** Biểu thức render và `computed` nên thuần; event handler chỉ chuyển ý định. Một service/facade hoặc NgRx Effect nhận command, điều phối HTTP/timer/SDK, phân loại thành công/lỗi và quản lý thời điểm hủy. `AsyncPipe` hoặc `toSignal` đưa trạng thái trở lại template với vòng đời subscription rõ ràng.

Khi xem một đoạn Angular + RxJS, hãy tự hỏi:

1. **Ai khởi động side effect, và có thể bị gọi lại chỉ vì render không?**
2. **Có bao nhiêu subscription tới HTTP cold, và mọi người có chia sẻ đúng một nguồn không?**
3. **Khi event mới đến, lỗi xảy ra hoặc view bị hủy, ai hủy tác vụ cũ và cập nhật state?**
4. **Side effect nghiệp vụ có cần đảm bảo không lặp ở server, hay chỉ cần điều phối ở client?**

Trả lời rõ những câu hỏi này giúp tránh HTTP trùng, rò rỉ subscription, cập nhật kết quả cũ đè kết quả mới và thao tác ghi lặp không chủ đích.

## Tài liệu tham khảo

- [Angular — Template expressions](https://angular.dev/guide/templates/expression-syntax): cách Angular đánh giá biểu thức trong template và giới hạn cú pháp.
- [Angular — Event listeners](https://angular.dev/guide/templates/event-listeners): sự kiện người dùng và handler trong template.
- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed` và `effect`.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và `takeUntilDestroyed`.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): HTTP Observable cold và việc hủy request khi unsubscribe.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`, `flush` và `cancelled`.
- [RxJS — tap](https://rxjs.dev/api/operators/tap): quan sát sự kiện của Observable mà không đổi giá trị phát.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap), [exhaustMap](https://rxjs.dev/api/operators/exhaustMap), [concatMap](https://rxjs.dev/api/operators/concatMap): điều phối Observable con.
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay): chia sẻ nguồn và phát lại giá trị.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): `TestScheduler` và kỳ vọng subscription.
- [NgRx — Effects](https://ngrx.io/guide/effects): ranh giới side effect dựa trên action.
