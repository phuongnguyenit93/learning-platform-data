# Xử lý error hoặc complete trên Subject và tác động đến người đăng ký sau

Trong ứng dụng Angular, một `Subject` thường được dùng để phát sự kiện tìm kiếm, thông báo thay đổi trạng thái hoặc truyền tín hiệu giữa các thành phần trong cùng một phạm vi. Nhưng nếu gọi `subject.error(...)` hoặc `subject.complete()`, điều gì xảy ra với những người đang đăng ký? Người đăng ký **sau thời điểm đó** có còn nhận được dữ liệu mới, giá trị cuối cùng hoặc thông báo kết thúc hay không?

Đây là bài học thuộc chương **Subject và multicast** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ, bất đồng bộ; quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài này làm rõ **vòng đời kết thúc của Subject**, cách các biến thể lưu/phát lại dữ liệu, và cách xử lý lỗi mà không vô tình đóng một luồng sự kiện còn cần sử dụng.

## 1. Subject là nguồn phát đa người nhận

`Subject<T>` của RxJS đồng thời đóng hai vai trò:

- **Observable:** nơi các observer có thể `subscribe` để nhận thông báo.
- **Observer:** nơi mã khác có thể gọi `next(value)`, `error(reason)` hoặc `complete()` để phát thông báo.

Không giống một Observable lạnh mà mỗi đăng ký thường khởi tạo producer riêng, một `Subject` thông thường **multicast**: khi `next` được gọi, những subscriber đang hoạt động cùng nhận một thông báo.

```ts
import { Subject } from 'rxjs';

const updates$ = new Subject<string>();

const left = updates$.subscribe({
  next: value => console.log('Trái:', value),
});

const right = updates$.subscribe({
  next: value => console.log('Phải:', value),
});

updates$.next('Đang tải');
// Trái: Đang tải
// Phải: Đang tải

left.unsubscribe();

updates$.next('Đã tải');
// Phải: Đã tải

right.unsubscribe();
```

`left.unsubscribe()` chỉ dừng **một người đăng ký**; nó không làm `Subject` hoàn thành và không tự hủy `right`. Nếu vẫn còn hoạt động, `updates$` có thể tiếp tục phát cho những người đăng ký khác.

Một `Subject` thông thường **không phát lại lịch sử** cho người đăng ký muộn:

```ts
const events$ = new Subject<number>();

events$.next(1); // Chưa có subscriber: giá trị 1 không được giữ lại.

events$.subscribe(value => console.log('Nhận:', value));
events$.next(2); // Nhận: 2
```

Để hiểu subscriber đến sau `complete` hoặc `error`, cần nhớ hợp đồng thông báo của Observable.

## 2. `next`, `error` và `complete` là ba loại thông báo khác nhau

Một luồng Observable có thể có **0 hoặc nhiều** thông báo `next`, rồi có **tối đa một** thông báo kết thúc: `complete` hoặc `error`. Sau khi đã kết thúc, không còn thông báo `next` nào được chuyển tiếp.

```text
Đang hoạt động:
    next(A) → next(B) → next(C) → ...

Kết thúc bình thường:
    next(A) → next(B) → complete()

Kết thúc lỗi:
    next(A) → next(B) → error(E)
```

`complete` và `error` **loại trừ nhau**: đã `complete` thì không `error` tiếp, và ngược lại.

| Thao tác trên Subject | Subscriber hiện tại nhận gì? | Subject sau đó | Subscriber đăng ký muộn nhận gì? |
| --- | --- | --- | --- |
| `next(value)` | `next(value)` | Tiếp tục hoạt động | Chỉ giá trị mới sau khi đăng ký |
| `complete()` | `complete`, không có `error` | Kết thúc bình thường | `complete` ngay khi đăng ký; không nhận giá trị cũ |
| `error(err)` | `error(err)`, không có `complete` | Kết thúc lỗi | `error(err)` ngay khi đăng ký; không nhận giá trị cũ |
| `subscription.unsubscribe()` | Chỉ subscriber tương ứng ngừng nhận | Subject vẫn hoạt động nếu chưa kết thúc | Có thể đăng ký và nhận các sự kiện tương lai |

Bảng nói về **`Subject` thông thường**, chưa áp dụng cho các biến thể có bộ nhớ như `ReplaySubject` hoặc `AsyncSubject`.

Có một điểm cần tách bạch: `unsubscribe()` là hành động hủy đăng ký do consumer thực hiện; nó **không phát** thông báo `complete` cho observer. Còn `subject.complete()` phát tín hiệu kết thúc đến những observer đang hoạt động và khiến mọi lần đăng ký mới cũng kết thúc tức thời.

