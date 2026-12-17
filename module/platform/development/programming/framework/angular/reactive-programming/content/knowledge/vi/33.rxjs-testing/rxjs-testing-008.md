# Kiểm thử nguồn rỗng, lỗi và không bao giờ hoàn tất

Một màn hình Angular hiển thị **“Đang tải...”** mãi dù HTTP không còn chạy. Trong một tình huống khác, test chờ `firstValueFrom` mãi không trả về; hoặc `forkJoin` hoàn tất nhưng không phát kết quả dù các request còn lại đã thành công. Nguyên nhân không nhất thiết là dữ liệu sai: **nguồn Observable có thể hoàn tất mà không emit, kết thúc bằng error, hoặc không bao giờ hoàn tất**. Mỗi loại có hợp đồng về thời gian và lifecycle khác nhau.

Bài **“Kiểm thử nguồn rỗng, lỗi và không bao giờ hoàn tất”** thuộc chương **Kiểm thử RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Vì vậy, bài không chỉ trình bày `EMPTY`, `throwError`, `NEVER` mà còn kiểm tra cách chúng ảnh hưởng đến `switchMap`/`exhaustMap`, `combineLatest`/`forkJoin`, timeout, Angular component và Effect.

**Quy tắc xuyên suốt:** mỗi bài test phải trả lời rõ: *Observable phát những `next` nào, có `error` không, có `complete` không, và subscription bị đóng bởi terminal event hay chủ động unsubscribe?* Một test chỉ so giá trị cuối cùng thường không phân biệt được các nguyên nhân này.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `EMPTY` (complete không next), `throwError` (error), `NEVER` (không phát gì, không complete), `of(undefined)` (có **một** next) và một nguồn bất đồng bộ chưa có response.
2. Dùng `TestScheduler.run` với `cold`, `hot`, `expectObservable` và `expectSubscriptions` để kiểm tra cả emission lẫn lifecycle.
3. Đọc marble `|`, `#`, `-`, `^`, `!`, `(a|)` và xác định thời điểm hoàn tất/hủy theo virtual frames.
4. Test `defaultIfEmpty`, `throwIfEmpty`, `isEmpty`, `catchError`, `finalize` và `materialize` mà không đồng nhất fallback với recovery.
5. Biết cách `combineLatest`, `forkJoin`, `zip`, `withLatestFrom` và các higher-order operators phản ứng trước nguồn rỗng/never.
6. Không treo test bằng `firstValueFrom(NEVER)` hoặc `lastValueFrom` với nguồn không hoàn tất; thêm `timeout`, `takeUntil` hoặc test cancellation có giới hạn.
7. Kiểm chứng lỗi HTTP, HTTP 204/empty body và cancellation qua `HttpTestingController`; phân biệt response không có nội dung với `EMPTY` của RxJS.
8. Kiểm thử Angular `takeUntilDestroyed` và `AsyncPipe`; xác nhận UI không giữ trạng thái loading vô thời hạn khi một nhánh complete rỗng.
9. Kiểm tra NgRx Effects còn sống sau một error, không bị kẹt khi inner `NEVER` và không mất result action ngoài ý muốn khi inner `EMPTY`.
10. Thiết kế test có điểm kết thúc rõ, kiểm tra đúng thời gian ảo và không đánh giá sai server cancellation từ việc RxJS unsubscribe.

## 1. Ba tình huống có vẻ giống nhau nhưng hợp đồng khác nhau

Trong ngữ cảnh một subscription:

~~~text
EMPTY:
  subscribe → complete
  Không có next, không có error.

throwError:
  subscribe → error
  Không có next, không có complete.

NEVER:
  subscribe → ... không next, không error, không complete ...
  Subscription chỉ dừng nếu consumer unsubscribe hoặc bị owner hủy.
~~~

So sánh:

| Nguồn | `next` | `error` | `complete` | Có tự đóng subscription? |
| --- | --- | --- | --- | --- |
| `EMPTY` | 0 | Không | Có | Có |
| `throwError(() => error)` | 0 | Có | Không | Có |
| `NEVER` | 0 | Không | Không | Không |
| `of(undefined)` | 1 (`undefined`) | Không | Có | Có |
| `of([])` | 1 (mảng rỗng) | Không | Có | Có |
| `of()` | 0 | Không | Có | Có |
| `timer(300)` | 1 sau 300 ms | Không | Có | Có, sau timer |
| `interval(300)` | Nhiều | Không (thường) | Không (mặc định) | Chỉ khi unsubscribe |

### Empty Observable không đồng nghĩa “một giá trị rỗng”

~~~typescript
import {
  EMPTY, NEVER, of, throwError
} from 'rxjs';

const noEmission$ = EMPTY;
const emptyArray$ = of([] as readonly string[]);
const undefinedValue$ = of(undefined);
const failure$ = throwError(() => new Error('Không hợp lệ'));
const noTermination$ = NEVER;
~~~

Một `Course[]` rỗng có thể là response hợp lệ: danh sách không có khóa nào, nhưng **đã có một `next([])`** để UI chuyển thành success/empty-list. Nếu service trả `EMPTY` khi API không có dữ liệu, downstream `map`/`tap(next)` sẽ **không chạy**; UI có thể giữ `loading` nếu chỉ cập nhật status ở `next`.

## 2. Trục quan sát: next, error, complete và unsubscribe

~~~typescript
import {
  EMPTY, NEVER, throwError, finalize
} from 'rxjs';

const events: string[] = [];

const sub = EMPTY.pipe(
  finalize(() => events.push('finalize'))
).subscribe({
  next: () => events.push('next'),
  error: () => events.push('error'),
  complete: () => events.push('complete')
});

console.log(events); // ['complete', 'finalize']
console.log(sub.closed); // true
~~~

Với `throwError`, callback `error` chạy rồi `finalize`. Với `NEVER`, **chưa callback nào chạy** cho đến khi bạn gọi `unsubscribe`; lúc đó chỉ `finalize` chạy, không có `complete`/`error`:

~~~typescript
const neverEvents: string[] = [];

const neverSubscription = NEVER.pipe(
  finalize(() => neverEvents.push('finalize'))
).subscribe({
  next: () => neverEvents.push('next'),
  error: () => neverEvents.push('error'),
  complete: () => neverEvents.push('complete')
});

console.log(neverEvents); // []
neverSubscription.unsubscribe();
console.log(neverEvents); // ['finalize']
~~~

**Quan trọng:** `finalize` chạy khi complete, error **hoặc unsubscribe**. Do đó chỉ ghi log `finalize` không chứng minh nguồn đã hoàn tất thành công hoặc request thất bại. Trong kiểm thử, assert terminal callback và subscription time riêng.

### Phân biệt synchronous và asynchronous

`EMPTY` và `of(...)` thường emit/complete **đồng bộ khi subscribe**; `timer` và `HttpClient` phụ thuộc scheduling/IO:

~~~typescript
import { EMPTY, timer } from 'rxjs';

const order: string[] = [];
order.push('before');
EMPTY.subscribe({ complete: () => order.push('complete') });
order.push('after');
console.log(order); // ['before', 'complete', 'after']

// Với timer(0) thông thường, emission được lên lịch:
timer(0).subscribe(() => console.log('timer next'));
~~~

Đừng dựa vào sleep/thời gian hệ thống để test thời gian RxJS. Dùng `TestScheduler` hoặc các clock utilities phù hợp với loại scheduler đang kiểm tra.

## 3. Marble diagram: ký hiệu của ba nguồn cơ bản

~~~text
Time →

EMPTY:          |
Empty delayed:  ---|
Error:          #
Error delayed:  --#
NEVER:          ---------------------------->
One value:      (a|)
Value + done:   --a|
Two values:     -a--b|

Subscription:
                 ^----!
                 subscribe at ^
                 unsubscribe at !
~~~

Trong `TestScheduler.run` của RxJS, mỗi `-` thường đại diện một virtual frame/millisecond (không tương đương giây thực). `|` là complete, `#` là error, `(a|)` biểu diễn **next(a) và complete cùng virtual frame**, còn `^`/`!` thường mô tả điểm bắt đầu/kết thúc subscription.

### Chú ý dấu ngoặc `(a|)`

~~~text
Observable A:  (a|)
Observable B:  a|
~~~

Ở A, `next(a)` và `complete` cùng frame. Ở B, `complete` ở frame tiếp theo. Với operator tổ hợp có phụ thuộc completion, khác biệt một frame có thể làm test fail hoặc thay đổi thứ tự hủy.

### Cold khác Hot

- `cold('---a|')`: timeline bắt đầu **khi subscription xảy ra**; mỗi subscriber có thời điểm tương đối riêng.
- `hot('---a|')`: timeline được định nghĩa độc lập với subscriber; subscriber muộn có thể **bỏ lỡ** event trước lúc subscribe.
- Dòng subscription `'^---!'` kiểm tra **thời điểm subscribe/unsubscribe**, không phải một Observable output.

`TestScheduler.run` cung cấp helper `cold`, `hot`, `expectObservable`, `expectSubscriptions`, `time`, `flush` và các helper scheduling khác, phù hợp test deterministic. Nên tạo **mỗi test một `TestScheduler` mới**, tránh cache/lịch sử từ test khác.

## 4. Khung TestScheduler dùng Jasmine

~~~typescript
// stream-test-helpers.spec.ts
import { TestScheduler } from 'rxjs/testing';

describe('Marble basics', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('next + complete đúng virtual frames', () => {
    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('--a-b|', {
        a: 'A',
        b: 'B'
      });

      expectObservable(source$).toBe('--a-b|', {
        a: 'A',
        b: 'B'
      });
    });
  });
});
~~~

**Cách đọc:** một cold Observable emit A ở frame 2, B ở frame 4, complete ở frame 5. Test không cần `setTimeout` hoặc độ trễ thật.

### Test không chỉ là output

~~~typescript
scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
  const source$ = cold('--a-b|', {
    a: 'A', b: 'B'
  });

  expectObservable(source$).toBe('--a-b|', {
    a: 'A', b: 'B'
  });
  expectSubscriptions(source$.subscriptions).toBe('^----!');
});
~~~

Trong cùng test, `expectSubscriptions` xác nhận subscription bắt đầu frame 0 và đóng ở frame 5 khi source complete. Một test có output giống mong đợi **nhưng subscription không đóng** có thể vẫn gây leak; vì vậy test lifecycle là phần không thể bỏ.

### TestScheduler.run khác Jasmine fakeAsync

| Công cụ | Mục tiêu chính | Khi nên dùng |
| --- | --- | --- |
| `TestScheduler.run` | Marble, cold/hot subscriptions, RxJS time | Toán tử và pipeline RxJS thuần |
| `fakeAsync/tick` | Angular zone timers/microtasks trong vùng fake async | Angular integration có timer |
| `HttpTestingController` | Kiểm soát request/flush/error/cancel HTTP | HttpClient service, Effect, component |
| `TestBed fixture.destroy()` | Vòng đời injection/component | `takeUntilDestroyed`, provider cleanup |

Không tùy tiện lồng hai virtual clocks mà không kiểm soát scheduler. Một số operator hoặc Promise sử dụng cơ chế lên lịch khác nhau; test phải chọn công cụ sở hữu đồng hồ của luồng cần xác minh.

## 5. Kiểm thử EMPTY: complete không phải next

### Nguồn hoàn tất ngay

~~~typescript
// empty.spec.ts
import { EMPTY } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('EMPTY không phát next và complete cùng frame subscribe', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ expectObservable }) => {
    expectObservable(EMPTY).toBe('|');
  });
});
~~~

### Nguồn rỗng nhưng complete trễ

~~~typescript
it('delayed empty vẫn complete, không phát giá trị', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('---|');

    expectObservable(source$).toBe('---|');
    expectSubscriptions(source$.subscriptions).toBe('^--!');
  });
});
~~~

Việc không có `next` trong 3 frames đầu không có nghĩa source là `NEVER`. Source `'---|'` đã complete tại frame 3; `NEVER` thì không tự complete ở frame nào.

### Test số lần callback

~~~typescript
import { EMPTY } from 'rxjs';

it('EMPTY không gọi next nhưng có gọi complete', () => {
  const next = jasmine.createSpy('next');
  const error = jasmine.createSpy('error');
  const complete = jasmine.createSpy('complete');

  EMPTY.subscribe({ next, error, complete });

  expect(next).not.toHaveBeenCalled();
  expect(error).not.toHaveBeenCalled();
  expect(complete).toHaveBeenCalledTimes(1);
});
~~~

Không viết `expect(value).toBeUndefined()` để kết luận source rỗng, vì `of(undefined)` **thật sự đã emit**. Cần assert **số lần callback** hoặc dùng marble để nhìn sự kiện.

## 6. Test of(undefined), of([]) và of() để tránh sai hợp đồng dữ liệu

~~~typescript
import { of, map } from 'rxjs';

