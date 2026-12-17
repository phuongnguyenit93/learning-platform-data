# Kiểm thử teardown thay vì chỉ kiểm tra giá trị đầu ra

Một pipeline RxJS có thể trả **đúng dữ liệu** nhưng vẫn **sai vòng đời**. Chẳng hạn, người dùng rời màn hình tìm kiếm mà request HTTP cũ vẫn chạy; một component bị hủy nhưng timer tiếp tục phát; hoặc hai widget hủy đăng ký nhưng subscription dùng chung vẫn giữ kết nối. Các kiểm thử chỉ so sánh mảng kết quả có thể bỏ sót toàn bộ những lỗi này.

Bài thuộc chương **Vòng đời đăng ký** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp nguồn đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trong bài này, chúng ta đi sâu vào **teardown**: kiểm tra không chỉ *đã phát gì* mà còn *đã dừng và giải phóng những gì, vào thời điểm nào*.

Sau bài học, bạn có thể:

1. Phân biệt `complete`, `error`, `unsubscribe` và callback `finalize`.
2. Viết Observable có hàm teardown và kiểm thử teardown bằng spy.
3. Dùng `TestScheduler` cùng `expectSubscriptions` để chứng minh thời điểm hủy chính xác.
4. Kiểm thử `switchMap` đã hủy inner Observable cũ, và `takeUntil`/`takeUntilDestroyed` dọn toàn pipeline.
5. Kiểm thử HTTP bị hủy bằng `HttpTestingController`, thay vì chỉ xác nhận kết quả mới nhất.
6. Xác định đúng vòng đời multicast với `shareReplay({ refCount: true })`.
7. Thiết kế một bộ kiểm thử phòng chống rò rỉ subscription khi component bị phá hủy hoặc có nhiều consumer.

## 1. Teardown là gì và vì sao kết quả đúng vẫn chưa đủ?

Trong RxJS, mỗi lần `subscribe()` trả về một `Subscription`. Subscription đại diện cho quyền nhận thông báo và gắn với logic **dọn tài nguyên** (teardown). Tài nguyên có thể là:

- Bộ hẹn giờ do `interval`, `timer` hoặc scheduler tạo.
- DOM event listener, WebSocket hoặc nguồn thông báo khác.
- Một đăng ký con tới nguồn khác trong `switchMap`, `mergeMap`, `combineLatest`, v.v.
- Một HTTP request của `HttpClient` còn đang chờ phản hồi.
- Một tài nguyên tự quản lý được trả về từ constructor `new Observable(...)`.

Một consumer không còn cần dữ liệu phải ngừng nhận thông báo **và** giúp nguồn giải phóng tài nguyên liên quan. Vì vậy, yêu cầu kiểm thử cần có hai phần:

```text
Tính đúng về dữ liệu:
  "Chỉ kết quả truy vấn mới nhất được đưa lên UI."

Tính đúng về vòng đời:
  "Subscription của request cũ thực sự bị hủy ngay khi có truy vấn mới."
```

Câu thứ nhất **không chứng minh** câu thứ hai. Một giải pháp dùng request ID để bỏ qua kết quả cũ có thể cho UI chính xác nhưng vẫn để request cũ tiếp tục chạy. Khi người dùng nhập nhanh, số request đang hoạt động có thể tăng không cần thiết.

### Bốn kết quả cần quan sát riêng

| Sự kiện | `next` còn đến observer? | Observer nhận `complete`? | Teardown chạy? |
| --- | --- | --- | --- |
| Nguồn gọi `complete()` | Không, sau thông báo kết thúc | Có | Có |
| Nguồn gọi `error(err)` | Không, sau thông báo lỗi | Không | Có |
| Consumer gọi `subscription.unsubscribe()` | Không | **Không** | Có |
| `takeUntil(notifier)` gặp `next` từ notifier | Không, sau khi operator kết thúc | Có, do **operator** phát `complete` | Có |

`unsubscribe` không phải thông báo kết thúc thứ tư. **Một phép hủy trực tiếp không kích hoạt callback `complete` của subscriber**, dù nó vẫn dọn tài nguyên. Ngược lại, `takeUntil` hoàn thành luồng đầu ra khi notifier phát `next`, đồng thời hủy subscription ở phía nguồn.

**Hệ quả:** không được dùng `complete` như bằng chứng duy nhất rằng hệ thống đã cleanup. Cần kiểm tra teardown riêng.

## 2. Vì sao kiểm thử chỉ so sánh kết quả có thể cho kết luận sai?

Giả sử có hai cách xử lý kết quả tìm kiếm. Cách thứ nhất lọc response cũ theo request ID; cách thứ hai dùng `switchMap` để thay subscription cũ.

```ts
// Pseudo-code: request ID giúp tránh ghi đè UI.
let latestId = 0;

function search(query: string) {
  const id = ++latestId;

  api.search(query).subscribe(courses => {
    if (id === latestId) {
      state.set(courses);
    }
  });
}
```

Nếu request A trả sau request B, đoạn mã có thể vẫn hiển thị B. Nhưng subscription HTTP A **chưa bị hủy**; ví dụ còn thiếu cả cleanup khi component bị phá hủy.

