# Lọc sự kiện bằng filter cùng type guard

Trong Angular, nhiều nguồn phát dữ liệu có kiểu rộng hơn thứ một màn hình hoặc một bước xử lý thực sự cần: sự kiện có thể là tìm kiếm, chọn khóa học hoặc tải thành công; giá trị biểu mẫu có thể là `string | null`; dữ liệu từ SDK có thể là `unknown`. Toán tử **`filter` của RxJS** giúp giữ những giá trị thỏa điều kiện. Khi kết hợp với **type guard của TypeScript**, nó còn giúp những toán tử phía sau biết chính xác kiểu dữ liệu đang xử lý.

Đây là bài thuộc chương **Biến đổi và lọc** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, nơi trạng thái và luồng sự kiện được tổ chức bằng **Signals, RxJS và NgRx**. Ngoài cú pháp, chúng ta sẽ xem việc lọc liên quan thế nào đến dữ liệu đồng bộ/bất đồng bộ, vòng đời subscription, hủy request cũ và kiểm thử các chuyển đổi trạng thái.

## 1. Mục tiêu

Sau bài học, bạn có thể:

1. Sử dụng `filter(predicate)` để giữ lại các lần phát đạt điều kiện, đồng thời phân biệt `filter` với `map` và `take`.
2. Viết type predicate dạng `value is NarrowType` để một `Observable<Union>` được thu hẹp thành `Observable<NarrowType>`.
3. Lọc union có trường phân biệt, giá trị `null/undefined`, sự kiện DOM và payload từ nguồn `unknown` một cách an toàn.
4. Nhận biết khi nào **không nên loại bỏ sự kiện**: đặc biệt là query rỗng hoặc không hợp lệ phải đi tới `switchMap` để hủy request trước.
5. Kết hợp `filter` với Angular Signals, NgRx và các operator xử lý bất đồng bộ; viết test kiểm chứng cả giá trị phát ra lẫn việc hủy tác vụ.

## 2. `filter` thực hiện việc gì?

`filter` là một **pipeable operator**. Với mỗi lần nguồn phát `next(value)`, RxJS gọi hàm điều kiện (*predicate*). Nếu kết quả là `true`, giá trị gốc được phát tiếp; nếu là `false`, giá trị đó bị bỏ khỏi đầu ra.

```ts
import { filter, of } from 'rxjs';

const numbers$ = of(0, 1, 2, 3, 4, 5);

numbers$
  .pipe(filter(number => number > 0 && number % 2 === 0))
  .subscribe({
    next: value => console.log(value),
    complete: () => console.log('Hoàn tất')
  });

// 2
// 4
// Hoàn tất
```

`filter` **không biến đổi** `2` thành một đối tượng khác; nó chỉ quyết định có chuyển tiếp `2` hay không. Khác với `map`, đầu ra của `filter` có thể không chứa giá trị nào.

| Operator | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| `map` | Giá trị này được biến đổi thành gì? | `'  Angular  ' → 'Angular'` |
| `filter` | Có nên chuyển giá trị này cho bước kế tiếp? | Chỉ nhận query từ 2 ký tự |
| `take(1)` | Cần bao nhiêu lần phát trước khi hoàn tất? | Nhận lần phát đầu tiên rồi unsubscribe |
| `distinctUntilChanged` | Giá trị có trùng với lần **được phát trước đó** không? | Loại những query liên tiếp giống nhau |
| `takeUntil` | Khi nào phải ngừng **toàn bộ subscription**? | Ngừng khi sự kiện hủy xảy ra |

### `filter` tác động thế nào đến vòng đời?

- Khi predicate trả `false`, luồng **tiếp tục được đăng ký** và chờ lần phát kế tiếp. Bỏ một giá trị không có nghĩa unsubscribe.
- `complete` và `error` của nguồn vẫn được chuyển đến subscriber đầu ra; predicate chỉ được gọi khi có `next`.
- Nếu predicate **ném lỗi**, lỗi đó đi vào kênh `error` của luồng, làm subscription kết thúc trừ khi có nhánh xử lý lỗi phù hợp.
- Predicate có thể nhận tham số thứ hai là **`index`**, đếm thứ tự các lần phát từ nguồn đối với lần đăng ký hiện tại; việc đếm đó diễn ra **trước khi lọc**, không chỉ đếm các giá trị được giữ lại.

Ví dụ về thứ tự:

```ts
import { filter, map, of } from 'rxjs';

of(' a ', '  ', 'Angular').pipe(
  map(value => value.trim()),
  filter(value => value.length > 0)
).subscribe(console.log);

// a
// Angular
```

Nếu muốn **chuẩn hóa rồi lọc**, hãy đặt `map` trước `filter`. Với `filter` trước `map`, một chuỗi chỉ gồm dấu cách vẫn vượt qua kiểm tra độ dài trước khi được trim.

## 3. Type guard: điều kiện đúng đồng thời là thông tin về kiểu