it('một giá trị undefined vẫn là một emission', () => {
  const values: unknown[] = [];
  of(undefined).subscribe(value => values.push(value));

  expect(values.length).toBe(1);
  expect(values[0]).toBeUndefined();
});

it('mảng rỗng vẫn là kết quả hợp lệ', () => {
  const lengths: number[] = [];
  of([] as readonly string[]).pipe(
    map(rows => rows.length)
  ).subscribe(length => lengths.push(length));

  expect(lengths).toEqual([0]);
});

it('of() không có arguments thì complete mà không emit', () => {
  const next = jasmine.createSpy('next');
  const complete = jasmine.createSpy('complete');

  of().subscribe({ next, complete });
  expect(next).not.toHaveBeenCalled();
  expect(complete).toHaveBeenCalledTimes(1);
});
~~~

Một API trả `[]` thường nên đưa UI tới `success/emptyResults`, không tự suy ra đó là “nguồn không emit”. Với HTTP `204 No Content`, HttpClient thường emit **một response body null** (tùy `observe` và phương thức), sau đó complete — xem phần HTTP testing ở mục 26.

## 7. Test nguồn phát error: throwError không complete

~~~typescript
// error.spec.ts
import { throwError } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('throwError phát lỗi đúng object và không complete', () => {
  const failure = new Error('Không tải được Course');
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ expectObservable }) => {
    expectObservable(
      throwError(() => failure)
    ).toBe('#', undefined, failure);
  });
});
~~~

### Error xảy ra sau một khoảng thời gian ảo

~~~typescript
it('error ở frame 2 và đóng subscription ở frame 2', () => {
  const failure = new Error('HTTP 503');
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--#', undefined, failure);

    expectObservable(source$).toBe('--#', undefined, failure);
    expectSubscriptions(source$.subscriptions).toBe('^-!');
  });
});
~~~

**Chú ý tham số thứ ba của `cold` và `toBe`:** dùng để xác định **error value** cho ký hiệu `#`. Nếu test kiểm tra identity/cause, truyền đúng object error; không chỉ so string tên lỗi.

### Error khác complete

~~~typescript
const events: string[] = [];
throwError(() => new Error('boom')).subscribe({
  next: () => events.push('next'),
  error: () => events.push('error'),
  complete: () => events.push('complete')
});
console.log(events); // ['error']; không có 'complete'.
~~~

Khi có `error`, subscription kết thúc nhưng callback `complete` **không chạy**. Nếu component chỉ dọn loading trong `complete`, nó sẽ kẹt sau lỗi HTTP. Cần xử lý `error` riêng hoặc dùng `finalize` cho cleanup không phân biệt outcome — nhưng không được coi mọi finalize là success.

## 8. Test NEVER: test bắt buộc chủ động kết thúc observation

~~~typescript
// never.spec.ts
import { NEVER } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('NEVER không emit và không tự complete trong cửa sổ test', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ expectObservable }) => {
    // Quan sát từ frame 0, chủ động unsubscribe ở frame 5.
    expectObservable(NEVER, '-----!').toBe('');
  });
});
~~~

Test này không khẳng định nguồn sẽ **vĩnh viễn** không complete bằng thực nghiệm vô hạn; nó xác nhận **trong 5 frames quan sát** không có `next/error/complete`, rồi chủ động đóng subscription. Chúng ta biết contract `NEVER` của RxJS, nhưng test vẫn phải có ranh giới hữu hạn để chạy ổn định.

### Assert subscription bắt đầu và dừng đúng chỗ

~~~typescript
it('NEVER cold source chỉ đóng khi consumer unsubscribe', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('----------'); // Không có '|', '#'.

    expectObservable(source$, '-----!').toBe('');
    expectSubscriptions(source$.subscriptions).toBe('^----!');
  });
});
~~~

Nếu bỏ `'-----!'`, scheduler có thể hoàn tất việc flush khi hết các scheduled tasks mà subscription **vẫn đang mở**. Một test “pass” vì không có emission nào **chưa chứng minh teardown xảy ra**.

### Test finalize khi chủ động unsubscribe

~~~typescript
import { finalize } from 'rxjs';

it('unsubscribe gọi finalize mà không phát complete', () => {
  const finalized: string[] = [];
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('----------');
    const piped$ = source$.pipe(
      finalize(() => finalized.push('teardown'))
    );

    expectObservable(piped$, '---!').toBe('');
    expectSubscriptions(source$.subscriptions).toBe('^--!');
  });

  // Assert sau run(): virtual scheduler đã flush.
  expect(finalized).toEqual(['teardown']);
});
~~~

**Lỗi test hay gặp:** assert `finalized` **ngay bên trong callback `run` trước `flush`**; khi ấy event chưa chạy theo thời gian ảo nên kết luận sai. Sau `run` hoặc sau `flush()` rõ ràng là chỗ an toàn để kiểm tra side-effect counters.

## 9. defaultIfEmpty: nguồn rỗng mới emit fallback

`defaultIfEmpty` chỉ phát giá trị mặc định **khi upstream complete mà chưa phát bất kỳ `next` nào**. Nó không xử lý `error`, không can thiệp `NEVER` và không biến một `[]` thành giá trị khác.

~~~typescript
// default-if-empty.spec.ts
import {
  defaultIfEmpty, of
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('EMPTY delayed phát default đúng frame complete', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('---|');
    const result$ = source$.pipe(
      defaultIfEmpty('không có dữ liệu')
    );

    expectObservable(result$).toBe('---(d|)', {
      d: 'không có dữ liệu'
    });
  });
});

it('nguồn đã emit [] thì không phát default', () => {
  const values: Array<readonly string[]> = [];

  of([] as readonly string[]).pipe(
    defaultIfEmpty(['fallback'])
  ).subscribe(value => values.push(value));

  expect(values).toEqual([[]]);
});
~~~

Ký hiệu `'---(d|)'` nghĩa là source complete tại frame 3; operator phát default và complete **cùng frame 3**. Không ghi `'---d|'` vì như vậy bạn đang đòi complete ở frame 4.

### defaultIfEmpty không xử lý NEVER/error

~~~typescript
import {
  NEVER, defaultIfEmpty, throwError
} from 'rxjs';

// NEVER không complete → defaultIfEmpty không có cơ hội emit.
const stillNever$ = NEVER.pipe(defaultIfEmpty('fallback'));

// throwError kết thúc bằng error → defaultIfEmpty không chạy.
const stillError$ = throwError(() => new Error('HTTP 503'))
  .pipe(defaultIfEmpty('fallback'));
~~~

Muốn xử lý error, dùng `catchError`; muốn chặn nguồn không bao giờ kết thúc, dùng `timeout` hoặc một signal hủy rõ ràng. Không kỳ vọng một operator xử lý ba trường hợp chỉ vì tên nó có chữ “empty”.

## 10. throwIfEmpty và first: không có giá trị là một lỗi domain?

Trong một số hợp đồng API/stream, nguồn **phải phát ít nhất một record**. Khi complete mà không emit, đó là lỗi:

~~~typescript
import { throwIfEmpty } from 'rxjs';

it('throwIfEmpty chuyển empty completion thành error', () => {
  const problem = new Error('Không có bản ghi bắt buộc');
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('---|');
    const result$ = source$.pipe(
      throwIfEmpty(() => problem)
    );

    expectObservable(result$).toBe('---#', undefined, problem);
  });
});
~~~

Nếu không truyền error factory, `throwIfEmpty` dùng lỗi kiểu `EmptyError`. `first()` trên một nguồn complete rỗng cũng có thể phát `EmptyError`; khác với `take(1)`, vốn chỉ complete rỗng khi upstream complete mà không có giá trị.

### Lựa chọn dựa trên hợp đồng

| Mong muốn | Operator/giải pháp |
| --- | --- |
| Không có item là một kết quả bình thường | `defaultIfEmpty(fallback)` |
| Không có item là một lỗi | `throwIfEmpty(() => error)` |
| Chỉ cần item đầu, nếu empty thì complete rỗng | `take(1)` |
| Bắt buộc có item đầu | `first()` hoặc `firstValueFrom` với policy phù hợp |
| Không biết nguồn có thể treo không | `timeout`/cancellation trước khi lấy first |

Một hệ thống tìm kiếm trả 0 kết quả thường phải render **danh sách rỗng thành công**, không nên `throwIfEmpty` để biến tình huống bình thường thành lỗi server.

## 11. isEmpty và materialize: quan sát contract bằng dữ liệu

`isEmpty` phát một boolean để biểu diễn stream có emit giá trị hay không. Với một `next` đầu tiên, nó có thể phát `false` và unsubscribe upstream ngay, không cần chờ complete:

~~~typescript
import { isEmpty } from 'rxjs';

it('isEmpty true cho nguồn complete rỗng', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ cold, expectObservable }) => {
    expectObservable(cold('---|').pipe(isEmpty()))
      .toBe('---(t|)', { t: true });
  });
});

it('isEmpty false ngay khi next đầu xuất hiện', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--a----|', { a: 5 });
    expectObservable(source$.pipe(isEmpty()))
      .toBe('--(f|)', { f: false });
    expectSubscriptions(source$.subscriptions).toBe('^-!');
  });
});
~~~

`materialize` chuyển `next/error/complete` thành các đối tượng `Notification` (kind `'N'/'E'/'C'`); output của `materialize` sau đó complete bình thường, kể cả khi upstream error:

~~~typescript
import { materialize, map } from 'rxjs';

it('materialize biểu diễn error như notification E', () => {
  const failure = new Error('mất mạng');
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--#', undefined, failure);
    const notifications$ = source$.pipe(
      materialize(),
      map(notification => notification.kind)
    );
    expectObservable(notifications$).toBe('--(e|)', { e: 'E' });
  });
});
~~~

`materialize` là công cụ rất tốt khi cần **quan sát lỗi như dữ liệu trong test/tracing**, nhưng không nên tự động lưu mọi `Notification` vào state nghiệp vụ. Nếu đã materialize để bắt lỗi, cần thiết kế rõ việc `dematerialize` hoặc chuyển thành result union ở boundary sau.

## 12. catchError: lỗi thành fallback, nhưng nguồn tiếp tục sống hay không?

`catchError` có thể chuyển một error thành một Observable thay thế. Vị trí của operator quyết định **phần nào của pipeline kết thúc**:

~~~typescript
// catch-error.spec.ts
import {
  catchError, of
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('error tại frame 2 phát fallback và complete cùng frame', () => {
  const failure = new Error('HTTP 503');
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--#', undefined, failure);
    const result$ = source$.pipe(
      catchError(() => of('thử lại'))
    );

    expectObservable(result$).toBe('--(f|)', {
      f: 'thử lại'
    });
  });
});
~~~

Đây là test **một subscription**. Khi upstream error, `catchError` thay nó bằng `of('thử lại')` rồi output complete. Điều đó đúng cho một HTTP call, nhưng **không có nghĩa** outer `Actions` stream hay luồng click bên ngoài vẫn nghe event mới.

### Anti-pattern: bắt lỗi ở ngoài switchMap

~~~typescript
// PHẢN VÍ DỤ: một lần HTTP lỗi làm click stream kết thúc.
const broken$ = clicks$.pipe(
  switchMap(id => api.getById(id)),
  catchError(() => of(null))
);
~~~

Khi HTTP của một click lỗi, `catchError` ở ngoài `switchMap` thay toàn bộ chuỗi clicks bằng `of(null)`, sau đó complete; click sau không được xử lý trong subscription ấy.

### Đúng: bắt lỗi trong inner

~~~typescript
const resilient$ = clicks$.pipe(
  switchMap(id =>
    api.getById(id).pipe(
      catchError(() => of(null))
    )
  )
);
~~~

Lỗi của một request được chuyển thành giá trị fallback của **inner đó**; outer clicks vẫn sống nếu nguồn clicks chưa complete. Tuy nhiên `null` nên được mô hình hóa rõ như `{kind:'error'}` thay vì trộn với kết quả hợp lệ nếu domain cũng dùng null.

### Marble test: lỗi request A, B vẫn chạy

~~~typescript
import { switchMap } from 'rxjs';

it('catchError inner giúp B vẫn chạy sau A lỗi', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ hot, cold, expectObservable }) => {
    const clicks$ = hot('a---b---|', {
      a: 'A', b: 'B'
    });
    const failA$ = cold('--#');
    const okB$ = cold('--x|', { x: 'result-B' });

    const results$ = clicks$.pipe(
      switchMap(id =>
        (id === 'A' ? failA$ : okB$).pipe(
          catchError(() => of('fallback-A'))
        )
      )
    );

    expectObservable(results$).toBe('--f---x-|', {
      f: 'fallback-A',
      x: 'result-B'
    });
  });
});
~~~

