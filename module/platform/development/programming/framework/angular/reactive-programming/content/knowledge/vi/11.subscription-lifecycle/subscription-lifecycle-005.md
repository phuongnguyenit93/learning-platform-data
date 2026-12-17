# Mẫu `takeUntil` với notifier khi cần hỗ trợ cấu trúc có sẵn

## Mục tiêu bài học

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, quản lý vòng đời subscription là nền tảng để tổ chức trạng thái và luồng sự kiện với **RxJS, Signals và NgRx**. Một trang Angular có thể cùng lúc lắng nghe `FormControl.valueChanges`, sự kiện DOM, router, timer và HTTP. Khi component không còn hiển thị, những công việc không còn cần thiết phải được ngắt đúng chỗ: ngừng nhận sự kiện, hủy các request cũ thuộc subscription và tránh cập nhật trạng thái của một màn hình đã bị phá hủy.

Bài thuộc chương **Vòng đời đăng ký**, tập trung vào **mẫu `takeUntil` với notifier** — đặc biệt hữu ích khi bảo trì codebase Angular đã có `destroy$`, một lớp nền dùng chung hoặc cấu trúc vòng đời cũ. Mục tiêu không phải thay tất cả code mới bằng `Subject` thủ công: trong Angular hiện đại, `takeUntilDestroyed`, `AsyncPipe` và `toSignal` thường ít boilerplate hơn.

Sau bài học, bạn có thể:

1. Giải thích chính xác vì sao `takeUntil(notifier$)` ngừng nguồn khi notifier **phát một giá trị**; phân biệt việc notifier `next`, `complete` và `error`.
2. Viết mẫu `private readonly destroy$ = new Subject<void>()` cùng `ngOnDestroy` đúng thứ tự.
3. Biết cách đặt `takeUntil` trong pipeline có `switchMap`, `mergeMap` hoặc `concatMap` để tránh bỏ sót inner subscription.
4. Phân biệt **unsubscribe ở client**, **complete của luồng**, **hủy HTTP** và **hoàn tác side effect ở server**.
5. Chọn giữa `takeUntil`, `takeUntilDestroyed`, `AsyncPipe` và `toSignal` theo ngữ cảnh Angular.
6. Viết kiểm thử để xác nhận listener, timer và công việc bất đồng bộ được dọn khi component bị hủy.

## 1. Subscription có vòng đời riêng với Observable

Một **Observable** mô tả cách tạo và truyền dữ liệu. Khi `subscribe`, một **Subscription** được hình thành, sở hữu quá trình theo dõi và các công việc teardown.

```ts
import { interval } from 'rxjs';

const ticks$ = interval(1000);

// Bắt đầu đăng ký; interval phát mỗi giây.
const subscription = ticks$.subscribe(value => console.log(value));

// Khi không còn cần luồng này:
subscription.unsubscribe();
```

Với `interval`, nguồn không tự hoàn tất; nếu quên unsubscribe, callback có thể chạy sau khi màn hình bị hủy. Với `fromEvent`, một subscription thường gắn listener DOM; khi teardown, listener tương ứng được tháo. Với `HttpClient.get`, subscription thường chỉ nhận một phản hồi rồi hoàn tất, nhưng một request chậm có thể vẫn đang chờ khi người dùng đổi trang.

Có ba khái niệm thường bị trộn lẫn:

| Tình huống | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| Nguồn `complete()` | Nguồn đã kết thúc bình thường | Subscription tới nguồn được kết thúc, teardown chạy |
| Nguồn `error(err)` | Nguồn kết thúc bằng lỗi | Subscription kết thúc, teardown chạy |
| Subscriber `unsubscribe()` | Bên tiêu thụ không còn muốn nhận dữ liệu | Teardown chạy; **không phải** một thông báo `complete` gửi từ nguồn |

Các toán tử có thể chủ động tạo `complete` ở **phía downstream** khi một điều kiện được đáp ứng. `takeUntil` là một ví dụ: khi notifier phát, kết quả của `takeUntil` hoàn tất và unsubscribe subscription tới nguồn. **Điều đó không đồng nghĩa chính nguồn đã gọi `complete()`**.

```mermaid
flowchart LR
    S["Nguồn: input / timer / HTTP"] --> P["pipe(..., takeUntil(destroy$))"]
    P --> U["Subscriber cập nhật UI"]
    D["ngOnDestroy"] --> N["destroy$.next()"]
    N --> P
    P -. "unsubscribe upstream" .-> S
    P -. "complete downstream" .-> U
```

## 2. Cơ chế của `takeUntil(notifier$)`

`takeUntil` nhận một Observable thứ hai gọi là **notifier**. Nó chuyển tiếp các giá trị từ nguồn cho đến khi notifier phát **một thông báo `next`**; khi đó downstream hoàn tất và subscription tới nguồn được hủy.

```ts
import { Subject, interval, takeUntil } from 'rxjs';

const stop$ = new Subject<void>();
const ticks$ = interval(1000).pipe(
  takeUntil(stop$)
);

const subscription = ticks$.subscribe({
  next: value => console.log('Tick:', value),
  complete: () => console.log('Đã dừng theo notifier')
});

// Khi người dùng đóng màn hình hoặc một tác vụ kết thúc:
stop$.next();      // Kích hoạt takeUntil.
stop$.complete();  // Dọn notifier, không phải bước kích hoạt takeUntil.
```

Trong ví dụ, `stop$.next()` là tín hiệu quyết định. `stop$.complete()` sau đó giúp hoàn tất notifier và thể hiện rằng chủ sở hữu không tiếp tục phát tín hiệu; nó **không thay thế** `next`.