Giả sử một luồng chứa nhiều loại sự kiện:

```ts
interface Course {
  id: string;
  title: string;
}

type CourseEvent =
  | { kind: 'queryChanged'; query: string }
  | { kind: 'loaded'; query: string; courses: Course[] }
  | { kind: 'failed'; query: string; message: string };

type CourseLoadedEvent =
  Extract<CourseEvent, { kind: 'loaded' }>;
```

TypeScript cho phép kiểm tra `event.kind` để phân biệt các thành viên của *discriminated union*. Một **type guard** là hàm trả boolean nhưng có kiểu trả về đặc biệt:

```ts
function isCourseLoaded(
  event: CourseEvent
): event is CourseLoadedEvent {
  return event.kind === 'loaded';
}
```

Phần `event is CourseLoadedEvent` nói với TypeScript: **nếu hàm trả `true`, biến `event` có kiểu `CourseLoadedEvent` trong nhánh đúng**. Điều này hữu ích ở các bước xử lý tiếp theo:

```ts
import { filter, map, Observable, of } from 'rxjs';

const events$: Observable<CourseEvent> = of<CourseEvent>(
  { kind: 'queryChanged', query: 'angular' },
  {
    kind: 'loaded',
    query: 'angular',
    courses: [{ id: 'c1', title: 'Angular cơ bản' }]
  },
  { kind: 'failed', query: 'rxjs', message: 'Timeout' }
);

const loadedEvents$: Observable<CourseLoadedEvent> = events$.pipe(
  filter(isCourseLoaded)
);

const titles$: Observable<string[]> = loadedEvents$.pipe(
  map(event => event.courses.map(course => course.title))
);

titles$.subscribe(titles => console.log(titles));
// ['Angular cơ bản']
```

Luồng `events$` ban đầu có kiểu `Observable<CourseEvent>`. Sau `filter(isCourseLoaded)`, kiểu được thu hẹp thành `Observable<CourseLoadedEvent>`; ở `map`, thuộc tính `courses` được biết chắc tồn tại **theo hợp đồng kiểu**.

### Vì sao đây là một bước tiến so với ép kiểu?

Không nên viết:

```ts
// NGUY HIỂM: ép kiểu không kiểm tra được sự kiện thực tế.
events$.pipe(
  map(event => (event as CourseLoadedEvent).courses.length)
);
```

Khi nhận `queryChanged` hoặc `failed`, `courses` không tồn tại; truy cập `.length` có thể gây lỗi khi chạy. Type assertion `as` chỉ yêu cầu compiler tin người viết. Type guard đúng phải **kiểm tra dữ liệu thực tế trước khi hứa rằng nó có kiểu hẹp hơn**.

### Viết guard dùng lại cho các bước xử lý

```ts
function isFailedEvent(
  event: CourseEvent
): event is Extract<CourseEvent, { kind: 'failed' }> {
  return event.kind === 'failed';
}

const failures$ = events$.pipe(
  filter(isFailedEvent),
  map(event => event.message) // string
);
```

Những bước xử lý riêng có thể quan tâm tới loaded, failed hoặc queryChanged. **Tuy nhiên, nếu cùng một luồng có nhiệm vụ điều khiển trạng thái toàn màn hình, đừng lọc bỏ lỗi hoặc sự kiện hủy rồi mong state machine vẫn xử lý chúng**. Lọc chỉ nên được thực hiện ở đúng nhánh tiêu thụ cần loại sự kiện đó.

## 4. TypeScript liên kết `filter` với type predicate như thế nào?

Có thể hình dung hai chữ ký quan trọng của RxJS `filter`, viết ở dạng rút gọn:

```ts
// Giữ nguyên kiểu T khi predicate chỉ trả boolean:
filter<T>(
  predicate: (value: T, index: number) => boolean
): MonoTypeOperatorFunction<T>;

// Thu hẹp kiểu từ T sang S khi predicate là type guard:
filter<T, S extends T>(
  predicate: (value: T, index: number) => value is S
): OperatorFunction<T, S>;
```

Đây là **chữ ký khái niệm để giải thích**, không phải đoạn mã cần khai báo lại trong dự án. `MonoTypeOperatorFunction<T>` tương ứng `Observable<T> → Observable<T>`; `OperatorFunction<T,S>` tương ứng `Observable<T> → Observable<S>`.

Ví dụ, sau `filter(event => event.kind === 'loaded')`, một số phiên bản TypeScript mới có thể suy luận được type predicate trong điều kiện đơn giản. Nhưng không phải biểu thức tùy ý nào cũng được suy luận như mong muốn. **Khai báo `event is CourseLoadedEvent` tường minh** là cách thể hiện hợp đồng rõ ràng khi bạn xây dựng hàm guard tái sử dụng hoặc cần ổn định qua nhiều cấu hình TypeScript.

Không nên viết guard “nói dối”:

```ts
function unsafeGuard(
  event: CourseEvent
): event is CourseLoadedEvent {
  return true; // TypeScript có thể chấp nhận, nhưng runtime hoàn toàn sai.
}
```

**Type guard không phải bộ kiểm định dữ liệu tự động**. Nó chỉ giúp compiler thu hẹp kiểu theo điều kiện do bạn tự triển khai. Nếu dữ liệu đến từ JSON hay SDK không tin cậy, điều kiện kiểm tra phải đủ sâu để chứng minh những thuộc tính mà mã phía sau cần dùng.

## 5. Lọc `null` và `undefined` mà không mất giá trị hợp lệ

Trong Angular Forms và ứng dụng thực tế, kiểu `T | null` hoặc `T | undefined` rất phổ biến. Ví dụ, một `FormControl<string>` mặc định có thể chứa `null` khi reset nếu không bật `nonNullable`.

Hàm guard tổng quát:

```ts
import { filter, Observable, of } from 'rxjs';

function isPresent<T>(
  value: T | null | undefined
): value is T {
  return value !== null && value !== undefined;
}

const raw$: Observable<string | null | undefined> =
  of('Angular', null, '', undefined, 'RxJS');

const text$: Observable<string> = raw$.pipe(
  filter(isPresent)
);

text$.subscribe(console.log);
// Angular
// '' (chuỗi rỗng vẫn được phát)
// RxJS
```

Đừng thay `isPresent` bằng `Boolean` chỉ vì muốn loại `null`:

```ts
import { filter, of } from 'rxjs';

of(0, 1, null, 2).pipe(
  filter(Boolean)
).subscribe(console.log);
// 1, 2: số 0 cũng bị bỏ!
```

`filter(Boolean)` loại các giá trị *falsy* như `0`, `false`, `''`, `null`, `undefined` và `NaN`. Một số phiên bản RxJS có overload giúp thu hẹp kiểu theo tính *truthy*, nhưng **ý nghĩa nghiệp vụ** mới là vấn đề: nếu `0` biểu thị số sản phẩm, mức giá, chỉ số trang hoặc điểm hợp lệ, việc loại nó là sai.

Trong Angular Reactive Forms:

```ts
import { FormControl } from '@angular/forms';
import { filter } from 'rxjs';

// Control có thể phát string hoặc null:
const category = new FormControl<string | null>(null);
const selectedCategory$ = category.valueChanges.pipe(
  filter(isPresent) // Observable<string>
);

// Nếu biểu mẫu không cần null, có thể khai báo ngay từ đầu:
const query = new FormControl('', { nonNullable: true });
// query.valueChanges đã là Observable<string>, không cần guard loại null.
```

**Cẩn thận với tín hiệu reset:** Nếu `null` có nghĩa “bỏ lựa chọn, xóa kết quả cũ”, dùng `filter(isPresent)` sẽ làm mất sự kiện reset. Khi đó hãy chuyển `null` thành trạng thái rõ ràng bằng `map`/`switchMap` thay vì loại nó khỏi luồng điều khiển.

## 6. Từ `unknown` đến dữ liệu đã kiểm tra: chọn lọc hay báo lỗi?

Một union kiểu do chính ứng dụng tạo ra có thể an toàn khi chỉ kiểm `kind`. Nhưng nếu API cung cấp JSON bên ngoài, `HttpClient.get<Course[]>` chỉ **gán kiểu tĩnh**; TypeScript không xác thực nội dung JSON tại runtime.

Ví dụ guard kiểm tra cấu trúc khóa học:

```ts
interface Course {
  id: string;
  title: string;
}

function isCourse(value: unknown): value is Course {
  if (typeof value !== 'object' || value === null) {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  return typeof candidate['id'] === 'string'
    && typeof candidate['title'] === 'string';
}

function isCourseList(value: unknown): value is Course[] {
  return Array.isArray(value) && value.every(isCourse);
}
```

Trường hợp một **luồng sự kiện** có nhiều loại payload và ta chỉ quan tâm những payload là khóa học, `filter(isCourse)` hợp lý:

```ts
import { filter, from, Observable } from 'rxjs';

const messages$: Observable<unknown> = from([
  { id: 'c1', title: 'Signals' },
  { type: 'heartbeat' },
  null,
  { id: 'c2', title: 'RxJS' }
]);

const courses$: Observable<Course> = messages$.pipe(
  filter(isCourse)
);
// Chỉ phát c1 và c2.
```

Ngược lại, nếu **một HTTP response bắt buộc phải là `Course[]`**, lọc bỏ toàn bộ response không hợp lệ sẽ khiến giao diện im lặng và có thể giữ trạng thái loading:

```ts
import { HttpClient } from '@angular/common/http';
import { map, Observable } from 'rxjs';

function parseCourses(value: unknown): Course[] {
  if (!isCourseList(value)) {
    throw new Error('Dữ liệu khóa học không đúng định dạng');
  }
  return value;
}

function loadCourses(http: HttpClient): Observable<Course[]> {
  return http.get<unknown>('/api/courses').pipe(
    map(parseCourses) // Dữ liệu sai -> error, để UI xử lý.
  );
}
```