## 3. Gọi `complete()` trên Subject

`complete()` tuyên bố **nguồn đã kết thúc bình thường** và sẽ không cung cấp thêm giá trị nữa.

```ts
import { Subject } from 'rxjs';

const bus$ = new Subject<number>();
const earlyLog: string[] = [];
const lateLog: string[] = [];

bus$.subscribe({
  next: value => earlyLog.push(`next:${value}`),
  error: err => earlyLog.push(`error:${err.message}`),
  complete: () => earlyLog.push('complete'),
});

bus$.next(10);
bus$.next(20);
bus$.complete();

bus$.subscribe({
  next: value => lateLog.push(`next:${value}`),
  error: err => lateLog.push(`error:${err.message}`),
  complete: () => lateLog.push('complete'),
});

console.log(earlyLog); // ['next:10', 'next:20', 'complete']
console.log(lateLog);  // ['complete']
```

Với `Subject` thông thường, subscriber đăng ký **sau khi nguồn đã hoàn thành** nhận callback `complete` ngay trong quá trình đăng ký. Nó không nhận `10` hoặc `20`, vì các giá trị đã phát trước đó không được lưu để phát lại.

Sau khi `complete()`, một `next` mới **không thể tiếp tục phát giá trị** tới các subscriber của Subject đã kết thúc. Muốn bắt đầu một vòng sự kiện mới, cần thiết kế một nguồn mới với vòng đời mới; không thể “mở lại” Subject cũ bằng `next` hay `subscribe`.

### Phân biệt `complete()` với “không có dữ liệu”

```ts
import { Subject } from 'rxjs';

const data$ = new Subject<string>();

data$.subscribe({
  next: value => console.log('Dữ liệu:', value),
  complete: () => console.log('Nguồn kết thúc'),
});

data$.complete(); // Chỉ in: Nguồn kết thúc
```

`complete()` không tương đương với `next('')`, `next(null)`, `next([])` hay `next(undefined)`. Nếu một thành phần cần biết **“kết quả hợp lệ hiện tại là danh sách rỗng”**, hãy phát một giá trị thể hiện danh sách rỗng; chỉ dùng `complete()` nếu không còn sự kiện tiếp theo của nguồn đó.

### Thời điểm đăng ký có ý nghĩa

```text
Thời gian ───────────────────────────────────────────►

Subject:        next(1) ── next(2) ── complete()
Observer A:  ↑ subscribe      nhận 1, 2, complete
Observer B:              ↑ subscribe   nhận 2, complete
Observer C:                                      ↑ subscribe
                                                  nhận complete
```

Với `Subject` thông thường, observer C không nhận lại `next(1)` hoặc `next(2)`.

## 4. Gọi `error()` trên Subject

`subject.error(err)` báo **nguồn đã thất bại**. Nó gửi thông báo lỗi cho các subscriber đang hoạt động và kết thúc nguồn theo đường lỗi.

```ts
import { Subject } from 'rxjs';

const notifications$ = new Subject<string>();
const earlyLog: string[] = [];
const lateLog: string[] = [];
const failure = new Error('Mất kết nối nguồn thông báo');

notifications$.subscribe({
  next: value => earlyLog.push(`next:${value}`),
  error: err => earlyLog.push(`error:${err.message}`),
  complete: () => earlyLog.push('complete'),
});

notifications$.next('Sự kiện đầu tiên');
notifications$.error(failure);

notifications$.subscribe({
  next: value => lateLog.push(`next:${value}`),
  error: err => lateLog.push(`error:${err.message}`),
  complete: () => lateLog.push('complete'),
});

console.log(earlyLog);
// ['next:Sự kiện đầu tiên', 'error:Mất kết nối nguồn thông báo']

console.log(lateLog);
// ['error:Mất kết nối nguồn thông báo']
```

Subscriber muộn nhận lỗi đã kết thúc Subject ngay khi gọi `subscribe`. Với `Subject` thông thường, nó không được phát lại giá trị `next` cũ.

**Không gọi `complete` sau `error`.** Một Subject đã kết thúc bằng lỗi không thể được phục hồi bằng cách tiếp tục `next(...)`. Nếu lỗi chỉ xảy ra ở **một request HTTP** nhưng nguồn phát lệnh tìm kiếm còn cần hoạt động, thường không nên chuyển lỗi đó thành `subject.error(err)` trên bus sự kiện dùng chung.

### `error()` khác `next({ kind: 'error' })`

Hai đoạn sau có ý nghĩa rất khác nhau:

