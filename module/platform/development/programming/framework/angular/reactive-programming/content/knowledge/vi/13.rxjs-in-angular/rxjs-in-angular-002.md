# Đặt tên và công khai luồng đọc theo quy ước rõ ràng

Một ứng dụng Angular có thể dùng RxJS `Observable` để truyền dữ liệu bất đồng bộ, Signals để giữ trạng thái đồng bộ và NgRx để quản lý state ở quy mô lớn. Khi codebase phát triển, vấn đề không chỉ là **luồng có phát đúng giá trị không** mà còn là **người đọc biết luồng biểu diễn điều gì, có quyền làm gì với nó và ai chịu trách nhiệm thay đổi trạng thái**.

Hãy nhìn hai cách công khai dữ liệu từ service:

```ts
// Khó xác định ranh giới quyền ghi.
public state = new BehaviorSubject<string>('idle');

// Rõ ràng hơn: chỉ service giữ nguồn ghi, consumer chỉ đọc.
private readonly stateSubject = new BehaviorSubject<string>('idle');
readonly state$ = this.stateSubject.asObservable();
```

Trong cách đầu, component có thể tùy ý gọi `service.state.next('loaded')`, làm trạng thái thay đổi ngoài quy tắc của service. Cách thứ hai hướng người đọc đến một **hợp đồng công khai chỉ đọc**; chỉ service sở hữu thao tác ghi. Quy ước tên `state$` cho biết đây là Observable, còn phần `state` giải thích ý nghĩa của luồng.

Bài học này thuộc chương **RxJS trong Angular** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện bằng Signals, RxJS và NgRx; kết hợp nguồn đồng bộ/bất đồng bộ, quản lý subscription, hủy request cũ và kiểm thử chuyển trạng thái. Trọng tâm ở đây là thiết kế **tên gọi và API công khai** để các lớp giao tiếp rõ ràng, an toàn và dễ kiểm thử.

Sau bài học, bạn có thể:

1. Áp dụng quy ước hậu tố `$` một cách nhất quán cho các thuộc tính chứa Observable.
2. Giữ `Subject`/`BehaviorSubject` có khả năng ghi ở phạm vi `private`, công khai `Observable` qua `asObservable()`.
3. Phân biệt tên **trạng thái**, **sự kiện**, **giá trị dẫn xuất** và **phương thức thực hiện hành động**.
4. Thiết kế API service/facade dễ dùng với `AsyncPipe`, Signals và NgRx.
5. Tránh tạo request hoặc side effect trùng do nhiều subscriber hay tạo lại Observable.
6. Kiểm thử ranh giới đọc/ghi, trạng thái ban đầu, việc hủy yêu cầu cũ và vòng đời subscription.

## 1. Định nghĩa chính xác “luồng đọc công khai”

**Luồng đọc công khai** là một API cho phép lớp khác đăng ký nhận dữ liệu nhưng **không được điều khiển nguồn phát** thông qua API đó. Trong RxJS, `Observable<T>` thể hiện khả năng đọc: `subscribe`, `pipe` và các phép toán trên thông báo. `Subject<T>` còn có khả năng ghi: `next`, `error` và `complete`.

```mermaid
flowchart LR
    A["Component / UI"] -->|"gọi setQuery(query)"| B["Facade / Service"]
    B -->|"next(query)"| C["private querySubject"]
    C -->|"asObservable()"| D["public query$"]
    D --> E["RxJS pipeline"]
    E --> F["public vm$"]
    F -->|"AsyncPipe / toSignal"| A
```

Trong sơ đồ:

- Component **ra lệnh** bằng `setQuery(query)`, không trực tiếp gọi `next`.
- Service **sở hữu nguồn ghi** `querySubject`, có thể kiểm tra hoặc chuẩn hóa dữ liệu trước khi phát.
- Consumer **đọc** `query$` hoặc `vm$` và tự chọn cách trình bày.
- HTTP, timer và những subscription liên quan được tạo/hủy theo vòng đời pipeline, không theo việc component tự sửa Subject.

Đây là **ranh giới API ở cấp TypeScript và kiến trúc**, không phải cơ chế bảo mật. Một consumer cố ý phá kiểu bằng cast có thể vượt qua một số ràng buộc compile-time; mục tiêu chính là làm hợp đồng đúng trở thành cách sử dụng tự nhiên nhất.

### Ba lớp trách nhiệm

| Lớp | Sở hữu điều gì? | Công khai gì? |
| --- | --- | --- |
| Nguồn/cơ chế ghi | `Subject`, `BehaviorSubject`, cập nhật Signal, reducer NgRx | Phương thức hoặc action có nghĩa nghiệp vụ |
| Luồng đọc/dẫn xuất | Observable của state, event, view model | `readonly ...$ : Observable<T>` |
| Consumer/UI | Template, `AsyncPipe`, `toSignal`, selector | Hiển thị hoặc phản ứng có vòng đời rõ ràng |

Với nguồn hoàn toàn chỉ đọc từ bên ngoài (ví dụ Observable trả về bởi `HttpClient.get`), không cần tự tạo Subject trung gian chỉ để rồi gọi `asObservable`. Hãy dùng cơ chế ghi/đọc riêng khi thực sự có trạng thái hoặc sự kiện mà service sở hữu.

## 2. Quy ước tên với hậu tố `$`

Trong cộng đồng RxJS, hậu tố `$` là **quy ước đặt tên**, không phải yêu cầu cú pháp hay cơ chế runtime. Nó cho người đọc biết một **biến hoặc thuộc tính** đang giữ Observable, không phải giá trị đã được trích xuất.

```ts
import { Observable, of } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

// Observable phát danh sách, không phải mảng tại thời điểm hiện tại.
const courses$: Observable<readonly Course[]> = of([]);

// Giá trị đồng bộ là mảng thật, không gắn hậu tố $.
const courses: readonly Course[] = [];
```

Một bảng quy ước có thể áp dụng cho toàn nhóm:

| Ý nghĩa | Tên nên dùng | Kiểu | Lý do |
| --- | --- | --- | --- |
| Dữ liệu từ stream | `courses$` | `Observable<readonly Course[]>` | Phân biệt rõ với `courses` là mảng |
| Trạng thái tải | `loadStatus$` | `Observable<LoadStatus>` | Nêu đúng đại lượng quan sát |
| ID đang được chọn | `selectedCourseId$` | `Observable<string \| null>` | Tên thể hiện giá trị được phát |
| Sự kiện người dùng | `searchRequested$` | `Observable<string>` | Nêu sự kiện, không giả làm state |
| Dữ liệu màn hình tổng hợp | `vm$` hoặc `courseListVm$` | `Observable<CourseListVm>` | Cho thấy dữ liệu phục vụ giao diện |
| Signal đồng bộ | `courseCount` | `Signal<number>` | Không dùng `$` khi không phải Observable |
| Giá trị dẫn xuất Signal | `canSubmit` | `Signal<boolean>` | Đọc bằng `canSubmit()` |
| Giá trị Promise | `coursesPromise` | `Promise<Course[]>` | Không gắn `$` cho một Promise |
| Phương thức thực hiện hành động | `setQuery(query)` | `void` | Động từ cho lệnh ghi |
| Phương thức trả Observable | `searchCourses(query)` | `Observable<Course[]>` | Tên phương thức nêu thao tác; kiểu trả về nêu tính bất đồng bộ |

Không nhất thiết phải gắn `$` vào **mọi phương thức trả Observable**. Nhiều nhóm dùng hậu tố `$` chủ yếu cho **property/variable giữ Observable**, còn phương thức tên động từ như `loadCourses()` hay `searchCourses(query)` vẫn phù hợp khi chữ ký TypeScript đã mô tả `Observable<T>`. Quan trọng là nhất quán trong một codebase.

### Đừng chọn tên quá chung

```ts
// Khó hiểu: data của ai, loading của tác vụ nào?
interface VagueStreams {
  readonly data$: Observable<unknown>;
  readonly state$: Observable<string>;
}

// Rõ nghĩa hơn:
interface ClearStreams {
  readonly availableCourses$: Observable<readonly Course[]>;
  readonly courseLoadStatus$: Observable<'idle' | 'loading' | 'loaded' | 'error'>;
}
```

`state$`, `data$`, `value$` vẫn có thể chấp nhận trong phạm vi nhỏ chỉ có một khái niệm, nhưng ở service nhiều chức năng, tên nên chứa **đối tượng/ngữ cảnh** để giảm chi phí tra cứu.

### Cẩn trọng với hậu tố mơ hồ

Tên như `getItems$()` có thể khiến người đọc không rõ `$` mô tả một **phương thức** hay một **property**. Nếu nhóm đã dùng `$` cho method, hãy có quy ước nhất quán. Trong bài này, dùng `items$` cho property và `getItems(...)` cho method trả Observable để minh họa ranh giới dễ đọc.

## 3. `private Subject` + `public Observable`: mẫu căn bản

Khi service cần **chủ động phát sự kiện**, nó có thể giữ `Subject` riêng và chỉ công khai Observable:

```ts
import { Injectable } from '@angular/core';
import { Observable, Subject } from 'rxjs';

interface SelectionChanged {
  readonly courseId: string;
}

@Injectable({ providedIn: 'root' })
export class CourseSelectionService {
  private readonly selectionSubject = new Subject<SelectionChanged>();

  readonly selectionChanged$: Observable<SelectionChanged> =
    this.selectionSubject.asObservable();

  selectCourse(courseId: string): void {
    const normalizedId = courseId.trim();
    if (!normalizedId) {
      return;
    }

    this.selectionSubject.next({ courseId: normalizedId });
  }
}
```

Một component tiêu thụ:

```ts
import { Component, inject } from '@angular/core';
import { CourseSelectionService } from './course-selection.service';

@Component({
  selector: 'app-selection-example',
  standalone: true,
  template: '',
})
export class ExampleConsumer {
  private readonly selection = inject(CourseSelectionService);

  readonly selectionChanged$ = this.selection.selectionChanged$;

  choose(id: string): void {
    this.selection.selectCourse(id);
  }
}
```

API này tạo ba đảm bảo quan trọng trong cách sử dụng thông thường:

1. Consumer chỉ thấy `Observable<SelectionChanged>`; không có `next`, `error`, `complete` trên kiểu công khai đó.
2. Mọi lần ghi hợp lệ đi qua `selectCourse(...)`, nơi có thể kiểm tra ID, quyền truy cập hoặc điều kiện nghiệp vụ.
3. Service có thể đổi nội bộ từ `Subject` sang một cơ chế khác mà không phải thay toàn bộ consumer, miễn giữ hợp đồng công khai.

**Lưu ý:** `readonly` trên một trường `Subject` **chỉ ngăn gán lại tham chiếu**. Nó **không** ngăn `subject.next(...)`. Vì vậy, đoạn sau **chưa phải API chỉ đọc thực sự**:

```ts
// Không nên công khai:
class UnsafeService {
  readonly selectionSubject = new Subject<string>();
}

// Vẫn gọi được từ ngoài:
const service = new UnsafeService();
service.selectionSubject.next('bypass');
```

Tương tự, chỉ khai báo `readonly value$ = this.valueSubject` vẫn làm lộ chính đối tượng `Subject`. Dùng `asObservable()` để chỉ công khai vai trò Observable và giữ nguồn ghi ở `private`.

### Tại sao `selectionChanged$` là event, không phải state?

`Subject` thông thường **không phát lại lịch sử** cho subscriber đến muộn. Nếu người dùng đã chọn khóa học A trước khi widget mở, widget mới sẽ không tự nhận sự kiện chọn A. Điều này hợp lý cho **thông báo một hành động đã xảy ra**, nhưng không đủ nếu widget cần biết **giá trị đang được chọn**.

Nếu cần giá trị hiện tại, hãy dùng state có thể đọc lại như `BehaviorSubject`, Signal hoặc NgRx Store, tùy phạm vi và yêu cầu.

## 4. Công khai state hiện tại với `BehaviorSubject` nhưng giữ quyền ghi