Giải thích thời điểm: A ở frame 0, error ở frame 2 → `fallback-A` frame 2; B tới frame 4, inner B emit ở frame 6 rồi complete ở frame 7; outer clicks complete ở frame 8, vì vậy output complete frame 8. Test này có một mốc hoàn tất rõ, không dựa vào đồng hồ thật.

## 13. retry: chỉ retry error, không retry EMPTY

~~~typescript
import { retry } from 'rxjs';

it('retry({count:2}) subscribe tối đa 3 attempts khi error', () => {
  const failure = new Error('Tạm thời lỗi');
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--#', undefined, failure);
    const result$ = source$.pipe(retry({ count: 2 }));

    expectObservable(result$).toBe('------#', undefined, failure);
    expectSubscriptions(source$.subscriptions).toBe([
      '^-!',
      '--^-!',
      '----^-!'
    ]);
  });
});
~~~

Timeline: attempt 1 lỗi frame 2, attempt 2 lỗi frame 4, attempt 3 lỗi frame 6; sau đó error đi tới downstream. `retry` **không được gọi** khi source complete bình thường, dù nó chưa phát giá trị.

~~~typescript
it('retry không tạo thêm subscription cho nguồn empty', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--|');
    expectObservable(source$.pipe(retry({ count: 4 })))
      .toBe('--|');
    expectSubscriptions(source$.subscriptions).toBe('^-!');
  });
});
~~~

**Ngược lại, `repeat` được kích hoạt bởi completion**, không phải error. Nếu lặp một nguồn `EMPTY` tức thì mà không giới hạn, bạn có thể tạo vòng lặp đồng bộ hoặc chiếm CPU. Dùng count hữu hạn/điều kiện dừng và test subscription rõ.

### Với POST/PUT, không retry mù quáng

Lỗi HTTP sau khi server commit có thể làm client không biết kết quả. `retry` sẽ **gửi lại command**; chỉ làm vậy khi backend hỗ trợ idempotency key, hoặc nghiệp vụ có cơ chế đối soát. GET thường an toàn hơn để retry về mặt side effect, nhưng vẫn cần giới hạn số lần và backoff.

## 14. timeout: chuyển “không có sự kiện” thành kết quả có giới hạn

`timeout({ first: ... })` đặt hạn cho **giá trị đầu tiên**. Một nguồn `NEVER` không emit sẽ phát `TimeoutError` tại hạn nếu không dùng fallback; có thể cung cấp `with` để trả Observable khác.

~~~typescript
// timeout.spec.ts
import {
  timeout, of
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('NEVER nhận fallback tại deadline 3 virtual frames', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('----------'); // Không phát và complete.
    const bounded$ = source$.pipe(
      timeout({
        first: 3,
        with: () => of('timed-out')
      })
    );

    expectObservable(bounded$).toBe('---(t|)', {
      t: 'timed-out'
    });
  });
});
~~~

### EMPTY hoàn tất trước deadline không phải timeout

~~~typescript
it('source complete rỗng trước deadline thì giữ complete rỗng', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--|');
    const bounded$ = source$.pipe(
      timeout({
        first: 3,
        with: () => of('timed-out')
      })
    );

    expectObservable(bounded$).toBe('--|');
  });
});
~~~

### Giá trị đến quá trễ

~~~typescript
it('first emission ở frame 4 không vượt deadline frame 3', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('----a|', { a: 'late' });
    const result$ = source$.pipe(
      timeout({
        first: 3,
        with: () => of('timeout')
      })
    );

    expectObservable(result$).toBe('---(t|)', {
      t: 'timeout'
    });
    expectSubscriptions(source$.subscriptions).toBe('^--!');
  });
});
~~~

**Timeout không chứng minh backend chưa làm việc.** Nó chỉ xác định client không quan sát emission trong thời hạn đã đặt. Với mutation, timeout có thể dẫn tới “outcome unknown”, không phải bảo đảm lệnh chưa commit.

### `first` khác `each`

- `timeout({ first: 3000 })`: giới hạn thời gian chờ emission đầu.
- `timeout({ each: 3000 })`: giới hạn khoảng trống giữa các emissions (và thời gian chờ ban đầu tùy cấu hình).
- `timeout({ first: 3000, each: 3000 })`: đặt hai chính sách nếu cần.

Nếu một HTTP Observable chỉ phát một result, `first` thường là mốc rõ hơn. Với WebSocket có nhiều emissions, `each` có thể dùng để nhận biết stream ngừng phát quá lâu — nhưng im lặng có thể là bình thường theo domain, cần định nghĩa heartbeat/timeout hợp lý.

## 15. takeUntil: notifier complete không giống notifier emit

`takeUntil(notifier$)` dừng nguồn khi **notifier phát một `next`**, không phải khi notifier chỉ complete rỗng.

~~~typescript
// take-until.spec.ts
import { takeUntil } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('notifier chỉ complete rỗng thì không dừng nguồn', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--a-b---|', {
      a: 'A', b: 'B'
    });
    const notifier$ = cold('---|');

    expectObservable(source$.pipe(takeUntil(notifier$)))
      .toBe('--a-b---|', {
        a: 'A', b: 'B'
      });
  });
});

it('notifier next ở frame 3 hủy source trước B', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--a-b---|', {
      a: 'A', b: 'B'
    });
    const notifier$ = cold('---x|', { x: true });

    expectObservable(source$.pipe(takeUntil(notifier$)))
      .toBe('--a|', { a: 'A' });
    expectSubscriptions(source$.subscriptions).toBe('^--!');
  });
});
~~~

### Notifier EMPTY, NEVER và of(true)

| `notifier$` | Tác dụng với `source$.pipe(takeUntil(notifier$))` |
| --- | --- |
| `EMPTY` | Không hủy; notifier chỉ complete |
| `NEVER` | Không hủy từ notifier; source tự quyết định |
| `of(true)` | Hủy ngay khi subscribe; source có thể chưa được subscribe |
| `Subject` phát `next` lúc destroy | Dừng source khi event hủy được phát |
| Notifier phát `error` | Lỗi propagate, trừ khi được xử lý rõ |

**Lỗi thường gặp:** code gọi `destroy$.complete()` mà **không gọi `destroy$.next()`**; `takeUntil(destroy$)` sẽ **không** unsubscribe nguồn đang chạy. Với Angular hiện đại, `takeUntilDestroyed` thường an toàn và ngắn hơn nếu có injection context đúng.

## 16. Đặt takeUntil sau higher-order operator để dọn inner

Thứ tự operator có thể quyết định request con có được unsubscribe hay không.

~~~typescript
// RỦI RO: outer complete, inner đang chạy có thể tiếp tục.
source$.pipe(
  takeUntil(destroy$),
  switchMap(id => api.getById(id))
);

// Thường đúng khi muốn dọn cả outer lẫn active inner:
source$.pipe(
  switchMap(id => api.getById(id)),
  takeUntil(destroy$)
);
~~~

Nếu `takeUntil` đặt **trước** `switchMap`, nguồn outer complete khi destroy, nhưng `switchMap` có semantics chờ **inner đang hoạt động complete** trước khi output complete. Nếu inner là `NEVER` hoặc HTTP không được teardown, subscription có thể tiếp tục tồn tại. Đặt `takeUntil` **sau** higher-order operator dọn toàn bộ output chain, gồm inner hiện hành.

### Marble test teardown đúng chỗ

~~~typescript
it('takeUntil sau switchMap dừng một inner NEVER', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const events$ = hot('a--------', { a: 'A' });
    const destroy$ = hot('---d------', { d: true });
    const inner$ = cold('----------'); // Không complete.

    const result$ = events$.pipe(
      switchMap(() => inner$),
      takeUntil(destroy$)
    );

    expectObservable(result$).toBe('---|');
    expectSubscriptions(inner$.subscriptions).toBe('^--!');
  });
});
~~~

Ở frame 0, event A subscribe vào inner `NEVER`. Khi destroy emit frame 3, `takeUntil` complete output và unsubscribe inner tại frame 3; test kiểm tra cả output lẫn subscription.

## 17. combineLatest: có giá trị từ *mọi* nguồn thì mới emit

`combineLatest` cần **ít nhất một `next` từ từng nguồn** mới phát giá trị tổng hợp. Một nguồn complete rỗng khiến việc có đủ giá trị trở nên bất khả thi; một nguồn `NEVER` giữ “chưa có dữ liệu” mãi.

~~~typescript
// combine-latest.spec.ts
import {
  combineLatest, EMPTY, NEVER, of
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('combineLatest có một nguồn EMPTY và các nguồn đều complete', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ cold, expectObservable }) => {
    const a$ = cold('--a|', { a: 'Course A' });
    const b$ = cold('---|'); // Không emit.

    expectObservable(combineLatest([a$, b$]))
      .toBe('---|'); // Complete rỗng, không có array kết quả.
  });
});

it('combineLatest với NEVER không có kết quả trong cửa sổ', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ expectObservable }) => {
    expectObservable(
      combineLatest([of('Course'), NEVER]),
      '-----!'
    ).toBe('');
  });
});

it('combineLatest emit khi cả hai đã phát ít nhất một lần', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ cold, expectObservable }) => {
    const course$ = cold('--a|', { a: 'A' });
    const instructor$ = cold('---b|', { b: 'Minh' });

    expectObservable(
      combineLatest([course$, instructor$])
    ).toBe('---x|', {
      x: ['A', 'Minh']
    });
  });
});
~~~

Ở test cuối, Course emit ở frame 2, Instructor emit frame 3 → lần đầu có đủ cả hai tại frame 3. Course complete frame 3, Instructor complete frame 4 → `combineLatest` complete frame 4. Đây là **giá trị tổng hợp**; không phải “nguồn dữ liệu đã hoàn tất từ frame 3”.

### Nếu một nguồn complete rỗng còn nguồn kia NEVER?

~~~text
combineLatest([EMPTY, NEVER])
  → Không thể có giá trị tổng hợp,
    nhưng cũng không nhất thiết complete
    vì source NEVER vẫn active.
~~~

Không suy rằng “một nguồn EMPTY thì combineLatest *luôn* complete tức thì”. Hành vi completion còn liên quan các nguồn khác có hoàn tất hay không. Để xử lý một nguồn phải có giá trị, cân nhắc `startWith`/`defaultIfEmpty` **theo domain**, hoặc thiết kế loading/error state khác; không bơm giá trị giả chỉ để ép UI hoạt động.

## 18. forkJoin: tất cả phải complete **và** mỗi nguồn phải có giá trị

`forkJoin` thường dùng khi muốn đợi các Observable **hữu hạn** rồi lấy giá trị cuối. Với các nguồn:

| Input | Kết quả `forkJoin` |
| --- | --- |
| `[of('A'), of('B')]` | Một `next(['A','B'])` rồi complete |
| `[of('A'), EMPTY]` | Complete mà không emit |
| `[of('A'), NEVER]` | Không emit và không complete |
| `[of('A'), throwError(error)]` | Error; hủy các nhánh còn sống |
| `[of([]), of('B')]` | Emit `[[], 'B']` (mảng rỗng vẫn là giá trị) |

~~~typescript
// fork-join.spec.ts
import {
  EMPTY, NEVER, forkJoin, of
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('forkJoin một nguồn complete rỗng → output complete rỗng', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ cold, expectObservable }) => {
    const course$ = cold('--c|', { c: 'Course A' });
    const teacher$ = cold('---|');

    expectObservable(forkJoin([course$, teacher$]))
      .toBe('---|');
  });
});

it('forkJoin có NEVER → không complete trước khi hủy', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ expectObservable }) => {
    expectObservable(
      forkJoin([of('A'), NEVER]),
      '-----!'
    ).toBe('');
  });
});

it('forkJoin lấy giá trị cuối của các nguồn hữu hạn', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ cold, expectObservable }) => {
    const a$ = cold('-a-b|', { a: 1, b: 2 });
    const b$ = cold('--x|', { x: 'teacher' });

    expectObservable(forkJoin([a$, b$])).toBe('----(r|)', {
      r: [2, 'teacher']
    });
  });
});
~~~

Giải thích test cuối: A emit 1 tại frame 1, 2 tại frame 3 và complete frame 4; B emit `teacher` tại frame 2 và complete frame 3. Khi cả hai đã complete ở frame 4, `forkJoin` phát cặp **giá trị cuối** rồi complete **cùng frame 4**.

### Vì sao forkJoin gây loading vô hạn?

Nếu một nhánh là subscription dài hạn như `interval()`, WebSocket hoặc `NEVER`, `forkJoin` không thể complete theo điều kiện bình thường. Thay vì sửa bằng một `setTimeout` mù quáng, xem domain:

- Chỉ cần **snapshot đầu** của stream dài hạn? Dùng `take(1)` có kiểm soát.
- Nguồn có thể không bao giờ phát? Dùng `timeout` hoặc fallback domain rõ.
- Cần kết hợp **trạng thái mới nhất liên tục**, không đợi complete? Dùng `combineLatest` hoặc `withLatestFrom` theo trường hợp.
- Có thể không có record? Định nghĩa `EMPTY` là lỗi, fallback hay kết quả rỗng theo hợp đồng trước khi gọi `forkJoin`.