```ts
import { Subject } from 'rxjs';

// 1) Kết thúc toàn bộ bus; subscriber cũ/mới nhận lỗi.
const fatalBus$ = new Subject<string>();
fatalBus$.subscribe({
  next: value => console.log('fatal next:', value),
  error: err => console.log('fatal error:', err.message),
});

fatalBus$.error(new Error('Nguồn không thể tiếp tục'));

// 2) Lỗi của một tác vụ là DỮ LIỆU; bus tiếp tục hoạt động.
type TaskEvent =
  | { readonly kind: 'success'; readonly value: string }
  | { readonly kind: 'failure'; readonly message: string };

const taskBus$ = new Subject<TaskEvent>();

taskBus$.subscribe({
  next: event => console.log('task event:', event),
  error: err => console.log('bus failed:', err),
});

taskBus$.next({ kind: 'failure', message: 'Request A thất bại' });
taskBus$.next({ kind: 'success', value: 'Request B thành công' });
```

Trong ví dụ thứ hai, `failure` là **một giá trị nghiệp vụ đi qua kênh `next`**. Bus vẫn có thể phát sự kiện kế tiếp. Đây thường là lựa chọn phù hợp cho những lỗi có thể phục hồi trong ứng dụng.

Cũng cần phân biệt `subject.error(err)` với `throwError(() => err)`: `throwError` tạo một Observable phát lỗi cho **mỗi lần đăng ký**, còn `error` trên Subject đưa **một Subject chia sẻ** vào trạng thái kết thúc lỗi, ảnh hưởng tới tất cả subscriber hiện tại và sau này.

## 5. So sánh subscriber đến sớm và đến muộn

Xét một nguồn phát hai giá trị `A`, `B`, sau đó kết thúc. Dấu `|` là `complete`, dấu `#` là `error`.

```text
Nguồn Subject đã có subscriber:
                      A ── B ── |
subscriber từ đầu:     A ── B ── |
subscriber sau A:           B ── |
subscriber sau |:                 |

Nguồn Subject kết thúc lỗi:
                      A ── B ── #
subscriber từ đầu:     A ── B ── #
subscriber sau A:           B ── #
subscriber sau #:                 #
```

Các kết quả trên **không phụ thuộc số lượng subscriber hiện có**. Khi Subject nhận `error()` hoặc `complete()`, tất cả subscriber đang hoạt động đều kết thúc theo cùng tín hiệu. Người đến sau chỉ nhận trạng thái kết thúc thích hợp của Subject, không được “tham gia một luồng mới”.

Đừng nhầm tình huống này với unsubscribe của một subscriber riêng lẻ:

```ts
const shared$ = new Subject<number>();
const first: number[] = [];
const second: number[] = [];

const subscriptionA = shared$.subscribe(value => first.push(value));
shared$.subscribe(value => second.push(value));

shared$.next(1);
subscriptionA.unsubscribe();
shared$.next(2);

console.log(first);  // [1]
console.log(second); // [1, 2]
```

Ở đây nguồn vẫn hoạt động; chỉ A ngừng nhận.

## 6. BehaviorSubject, ReplaySubject và AsyncSubject khi kết thúc

Các biến thể Subject có quy tắc riêng về **giá trị được lưu hoặc phát lại**, nhưng cùng tuân thủ hợp đồng kết thúc `error`/`complete`.

| Loại nguồn | Người đăng ký khi nguồn còn hoạt động | Người đăng ký **sau `complete()`** | Người đăng ký **sau `error(err)`** |
| --- | --- | --- | --- |
| `Subject<T>` | Chỉ nhận `next` tương lai | Chỉ `complete` | Chỉ `error(err)` |
| `BehaviorSubject<T>` | Nhận ngay giá trị hiện tại, rồi các giá trị mới | **Chỉ `complete`**; không phát giá trị cuối | **Chỉ `error(err)`**; không phát giá trị cuối |
| `ReplaySubject<T>(1)` | Nhận tối đa một giá trị đã lưu, rồi giá trị mới | Phát lại giá trị đã lưu (nếu có), sau đó `complete` | Phát lại giá trị đã lưu (nếu có), sau đó `error(err)` |
| `AsyncSubject<T>` | Không phát cho đến khi `complete` | Phát giá trị cuối cùng (nếu có), sau đó `complete` | Chỉ `error(err)`; không phát giá trị đã giữ |

**Lưu ý:** `BehaviorSubject` phát ngay giá trị hiện tại khi có subscriber **trong lúc đang hoạt động**, nhưng nó không phát lại giá trị đó cho subscriber mới **sau khi đã `complete` hoặc `error`**. Đây là điểm dễ nhầm với `ReplaySubject(1)`.