`BehaviorSubject<T>` có giá trị ban đầu và phát ngay giá trị hiện tại cho subscriber mới **khi còn hoạt động**. Điều này hữu ích với state của một service/facade không sử dụng store trung tâm.

```ts
import { Injectable } from '@angular/core';
import { BehaviorSubject, Observable } from 'rxjs';

type LoadStatus = 'idle' | 'loading' | 'loaded' | 'error';

@Injectable()
export class CourseLoadState {
  private readonly statusSubject = new BehaviorSubject<LoadStatus>('idle');

  readonly status$: Observable<LoadStatus> =
    this.statusSubject.asObservable();

  markLoading(): void {
    this.statusSubject.next('loading');
  }

  markLoaded(): void {
    this.statusSubject.next('loaded');
  }

  markFailed(): void {
    this.statusSubject.next('error');
  }
}
```

`status$` là **góc nhìn đọc**. Lớp bên ngoài không cần biết service đang dùng `BehaviorSubject`, Signal hay cơ chế khác để phát state. Các phương thức `mark...` chỉ minh họa những chuyển đổi hợp lệ; một quy trình phức tạp có thể dùng một phương thức `load()` quản lý toàn bộ trạng thái để ngăn component đánh dấu `loaded` khi chưa thực hiện API.

Đặc điểm cần nhớ:

- `statusSubject.getValue()` hoặc `.value` được sử dụng **nội bộ** khi thật sự cần snapshot đồng bộ.
- `status$` không tự có phương thức `getValue()` vì nó được công khai như `Observable`.
- Subscriber đến sau khi `BehaviorSubject` đã `complete/error` **không được bảo đảm phát lại giá trị hiện tại**. Không dùng `complete()` để đánh dấu một request con xong nếu service còn cần dùng state lâu dài.
- Không gọi `statusSubject.error(...)` để biểu diễn một request HTTP thất bại nếu muốn nhận các thao tác sau. Hãy phát `next('error')` hoặc một state có tag lỗi qua nguồn còn sống.

### State dạng object: tránh mutation

```ts
interface CatalogState {
  readonly status: LoadStatus;
  readonly selectedIds: readonly string[];
}

const stateSubject = new BehaviorSubject<CatalogState>({
  status: 'idle',
  selectedIds: [],
});

function select(id: string): void {
  const previous = stateSubject.value;

  stateSubject.next({
    ...previous,
    selectedIds: [...previous.selectedIds, id],
  });
}
```

Đây là ví dụ độc lập trong phạm vi nội bộ có quyền ghi `stateSubject`. Tạo object mới giữ nguyên ngữ nghĩa snapshot; không sửa trực tiếp `previous.selectedIds.push(id)`. Lập trình theo state bất biến giúp `distinctUntilChanged`, Signals, NgRx và các công cụ kiểm thử dễ phát hiện chuyển đổi hơn.

## 5. Phân biệt tên nguồn ghi, luồng sự kiện và luồng dẫn xuất

Một sự kiện và một trạng thái có thể dùng cùng kiểu TypeScript nhưng khác ý nghĩa. Việc đặt tên phải thể hiện **ngữ nghĩa**, không chỉ kiểu.

```ts
import { BehaviorSubject, Subject, map } from 'rxjs';

const selectedIdSubject = new BehaviorSubject<string | null>(null);
const selectRequestedSubject = new Subject<string>();

const selectedId$ = selectedIdSubject.asObservable();
const selectRequested$ = selectRequestedSubject.asObservable();

const hasSelection$ = selectedId$.pipe(
  map(id => id !== null),
);
```

| Luồng | Bản chất | Người đăng ký muộn kỳ vọng gì? |
| --- | --- | --- |
| `selectRequested$` | **Event**: có yêu cầu chọn | Chỉ sự kiện tương lai, không đọc lại action cũ |
| `selectedId$` | **State**: ID được chọn hiện tại | Nhận ngay giá trị hiện tại nếu nguồn đang hoạt động |
| `hasSelection$` | **Derived state**: có lựa chọn không | Nhận giá trị dẫn xuất theo nguồn state |
| `loadCourses()` | **Command/API call**: tạo công việc tải | Một Observable mới hoặc công việc theo hợp đồng method |

Không nên đặt tên event `selectedId$` nếu nó chỉ phát khi click mà không giữ giá trị hiện tại. Ngược lại, không nên đặt tên state dài hạn `selectClicked$` nếu nguồn thực tế là `BehaviorSubject` giữ lựa chọn được đồng bộ từ URL, API hoặc một thành phần khác.

Với stream phát boolean như `isSaving$`, cần diễn đạt rõ nó là **giá trị trạng thái**. Với stream phát sự kiện như `saveRequested$`, tên dạng quá khứ/requested phù hợp hơn. Tên event như `courseDeleted$` chỉ hợp lý khi phát thông báo xóa đã hoàn tất; nếu mới bắt đầu gửi lệnh, đặt `deleteRequested$` giúp tránh hiểu nhầm.

## 6. Tách command và query theo ranh giới Angular service

Một service dễ bảo trì thường đưa ra hai loại API:

- **Query/read model:** Observable để đọc, ví dụ `readonly courses$`, `readonly vm$`, `readonly errors$`.
- **Command/write operation:** method hoặc action để yêu cầu thay đổi, ví dụ `setQuery(query)`, `refresh()`, `selectCourse(id)`.

```ts
import { Observable } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

interface CatalogVm {
  readonly status: 'idle' | 'loading' | 'loaded' | 'error';
  readonly courses: readonly Course[];
  readonly errorMessage: string | null;
}

interface CatalogPublicApi {
  readonly vm$: Observable<CatalogVm>;
  readonly selectedCourseId$: Observable<string | null>;

  setQuery(query: string): void;
  selectCourse(id: string | null): void;
  refresh(): void;
}
```

Ví dụ trên là **hợp đồng minh họa**; một implementation có thể dùng RxJS, Signals hoặc NgRx bên trong. Các consumer cần biết **tên luồng** và **các lệnh hợp lệ**, không cần quyền `.next()` vào Subject.