Cách dùng RxJS:

```ts
import { switchMap } from 'rxjs';

// query$ là Observable<string> của thao tác nhập.
// api.search trả về Observable<Course[]>.
const results$ = query$.pipe(
  switchMap(query => api.search(query)),
);
```

Khi có truy vấn mới, `switchMap` hủy inner subscription đang hoạt động trước khi đăng ký nhánh mới. Một bài test chỉ chờ `results$` phát giá trị B có thể đúng, nhưng để chứng minh **cancellation**, cần thêm assertion về thời điểm hủy của request A.

**Mục tiêu kiểm thử:** dữ liệu đúng **và** không còn subscription không cần thiết. Chúng ta nên kiểm tra các thông báo, các subscription và tài nguyên nguồn theo từng trách nhiệm.

## 3. Hợp đồng Observable tự viết: trả về hàm teardown

Hãy tạo một nguồn đơn giản có thể quan sát chính xác số lần bắt đầu và dọn:

```ts
import { Observable } from 'rxjs';

let starts = 0;
let releases = 0;

const source$ = new Observable<number>(subscriber => {
  starts += 1; // Mỗi lần đăng ký tạo một producer execution.
  subscriber.next(1);

  return () => {
    releases += 1; // RxJS gọi khi subscription được dọn.
  };
});

const subscription = source$.subscribe(value => {
  console.log('next:', value);
});

console.log({ starts, releases });
// { starts: 1, releases: 0 }

subscription.unsubscribe();
console.log({ starts, releases });
// { starts: 1, releases: 1 }
```

Nguồn trên không tự `complete`; vì vậy nếu không hủy, subscription vẫn mở sau khi phát `1`. Hàm được trả về từ constructor Observable chính là teardown. Nó **không bắt buộc** phải gửi thêm thông báo cho observer.

### Test bằng spy: cleanup đã chạy nhưng complete chưa xảy ra

Ví dụ Jasmine:

```ts
import { Observable, finalize } from 'rxjs';

it('dọn nguồn khi unsubscribe, không gọi callback complete', () => {
  const release = jasmine.createSpy('release');
  const after = jasmine.createSpy('finalize');
  const completed = jasmine.createSpy('complete');
  const received: number[] = [];

  const source$ = new Observable<number>(subscriber => {
    subscriber.next(7);
    return () => release();
  });

  const subscription = source$.pipe(
    finalize(after),
  ).subscribe({
    next: value => received.push(value),
    complete: completed,
  });

  expect(received).toEqual([7]);
  expect(release).not.toHaveBeenCalled();
  expect(after).not.toHaveBeenCalled();

  subscription.unsubscribe();

  expect(release).toHaveBeenCalledTimes(1);
  expect(after).toHaveBeenCalledTimes(1);
  expect(completed).not.toHaveBeenCalled();
  expect(subscription.closed).toBeTrue();

  // unsubscribe lần nữa không dọn trùng lần thứ hai.
  subscription.unsubscribe();
  expect(release).toHaveBeenCalledTimes(1);
});
```

Kiểm thử này chứng minh những điều mà `expect(received).toEqual([7])` không kiểm tra được:

1. Subscription còn mở sau `next(7)`.
2. Cleanup chỉ diễn ra khi hủy.
3. `finalize` chạy cả trong trường hợp không có `complete`.
4. Hủy lặp lại không gọi lại teardown của cùng subscription đã đóng.

Nếu mã quản lý một `setInterval` hoặc listener thực, teardown nên thực hiện `clearInterval` hoặc `removeEventListener`. Test có thể spy trực tiếp vào adapter tài nguyên hoặc quan sát số callback đăng ký/gỡ, không chỉ kiểm tra giá trị cuối.

## 4. `finalize` chạy khi complete, error **và** hủy

`finalize(callback)` không phải callback “thành công”. Nó chạy khi một subscription kết thúc hoặc bị hủy. Muốn phân loại lý do, cần quan sát kênh `complete`/`error` hoặc trạng thái công việc theo hợp đồng rõ ràng.

### Ba đường kết thúc

```ts
import { NEVER, finalize, of, throwError } from 'rxjs';

const log: string[] = [];

of(1).pipe(
  finalize(() => log.push('success teardown')),
).subscribe({ complete: () => log.push('complete') });

throwError(() => new Error('E')).pipe(
  finalize(() => log.push('failure teardown')),
).subscribe({ error: () => log.push('error') });

const pending = NEVER.pipe(
  finalize(() => log.push('cancel teardown')),
).subscribe();

pending.unsubscribe();

console.log(log);
// [
//   'complete', 'success teardown',
//   'error', 'failure teardown',
//   'cancel teardown'
// ]
```

`NEVER` không tự complete/error. Chính `unsubscribe()` khiến phần teardown của trường hợp thứ ba chạy.

### `finalize` ở đâu trong pipeline?