### 6.1. BehaviorSubject sau complete

```ts
import { BehaviorSubject } from 'rxjs';

const current$ = new BehaviorSubject<number>(0);
current$.next(5);
current$.complete();

current$.subscribe({
  next: value => console.log('late next:', value),
  complete: () => console.log('late complete'),
});

// Chỉ in: late complete
```

Subscriber đến trước khi kết thúc được nhận ngay giá trị hiện tại khi đăng ký và các lần `next` sau đó. Subscriber đến **sau** `complete()` chỉ nhận `complete`.

### 6.2. ReplaySubject phát lại bộ đệm rồi kết thúc

```ts
import { ReplaySubject } from 'rxjs';

const history$ = new ReplaySubject<string>(2);

history$.next('A');
history$.next('B');
history$.next('C');
history$.complete();

history$.subscribe({
  next: value => console.log('late next:', value),
  complete: () => console.log('late complete'),
});

// late next: B
// late next: C
// late complete
```

`ReplaySubject(2)` giữ **tối đa hai** giá trị gần nhất. Sau `complete`, subscriber muộn nhận buffer theo thứ tự rồi nhận `complete`.

Sau `error`, quy tắc cũng là phát lại buffer (nếu có), rồi phát lỗi:

```ts
const failedHistory$ = new ReplaySubject<string>(1);

failedHistory$.next('Dữ liệu cuối cùng');
failedHistory$.error(new Error('Luồng thất bại'));

failedHistory$.subscribe({
  next: value => console.log('late next:', value),
  error: err => console.log('late error:', err.message),
});

// late next: Dữ liệu cuối cùng
// late error: Luồng thất bại
```

Giới hạn buffer và `windowTime` nếu cấu hình có thể khiến một số giá trị cũ không còn được phát lại. `ReplaySubject` không hồi sinh nguồn sau kết thúc; nó chỉ phát lại dữ liệu đã lưu **trước khi chuyển tiếp tín hiệu kết thúc**.

### 6.3. AsyncSubject chờ complete để công bố giá trị cuối

```ts
import { AsyncSubject } from 'rxjs';

const final$ = new AsyncSubject<number>();

final$.next(1);
final$.next(2);

final$.subscribe({
  next: value => console.log('early next:', value),
  complete: () => console.log('early complete'),
});

final$.complete();
// early next: 2
// early complete

final$.subscribe({
  next: value => console.log('late next:', value),
  complete: () => console.log('late complete'),
});
// late next: 2
// late complete
```

`AsyncSubject` chỉ phát giá trị cuối **khi hoàn thành bình thường**. Nếu trước khi hoàn thành nó nhận `error(err)`, subscriber hiện tại và đến sau nhận lỗi, không nhận giá trị đã giữ. Nếu không từng có `next`, việc `complete` chỉ gửi `complete`.

## 7. Tác động khi chuyển Subject qua các toán tử RxJS

Khi dùng operator, tín hiệu kết thúc của **nguồn ngoài** và **nhánh bên trong** không phải lúc nào cũng được chuyển tiếp theo cùng thời điểm. Cần quan sát vị trí operator và loại nguồn.

### 7.1. `takeUntil`: notifier phải phát `next`

Một mô hình quản lý vòng đời Angular truyền thống dùng `destroy$` làm tín hiệu hủy:

```ts
import { Subject, interval, takeUntil } from 'rxjs';

const destroy$ = new Subject<void>();

const subscription = interval(1000).pipe(
  takeUntil(destroy$),
).subscribe({
  next: value => console.log('tick:', value),
  complete: () => console.log('interval kết thúc do takeUntil'),
});

// Khi kết thúc vòng đời:
destroy$.next();     // TÍN HIỆU làm takeUntil hoàn thành source.
destroy$.complete(); // Đóng notifier; không còn cần dùng nữa.
```

`takeUntil(destroy$)` phản ứng với một **giá trị `next` từ notifier**. Nếu chỉ gọi `destroy$.complete()` mà không từng gọi `next()`, nó **không hủy** nguồn đang được theo dõi. Tương tự, subscriber tạo ra sau khi `destroy$` đã hoàn thành sẽ không được “nhắc lại” tín hiệu hủy cũ từ một Subject thông thường.

Trong Angular hiện đại, thường nên dùng `takeUntilDestroyed(destroyRef)` từ `@angular/core/rxjs-interop` cho subscription theo vòng đời component/service. Cách đó giảm rủi ro quên `next`, quên hoàn thành notifier hoặc tạo subscription sai thời điểm.

### 7.2. `switchMap`: complete nguồn ngoài có thể còn chờ nhánh trong