Với dữ liệu đến từ API trực tiếp, phương thức **trả Observable** cũng là một query hợp lệ:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  searchCourses(query: string): Observable<readonly Course[]> {
    return this.http.get<readonly Course[]>('/api/courses', {
      params: { q: query },
    });
  }
}
```

`searchCourses(query)` là một **factory của Observable lạnh**: mỗi lần đăng ký thông thường tạo một request HTTP. Không nên gắn hậu tố `$` cho method chỉ vì nó trả Observable nếu nhóm đã chọn hậu tố chủ yếu cho property. Mặt khác, tên method cần hàm ý liệu nó **trả một công việc** hay **đã tự subscribe và tạo side effect**.

### Tránh lạm dụng `subscribe()` trong service API

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';

@Injectable()
class FragileCourseService {
  private readonly http = inject(HttpClient);

  // API khó tái sử dụng: tự subscribe, không trả quyền hủy cho caller.
  loadCourses(): void {
    this.http.get('/api/courses').subscribe({
      next: response => console.log('Đã tải:', response),
      error: err => console.error('Lỗi:', err),
    });
  }
}
```

Có những trường hợp service/facade **cần sở hữu** subscription để cập nhật state chung; tuy nhiên, đó phải là quyết định rõ ràng về vòng đời và xử lý lỗi. Với service chỉ bọc HTTP, trả `Observable<T>` cho caller thường giúp compose, cancel và test tốt hơn. Với facade sở hữu một pipeline dài hạn, có thể chủ động subscribe **một lần** và công khai state đọc; đừng tạo subscriber ngoài ý muốn ở mỗi method.

## 7. Ví dụ Angular đầy đủ: private query, public vm$, một luồng cho UI

Ví dụ này kết hợp ba ý chính: **(1)** dùng `BehaviorSubject` riêng để giữ truy vấn hiện tại, **(2)** công khai các Observable đọc có tên rõ ràng, **(3)** dùng `switchMap` để request mới thay request cũ và đưa lỗi thành state, không làm chết luồng tìm kiếm.

Các endpoint là minh họa; ứng dụng cần cung cấp `HttpClient` bằng `provideHttpClient()`.

### 7.1. Facade sở hữu quyền ghi và pipeline

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  BehaviorSubject, Observable, catchError, concat,
  distinctUntilChanged, map, of, shareReplay, switchMap,
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type CatalogVm =
  | { readonly status: 'idle'; readonly courses: readonly Course[]; readonly error: null }
  | { readonly status: 'loading'; readonly courses: readonly Course[]; readonly error: null }
  | { readonly status: 'loaded'; readonly courses: readonly Course[]; readonly error: null }
  | { readonly status: 'error'; readonly courses: readonly Course[]; readonly error: string };

@Injectable()
export class CatalogFacade {
  private readonly http = inject(HttpClient);

  private readonly querySubject = new BehaviorSubject<string>('');

  // Công khai luồng ĐỌC; không lộ querySubject.next(...).
  readonly query$: Observable<string> = this.querySubject.asObservable();

  readonly vm$: Observable<CatalogVm> = this.query$.pipe(
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (!query) {
        return of<CatalogVm>({
          status: 'idle',
          courses: [],
          error: null,
        });
      }

      return concat(
        of<CatalogVm>({
          status: 'loading',
          courses: [],
          error: null,
        }),
        this.http.get<readonly Course[]>('/api/courses', {
          params: { q: query },
        }).pipe(
          map((courses): CatalogVm => ({
            status: 'loaded',
            courses,
            error: null,
          })),
          // Phục hồi tại request con; query$ vẫn nhận giá trị mới.
          catchError(() => of<CatalogVm>({
            status: 'error',
            courses: [],
            error: 'Không tải được khóa học',
          })),
        ),
      );
    }),
    // Chia sẻ một pipeline cho các consumer của cùng facade.
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  setQuery(query: string): void {
    this.querySubject.next(query.trim());
  }
}
```

Ở đây:

- `querySubject` là chi tiết nội bộ có quyền ghi.
- `query$` cho phép theo dõi giá trị truy vấn mới nhất, không có quyền gọi `next`.
- `vm$` là một read model được dẫn xuất từ `query$`, bao gồm state `idle/loading/loaded/error`.
- `setQuery()` là command công khai duy nhất để đổi query.
- `shareReplay` **sau toàn bộ pipeline** giúp nhiều consumer cùng dùng một nhánh HTTP đang hoạt động; `refCount: true` dọn upstream khi consumer cuối rời trong lúc nguồn chưa hoàn tất.
- Do `querySubject` là `BehaviorSubject`, nếu pipeline đã bị tháo và có subscriber mới, subscription mới có thể bắt đầu từ truy vấn hiện tại thay vì bỏ lỡ toàn bộ trạng thái.

`CatalogFacade` ở đây dùng `@Injectable()` để có thể được cung cấp theo **vòng đời component**. Nếu cung cấp ở `root`, cần cân nhắc liệu bộ lọc và cache nên tồn tại lâu như toàn ứng dụng hay chỉ một màn hình.

### 7.2. Component chỉ gọi command và đọc Observable

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { CatalogFacade } from './catalog.facade';

@Component({
  selector: 'app-course-list',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  providers: [CatalogFacade],
  template: `
    <label for="query">Từ khóa</label>
    <input id="query" [formControl]="queryControl" />

    @if (vm$ | async; as vm) {
      @if (vm.status === 'loading') {
        <p>Đang tải...</p>
      }
      @if (vm.status === 'error') {
        <p role="alert">{{ vm.error }}</p>
      }
      <p>Số kết quả: {{ vm.courses.length }}</p>
      <ul>
        @for (course of vm.courses; track course.id) {
          <li>{{ course.title }}</li>
        }
      </ul>
    }
  `,
})
export class CourseListComponent {
  private readonly facade = inject(CatalogFacade);

  readonly queryControl = new FormControl('', { nonNullable: true });

  // Property Observable công khai cho template.
  readonly vm$ = this.facade.vm$;

  constructor() {
    // Đây là subscription cho COMMAND bridge (FormControl → facade),
    // không phải subscription để render; phải có vòng đời rõ ràng.
    this.queryControl.valueChanges.pipe(
      takeUntilDestroyed(),
    ).subscribe(query => this.facade.setQuery(query));
  }
}
```