## 19. zip và withLatestFrom với nguồn rỗng/never

`zip` cần **một phần tử từ mỗi nguồn** để tạo mỗi cặp. Nếu một nguồn complete và không còn phần tử để ghép, output complete; `NEVER` không cung cấp phần tử nào.

~~~typescript
import {
  EMPTY, NEVER, of, zip
} from 'rxjs';

// Không có cặp nào vì EMPTY không emit:
const emptyZipped$ = zip(of('A'), EMPTY);

// Không có cặp và không complete vì NEVER không phát:
const waitingZipped$ = zip(of('A'), NEVER);

// Emit đúng một cặp; phần tử thừa không tạo thêm cặp:
const onePair$ = zip(of(1, 2), of('first'));
~~~

`withLatestFrom` chỉ emit **khi nguồn chính emit**, và lúc đó các nguồn phụ phải có ít nhất một giá trị. Nếu nguồn phụ `EMPTY`/`NEVER` chưa từng emit, nguồn chính có thể complete mà không tạo kết quả nào:

~~~typescript
import { withLatestFrom } from 'rxjs';

it('withLatestFrom(EMPTY) không có latest value để ghép', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ cold, expectObservable }) => {
    const clicks$ = cold('--a-b|', {
      a: 'click-A', b: 'click-B'
    });
    const metadata$ = cold('|');

    expectObservable(
      clicks$.pipe(withLatestFrom(metadata$))
    ).toBe('-----|'); // Không có next; source chính complete.
  });
});
~~~

Điều đáng chú ý là `withLatestFrom(EMPTY)` không tự phát một lỗi “thiếu metadata”. Nếu nghiệp vụ yêu cầu metadata, bạn phải đặt validation/fallback/guard rõ, không coi im lặng là thành công.

## 20. startWith khác defaultIfEmpty

`startWith` luôn phát một giá trị **trước các giá trị upstream**, kể cả upstream là `NEVER`. `defaultIfEmpty` chỉ phát khi upstream **complete rỗng**:

~~~typescript
import {
  NEVER, defaultIfEmpty, startWith
} from 'rxjs';

const a$ = NEVER.pipe(startWith('initial'));
const b$ = NEVER.pipe(defaultIfEmpty('fallback'));
~~~

Trong đó:

- `a$` phát một lần `'initial'` rồi **không complete**.
- `b$` **không phát gì và không complete**.

Marble:

~~~text
NEVER:                       ------------------>
NEVER + startWith('initial'): i----------------->
NEVER + defaultIfEmpty(...): ------------------>
~~~

### Test startWith(NEVER) có một next nhưng vẫn đang chạy

~~~typescript
it('startWith phát initial nhưng không làm NEVER complete', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ expectObservable }) => {
    const source$ = NEVER.pipe(startWith('initial'));
    expectObservable(source$, '-----!').toBe('i', {
      i: 'initial'
    });
  });
});
~~~

**UI caveat:** `startWith(null)` có thể giúp `combineLatest` emit, nhưng cũng có thể biến **“chưa có data”** thành `null` mà downstream tưởng là result cuối. Tạo discriminated union như `{kind:'loading'}` và `{kind:'success',data}` tốt hơn nếu domain cần biết freshness.

## 21. Higher-order operators: EMPTY và NEVER có thể làm mất cả quy trình

Khi outer phát nhiều intent, inner là `EMPTY`, `throwError` hoặc `NEVER` thì concurrency operator quyết định điều gì xảy ra với các intent sau.

### switchMap: có thể rời một inner NEVER khi input mới tới

~~~typescript
// higher-order.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('switchMap hủy NEVER(A) khi B tới và nhận result B', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const requests$ = hot('a---b---|', {
      a: 'A', b: 'B'
    });
    const neverA$ = cold('----------');
    const successB$ = cold('--x|', { x: 'Course B' });

    const result$ = requests$.pipe(
      switchMap(id => id === 'A' ? neverA$ : successB$)
    );

    expectObservable(result$).toBe('------x-|', {
      x: 'Course B'
    });
    expectSubscriptions(neverA$.subscriptions).toBe('^---!');
    expectSubscriptions(successB$.subscriptions)
      .toBe('----^--!');
  });
});
~~~

Ở frame 4, B đến và `switchMap` unsubscribe A `NEVER`. B emit frame 6, complete frame 7; outer complete frame 8, output complete frame 8. Điều này **không** nói server đã dừng request A — chỉ mô tả subscription trong pipeline.

### concatMap: inner NEVER làm hàng đợi tắc

~~~typescript
import { concatMap } from 'rxjs';

it('concatMap không xử lý B khi A là NEVER', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const inputs$ = hot('a-b---|', { a: 'A', b: 'B' });
    const neverA$ = cold('----------');
    const nextB$ = cold('--x|', { x: 'B' });

    const result$ = inputs$.pipe(
      concatMap(id => id === 'A' ? neverA$ : nextB$)
    );

    expectObservable(result$, '--------!').toBe('');
    expectSubscriptions(neverA$.subscriptions).toBe('^-------!');
    expectSubscriptions(nextB$.subscriptions).toBe([]);
  });
});
~~~

Outer đã có B, nhưng `concatMap` xếp hàng và chờ A complete. A là `NEVER` nên B không bao giờ được subscribe trong test. Nếu domain cần **timeout** cho A trước khi tiếp tục hàng đợi, đặt timeout/catch trong inner và kiểm tra kết quả sau recovery.

### exhaustMap: inner NEVER khiến mọi input sau bị bỏ

~~~typescript
import { exhaustMap } from 'rxjs';

it('exhaustMap bỏ B khi A vẫn active vô hạn', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ hot, cold, expectObservable }) => {
    const clicks$ = hot('a-b---|', { a: 'A', b: 'B' });
    const never$ = cold('----------');

    expectObservable(
      clicks$.pipe(exhaustMap(() => never$)),
      '--------!'
    ).toBe('');
  });
});
~~~

Đây là một lỗi hay gặp với NgRx Effect submit: nếu một service trả `NEVER` hoặc một Promise không settle được mà adapter không có timeout/cancellation, nút Submit mới bị `exhaustMap` bỏ mãi trong vòng đời subscription.

### mergeMap: inner NEVER giữ output chưa complete

~~~typescript
import { mergeMap } from 'rxjs';

it('mergeMap nhận result B nhưng vẫn chưa complete vì A NEVER', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ hot, cold, expectObservable }) => {
    const inputs$ = hot('a-b---|', { a: 'A', b: 'B' });
    const neverA$ = cold('----------');
    const okB$ = cold('--x|', { x: 'B-result' });

    const result$ = inputs$.pipe(
      mergeMap(id => id === 'A' ? neverA$ : okB$)
    );

    expectObservable(result$, '--------!').toBe('----x', {
      x: 'B-result'
    });
  });
});
~~~

`mergeMap` cho phép B emit dù A vẫn chạy; nhưng output không tự complete vì A vẫn chưa hoàn tất. Nếu dùng `lastValueFrom` trên result này, Promise cũng sẽ không resolve, dù đã thấy B-result trước đó.

## 22. firstValueFrom và lastValueFrom: đừng tạo Promise treo

`firstValueFrom` resolve khi Observable phát **`next` đầu tiên**, rồi unsubscribe. `lastValueFrom` cần Observable **complete** để trả giá trị cuối cùng. Nguồn hoàn tất rỗng sẽ reject `EmptyError` (nếu không cấu hình default); nguồn error sẽ reject lỗi upstream; nguồn `NEVER` có thể làm Promise **không bao giờ settle**.

| Nguồn | `firstValueFrom` | `lastValueFrom` |
| --- | --- | --- |
| `of(1, 2)` | Resolve `1` | Resolve `2` |
| `of([])` | Resolve `[]` | Resolve `[]` |
| `EMPTY` | Reject `EmptyError` mặc định | Reject `EmptyError` mặc định |
| `throwError(error)` | Reject `error` | Reject `error` |
| `NEVER` | Không settle | Không settle |
| `interval(1000)` không complete | Có thể resolve giá trị đầu | Không resolve nếu không giới hạn |
| `interval(1000).pipe(take(3))` | Resolve giá trị đầu | Resolve giá trị thứ ba |

### Test Promise với nguồn hữu hạn

~~~typescript
// promise-bridge.spec.ts
import {
  EMPTY, EmptyError, firstValueFrom,
  lastValueFrom, of
} from 'rxjs';

describe('firstValueFrom và lastValueFrom', () => {
  it('first và last trả hai giá trị khác nhau', async () => {
    expect(await firstValueFrom(of(1, 2))).toBe(1);
    expect(await lastValueFrom(of(1, 2))).toBe(2);
  });

  it('EMPTY reject theo hợp đồng thay vì resolve undefined', async () => {
    await expectAsync(firstValueFrom(EMPTY))
      .toBeRejectedWithError(EmptyError);
    await expectAsync(lastValueFrom(EMPTY))
      .toBeRejectedWithError(EmptyError);
  });

  it('có thể cung cấp defaultValue cho EMPTY', async () => {
    const value = await firstValueFrom(EMPTY, {
      defaultValue: 'không có Course'
    });
    expect(value).toBe('không có Course');
  });
});
~~~

**Không viết test như sau:**

~~~typescript
// SAI: test có thể treo mãi, chặn test runner.
// it('NEVER không có dữ liệu', async () => {
//   await firstValueFrom(NEVER);
// });
~~~

Thay vì cố “chờ một lúc để chứng minh không bao giờ”, hãy assert bằng virtual time có **unsubscribe cutoff**, hoặc đưa một `timeout` vào **Observable trước khi chuyển sang Promise**.

~~~typescript
import {
  NEVER, Observable, firstValueFrom, timeout
} from 'rxjs';

const source$: Observable<string> = NEVER;

// Trong code ứng dụng có deadline 2.000 ms:
async function readOneWithTimeout(): Promise<string> {
  return firstValueFrom(
    source$.pipe(
      timeout({ first: 2000 })
    )
  );
}
// Hàm trên REJECT sau deadline, không resolve.
// Đừng gọi trực tiếp trong test không kiểm soát đồng hồ.
~~~

Ở ví dụ này `source$` được khai báo với kiểu `Observable<string>` nhưng nhận nguồn `NEVER` để mô phỏng API im lặng. Trong ứng dụng thật, nó có thể đến từ service. Sau timeout, RxJS phát `TimeoutError`; `firstValueFrom` reject thay vì giữ Promise unresolved.

### Vì sao Promise.race không luôn đủ cho cleanup?

~~~typescript
// CẨN THẬN:
// await Promise.race([firstValueFrom(source$), timeoutPromise]);
~~~

`Promise.race` có thể trả trước nhờ timeout Promise nhưng **không tự unsubscribe** subscription mà `firstValueFrom(source$)` đã tạo. Với nguồn `NEVER`, công việc cũ còn có thể sống. Đặt `timeout` / `takeUntil` **trong Observable pipeline** trước khi chuyển Promise để cơ chế hủy diễn ra đúng.

## 23. Test nguồn bị filter đến không còn item

Một nguồn không tự `EMPTY`, nhưng pipeline `filter` có thể **không phát giá trị nào**. Với nguồn hữu hạn, output sau filter vẫn complete; với nguồn dài hạn, output có thể không phát và cũng không complete:

~~~typescript
import {
  filter, interval, of, take
} from 'rxjs';

const finiteNoMatch$ = of(1, 2, 3).pipe(
  filter(value => value > 100)
);
// Complete rỗng.

const longRunningNoMatch$ = interval(1000).pipe(
  filter(value => value < 0)
);
// Trong điều kiện đã nêu, không emit và không complete.
// Test/consumer phải chủ động hủy.

const boundedNoMatch$ = interval(1000).pipe(
  take(3),
  filter(value => value < 0)
);
// Sau 3 emissions từ interval, output complete rỗng.
~~~

### Đừng nhầm “chưa thấy event” với NEVER

Một HTTP request chậm, một Subject chờ user click hoặc một WebSocket chưa nhận message **có cùng biểu hiện quan sát** với `NEVER` trong một khoảng thời gian ngắn. Test không thể suy ra hợp đồng vô hạn chỉ từ “sau 5 ms vẫn chưa có next”. Cần biết nguồn được cấu tạo thế nào, và test termination/cancellation theo ranh giới hữu hạn.

## 24. shareReplay và nguồn NEVER: refCount ảnh hưởng cleanup

`shareReplay` có thể chia sẻ một Observable giữa nhiều subscribers. Cấu hình `refCount` ảnh hưởng việc **unsubscribing subscriber cuối** có dọn upstream không:

~~~typescript
import { shareReplay } from 'rxjs';