```ts
import { catchError, finalize, of } from 'rxjs';

// httpRequest$ là Observable HTTP được tạo ở nơi khác.
const recovered$ = httpRequest$.pipe(
  finalize(() => console.log('Dọn subscription của HTTP gốc')),
  catchError(() => of([])),
  finalize(() => console.log('Dọn toàn chuỗi sau phục hồi')),
);
```

Khi HTTP lỗi, subscription HTTP gốc được dọn, rồi `catchError` có thể đăng ký Observable dự phòng; toàn chuỗi có thể kết thúc thành công. `finalize` **trước** và **sau** `catchError` quan sát hai phạm vi lifecycle khác nhau.

Nếu muốn đo “request thành công hay lỗi”, không chỉ dựa vào `finalize`; hãy kết hợp một trạng thái phân loại nguồn gốc. Nếu cần đo “request bị hủy”, `finalize` là điểm thích hợp để biết teardown diễn ra, nhưng cần phân biệt với `complete` và `error`.

## 5. `TestScheduler`: kiểm thử thời điểm subscription, không chỉ marble kết quả

Marble testing biểu diễn thông báo trên một trục thời gian ảo. `TestScheduler.run()` cung cấp các helper như `cold`, `hot`, `expectObservable` và **`expectSubscriptions`**. Hai assertion này có trách nhiệm khác nhau:

- `expectObservable(result$).toBe(...)` xác nhận **thông báo đầu ra**.
- `expectSubscriptions(source$.subscriptions).toBe(...)` xác nhận **khoảng thời gian đăng ký nguồn**, bao gồm thời điểm unsubscribe.

Ký hiệu thường gặp:

| Ký hiệu | Ý nghĩa trong value marble | Ý nghĩa trong subscription marble |
| --- | --- | --- |
| `a`, `b`, `x` | `next` với giá trị đã ánh xạ | Không dùng |
| `|` | `complete` | Không dùng |
| `#` | `error` | Không dùng |
| `-` | Thời gian ảo trôi qua | Thời gian ảo trôi qua |
| `^` | Không dùng | Thời điểm bắt đầu subscription |
| `!` | Không dùng | Thời điểm kết thúc subscription |
| `(a|)` | `next(a)` và `complete` cùng frame | Không dùng |

### Ví dụ: `take(2)` hoàn thành sau phần tử thứ hai

```ts
import { take } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('take(2) hủy upstream ngay khi nhận đủ hai giá trị', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('-a-b-c-d-|', {
      a: 1, b: 2, c: 3, d: 4,
    });

    const result$ = source$.pipe(take(2));

    // a ở frame 1, b ở frame 3. take(2) phát complete cùng frame b.
    expectObservable(result$).toBe('-a-(b|)', {
      a: 1, b: 2,
    });

    // Source chỉ được subscribe từ frame 0 đến frame 3.
    expectSubscriptions(source$.subscriptions).toBe('^--!');
  });
});
```

Nếu bạn chỉ kiểm tra `result$` nhận `[1, 2]`, một implementation có thể vẫn giữ subscription nguồn đến hết vòng đời. `expectSubscriptions` xác nhận **upstream thật sự bị tháo** tại frame thứ hai được nhận, không chờ những giá trị sau.

> Trong `run` mode, marble diễn đạt **thời gian ảo**. Không cần `setTimeout` thực để chờ kết quả. Khi kiểm tra hủy, cần tính frame từ **thời điểm subscribe**, không chỉ nhìn vị trí các ký tự `next` trong đầu ra.

## 6. Kiểm thử `switchMap`: inner cũ phải bị hủy đúng frame

`switchMap` thường được dùng trong Angular để thay yêu cầu tìm kiếm cũ. Nó hủy **inner Observable đang chạy** khi nguồn ngoài phát giá trị mới. Để kiểm tra chính xác, hãy giữ tham chiếu tới từng inner cold Observable và xác nhận subscription của chúng.

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('hủy inner A khi truy vấn B đến, chỉ giữ kết quả B', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    // A ở frame 0, B ở frame 4, outer complete frame 10.
    const queries$ = hot('a---b-----|', {
      a: 'A',
      b: 'B',
    });

    // Mỗi request chỉ phát kết quả sau 6 frame rồi complete ở frame 7.
    const requestA$ = cold('------x|', { x: 'result A' });
    const requestB$ = cold('------y|', { y: 'result B' });

    const result$ = queries$.pipe(
      switchMap(query => query === 'A' ? requestA$ : requestB$),
    );

    // A đáng ra phát ở frame 6, nhưng bị B hủy tại frame 4.
    // B phát frame 10, inner B complete frame 11;
    // switchMap chờ inner B hoàn thành sau khi outer complete.
    expectObservable(result$).toBe('----------y|', {
      y: 'result B',
    });

    expectSubscriptions(requestA$.subscriptions).toBe('^---!');
    expectSubscriptions(requestB$.subscriptions).toBe('----^------!');
  });
});
```

Điểm cốt lõi là hai dòng `expectSubscriptions`:

```text
Thời gian ảo: 0   1   2   3   4   5 ... 10  11

Outer:       A               B           |
Request A:   ^---------------!   (bị B hủy)
Request B:                   ^------------------------!
                                                    next B, complete