Đây là một mô hình chủ đích: component **không** giữ tham chiếu `querySubject`, và template đọc một `vm$` thông qua `AsyncPipe`. Chúng ta chỉ tự subscribe một nơi để chuyển các thay đổi của form thành command. `takeUntilDestroyed()` trong constructor có injection context thích hợp để Angular dọn subscription khi component bị hủy.

Khi một từ khóa mới đến, `switchMap` hủy subscription HTTP cũ. Một lỗi request trở thành state `error` trong **inner**, không kết thúc `query$`. Nếu nhiều nơi cùng đọc `vm$` của **cùng instance facade**, chúng chia sẻ pipeline; nếu tạo nhiều instance facade khác nhau, đó là các scope trạng thái khác nhau.

### Tại sao không công khai `querySubject` để component gọi `next`?

Vì component không nên quyết định những chi tiết như chuẩn hóa query, hủy request cũ hay điều kiện ghi hợp lệ. Nếu mai sau muốn chặn từ khóa quá dài hoặc bổ sung logging theo action, `setQuery()` là một điểm thay đổi duy nhất.

## 8. `readonly` và `Observable<T>` chưa giải quyết mọi vấn đề vòng đời

API đọc/ghi rõ ràng là điều kiện **cần**, nhưng chưa đủ để tránh rò rỉ subscription hoặc gọi HTTP trùng.

```ts
const courses$ = http.get('/api/courses');

// Hai subscribe độc lập vào Observable HTTP lạnh thường tạo HAI request.
courses$.subscribe();
courses$.subscribe();
```

Tương tự, một phương thức tạo mới Observable ở mỗi lần gọi sẽ tạo những pipeline riêng:

```ts
function loadCourses() {
  return http.get('/api/courses').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}

const widgetA$ = loadCourses();
const widgetB$ = loadCourses();
// Hai Observable khác nhau; mỗi cái có điểm share riêng.
```

Nếu thực sự cần một request chung, phải lưu **một instance Observable** tại owner phù hợp và cho các consumer dùng chung, hoặc thiết kế cache với khóa/TTL/invalidation rõ ràng.

### `shareReplay` dùng ở đâu?

```ts
const sharedCourses$ = http.get<readonly Course[]>('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Trong ví dụ này, những subscriber đồng thời chia sẻ upstream. Subscriber muộn sau khi HTTP **complete thành công** có thể nhận lại giá trị cache. Nhưng nếu mọi subscriber rời trước khi request xong, với `refCount: true`, upstream bị tháo và lần đăng ký sau có thể tạo request mới.

Không mặc định dùng `shareReplay` cho mọi API:

- Với luồng cần kết quả mới theo mỗi lượt tìm kiếm, cache vô thời hạn dễ giữ dữ liệu cũ.
- Với stream dài hạn, buffer và `refCount` ảnh hưởng việc giữ/hủy subscription.
- Với nguồn có nhiều lượt subscribe và side effect, vị trí `tap` trước/sau điểm multicast quyết định log theo producer hay theo consumer.

**Tên rõ ràng** và **vòng đời rõ ràng** phải đi cùng nhau. Một `vm$` public giúp người đọc biết đó là stream; cấu hình chia sẻ/hủy giúp hệ thống thực thi đúng ý nghĩa của stream đó.

## 9. Kết hợp Signals: không gắn `$` cho signal, đặt tên hai API tường minh

Angular Signal là một primitive giữ giá trị đồng bộ; giá trị được đọc bằng lời gọi hàm, ví dụ `count()`. Observable là chuỗi thông báo và được đọc qua subscription hoặc cơ chế interop. Không nên dùng `$` cho Signal vì hai API có ngữ nghĩa khác nhau.

```ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class CounterState {
  private readonly countWritable = signal(0);

  readonly count = this.countWritable.asReadonly();
  readonly doubleCount = computed(() => this.count() * 2);

  increment(): void {
    this.countWritable.update(value => value + 1);
  }
}
```

Ở đây `count` và `doubleCount` là **Signal**, không phải `Observable`. `countWritable` giữ quyền ghi, còn `count` đọc từ ngoài; `increment()` là command công khai.

### Chuyển Signal sang Observable có tên khác

```ts
import { Injectable, inject } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Injectable({ providedIn: 'root' })
export class CounterFacade {
  private readonly state = inject(CounterState);

  readonly count = this.state.count;             // Signal<number>
  readonly count$ = toObservable(this.count);    // Observable<number>
}
```

`toObservable(...)` phải chạy trong injection context thích hợp hoặc được truyền `Injector` theo API. Nó cho phép các pipeline RxJS đọc giá trị Signal, nhưng **không cam kết mỗi lần `.set()` đồng bộ sẽ trở thành một `next` riêng biệt**: các thay đổi nhanh có thể được gộp theo quá trình ổn định của Signal. Nếu mục tiêu là ghi nhận từng action, dùng luồng event/action tại ranh giới hành động.

### Chuyển Observable sang Signal cũng không dùng `$`

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-counter',
  standalone: true,
  template: `<p>{{ count() }}</p>`,
})
export class CounterComponent {
  private readonly facade = inject(CounterFacade);

  readonly count = toSignal(this.facade.count$, {
    initialValue: 0,
  });
}
```

`toSignal` tạo subscription vào Observable và quản lý cleanup theo injection context của component (trừ khi cấu hình vòng đời thủ công). Hãy tạo Signal **một lần** ở vị trí sở hữu phù hợp; đừng gọi `toSignal(...)` trong template hoặc các hàm lặp lại để tránh tạo nhiều subscription không cần thiết.

Nếu Observable đã luôn phát đồng bộ khi subscribe (ví dụ một số BehaviorSubject), có thể cân nhắc tùy chọn `requireSync: true`; cần hiểu và bảo đảm hợp đồng này trước khi sử dụng. Với HTTP Observable, thường phải có `initialValue` hoặc chấp nhận trạng thái `undefined` trước kết quả đầu tiên.