const shared$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Nếu source `NEVER` hoặc một nguồn dài hạn, `refCount:true` thường giúp unsubscribe upstream khi không còn subscribers, với điều kiện cả chuỗi chia sẻ được sử dụng đúng. Với `refCount:false`, upstream có thể tiếp tục giữ subscription dù consumer cuối đã rời view.

### Test refCount true với nguồn không hoàn tất

~~~typescript
it('shareReplay refCount true dọn upstream khi hết subscriber', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('----------'); // Không complete.
    const shared$ = source$.pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );

    expectObservable(shared$, '---!').toBe('');
    expectSubscriptions(source$.subscriptions).toBe('^--!');
  });
});
~~~

Không chỉ nhìn giá trị trả về mà bỏ qua số lượng subscribers và teardown. Nếu một service giữ một manual subscription riêng hoặc một consumer khác vẫn sống, refCount không về 0 — dọn component A không đồng nghĩa upstream đã hủy.

## 25. Angular AsyncPipe và toSignal với nguồn rỗng/never

`AsyncPipe` quản lý subscription khi view dùng Observable và unsubscribe khi view destroy. Nhưng nếu source `NEVER`, template không nhận giá trị mới; nếu source `EMPTY`, template cũng có thể không nhận giá trị nào dù subscription đã complete.

### Khi nào cần một trạng thái tách biệt?

~~~typescript
type LoadState<T> =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'success'; readonly data: T }
  | { readonly kind: 'error'; readonly message: string };
~~~

Thay vì dựng UI từ `value$ | async` và đoán null là loading, có thể cung cấp `Observable<LoadState<T>>` hoặc Signals state có ý nghĩa rõ:

~~~typescript
import {
  map, of, startWith, catchError
} from 'rxjs';

const state$ = api.listCourses().pipe(
  map(courses => ({
    kind: 'success' as const,
    data: courses
  })),
  startWith({ kind: 'loading' as const }),
  catchError(() => of({
    kind: 'error' as const,
    message: 'Không tải được danh sách.'
  }))
);
~~~

Ở đoạn này, `api.listCourses` là dependency của service/component. **Nếu API trả `EMPTY`**, stream chỉ phát `loading` rồi complete, không có transition success/error. Nếu empty completion được phép, phải bổ sung `defaultIfEmpty` **trước `map`**, như mục 9, hoặc một operator xử lý completion rỗng theo contract:

~~~typescript
const resilientState$ = api.listCourses().pipe(
  defaultIfEmpty([] as readonly Course[]),
  map(courses => ({
    kind: 'success' as const,
    data: courses
  })),
  startWith({ kind: 'loading' as const }),
  catchError(() => of({
    kind: 'error' as const,
    message: 'Không tải được danh sách.'
  }))
);
~~~

`Course` trong snippet là DTO đã định nghĩa trong ứng dụng, không phải global type của Angular. `defaultIfEmpty([])` chỉ đúng nếu “service complete không emit” được nghiệp vụ định nghĩa là “không có khóa”. Nếu contract bắt buộc phải trả response, thay bằng `throwIfEmpty` rồi emit error.

### toSignal không tự cung cấp complete flag

~~~typescript
import { toSignal } from '@angular/core/rxjs-interop';
import { EMPTY } from 'rxjs';

// Chạy bên trong Angular injection context:
const status = toSignal(EMPTY, {
  initialValue: 'loading'
});
// status() vẫn là 'loading'; Observable complete rỗng
// không mang theo một giá trị mới để Signal đổi.
~~~

**Không kết luận:** “Signal vẫn loading” đồng nghĩa HTTP chưa complete. Nó có thể đã complete **mà không phát next**. Khi cần phân biệt complete, dùng state union hoặc ánh xạ notification/lifecycle thành status rõ. Với `toSignal`, lỗi upstream không được xử lý có thể ném khi Signal được đọc; đặt error boundary thích hợp trước khi bridge.

## 26. Angular HttpClient: 204/null khác Observable EMPTY

Một response HTTP `204 No Content` không tự đồng nghĩa service trả `EMPTY`. HttpClient thường phát **một `next` chứa null body** (với `observe:'body'`) rồi complete; test phải kiểm tra cụ thể contract HTTP adapter đang dùng.

### Dùng HttpTestingController để xác nhận next và complete

~~~typescript
// empty-http.spec.ts
import { provideHttpClient, HttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

describe('HttpClient response vs RxJS EMPTY', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('HTTP 200 [] là một next chứa mảng rỗng', () => {
    const client = TestBed.inject(HttpClient);
    const testing = TestBed.inject(HttpTestingController);
    const values: unknown[] = [];
    const complete = jasmine.createSpy('complete');

    client.get<unknown>('/api/courses').subscribe({
      next: value => values.push(value),
      complete
    });

    testing.expectOne('/api/courses').flush([]);

    expect(values).toEqual([[]]);
    expect(complete).toHaveBeenCalledTimes(1);
    testing.verify();
  });

  it('HTTP 204 có body null vẫn tạo một next trong mock', () => {
    const client = TestBed.inject(HttpClient);
    const testing = TestBed.inject(HttpTestingController);
    const values: unknown[] = [];
    const complete = jasmine.createSpy('complete');

    client.get<unknown>('/api/courses').subscribe({
      next: value => values.push(value),
      complete
    });

    testing.expectOne('/api/courses').flush(null, {
      status: 204,
      statusText: 'No Content'
    });

    expect(values).toEqual([null]);
    expect(complete).toHaveBeenCalledTimes(1);
    testing.verify();
  });
});
~~~

Nếu adapter service viết `filter(body => body !== null)` sau HTTP 204, **adapter mới tạo một stream complete rỗng**. Không nên gọi response HTTP 204 là `NEVER`. Nếu API trả 204 khi GET danh sách, hợp đồng có thể yêu cầu chuyển null thành `[]` hoặc error; hãy định nghĩa rõ trước khi render.

### Test HTTP error không chạy callback complete