**Nguyên tắc phân biệt:**

- **`filter`** khi loại một sự kiện không liên quan là hành vi mong muốn.
- **`map` + kiểm định + ném lỗi** khi kết quả bắt buộc phải có nhưng sai định dạng; phần điều khiển trạng thái sẽ nhận lỗi và hiển thị phù hợp.

Trong hệ thống lớn, có thể dùng thư viện kiểm định schema để thay guard thủ công. Dù dùng cách nào, không ép kiểu một JSON chưa kiểm tra rồi xem như đã an toàn.

## 7. Lọc sự kiện DOM trong Angular bằng guard

Sự kiện DOM có kiểu `Event`, còn `event.target` có kiểu `EventTarget | null`. Không phải mọi `EventTarget` đều có thuộc tính `value`. Ta có thể kiểm tra rằng đích thực sự là một `HTMLInputElement` trước khi đọc.

```ts
import {
  AfterViewInit, Component, DestroyRef,
  ElementRef, ViewChild, inject, signal
} from '@angular/core';
import { fromEvent, filter, map, distinctUntilChanged } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

type InputEventWithTarget = Event & { target: HTMLInputElement };

function hasInputTarget(event: Event): event is InputEventWithTarget {
  return event.target instanceof HTMLInputElement;
}

@Component({
  selector: 'app-query-input',
  standalone: true,
  template: `
    <label>
      Từ khóa
      <input #queryBox />
    </label>
    <p>Đang nhập: {{ query() }}</p>
  `
})
export class QueryInputComponent implements AfterViewInit {
  @ViewChild('queryBox')
  private queryBox!: ElementRef<HTMLInputElement>;

  private readonly destroyRef = inject(DestroyRef);
  readonly query = signal('');

  ngAfterViewInit(): void {
    fromEvent<Event>(this.queryBox.nativeElement, 'input').pipe(
      filter(hasInputTarget),          // Event -> InputEventWithTarget
      map(event => event.target.value),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => this.query.set(value));
  }
}
```

Trong ví dụ này:

1. `fromEvent` đăng ký event listener khi subscribe.
2. `filter(hasInputTarget)` bảo vệ truy cập `event.target.value` và thu hẹp kiểu cho `map`.
3. `map` lấy chuỗi; `distinctUntilChanged` bỏ các giá trị trùng liên tiếp.
4. `takeUntilDestroyed(this.destroyRef)` dọn subscription lúc component bị hủy; việc đó khiến `fromEvent` gỡ listener.
5. Signal `query()` cung cấp giá trị hiện tại để template Angular render.

Ví dụ giả định chạy trong trình duyệt có DOM. Khi dùng `fromEvent` trên các đối tượng khác (window, document, phần tử tùy biến), điều kiện guard cần phản ánh đúng loại `target`. Ngoài ra, `event.target` là phần tử phát sự kiện ban đầu; khi cần phần tử listener đang gắn, hãy xem `event.currentTarget` và kiểm tra kiểu tương ứng.

Nếu nguồn đã được khai báo chính xác là `FormControl<string>` với `nonNullable`, không nên thêm một guard chỉ để làm phức tạp pipeline. Hãy dùng guard tại **ranh giới thật sự có bất định về kiểu**.

## 8. Sai lầm dễ gây lỗi: lọc query ngắn trước `switchMap`

Giả sử ứng dụng phải hủy request tìm kiếm đang chạy ngay khi người dùng nhập query mới, kể cả khi query mới rỗng hoặc chưa đủ hai ký tự.

Một cách viết tưởng hợp lý nhưng sai yêu cầu:

```ts
import { filter, map, switchMap } from 'rxjs';

const wrong$ = queryChanges$.pipe(
  map(query => query.trim()),
  filter(query => query.length >= 2),
  switchMap(query =>
    http.get<Course[]>('/api/courses', { params: { q: query } })
  )
);
```

Diễn biến:

```text
t = 0      Query "angular"  -> vượt filter -> switchMap gửi HTTP A
t = 100    Query "a"        -> bị filter bỏ
t = 200    HTTP A hoàn tất -> A vẫn có thể phát ra UI
```

Giá trị `"a"` không bao giờ đến `switchMap`, nên **`switchMap` không có cơ hội unsubscribe HTTP A**. Như vậy lọc một sự kiện không hợp lệ khác với **hủy tác vụ đang xử lý một sự kiện cũ**.

### Thiết kế đúng: giữ tín hiệu query mới cho nhánh điều khiển

Đặt điều kiện **bên trong** `switchMap` để mọi query khác với query trước đó đều có thể hủy request cũ:

```ts
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap, timer
} from 'rxjs';

type SearchState =
  | { status: 'idle'; courses: Course[] }
  | { status: 'loading'; courses: Course[] }
  | { status: 'success'; courses: Course[] }
  | { status: 'error'; courses: Course[]; message: string };

const state$ = queryChanges$.pipe(
  map(query => query.trim()),
  distinctUntilChanged(),
  switchMap(query => {
    if (query.length < 2) {
      return of<SearchState>({ status: 'idle', courses: [] });
    }

    return timer(250).pipe(
      switchMap(() =>
        http.get<Course[]>('/api/courses', { params: { q: query } })
      ),
      map((courses): SearchState => ({ status: 'success', courses })),
      catchError(() => of<SearchState>({
        status: 'error',
        courses: [],
        message: 'Không thể tìm kiếm khóa học.'
      })),
      startWith({ status: 'loading', courses: [] } as SearchState)
    );
  })
);
```

Thứ tự quan trọng:

- `map(trim)` chuẩn hóa query.
- `distinctUntilChanged` chỉ coi query đã chuẩn hóa **thực sự thay đổi** là một lần tìm kiếm mới.
- `switchMap` ngoài chạy với cả query ngắn/rỗng; nó unsubscribe nhánh query trước **ngay khi** có query mới.
- Nhánh ngắn/rỗng phát `idle`; nhánh đủ dài phát `loading`, đợi 250 ms rồi mới gọi HTTP.
- `catchError` nằm trong nhánh HTTP nên một request lỗi không làm kết thúc luồng lắng nghe query mới.

Đây là cấu trúc phù hợp khi quy tắc sản phẩm là **request cũ không được tiếp tục ảnh hưởng tới giao diện sau khi từ khóa thay đổi**. Nếu chỉ dùng `debounceTime(250)` trước `switchMap`, request cũ có thể vẫn chạy trong cửa sổ debounce. `switchMap` và `HttpClient` có cơ chế unsubscribe/abort HTTP đang chạy, nhưng nếu nguồn là `from(Promise)` không hỗ trợ abort, unsubscribe chỉ ngăn kết quả cũ đến subscriber; tác vụ Promise gốc có thể còn chạy.

## 9. Ví dụ Angular hoàn chỉnh: guard sự kiện, hiển thị bằng Signal

Một component nhận nhiều loại sự kiện nội bộ: thay đổi query hoặc chọn một khóa học. Luồng tìm kiếm chỉ cần sự kiện thay đổi query. Guard giúp chọn đúng nhánh, còn điều kiện query ngắn phải được xử lý **sau đó**, bên trong `switchMap`, để vẫn hủy request cũ.

Giả định ứng dụng đã cấu hình `provideHttpClient()`, API `GET /api/courses?q=...` trả về `Course[]`.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, distinctUntilChanged, filter,
  map, of, startWith, switchMap, timer
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type UiEvent =
  | { kind: 'queryChanged'; query: string }
  | { kind: 'courseSelected'; courseId: string };

type QueryChanged = Extract<UiEvent, { kind: 'queryChanged' }>;

function isQueryChanged(event: UiEvent): event is QueryChanged {
  return event.kind === 'queryChanged';
}

type SearchState =
  | { status: 'idle'; courses: Course[] }
  | { status: 'loading'; courses: Course[] }
  | { status: 'success'; courses: Course[] }
  | { status: 'error'; courses: Course[]; message: string };

const idle: SearchState = { status: 'idle', courses: [] };