Xét `search$` là Subject phát từ khóa, còn một request giả lập mất 500 ms:

```ts
import { Subject, map, switchMap, timer } from 'rxjs';

const search$ = new Subject<string>();

search$.pipe(
  switchMap(query =>
    timer(500).pipe(map(() => `Kết quả: ${query}`)),
  ),
).subscribe({
  next: value => console.log('next:', value),
  complete: () => console.log('complete toàn chuỗi'),
});

search$.next('Angular');
search$.complete();
```

`search$.complete()` không đồng nghĩa với việc hủy ngay request/nhánh hiện tại. Với `switchMap`, khi **nguồn ngoài hoàn thành**, toán tử có thể **đợi inner Observable đang hoạt động hoàn thành** rồi mới hoàn thành chuỗi kết quả. Với ví dụ này, kết quả `Angular` vẫn xuất hiện sau khoảng 500 ms trước khi observer nhận `complete`.

Nếu mục tiêu là **hủy ngay công việc** khi component bị hủy, hãy hủy subscription của chuỗi kết quả (hoặc dùng `takeUntilDestroyed`), thay vì cho rằng `complete()` trên Subject đầu vào đã ngắt mọi nhánh async.

### 7.3. `catchError` có phục hồi Subject đã error không?

```ts
import { Subject, catchError, of } from 'rxjs';

const messages$ = new Subject<string>();
const safe$ = messages$.pipe(
  catchError(() => of('Giá trị dự phòng')),
);

safe$.subscribe({
  next: value => console.log(value),
  complete: () => console.log('safe$ hoàn thành'),
});

messages$.error(new Error('Lỗi bus'));

// Giá trị dự phòng
// safe$ hoàn thành
```

`catchError` đã **thay thế luồng bị lỗi ở phía subscriber** bằng `of(...)`. Nhưng chính `messages$` vẫn là Subject **đã kết thúc bằng error**. Đăng ký mới vào `messages$` vẫn nhận `error`, còn đăng ký mới qua `safe$` sẽ nhận fallback rồi kết thúc. Đưa `catchError` ở cuối một bus lỗi **không làm bus hoạt động trở lại**.

Đặc biệt, không nên dùng `retry()` trực tiếp trên một Subject đã `error()` và kỳ vọng nó tiếp tục phát những sự kiện mới. `retry()` chỉ đăng ký lại nguồn; với Subject đã kết thúc lỗi, đăng ký lại vẫn nhận lỗi. Muốn tiếp tục xử lý, phải phục hồi hoặc tạo lại **nguồn thực** theo thiết kế.

### 7.4. `forkJoin` và việc đăng ký sau complete

`forkJoin` chỉ phát kết quả khi mọi Observable đầu vào đã phát **ít nhất một giá trị** và hoàn thành. Nếu tham gia **trước** khi Subject phát dữ liệu rồi complete, `forkJoin` có thể dùng giá trị cuối:

```ts
import { Subject, forkJoin, of } from 'rxjs';

const source$ = new Subject<number>();

forkJoin([source$, of('OK')]).subscribe({
  next: value => console.log('next:', value),
  complete: () => console.log('complete'),
});

source$.next(7);
source$.complete();

// next: [7, 'OK']
// complete
```

Nếu `forkJoin` được đăng ký **sau khi** một Subject thông thường đã `complete`, nó sẽ không nhận lại giá trị `7`. Khi một nhánh đã hoàn thành mà không cung cấp giá trị cho `forkJoin` ở **lần đăng ký đó**, `forkJoin` hoàn thành mà không phát tuple kết quả. Đây là lỗi dễ gặp khi nhầm `Subject` với nơi lưu state có thể đọc lại.

## 8. Thiết kế luồng sự kiện Angular có thể phục hồi

Một sự kiện “request lỗi” thường **không đồng nghĩa** với “hệ thống sẽ không còn sự kiện nào nữa”. Ví dụ người dùng tìm kiếm khóa học: từ khóa A lỗi mạng nhưng từ khóa B vẫn cần tìm kiếm được.

Thiết kế hợp lý là giữ `Subject` đầu vào **tiếp tục hoạt động**, dùng `catchError` **trong từng request**, rồi phát lỗi dưới dạng một **giá trị trạng thái**.

