# Kiểm tra đường lỗi, nguồn rỗng và nguồn không bao giờ hoàn tất

Một giao diện Angular hiển thị “Đang tải...” có thể đang ở ba tình trạng rất khác nhau: request thật sự bị lỗi; luồng dữ liệu **đã hoàn tất nhưng không phát giá trị**; hoặc nguồn **không phát gì và cũng không bao giờ hoàn tất**. Nếu chỉ chờ callback `next`, cả ba tình huống có thể cùng dẫn đến một màn hình đứng yên. Thiết kế phản ứng đáng tin cậy đòi hỏi quan sát đúng **`next`, `error`, `complete` và `unsubscribe`** thay vì suy luận mọi khoảng im lặng là “không có dữ liệu”.

Bài thuộc chương **Lỗi và hoàn tất** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Trong phạm vi mô-đun, chúng ta tổ chức trạng thái và sự kiện bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài học này tập trung vào cách **kiểm tra đường lỗi, nguồn rỗng, nguồn không hoàn tất**, rồi đưa kết quả kiểm tra vào thiết kế và kiểm thử ứng dụng Angular.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt chính xác Observable phát giá trị rồi complete, `EMPTY`, `NEVER` và `throwError`.
2. Giải thích sự khác nhau giữa **không có giá trị**, **giá trị là mảng rỗng**, **giá trị `undefined`**, **nguồn lỗi** và **nguồn im lặng vô hạn**.
3. Dùng `defaultIfEmpty`, `throwIfEmpty`, `isEmpty`, `timeout`, `takeUntil` và `finalize` đúng với hợp đồng của nguồn.
4. Dự đoán tác động của nguồn rỗng/không hoàn tất đến `concat`, `forkJoin`, `combineLatest` và các toán tử higher-order.
5. Tạo trạng thái Angular phân biệt `idle/loading/empty/success/error/timeout` và vẫn nhận lần tìm kiếm mới sau lỗi.
6. Kiểm thử giá trị, thời điểm hoàn tất, lỗi, timeout và hủy subscription bằng RxJS `TestScheduler` cùng Angular `HttpTestingController`.

## 2. Hợp đồng của một Observable

Một subscription có thể nhận nhiều lần **`next(value)`**, sau đó **`complete()`** hoặc **`error(reason)`**. `complete` và `error` là tín hiệu kết thúc loại trừ nhau: khi một subscription kết thúc, nó không tiếp tục phát `next` hợp lệ. Một Observable cũng có thể chưa bao giờ gửi tín hiệu kết thúc.

```text
Nguồn bình thường:     next(A) --- next(B) --- complete
Nguồn rỗng:                                   complete
Nguồn lỗi:                    next(A) --- error(E)
Nguồn không hoàn tất:  ............. không next / complete / error .............
Nguồn bị hủy:          next(A) --- [unsubscribe từ phía người tiêu thụ]
```

**`unsubscribe` không phải `complete`:** người tiêu thụ có thể chủ động dừng đăng ký. Teardown được thực hiện, nhưng callback `complete` của subscriber không được gọi chỉ vì chúng ta unsubscribe. Điều này quan trọng khi dùng `finalize` và khi diễn giải kiểm thử.

### Bốn nguồn RxJS cơ bản

```ts
import { EMPTY, NEVER, of, throwError } from 'rxjs';

const value$ = of(42);
const empty$ = EMPTY;
const never$ = NEVER;
const failure$ = throwError(() => new Error('API thất bại'));
```

| Nguồn | `next` | `complete` | `error` | Dùng để mô phỏng |
| --- | --- | --- | --- | --- |
| `of(42)` | Phát `42` | Ngay sau đó | Không | Kết quả thành công |
| `of([])` | Phát **một mảng rỗng** | Ngay sau đó | Không | Tìm kiếm thành công nhưng không có mục |
| `of(undefined)` | Phát **một giá trị undefined** | Ngay sau đó | Không | Có một lần phát, payload là `undefined` |
| `EMPTY` | **Không phát** | Ngay khi subscribe | Không | Nguồn hoàn tất mà không có dữ liệu |
| `NEVER` | **Không phát** | **Không bao giờ** | Không | Nguồn không có tiến triển |
| `throwError(() => error)` | Không phát | Không | Khi subscribe | Nguồn thất bại |

`EMPTY` và `NEVER` đều không gửi `next`, nhưng hành vi **hoàn toàn khác**. `EMPTY` thông báo đã xong; `NEVER` không thông báo đã xong, nên các bước phụ thuộc tín hiệu hoàn tất có thể chờ mãi.

### Quan sát trực tiếp

```ts
import { EMPTY, NEVER, of, throwError } from 'rxjs';

function observe<T>(label: string, source$: import('rxjs').Observable<T>) {
  return source$.subscribe({
    next: value => console.log(label, 'next:', value),
    error: error => console.log(label, 'error:', error.message),
    complete: () => console.log(label, 'complete')
  });
}

observe('value', of(42));               // next: 42, complete
observe('empty', EMPTY);                // complete
observe('error', throwError(() => new Error('E'))); // error: E

const neverSub = observe('never', NEVER); // Không có log.
neverSub.unsubscribe();                 // Dọn subscription; vẫn không có complete.
```

Với nguồn đồng bộ như các ví dụ trên, `of`, `EMPTY` và `throwError` thường phát/kết thúc ngay lúc subscribe. Với HTTP, timer, WebSocket hay Promise, thời điểm phát phụ thuộc nguồn. **Có Observable** không đồng nghĩa với **chạy bất đồng bộ**, cũng không đồng nghĩa nguồn sẽ tự kết thúc.

## 3. Giá trị rỗng khác một nguồn rỗng

Trong màn hình danh sách khóa học, API trả `[]` nghĩa là **đã nhận response hợp lệ**, nhưng hiện không có khóa học phù hợp. Đó không phải `EMPTY`.