@Component({
  selector: 'app-course-search',
  standalone: true,
  template: `
    <label>
      Tìm khóa học
      <input (input)="onInput($event)" />
    </label>

    @if (state(); as current) {
      @switch (current.status) {
        @case ('idle') { <p>Nhập ít nhất hai ký tự.</p> }
        @case ('loading') { <p>Đang tìm kiếm...</p> }
        @case ('error') { <p role="alert">{{ current.message }}</p> }
        @case ('success') {
          @for (course of current.courses; track course.id) {
            <p>{{ course.title }}</p>
          } @empty {
            <p>Không tìm thấy khóa học.</p>
          }
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly events$ = new Subject<UiEvent>();

  readonly state$ = this.events$.pipe(
    filter(isQueryChanged),
    map(event => event.query.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>(idle);
      }

      return timer(250).pipe(
        switchMap(() =>
          this.http.get<Course[]>('/api/courses', {
            params: { q: query }
          })
        ),
        map((courses): SearchState => ({
          status: 'success',
          courses
        })),
        catchError(() => of<SearchState>({
          status: 'error',
          courses: [],
          message: 'Không thể tải danh sách khóa học.'
        })),
        startWith({
          status: 'loading',
          courses: []
        } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.state$, { initialValue: idle });

  onInput(event: Event): void {
    if (event.target instanceof HTMLInputElement) {
      this.events$.next({
        kind: 'queryChanged',
        query: event.target.value
      });
    }
  }

  selectCourse(courseId: string): void {
    this.events$.next({ kind: 'courseSelected', courseId });
  }
}
```

Luồng `state$` chỉ tiêu thụ `queryChanged`, nên sự kiện `courseSelected` không vô tình kích hoạt HTTP mới. Trong một ứng dụng thật, bạn có thể xử lý `courseSelected` ở nhánh Observable khác hoặc dispatch action tương ứng vào NgRx. Nếu muốn sự kiện đóng màn hình/hủy tìm kiếm cũng kết thúc HTTP, hãy chủ động đưa nó vào cơ chế teardown hoặc nhánh điều khiển phù hợp; **đừng lọc nó mất rồi nghĩ request sẽ được hủy**.

`toSignal` subscribe vào `state$` ngay khi khởi tạo component trong injection context, cung cấp giá trị hiện tại cho template và mặc định dọn subscription khi component bị hủy. Nếu dùng Observable trực tiếp trong template có thể chọn `AsyncPipe`; nếu subscribe thủ công, nên dùng `takeUntilDestroyed`. **`filter` không thay thế bất kỳ cơ chế quản lý vòng đời nào trong ba cách này.**

### Dòng thời gian của component

| Sự kiện | Kết quả |
| --- | --- |
| Nhập `angular` | `queryChanged` vượt guard; `loading` phát ngay; timer 250 ms bắt đầu. |
| Sau 250 ms, không nhập thêm | HTTP A được gửi. |
| Đổi thành `a` trong lúc A chạy | Query mới vẫn qua `filter(isQueryChanged)`, nên `switchMap` hủy A và phát `idle`. |
| Nhập `rxjs` | Hủy nhánh trước, phát `loading` và bắt đầu timer mới. |
| HTTP trả danh sách hợp lệ | Phát `success`; template đọc Signal `state()`. |
| HTTP lỗi | Phát `error`; query mới sau đó vẫn được xử lý. |
| Component bị hủy | `toSignal` dọn subscription; HTTP đang chạy được hủy qua `HttpClient`. |

## 10. NgRx: phân biệt `ofType` với `filter` và type guard

Trong NgRx Effects, `ofType` lọc **action** theo loại hoặc action creator, đồng thời hỗ trợ TypeScript suy luận kiểu action nếu dùng action creator có kiểu rõ ràng. `filter` của RxJS xử lý **điều kiện dữ liệu bổ sung**; hai operator có thể phối hợp nhưng không có lý do ép mọi `ofType` thành guard tự viết.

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

export const searchRequested = createAction(
  '[Courses Page] Search Requested',
  props<{ query: string }>()
);
export const searchCleared = createAction('[Courses Page] Search Cleared');
export const searchSucceeded = createAction(
  '[Courses API] Search Succeeded',
  props<{ courses: Course[] }>()
);
export const searchFailed = createAction(
  '[Courses API] Search Failed',
  props<{ message: string }>()
);

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchRequested),
    // Action đã được thu hẹp thành payload { query: string }.
    switchMap(({ query }) => {
      const cleaned = query.trim();

      // Không lọc bỏ action này trước switchMap:
      // nó phải hủy request trước khi phát Search Cleared.
      if (cleaned.length < 2) {
        return of(searchCleared());
      }

      return this.http.get<Course[]>('/api/courses', {
        params: { q: cleaned }
      }).pipe(
        map(courses => searchSucceeded({ courses })),
        catchError(() => of(searchFailed({
          message: 'Không tìm được khóa học.'
        })))
      );
    })
  ));
}
```

NgRx reducer tiếp nhận các action kết quả và đồng bộ cập nhật trạng thái. Effect có `switchMap` nên action `searchRequested` mới có thể hủy HTTP cũ. Nếu đặt `filter(({ query }) => query.trim().length >= 2)` **ngay trước `switchMap`**, action query ngắn sẽ không hủy HTTP đang xử lý. Đây là cùng một vấn đề với ví dụ mục 8.

Với những nhánh chỉ dùng để theo dõi một action thành công, có thể viết:

```ts
const nonEmptySearchResults$ = actions$.pipe(
  ofType(searchSucceeded),
  filter(({ courses }) => courses.length > 0),
  map(({ courses }) => courses.length)
);
```

Đây là luồng quan sát **riêng**; không thay thế action thành công gốc trong Store. Nếu “0 kết quả” là trạng thái có nghĩa, reducer và giao diện vẫn phải nhận action `searchSucceeded({ courses: [] })`.

## 11. Kiểm thử cả narrowing và hành vi thời gian

### 11.1. Test thuần: giữ đúng loại sự kiện

```ts
import { of, filter, map } from 'rxjs';

it('chỉ lấy danh sách từ sự kiện loaded', () => {
  const events$ = of<CourseEvent>(
    { kind: 'queryChanged', query: 'ang' },
    { kind: 'loaded', query: 'ang', courses: [
      { id: 'c1', title: 'Angular' }
    ] },
    { kind: 'failed', query: 'rx', message: 'Mất kết nối' }
  );

  const received: string[][] = [];
  events$.pipe(
    filter(isCourseLoaded),
    map(event => event.courses.map(course => course.id))
  ).subscribe(ids => received.push(ids));

  expect(received).toEqual([['c1']]);
});
```

TypeScript còn có thể bắt lỗi ở lúc biên dịch:

```ts
import { Observable } from 'rxjs';