```ts
import { HttpClient } from '@angular/common/http';
import { DestroyRef, Injectable, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, catchError, map, of, switchMap } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type SearchResult =
  | { readonly kind: 'loaded'; readonly courses: readonly Course[] }
  | { readonly kind: 'failed'; readonly message: string };

@Injectable()
export class CourseSearchEvents {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly querySubject = new Subject<string>();

  // Kết quả được ánh xạ từ các sự kiện nhập.
  readonly result$ = this.querySubject.pipe(
    switchMap(query =>
      this.http.get<readonly Course[]>('/api/courses', {
        params: { q: query },
      }).pipe(
        map(courses => ({
          kind: 'loaded' as const,
          courses,
        })),
        // Request lỗi → phát GIÁ TRỊ failure; querySubject vẫn mở.
        catchError(() => of({
          kind: 'failed' as const,
          message: 'Tạm thời không tải được khóa học',
        })),
      ),
    ),
    takeUntilDestroyed(this.destroyRef),
  );

  search(query: string): void {
    this.querySubject.next(query);
  }
}
```

`/api/courses` chỉ là endpoint minh họa; ứng dụng phải cấu hình `provideHttpClient()` và cung cấp `CourseSearchEvents` theo vòng đời phù hợp, chẳng hạn trong `providers` của component tìm kiếm.

Component có thể đăng ký **một lần** vào `result$` rồi cập nhật Signal theo từng `SearchResult`, hoặc dùng `AsyncPipe` để Angular quản lý subscription trong template. `querySubject` là đầu vào; không gọi `querySubject.error(err)` cho một lần HTTP lỗi. `switchMap` hủy subscription nhánh request cũ khi có từ khóa mới, nên kết quả cũ không tiếp tục đi tới observer hiện hành. Hủy request phía client không bảo đảm máy chủ thu hồi mọi thao tác đã bắt đầu.

Ví dụ trên dành cho một consumer của `result$`. Nếu **nhiều nơi cùng subscribe `result$`**, mỗi subscriber sẽ tạo một pipeline HTTP riêng khi `querySubject` phát; bản thân `Subject` chỉ multicast **từ khóa**, không mặc nhiên chia sẻ request được tạo ở downstream. Khi cần chia sẻ kết quả, phải thiết kế rõ một pipeline/điểm subscribe sở hữu chung hoặc dùng cơ chế multicasting/cache phù hợp với vòng đời dữ liệu.

### Tình huống nên gọi `complete()` ở đâu?

Nếu có một Subject dùng làm bus sự kiện chỉ thuộc về một component, bạn có thể hoàn thành nó khi **chắc chắn vòng đời bus đã kết thúc**. Với ví dụ `CourseSearchEvents` do component cung cấp, có thể dùng `ngOnDestroy()` để hoàn thành nguồn đầu vào; tuy nhiên, việc hủy subscription async thực tế vẫn phải do `takeUntilDestroyed` hoặc cơ chế hủy tương ứng đảm nhận.

```ts
import { Injectable, OnDestroy } from '@angular/core';
import { Subject } from 'rxjs';

@Injectable()
export class LocalEventBus implements OnDestroy {
  private readonly eventSubject = new Subject<string>();
  readonly events$ = this.eventSubject.asObservable();

  publish(value: string): void {
    this.eventSubject.next(value);
  }

  ngOnDestroy(): void {
    this.eventSubject.complete();
  }
}
```

Nếu bus được khai báo `providedIn: 'root'`, nó thường tồn tại lâu như ứng dụng và việc gọi `complete` cho một lỗi thoáng qua sẽ chấm dứt mọi subscriber hiện tại cũng như tương lai. Với state cần có giá trị hiện tại, ưu tiên Signal, store hoặc cơ chế trạng thái phù hợp; đừng dùng Subject thuần như một bộ nhớ trạng thái có thể đọc lại.

## 9. Khi nào nên `error()`, `complete()` hoặc `next()`?

| Tình huống | Lựa chọn khuyến nghị | Lý do |
| --- | --- | --- |
| Người dùng nhấn nút tìm kiếm | `querySubject.next(query)` | Một sự kiện mới, bus còn tiếp tục sử dụng |
| API cho từ khóa A trả 500, từ khóa B vẫn có thể thử lại | Phát giá trị lỗi/`SearchResult` qua `next`; `catchError` ở nhánh HTTP | Không đóng bus dài hạn |
| Một kết nối nguồn không thể phục hồi và mọi consumer phải biết | `subject.error(err)` nếu đây là hợp đồng đã thiết kế | Gửi lỗi kết thúc cho cả subscriber hiện tại và sau này |
| Quy trình hữu hạn hoàn tất, không còn sự kiện mới | `subject.complete()` | Kết thúc bình thường |
| Một subscriber rời màn hình nhưng các subscriber khác còn dùng bus | Hủy subscription của subscriber đó | Không chấm dứt nguồn chia sẻ |
| Component bị hủy và phải ngừng request đang chạy | `takeUntilDestroyed`/`unsubscribe` chuỗi request | Đảm bảo hủy subscription async |
| Subscriber muộn phải nhận giá trị gần nhất khi nguồn còn hoạt động | `BehaviorSubject` hoặc Signal tùy nhu cầu | `Subject` thuần không phát lại giá trị trước đó |
| Subscriber muộn phải nhận dữ liệu cuối ngay cả sau khi nguồn kết thúc | `ReplaySubject`/`AsyncSubject` theo ngữ nghĩa mong muốn | Có quy tắc phát lại sau terminal |