```ts
import { EMPTY, of } from 'rxjs';

of([]).subscribe({
  next: value => console.log('Có response:', value), // []
  complete: () => console.log('Hoàn tất sau response')
});

EMPTY.subscribe({
  next: () => console.log('Dòng này không chạy'),
  complete: () => console.log('Hoàn tất, không hề có response')
});
```

| Tình huống | Trạng thái UI phù hợp |
| --- | --- |
| HTTP trả `[]` và thành công | `empty`: “Không tìm thấy khóa học” |
| HTTP trả mảng có phần tử | `success`: hiển thị danh sách |
| HTTP lỗi 503 | `error`: “Không thể tải dữ liệu” |
| Luồng bị biến đổi thành `EMPTY` | Cần chính sách xử lý **không có lần phát nào**; nếu chỉ đợi `next`, UI có thể mắc kẹt `loading` |
| Nguồn không phát và không complete | Phải có deadline, điều kiện dừng, hoặc trạng thái chờ được định nghĩa rõ |

Một số toán tử có thể biến **nguồn từng có dữ liệu** thành **nguồn rỗng**:

```ts
import { filter, of } from 'rxjs';

const noMatches$ = of(1, 3, 5).pipe(
  filter(value => value % 2 === 0)
);

noMatches$.subscribe({
  next: console.log,                     // Không chạy.
  complete: () => console.log('Xong')    // Vẫn được gọi.
});
```

Ngược lại, nguồn vô hạn `interval(1000).pipe(filter(() => false))` **không phát gì và không complete**, vì `filter` không tự dừng nguồn. Bởi vậy “không có lần `next` nào” không cho biết nguồn sẽ hoàn tất hay đang hoạt động.

## 4. `defaultIfEmpty`, `throwIfEmpty` và `isEmpty`

Ba toán tử này có ý nghĩa khác nhau khi cần xác định nguồn **đã hoàn tất mà chưa từng phát giá trị**.

### 4.1. `defaultIfEmpty` chỉ phát dự phòng khi nguồn complete rỗng

```ts
import { defaultIfEmpty, EMPTY, NEVER, of } from 'rxjs';

EMPTY.pipe(defaultIfEmpty('Chưa có bản ghi'))
  .subscribe(console.log);
// Chưa có bản ghi

of([]).pipe(defaultIfEmpty(['Dữ liệu dự phòng']))
  .subscribe(console.log);
// [] — không dùng giá trị dự phòng vì đã có một lần next.

const noCompletion$ = NEVER.pipe(defaultIfEmpty('Dự phòng'));
// Không phát dự phòng: NEVER không complete.
```

**Điều kiện kích hoạt `defaultIfEmpty` là nguồn `complete` với số lần `next` bằng 0.** Nó không chạy sau một khoảng im lặng cố định, không xử lý lỗi, và không biến `[]` thành danh sách mặc định.

### 4.2. `throwIfEmpty` thay empty-complete bằng error

```ts
import { EMPTY, throwIfEmpty } from 'rxjs';

EMPTY.pipe(
  throwIfEmpty(() => new Error('Thiếu kết quả bắt buộc'))
).subscribe({
  next: console.log,
  error: error => console.log(error.message)
});
// Thiếu kết quả bắt buộc
```

Khi một thao tác **bắt buộc** phải trả ít nhất một giá trị, `throwIfEmpty` giúp làm rõ việc “complete rỗng” là lỗi nghiệp vụ. Đừng dùng toán tử này trên luồng mà “không có sự kiện” vốn là trạng thái hợp lệ.

### 4.3. `isEmpty` trả một boolean cho nguồn có kết thúc

```ts
import { EMPTY, isEmpty, of } from 'rxjs';

EMPTY.pipe(isEmpty()).subscribe(console.log);   // true
of(42).pipe(isEmpty()).subscribe(console.log);  // false
```

`isEmpty` phát `false` ngay khi gặp giá trị đầu tiên rồi hoàn tất kết quả, không cần chờ mọi giá trị của nguồn. Nếu nguồn không phát gì và không complete như `NEVER`, `isEmpty()` cũng không thể phát `true`.

| Toán tử | `EMPTY` | `of([])` | `NEVER` |
| --- | --- | --- | --- |
| `defaultIfEmpty('fallback')` | Phát fallback rồi complete | Phát `[]` rồi complete | Không phát/không complete |
| `throwIfEmpty()` | Error (mặc định là `EmptyError`) | Phát `[]` rồi complete | Không phát/không complete |
| `isEmpty()` | `true` rồi complete | `false` rồi complete | Không phát/không complete |

## 5. Phân biệt nguồn không hoàn tất với một nguồn chậm

Không thể chỉ quan sát “5 giây chưa có dữ liệu” để **chứng minh** nguồn là `NEVER`. Request hợp lệ có thể phản hồi sau 6 giây, một WebSocket có thể im lặng hàng phút, và một nguồn có thể thực sự bị treo. Ứng dụng nên định nghĩa **thời hạn chờ hợp lý theo nghiệp vụ** và xử lý việc quá hạn bằng một trạng thái riêng.

### `timeout` đặt deadline cho thời điểm phát

```ts
import {
  catchError, NEVER, of, TimeoutError, timeout
} from 'rxjs';

const bounded$ = NEVER.pipe(
  timeout({ first: 3000 }),
  catchError(error => of(
    error instanceof TimeoutError
      ? 'Hết thời gian chờ'
      : 'Lỗi khác'
  ))
);

bounded$.subscribe(console.log);
// Khoảng 3 giây sau: "Hết thời gian chờ", rồi complete.
```

- `timeout({ first: 3000 })` yêu cầu **giá trị đầu tiên** xuất hiện trong khoảng chờ. Nếu không, nó error bằng `TimeoutError` và unsubscribe nguồn cũ.
- `timeout({ each: 3000 })` giới hạn khoảng cách chờ giữa các lần phát kế tiếp (bao gồm thời gian chờ lần đầu theo cách cấu hình tương ứng).
- `EMPTY` complete ngay, nên **không bị xem là timeout** chỉ vì không có `next`.
- Với `NEVER`, nếu không có cơ chế khác ngăn lại, deadline sẽ kích hoạt timeout.