const narrowed$: Observable<CourseLoadedEvent> = events$.pipe(
  filter(isCourseLoaded)
);
// Nếu bỏ guard hoặc thay bằng predicate chỉ trả boolean mà không được
// suy luận narrowing, phép gán này có thể không còn hợp lệ.
```

Chú ý: unit test runtime kiểm tra **hàm guard thực sự lọc đúng**; kiểm tra kiểu tĩnh được TypeScript thực hiện khi compile. Hai loại kiểm tra phục vụ hai hợp đồng khác nhau.

### 11.2. Marble test: thời điểm phát không bị dồn lại

```ts
import { TestScheduler } from 'rxjs/testing';
import { filter, map } from 'rxjs';

it('giữ nguyên thời điểm của các loaded event', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const values: Record<string, CourseEvent> = {
      a: { kind: 'queryChanged', query: 'a' },
      b: { kind: 'loaded', query: 'a',
           courses: [{ id: 'c1', title: 'Angular' }] },
      c: { kind: 'failed', query: 'b', message: 'Timeout' },
      d: { kind: 'loaded', query: 'b',
           courses: [{ id: 'c2', title: 'RxJS' }] }
    };

    const events$ = cold<CourseEvent>('a-b-c-d-|', values);
    const ids$ = events$.pipe(
      filter(isCourseLoaded),
      map(event => event.courses[0].id)
    );

    expectObservable(ids$).toBe('--b---d-|', {
      b: 'c1',
      d: 'c2'
    });
  });
});
```

Trong marble syntax, `-` là một frame thời gian ảo, các chữ cái tượng trưng cho giá trị phát, `|` là hoàn tất. Các sự kiện `a` và `c` bị loại; `b` và `d` vẫn được phát tại chính frame của chúng. `filter` không tự tạo khoảng chờ hay đổi lịch phát.

### 11.3. Angular HTTP test: query ngắn phải hủy request cũ

Test này dùng chính `CourseSearchComponent` ở mục 9 và HTTP testing của Angular:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { CourseSearchComponent } from './course-search.component';

it('hủy HTTP cũ khi query mới không đủ hai ký tự', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CourseSearchComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const fixture = TestBed.createComponent(CourseSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  const input = fixture.nativeElement.querySelector('input')
    as HTMLInputElement;

  input.value = 'angular';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  expect(component.state().status).toBe('loading');

  tick(250);
  const oldRequest = http.expectOne(request =>
    request.url === '/api/courses'
    && request.params.get('q') === 'angular'
  );

  input.value = 'a'; // Giá trị ngắn vẫn phải đến switchMap.
  input.dispatchEvent(new Event('input', { bubbles: true }));

  expect(oldRequest.cancelled).toBeTrue();
  expect(component.state()).toEqual({
    status: 'idle',
    courses: []
  });

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
}));
```

Các ca bổ sung cần kiểm tra khi làm ứng dụng thực: query từ 2 ký tự trở lên sau 250 ms mới gửi request; lỗi HTTP chuyển `error` nhưng gõ query mới vẫn hoạt động; không tạo request khi có liên tiếp giá trị chỉ khác dấu cách sau trim; hủy component ngắt subscription; dữ liệu JSON không đúng schema được chuyển thành lỗi nếu dùng lớp kiểm định ở mục 6.

## 12. Các lỗi dễ mắc khi dùng `filter` cùng type guard

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `as LoadedEvent` thay cho guard | Compiler tin nhầm; truy cập thuộc tính thiếu có thể lỗi runtime | Kiểm tra trường phân biệt và dùng `value is LoadedEvent`. |
| Guard trả `true` mà không thật sự kiểm tra | Thu hẹp kiểu sai, dữ liệu không an toàn | Guard phải phản ánh đúng cấu trúc dữ liệu thực. |
| Dùng `filter(Boolean)` để chỉ bỏ null | Bỏ luôn `0`, `false`, `''` hợp lệ | Dùng guard kiểm riêng `null/undefined`. |
| `filter(isPresent)` trên sự kiện reset biểu mẫu | Mất tín hiệu xóa lựa chọn hoặc kết quả cũ | Chuyển reset thành trạng thái `idle` hoặc nhánh xử lý riêng. |
| `filter(query.length >= 2)` trước `switchMap` | Query ngắn không hủy HTTP cũ | Kiểm tra độ dài **bên trong** `switchMap`. |
| Lọc HTTP response sai schema rồi im lặng | Không có `next` và có thể không có trạng thái lỗi | Kiểm định bằng `map`, throw lỗi để error handler xử lý. |
| Coi `filter` là unsubscribe | Nguồn vẫn hoạt động, có thể tiếp tục giữ listener/request | Dùng `AsyncPipe`, `toSignal`, `takeUntilDestroyed` hoặc teardown phù hợp. |
| Dùng `filter` sau side effect mà muốn tránh side effect | Side effect phía trước đã chạy | Đặt guard/filter trước bước tạo side effect, trừ khi tín hiệu cần dùng để hủy. |
| Lọc bỏ action `searchSucceeded([])` trong luồng state | Giao diện không được báo “không có kết quả” | Chỉ lọc ở nhánh tiêu thụ chuyên biệt, để reducer nhận đủ action. |