Một nguyên tắc quan trọng: **`complete` và `error` biểu diễn trạng thái kết thúc của nguồn**, không phải một cơ chế đặt lại nguồn. Khi một tác vụ con kết thúc, chưa chắc nguồn sự kiện cấp cao cũng cần kết thúc.

## 10. Kiểm thử subscriber muộn và đường đi terminal

Vì `Subject` phát `complete` hoặc `error` ngay khi đã kết thúc, nhiều phép kiểm thử có thể chạy đồng bộ mà không cần timer thật. Ví dụ dưới sử dụng cú pháp assertion `expect` thường có trong Jasmine/Jest.

### 10.1. Subscriber muộn sau `complete`

```ts
import { Subject } from 'rxjs';

it('subscriber muộn chỉ nhận complete với Subject thường', () => {
  const subject = new Subject<number>();
  const actual: string[] = [];

  subject.next(10);
  subject.complete();

  subject.subscribe({
    next: value => actual.push(`next:${value}`),
    error: err => actual.push(`error:${err.message}`),
    complete: () => actual.push('complete'),
  });

  expect(actual).toEqual(['complete']);
});
```

### 10.2. Subscriber muộn sau `error`

```ts
it('subscriber muộn nhận lỗi kết thúc', () => {
  const subject = new Subject<number>();
  const actual: string[] = [];

  subject.error(new Error('Dừng nguồn'));

  subject.subscribe({
    next: value => actual.push(`next:${value}`),
    error: err => actual.push(`error:${err.message}`),
    complete: () => actual.push('complete'),
  });

  expect(actual).toEqual(['error:Dừng nguồn']);
});
```

### 10.3. ReplaySubject còn phát buffer sau terminal

```ts
import { ReplaySubject } from 'rxjs';

it('ReplaySubject(1) phát lại giá trị rồi complete', () => {
  const replay = new ReplaySubject<number>(1);
  const actual: string[] = [];

  replay.next(1);
  replay.next(2);
  replay.complete();

  replay.subscribe({
    next: value => actual.push(`next:${value}`),
    complete: () => actual.push('complete'),
  });

  expect(actual).toEqual(['next:2', 'complete']);
});
```

### 10.4. Hủy một subscriber không đóng Subject

```ts
it('unsubscribe một subscriber không ảnh hưởng subscriber khác', () => {
  const subject = new Subject<number>();
  const first: number[] = [];
  const second: number[] = [];

  const subA = subject.subscribe(value => first.push(value));
  const subB = subject.subscribe(value => second.push(value));

  subject.next(1);
  subA.unsubscribe();
  subject.next(2);

  expect(first).toEqual([1]);
  expect(second).toEqual([1, 2]);

  subB.unsubscribe();
  subject.complete();
});
```

Các ca cần bổ sung cho ứng dụng Angular thực tế: hủy request cũ bằng `switchMap`, thành công sau một request lỗi đã được chuyển thành `next({kind:'failed'})`, hủy subscription khi component bị phá hủy và kiểm tra **không có thông báo muộn** làm thay đổi state.

## 11. Những lỗi thường gặp