~~~typescript
it('HTTP 503 phát error, không complete', () => {
  const client = TestBed.inject(HttpClient);
  const testing = TestBed.inject(HttpTestingController);
  const error = jasmine.createSpy('error');
  const complete = jasmine.createSpy('complete');

  client.get('/api/courses').subscribe({
    error,
    complete
  });

  testing.expectOne('/api/courses').flush(
    'Unavailable',
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(error).toHaveBeenCalledTimes(1);
  expect(complete).not.toHaveBeenCalled();
  testing.verify();
});
~~~

Spec này là một phần của `describe` cùng cấu hình TestBed ở trên. Nó xác nhận callback `error`, không cần server thật.

### Test unsubscribe hủy HTTP phía client

~~~typescript
it('unsubscribe trước flush đánh dấu TestRequest.cancelled', () => {
  const client = TestBed.inject(HttpClient);
  const testing = TestBed.inject(HttpTestingController);
  const next = jasmine.createSpy('next');
  const complete = jasmine.createSpy('complete');

  const sub = client.get('/api/courses').subscribe({
    next,
    complete
  });

  const req = testing.expectOne('/api/courses');
  sub.unsubscribe();

  expect(req.cancelled).toBeTrue();
  expect(next).not.toHaveBeenCalled();
  expect(complete).not.toHaveBeenCalled();
  testing.verify({ ignoreCancelled: true });
});
~~~

`req.cancelled` chỉ chứng minh **HttpClient testing backend** quan sát cancellation. Không chứng minh backend production đã ngừng xử lý, rollback database hoặc không ghi side effect; với POST/PUT phải dùng idempotency/server confirmation nếu nghiệp vụ cần bảo đảm.

## 27. Test Angular takeUntilDestroyed với một nguồn không hoàn tất

Nguyên nhân leak phổ biến là một component subscribe vào nguồn dài hạn mà không dọn khi destroy. `takeUntilDestroyed` gắn subscription với `DestroyRef` của owner Angular.

### Component và nguồn giả

~~~typescript
// angular-lifecycle.spec.ts
import {
  Component, Injectable, inject
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  Subject, finalize
} from 'rxjs';

@Injectable()
class MessageSource {
  readonly messages = new Subject<string>();
}

@Component({
  standalone: true,
  template: ''
})
class StreamHostComponent {
  private readonly source = inject(MessageSource);
  readonly values: string[] = [];
  readonly lifecycle: string[] = [];

  constructor() {
    this.source.messages.pipe(
      finalize(() => this.lifecycle.push('teardown')),
      takeUntilDestroyed()
    ).subscribe(value => this.values.push(value));
  }
}

it('destroy component hủy nguồn chưa tự complete', () => {
  TestBed.configureTestingModule({
    imports: [StreamHostComponent],
    providers: [MessageSource]
  });

  const source = TestBed.inject(MessageSource);
  const fixture = TestBed.createComponent(StreamHostComponent);
  const component = fixture.componentInstance;
  fixture.detectChanges();

  source.messages.next('A');
  expect(component.values).toEqual(['A']);

  fixture.destroy();
  expect(component.lifecycle).toEqual(['teardown']);

  source.messages.next('B');
  expect(component.values).toEqual(['A']);
});
~~~

**Phạm vi:** `Subject` chưa complete, nhưng subscription component được dọn khi owner bị destroy. Service `MessageSource` trong TestBed vẫn có thể sống và phát B cho những subscribers khác; dọn consumer **không đồng nghĩa** dừng toàn bộ publisher.

### Vì sao không dùng `destroy$.complete()`?

Nếu tự quản lý `takeUntil(destroy$)` với `Subject`, cần emit trước khi complete:

~~~typescript
ngOnDestroy(): void {
  this.destroy$.next();
  this.destroy$.complete();
}
~~~

Ở đây `destroy$` là một `Subject<void>` đã được khai báo trong component. `takeUntilDestroyed` giúp tránh nhiều boilerplate và giảm nguy cơ quên `next()`.

## 28. AsyncPipe cũng cần test teardown

Một template dùng `AsyncPipe` có thể unsubscribe khi view bị hủy. Test bằng custom Observable để đo teardown:

~~~typescript
// async-pipe-lifecycle.spec.ts
import { AsyncPipe } from '@angular/common';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';

let subscriptions = 0;
let teardowns = 0;

const pending$ = new Observable<string>(() => {
  subscriptions++;
  return () => {
    teardowns++;
  };
});

@Component({
  standalone: true,
  imports: [AsyncPipe],
  template: '<p>{{ pending$ | async }}</p>'
})
class AsyncHostComponent {
  readonly pending$ = pending$;
}

it('AsyncPipe dọn subscription dù nguồn không complete', () => {
  subscriptions = 0;
  teardowns = 0;
  TestBed.configureTestingModule({
    imports: [AsyncHostComponent]
  });

  const fixture = TestBed.createComponent(AsyncHostComponent);
  fixture.detectChanges();
  expect(subscriptions).toBe(1);
  expect(teardowns).toBe(0);

  fixture.destroy();
  expect(teardowns).toBe(1);
});
~~~

Test này không chờ HTTP hoặc Promise; nó trực tiếp xác minh cleanup. Nếu component sử dụng `toSignal`, cần xem lifecycle của bridge và injection context. Đừng nhân đôi subscription bằng cách vừa dùng `AsyncPipe` vừa gọi `subscribe` thủ công cho cùng công việc không có nhu cầu rõ.

## 29. NgRx Effect: API trả EMPTY có thể khiến loading bị kẹt

Giả sử một Effect xử lý tìm kiếm khóa học. Khi người dùng bấm Tìm, Effect phát `Search Started` rồi lấy dữ liệu:

~~~typescript
// PHẢN VÍ DỤ:
const searchEffect$ = actions$.pipe(
  ofType(CoursePageActions.searchClicked),
  switchMap(action =>
    api.search(action.query).pipe(
      map(courses =>
        CourseApiActions.searchSucceeded({ courses })
      )
    )
  )
);
~~~

Nếu `api.search` trả `EMPTY`, `map` **không chạy** và không có `Search Succeeded` hay `Search Failed`. Reducer có thể giữ state ở `loading` vĩnh viễn dù API Observable đã complete. `EMPTY` ở đây có thể là **một lỗi hợp đồng**; hoặc một kết quả rỗng bình thường nhưng adapter chưa chuyển thành `[]`.

### Hợp đồng action/result rõ ràng

~~~typescript
// course-search.actions.ts
import {
  createActionGroup, props
} from '@ngrx/store';

export interface CourseSummary {
  readonly id: string;
  readonly title: string;
}

export const CoursePageActions = createActionGroup({
  source: 'Course Search Page',
  events: {
    'Search Clicked': props<{
      query: string;
      requestId: string;
    }>()
  }
});

export const CourseApiActions = createActionGroup({
  source: 'Course Search API',
  events: {
    'Search Started': props<{
      query: string;
      requestId: string;
    }>(),
    'Search Succeeded': props<{
      requestId: string;
      courses: readonly CourseSummary[];
    }>(),
    'Search Failed': props<{
      requestId: string;
      message: string;
    }>()
  }
});
~~~

`requestId` bảo vệ A → B → A nếu có nhiều producers hoặc một callback không thể abort; nó không thay đổi semantics của `EMPTY`. Khi bắt đầu input mới, reducer cập nhật active ID; result chỉ được commit nếu request ID còn hiện hành.

### Một Effect có fallback và timeout có chủ đích

~~~typescript
// course-search.effects.ts
import { Action } from '@ngrx/store';
import {
  Actions, createEffect, ofType
} from '@ngrx/effects';
import { inject } from '@angular/core';
import {
  Observable, catchError, concat,
  defaultIfEmpty, defer, map, of,
  switchMap, timeout
} from 'rxjs';
import {
  CourseSummary, CoursePageActions, CourseApiActions
} from './course-search.actions';

export interface CourseSearchApi {
  search(query: string): Observable<readonly CourseSummary[]>;
}

export function courseSearchFlow(
  actions$: Observable<Action>,
  api: CourseSearchApi,
  timeoutMs = 5000
): Observable<Action> {
  return actions$.pipe(
    ofType(CoursePageActions.searchClicked),
    switchMap(({ query, requestId }) =>
      concat(
        of(CourseApiActions.searchStarted({
          query, requestId
        })),
        defer(() => api.search(query)).pipe(
          // Bounded wait nếu source không emit/complete.
          timeout({ first: timeoutMs }),

          // Chính sách ví dụ: complete rỗng = [].
          defaultIfEmpty([] as readonly CourseSummary[]),

          map(courses =>
            CourseApiActions.searchSucceeded({
              requestId, courses
            })
          ),
          catchError(() => of(
            CourseApiActions.searchFailed({
              requestId,
              message: 'Không tải được danh sách khóa học.'
            })
          ))
        )
      )
    )
  );
}

// Ứng dụng thật cung cấp CourseSearchApi bằng DI token/service;
// đây là skeleton để minh họa việc đăng ký một functional Effect.
// export const searchCoursesEffect = createEffect(
//   (actions$ = inject(Actions), api = inject(CoursesApi)) =>
//     courseSearchFlow(actions$, api),
//   { functional: true }
// );
~~~

**Cần chọn policy trước khi dùng default:** ở ví dụ này, service hoàn tất mà không emit được định nghĩa là **không có khóa nào**. Nếu hợp đồng API yêu cầu ít nhất một emission để xác minh response, thay `defaultIfEmpty([])` bằng `throwIfEmpty(() => new Error('API không trả kết quả'))`, sau đó chuyển sang action Failed.

**Vì sao có `defer`?** Một implementation của `api.search(query)` có thể ném lỗi **ngay khi gọi hàm**, trước khi trả Observable. `defer` đưa lời gọi vào inner subscribe để `catchError` của inner xử lý. Nếu đã có HTTP cold Observable chuẩn, lợi ích chính vẫn là ranh giới subscribe rõ ràng.

**Vì sao `catchError` trong inner?** Timeout hoặc lỗi API chỉ phát `Search Failed` cho request ấy; outer `actions$` vẫn nghe click sau. Đặt `catchError` ở cuối toàn bộ Effects pipeline rồi trả một `of(Failed)` có thể làm Effect complete sau lỗi đầu tiên.

### Khi cần xử lý nguồn không bao giờ complete nhưng đã emit

`timeout({ first: timeoutMs })` chỉ buộc **giá trị đầu tiên** đến đúng hạn. Nếu service emit một giá trị rồi không complete, `switchMap` có thể giữ inner sống dù đã phát `Search Succeeded`; với GET theo một response, hợp đồng chuẩn là emit rồi complete. Nếu nguồn là WebSocket hoặc custom SDK lâu dài, chọn `take(1)` hoặc timeout `each`/completion policy đúng domain:

~~~typescript
api.search(query).pipe(
  take(1)
);
~~~

Đoạn này giả định đã import `take`; `take(1)` tự complete sau emission đầu, nhưng **vẫn không thoát khỏi nguồn NEVER**. Nếu không có emission, vẫn cần timeout/cancel.

## 30. Test Effect với nguồn EMPTY và HTTP-style error

~~~typescript
// course-search.effects.spec.ts
import {
  EMPTY, Observable, Subject,
  of, throwError
} from 'rxjs';
import { Action } from '@ngrx/store';
import {
  CourseApiActions, CoursePageActions
} from './course-search.actions';
import {
  courseSearchFlow, CourseSearchApi
} from './course-search.effects';

describe('courseSearchFlow with empty/error', () => {
  it('EMPTY tạo Succeeded([]) thay vì loading treo', () => {
    const actions$ = new Subject<Action>();
    const api: CourseSearchApi = {
      search: () => EMPTY
    };
    const emitted: Action[] = [];
    const sub = courseSearchFlow(actions$, api)
      .subscribe(action => emitted.push(action));

    actions$.next(CoursePageActions.searchClicked({
      query: 'angular',
      requestId: 'r1'
    }));

    expect(emitted.map(action => action.type)).toEqual([
      CourseApiActions.searchStarted.type,
      CourseApiActions.searchSucceeded.type
    ]);
    const success = emitted[1] as ReturnType<
      typeof CourseApiActions.searchSucceeded
    >;
    expect(success.requestId).toBe('r1');
    expect(success.courses).toEqual([]);

    sub.unsubscribe();
  });

  it('error của một request không giết Effect cho click tiếp theo', () => {
    const actions$ = new Subject<Action>();
    let calls = 0;
    const api: CourseSearchApi = {
      search: (): Observable<readonly {
        id: string; title: string
      }[]> => {
        calls++;
        return calls === 1
          ? throwError(() => new Error('503'))
          : of([{ id: 'c2', title: 'RxJS' }]);
      }
    };
    const emitted: Action[] = [];
    const sub = courseSearchFlow(actions$, api)
      .subscribe(action => emitted.push(action));

    actions$.next(CoursePageActions.searchClicked({
      query: 'a', requestId: 'r1'
    }));
    actions$.next(CoursePageActions.searchClicked({
      query: 'b', requestId: 'r2'
    }));

    expect(emitted.map(action => action.type)).toEqual([
      CourseApiActions.searchStarted.type,
      CourseApiActions.searchFailed.type,
      CourseApiActions.searchStarted.type,
      CourseApiActions.searchSucceeded.type
    ]);
    expect(calls).toBe(2);

    sub.unsubscribe();
  });
});
~~~

Vì fake API `EMPTY`/`throwError`/`of(...)` ở đây đồng bộ, action Started và result có thể phát gần như ngay trong cùng call stack. Test khác với HTTP thật: ở HttpTestingController, request pending cho tới khi `flush`/`error`. Cần cả hai mức test để bao phủ ngữ nghĩa stream và boundary HTTP.

## 31. Test NEVER trong Effect bằng TestScheduler timeout

Không viết test Effect dùng `NEVER` rồi `await` vô hạn. Dùng chính `TestScheduler` để đưa nguồn `NEVER` vào policy `timeout`:

~~~typescript
// course-search-never.spec.ts
import { NEVER } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';
import {
  CourseApiActions, CoursePageActions
} from './course-search.actions';
import { courseSearchFlow } from './course-search.effects';

it('NEVER trong API phát Failed sau timeout và outer complete', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ hot, expectObservable }) => {
    const click = CoursePageActions.searchClicked({
      query: 'angular',
      requestId: 'r1'
    });
    const actions$ = hot('a-----|', { a: click });
    const api = { search: () => NEVER };

    const result$ = courseSearchFlow(
      actions$, api, 3 // 3 virtual frames trong test.
    );

    expectObservable(result$).toBe('s--f--|', {
      s: CourseApiActions.searchStarted({
        query: 'angular', requestId: 'r1'
      }),
      f: CourseApiActions.searchFailed({
        requestId: 'r1',
        message: 'Không tải được danh sách khóa học.'
      })
    });
  });
});
~~~

Tại frame 0, click phát Started; inner `NEVER` không emit; ở frame 3 timeout chuyển thành Failed; outer actions complete frame 6, output complete frame 6. **Nếu thiếu timeout**, inner NEVER còn active sau khi actions complete và output không hoàn tất.

### Test khác cần thêm khi nhiều click

Với source `hot('a---b----|')` và API A `NEVER`, `switchMap` có thể hủy A khi B đến trước deadline; test `expectSubscriptions` để chứng minh việc hủy. Nếu muốn bảo đảm request cũ không ghi state sau A → B → A, reducer nên kiểm tra `requestId` ở điểm commit; `switchMap` chỉ quản lý những inner thuộc pipeline này.

## 32. Một biến thể quan trọng: toArray và count cần nguồn complete

`toArray` tích lũy các `next` rồi **chỉ emit khi upstream complete**. `count` cũng chỉ trả kết quả cuối sau completion. Điều đó tạo hai trường hợp thú vị:

~~~typescript
import {
  EMPTY, NEVER, count, toArray
} from 'rxjs';

const emptyAsArray$ = EMPTY.pipe(toArray());
const emptyAsCount$ = EMPTY.pipe(count());
const neverAsArray$ = NEVER.pipe(toArray());
~~~

| Source | Pipeline | Kết quả |
| --- | --- | --- |
| `EMPTY` | `toArray()` | Phát `[]` rồi complete |
| `EMPTY` | `count()` | Phát `0` rồi complete |
| `NEVER` | `toArray()` | Không phát gì, không complete |
| `NEVER` | `count()` | Không phát gì, không complete |

~~~typescript
it('toArray biến EMPTY thành một next chứa []', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('---|');
    expectObservable(source$.pipe(toArray()))
      .toBe('---(a|)', { a: [] });
  });
});
~~~

Nếu bạn lấy `lastValueFrom(source$.pipe(toArray()))` với nguồn `NEVER`, Promise vẫn treo. `toArray` không tự tạo ranh giới kết thúc; nó chỉ biến **quá trình tích lũy hữu hạn** thành một emission khi upstream complete.

### Một giá trị khác rỗng vẫn có thể chưa complete

~~~text
Source:            --a------------------->
Source + toArray:  ----------------------->
Source + scan:     --x-------------------->
~~~

`scan` có thể emit kết quả trung gian theo từng `next`, còn `toArray` chỉ emit khi complete. Nếu UI cần cập nhật tiến độ trên stream không có terminal event, dùng biến đổi streaming thay vì một operator aggregate đợi completion.

## 33. ForkJoin và combineLatest với cùng cặp EMPTY + NEVER

Hai toán tử đều không emit được giá trị tổng hợp, nhưng **thời điểm complete có thể khác**:

~~~typescript
// combination-lifecycle.spec.ts
import {
  combineLatest, forkJoin
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('forkJoin dừng khi biết một nhánh không có giá trị', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const never$ = cold('----------');
    const empty$ = cold('---|');

    const result$ = forkJoin([never$, empty$]);
    expectObservable(result$).toBe('---|');
    expectSubscriptions(never$.subscriptions).toBe('^--!');
  });
});

it('combineLatest vẫn chờ nguồn NEVER dù nhánh kia empty', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const never$ = cold('----------');
    const empty$ = cold('---|');

    const result$ = combineLatest([never$, empty$]);
    expectObservable(result$, '------!').toBe('');
    expectSubscriptions(never$.subscriptions).toBe('^-----!');
    expectSubscriptions(empty$.subscriptions).toBe('^--!');
  });
});
~~~

**Giải thích:** `forkJoin` có thể kết luận ngay khi một nhánh complete mà chưa emit; không có cách tạo bộ kết quả hợp lệ, nên output complete và dọn nhánh đang chờ. `combineLatest` có ngữ nghĩa stream mới nhất và vẫn có thể chờ các nguồn đang active; dù nguồn EMPTY ngăn mọi emission, một nguồn NEVER còn sống khiến output không tự complete.

Đây là ví dụ điển hình vì sao **không được suy lifecycle của operator khác chỉ từ việc cả hai cùng không phát `next`**.

## 34. forkJoin khi một nhánh error: kiểm tra nhánh còn lại bị hủy

~~~typescript
it('forkJoin error hủy nhánh chưa hoàn tất', () => {
  const failure = new Error('Teacher API failed');
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const slowCourse$ = cold('---------a|', {
      a: 'Course A'
    });
    const teacherError$ = cold('--#', undefined, failure);
    const joined$ = forkJoin([slowCourse$, teacherError$]);

    expectObservable(joined$).toBe('--#', undefined, failure);
    expectSubscriptions(slowCourse$.subscriptions)
      .toBe('^-!');
    expectSubscriptions(teacherError$.subscriptions)
      .toBe('^-!');
  });
});
~~~

**Kết luận kỹ thuật:** Nhánh còn sống bị unsubscribe ở client Observable. Điều đó **không** đồng nghĩa server đã ngừng xử lý một HTTP request nếu request đã tới nơi; với side effect backend phải kiểm tra riêng.