**Timeout là chính sách của ứng dụng, không phải bằng chứng rằng nguồn không bao giờ có khả năng phát.** Sau 3 giây, ứng dụng quyết định không còn chờ nguồn đó. Nếu nguồn là Angular `HttpClient`, unsubscribe do `timeout` sẽ yêu cầu hủy HTTP đang chờ phía client; tác vụ phía server có thể vẫn đã xử lý một phần.

### Không nên dùng `take(1)` để giải quyết mọi nguồn im lặng

```ts
import { NEVER, take } from 'rxjs';

const stillNever$ = NEVER.pipe(take(1));
// Vẫn không phát/không complete, vì take(1) cần thấy ít nhất một next.
```

`take(1)` kết thúc sau **một giá trị**, không tạo deadline nếu nguồn hoàn toàn im lặng. Nếu cần giới hạn thời gian chờ, dùng `timeout`; nếu cần điều kiện hủy ngoài, dùng `takeUntil` hoặc quản lý subscription theo vòng đời.

## 6. `takeUntil`, `unsubscribe` và `finalize`: kết thúc khác nhau

`takeUntil(stop$)` khiến kết quả **complete** khi `stop$` phát một giá trị `next`. Nguồn đang được subscribe sẽ bị hủy theo teardown. Chỉ việc `stop$` **complete mà không phát** không kích hoạt `takeUntil`.

```ts
import { NEVER, Subject, takeUntil } from 'rxjs';

const stop$ = new Subject<void>();

NEVER.pipe(takeUntil(stop$)).subscribe({
  next: () => console.log('Không có next'),
  complete: () => console.log('Hoàn tất theo stop$')
});

stop$.next();
stop$.complete();
// Hoàn tất theo stop$
```

Trong khi đó, `subscription.unsubscribe()` chủ động đóng subscription nhưng **không gọi callback `complete`**.

### Đừng đo việc hủy bằng callback `complete`

```ts
import { finalize, interval, tap } from 'rxjs';

const subscription = interval(1000).pipe(
  tap({
    complete: () => console.log('Nguồn complete'),
    error: () => console.log('Nguồn error')
  }),
  finalize(() => console.log('Nguồn được dọn'))
).subscribe();

subscription.unsubscribe();
// Nguồn được dọn
// Không in "Nguồn complete" hay "Nguồn error".
```

**`finalize`** chạy khi subscription kết thúc bằng `complete`, `error` **hoặc unsubscribe**. Vì vậy, dùng `finalize` để dọn tài nguyên/log teardown; dùng `catchError` để xử lý đường lỗi; dùng `complete` khi thực sự cần biết nguồn kết thúc thành công.

| Kết thúc vì | Subscriber `complete` | Subscriber `error` | `finalize` | Nguồn còn hoạt động với subscription đó? |
| --- | --- | --- | --- | --- |
| `EMPTY` | Có | Không | Có | Không |
| `throwError` | Không | Có | Có | Không |
| `NEVER` vẫn đang được subscribe | Không | Không | Chưa | Có subscription đang chờ |
| Chủ động `unsubscribe()` | Không | Không | Có | Không |
| `takeUntil(stop$)` nhận `next` | Có (trên kết quả) | Không | Có | Không |

Trong ứng dụng thật, luôn phân biệt **thời gian tồn tại của Observable** với **vòng đời người nghe**. Nguồn dài hạn có thể hợp lệ; lỗi xuất hiện khi subscription vẫn sống sau khi không còn ai cần nó.

## 7. Nguồn rỗng và nguồn không hoàn tất khi kết hợp nhiều luồng

Các toán tử kết hợp luồng có quy tắc tiến triển khác nhau. Một nguồn nhỏ “không có dữ liệu” có thể quyết định cả màn hình có nhận được trạng thái cuối hay không.

### 7.1. `concat` chờ nguồn trước complete

```ts
import { concat, EMPTY, NEVER, of, throwError } from 'rxjs';

concat(EMPTY, of('B')).subscribe(console.log);
// B: nguồn EMPTY complete ngay, nên B được subscribe.

concat(NEVER, of('B')).subscribe(console.log);
// Không phát B: NEVER không complete.

concat(
  throwError(() => new Error('A lỗi')),
  of('B')
).subscribe({
  next: console.log,
  error: error => console.log('Error:', error.message)
});
// Error: A lỗi — B không được subscribe.
```

Khi đưa `FormControl.valueChanges` hoặc một `Subject` sống lâu vào vị trí nguồn đầu của `concat`, các nguồn sau thường **không chạy**, vì nguồn đầu không tự complete. Nếu chỉ cần snapshot, có thể dùng `take(1)` nhưng phải chắc chắn nguồn sẽ thực sự phát một giá trị.

### 7.2. `forkJoin` cần mỗi nguồn có ít nhất một giá trị **và** complete

```ts
import { EMPTY, forkJoin, NEVER, of } from 'rxjs';

forkJoin([of('A'), of('B')]).subscribe(console.log);
// ['A', 'B'], rồi complete.

forkJoin([EMPTY, of('B')]).subscribe({
  next: console.log,
  complete: () => console.log('Hoàn tất rỗng')
});
// Hoàn tất rỗng, KHÔNG có next: thiếu giá trị cuối của nguồn EMPTY.

forkJoin([NEVER, of('B')]).subscribe(console.log);
// Không có next/complete: một nguồn không bao giờ hoàn tất.
```

`forkJoin` không tự biến một nguồn rỗng thành `undefined`. Nếu cần một giá trị dự phòng, đặt `defaultIfEmpty(...)` **trong chính nguồn cần dự phòng** trước `forkJoin`:

```ts
import { defaultIfEmpty, EMPTY, forkJoin, of } from 'rxjs';

const dashboard$ = forkJoin({
  optionalCourses: EMPTY.pipe(defaultIfEmpty([] as string[])),
  appName: of('Learning Platform')
});

dashboard$.subscribe(console.log);
// { optionalCourses: [], appName: 'Learning Platform' }
```

Nhưng `defaultIfEmpty` không giải quyết `NEVER`: nếu nguồn chưa complete, giá trị dự phòng vẫn chưa được phát. Khi tích hợp API có nguy cơ treo, hãy xác định timeout/cancellation cho từng nguồn.

### 7.3. `combineLatest` cần mỗi nguồn phát ít nhất một lần

```ts
import { combineLatest, map, of, Subject } from 'rxjs';

const filterText$ = new Subject<string>();
const courses$ = of([{ id: 'c1', title: 'Angular' }]);

const filtered$ = combineLatest([courses$, filterText$]).pipe(
  map(([courses, text]) =>
    courses.filter(course => course.title.includes(text))
  )
);
// Chưa có next nếu filterText$ chưa từng phát một giá trị.
```

Trong Angular, `FormControl.valueChanges` cũng không tự phát giá trị khởi tạo. Dùng `startWith(control.value)`, `BehaviorSubject` hoặc Signal chuyển đổi phù hợp nếu tổ hợp cần snapshot ngay.

Một nguồn `EMPTY` trong `combineLatest` sẽ **không cung cấp giá trị ban đầu**; kết quả không thể phát một tổ hợp đầy đủ. Việc **khi nào tổ hợp complete** còn phụ thuộc những nguồn khác, vì thế không suy rằng mọi tổ hợp có `EMPTY` sẽ lập tức gửi `complete`. Nguồn `NEVER` cũng không có giá trị ban đầu; nếu nó không được thay thế/dừng, tổ hợp có thể đợi vô hạn.

### 7.4. Toán tử bậc cao có thể kẹt vì inner không complete

| Toán tử | Nếu một inner là `EMPTY` | Nếu inner là `NEVER` |
| --- | --- | --- |
| `switchMap` | Inner kết thúc ngay, outer vẫn có thể nhận sự kiện mới | Inner chờ mãi, **nhưng** sự kiện outer mới có thể unsubscribe và thay bằng inner khác |
| `mergeMap` | Inner hoàn tất không phát; inner khác vẫn có thể chạy | Inner đó còn mở; kết quả chung có thể không complete kể cả khi outer complete |
| `concatMap` | Hàng đợi chuyển sang phần tử kế tiếp | Hàng đợi **kẹt ở inner này**, phần tử sau không được xử lý |
| `exhaustMap` | Sẵn sàng nhận sự kiện tiếp theo sau khi inner complete | Các sự kiện outer sau bị bỏ qua cho đến khi inner kết thúc, có thể là mãi mãi |

**Ví dụ:** nếu `exhaustMap` dùng một Promise không bao giờ settle, mọi cú nhấn “Thử lại” sau đó bị bỏ qua. Cần đảm bảo tác vụ có đường kết thúc hữu hạn hoặc deadline/hủy đúng vị trí, ví dụ `timeout` **bên trong** inner và `catchError` biến TimeoutError thành trạng thái có thể hiển thị.

## 8. Đường lỗi bên trong và bên ngoài `switchMap`

Một nguồn dài hạn như luồng thay đổi tìm kiếm cần sống qua nhiều HTTP request. Nếu đặt `catchError` **ngoài** `switchMap` rồi trả `of([])`, lỗi đầu tiên có thể làm **toàn bộ luồng tìm kiếm complete**. Ngược lại, đặt `catchError` **bên trong** từng HTTP để lỗi của một request không chấm dứt subscription tới sự kiện từ khóa.

```ts
import { catchError, of, switchMap } from 'rxjs';

// Không thích hợp nếu muốn nghe từ khóa sau lỗi:
const stopsAfterError$ = queryChanges$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', { params: { q: query } })
  ),
  catchError(() => of<Course[]>([])) // Thay cả luồng rồi complete.
);

// Mỗi request có đường lỗi riêng:
const keepsListening$ = queryChanges$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', { params: { q: query } }).pipe(
      catchError(() => of<Course[]>([]))
    )
  )
);
```

Mẫu thứ hai vẫn cần được cải thiện: trả `[]` khi lỗi khiến UI không phân biệt **API thành công nhưng rỗng** với **HTTP thất bại**. Nên chuyển thành union trạng thái, và nếu có deadline thì phân biệt cả **timeout**.

## 9. Angular hoàn chỉnh: phân loại `empty`, `error` và `timeout`

Giả định ứng dụng đã cấu hình `provideHttpClient()` và API `GET /api/courses?q=...` trả về **một mảng `Course[]`**. Component dưới đây có các yêu cầu:

1. Query dưới hai ký tự chuyển về `idle`, đồng thời hủy tìm kiếm đang chạy.
2. Query hợp lệ phát `loading` ngay; đợi 200 ms để hạn chế request.
3. Khi nhận response `[]`, hiển thị `empty`; nhận mảng có mục thì `success`.
4. HTTP error thì `error`; không có response trong 3 giây sau khi HTTP được subscribe thì `timeout`.
5. Nhập query mới sau lỗi hoặc timeout vẫn tiếp tục tìm kiếm.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap, TimeoutError, timeout, timer
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { status: 'idle'; courses: Course[] }
  | { status: 'loading'; courses: Course[] }
  | { status: 'empty'; courses: Course[] }
  | { status: 'success'; courses: Course[] }
  | { status: 'timeout'; courses: Course[]; message: string }
  | { status: 'error'; courses: Course[]; message: string };