## 10. Tích hợp NgRx: selector đọc, action ghi, Effect xử lý bất đồng bộ

Trong NgRx, ranh giới đọc/ghi được thiết kế qua Store:

- **Action** diễn đạt điều gì đã xảy ra hoặc được yêu cầu.
- **Reducer** tính state mới từ state hiện tại và action; không làm side effect.
- **Selector** trả giá trị dẫn xuất từ Store.
- **Effect** lắng nghe action để thực hiện công việc bất đồng bộ và phát action kết quả.

Ví dụ kiểu sử dụng trong component:

```ts
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';

// Các selector/action này thuộc feature và được định nghĩa riêng.
import {
  selectCourses,
  selectCourseLoadStatus,
} from './catalog.selectors';
import { catalogActions } from './catalog.actions';

@Component({
  selector: 'app-ngrx-catalog',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (loadStatus$ | async; as status) {
      <p>Trạng thái: {{ status }}</p>
    }
    @if (courses$ | async; as courses) {
      <p>Số khóa học: {{ courses.length }}</p>
    }
    <button (click)="reload()">Tải lại</button>
  `,
})
export class NgRxCatalogComponent {
  private readonly store = inject(Store);

  readonly courses$ = this.store.select(selectCourses);
  readonly loadStatus$ = this.store.select(selectCourseLoadStatus);

  reload(): void {
    this.store.dispatch(catalogActions.loadRequested());
  }
}
```

Ở đây tên selector dạng `selectCourses` là **hàm chọn state**, không phải chính Observable. Kết quả `store.select(selectCourses)` được đặt tên `courses$` để cho biết property giữ Observable. Component không tạo `BehaviorSubject` bản sao của Store rồi cập nhật thủ công mỗi khi selector đổi.

Nếu ứng dụng sử dụng Signal Store hoặc API đọc Signal từ Store, các Signal công khai không cần `$`. Cần thống nhất quy ước ở cấp **kiểu trả về**, không gắn `$` cứng cho mọi thứ liên quan đến NgRx.

Một số NgRx Effect được đặt tên `loadCourses$` theo truyền thống vì chúng được tạo từ một luồng action. Đây là **quy ước cục bộ trong lớp Effect**, không có nghĩa Effect đó là API read model để component subscribe. Phân biệt **stream nội bộ của cơ chế Effect** với **stream dữ liệu công khai** của UI.

## 11. Đặt tên trạng thái lỗi, hoàn thành và sự kiện hủy

Khi dùng RxJS trong Angular, tên có thể giúp tránh nhầm giữa **thông báo terminal của Observable** và **trạng thái nghiệp vụ**.

| Tên/kiểu | Ý nghĩa cần diễn đạt | Cảnh báo |
| --- | --- | --- |
| `loadStatus$: Observable<LoadStatus>` | Trạng thái nghiệp vụ `idle/loading/loaded/error` | Một request lỗi không cần làm `loadStatus$` tự phát `error()` |
| `loadFailed$: Observable<LoadFailure>` | Sự kiện một lượt tải thất bại | Không phải một Subject terminal error |
| `isLoading$: Observable<boolean>` | Boolean dẫn xuất cho UI | Không nên là Subject thứ hai được cập nhật thủ công nếu đã có status |
| `searchRequested$: Observable<string>` | Sự kiện người dùng yêu cầu tìm | Không mặc định có dữ liệu truy vấn mới nhất cho subscriber muộn |
| `vm$: Observable<ViewModel>` | Tổng hợp trạng thái hiển thị | Nên thể hiện rõ `loading/error/empty` bằng dữ liệu |
| `destroyed$` | Có thể là tên notifier lifecycle trong code cũ | Đừng nhầm notifier này với API state public cho UI |

Ví dụ **lỗi nghiệp vụ là dữ liệu**:

```ts
import { Observable } from 'rxjs';

type Result<T> =
  | { readonly kind: 'success'; readonly data: T }
  | { readonly kind: 'failure'; readonly message: string };

interface CatalogResultApi {
  readonly result$: Observable<Result<readonly Course[]>>;
}
```

Khi một lần HTTP thất bại, service có thể phát `{ kind: 'failure', ... }` qua `next` mà vẫn giữ luồng sự kiện dài hạn. Nếu muốn báo lỗi terminal của **toàn bộ nguồn**, khi ấy mới phát qua kênh `error` và chấp nhận mọi subscriber của luồng đó kết thúc.

### Đặt tên hủy theo hợp đồng

`cancelSearch()` là command; `searchCancelled$` là event có ý nghĩa nghiệp vụ nếu ứng dụng thực sự cần phát một event đó. Việc `switchMap` tự động hủy inner subscription **không mặc nhiên tạo event `searchCancelled$`**. Nếu cần analytics hủy, phải có cơ chế ghi nhận lifecycle riêng và tránh nhầm `finalize` (chạy cả complete/error) với sự kiện hủy.

## 12. Kiểm thử hợp đồng đọc/ghi và vòng đời

Đặt tên và thiết kế API nên đi cùng kiểm thử, vì chỉ nhìn một luồng có hậu tố `$` chưa chứng minh nó **chỉ đọc**, **có trạng thái ban đầu** hoặc **được hủy đúng cách**.

### 12.1. Kiểm thử chỉ command có thể đổi state

```ts
import { BehaviorSubject, Observable } from 'rxjs';

class CounterStore {
  private readonly countSubject = new BehaviorSubject<number>(0);

  readonly count$: Observable<number> =
    this.countSubject.asObservable();

  increment(): void {
    this.countSubject.next(this.countSubject.value + 1);
  }
}

it('consumer chỉ đọc và thay đổi state qua command', () => {
  const store = new CounterStore();
  const values: number[] = [];

  // Biến view này có kiểu Observable, không có method next().
  const view: Observable<number> = store.count$;
  const subscription = view.subscribe(value => values.push(value));

  store.increment();
  store.increment();

  expect(values).toEqual([0, 1, 2]);
  subscription.unsubscribe();
});