```

Nếu chỉ assert đầu ra có `result B`, một implementation dùng cờ “bỏ kết quả A” nhưng **không unsubscribe request A** cũng có thể vượt qua bài test. Kiểm tra subscription marble phân biệt đúng hai hành vi.

### Chọn `switchMap` đúng nhu cầu

- `switchMap`: request mới **thay và hủy** request trước.
- `concatMap`: request mới **xếp hàng** sau request hiện tại; không đáp ứng nhu cầu hủy cũ.
- `mergeMap`: có thể chạy **đồng thời** nhiều request; phải tự quản lý kết quả cũ nếu cần “latest only”.
- `exhaustMap`: bỏ qua event mới khi request cũ đang chạy.

Không có toán tử nào “tốt nhất” cho mọi hành động; **yêu cầu cancellation** mới quyết định chọn `switchMap`.

## 7. `takeUntil`: xác nhận notifier phát `next` và dọn đúng nhánh

`takeUntil(notifier$)` hoàn thành luồng đầu ra khi notifier **phát `next`**. Nếu notifier chỉ `complete` mà chưa phát giá trị, nó **không** cắt nguồn.

```ts
import { Subject, interval, takeUntil } from 'rxjs';

const stop$ = new Subject<void>();

const subscription = interval(1000).pipe(
  takeUntil(stop$),
).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Kết thúc do takeUntil'),
});

stop$.next();     // Làm takeUntil phát complete và hủy interval.
stop$.complete(); // Dọn notifier; không phải tín hiệu dừng chính.
```

Ngược lại, `subscription.unsubscribe()` trực tiếp dừng interval nhưng **không gọi callback `complete`**. Do đó, test cần rõ phương án hủy đang kiểm tra.

### Marble test về notifier và upstream teardown

```ts
import { takeUntil } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('notifier cắt nguồn tại frame có next', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, hot, expectObservable, expectSubscriptions }) => {
    const source$ = cold('-a-b-c-d-|');
    const stop$ = hot('----s');

    const result$ = source$.pipe(takeUntil(stop$));

    // a frame 1, b frame 3; stop phát tại frame 4.
    expectObservable(result$).toBe('-a-b|');
    expectSubscriptions(source$.subscriptions).toBe('^---!');
  });
});
```

**Vị trí `takeUntil` so với higher-order operator là quan trọng**:

```ts
// KHÔNG bảo đảm dừng inner đang chạy ngay:
const maybePending$ = query$.pipe(
  takeUntil(stop$),
  switchMap(query => api.search(query)),
);

// Dừng cả outer và inner khi notifier phát:
const cancelled$ = query$.pipe(
  switchMap(query => api.search(query)),
  takeUntil(stop$),
);
```

Trong phiên bản đầu, notifier làm outer stream hoàn thành, nhưng `switchMap` có thể **đợi inner hiện tại hoàn thành**. Phiên bản sau khiến `takeUntil` ở cuối hủy subscription của toàn pipeline. Với một component Angular, `takeUntilDestroyed(destroyRef)` ở cuối nhánh bất đồng bộ thường đơn giản hơn tự quản lý `Subject<void>`.

## 8. Kiểm thử vòng đời Angular với `takeUntilDestroyed`

Angular cung cấp `takeUntilDestroyed` trong `@angular/core/rxjs-interop` để gắn subscription với `DestroyRef`. Khi scope sở hữu bị destroy, operator khiến đầu ra hoàn thành và dọn subscription của nguồn trước đó.

Một kiểm thử có thể tạo component bằng `TestBed`, phát sự kiện trước/sau `fixture.destroy()`, và xác nhận callback teardown **chỉ chạy một lần**.

### Component dùng Subject từ service

```ts
import { Component, DestroyRef, Injectable, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, finalize } from 'rxjs';

@Injectable()
class EventSource {
  readonly values = new Subject<number>();
  readonly finalized = jasmine.createSpy('source finalized');

  readonly stream$ = this.values.pipe(
    finalize(this.finalized),
  );
}

@Component({
  standalone: true,
  template: '',
})
class ExampleComponent {
  private readonly source = inject(EventSource);
  private readonly destroyRef = inject(DestroyRef);

  readonly received: number[] = [];
  readonly completed = jasmine.createSpy('completed');

  constructor() {
    this.source.stream$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: value => this.received.push(value),
      complete: this.completed,
    });
  }
}
```

### Test phá hủy component và kiểm tra teardown

```ts
import { TestBed } from '@angular/core/testing';