const idle: SearchState = { status: 'idle', courses: [] };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Tìm khóa học
      <input [formControl]="query" />
    </label>

    @if (state(); as current) {
      @switch (current.status) {
        @case ('idle') { <p>Nhập ít nhất hai ký tự.</p> }
        @case ('loading') { <p>Đang tìm kiếm...</p> }
        @case ('empty') { <p>Không tìm thấy khóa học.</p> }
        @case ('timeout') { <p role="alert">{{ current.message }}</p> }
        @case ('error') { <p role="alert">{{ current.message }}</p> }
        @case ('success') {
          @for (course of current.courses; track course.id) {
            <p>{{ course.title }}</p>
          }
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = new FormControl('', { nonNullable: true });

  readonly state$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>(idle);
      }

      return timer(200).pipe(
        switchMap(() =>
          this.http.get<Course[]>('/api/courses', {
            params: { q: query }
          }).pipe(
            timeout({ first: 3000 })
          )
        ),
        map((courses): SearchState =>
          courses.length === 0
            ? { status: 'empty', courses: [] }
            : { status: 'success', courses }
        ),
        catchError((error: unknown) =>
          of<SearchState>(
            error instanceof TimeoutError
              ? {
                  status: 'timeout',
                  courses: [],
                  message: 'Máy chủ phản hồi quá chậm.'
                }
              : {
                  status: 'error',
                  courses: [],
                  message: 'Không thể tải danh sách khóa học.'
                }
          )
        ),
        startWith({ status: 'loading', courses: [] } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.state$, { initialValue: idle });
}
```

**Vì sao vị trí operator đúng quan trọng:**

- `switchMap` ngoài thấy **mọi query mới**, kể cả query ngắn/rỗng. Nó hủy timer và HTTP của query cũ ngay khi query thay đổi. Nếu `filter(query => query.length >= 2)` đặt trước `switchMap`, một query bị xóa có thể không hủy HTTP cũ.
- `timer(200)` trì hoãn **lúc bắt đầu HTTP**. Timeout 3 giây chỉ tính **từ khi HTTP được subscribe**, vì `timeout` đặt trong HTTP; không tính cả 200 ms chờ gõ ổn định.
- Response `[]` **đã phát một giá trị hợp lệ**, nên được phân loại `empty`. HTTP lỗi được `catchError` chuyển sang `error`. HTTP không phát giá trị trước deadline được `timeout` chuyển thành `TimeoutError` rồi `timeout` state.
- `catchError` nằm trong **Observable con do `switchMap` ngoài tạo**. Một query lỗi không làm `valueChanges` kết thúc, nên người dùng có thể thử lại.
- `toSignal` subscribe trong injection context của component, cung cấp state hiện tại và mặc định dọn subscription khi component bị hủy. Angular `HttpClient` gắn teardown với việc hủy request đang chạy.

**Giới hạn của giả định:** kiểu `http.get<Course[]>` là khai báo TypeScript, không tự xác thực JSON. Nếu endpoint có thể trả `null`, object sai cấu trúc hoặc HTTP 204 không có body, nên dùng `get<unknown>` và kiểm định schema trước khi đọc `courses.length`. Không coi response rỗng về mặt HTTP luôn tương đương mảng `[]`.

### Ví dụ về thời gian và chuyển trạng thái

```text
t = 0 ms     query "angular"   -> loading; bắt đầu timer 200 ms
t = 200 ms   vẫn cùng query    -> subscribe HTTP A, bắt đầu deadline 3000 ms
t = 700 ms   HTTP A trả []     -> empty (không phải error)
t = 900 ms   query "rxjs"      -> loading; timer mới
t = 1100 ms  HTTP B bắt đầu
t = 4100 ms  B chưa phát       -> timeout; subscription HTTP B được dọn
t = 4300 ms  query "signals"   -> loading; có thể tìm kiếm tiếp
t = ...      HTTP C error 503  -> error; sau đó vẫn nghe query mới
```

Đây là **hợp đồng thời gian của ứng dụng**, không phải bằng chứng HTTP B là `NEVER` về bản chất. Ở thời điểm 4100 ms, ứng dụng quyết định không chờ B nữa. Nếu query mới xuất hiện trước deadline, `switchMap` có thể hủy B; trường hợp hủy do query mới **không phải lỗi timeout** và không nên hiển thị thông báo lỗi của B.

## 10. NgRx Effects: phát action phân biệt thành công rỗng, lỗi và hết hạn

Khi nhiều component cùng dùng danh sách khóa học, NgRx Store có thể giữ trạng thái chung. **Reducer đồng bộ và thuần** chuyển state theo action; Effect xử lý HTTP và phát action tương ứng. Cần catch lỗi **trong request của mỗi action tìm kiếm** để Effect tiếp tục nghe action về sau.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import {
  catchError, map, of, switchMap, TimeoutError, timeout
} from 'rxjs';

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
export const searchEmpty = createAction('[Courses API] Search Empty');
export const searchTimedOut = createAction('[Courses API] Search Timed Out');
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
    switchMap(({ query }) => {
      const cleaned = query.trim();

      if (cleaned.length < 2) {
        return of(searchCleared());
      }

      return this.http.get<Course[]>('/api/courses', {
        params: { q: cleaned }
      }).pipe(
        timeout({ first: 3000 }),
        map(courses =>
          courses.length === 0
            ? searchEmpty()
            : searchSucceeded({ courses })
        ),
        catchError((error: unknown) => of(
          error instanceof TimeoutError
            ? searchTimedOut()
            : searchFailed({
                message: 'Không tải được khóa học.'
              })
        ))
      );
    })
  ));
}
```

Reducer của feature sẽ ánh xạ `searchRequested` thành `loading`, `searchCleared` thành `idle`, `searchEmpty` thành `empty`, `searchSucceeded` thành `success`, `searchTimedOut` thành `timeout` và `searchFailed` thành `error`. Cách này **không biến một response `[]` thành lỗi** và không để thao tác tìm kiếm tiếp theo mất người nghe chỉ vì lần trước timeout.

Vì `switchMap` chỉ biết có query mới khi action `searchRequested` mới **thực sự được dispatch**, nếu component debounce trước khi dispatch thì request cũ có thể còn chạy trong khoảng debounce đó. Hãy xác định ở đâu phát tín hiệu thay đổi query để đáp ứng yêu cầu hủy cũ. Với thao tác ghi dữ liệu, không dùng unsubscribe như bảo đảm hoàn tác thay đổi phía server.

## 11. Kiểm thử nguồn rỗng, lỗi và nguồn không hoàn tất bằng `TestScheduler`

`TestScheduler` dùng thời gian ảo và marble để quan sát **giá trị**, **`error`**, **`complete`** và **subscription**. Trong ký hiệu thường dùng: `a` là một lần `next`, `|` là `complete`, `#` là `error`, `-` là một frame thời gian ảo. Đối với nguồn im lặng vô hạn, phải đặt **thời điểm unsubscribe** để test kết thúc một cách chủ động.

### 11.1. So sánh `EMPTY`, `NEVER` và `throwError`

```ts
import { TestScheduler } from 'rxjs/testing';

it('phân biệt complete rỗng, nguồn im lặng và error', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const empty$ = cold('|');
    const never$ = cold('----------'); // Không next/complete/error.
    const failure = new Error('Mất kết nối');
    const error$ = cold('--#', undefined, failure);

    expectObservable(empty$).toBe('|');
    expectObservable(never$, '^----!').toBe('-----');
    expectSubscriptions(never$.subscriptions).toBe('^----!');
    expectObservable(error$).toBe('--#', undefined, failure);
  });
});
```

Trong test này, subscription vào `never$` được chủ động hủy ở frame 5. **Không có `complete` trước thời điểm hủy**, nên chuỗi kỳ vọng không có ký hiệu `|`. Với `empty$`, `|` xảy ra ngay frame 0. Với `error$`, `#` xảy ra ở frame 2.

### 11.2. Giá trị dự phòng chỉ xuất hiện khi complete rỗng

```ts
import { defaultIfEmpty, of } from 'rxjs';

it('defaultIfEmpty không coi mảng rỗng là nguồn rỗng', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const noValues$ = cold('---|');
    const hasEmptyArray$ = cold('--a|', { a: [] as string[] });

    expectObservable(
      noValues$.pipe(defaultIfEmpty('fallback'))
    ).toBe('---(f|)', { f: 'fallback' });

    expectObservable(
      hasEmptyArray$.pipe(defaultIfEmpty(['fallback']))
    ).toBe('--a|', { a: [] as string[] });
  });
});
```

### 11.3. Timeout biến sự im lặng thành một đường lỗi có kiểm soát

```ts
import { catchError, NEVER, of, timeout } from 'rxjs';

it('đổi nguồn không phát thành trạng thái timeout', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ expectObservable }) => {
    const state$ = NEVER.pipe(
      timeout({ first: 5, scheduler }),
      catchError(() => of('timeout'))
    );

    expectObservable(state$).toBe('-----(t|)', { t: 'timeout' });
  });
});
```

**Vì sao test này không chờ thật 5 ms?** `timeout` nhận `scheduler` ảo và `TestScheduler.run` điều khiển thời gian. Kết quả kiểm chứng **chính sách deadline**, không nhằm chứng minh một kết nối thực sự sẽ không bao giờ phát.

### 11.4. Inner lỗi nhưng nguồn sự kiện ngoài vẫn tồn tại

```ts
import { catchError, of, switchMap } from 'rxjs';

it('HTTP lỗi một lượt không chặn sự kiện tìm kiếm mới', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const queries$ = hot('-a----b---|', {
      a: 'bad',
      b: 'good'
    });

    const result$ = queries$.pipe(
      switchMap(query =>
        (query === 'bad'
          ? cold('--#', undefined, new Error('API lỗi'))
          : cold('--s|', { s: 'success' })
        ).pipe(
          catchError(() => of('error'))
        )
      )
    );

    expectObservable(result$).toBe('---e----s-|', {
      e: 'error',
      s: 'success'
    });
    expectSubscriptions(queries$.subscriptions).toBe('^---------!');
  });
});
```

Lỗi A xảy ra ở frame 3, được catch bên trong; sự kiện B ở frame 6 vẫn tạo inner mới và phát thành công ở frame 8. Nếu đặt `catchError` sau `switchMap` và trả `of('error')`, luồng kết quả có thể complete ngay frame 3 nên không có B.

## 12. Angular `HttpTestingController`: success rỗng, error, timeout và thử lại

Test cho `CourseSearchComponent` ở mục 9 dùng `fakeAsync/tick` để điều khiển 200 ms đợi query và 3000 ms deadline, còn `HttpTestingController` để điều khiển các response.

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { CourseSearchComponent } from './course-search.component';

it('phân biệt empty/error/timeout và vẫn nhận query mới', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CourseSearchComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const fixture = TestBed.createComponent(CourseSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  // Thành công với mảng rỗng.
  component.query.setValue('angular');
  expect(component.state().status).toBe('loading');
  tick(200);
  const emptyRequest = http.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'angular'
  );
  emptyRequest.flush([]);
  expect(component.state().status).toBe('empty');

  // HTTP lỗi: state phải là error, không phải empty.
  component.query.setValue('rxjs');
  tick(200);
  const errorRequest = http.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'rxjs'
  );
  errorRequest.flush({ message: 'Unavailable' }, {
    status: 503,
    statusText: 'Service Unavailable'
  });
  expect(component.state().status).toBe('error');

  // HTTP không có response trước deadline -> timeout.
  component.query.setValue('signals');
  tick(200);
  const slowRequest = http.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'signals'
  );
  tick(3000);
  expect(component.state().status).toBe('timeout');
  expect(slowRequest.cancelled).toBeTrue();

  // Vẫn tìm kiếm được sau cả lỗi và timeout.
  component.query.setValue('ngrx');
  tick(200);
  const nextRequest = http.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'ngrx'
  );
  nextRequest.flush([{ id: '1', title: 'NgRx nhập môn' }]);
  expect(component.state().status).toBe('success');
  expect(component.state().courses[0].id).toBe('1');

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
}));
```

Test này kiểm tra **ba đường kết thúc khác nhau**: HTTP trả `[]` (thành công rỗng), HTTP trả lỗi 503 (đường error), HTTP không có response và bị `timeout` hủy (đường timeout). Nó cũng xác nhận outer `valueChanges` vẫn hoạt động sau những nhánh lỗi. Một test bổ sung nên kiểm tra người dùng xóa query trong lúc request pending: `switchMap` hủy request và chuyển `idle`, không phát `error` cho request cũ.

## 13. Gỡ lỗi một giao diện cứ hiện loading

Khi nhận phản ánh “spinner cứ quay” trong một pipeline Observable, hãy kiểm theo thứ tự:

1. **Nguồn có subscribe không?** `HttpClient.get` là cold; nếu không có `subscribe`, `AsyncPipe` hoặc `toSignal` thì HTTP chưa chạy.
2. **Có lần `next` nào không?** Dùng `tap({ next })` ở ranh giới phù hợp để quan sát; đừng coi một request `[]` là không có next.
3. **Có `complete` không?** `EMPTY` complete; `NEVER` không; `Subject` hay `valueChanges` thường sống dài hạn.
4. **Có `error` không?** Một lỗi chưa catch có thể kết thúc subscription. Catch ngoài `switchMap` có thể làm luồng tìm kiếm dừng sau lỗi đầu.
5. **Có bị unsubscribe trước khi hoàn tất không?** `switchMap`, `takeUntilDestroyed`, timeout và hành động người dùng có thể hủy nhánh cũ một cách hợp lệ.
6. **UI có trạng thái terminal cho mọi nhánh không?** `catchError(() => EMPTY)` hoặc `filter` làm mất giá trị có thể khiến UI không nhận bất kỳ state mới nào.
7. **Nguồn có deadline/stop condition thích hợp không?** Với HTTP, cần timeout và chính sách retry; với WebSocket, không nên ép nó complete chỉ để tắt spinner — hãy có sự kiện “kết nối thành công” riêng.

Để log vòng đời mà không làm biến đổi dữ liệu:

```ts
import { finalize, tap } from 'rxjs';