### 2.1. Bảng hành vi của notifier

| Điều notifier thực hiện | Kết quả đối với `source$.pipe(takeUntil(notifier$))` |
| --- | --- |
| `next(value)` | Output `complete` ngay; unsubscribe nguồn và notifier |
| `complete()` nhưng chưa hề `next` | **Không** dừng nguồn; output tiếp tục theo nguồn |
| `error(err)` | Output nhận `error(err)`, subscription nguồn bị hủy |
| Không phát gì | Output tiếp tục cho đến khi nguồn tự complete/error hoặc subscriber unsubscribe |
| Đã phát `next` trước khi subscription được thiết lập, notifier là `Subject` thường | Subscriber tới `Subject` đến sau **không** được phát lại tín hiệu đã qua |

Điểm cuối quan trọng trong kiến trúc lâu dài: `Subject` không lưu lịch sử. Nếu tạo subscription mới sau thời điểm `destroy$.next()` đã xảy ra, subscription mới không tự nhận lại tín hiệu destroy. Trong component Angular đúng vòng đời, đừng khởi tạo thêm subscription sau khi `ngOnDestroy` đã chạy.

### 2.2. Phân biệt `takeUntil` với `takeWhile`

`takeWhile(predicate)` chỉ kiểm tra điều kiện **khi nguồn phát giá trị mới**. Nó không tự dừng tức thì nếu một cờ boolean chuyển `false` mà nguồn đang im lặng.

```ts
// Cách dễ sai khi component bị hủy giữa các sự kiện:
private alive = true;

ngOnInit(): void {
  this.service.events$.pipe(
    takeWhile(() => this.alive)
  ).subscribe();
}

ngOnDestroy(): void {
  this.alive = false;
}
```

Nếu `events$` không phát nữa sau destroy, predicate không được gọi lại, nên subscription có thể vẫn sống. `takeUntil(destroy$)` phản ứng với **notifier độc lập**, không cần chờ nguồn phát thêm.

Đoạn `takeWhile` trên chỉ minh họa anti-pattern và giả định các thành viên nằm trong class Angular; không phải component hoàn chỉnh.

## 3. Mẫu `destroy$` cơ bản trong Angular codebase có sẵn

Đây là mẫu thường gặp trong những component đã dùng RxJS lâu năm:

```ts
import { Component, OnDestroy, OnInit, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Subject, distinctUntilChanged, takeUntil } from 'rxjs';

@Component({
  selector: 'app-filter-panel',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Bộ lọc
      <input [formControl]="keyword" />
    </label>
    <p>Từ khóa: {{ currentKeyword() }}</p>
  `
})
export class FilterPanelComponent implements OnInit, OnDestroy {
  readonly keyword = new FormControl('', { nonNullable: true });
  readonly currentKeyword = signal('');

  // Chỉ component này có quyền phát tín hiệu hủy.
  private readonly destroy$ = new Subject<void>();

  ngOnInit(): void {
    this.keyword.valueChanges.pipe(
      distinctUntilChanged(),
      takeUntil(this.destroy$)
    ).subscribe(value => {
      this.currentKeyword.set(value);
    });
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }
}
```

Mẫu trên có những điểm đúng:

1. `destroy$` là **private**, để các component khác không tự ý kết thúc subscription.
2. Dùng `Subject<void>` vì **không cần payload**: chỉ cần thông báo “đã hủy”.
3. Tất cả subscription mà component tự quản lý đều dùng cùng notifier (nếu đúng là cùng vòng đời).
4. `ngOnDestroy` gọi `next()` **trước** `complete()`.
5. Không cần giữ từng `Subscription` trong mảng và tự gọi `unsubscribe` cho từng cái.

**Không phải lúc nào cũng cần `Subject`.** Với ví dụ chỉ cần đọc FormControl để hiển thị, template có thể dùng cơ chế thích hợp khác hoặc Signal mà không cần subscribe thủ công. Mẫu này được trình bày để bạn nhận diện và bảo trì cấu trúc đã có.

### 3.1. Vì sao chọn `Subject<void>`, không phải `BehaviorSubject<boolean>`?

`BehaviorSubject` phát ngay giá trị hiện tại cho subscriber mới. Nếu bạn tạo:

```ts
const destroy$ = new BehaviorSubject(false);