it('hủy subscription khi component bị destroy', () => {
  TestBed.configureTestingModule({
    imports: [ExampleComponent],
    providers: [EventSource],
  });

  const source = TestBed.inject(EventSource);
  const fixture = TestBed.createComponent(ExampleComponent);
  const component = fixture.componentInstance;

  source.values.next(1);
  expect(component.received).toEqual([1]);
  expect(source.finalized).not.toHaveBeenCalled();

  fixture.destroy();

  // takeUntilDestroyed hoàn thành đầu ra và dọn upstream.
  expect(component.completed).toHaveBeenCalledTimes(1);
  expect(source.finalized).toHaveBeenCalledTimes(1);

  source.values.next(2);
  expect(component.received).toEqual([1]);
});
```

Bài test này chứng minh **teardown upstream** và việc không còn nhận dữ liệu sau destroy. Nếu chỉ assert `received === [1]` **trước khi destroy**, một subscription bị rò rỉ vẫn vượt qua test.

Lưu ý về phạm vi DI: ví dụ `EventSource` được cung cấp trong test và component subscribe đến một nguồn chung. Nếu một service được cung cấp ở `root` và sống lâu hơn component, destroy component **không** tự `complete()` Subject của service. `takeUntilDestroyed` dừng **subscription thuộc component**; nguồn chia sẻ có thể còn phục vụ consumer khác.

### Khi dùng `AsyncPipe` hoặc `toSignal`

`AsyncPipe` tự quản lý subscription theo vòng đời view và thay nguồn khi binding Observable thay đổi. `toSignal(source$)` được gọi trong injection context thích hợp cũng đăng ký nguồn và tự dọn theo vòng đời owner (trừ những cấu hình quản lý thủ công đặc biệt). Không cần bọc mọi đường đọc bằng nhiều cơ chế cleanup chồng chéo; nhưng vẫn có thể kiểm thử **nguồn được dọn đúng lúc** khi view/component bị phá hủy.

Một giá trị `Signal` còn hiển thị đúng sau khi component đổi màn hình **không chứng minh** source đã được hủy. Để xác nhận lifecycle, dùng spy teardown hoặc một nguồn kiểm thử có khả năng ghi nhận unsubscribe.

## 9. Kiểm thử hủy request Angular HTTP bằng `HttpTestingController`

Với HTTP, việc xác minh **không có response cũ hiển thị** vẫn chưa chứng minh subscription HTTP đã bị hủy. `HttpTestingController` cho phép xác nhận request bị cancel khi `unsubscribe`.

### Test một request bị hủy

```ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { finalize } from 'rxjs';

it('unsubscribe hủy HTTP, chạy teardown nhưng không complete', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);
  const finalized = jasmine.createSpy('finalize');
  const completed = jasmine.createSpy('complete');

  const subscription = http.get('/api/courses').pipe(
    finalize(finalized),
  ).subscribe({
    complete: completed,
  });

  const request = httpMock.expectOne('/api/courses');
  expect(request.cancelled).toBeFalse();

  subscription.unsubscribe();

  expect(request.cancelled).toBeTrue();
  expect(finalized).toHaveBeenCalledTimes(1);
  expect(completed).not.toHaveBeenCalled();

  httpMock.verify();
});
```

`TestRequest.cancelled` là tín hiệu kiểm thử việc đăng ký HTTP đã bị hủy. Không cần gọi `request.flush(...)` **sau khi request bị hủy** để cố mô phỏng kết quả cũ; điều đó không mô phỏng luồng thực tế của một request đã bị unsubscribe.

Nếu luồng có nhiều HTTP request, cần dùng `expectOne` hoặc `match` với URL/điều kiện chính xác, rồi kiểm tra từng request. Cấu hình `provideHttpClient()` cần đứng **trước** `provideHttpClientTesting()` để backend testing thay thế backend thật.

### Test `switchMap` hủy request cũ

```ts
import { Subject, switchMap } from 'rxjs';

// Sau phần cấu hình HttpClient + HttpTestingController như trên:
const queries$ = new Subject<string>();
const received: string[][] = [];

const subscription = queries$.pipe(
  switchMap(query =>
    http.get<string[]>('/api/courses', {
      params: { q: query },
    }),
  ),
).subscribe(value => received.push(value));

queries$.next('angular');
const requestA = httpMock.expectOne(
  req => req.url === '/api/courses' && req.params.get('q') === 'angular',
);
expect(requestA.cancelled).toBeFalse();

queries$.next('rxjs');
expect(requestA.cancelled).toBeTrue();

const requestB = httpMock.expectOne(
  req => req.url === '/api/courses' && req.params.get('q') === 'rxjs',
);
requestB.flush(['RxJS cơ bản']);

expect(received).toEqual([['RxJS cơ bản']]);

subscription.unsubscribe();
httpMock.verify();
```

Trong test này, `requestA.cancelled === true` là assertion **lifecycle**, còn `received` không bị ghi đè là assertion **dữ liệu**. Cần cả hai nếu yêu cầu là “truy vấn mới hủy request cũ”.

Với Angular `HttpClient` thực, unsubscribe thường abort thao tác phía client; không nên suy ra máy chủ đã hoàn tác mọi side effect đã bắt đầu. `cancelled` trong test phản ánh việc teardown ở phía Angular.

## 10. Multicasting: test teardown theo subscriber cuối, không phải subscriber đầu

Khi nhiều consumer subscribe vào một Observable đã chia sẻ bằng `shareReplay({ bufferSize: 1, refCount: true })`, **một consumer rời** không nhất thiết làm upstream ngừng hoạt động. Upstream thường bị hủy khi **không còn consumer nào** trong lúc nguồn chưa hoàn thành.

```ts
import { Observable, finalize, shareReplay } from 'rxjs';