const observed$ = source$.pipe(
  tap({
    next: value => console.log('next', value),
    error: error => console.error('error', error),
    complete: () => console.log('complete')
  }),
  finalize(() => console.log('teardown'))
);
```

**`finalize` không xác định nguyên nhân kết thúc**: phải kết hợp với log `error`/`complete` hoặc hành vi chủ động unsubscribe của app. Trong sản phẩm thực tế, tránh log dữ liệu nhạy cảm hay bật logging quá nhiều ở môi trường production.

## 14. Các nhầm lẫn cần tránh

| Nhầm lẫn | Điều xảy ra thật | Cách làm đúng |
| --- | --- | --- |
| “`of([])` và `EMPTY` như nhau.” | `of([])` có một lần `next`; `EMPTY` không có | Phân biệt thành công rỗng với không phát dữ liệu |
| “`NEVER` tương đương `EMPTY` nhưng chậm hơn.” | `NEVER` không có tín hiệu complete để bước tiếp theo chạy | Xác định deadline hoặc điều kiện dừng |
| “`defaultIfEmpty` xử lý `NEVER`.” | Toán tử chờ `complete` để phát mặc định | Dùng `timeout` hoặc hủy khi chờ quá lâu |
| “`filter` bỏ hết giá trị thì tự dừng.” | Nguồn có thể vẫn đang chạy | Theo dõi complete/unsubscribe; dọn subscription |
| “`take(1)` luôn cho kết quả cuối.” | Với `EMPTY` có thể complete rỗng, với `NEVER` chờ vô hạn | Dùng `firstValueFrom`/`throwIfEmpty` và deadline nếu cần |
| “`forkJoin` gặp `EMPTY` thì trả `undefined`.” | Tổ hợp có thể complete **không phát** | `defaultIfEmpty` bên trong nguồn tùy chọn |
| “`concat` chuyển sang B sau lần phát đầu của A.” | Nó chờ **A complete** | Dùng `take(1)` nếu chỉ cần một giá trị A |
| “`catchError(() => of([]))` ở đâu cũng an toàn.” | Catch bên ngoài có thể kết thúc luồng event dài hạn | Catch trong inner của từng request |
| “`catchError(() => EMPTY)` bảo đảm spinner biến mất.” | Không có `next` state lỗi nên spinner có thể đứng yên | Phát state `error` hoặc `timeout` rõ ràng |
| “`timeout` chứng minh server chết.” | Timeout chỉ là deadline do client đặt | Hiển thị timeout; cho retry/hủy thích hợp |
| “`unsubscribe` gọi callback `complete`.” | Teardown chạy nhưng complete callback không tự được gọi | Dùng `finalize` cho dọn tài nguyên |
| “`firstValueFrom(NEVER)` sẽ trả `undefined`.” | Promise có thể chờ vô hạn | Dùng `timeout` hoặc nguồn hữu hạn |
| “Hủy HTTP client chắc chắn hoàn tác thao tác server.” | Server có thể đã nhận và xử lý | Thiết kế idempotency/kiểm tra trạng thái server |

## 15. Bài tập tự luyện

### Bài 1 — Phân loại nguồn

Cho năm nguồn `of([])`, `EMPTY`, `NEVER`, `throwError(() => new Error('E'))`, và `of(1, 2)`. Với từng nguồn, ghi rõ số lần `next`, có `complete` không, có `error` không. Nguồn nào có thể làm `lastValueFrom` chờ mãi?

### Bài 2 — Lỗi từ `defaultIfEmpty`

Vì sao `NEVER.pipe(defaultIfEmpty('fallback'))` không phát `'fallback'`? Sửa để sau 2 giây không có giá trị đầu, giao diện hiển thị thông báo timeout.

### Bài 3 — `forkJoin` với nguồn tùy chọn

Cho API A trả `Observable<User>` hữu hạn, nguồn B trả `EMPTY` vì chưa có tùy chọn của người dùng. Hãy viết `forkJoin` có khả năng phát `{ user, preferences: null }` khi A thành công. Nếu B thành `NEVER`, sửa thêm chính sách deadline cho B.

### Bài 4 — Phân biệt hết hạn và hủy

Query A được gửi, sau 100 ms người dùng chuyển sang query B. `switchMap` hủy HTTP A. Có nên phát state `error` cho A không? Nếu A dùng `from(Promise)` không có `AbortSignal` thì công việc A có chắc dừng không?

### Bài 5 — Marble testing

Trong `TestScheduler`, dự đoán:

- `cold('|').pipe(defaultIfEmpty('x'))`.
- `cold('--a|', { a: [] }).pipe(defaultIfEmpty(['x']))`.
- `NEVER.pipe(timeout({ first: 5, scheduler }), catchError(() => of('t')))`.

Ghi marble kỳ vọng và giải thích điều kiện phát của mỗi pipeline.

### Bài 6 — Thiết kế state Angular

Một API có thể (a) trả `[]`, (b) trả dữ liệu có mục, (c) trả 503, (d) không phát phản hồi trước 3 giây. Hãy đề xuất một kiểu `SearchState` và vị trí của `map`, `timeout`, `catchError`, `switchMap`, `startWith` để biểu diễn đầy đủ. Giải thích vì sao không nên đặt `filter(query.length >= 2)` trước `switchMap` nếu query ngắn phải hủy request cũ.

### Đáp án gợi ý

1. `of([])` có một `next` và complete; `EMPTY` không next nhưng complete; `NEVER` không next/error/complete; `throwError` chỉ error; `of(1,2)` có hai next rồi complete. `lastValueFrom(NEVER)` có thể chờ mãi.
2. `defaultIfEmpty` chờ complete; `NEVER` không complete. Thêm `timeout({ first: 2000 })`, bắt `TimeoutError` bên trong nhánh cần xử lý và phát state timeout.
3. `forkJoin({ user: user$, preferences: preferences$.pipe(defaultIfEmpty(null)) })`. Nếu B có thể `NEVER`, thêm `timeout` rồi xử lý riêng timeout thành fallback/đường lỗi theo nghiệp vụ trước khi forkJoin.
4. Không: hủy vì query mới là hành vi bình thường. `switchMap` bỏ kết quả cũ; `from(Promise)` không tự abort tác vụ gốc nếu Promise không cung cấp cancellation.
5. Lần lượt `(x|)`, `--a|` với `a = []`, và `-----(t|)`. Nguồn đầu complete rỗng; nguồn thứ hai đã phát một mảng rỗng; nguồn thứ ba chỉ có kết quả sau deadline.
6. Sử dụng union `idle/loading/empty/success/error/timeout`, với `switchMap` ngoài xử lý **mọi query mới**; trong nhánh query hợp lệ, HTTP `timeout` và `map` phân loại dữ liệu; `catchError` bên trong chuyển lỗi; `startWith(loading)` phát ngay. Lọc mất query rỗng sẽ làm request cũ không bị hủy.

## 16. Ghi nhớ

**Nguồn rỗng** (`EMPTY`) có nghĩa là **đã hoàn tất nhưng chưa phát**. **Nguồn không bao giờ hoàn tất** (`NEVER`) không phát và không có tín hiệu kết thúc. **Nguồn lỗi** phát `error` và kết thúc subscription; **`unsubscribe`** là hành động hủy từ người nghe, không đồng nghĩa `complete`. `of([])` vẫn là một kết quả thành công đã phát dữ liệu.

Khi phối hợp Signals, RxJS và NgRx trong Angular, hãy tạo trạng thái hiển thị riêng cho kết quả rỗng, lỗi và quá hạn; bắt lỗi ở đúng nhánh tác vụ; xác định deadline và cơ chế hủy phù hợp; sau đó kiểm thử cả **`next`, `error`, `complete` và subscription teardown**. Chỉ kiểm giá trị hiển thị tại một thời điểm sẽ bỏ sót những lỗi mà luồng đã hoàn tất quá sớm hoặc vẫn chờ vô hạn.

## Tài liệu tham khảo

- [RxJS — EMPTY](https://rxjs.dev/api/index/const/EMPTY), [NEVER](https://rxjs.dev/api/index/const/NEVER) và [throwError](https://rxjs.dev/api/index/function/throwError): các nguồn dùng để mô phỏng ba đường kết thúc.
- [RxJS — defaultIfEmpty](https://rxjs.dev/api/operators/defaultIfEmpty), [throwIfEmpty](https://rxjs.dev/api/operators/throwIfEmpty) và [isEmpty](https://rxjs.dev/api/operators/isEmpty): phát hiện nguồn không có giá trị.
- [RxJS — timeout](https://rxjs.dev/api/operators/timeout), [takeUntil](https://rxjs.dev/api/operators/takeUntil), [finalize](https://rxjs.dev/api/operators/finalize): deadline, dừng và teardown.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): thay thế Observable lỗi tại ranh giới mong muốn.
- [RxJS — forkJoin](https://rxjs.dev/api/index/function/forkJoin), [concat](https://rxjs.dev/api/index/function/concat): cách kết hợp phụ thuộc vào `complete`.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): thời gian ảo và kiểm tra subscription.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): Observable HTTP, phản hồi và việc hủy khi unsubscribe.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và vòng đời.
- [NgRx — Effects](https://ngrx.io/guide/effects): ghép action với công việc bất đồng bộ và xử lý lỗi.