source$.pipe(
  takeUntil(destroy$)
).subscribe(...);
```

thì **giá trị `false` vẫn là một `next`**. `takeUntil` không kiểm tra boolean có `true` hay không; nó sẽ hủy nguồn ngay khi subscribe. Nếu một hệ thống chỉ có boolean trạng thái sống/chết, cần chuyển sang **notifier chỉ phát khi chết** (ví dụ `filter(value => value)`), hoặc tốt hơn giữ `Subject<void>` đúng mục đích.

`BehaviorSubject` phù hợp giữ **giá trị trạng thái hiện tại**, không phải notifier đơn giản chỉ phát một lần. `ReplaySubject<void>(1)` có thể giúp những subscriber đến muộn nhận được tín hiệu đã phát, nhưng nếu hệ thống còn tạo subscription sau destroy, đó là dấu hiệu vòng đời cần được sửa; không nên dùng replay như một bản vá vô điều kiện.

### 3.2. Notifier nên thuộc đúng cấp sở hữu

`destroy$` của component chỉ nên quản lý những subscription **do component sở hữu**. Không nên dùng một notifier component để đóng một service toàn cục có subscriber thuộc nhiều màn hình khác.

Có thể phân loại phạm vi:

| Chủ sở hữu | Khi nào dừng | Ví dụ |
| --- | --- | --- |
| Component | Khi component bị hủy | DOM event, FormControl, một request UI |
| Dialog/panel tạm | Khi dialog/panel đóng hoặc bị hủy | Listener chỉ dành cho dialog |
| Service cung cấp ở phạm vi component | Khi phạm vi DI tương ứng bị hủy | Luồng state riêng của một màn hình |
| Service singleton toàn ứng dụng | Khi thực sự kết thúc vòng đời ứng dụng hoặc nguồn | Đồng bộ dữ liệu chia sẻ, socket cấp ứng dụng |
| Một tác vụ | Khi có tác vụ mới hoặc thao tác bị hủy | HTTP trong `switchMap`, tải file theo job ID |

**“Dọn subscription khi component chết”** không có nghĩa **“gọi `complete` vào Subject dữ liệu chung của toàn ứng dụng”**. Nếu nhiều subscriber cùng dùng một Observable/Subject, ngắt subscription của component là đủ; đừng phá hủy nguồn chia sẻ mà mình không sở hữu.

## 4. Vị trí `takeUntil` trong pipeline rất quan trọng

Với luồng đơn giản:

```ts
source$.pipe(
  map(value => value.trim()),
  distinctUntilChanged(),
  takeUntil(destroy$)
).subscribe(...);
```

`takeUntil` ở cuối luồng là lựa chọn rõ ràng. Đặc biệt với **higher-order operator** như `switchMap`, `mergeMap`, `concatMap` và `exhaustMap`, vị trí có thể làm thay đổi vòng đời của inner Observable.

### 4.1. Bẫy: `takeUntil` đặt trước `switchMap`

```ts
// Không nên nếu muốn destroy hủy HTTP đang chạy:
keyword$.pipe(
  takeUntil(destroy$),
  switchMap(term => http.get<Course[]>('/api/courses', {
    params: { q: term }
  }))
).subscribe(courses => this.courses.set(courses));
```

Khi `destroy$` phát, `takeUntil` ở phía trước `switchMap` làm **outer Observable đưa vào `switchMap` hoàn tất**. Nhưng `switchMap` có thể chờ inner HTTP đang hoạt động hoàn tất, vì outer hoàn tất **không đồng nghĩa** inner bị hủy. Như vậy request vẫn có thể chạy và cập nhật `this.courses` sau destroy.

Đây là lỗi hay gặp khi code có `switchMap`: chỉ nhìn thấy chữ `takeUntil` không có nghĩa toàn bộ pipeline đã được dọn.

### 4.2. Cách đúng: kết thúc sau flattening

```ts
keyword$.pipe(
  switchMap(term => http.get<Course[]>('/api/courses', {
    params: { q: term }
  })),
  takeUntil(destroy$)
).subscribe(courses => this.courses.set(courses));
```

Khi notifier phát, output cuối của `takeUntil` hoàn tất. Subscription upstream tới `switchMap` bị hủy, kéo theo inner HTTP mà `switchMap` đang quản lý.

```mermaid
flowchart LR
    F["keyword$"] --> S["switchMap(HTTP)"]
    S --> K["takeUntil(destroy$)"]
    K --> UI["subscribe() / Signal update"]
    D["destroy$.next()"] --> K
    K -. "hủy toàn upstream" .-> S
    S -. "hủy inner HTTP" .-> H["HTTP request"]