it('upstream chỉ teardown khi consumer cuối hủy', () => {
  let producerStarts = 0;
  const release = jasmine.createSpy('release upstream');
  const upstreamFinalized = jasmine.createSpy('upstream finalized');

  const source$ = new Observable<number>(() => {
    producerStarts += 1;

    // Nguồn giữ mở, không tự complete/error.
    return () => release();
  });

  const shared$ = source$.pipe(
    finalize(upstreamFinalized),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a = shared$.subscribe();
  const b = shared$.subscribe();

  expect(producerStarts).toBe(1);
  expect(release).not.toHaveBeenCalled();

  a.unsubscribe();
  expect(release).not.toHaveBeenCalled();
  expect(upstreamFinalized).not.toHaveBeenCalled();

  b.unsubscribe();
  expect(release).toHaveBeenCalledTimes(1);
  expect(upstreamFinalized).toHaveBeenCalledTimes(1);

  const c = shared$.subscribe();
  expect(producerStarts).toBe(2);

  c.unsubscribe();
  expect(release).toHaveBeenCalledTimes(2);
});
```

Nếu test chỉ so sánh dữ liệu A và B nhận, không chứng minh được **hai consumer dùng chung một subscription upstream** hay đã dọn đúng sau khi rời đi.

### Chú ý `shareReplay` sau khi nguồn hoàn thành

Với nguồn hữu hạn đã **complete thành công**, `shareReplay` có thể giữ buffer để subscriber muộn nhận lại dữ liệu mà không đăng ký upstream lần nữa. Vì vậy, không nên mặc định assert rằng “mọi subscription muộn đều tạo request mới”. Kịch bản cần tách:

1. **Subscriber mới đến trong lúc nguồn còn đang chạy:** có thể chia sẻ upstream.
2. **Tất cả subscriber rời trước khi nguồn hoàn thành với `refCount: true`:** upstream bị hủy, lần đến sau có thể tạo lượt chạy mới.
3. **Nguồn đã hoàn thành và giữ buffer:** subscriber muộn có thể nhận dữ liệu replay mà không tạo upstream mới.

Phạm vi của một điểm multicast còn phụ thuộc nơi tạo instance Observable. Nếu mỗi lời gọi `loadCourses()` đều tạo lại `http.get(...).pipe(shareReplay(...))`, hai lời gọi khác nhau **không** tự chia sẻ cùng một request.

## 11. Timer, DOM listener và những tài nguyên không nhìn thấy trên UI

Một nguồn sự kiện dài hạn có thể **không phát giá trị nào** trước khi component bị hủy. Vì vậy, test “không có giá trị sau destroy” dễ cho kết quả pass ngay cả khi listener/timer vẫn đang tồn tại. Hãy đo trực tiếp thao tác cấp phát và giải phóng tài nguyên.

### Test một tài nguyên tự quản lý

```ts
import { Observable } from 'rxjs';

it('tháo tài nguyên khi unsubscribe dù chưa từng phát next', () => {
  const addListener = jasmine.createSpy('addListener');
  const removeListener = jasmine.createSpy('removeListener');
  const complete = jasmine.createSpy('complete');

  const source$ = new Observable<string>(() => {
    addListener();
    // Không có next nào trong toàn bộ bài test.
    return () => removeListener();
  });

  const subscription = source$.subscribe({ complete });

  expect(addListener).toHaveBeenCalledTimes(1);
  expect(removeListener).not.toHaveBeenCalled();

  subscription.unsubscribe();

  expect(removeListener).toHaveBeenCalledTimes(1);
  expect(complete).not.toHaveBeenCalled();
});
```

Đây là bài test vô cùng quan trọng: **không có `next` để so sánh**, nhưng vẫn có một tài nguyên cần giải phóng.

### Nguồn DOM thật

Với `fromEvent(target, 'click')`, RxJS đăng ký listener khi có subscription và gỡ listener khi teardown. Nếu yêu cầu kiểm tra cơ chế cleanup ở biên tích hợp, có thể dùng một **adapter nguồn sự kiện kiểm thử** ghi nhận các lần `addEventListener`/`removeEventListener`. Tránh truy cập những API nội bộ không ổn định chỉ để đo “có bao nhiêu listener”, trong khi bạn có thể spy tại điểm chủ sở hữu tài nguyên.

### `finalize` không phải phép đo đầy đủ của mọi tài nguyên

Một `finalize` được gọi chỉ chứng minh **subscription ở vị trí đó đã kết thúc hoặc bị hủy**. Nếu Observable tự viết **không trả teardown cho `setInterval` hoặc listener**, tài nguyên có thể vẫn còn dù `finalize` chạy. Test tích hợp nên kiểm tra **chính tài nguyên cần giải phóng** hoặc hành vi của adapter cấp phát.

Ví dụ sai:

```ts
import { Observable } from 'rxjs';

const broken$ = new Observable<number>(subscriber => {
  const id = setInterval(() => subscriber.next(Date.now()), 1000);

  // Thiếu `return () => clearInterval(id)`:
  // unsubscribe chặn delivery, nhưng interval vẫn tồn tại.
});
```

Phiên bản đúng:

```ts
const safe$ = new Observable<number>(subscriber => {
  const id = setInterval(() => subscriber.next(Date.now()), 1000);
  return () => clearInterval(id);
});
```

`unsubscribe()` ngừng chuyển thông báo tới observer đã đóng; nhưng **không thể dọn tài nguyên mà mã producer không đăng ký teardown đúng cách**.

## 12. Những tình huống dễ làm test thiếu bằng chứng

| Tình huống | Test chỉ xem output có thể bỏ sót gì? | Assertion về vòng đời cần bổ sung |
| --- | --- | --- |
| Tìm kiếm thay từ khóa nhanh | Kết quả cũ bị bỏ qua nhưng HTTP vẫn chạy | `TestRequest.cancelled === true` hoặc `expectSubscriptions` của inner |
| Component destroy giữa request | UI không cập nhật nhưng request chưa bị hủy | `finalize` upstream, `cancelled`, không còn subscriber |
| `take(1)` với nguồn liên tục | Một giá trị đúng nhưng vẫn giữ source | Upstream unsubscribe ngay frame đầu |
| `takeUntil` notifier phát `complete` mà không có `next` | Output tình cờ dừng vì nguồn tự complete | Test riêng notifier `next` và `complete`; xác nhận unsubscribe frame đúng |
| `takeUntil` đặt trước `switchMap` | Outer dừng nhưng inner còn chạy | Kiểm tra subscription của inner sau thời điểm destroy |
| Hai widget dùng `shareReplay` | Mỗi widget nhận đúng dữ liệu nhưng có hai upstream | Đếm producer starts và teardown khi consumer cuối rời |
| Cache replay sau complete | Subscriber muộn có dữ liệu, nhưng test hiểu nhầm là HTTP mới | Xác nhận số lần upstream được subscribe |
| Timer/DOM listener không phát trong test | Test không quan sát thấy event xấu nào | Spy cấp phát và giải phóng tài nguyên |
| `finalize` được gọi nhưng interval vẫn tồn tại | Callback RxJS chạy, resource bị bỏ quên | Kiểm tra `clearInterval`/adapter cleanup |
| Retry xảy ra sau request lỗi | Nhiều lượt đăng ký nguồn là hành vi đúng, không phải trùng subscriber | Đếm attempt, lịch resubscribe và teardown từng attempt |
| `toSignal`/`AsyncPipe` đọc từ stream | Giá trị signal/view đúng nhưng stream có thể còn tài nguyên | Test destroy owner và callback teardown của source |
| NgRx Effect có nguồn action dài hạn | Effect xử lý action đúng nhưng inner công việc chưa dừng khi action hủy | Kiểm thử cancel action và subscription HTTP/inner |

Khi viết test, hãy phân biệt các điểm **hoạt động hợp lệ**. Chẳng hạn, `mergeMap` được thiết kế cho phép nhiều inner chạy đồng thời; không nên khẳng định hủy request trước khi có event mới nếu nghiệp vụ chủ động chọn song song.

## 13. Mẫu chiến lược kiểm thử theo ba tầng

Một bộ kiểm thử vững nên quan sát ba tầng, mỗi tầng trả lời một câu hỏi riêng:

```mermaid
flowchart TD
  A["Sự kiện đầu vào / Angular UI"] --> B["Pipeline RxJS"]
  B --> C["Nguồn/tài nguyên: HTTP, timer, listener"]
  B --> D["Thông báo: next, error, complete"]
  C --> E["Teardown/Unsubscribe"]
  D --> F["Assertion giá trị và state"]
  E --> G["Assertion subscription và tài nguyên"]
```

### Tầng 1: Hợp đồng dữ liệu và trạng thái

Xác nhận các giá trị `next` hợp lệ, trạng thái `loading/loaded/error`, không có dữ liệu cũ ghi đè dữ liệu mới. Dùng `expectObservable`, spy cập nhật Signal hoặc assertion trên template.

### Tầng 2: Hợp đồng subscription

Xác nhận khi nào outer/inner bắt đầu và kết thúc. Dùng `expectSubscriptions` với `TestScheduler`; với nguồn tùy chỉnh, đếm số lần subscribe/unsubscribe hoặc dùng spy `finalize`.

### Tầng 3: Hợp đồng tài nguyên thực

Xác nhận HTTP request bị canceled, timer được clear, DOM listener được gỡ hoặc adapter giao tiếp được đóng. Dùng `HttpTestingController`, fake timers hay spy tại adapter cấp phát tài nguyên. **Test tầng 2 không tự chứng minh tầng 3 nếu producer tự viết thiếu teardown.**

### Bảng kiểm trước khi duyệt PR

- [ ] Tên test nói rõ **điều kiện dừng**: nhận đủ giá trị, event hủy, component destroy, lỗi hay complete.
- [ ] Có assertion về **output** và, khi phù hợp, **upstream/inner teardown**.
- [ ] Với operator bậc cao, kiểm tra **inner Observable cũ** thực sự unsubscribe.
- [ ] Với Angular HTTP, kiểm tra `TestRequest.cancelled` khi cancellation là yêu cầu.
- [ ] Với `shareReplay`, xác nhận số lần chạy producer và hành vi của subscriber cuối.
- [ ] Không dùng callback `complete` làm đại diện duy nhất cho `unsubscribe`.
- [ ] Không chờ timer thật nếu `TestScheduler`/fake timers có thể kiểm soát thời gian.
- [ ] Mỗi loại tài nguyên được giải phóng bởi owner có vòng đời xác định.
- [ ] Kiểm thử cả đường **thành công, lỗi và hủy**; đừng chỉ chọn happy path.
- [ ] Test không dựa vào giả định nguồn nóng phát lại dữ liệu hoặc HTTP bị hủy sẽ hoàn tác việc xử lý phía server.

## 14. Bài tập thực hành: kiểm chứng một phiên tìm kiếm

Một component Angular có luồng từ khóa `queries$` và API `search(query): Observable<readonly Course[]>`. Người dùng nhập `"an"` rồi `"angular"` trước khi request đầu hoàn thành. Component có thể bị destroy trong lúc request thứ hai đang chạy. Ngoài ra, hai widget cùng xem danh sách kết quả đã tải.

**Yêu cầu:**

1. Viết pipeline dùng `switchMap` và `takeUntilDestroyed` để truy vấn mới hủy request cũ, và destroy component dừng request đang chạy.
2. Viết marble test trong đó A phát ở frame 0, B ở frame 4, inner A cần 6 frame mới có kết quả. Xác nhận vừa **không có kết quả A**, vừa **subscription A kết thúc ở frame 4**.
3. Viết test với `HttpTestingController`: bắt request A, phát truy vấn B, assert `requestA.cancelled === true`, sau đó `flush` B và kiểm tra state.
4. Viết test Angular `fixture.destroy()` khi nguồn vẫn hoạt động: assertion nào chứng minh cleanup, assertion nào chứng minh không còn nhận giá trị?
5. Nếu `takeUntil(stop$)` chỉ nhận `stop$.complete()` mà notifier không `next`, kết quả có tự hủy không? Đề xuất sửa.
6. Với `shareReplay({ bufferSize: 1, refCount: true })`, subscriber A rời nhưng B vẫn ở lại. Upstream có teardown ngay không? Nếu B cũng rời khi nguồn chưa complete thì sao?
7. Một Observable dùng `setInterval` nhưng không trả hàm `clearInterval`. `finalize` chạy sau unsubscribe có bảo đảm interval đã dừng không?
8. Đề xuất một ma trận test tối thiểu bao gồm `complete`, `error`, manual `unsubscribe`, hủy bởi `switchMap`, destroy component và multicast.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Dùng `queries$.pipe(switchMap(query => api.search(query)), takeUntilDestroyed(destroyRef))`. Đặt lifecycle operator **sau** `switchMap` để dừng cả outer và inner.
2. `expectObservable(result$)` kiểm tra chỉ kết quả B; `expectSubscriptions(requestA$.subscriptions)` kiểm tra `^---!` (bắt đầu frame 0, hủy frame 4).
3. Sau B tới, kiểm tra `requestA.cancelled` trước khi `flush` B; không `flush` A đã bị hủy. Assert state chỉ có dữ liệu B.
4. Spy teardown hoặc `finalize` để biết nguồn đã dọn; phát một giá trị sau destroy và kiểm tra mảng nhận không thay đổi.
5. Không. `takeUntil` cần notifier **phát `next`**. Dùng `stop$.next(); stop$.complete()` hoặc `takeUntilDestroyed`.
6. Không, vì B còn giữ upstream. Khi B rời và `refCount` về 0 trước khi nguồn complete, upstream được hủy và teardown chạy một lần.
7. Không. `finalize` chỉ xác nhận lifecycle RxJS; producer phải tự trả `() => clearInterval(id)` để giải phóng interval.
8. Kết hợp assertion `next/error/complete`, `expectSubscriptions`, teardown spy và `TestRequest.cancelled` khi có HTTP; chia riêng happy path, error và cancellation.

</details>

## Ghi nhớ

**Kiểm thử đúng giá trị đầu ra là cần thiết nhưng chưa đủ.** Với RxJS, cần xác nhận **thời điểm tháo đăng ký và tài nguyên được giải phóng**. `complete`, `error` và `unsubscribe` đều có thể kích hoạt teardown nhưng không gửi cùng thông báo cho observer. `TestScheduler.expectSubscriptions` chứng minh upstream/inner bị hủy đúng frame; `HttpTestingController` xác nhận HTTP cancellation; spy teardown và `fixture.destroy()` kiểm tra lifecycle Angular. Khi tổ chức trạng thái bằng Signals, RxJS hoặc NgRx, luôn ghép **assertion dữ liệu** với **assertion vòng đời** ở những chỗ có timer, request, listener hoặc nguồn chia sẻ.