## 35. timeout sau startWith: timeout first có thể không bảo vệ trạng thái loading

Một lỗi khó thấy:

~~~typescript
// Ý định ban đầu: deadline 3 frames nếu API im lặng.
const pipeline$ = NEVER.pipe(
  startWith('loading'),
  timeout({ first: 3 })
);
~~~

`startWith('loading')` đã phát **emission đầu tiên ngay frame 0**, vì vậy deadline `first` đã được thỏa mãn. Upstream `NEVER` không phát tiếp và pipeline có thể giữ `loading` mãi.

### Test cho thấy cấu hình chưa đúng

~~~typescript
it('startWith khiến timeout first không bắt được NEVER sau loading', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ expectObservable }) => {
    const pipeline$ = NEVER.pipe(
      startWith('loading'),
      timeout({ first: 3 })
    );

    expectObservable(pipeline$, '-----!').toBe('l', {
      l: 'loading'
    });
  });
});
~~~

### Đúng: timeout ở tầng nguồn API trước khi chèn loading

~~~typescript
const safe$ = NEVER.pipe(
  timeout({
    first: 3,
    with: () => of('timeout')
  }),
  startWith('loading')
);
~~~

~~~typescript
it('timeout nằm trước startWith, nên phát timeout đúng frame', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({ expectObservable }) => {
    const pipeline$ = NEVER.pipe(
      timeout({
        first: 3,
        with: () => of('timeout')
      }),
      startWith('loading')
    );

    expectObservable(pipeline$).toBe('l--(t|)', {
      l: 'loading', t: 'timeout'
    });
  });
});
~~~

Nếu nguồn hợp lệ có thể phát nhiều lần rồi im lặng, có thể chọn `timeout({ each: 3 })` thay `first`. Nhưng phải cân nhắc chuyện im lặng trên WebSocket/event streams có thể là bình thường; không đặt timeout tùy ý rồi biến thành “server lỗi” khi chưa có hợp đồng heartbeat.

## 36. Kiểm thử các nhánh không bao giờ được subscribe

Một test không phát `next` có thể vì **đã subscribe vào NEVER**, hoặc vì **nhánh ấy chưa bao giờ được subscribe**:

~~~typescript
it('concatMap không subscribe B khi A đang NEVER', () => {
  const scheduler = new TestScheduler((a, e) =>
    expect(a).toEqual(e)
  );
  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const input$ = hot('a-b---|', { a: 'A', b: 'B' });
    const neverA$ = cold('----------');
    const b$ = cold('--b|', { b: 'B data' });

    const result$ = input$.pipe(
      concatMap(id => id === 'A' ? neverA$ : b$)
    );

    expectObservable(result$, '--------!').toBe('');
    expectSubscriptions(neverA$.subscriptions).toBe('^-------!');
    expectSubscriptions(b$.subscriptions).toBe([]);
  });
});
~~~

`expectSubscriptions(b$.subscriptions).toBe([])` là bằng chứng **B không được subscribe**, mạnh hơn chỉ assert output rỗng. Cùng một output rỗng có thể đến từ:

1. Nhánh B không được subscribe.
2. B được subscribe nhưng là `EMPTY`.
3. B được subscribe nhưng là `NEVER`.
4. B được subscribe rồi unsubscribe trước khi có `next`.
5. B phát `next` nhưng downstream `filter` loại hết.

Khi debug race/cancellation, phải phân biệt các nguyên nhân bằng **subscription assertions**.

## 37. TestScheduler không phải “sleep nhanh hơn”: các lỗi viết marble thường gặp

### 37.1. Lệch một frame khi cùng lúc next và complete

~~~text
Sai nếu next/complete cùng frame: --a|
Đúng:                          --(a|)
~~~

Ở `'--a|'`, `next` tại frame 2 và `complete` tại frame 3. Ở `'--(a|)'`, cả hai cùng frame 2. Những operator như `defaultIfEmpty`/`catchError(() => of(...))` thường tạo next và complete **cùng frame nguồn vừa kết thúc**.

### 37.2. Dùng cold khi sự kiện là hot

HTTP giả lập có thể dùng `cold` vì việc subscribe mới bắt đầu tiến trình request. Route event, click, hot shared Subject lại có thời gian phát tương đối độc lập với subscriber. Nếu dùng cold cho một nguồn vốn hot, test có thể cho kết quả đẹp nhưng không tái hiện race production.

### 37.3. Chỉ so output, quên subscription window

~~~typescript
// Output này chỉ biết không có next.
expectObservable(source$, '-----!').toBe('');

// Dòng dưới xác minh source đã được subscribe và dọn:
expectSubscriptions(source$.subscriptions).toBe('^----!');
~~~

Nếu chỉ ghi output rỗng, không biết nguồn được subscribe chưa hay bị chặn trước khi có value.

### 37.4. Cố chứng minh vô hạn bằng cách chờ vô hạn

~~~typescript
// PHẢN VÍ DỤ:
// await firstValueFrom(NEVER);
// await lastValueFrom(interval(1000));
~~~

Hai câu trên có thể khiến test runner treo hoặc timeout không ổn định. Thay bằng virtual time + cutoff hoặc `timeout` trong Observable pipeline.

### 37.5. Trộn timer thật với virtual scheduler

Nếu code dùng `Date.now()`, Promise/microtask do API ngoài RxJS quản lý hoặc callback SDK ngoài scheduler, `TestScheduler.run` không tự biến mọi tài nguyên đó thành virtual time. Cần inject clock/scheduler hoặc dùng test runner clock phù hợp; đừng giải thích failed marble bằng cách tăng `setTimeout` vài giây.

### 37.6. Assert side effects trước khi scheduler flush

Trong `scheduler.run(callback)`, các hành động đặt bằng `expectObservable` được flush sau khi callback kết thúc. Nếu muốn assert một `finalize` spy, kiểm tra **sau `run`**, hoặc gọi `flush()` đúng thời điểm khi test cấu hình yêu cầu. Không dùng một `console.log` trong callback trước flush để kết luận operator không chạy.

### 37.7. Bỏ qua error value

Với marble `#`, truyền error expected tương ứng nếu bạn cần xác nhận mã/lý do lỗi:

~~~typescript
const failure = new Error('server failed');
expectObservable(source$).toBe('---#', undefined, failure);
~~~

Nếu business chỉ cần phát `{kind:'error',code:'UPSTREAM'}`, test giá trị domain đó sau `catchError`; không đòi so raw `HttpErrorResponse` nếu production code đã cố ý chuẩn hóa lỗi.

## 38. fakeAsync/tick: kiểm soát timer trong Angular integration

Với một component/service Angular dùng timer, `fakeAsync` có thể giúp test không chờ thời gian thật. Ví dụ đơn giản:

~~~typescript
// angular-timer.spec.ts
import {
  fakeAsync, tick
} from '@angular/core/testing';
import { timer } from 'rxjs';

it('timer(100) chỉ emit khi tick đủ 100 ms', fakeAsync(() => {
  const values: number[] = [];
  timer(100).subscribe(value => values.push(value));

  tick(99);
  expect(values).toEqual([]);

  tick(1);
  expect(values).toEqual([0]);
}));
~~~

**Cách chọn công cụ:** nếu muốn kiểm tra một pipeline RxJS thuần với thứ tự operator và subscription, ưu tiên `TestScheduler`; nếu muốn kiểm tra FormControl, Angular TestBed, change detection và timer cùng một component, `fakeAsync/tick` thường thuận tiện hơn. Với HTTP, dùng thêm `HttpTestingController` để chủ động `flush`; `tick(5000)` không tự sinh response HTTP.

### Periodic source phải được dọn

~~~typescript
import { interval } from 'rxjs';

it('interval hữu hạn nhờ unsubscribe', fakeAsync(() => {
  const received: number[] = [];
  const sub = interval(10).subscribe(value => {
    received.push(value);
  });

  tick(25);
  expect(received).toEqual([0, 1]);

  sub.unsubscribe();
}));
~~~

Nếu quên `unsubscribe`, test runner có thể báo còn periodic tasks/timers pending. Không gọi `discardPeriodicTasks()` để che một leak thật; trước hết phải chứng minh owner/component teardown đúng.

## 39. Quy trình chẩn đoán một UI “loading mãi”

Khi Angular hiện loading không dừng, kiểm tra **theo thứ tự từ nguồn tới view**:

~~~mermaid
flowchart TD
    INPUT["Input UI / action"]
    SUB{"Observable được subscribe?"}
    NEXT{"Có next?"}
    TERMINAL{"Có error/complete?"}
    POLICY["EMPTY / error / timeout policy"]
    COMMIT{"State được cập nhật?"}
    VIEW["Selector / Signal / AsyncPipe"]
    CLEANUP{"Destroy có teardown?"}
    INPUT --> SUB
    SUB -->|Có| NEXT
    NEXT -->|Có hoặc không| TERMINAL
    TERMINAL --> POLICY
    POLICY --> COMMIT
    COMMIT --> VIEW
    VIEW --> CLEANUP
~~~

### Bảng triệu chứng

| Dấu hiệu | Giả thuyết đầu tiên | Kiểm tra |
| --- | --- | --- |
| Có subscribe, complete ngay, không next | `EMPTY` hoặc filter bỏ hết | Test next count và `|` |
| Có subscribe, error ngay | `throwError`, HTTP/decoder lỗi | Test `#` và error handler |
| Có subscribe, không next/terminal | `NEVER`, request pending, WebSocket im lặng | Test virtual cutoff, timeout, source contract |
| Có next([]) rồi complete | Danh sách rỗng **hợp lệ** | Assert `[[]]` thay vì no-next |
| `forkJoin` không emit | Một nguồn EMPTY hoặc không complete | Assert từng input và subscriptions |
| `combineLatest` không emit | Có nguồn chưa từng phát giá trị | Test initial emissions; cân nhắc `startWith` |
| `concatMap` dừng xử lý B | Inner A chưa complete | Assert B chưa được subscribe |
| `exhaustMap` bỏ click B | Inner trước còn active | Test subscription và deadline của inner |
| `switchMap` không nhận A cũ | Request A đã unsubscribe | Assert `expectSubscriptions`/`req.cancelled` |
| `catchError` khiến click sau không chạy | Catch ở outer stream | Đưa catch vào inner và test retry |
| Component destroy nhưng subscription còn | Thiếu `takeUntilDestroyed` hoặc đặt `takeUntil` sai vị trí | Test fixture.destroy và finalize |
| `firstValueFrom` không resolve | Nguồn chưa phát, chưa error/complete | Timeout trước bridge |
| `lastValueFrom` không resolve | Nguồn đã emit nhưng không complete | `take`/completion policy |
| `startWith('loading')` rồi không timeout | `timeout({first})` đặt sau `startWith` | Timeout API trước loading marker |
| HttpClient trả null và UI kẹt | 204/null bị filter thành EMPTY | Test HTTP body và adapter mapping |

### Mốc đầu tiên khác dự kiến

Muốn chẩn đoán đúng, lập timeline:

~~~text
1. UI phát input / action.
2. Observable HTTP hoặc SDK adapter được subscribe.
3. Có next? Giá trị có hợp lệ không?
4. Có error hoặc complete? Ở frame/thời điểm nào?
5. Operator nào bỏ/giữ/hủy value?
6. State transition có được commit không?
7. View đọc state đúng không?
8. Khi owner destroy, subscription đã đóng chưa?
~~~

**Không chỉ nhìn state cuối:** Một UI ở `loading` có thể do source `NEVER`, source `EMPTY` complete mà không có result action, error handler thiếu hoặc reducer bỏ một result stale. Mỗi nguyên nhân cần một test ở ranh giới khác nhau.

## 40. Ma trận test tối thiểu cho một luồng RxJS quan trọng

| Đầu vào giả lập | Kỳ vọng về output | Kỳ vọng về lifecycle |
| --- | --- | --- |
| Một next hợp lệ rồi complete | Success đúng dữ liệu | Source complete, cleanup |
| Một next chứa `[]` rồi complete | Success với 0 kết quả | Complete bình thường |
| Complete ngay, không next | Empty policy: fallback hoặc error | Không còn subscription |
| Complete trễ, không next | Empty policy tại đúng frame | Đóng đúng frame |
| Error ngay | Failure action/state | Không gọi complete |
| Error trễ | Failure đúng correlation | Dọn subscription |
| `NEVER` | Timeout/cancellation có giới hạn | Dọn khi timeout/destroy |
| Next rồi không complete | Streaming policy, không lấy `lastValueFrom` mù quáng | Dọn theo owner |
| A → B khi A pending | B mới nhất hoặc concurrency policy | A unsubscribe nếu `switchMap` |
| Notifier emit trong lúc inner pending | Dừng inner đúng thời điểm | Assert `!` |
| Notifier complete rỗng | Không coi là cancellation | Source tiếp tục |
| Hai observers cùng chia sẻ | Một upstream nếu thực sự share instance | RefCount / last unsubscribe |
| Component destroy | View không nhận event mới | `finalize`/teardown đúng owner |
| HTTP 204/null | Theo HTTP adapter contract | Không nhầm với `EMPTY` |
| API source complete rỗng trong Effect | Success([]) hoặc Failed rõ | Không kẹt loading |