Một cách tự kiểm tra pipeline trước khi dùng trong sản phẩm: với **mỗi lần phát bị loại**, hãy hỏi “Có tác vụ đang chạy nào cần được hủy hoặc có trạng thái nào cần cập nhật vì sự kiện đó không?”. Nếu câu trả lời là **có**, giá trị đó thường phải đi đến một nhánh điều khiển, thay vì bị chặn hoàn toàn bởi `filter`.

## 13. Bài tập tự luyện

### Bài 1 — Giá trị nào còn lại?

Cho nguồn `of(0, null, 1, '', 2, undefined)`. Dự đoán giá trị phát của `filter(Boolean)` và `filter(isPresent)`. Mẫu nào hợp lý nếu `0` và `''` đều có ý nghĩa nghiệp vụ?

### Bài 2 — Thu hẹp union

Cho:

```ts
type PaymentEvent =
  | { kind: 'started'; orderId: string }
  | { kind: 'completed'; orderId: string; receiptId: string }
  | { kind: 'failed'; orderId: string; reason: string };
```

Viết guard `isCompleted(event): event is ...`, rồi tạo `Observable<string>` chỉ chứa `receiptId` từ `Observable<PaymentEvent>`. Giải thích vì sao `as` đơn thuần không phù hợp.

### Bài 3 — Tìm lỗi hủy request

Người dùng gõ `"angular"`, HTTP A đang chạy, rồi xóa input về `""`. Pipeline:

```ts
query$.pipe(
  filter(query => query.length >= 2),
  switchMap(query => http.get('/api/courses', { params: { q: query } }))
);
```

HTTP A có bị hủy vì query rỗng không? Sửa để query rỗng phát trạng thái `idle`, đồng thời hủy A ngay khi có query mới.

### Bài 4 — Phân biệt lọc sự kiện và xác thực dữ liệu

Một WebSocket có thể phát nhiều kiểu sự kiện; một API HTTP chỉ trả đúng một danh sách khóa học. Khi dữ liệu không hợp lệ, trường hợp nào nên dùng `filter(isCourse)`, trường hợp nào nên ném lỗi khi kiểm định `Course[]`? Giải thích ý nghĩa UX.

### Bài 5 — Kiểm thử

Dùng `TestScheduler` tạo luồng sự kiện `a-b-c-d-|` trong đó `a,c` không phải loaded, `b,d` là loaded. Viết dự đoán output marble. Sau đó viết test Angular chứng minh query rỗng hủy request trước, **ngay cả khi** query rỗng không đủ điều kiện gọi HTTP mới.

### Đáp án gợi ý

1. `filter(Boolean)` chỉ giữ `1, 2`; `filter(isPresent)` giữ `0, 1, '', 2`. Nếu `0` và `''` hợp lệ, dùng guard loại riêng null/undefined.
2. `function isCompleted(e: PaymentEvent): e is Extract<PaymentEvent, { kind: 'completed' }> { return e.kind === 'completed'; }`; sau đó `events$.pipe(filter(isCompleted), map(e => e.receiptId))`. Type assertion không kiểm tra runtime.
3. Không, query rỗng bị filter loại trước `switchMap`; dùng `switchMap(query => query.length < 2 ? of({ status: 'idle', courses: [] }) : http.get(...).pipe(...))` như mục 8.
4. WebSocket có nhiều event không liên quan thì có thể lọc ra những event cần quan tâm; HTTP sai schema của **kết quả bắt buộc** nên báo lỗi thay vì âm thầm hoàn tất không có dữ liệu.
5. Output `--b---d-|`; HTTP test tương tự mục 11.3 cần khẳng định `oldRequest.cancelled === true` và `state().status === 'idle'`.

## Tài liệu tham khảo

- [RxJS — filter](https://rxjs.dev/api/operators/filter): chữ ký, predicate và type guard.
- [RxJS — Operators](https://rxjs.dev/guide/operators): cách ghép toán tử trong `pipe`.
- [TypeScript Handbook — Narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html): type predicate, union và narrowing.
- [Angular — Forms](https://angular.dev/guide/forms/reactive-forms): `FormControl` và `valueChanges`.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `takeUntilDestroyed` và vòng đời.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): request Observable và hủy khi unsubscribe.
- [NgRx — Effects](https://ngrx.io/guide/effects): `Actions`, `ofType` và luồng bất đồng bộ.