| Nhầm lẫn | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tưởng `subject.complete()` chỉ ngừng subscriber hiện tại | Subscriber mới cũng chỉ nhận `complete`; bus không dùng lại được | Chỉ complete khi thực sự kết thúc vòng đời nguồn |
| Tưởng `subject.error(err)` là một giá trị lỗi thông thường | Mọi subscriber cũ/mới bị kết thúc lỗi | Biểu diễn lỗi có thể phục hồi qua `next({ kind: 'failure' })` |
| Tưởng `BehaviorSubject` luôn phát giá trị cuối kể cả sau complete | Subscriber muộn không nhận giá trị như mong đợi | Phân biệt trạng thái đang hoạt động và đã terminal; dùng `ReplaySubject` nếu cần replay sau terminal |
| Tưởng `catchError` sửa trạng thái của Subject nguồn | Subscriber mới vẫn gặp terminal error của Subject | Bắt lỗi tại tác vụ con hoặc tái tạo nguồn đúng vòng đời |
| Chỉ gọi `destroy$.complete()` cho `takeUntil(destroy$)` | Subscription đang theo dõi không tự hủy | Gọi `destroy$.next()` rồi `complete()`, hoặc dùng `takeUntilDestroyed` |
| Dùng `subject.complete()` để hủy HTTP đang chạy qua `switchMap` | Inner Observable có thể tiếp tục đến khi hoàn thành | Hủy subscription của toàn pipeline |
| Subscriber mới không thấy sự kiện phát trước đó | Dữ liệu bị bỏ lỡ theo thiết kế của Subject thường | Dùng loại state/Subject có replay phù hợp |
| Nhiều subscriber vào pipeline HTTP bắt đầu từ Subject | Có thể tạo nhiều request HTTP | Chia sẻ pipeline/kết quả có chủ đích và xác định rõ vòng đời |

## 12. Bài tập tự thực hành

Một màn hình Angular có bus `updates$` kiểu `Subject<UpdateEvent>` để phát trạng thái đồng bộ dữ liệu. Người dùng có thể khởi chạy đồng bộ nhiều lần; mỗi lần có thể thành công hoặc thất bại. Một widget thống kê được mở **sau** khi đợt đồng bộ đầu hoàn thành.

Hãy thực hiện:

1. Viết `Subject<string>` với subscriber A đăng ký trước khi phát `next('A')`, subscriber B đăng ký sau đó, rồi nguồn gọi `complete()`. Ghi chuỗi thông báo mỗi subscriber nhận.
2. Thay `complete()` bằng `error(new Error('Offline'))`. Subscriber C đăng ký sau lỗi sẽ nhận gì? Có nhận lại `'A'` không?
3. Sửa thiết kế để lỗi đồng bộ một lần không làm `updates$` kết thúc, cho phép lần đồng bộ tiếp theo vẫn phát thành công. Dùng kiểu sự kiện phân biệt `success` và `failure`.
4. Một widget mở sau khi luồng đã `complete()` cần xem **giá trị cuối**. So sánh `Subject`, `BehaviorSubject`, `ReplaySubject(1)` và `AsyncSubject` cho yêu cầu này.
5. Chỉ gọi `destroy$.complete()` trong `ngOnDestroy` có đủ hủy stream dùng `takeUntil(destroy$)` không? Giải thích.
6. Thiết kế ba ca kiểm thử: subscriber muộn sau `complete`, subscriber muộn sau `error`, và lỗi HTTP của một lần tìm kiếm không làm mất khả năng tìm kiếm tiếp.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. A nhận `next('A')` rồi `complete`; B đến sau `'A'` nhưng trước `complete` chỉ nhận `complete`. Subscriber sau khi nguồn kết thúc cũng chỉ nhận `complete`.
2. C nhận `error('Offline')` ngay, không nhận giá trị `next('A')` vì `Subject` không lưu lịch sử.
3. Phát `updates$.next({ kind: 'failure', message: 'Offline' })`, rồi có thể tiếp tục `next({ kind: 'success', ... })`. Với HTTP, `catchError` đặt ở nhánh request giúp giữ bus ngoài.
4. `Subject` và `BehaviorSubject` đã terminal không phát giá trị cuối cho người đăng ký muộn. `ReplaySubject(1)` phát lại một giá trị cuối được lưu trước `complete`, rồi hoàn thành. `AsyncSubject` phát giá trị cuối khi `complete`, kể cả cho subscriber đến sau.
5. Không. `takeUntil` cần `next` từ notifier; dùng `destroy$.next()` trước `complete()`, hoặc `takeUntilDestroyed` của Angular.
6. Kiểm tra chính xác callback `next/error/complete`, thời điểm terminal và việc request mới vẫn cập nhật state sau khi request trước lỗi.

</details>

## Ghi nhớ

**Subject đang hoạt động có thể multicast `next` cho nhiều subscriber; `complete()` và `error()` chấm dứt nguồn cho tất cả subscriber hiện tại lẫn về sau.** Với `Subject` thông thường, người đến sau terminal chỉ nhận `complete` hoặc `error`, không nhận lại các giá trị cũ. `ReplaySubject` và `AsyncSubject` có quy tắc phát lại riêng; `BehaviorSubject` không phát giá trị hiện tại cho subscriber đăng ký sau terminal. Trong Angular, hãy coi lỗi của một request có thể phục hồi là **giá trị trạng thái**, và hủy công việc bất đồng bộ bằng quản lý subscription thay vì kết thúc bus dùng chung.