**Không bắt buộc một test gom tất cả tình huống**. Tách thành những `it` nhỏ, mỗi test có một giả thuyết và assertion rõ; giữ dữ liệu, lỗi và thời gian ảo deterministic.

## 41. Bài tập tổng hợp: ba nguồn, hai cơ chế hủy và một UI

### Dữ kiện

Một trang Angular tải dữ liệu khóa học với ba nguồn giả lập:

~~~typescript
// Dữ liệu đề, được đặt trong TestScheduler.run:
const courses$ = cold('--c|', {
  c: [{ id: 'c1', title: 'Angular Signals' }]
});
const instructors$ = cold('---|'); // Complete rỗng tại frame 3.
const progress$ = cold('----------'); // Không next/complete.
~~~

Hệ thống có hai yêu cầu:

1. **Danh sách kết hợp** từ Course + Instructor. Nếu không có Instructor, chính sách nghiệp vụ cho phép trả danh sách Course với tên giảng viên `'(Chưa có)'`.
2. **Progress stream** có thể không phát dữ liệu; trang phải ngừng loading khi component destroy hoặc khi deadline 5 virtual frames tới (theo chính sách test).

Ngoài ra, API có ba biến thể độc lập:

~~~text
Case A: cold('---|')   → complete rỗng
Case B: cold('--#')   → phát error frame 2
Case C: cold('-------') → chưa next/error/complete
~~~

### Phần A — Phân biệt contract

Với từng Case A/B/C:

- Bao nhiêu `next` đã phát?
- Có `error` hoặc `complete` không?
- Nếu observer chỉ chờ `next`, có cập nhật state không?
- Test bằng `expectObservable` phải có ký hiệu gì?
- Case nào cần **cutoff unsubscribe** để test hữu hạn?

### Phần B — forkJoin

Dùng:

~~~typescript
forkJoin([courses$, instructors$])
~~~

1. Có emit một bộ kết quả không?
2. Complete tại frame nào?
3. Nếu thay `instructors$` bằng `progress$`, có emit/complete không?
4. Nếu thêm `defaultIfEmpty([])` cho Instructor theo đúng contract, `forkJoin` có gì khác?
5. Giải thích vì sao `defaultIfEmpty` không giải quyết `progress$`.

### Phần C — combineLatest

Dùng:

~~~typescript
combineLatest([courses$, instructors$])
~~~

- Khi Instructor complete rỗng, output có đủ giá trị để emit không?
- Nếu thay Instructor bằng NEVER-like `progress$`, output complete hay vẫn chờ?
- Với `startWith([])` trên Instructor, có tạo một emission hợp lệ không? Khi nào dùng `[]` là giả định domain quá sớm?

### Phần D — timeout và cancellation

- Dùng `timeout({first:5,with:()=>of('timeout')})` cho `progress$`; expected marble là gì?
- Chứng minh `takeUntil(cold('---|'))` **không** dừng `progress$` ở frame 3.
- Chứng minh `takeUntil(cold('---x|'))` dừng `progress$` tại frame 3.
- Khi dùng `startWith('loading')` trước `timeout({first:5})`, có chắc nhận timeout không?
- Nếu dùng `firstValueFrom(progress$)` không có timeout, hậu quả cho test runner là gì?

### Phần E — Angular/NgRx

- Viết một reducer status `idle/loading/success/error`; chỉ công bố success khi có kết quả đúng hợp đồng.
- Viết một Effect phát Started rồi xử lý `EMPTY` thành `Succeeded([])` nếu domain cho phép.
- Với `throwError`, Effect phải phát Failed mà vẫn nhận click sau.
- Với nguồn `NEVER`, đặt timeout trong inner để không khóa pipeline.
- Test `fixture.destroy()` khiến component không nhận event từ nguồn dài hạn sau đó.
- Test HTTP 204 trả null body khác với một Observable hoàn tất mà không emit.

### Phần F — Kiểm thử có ý nghĩa

Không chỉ trả lời “test pass”. Đối với từng test, ghi rõ bằng chứng:

~~~text
Output events:
  next values / error value / completion frame

Subscription:
  subscribed at frame ...
  unsubscribed or terminal at frame ...

State:
  idle → loading → success/error hoặc canceled

Limitation:
  test client Observable không chứng minh backend rollback
~~~

## 42. Đáp án tự đối chiếu

### Các nguồn cơ bản

| Case | Output marble | Ý nghĩa |
| --- | --- | --- |
| A: `cold('---|')` | `---|` | Complete frame 3, 0 next |
| B: `cold('--#')` | `--#` | Error frame 2, không complete |
| C: `cold('-------')` | Không có event | Chưa next/error/complete; phải hủy test ở cutoff |

### forkJoin/các nguồn phụ

- `forkJoin([courses$, instructors$])`: Instructor complete không emit ở frame 3 → output **complete rỗng tại frame 3**, không có bộ kết quả.
- `forkJoin([courses$, progress$])`: Course có giá trị và complete, nhưng progress không complete → output **không emit và không complete** nếu không hủy/timeout.
- `instructors$.pipe(defaultIfEmpty([]))` phát `[]` cùng frame 3 rồi complete. Course complete frame 3, vì vậy `forkJoin` có đủ hai values và phát `(r|)` ở frame 3: marble `---(r|)`; `r` là bộ gồm Course array và Instructor array rỗng.
- `progress$.pipe(defaultIfEmpty([]))` vẫn **không phát** vì progress không complete.

### combineLatest và giá trị khởi tạo

- Course đã emit ở frame 2, Instructor complete rỗng ở frame 3, các sources đều complete tại frame 3 → `combineLatest` **complete rỗng**, không emit.
- Nếu Instructor là `progress$` không emit/complete, `combineLatest` vẫn chờ và không tự complete.
- `instructors$.pipe(startWith([]))` phát một giá trị khởi tạo `[]` ngay khi subscribe, nên `combineLatest` có thể phát khi Course emit frame 2. Điều này chỉ đúng về mặt domain nếu “chưa có Instructor” được phép biểu diễn bằng danh sách rỗng mặc định.

### timeout/hủy

~~~text
progress$.pipe(timeout({first:5,with:()=>of('timeout')}))
  → -----(t|)   // t tại frame 5 và complete cùng frame.

progress$.pipe(takeUntil(cold('---|')))
  → vẫn im lặng; notifier chỉ complete.

progress$.pipe(takeUntil(cold('---x|')))
  → ---|        // notifier next frame 3, output complete.

progress$.pipe(startWith('loading'), timeout({first:5}))
  → emit loading rồi có thể tiếp tục im lặng:
    first timeout đã được thỏa mãn bởi loading.
~~~

### Bốn kết luận quan trọng

1. **Complete rỗng** là terminal success của stream, nhưng có thể là lỗi **theo hợp đồng domain** nếu bắt buộc phải có dữ liệu.
2. **Error** khác complete: `catchError` và status/error action phải được kiểm thử.
3. **Không có terminal** buộc consumer thiết kế deadline, cancellation hoặc vòng đời dài hạn; test không nên await vô hạn.
4. **Một output rỗng không cho biết nhánh đã subscribe chưa**. Khi tìm nguyên nhân, dùng `expectSubscriptions` và kiểm tra điểm owner destroy.

## 43. Checklist trước khi kết luận một RxJS test đã đủ

1. Nguồn giả lập là `EMPTY`, `of([])`, `of(undefined)`, `throwError` hay `NEVER`? Có phân biệt không?
2. Test có assert **next, error, complete** ở frame đúng không?
3. Với nguồn không hoàn tất, test có unsubscribe cutoff hay timeout để không treo không?
4. Dùng cold cho công việc bắt đầu theo subscribe, hot cho sự kiện có nguồn độc lập khi cần chưa?
5. `(a|)` có được dùng khi next và complete cùng frame không?
6. Test đã kiểm tra subscription bằng `expectSubscriptions` chưa, đặc biệt khi hủy/request còn pending?
7. `defaultIfEmpty` chỉ được dùng khi hợp đồng cho phép fallback cho complete rỗng?
8. Error HTTP có được xử lý bằng `catchError` trong inner để outer stream sống không?
9. `timeout` đã được đặt **trước `startWith('loading')`** nếu mục tiêu là chặn API im lặng?
10. `firstValueFrom`/`lastValueFrom` có ranh giới termination rõ hay sẽ giữ Promise treo?
11. `forkJoin` có đang chờ một source không complete hoặc complete rỗng không?
12. `combineLatest` có thiếu initial emission từ một source không?
13. `takeUntil` có được trigger bằng notifier `next` (không phải chỉ complete)?
14. `takeUntil`/`takeUntilDestroyed` được đặt sau higher-order operators khi cần dọn active inner?
15. Angular `AsyncPipe`/component destroy có được test teardown không?
16. HTTP 204/null body có được phân biệt với Observable `EMPTY` do adapter tạo không?
17. NgRx Effect có Result action cho nhánh empty/error/never, tránh state loading vô hạn?
18. NgRx reducer có kiểm tra request ID để không nhận stale result từ writer độc lập?
19. Test không dựa vào network thật, sleep tuỳ hứng hoặc test order?
20. Có chỉ rõ giới hạn: RxJS teardown **không** chứng minh server đã rollback?

## 44. Tài liệu đối chiếu

- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler): virtual scheduler, marble helpers và subscription assertions.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): test cold/hot Observables và `run` mode.
- [RxJS — EMPTY](https://rxjs.dev/api/index/const/EMPTY), [NEVER](https://rxjs.dev/api/index/const/NEVER), [throwError](https://rxjs.dev/api/index/function/throwError): ba hợp đồng nguồn.
- [RxJS — defaultIfEmpty](https://rxjs.dev/api/operators/defaultIfEmpty), [throwIfEmpty](https://rxjs.dev/api/operators/throwIfEmpty), [isEmpty](https://rxjs.dev/api/operators/isEmpty): completion rỗng.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError), [retry](https://rxjs.dev/api/operators/retry), [timeout](https://rxjs.dev/api/operators/timeout): error và deadline.
- [RxJS — forkJoin](https://rxjs.dev/api/index/function/forkJoin), [combineLatest](https://rxjs.dev/api/index/function/combineLatest), [withLatestFrom](https://rxjs.dev/api/operators/withLatestFrom): kết hợp nguồn.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap), [concatMap](https://rxjs.dev/api/operators/concatMap), [exhaustMap](https://rxjs.dev/api/operators/exhaustMap), [mergeMap](https://rxjs.dev/api/operators/mergeMap): concurrency và lifecycle.
- [RxJS — firstValueFrom](https://rxjs.dev/api/index/function/firstValueFrom), [lastValueFrom](https://rxjs.dev/api/index/function/lastValueFrom): Observable/Promise bridge.
- [Angular — HttpClient testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `flush` và `cancelled`.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed` và `toSignal`.
- [Angular — AsyncPipe](https://angular.dev/api/common/AsyncPipe): subscription theo lifecycle view.
- [Angular — Testing utilities](https://angular.dev/guide/testing): `TestBed`, `fakeAsync` và `tick`.
- [NgRx — Effects](https://ngrx.io/guide/effects): outer action stream, inner HTTP handling và error recovery.

## Tổng kết

**Kiểm thử nguồn rỗng, lỗi và không bao giờ hoàn tất** là kiểm thử **hợp đồng emission và lifecycle**, không chỉ kiểm tra một giá trị. `EMPTY` complete mà không emit, `throwError` kết thúc bằng error, còn `NEVER` không tự phát hay kết thúc; `of([])` và `of(undefined)` lại **có một `next` thật**. Dùng `TestScheduler.run` với marble `|`, `#` và subscription `^...!` để chứng minh từng hành vi theo virtual time; kết hợp `defaultIfEmpty`/`throwIfEmpty`, `catchError` và `timeout` **đúng theo chính sách nghiệp vụ**. Khi ghép nhiều nguồn, đặc biệt với `forkJoin`, `combineLatest` và higher-order operators, luôn kiểm tra sự hiện diện của `next` và completion của **từng inner**. Trong Angular/NgRx, test thêm HTTP status/body, Result actions, state transitions và teardown khi component destroy. **Một luồng không trả dữ liệu không tự đồng nghĩa lỗi, cũng không tự đồng nghĩa đang tải**: phải có bằng chứng về `next/error/complete/unsubscribe`, deadline và điểm cập nhật state để chẩn đoán chính xác.