// view.next(123); // TypeScript báo lỗi: Observable<number> không có next().
```

Dòng chú thích cuối là **kiểm tra kiểu khi biên dịch**, không phải assertion runtime. Nếu muốn đảm bảo API không lộ `Subject`, hãy review kiểu `public` và phép truy cập từ các module consumer; điều đó có giá trị hơn việc chỉ so khớp một chuỗi tên.

### 12.2. Kiểm tra nhiều subscriber không tự tạo nhiều upstream khi đã share

```ts
import { defer, of, shareReplay, tap } from 'rxjs';

it('hai consumer dùng chung một producer và log upstream một lần', () => {
  let producerStarts = 0;
  let upstreamLogs = 0;

  const shared$ = defer(() => {
    producerStarts++;
    return of(['Angular', 'RxJS']);
  }).pipe(
    tap(() => upstreamLogs++),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const list: string[][] = [];
  const counts: number[] = [];

  shared$.subscribe(items => list.push(items));
  shared$.subscribe(items => counts.push(items.length));

  expect(list).toEqual([['Angular', 'RxJS']]);
  expect(counts).toEqual([2]);
  expect(producerStarts).toBe(1);
  expect(upstreamLogs).toBe(1);
});
```

Với `of(...)`, producer hoàn thành đồng bộ và `shareReplay` lưu kết quả cho consumer tiếp theo. Nếu nguồn là HTTP còn đang chạy, hai subscriber đồng thời chia sẻ upstream; nếu tất cả hủy trước khi request xong, lần đăng ký mới có thể tạo request mới. Test nên phản ánh đúng các đường đời này.

### 12.3. Kiểm tra luồng tìm kiếm vẫn nhận truy vấn sau lỗi

Để kiểm tra facade kiểu `CatalogFacade`, sử dụng `TestBed` với `provideHttpClient()` và `provideHttpClientTesting()`, đăng ký **một lần** vào `vm$`, rồi:

1. `facade.setQuery('a')` và chờ `HttpTestingController.expectOne(...)`.
2. Gửi HTTP lỗi qua `request.flush(..., { status: 500, statusText: 'Server Error' })`.
3. Xác nhận `vm$` phát trạng thái `error`, nhưng subscription vẫn hoạt động.
4. `facade.setQuery('angular')`, xác nhận request mới được tạo.
5. `flush` thành công cho request mới, rồi xác nhận `vm$` phát `loaded`.
6. Hủy subscription, xác minh không còn HTTP request treo.

Các assertion này chứng minh **góc nhìn đọc** có thể chuyển trạng thái qua command mà không biến lỗi một request thành terminal error của cả luồng.

### 12.4. Kiểm tra teardown thay vì chỉ kết quả cuối

Một `vm$` có thể hiển thị đúng dữ liệu nhưng vẫn giữ HTTP request cũ. Nếu yêu cầu “truy vấn mới hủy request cũ”, trong `HttpTestingController` phải xác nhận `requestA.cancelled === true` sau khi `setQuery` cho request B. Với luồng kiểm thử bằng `TestScheduler`, dùng `expectSubscriptions` để xác định thời điểm inner A bị unsubscribe. Khi component bị hủy, kiểm tra cleanup của `AsyncPipe` hoặc `takeUntilDestroyed` theo vòng đời chủ sở hữu.

**Kết luận kiểm thử:** hậu tố `$` và `asObservable()` xác định hợp đồng **đọc/ghi**; `shareReplay`, `switchMap`, `AsyncPipe`, `takeUntilDestroyed` và các bài test teardown xác định hợp đồng **thực thi/vòng đời**.

## 13. Những lỗi đặt tên và công khai stream thường gặp

| Vấn đề | Rủi ro | Cách sửa |
| --- | --- | --- |
| `public readonly stateSubject = new BehaviorSubject(...)` | Bên ngoài vẫn gọi được `next`/`complete` | Đặt Subject `private`; public `.asObservable()` |
| Công khai `readonly state$ = stateSubject` | `readonly` không xóa API ghi của Subject | `readonly state$ = stateSubject.asObservable()` |
| Biến Observable tên `courses` | Dễ nhầm với mảng dữ liệu hiện tại | Dùng `courses$`; đặt `courses` cho mảng/giá trị |
| Signal tên `courses$` | Nhầm API `courses()` với Observable/AsyncPipe | Dùng tên Signal không có `$` |
| Stream event tên như state hiện tại | Consumer muộn mong có giá trị đang chọn | Dùng tên event và cơ chế replay/state phù hợp |
| Lưu nhiều bản sao `isLoadingSubject`, `statusSubject` | State dễ không nhất quán | Dẫn xuất `isLoading$` từ `status$` hoặc `computed` |
| Method `getData()` vừa tự subscribe vừa sửa state | Side effect khó hủy và test | Tách factory Observable, command và owner subscription |
| Gọi API HTTP ở hai component và tưởng share tự động | Tạo nhiều request | Dùng một Observable/facade đã chia sẻ ở đúng scope |
| `shareReplay` được tạo lại trong từng method call | Các consumer vẫn có pipeline riêng | Lưu stream chung hoặc thiết kế cache hợp lý |
| Gọi `.complete()` trên Subject state khi một request xong | Mọi subscriber mới không còn đọc state như mong đợi | Phát trạng thái `loaded`, chỉ complete khi nguồn thật sự kết thúc |
| Dùng `$` như một dấu hiệu “async” cho mọi kiểu | Promise, Signal và Observable bị trộn | Đặt tên theo API/kind thực tế |
| Tên `error$` mà không phân biệt event/state | Không rõ “request vừa lỗi” hay “đang ở trạng thái lỗi” | Dùng `loadFailed$`, `loadErrorMessage$`, `loadStatus$` phù hợp |
| `subscribe()` trong getter/template method | Có thể tạo nhiều subscription khi render | Dùng `AsyncPipe`, `toSignal` hoặc subscription một lần có cleanup |
| Expose Subject để component tiện “reset” | Logic ghi lan ra nhiều nơi, khó kiểm thử | Công khai `reset()`/`clearSelection()` theo nghiệp vụ |
| Không có vòng đời cho manual subscription | Rò rỉ timer, listener hoặc HTTP | `takeUntilDestroyed`/teardown rõ ràng |

### Checklist review trước khi merge

- [ ] Mỗi property Observable công khai có hậu tố `$` theo quy ước của nhóm.
- [ ] Tên nêu rõ **state**, **event** hay **derived view model**.
- [ ] Mọi nguồn ghi có phạm vi `private` hoặc được quản lý bởi Store/Signal thích hợp.
- [ ] API công khai chỉ đọc **không lộ** `next/error/complete`.
- [ ] Command có tên động từ và là đường ghi hợp lệ duy nhất từ consumer.
- [ ] Observable HTTP lạnh có owner/chính sách chia sẻ phù hợp; không subscribe ngẫu nhiên nhiều nơi.
- [ ] Signal không mang hậu tố `$`; việc chuyển qua `toObservable`/`toSignal` có tên rõ ràng.
- [ ] Lỗi request được biểu diễn thành state khi luồng cần tiếp tục hoạt động.
- [ ] Mọi manual subscription có teardown; template ưu tiên `AsyncPipe`.
- [ ] Test xác minh dữ liệu, quyền ghi và cancellation ở những ranh giới quan trọng.

## 14. Bài tập thực hành: chuẩn hóa API của một catalog

Bạn đang review một service Angular có các chức năng: lọc khóa học theo từ khóa, chọn khóa học và tải danh sách từ API. Thiết kế cũ:

```ts
import { HttpClient } from '@angular/common/http';
import { BehaviorSubject, Subject } from 'rxjs';

class CatalogOldService {
  public currentQuery = new BehaviorSubject('');
  public clicks = new Subject<string>();
  public loading = new BehaviorSubject(false);

  constructor(private http: HttpClient) {}

  getItems() {
    return this.http.get('/api/courses');
  }
}
```

Vấn đề: component có thể gọi `currentQuery.next(...)`, `clicks.complete()` hoặc `loading.next(false)`; tên `getItems()` và `clicks` chưa diễn đạt domain; các lần subscribe HTTP có thể tạo request riêng.

**Yêu cầu:**

1. Đề xuất tên mới cho ba nguồn `currentQuery`, `clicks`, `loading`; phân biệt chúng là **state** hay **event**.
2. Chuyển `BehaviorSubject`/`Subject` thành `private` và công khai `query$`, `courseSelected$`, `loading$` hoặc các tên phù hợp thông qua `.asObservable()`.
3. Thiết kế ít nhất hai command rõ nghĩa, chẳng hạn `setQuery(query)` và `selectCourse(id)`.
4. Nếu `loading$` luôn có thể tính từ `loadStatus$`, giải thích vì sao không cần giữ một Subject writable riêng cho nó.
5. Viết method `searchCourses(query): Observable<readonly Course[]>` và giải thích tại sao nó **không mặc nhiên là stream chia sẻ**.
6. Đề xuất một `vm$` gồm `status`, `courses` và `error`, trong đó `switchMap` hủy request cũ; `catchError` ở nhánh HTTP giữ luồng query sống.
7. Trong một component dùng Signals, bạn sẽ đặt tên thế nào cho `Signal<number>` và `Observable<number>` cùng biểu diễn số lượng?
8. Viết hai kiểm thử: (a) query đầu tiên phát đúng trạng thái ban đầu; (b) lỗi API không làm subscription công khai kết thúc và lần tìm sau vẫn hoạt động.
9. Nếu hai widget dùng chung request, bạn sẽ đặt điểm `shareReplay` ở đâu và kiểm tra điều gì để không tạo request/log trùng?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `querySubject`/`query$` biểu diễn state; `courseSelectedSubject`/`courseSelected$` có thể là event; `loadStatusSubject`/`loadStatus$` biểu diễn state tải. Nếu cần **ID đang chọn**, dùng một state như `selectedCourseId$`.
2. `private readonly querySubject = new BehaviorSubject('')`; `readonly query$ = this.querySubject.asObservable()`. Không expose chính Subject.
3. `setQuery(query)` chuẩn hóa và `next` bên trong; `selectCourse(id)` phát sự kiện qua Subject riêng.
4. Dẫn xuất `isLoading$ = loadStatus$.pipe(map(status => status === 'loading'))`; một nguồn state hạn chế sai lệch.
5. HTTP Observable lạnh có thể tạo request khi mỗi subscriber đăng ký. Muốn share cần một instance stream được sở hữu chung hoặc cache phù hợp.
6. `query$.pipe(distinctUntilChanged(), switchMap(query => concat(of(loading), http.get(...).pipe(map(loaded), catchError(() => of(error))))), shareReplay(...))`.
7. Signal đặt `courseCount`, Observable đặt `courseCount$`. `computed` hoặc `map` tính toán theo từng kiểu, không sao chép state bằng cập nhật tay.
8. Test `BehaviorSubject` phát query ban đầu cho subscriber mới; dùng HTTP testing kiểm tra `500 → error state → query mới → loaded`, subscription không bị đóng bởi lỗi đầu.
9. Đặt `shareReplay` sau pipeline có HTTP, trước các consumer cùng scope. Kiểm tra số lượt `HttpTestingController` thấy request, trạng thái `cancelled` khi hủy và xử lý subscriber muộn.

</details>

## Ghi nhớ

**Tên tốt là một phần của hợp đồng API phản ứng.** Hậu tố `$` giúp nhận diện Observable; tên phần còn lại phải nói rõ state, event hay view model. Giữ Subject/BehaviorSubject có quyền ghi ở `private`, công khai luồng đọc bằng `asObservable()` và đưa thao tác thay đổi qua command/action rõ nghĩa. Với Signals không dùng `$`; với NgRx dùng selector cho đọc và action cho ghi. Trong Angular, kết hợp API đọc/ghi chặt chẽ với `AsyncPipe`, `switchMap`, `shareReplay`, `takeUntilDestroyed` và kiểm thử vòng đời để consumer có thể dùng luồng mà không vô tình tạo side effect hoặc subscription ngoài ý muốn.