```

**Quy tắc thực hành:** khi cần notifier dừng toàn bộ xử lý của một component, đặt `takeUntil(destroy$)` **sau các toán tử tạo subscription con**. Cũng cần đọc các toán tử đứng sau `takeUntil` vì bất kỳ toán tử nào tạo nguồn/inner mới ở downstream đều có thể kéo dài công việc sau khi notifier phát.

### 4.3. Khi nào `takeUntil` ở giữa chuỗi là có chủ đích?

Đôi khi bạn **muốn** outer dừng nhận hành động mới nhưng chờ công việc đã bắt đầu hoàn thành (ví dụ lưu bản nháp đã gửi). Khi đó chỉ đặt `takeUntil` trên outer có thể là một lựa chọn nghiệp vụ có chủ đích:

```ts
// Dừng nhận bản nháp mới; concatMap vẫn có thể xử lý các tác vụ đang chờ.
saveAction$.pipe(
  takeUntil(stopAcceptingNewSaves$),
  concatMap(save => http.post('/api/drafts', save))
);
```

Nhưng code đó **không được coi là cách dọn mọi subscription khi component bị hủy**. Nếu công việc ghi phải sống sau component, nên có service/Effect với phạm vi sở hữu phù hợp, không trông cậy vào một subscription thuộc component rồi mong nó hoàn tất đúng mọi trường hợp. Cần xử lý retry, idempotency và lỗi riêng.

### 4.4. `catchError` và `finalize` đặt ở đâu?

```ts
keyword$.pipe(
  switchMap(term =>
    http.get<Course[]>('/api/courses', {
      params: { q: term }
    }).pipe(
      catchError(() => of<Course[]>([])),
      finalize(() => console.debug('Kết thúc request:', term))
    )
  ),
  takeUntil(destroy$)
).subscribe(...);
```

Ở đây `catchError` nằm **trong inner**, nên một lỗi HTTP không kết thúc nguồn từ khóa; `finalize` của inner chạy khi request hoàn tất, lỗi hoặc bị hủy; `takeUntil` ở cuối đảm bảo component destroy hủy cả inner còn đang chạy.

Nếu `catchError` được đặt sau toàn bộ `switchMap` và trả `of([])`, toàn bộ pipeline có thể kết thúc sau lỗi đầu tiên, khiến sự kiện mới không kích hoạt tải tiếp. `finalize` không tự biết lý do teardown; đừng dùng nó như một chỉ báo thành công.

## 5. Ví dụ Angular hoàn chỉnh: tìm kiếm, hủy request và dọn listener

Giả sử trang tìm khóa học sử dụng `GET /api/courses?q=<term>`. Một người dùng gõ từ khóa; ứng dụng chờ 250 ms, gọi HTTP và hiển thị trạng thái `loading / loaded / error`. Khi từ khóa mới có hiệu lực, `switchMap` hủy yêu cầu cũ; khi **component bị hủy**, `takeUntil(destroy$)` hủy **toàn bộ** subscription, kể cả request hiện tại.

Ví dụ dùng Angular 17+ (standalone component, Reactive Forms, Signals và template control flow). Ứng dụng cần cấu hình `provideHttpClient()`; endpoint là giả định minh họa.

```ts
import {
  Component,
  OnDestroy,
  OnInit,
  inject,
  signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  Subject,
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  takeUntil
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { kind: 'loading'; courses: Course[]; message: null }
  | { kind: 'loaded'; courses: Course[]; message: null }
  | { kind: 'error'; courses: Course[]; message: string };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Tìm khóa học
      <input [formControl]="keyword" placeholder="Nhập từ khóa" />
    </label>

    @if (view().kind === 'loading') {
      <p>Đang tìm khóa học...</p>
    }

    @if (view().kind === 'error') {
      <p role="alert">{{ view().message }}</p>
    }

    @if (view().kind === 'loaded') {
      <ul>
        @for (course of view().courses; track course.id) {
          <li>{{ course.title }}</li>
        } @empty {
          <li>Không có khóa học phù hợp.</li>
        }
      </ul>
    }
  `
})
export class CourseSearchComponent implements OnInit, OnDestroy {
  private readonly http = inject(HttpClient);
  private readonly destroy$ = new Subject<void>();

  readonly keyword = new FormControl('', { nonNullable: true });

  readonly view = signal<SearchState>({
    kind: 'loading',
    courses: [],
    message: null
  });

  ngOnInit(): void {
    this.keyword.valueChanges.pipe(
      startWith(this.keyword.value),
      map(value => value.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap(term =>
        this.http.get<Course[]>('/api/courses', {
          params: { q: term }
        }).pipe(
          map((courses): SearchState => ({
            kind: 'loaded',
            courses,
            message: null
          })),
          startWith({
            kind: 'loading',
            courses: [],
            message: null
          } as SearchState),
          catchError(() => of<SearchState>({
            kind: 'error',
            courses: [],
            message: 'Không tải được khóa học.'
          }))
        )
      ),
      // Cuối pipeline: hủy cả inner HTTP khi component bị hủy.
      takeUntil(this.destroy$)
    ).subscribe(state => this.view.set(state));
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }
}
```

### 5.1. Ba cơ chế dừng khác nhau trong cùng ví dụ

| Tình huống | Cơ chế | Phạm vi bị hủy |
| --- | --- | --- |
| Nhập từ khóa mới sau debounce | `switchMap` | HTTP của từ khóa cũ (nếu còn chờ) |
| HTTP hiện tại tải xong | HTTP Observable tự `complete` | Request đó; subscription của `valueChanges` vẫn sống |
| Component bị hủy | `takeUntil(destroy$)` | Toàn pipeline của component, gồm nguồn input và inner HTTP còn hoạt động |

`destroy$` không gửi HTTP hoặc tác động trực tiếp lên server. Nó làm downstream `takeUntil` hoàn tất, từ đó RxJS dọn subscription và yêu cầu HTTP phía client do subscription quản lý. Server có thể đã nhận và xử lý request; hủy ở client **không đồng nghĩa server rollback**.

### 5.2. Vì sao không dọn bằng cách gọi `complete()` trên `keyword.valueChanges`?

`FormControl.valueChanges` do Angular FormControl sở hữu. Component không nên cố đóng một Observable không thuộc quyền sở hữu của mình. Nhiệm vụ là **dừng subscription** tới nguồn, không phải ép nguồn chia sẻ phát `complete`.

Tương tự, đừng gọi `complete()` vào một NgRx Store, router stream hoặc `Subject` chia sẻ toàn ứng dụng chỉ vì component này rời màn hình.

### 5.3. Tương tác với debounce

`debounceTime(250)` đứng trước `switchMap`. Nếu người dùng bắt đầu gõ khi HTTP cũ vẫn đang chờ, HTTP cũ chỉ bị thay thế **khi từ khóa mới qua debounce**. Trong khoảng chờ, kết quả của HTTP cũ vẫn có thể đến. Nếu yêu cầu UI cần che/đánh dấu kết quả không còn hợp lệ **ngay từ phím đầu**, phải xây cơ chế bổ sung từ luồng input thô.

Ngược lại, **khi component bị hủy**, notifier `destroy$` đến trực tiếp `takeUntil` ở cuối, không phải chờ debounce; subscription có thể bị ngắt ngay tại thời điểm đó.

### 5.4. Vì sao vẫn dùng Signal trong ví dụ có `subscribe` thủ công?

Mục đích của ví dụ là minh họa bảo trì **mẫu notifier có sẵn**. `Signal` chỉ là nơi lưu trạng thái hiển thị đồng bộ; `RxJS` là nơi điều phối thay đổi input và request HTTP. Vì có một `subscribe` thủ công, ta phải quản lý vòng đời bằng `takeUntil`.

Nếu codebase đã hỗ trợ `toSignal`, có thể tránh subscription này và chuyển cả `SearchState` Observable sang Signal theo cách được Angular quản lý. Các lựa chọn Angular hiện đại được trình bày ở mục 7.

## 6. Một notifier cho nhiều subscription, nhưng không thay thế thiết kế luồng

Giả sử component vừa lắng nghe router vừa hiển thị một đồng hồ cập nhật:

```ts
import { interval, Subject, takeUntil } from 'rxjs';

class ExampleComponent implements OnDestroy {
  private readonly destroy$ = new Subject<void>();

  constructor(private readonly route: ActivatedRoute) {
    this.route.paramMap.pipe(
      takeUntil(this.destroy$)
    ).subscribe(params => {
      console.log('Route ID:', params.get('id'));
    });

    interval(1000).pipe(
      takeUntil(this.destroy$)
    ).subscribe(tick => {
      console.log('Tick:', tick);
    });
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }
}
```

Đoạn minh họa giả định đã import `OnDestroy` và `ActivatedRoute` trong file thực tế. Một `next` từ notifier khiến **cả hai subscription** kết thúc. Việc có một notifier không có nghĩa bạn nên gộp mọi nhiệm vụ nghiệp vụ vào một subscription; mỗi công việc vẫn phải có chủ sở hữu và cách xử lý lỗi phù hợp.

### 6.1. Không dùng `Subject` chung làm notifier hủy của nhiều component độc lập

Nếu `destroy$` được cung cấp từ một singleton service rồi nhiều component cùng dùng, khi một component gọi `next` nó có thể hủy những component khác ngoài ý muốn. Mỗi phạm vi sở hữu nên có notifier riêng, hoặc dùng cơ chế hủy được Angular gắn với `DestroyRef` của phạm vi đó.

### 6.2. Không cố `complete` dữ liệu chính khi chỉ muốn hủy subscriber

`takeUntil(destroy$)` không thay đổi vòng đời của toàn bộ `BehaviorSubject`/NgRx selector ở service. Các subscriber khác có thể vẫn sử dụng nguồn đó. Đó là điều mong muốn: một màn hình đóng không nên làm tắt luồng dữ liệu dùng chung.

### 6.3. Notifier không giải quyết mọi hủy yêu cầu cũ

Nếu người dùng nhập từ khóa mới, `destroy$` sẽ **không phát**: component vẫn sống. Để hủy **HTTP lỗi thời khi tham số thay đổi**, dùng `switchMap` hoặc cơ chế tương ứng. `takeUntil(destroy$)` giải quyết **hủy theo vòng đời component**.

Có thể kết hợp cả hai:

```text
FormControl.valueChanges
       │
       ├─ debounce / distinctUntilChanged
       │
       ▼
switchMap(HTTP theo từ khóa mới)
       │
       ▼
takeUntil(destroy$)   ← ngOnDestroy
       │
       ▼
subscribe / cập nhật Signal
```

Hai toán tử phục vụ hai quyết định khác nhau; không thể bỏ một trong hai chỉ vì toán tử kia đã tồn tại.

## 7. Angular hiện đại: ưu tiên `takeUntilDestroyed`, `AsyncPipe` hoặc `toSignal` khi phù hợp

Mẫu `destroy$` có thể rất phổ biến trong Angular codebase cũ. Nhưng **Angular 16+** cung cấp `takeUntilDestroyed` từ `@angular/core/rxjs-interop`, giúp gắn subscription trực tiếp với `DestroyRef`, không cần tự tạo và phát `Subject<void>`.

### 7.1. `takeUntilDestroyed(destroyRef)`

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({
  selector: 'app-clock',
  standalone: true,
  template: `<p>Đồng hồ đang hoạt động.</p>`
})
export class ClockComponent {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    interval(1000).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(tick => console.log('Tick:', tick));
  }
}
```

`takeUntilDestroyed` tự dùng thông tin vòng đời Angular. Khi có thể thay đổi code mới, đây thường là lựa chọn rõ ràng hơn so với khai báo `destroy$` + `OnDestroy` + `next` + `complete`.

**Chú ý injection context:** nếu gọi `takeUntilDestroyed()` không tham số ngoài một injection context hợp lệ (ví dụ trong một callback bất kỳ gọi muộn), có thể gặp lỗi. Dùng `inject(DestroyRef)` trong context phù hợp, lưu lại `destroyRef`, rồi truyền tường minh `takeUntilDestroyed(this.destroyRef)` khi cần.

`takeUntilDestroyed` quản lý hủy subscription; nó cũng không thay đổi chính sách `switchMap` với HTTP cũ khi từ khóa mới đến. Với higher-order operator, vẫn nên kiểm tra vị trí đặt toán tử và vòng đời inner như ở mục 4.

### 7.2. `AsyncPipe`: để template sở hữu subscription

```ts
@Component({
  selector: 'app-message',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (message$ | async; as message) {
      <p>{{ message }}</p>
    }
  `
})
export class MessageComponent {
  readonly message$ = this.service.message$;

  constructor(private readonly service: MessageService) {}
}
```

Giả định đã import `Component` từ `@angular/core` và `AsyncPipe` từ `@angular/common`, còn `MessageService` là service cung cấp `Observable<string>`. `AsyncPipe` đăng ký Observable trong template và tự hủy khi view tương ứng bị hủy hoặc biểu thức đầu vào thay đổi. Không cần viết `subscribe` chỉ để lấy giá trị và gán vào một property hiển thị.

Nếu một cold HTTP Observable được dùng ở nhiều nơi trong template dưới các subscription riêng, cần cân nhắc thiết kế chia sẻ request có chủ đích, chẳng hạn qua service hoặc `shareReplay` phù hợp; `AsyncPipe` không tự đảm bảo mọi subscription độc lập dùng chung HTTP.

### 7.3. `toSignal`: đưa Observable vào Angular Signal

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import { catchError, of } from 'rxjs';

@Component({
  selector: 'app-summary',
  standalone: true,
  template: `<p>Tổng bản ghi: {{ summary().count }}</p>`
})
export class SummaryComponent {
  private readonly http = inject(HttpClient);

  readonly summary = toSignal(
    this.http.get<{ count: number }>('/api/summary').pipe(
      catchError(() => of({ count: 0 }))
    ),
    { initialValue: { count: 0 } }
  );
}
```

Trong ví dụ này, `summary()` trả đối tượng `{ count: number }`, vì vậy template đọc `summary().count`. Giá trị `{ count: 0 }` ban đầu giúp template có dữ liệu trước khi HTTP hoàn tất; nhánh `catchError` cố ý thay lỗi bằng cùng giá trị để đơn giản hóa ví dụ. Ở màn hình cần phân biệt không có dữ liệu và lỗi mạng, hãy dùng một union trạng thái `loading / loaded / error` thay vì âm thầm coi lỗi là `0`. `toSignal` được tạo trong injection context của component sẽ quản lý subscription theo vòng đời của context; không cần `Subject` riêng.

### 7.4. Lựa chọn theo bối cảnh

| Bối cảnh | Công cụ nên cân nhắc trước | Vì sao |
| --- | --- | --- |
| Bảo trì component đang dùng `destroy$` | `takeUntil(this.destroy$)` đúng vị trí | Giữ cấu trúc có sẵn, thay đổi ít, dễ đối chiếu |
| Component Angular mới, cần subscribe để làm side effect | `takeUntilDestroyed(destroyRef)` | Ít boilerplate, gắn với vòng đời DI |
| Chỉ hiển thị Observable trong template | `AsyncPipe` | Angular quản lý subscription của view |
| Cần giá trị Observable thành Signal để tính `computed` | `toSignal` | Kết hợp RxJS với Signals và tự dọn subscription |
| Cần hủy request khi từ khóa/route mới đến | `switchMap` | Hủy công việc theo **tham số mới nhất** |
| Cần ngắt một tác vụ theo nút Hủy riêng | `takeUntil(cancel$)` | Notifier biểu diễn **sự kiện hủy của tác vụ** |
| Dữ liệu dùng chung trong NgRx Store | Store selector/Effect với vòng đời thích hợp | Tránh component đóng nguồn toàn cục |

## 8. Các lỗi phổ biến

### 8.1. Chỉ gọi `destroy$.complete()`

```ts
ngOnDestroy(): void {
  this.destroy$.complete(); // SAI nếu dùng takeUntil(destroy$).
}
```

`takeUntil` phản ứng với **giá trị `next`**. Notifier hoàn tất mà không phát thì nguồn tiếp tục hoạt động theo vòng đời của nó. Mẫu đúng:

```ts
ngOnDestroy(): void {
  this.destroy$.next();
  this.destroy$.complete();
}
```

### 8.2. Dùng `BehaviorSubject(false)` làm notifier

`takeUntil` không kiểm tra giá trị true/false. `false` được phát ngay khi subscribe cũng kích hoạt hủy. Dùng `Subject<void>` hoặc chuyển Boolean stream thành notifier chỉ phát khi điều kiện hủy đúng.

### 8.3. Đặt `takeUntil` phía trước `switchMap`

Output của `takeUntil` hoàn tất, nhưng inner của `switchMap` đặt phía sau vẫn có thể tiếp tục đến khi hoàn tất. Đặt `takeUntil` sau flattening nếu mục tiêu là dọn **toàn bộ** subscription theo vòng đời component.

### 8.4. Tạo subscription mà không có chủ sở hữu

Một `subscribe` được gọi trong helper function, callback hoặc service rồi không có nơi dọn rõ ràng có thể sống quá lâu. Xác định trước: *ai tạo subscription, ai hủy, khi nào nguồn có thể complete tự nhiên?*

### 8.5. Dùng notifier đã phát xong cho subscription tạo muộn

`Subject<void>` thường không phát lại tín hiệu đã xảy ra. Một subscription tạo **sau destroy** có thể vẫn sống. Tránh khởi tạo tác vụ mới sau khi component đã bị hủy; cân nhắc cơ chế vòng đời có kiểm soát và không dùng sự kiện destroy như dữ liệu lịch sử.

### 8.6. Ngộ nhận `unsubscribe` luôn hủy side effect của server

Với `HttpClient`, hủy subscription thường hủy request đang chờ ở phía client và ngăn cập nhật từ subscription cũ. Nhưng server có thể đã nhận thao tác ghi. Đảm bảo thứ tự, idempotency và tính nhất quán của lệnh ghi là vấn đề nghiệp vụ/server, không phải chỉ là toán tử RxJS.

### 8.7. Lặp nhiều `subscribe` trên HTTP cold

Mỗi subscription độc lập tới HTTP cold Observable thường có thể tạo **một request khác**. Đừng subscribe chỉ để debug hoặc đưa sang một Subject khác. Có thể dùng `tap` để logging có chủ đích, `AsyncPipe`/`toSignal` để tiêu thụ và cơ chế chia sẻ nguồn nếu nhiều consumer cần cùng request.

### 8.8. Dùng cùng `destroy$` cho nhiều cấp vòng đời

Component, dialog, tác vụ tải file và singleton service không có cùng ranh giới sống/chết. Một notifier toàn cục có thể hủy không đúng những tác vụ còn cần hoạt động. Tách notifier hoặc đặt luồng vào cấp sở hữu thích hợp.

### 8.9. Chờ `finalize` báo nguyên nhân kết thúc

`finalize` chạy khi complete, error **hoặc unsubscribe**, nên không đủ để nói thao tác thành công. Nếu cần phân biệt, dùng trạng thái kết quả rõ ràng hoặc quan sát các nhánh `next/error/complete` và dấu hiệu hủy từ chính nghiệp vụ.

## 9. Kiểm thử hủy luồng và inner subscription

### 9.1. Kiểm tra notifier `next` dừng nguồn ngay

```ts
import { Subject, takeUntil, finalize } from 'rxjs';

describe('takeUntil with destroy notifier', () => {
  it('dừng nhận giá trị khi notifier phát next', () => {
    const source$ = new Subject<number>();
    const destroy$ = new Subject<void>();
    const seen: number[] = [];
    let completed = false;
    let finalized = false;

    source$.pipe(
      finalize(() => finalized = true),
      takeUntil(destroy$)
    ).subscribe({
      next: value => seen.push(value),
      complete: () => completed = true
    });

    source$.next(1);
    destroy$.next();
    source$.next(2);

    expect(seen).toEqual([1]);
    expect(completed).toBeTrue();  // Output takeUntil complete.
    expect(finalized).toBeTrue();  // Teardown upstream.
    expect(source$.observers.length).toBe(0);
  });
});
```

Kiểm tra `source$.observers.length` chỉ có ý nghĩa trong bài kiểm tra dùng `Subject` thử nghiệm như trên; với nguồn ngoài hoặc thư viện khác, nên khẳng định hành vi và teardown thay vì phụ thuộc vào cấu trúc nội bộ.

### 9.2. Chứng minh `complete` một mình không kích hoạt

```ts
it('notifier complete không làm takeUntil dừng nguồn', () => {
  const source$ = new Subject<number>();
  const destroy$ = new Subject<void>();
  const seen: number[] = [];

  const subscription = source$.pipe(
    takeUntil(destroy$)
  ).subscribe(value => seen.push(value));

  destroy$.complete(); // Không có next.

  source$.next(10);
  expect(seen).toEqual([10]);
  expect(subscription.closed).toBeFalse();

  subscription.unsubscribe(); // Dọn test.
});
```

Đây là lỗi cấu trúc thực tế thường xảy ra khi developer viết `ngOnDestroy() { destroy$.complete(); }` mà quên `next()`.

### 9.3. Test vị trí `takeUntil` với inner Observable

```ts
import { Subject, switchMap, takeUntil } from 'rxjs';

it('takeUntil sau switchMap hủy cả inner đang chạy', () => {
  const search$ = new Subject<string>();
  const destroy$ = new Subject<void>();
  const inner$ = new Subject<number>();
  const seen: number[] = [];

  const subscription = search$.pipe(
    switchMap(() => inner$),
    takeUntil(destroy$)
  ).subscribe(value => seen.push(value));

  search$.next('angular');
  inner$.next(1);

  destroy$.next();
  inner$.next(2);

  expect(seen).toEqual([1]);
  expect(subscription.closed).toBeTrue();
  expect(inner$.observers.length).toBe(0);
});

it('takeUntil trước switchMap không đủ để hủy inner', () => {
  const search$ = new Subject<string>();
  const destroy$ = new Subject<void>();
  const inner$ = new Subject<number>();
  const seen: number[] = [];

  const subscription = search$.pipe(
    takeUntil(destroy$),
    switchMap(() => inner$)
  ).subscribe(value => seen.push(value));

  search$.next('angular');
  destroy$.next();
  inner$.next(99); // Inner vẫn có thể phát.

  expect(seen).toEqual([99]);
  expect(subscription.closed).toBeFalse();

  subscription.unsubscribe(); // Bắt buộc dọn inner trong test.
});
```

Hai test này cho thấy điểm mấu chốt: **cùng một notifier, khác vị trí toán tử, khác vòng đời inner**. Đừng chỉ nhìn code có `takeUntil`; hãy xem subscription đó thuộc phía nào của flattening.

### 9.4. Test Angular HTTP bị hủy khi component bị destroy

Ví dụ minh họa dùng `TestBed` và `HttpTestingController`:

```ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  provideHttpClientTesting,
  HttpTestingController
} from '@angular/common/http/testing';

describe('CourseSearchComponent lifecycle', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseSearchComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
  });

  it('hủy HTTP đang chờ khi component bị phá hủy', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    fixture.detectChanges(); // Chạy ngOnInit.

    // Ban đầu FormControl là chuỗi rỗng; sau debounce tạo request.
    tick(250);

    const httpMock = TestBed.inject(HttpTestingController);
    const pending = httpMock.expectOne(req =>
      req.url === '/api/courses' && req.params.get('q') === ''
    );

    fixture.destroy(); // ngOnDestroy -> destroy$.next().

    expect(pending.cancelled).toBeTrue();

    httpMock.verify({ ignoreCancelled: true });
  }));
});
```

`pending.cancelled` chứng minh **request trong HTTP testing backend bị hủy ở phía client**. Nó không chứng minh máy chủ ngoài đời đã rollback. Test cũng không cần cho request trả dữ liệu: mục tiêu là kiểm tra teardown khi component bị hủy.

### 9.5. Ma trận hành vi nên kiểm tra

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Nguồn phát trước khi destroy | Subscriber nhận giá trị bình thường |
| `destroy$.next()` | Output `complete`, upstream được unsubscribe |
| Chỉ `destroy$.complete()` | Không hủy một nguồn vẫn còn hoạt động |
| Notifier `error` | Output `error`, subscription nguồn được dọn |
| Inner HTTP đang chờ khi component bị hủy | Request đang chờ bị hủy ở phía client |
| Đặt `takeUntil` trước `switchMap` | Có thể để inner còn chạy |
| Đặt `takeUntil` sau `switchMap` | Hủy cả inner do `switchMap` quản lý |
| Hai subscription cùng nhận một notifier | Cả hai bị hủy khi notifier phát |
| Component bị hủy trong lúc `debounceTime` chờ | Timer thuộc subscription được dọn, không gửi HTTP sau destroy |
| Component đổi route nhưng không bị hủy | Dùng `switchMap` hoặc chính sách nghiệp vụ để hủy yêu cầu lỗi thời |
| Subscriber tới `destroy$` đến sau khi nó đã phát rồi complete | `Subject` không phát lại tín hiệu quá khứ |

## 10. Bài tập thực hành

Bạn bảo trì một trang **theo dõi đơn hàng** trong Angular. Codebase hiện có mẫu `private readonly destroy$ = new Subject<void>()` và chuỗi nghiệp vụ:

- `orderId$` là Observable phát ID khi router thay đổi.
- `GET /api/orders/<id>` trả trạng thái đơn hàng và có thể trả chậm.
- `interval(5000)` làm mới trạng thái định kỳ trong lúc màn hình đang mở.
- `FormControl.valueChanges` theo dõi lựa chọn bộ lọc.
- Kết quả được hiển thị bằng Signal hoặc được dispatch sang NgRx Store theo phạm vi sở hữu phù hợp.

### Đề bài

1. Xác định **nguồn sự kiện**, **inner HTTP**, **subscription dài hạn** và **chủ sở hữu vòng đời** của từng luồng.
2. Viết `ngOnDestroy` đúng với `destroy$.next()` và `destroy$.complete()`; giải thích vì sao chỉ `complete()` không ngắt `takeUntil`.
3. Tổ chức `orderId$.pipe(switchMap(...), takeUntil(this.destroy$))` để **ID mới hủy HTTP cũ** và **destroy hủy cả pipeline**.
4. Nếu dùng polling `interval(5000)`, giải thích nên đặt `takeUntil` ở đâu khi bên trong có `switchMap` gọi HTTP.
5. Viết kiểm thử chứng minh teardown cho hai nguồn dài hạn, và một test cho HTTP đang chờ bị hủy khi component bị destroy.
6. So sánh chi phí chuyển từ mẫu `destroy$` sang `takeUntilDestroyed(destroyRef)`; khi nào giữ mẫu cũ là hợp lý, khi nào nên dùng Angular API mới.
7. Nếu cần cập nhật trạng thái toàn ứng dụng bằng NgRx, giải thích vì sao component không nên gọi `complete` vào một nguồn chung chỉ để ngừng hiển thị.

### Gợi ý tự đối chiếu

Dùng `switchMap` để xử lý ID mới nhất, đặt `takeUntil(this.destroy$)` **sau** các toán tử tạo inner nếu mục tiêu là hủy toàn bộ theo lifecycle component. Với notifier `Subject<void>`, **phát `next()` để kích hoạt hủy**, rồi `complete()` cho notifier. Ngừng một subscription component không đồng nghĩa hoàn tất hoặc dừng một store/service dùng chung. Nếu codebase là Angular hiện đại, `takeUntilDestroyed`, `AsyncPipe` hoặc `toSignal` có thể thay subscription thủ công; vẫn cần phân biệt hủy theo lifecycle và hủy theo tham số mới nhất.

## Ghi nhớ

- **`takeUntil(notifier$)` phản ứng với `next` từ notifier**, không phải chỉ với `complete` không phát giá trị.
- **Mẫu có sẵn `destroy$`** thường dùng `Subject<void>` riêng của component, `ngOnDestroy() { destroy$.next(); destroy$.complete(); }` và `takeUntil` cho những subscription do component sở hữu.
- **Đặt `takeUntil` sau higher-order operator** khi cần hủy cả inner Observable. Đặt trước `switchMap` có thể khiến HTTP đang chạy vẫn tồn tại.
- **Unsubscribe không phải rollback:** có thể ngừng listener, timer và HTTP phía client, nhưng không tự đảo ngược side effect server.
- **Chọn công cụ theo Angular thực tế:** giữ notifier để bảo trì cấu trúc cũ, ưu tiên `takeUntilDestroyed`/`AsyncPipe`/`toSignal` khi phù hợp và không nhân bản trạng thái nếu có thể dùng Signal/NgRx selector.
- **Kiểm thử teardown là kiểm thử hành vi:** notifier `next`, nguồn dài hạn, inner HTTP, timer và trạng thái sau khi component bị hủy đều cần được xem xét.
