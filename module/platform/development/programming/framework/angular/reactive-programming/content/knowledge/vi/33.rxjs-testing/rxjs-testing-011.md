# Kiểm thử teardown và dọn dẹp tài nguyên

## 1. Vì sao một Observable “vẫn phát đúng dữ liệu” có thể là lỗi?

Một màn hình Angular nhận sự kiện tìm kiếm qua RxJS. Người dùng chuyển sang route khác, component bị hủy nhưng subscription cũ vẫn lắng nghe `window.resize`, `interval` hoặc WebSocket. Những sự kiện ấy tiếp tục kích hoạt logic, dù DOM của màn hình không còn tồn tại. Một kiểm thử chỉ assert **giá trị đã phát trước khi hủy** hoàn toàn có thể xanh, trong khi listener, timer và request vẫn sống.

Một lỗi khác tinh vi hơn: `switchMap` trả đúng kết quả truy vấn mới, nhưng bên trong nguồn cũ lại có lệnh `fetch(...)` hoặc `setInterval(...)` chạy ngoài teardown. Màn hình không còn nhận result cũ nhưng tài nguyên vẫn chiếm CPU, băng thông, kết nối và bộ nhớ.

Bài thuộc chương **Kiểm thử RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm là **kiểm thử teardown và dọn dẹp tài nguyên**: chứng minh không chỉ rằng Observable phát dữ liệu đúng, mà còn rằng **mọi tài nguyên do nó sở hữu được giải phóng tại đúng thời điểm**.

**Sau bài này, bạn có thể:**

1. Giải thích `complete`, `error`, `unsubscribe`, `finalize`, hàm teardown và vòng đời `Subscription`.
2. Viết Observable tùy chỉnh trả về cleanup function; tránh listener, interval và socket bị bỏ quên.
3. Dùng `TestScheduler.run` kiểm tra thời điểm unsubscribe bằng **subscription marbles** (`^` và `!`) mà không phụ thuộc thời gian thật.
4. Kiểm tra cleanup chính xác **một lần** khi complete, error, hủy thủ công và hủy do toán tử.
5. Phân biệt `tap({complete})` với `finalize`; kiểm tra cleanup khi nguồn kết thúc bất thường.
6. Kiểm chứng `switchMap` hủy inner cũ, `takeUntil` phản ứng khi notifier **phát giá trị**, và `shareReplay` có/không có `refCount`.
7. Kiểm thử `takeUntilDestroyed`, `AsyncPipe`, `toSignal` và vòng đời Angular DI/component.
8. Dùng `HttpTestingController` chứng minh HTTP bị unsubscribe khi đổi ý hoặc destroy view.
9. Phân biệt **hủy consumer**, **hủy transport** và **server rollback**; không hứa điều RxJS không bảo đảm.
10. Xây ma trận test và checklist để phát hiện leak bằng assertion có thể tái hiện.

## 2. Từ vựng chính xác về vòng đời Observable

| Từ khóa | Ý nghĩa | Ai chủ động? | Có tự động hủy tài nguyên nguồn? |
| --- | --- | --- | --- |
| `subscribe()` | Bắt đầu nhận notification; với Observable lạnh thường khởi động nguồn. | Consumer/AsyncPipe/operator. | Chưa; tạo quyền sở hữu cần cleanup. |
| `next(value)` | Phát một giá trị đến subscriber. | Producer. | Không. |
| `complete()` | Nguồn thông báo đã hoàn tất bình thường. | Producer. | **Có:** subscription đóng và chạy teardown. |
| `error(err)` | Nguồn thông báo lỗi kết thúc stream. | Producer. | **Có:** subscription đóng và chạy teardown. |
| `unsubscribe()` | Consumer chủ động đóng subscription. | Consumer hoặc toán tử. | **Có:** teardown chạy, nhưng không gửi `complete` đến observer. |
| Teardown function | Hàm giải phóng timer/listener/transport/handle. | Do producer đăng ký khi subscribe. | Chạy khi subscription đóng vì bất kỳ lý do phù hợp nào. |
| `finalize(callback)` | Callback lúc subscription ở vị trí toán tử ấy kết thúc. | Pipeline RxJS. | Phù hợp cho dọn tài nguyên/log kết thúc **trên mỗi subscription**. |
| `Subscription.add(...)` | Gắn teardown hoặc subscription con vào subscription cha. | Chủ sở hữu nguồn. | Khi cha đóng, những teardown được gắn được xử lý. |

### Ba kiểu kết thúc không được gộp thành một

```mermaid
flowchart TD
    A["Observable được subscribe"] --> B{"Điều gì xảy ra?"}
    B -->|"Producer complete()"| C["Observer nhận complete"]
    B -->|"Producer error(err)"| D["Observer nhận error"]
    B -->|"Consumer unsubscribe()"| E["Observer không nhận complete giả"]
    C --> F["Subscription đóng"]
    D --> F
    E --> F
    F --> G["Teardown và finalize"]
```

**Điểm phải nhớ:** `unsubscribe()` **không** tương đương gọi `complete()` cho observer. Vì vậy test chỉ đặt spy vào callback `complete` sẽ **không bắt được** các lần user rời màn hình, `switchMap` đổi inner hoặc `takeUntilDestroyed` hủy subscription.

### Tài nguyên thuộc ai?

Một Observable do bạn tạo là **chủ sở hữu tài nguyên mà factory của nó mở**: listener do nó `addEventListener`, `setInterval` do nó tạo, socket do nó tự kết nối, hoặc `AbortController` do nó khởi tạo. Teardown phải đóng những tài nguyên ấy.

Ngược lại, nếu Observable chỉ nghe một **socket chia sẻ được sở hữu bởi service root**, teardown của một consumer thường chỉ cần **gỡ listener của consumer**, không tự động `socket.close()` làm ngắt tất cả consumer khác. Test cleanup cần biết **hợp đồng sở hữu**, không chỉ kiểm tra “một hàm close đã được gọi”.

## 3. Điều gì xảy ra khi teardown không được khai báo?

```ts
import { Observable } from 'rxjs';

// SAI: mỗi subscribe mở một interval nhưng không bao giờ dọn nó.
export function leakyTicks(): Observable<number> {
  return new Observable<number>(subscriber => {
    let i = 0;
    setInterval(() => subscriber.next(++i), 1000);
    // Không return cleanup.
  });
}
```

Nếu component gọi `subscription.unsubscribe()`, subscriber đã đóng, nên `next` có thể không tới consumer nữa. Nhưng **interval của trình duyệt vẫn tiếp tục chạy**; closure và các tài nguyên nó giữ cũng có thể tồn tại lâu hơn cần thiết.

Sửa bằng việc trả về teardown:

```ts
import { Observable } from 'rxjs';

export function ticks(): Observable<number> {
  return new Observable<number>(subscriber => {
    let i = 0;
    const intervalId = setInterval(() => {
      subscriber.next(++i);
    }, 1000);

    // RxJS chạy hàm này khi complete/error/unsubscribe.
    return () => clearInterval(intervalId);
  });
}
```

Đoạn này minh họa hợp đồng tài nguyên. **Không nên test bằng cách thật sự chờ 1–2 giây**; dùng scheduler ảo ở phần 8–9 hoặc inject một clock giả ở phần 12–13.

### Vẫn cần unsubscribe nếu nguồn không complete

`interval` và DOM events thường là stream dài hạn. Nếu consumer không có chủ sở hữu hủy, chúng sẽ tiếp tục. Angular có `AsyncPipe`, `takeUntilDestroyed`, `toSignal` và injection lifecycle để hỗ trợ cleanup. Với một request HTTP hữu hạn, stream thường complete sau một response; nhưng nếu người dùng rời view **trước khi response về**, hủy sớm vẫn là điều cần kiểm thử.

## 4. Hợp đồng kiểm thử: không chỉ giá trị mà cả cleanup

Với mỗi Observable giữ tài nguyên, xác định trước những điều sau:

| Câu hỏi | Assertion nên có |
| --- | --- |
| Subscribe có mở đúng tài nguyên không? | `subscribeCount===1`, `addEventListener`/request được gọi đúng một lần. |
| Khi subscription còn sống, nguồn có phát đúng không? | Giá trị emissions tại frame dự kiến. |
| Unsubscribe thủ công có dọn không? | `removeEventListener`/`clearInterval`/`abort` đúng một lần. |
| Complete tự nhiên có dọn không? | Callback complete và teardown chạy; không cần gọi unsubscribe lần nữa để dọn. |
| Error có dọn không? | Observer error + teardown; không chờ complete. |
| `switchMap` đổi inner có dọn inner cũ không? | Subscription marbles của inner cũ kết thúc tại frame của trigger mới. |
| Destroy Angular view có dọn không? | `fixture.destroy()` làm teardown chạy; emissions sau destroy không cập nhật view. |
| Hai consumer dùng chung nguồn có dọn đúng không? | Consumer đầu rời không ngắt nguồn nếu consumer thứ hai còn dùng; nguồn ngắt khi consumer cuối rời. |
| Không có request/timer tự phát sau hủy? | Không còn subscription/request pending; không xuất hiện side effect mới. |
| Một callback cleanup có chạy quá một lần? | `cleanupCount===1` sau lặp `unsubscribe()` và/hoặc complete. |

Chỉ kiểm tra `expect(values).toEqual([1,2,3])` thường chưa đủ: trong cả hai implementation **đúng và leak**, ba giá trị đầu có thể giống nhau.

## 5. Hướng dẫn tổ chức code và test của bài

Các ví dụ dùng **TypeScript**, RxJS hiện đại và Angular standalone. Khi nói tới:

- `TestScheduler`: dùng `rxjs/testing` với callback `run(({hot,cold,expectObservable,expectSubscriptions}) => ...)`.
- Unit test thuần: dùng `describe`/`it`/`expect` và spy theo cú pháp Jasmine (phổ biến trong Angular); với Jest/Vitest, thay bằng spy tương đương.
- Angular: `TestBed`, `ComponentFixture`, `provideHttpClient()`, `provideHttpClientTesting()` và `fixture.destroy()`.
- NgRx: các mô tả giải thích vòng đời Effects/Store nhưng **không yêu cầu tạo feature state** chỉ để kiểm thử teardown của một stream.

Các code block ghi chú tên tệp để người học có thể đưa vào project thực hành. **Worker chỉ viết một tệp Markdown của bài học này**, không tạo các tệp `*.ts` được minh họa. Nếu một block kế thừa import/biến từ block trước, nó sẽ được ghi rõ.

**Nguyên tắc đo:** mọi assertion về thứ tự nên dùng **virtual time, fake callback hoặc `HttpTestingController`**. Tránh `await new Promise(resolve => setTimeout(resolve, 500))` vì test có thể chậm và không ổn định trên CI.

## 6. Observable tùy chỉnh có teardown quan sát được

Để test dễ dàng, hãy inject một tài nguyên có hàm `start` trả về hàm `stop`. Production có thể map `start` tới listener, timer, socket hoặc sensor:

```ts
// resource-stream.ts
import { Observable } from 'rxjs';

export type StartResource<T> = (
  emit: (value: T) => void,
) => () => void;

export function observeResource<T>(
  start: StartResource<T>,
): Observable<T> {
  return new Observable<T>(subscriber => {
    const release = start(value => {
      if (!subscriber.closed) subscriber.next(value);
    });

    // Tài nguyên được release khi subscription đóng.
    return () => release();
  });
}
```

Hàm tạo Observable này **không** tự giữ danh sách subscription. Mỗi lần `subscribe`, nó gọi `start` để mở tài nguyên riêng; khi đóng, RxJS gọi teardown do producer trả về. Bộ kiểm thử có thể đếm `start`/`release` mà không cần DOM thật.

## 7. Unit test teardown: unsubscribe gọi release đúng một lần

```ts
// resource-stream.spec.ts
import { observeResource } from './resource-stream';

describe('observeResource teardown', () => {
  it('khởi động khi subscribe, dọn một lần khi unsubscribe', () => {
    let emit!: (value: number) => void;
    let startCount = 0;
    let releaseCount = 0;
    const received: number[] = [];

    const source$ = observeResource<number>(next => {
      startCount++;
      emit = next;
      return () => { releaseCount++; };
    });

    expect(startCount).toBe(0); // Nguồn lạnh: chưa subscribe.
    const sub = source$.subscribe(value => received.push(value));

    expect(startCount).toBe(1);
    emit(10);
    emit(20);
    expect(received).toEqual([10, 20]);
    expect(releaseCount).toBe(0);

    sub.unsubscribe();
    expect(sub.closed).toBeTrue();
    expect(releaseCount).toBe(1);

    emit(30);
    expect(received).toEqual([10, 20]); // Consumer không nhận nữa.

    sub.unsubscribe(); // Idempotent đối với Subscription đã đóng.
    expect(releaseCount).toBe(1);
  });

  it('hai subscription nguồn lạnh mở và dọn riêng', () => {
    let starts = 0;
    let releases = 0;
    const source$ = observeResource<number>(() => {
      starts++;
      return () => { releases++; };
    });

    const a = source$.subscribe();
    const b = source$.subscribe();
    expect(starts).toBe(2);

    a.unsubscribe();
    expect(releases).toBe(1);
    expect(b.closed).toBeFalse();

    b.unsubscribe();
    expect(releases).toBe(2);
  });
});
```

**Những điều test này không chứng minh:** trong bài toán HTTP, `releaseCount===1` chỉ cho thấy cleanup callback chạy; không đủ chứng minh request thực sự dùng `AbortSignal`, hoặc máy chủ đã dừng xử lý. Khi tạo adapter thật, test tiếp **đúng hành động tài nguyên**: `clearInterval`, `removeEventListener`, `socket.close` hoặc `HttpTestingController`.

## 8. TestScheduler: đọc biểu đồ giá trị và biểu đồ subscription

RxJS cung cấp `TestScheduler` trong `rxjs/testing`. Phương thức `run` cho phép viết những timeline ngắn, kiểm tra emission và khoảng thời gian một nguồn được subscribe bằng clock ảo. Trong run mode, **một ký tự frame tương ứng một đơn vị thời gian ảo (thường là 1 ms)**; đừng đem các ký tự ấy so trực tiếp với tốc độ máy chạy CI.

Các ký hiệu thường dùng:

| Ký hiệu | Trong value marble | Trong subscription marble |
| --- | --- | --- |
| `-` | Một frame trôi qua. | Một frame trôi qua. |
| `a`, `b`, `1` | Notification next với value mapping. | Không dùng để mô tả subscription. |
| `|` | Observable hoàn tất. | Không dùng để mô tả unsubscribe. |
| `#` | Observable phát error. | Không dùng. |
| `^` | Mốc đăng ký của nguồn hot nếu cần anchor. | Thời điểm **subscribe**. |
| `!` | Không phải marker giá trị. | Thời điểm **unsubscribe**. |
| `(ab)` | Hai emissions cùng frame. | Không có chức năng tương đương. |

### Giá trị đúng nhưng leak: vì sao cần `expectSubscriptions`

```ts
// rxjs-unsubscribe.spec.ts
import { TestScheduler } from 'rxjs/testing';

describe('unsubscription marbles', () => {
  it('dừng sau frame 9; không nhận d và source đã bị hủy', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
      const source$ = cold('--a--b--c--d--e--|');

      // Subscribe frame 0; unsubscribe frame 9.
      const unsub = '^--------!';

      expectObservable(source$, unsub).toBe('--a--b--c');
      expectSubscriptions(source$.subscriptions).toBe(unsub);
    });
  });
});
```

Đọc cụ thể:

```text
frame  0 1 2 3 4 5 6 7 8 9 10 11 ...
source - - a - - b - - c - -  d ...
sub    ^ - - - - - - - - !
value  - - a - - b - - c    (không complete vì bị unsubscribe)
```

`expectObservable` chứng minh **observer nhận gì**. `expectSubscriptions(source$.subscriptions)` chứng minh **source được subscribe từ lúc nào và ngừng lúc nào**. Cả hai cùng cần để bắt một implementation vẫn phát đúng vài giá trị đầu nhưng không giải phóng nguồn.

### Chú ý khi test với hot source

Với `hot`, ký hiệu `^` trong **value diagram** xác định điểm zero tương đối của nguồn. Ký hiệu `^` trong **subscription diagram** lại nói rõ frame mà observer bắt đầu theo dõi. Đừng nhầm một `hot` Observable vốn đã có lịch phát với thời điểm subscription của consumer; emissions trước lúc subscribe sẽ bị bỏ lỡ, trừ khi nguồn có cơ chế replay.

## 9. `takeUntil`: notifier phải phát một giá trị

`takeUntil(notifier$)` theo dõi source cho đến khi **notifier phát `next`** (hoặc source tự kết thúc). Chỉ việc notifier **complete mà không phát** không khiến `takeUntil` tự hủy nguồn.

### Notifier phát tại frame 10

```ts
// take-until.spec.ts
import { takeUntil } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('notifier next ở frame 10 hủy source và complete output', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('---a---b---c---d---|');
    const destroy$ = hot('----------x----');

    const result$ = source$.pipe(takeUntil(destroy$));

    expectObservable(result$).toBe('---a---b--|');
    expectSubscriptions(source$.subscriptions).toBe('^---------!');
  });
});
```

Source định phát `c` ở frame 11 nhưng notifier đã phát ở frame 10, nên `c` không được nhận. Output **complete** do `takeUntil` chủ động kết thúc; subscription upstream bị hủy.

### Notifier chỉ complete mà không phát: **không hủy**

```ts
import { EMPTY, takeUntil } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('notifier EMPTY không hủy source', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('--a--b--|');
    const output$ = source$.pipe(takeUntil(EMPTY));

    expectObservable(output$).toBe('--a--b--|');
    expectSubscriptions(source$.subscriptions).toBe('^-------!');
  });
});
```

**Bẫy phổ biến:** với pattern `destroy$ = new Subject<void>()`, gọi **chỉ** `destroy$.complete()` trong `ngOnDestroy` không hủy các subscription đang dùng `takeUntil(destroy$)`. Cần `destroy$.next(); destroy$.complete();` nếu theo pattern thủ công, hoặc ưu tiên `takeUntilDestroyed` với Angular có hỗ trợ.

## 10. `finalize` chạy khi complete, error **và** unsubscribe

`tap({ complete: ... })` chỉ quan sát **complete notification**, không chạy khi một consumer unsubscribe. `finalize(...)` là nơi phù hợp để theo dõi việc **subscription kết thúc vì bất kỳ lý do nào**.

```ts
// finalize.spec.ts
import {
  NEVER,
  finalize,
  of,
  tap,
  throwError,
} from 'rxjs';

describe('finalize vs complete', () => {
  it('complete tự nhiên chạy complete callback và finalize', () => {
    const events: string[] = [];
    of(1, 2).pipe(
      tap({ complete: () => events.push('complete') }),
      finalize(() => events.push('finalize')),
    ).subscribe();

    expect(events).toEqual(['complete', 'finalize']);
  });

  it('error chỉ đi nhánh error, vẫn finalize', () => {
    const events: string[] = [];

    throwError(() => new Error('boom')).pipe(
      tap({
        complete: () => events.push('complete'),
        error: () => events.push('error'),
      }),
      finalize(() => events.push('finalize')),
    ).subscribe({ error: () => {} });

    expect(events).toEqual(['error', 'finalize']);
  });

  it('unsubscribe không phát complete nhưng vẫn finalize', () => {
    const events: string[] = [];
    const sub = NEVER.pipe(
      tap({
        complete: () => events.push('complete'),
      }),
      finalize(() => events.push('finalize')),
    ).subscribe();

    expect(events).toEqual([]);
    sub.unsubscribe();
    expect(events).toEqual(['finalize']);

    sub.unsubscribe();
    expect(events).toEqual(['finalize']);
  });
});
```

**Ý nghĩa cho UI:** nếu spinner phải ẩn cả khi HTTP complete, error hoặc bị hủy, `finalize` thường là callback thích hợp; nhưng cần kiểm tra **request nào còn sở hữu spinner**. Một `finalize` của request cũ có thể chạy **sau khi request mới đã bắt đầu** và vô tình đặt `loading=false` cho lượt mới nếu dùng một flag toàn cục không có correlation.

### `finalize` là theo **subscription**, không phải theo class

Nếu cùng một pipeline được subscribe hai lần, `finalize` có thể chạy **hai lần**. Mỗi invocation tương ứng việc đóng subscription tại vị trí toán tử ấy. Đừng viết test `finalizeCount===1` cho một workflow có hai consumer độc lập nếu bạn thật sự mong hai subscriptions.

## 11. Teardown chạy sau complete đồng bộ như thế nào?

Với một Observable hoàn tất ngay trong hàm tạo:

```ts
import { Observable } from 'rxjs';

it('teardown được gắn cả khi source complete đồng bộ', () => {
  const events: string[] = [];

  const source$ = new Observable<number>(subscriber => {
    events.push('setup');
    subscriber.next(1);
    subscriber.complete();

    // Subscription đã closed khi callback này được return.
    // RxJS thực thi teardown được thêm vào subscription đã đóng.
    return () => events.push('release');
  });

  const sub = source$.subscribe({
    next: () => events.push('next'),
    complete: () => events.push('complete'),
  });

  expect(events).toEqual(['setup', 'next', 'complete', 'release']);
  expect(sub.closed).toBeTrue();
});
```

Không suy rằng teardown chỉ hoạt động nếu source phát bất đồng bộ. RxJS gắn finalizer vào Subscription; khi subscription đã đóng vì complete đồng bộ trước đó, finalizer thêm vào vẫn được thực thi.

**Trường hợp biên quan trọng:** nếu một event listener có thể gọi callback **đồng bộ ngay trong quá trình đăng ký**, producer vẫn cần chuẩn bị cleanup an toàn cho trường hợp subscriber đã complete/unsubscribe trước khi việc setup kết thúc. Hãy ưu tiên API tài nguyên trả handle rõ ràng, tránh side effect phụ thuộc việc `subscribe()` chắc chắn trả về trước emission đầu.

## 12. `Subscription.add`: chủ sở hữu một nhóm teardown

Một workflow có thể mở nhiều tài nguyên cùng lúc: subscription của nguồn phụ, listener và callback cleanup. `Subscription.add` tạo một nhóm tài nguyên có chung điểm hủy.

```ts
// subscription-group.spec.ts
import { Subscription } from 'rxjs';

it('unsubscribe cha dọn subscription con và cleanup callback', () => {
  const events: string[] = [];
  const parent = new Subscription();
  const child = new Subscription(() => events.push('child'));

  parent.add(child);
  parent.add(() => events.push('listener'));

  expect(parent.closed).toBeFalse();
  expect(child.closed).toBeFalse();

  parent.unsubscribe();
  expect(parent.closed).toBeTrue();
  expect(child.closed).toBeTrue();
  expect(events).toEqual(['child', 'listener']);

  parent.unsubscribe();
  expect(events).toEqual(['child', 'listener']);
});

it('thêm finalizer vào Subscription đã đóng dọn ngay', () => {
  const events: string[] = [];
  const parent = new Subscription();
  parent.unsubscribe();

  parent.add(() => events.push('late-release'));
  expect(events).toEqual(['late-release']);
});
```

**Giới hạn:** gom tài nguyên vào một cha dễ cleanup, nhưng không tự tạo ra thời điểm hủy. Nếu owner giữ `parent` mãi mãi, các tài nguyên cũng có thể sống lâu. Trong Angular, điểm hủy nên đi cùng `DestroyRef` của component/service có scope phù hợp.

## 13. `switchMap`: hủy **inner cũ** ngay khi input mới tới

`switchMap` được dùng cho tìm kiếm **latest-wins**. Điều cần test không chỉ là “result cuối thuộc query mới” mà là **subscription inner cũ kết thúc đúng frame input mới**:

```ts
// switchmap-teardown.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('trigger b ở frame 8 hủy inner a đang chờ', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const trigger$ = hot('-a------b----------|');
    const old$ = cold('----------x|');
    const latest$ = cold('--y|');

    const result$ = trigger$.pipe(
      switchMap(key => key === 'a' ? old$ : latest$),
    );

    expectObservable(result$).toBe('----------y--------|');

    // a subscribe frame 1, b xuất hiện frame 8 → hủy a.
    expectSubscriptions(old$.subscriptions).toBe('-^------!');

    // b subscribe frame 8, y frame 10, complete frame 11.
    expectSubscriptions(latest$.subscriptions).toBe('--------^--!');
  });
});
```

**Kiểm tra cụ thể:**

```text
frame      0 1 2 3 4 5 6 7 8 9 10 11 ... 19
trigger      a             b                 |
inner a      ^ - - - - - - !        (x đáng ra ở frame 11)
inner b                    ^ - y |   (chỉ y được nhận)
result                      - - y             |
```

Tại frame 8, `switchMap` unsubscribe inner a; vì thế x của a ở frame 11 **không tới observer**. Test có thể xanh với một implementation lọc x muộn ở UI, nhưng chỉ `expectSubscriptions(old$.subscriptions)` mới buộc implementation thực sự dừng inner a.

### `switchMap` không tự bảo đảm server rollback

Nếu inner a là `HttpClient.get`, unsubscribe thường có thể hủy transport còn pending. Nếu inner a đã mở một Promise/transaction bên ngoài RxJS, unsubscribe chỉ đóng consumer; server có thể đã xử lý. Đối với **POST/PATCH**, cần idempotency key, version/ETag và xử lý trạng thái giao dịch, không suy từ marble test rằng dữ liệu server đã quay lại trước khi mutation bắt đầu.

## 14. `finalize` ở inner cho thấy từng request đã bị dọn

Ta có thể gắn `finalize` **trong mỗi inner** để đo việc release của request cũ và mới:

```ts
// switchmap-finalize.spec.ts
import {
  defer,
  finalize,
  switchMap,
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('inner cũ finalize khi bị switch, inner mới finalize khi complete', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  const releases: string[] = [];

  scheduler.run(({ hot, cold, expectObservable }) => {
    const trigger$ = hot('-a------b----------|');
    const a$ = cold('----------x|');
    const b$ = cold('--y|');

    const result$ = trigger$.pipe(
      switchMap(key =>
        defer(() => key === 'a' ? a$ : b$).pipe(
          finalize(() => releases.push(key)),
        ),
      ),
    );

    expectObservable(result$).toBe('----------y--------|');
  });

  expect(releases).toEqual(['a', 'b']);
});
```

Với inner a, `finalize` chạy vì bị unsubscribe ở frame 8. Với inner b, nó chạy vì b complete ở frame 11. **Không** dùng callback complete của a để nhận biết việc a bị hủy; a không complete trong trường hợp đó.

**Cẩn trọng khi gắn `finalize` bên ngoài `switchMap`:** callback đặt ở outer pipeline chỉ chạy khi toàn bộ subscription outer kết thúc, **không** chạy mỗi khi inner được thay. Đặt teardown/finalize ở đúng tầng sở hữu tài nguyên muốn quan sát.

## 15. EventTarget: test listener thực sự được tháo

`fromEvent` tự đăng ký `addEventListener` lúc subscribe và gỡ listener khi unsubscribe. Với Observable sự kiện do bạn tự viết, test không nên chỉ kiểm tra “không còn next”: hãy khẳng định **đúng listener đã được remove**.

### Test `fromEvent` với EventTarget giả của môi trường test

```ts
// event-listener.spec.ts
import { fromEvent } from 'rxjs';

describe('DOM event teardown', () => {
  it('fromEvent gỡ đúng callback khi unsubscribe', () => {
    // EventTarget có trong browser/DOM test environment.
    const target = new EventTarget();
    const add = spyOn(target, 'addEventListener').and.callThrough();
    const remove = spyOn(target, 'removeEventListener').and.callThrough();
    const seen: string[] = [];

    const events$ = fromEvent<Event>(target, 'ping');

    expect(add).not.toHaveBeenCalled();
    const sub = events$.subscribe(() => seen.push('ping'));

    expect(add).toHaveBeenCalledTimes(1);
    expect(add.calls.mostRecent().args[0]).toBe('ping');

    target.dispatchEvent(new Event('ping'));
    expect(seen).toEqual(['ping']);

    sub.unsubscribe();
    expect(remove).toHaveBeenCalledTimes(1);
    expect(remove.calls.mostRecent().args[0]).toBe('ping');
    expect(remove.calls.mostRecent().args[1])
      .toBe(add.calls.mostRecent().args[1]);

    target.dispatchEvent(new Event('ping'));
    expect(seen).toEqual(['ping']);
  });
});
```

Test này phù hợp Angular browser runner hoặc test runner có DOM implementation. Với Node thuần không có `EventTarget`, dùng một fake tuân theo interface `addEventListener/removeEventListener`; **không** cần tạo browser thật chỉ để đếm listener.

### Listener tự viết: luôn giữ cùng function reference

```ts
// pointer-stream.ts
import { Observable } from 'rxjs';

export function pointerMoves(target: EventTarget): Observable<PointerEvent> {
  return new Observable<PointerEvent>(subscriber => {
    const onMove = (event: Event) => {
      subscriber.next(event as PointerEvent);
    };

    target.addEventListener('pointermove', onMove);
    return () => {
      target.removeEventListener('pointermove', onMove);
    };
  });
}
```

**Anti-pattern:**

```ts
target.addEventListener('pointermove', event => subscriber.next(event));
return () => {
  // SAI: function mới, không cùng reference đã đăng ký.
  target.removeEventListener('pointermove', event => subscriber.next(event));
};
```

Hai arrow functions là hai object khác nhau; `removeEventListener` không loại listener cũ. Spy so sánh function reference trong test sẽ bắt được lỗi mà một assertion “unsubscribe không phát nữa” có thể bỏ sót.

### Không remove listener sở hữu bởi consumer khác

Nếu service nhiều nơi dùng chung `EventTarget`, mỗi subscription phải gỡ **đúng listener do mình đăng ký**. Đừng gọi một API “remove all listeners” trên nguồn chia sẻ nếu lifecycle của consumer khác vẫn cần nhận events.

## 16. Timer: test cleanup bằng clock được inject, không ngủ thật

Với tài nguyên do mình quản lý, thay vì gọi thẳng `setInterval` rồi phải dùng fake timer API phụ thuộc test runner, hãy inject một clock port nhỏ:

```ts
// repeating-clock.ts
import { Observable } from 'rxjs';

export interface RepeatingClock {
  // Trả về hàm stop cho chính interval vừa mở.
  every(callback: () => void): () => void;
}

export function periodicCounter(clock: RepeatingClock): Observable<number> {
  return new Observable<number>(subscriber => {
    let value = 0;
    return clock.every(() => {
      subscriber.next(++value);
    });
  });
}

export const browserClock: RepeatingClock = {
  every(callback) {
    const id = setInterval(callback, 1_000);
    return () => clearInterval(id);
  },
};
```

Test có thể điều khiển tick đồng bộ:

```ts
// repeating-clock.spec.ts
import { periodicCounter } from './repeating-clock';
import type { RepeatingClock } from './repeating-clock';

it('unsubscribe xóa callback khỏi clock giả', () => {
  const callbacks = new Set<() => void>();
  let releases = 0;
  const clock: RepeatingClock = {
    every(callback) {
      callbacks.add(callback);
      return () => {
        callbacks.delete(callback);
        releases++;
      };
    },
  };

  const seen: number[] = [];
  const subscription = periodicCounter(clock)
    .subscribe(value => seen.push(value));

  expect(callbacks.size).toBe(1);
  for (const tick of [...callbacks]) tick();
  for (const tick of [...callbacks]) tick();
  expect(seen).toEqual([1, 2]);

  subscription.unsubscribe();
  expect(releases).toBe(1);
  expect(callbacks.size).toBe(0);

  for (const tick of [...callbacks]) tick();
  expect(seen).toEqual([1, 2]);
});
```

**Giá trị của dependency injection:** test không cần `jasmine.clock().tick(2000)`, `jest.advanceTimersByTime` hay một timer thật. Nó xác minh **tài nguyên đúng nghĩa đã bị tháo khỏi clock**; không chỉ phụ thuộc vào việc `subscriber.closed` khiến emissions bị bỏ qua.

## 17. Virtual time với `interval` và `timer` của RxJS

Nếu mã chỉ dùng toán tử RxJS có scheduler, `TestScheduler` thường là lựa chọn gọn hơn clock port:

```ts
// interval-virtual-time.spec.ts
import { interval, takeUntil, timer } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('interval phát hai lần rồi complete ở 25 ms ảo', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ expectObservable }) => {
    const ticks$ = interval(10, scheduler).pipe(
      takeUntil(timer(25, scheduler)),
    );

    // next(0) tại frame 10, next(1) tại frame 20,
    // notifier phát ở frame 25: complete, không có next(2).
    expectObservable(ticks$).toBe('----------a---------b----|', {
      a: 0,
      b: 1,
    });
  });
});
```

Trong run mode, `TestScheduler` điều phối những toán tử RxJS dùng scheduler ảo, nên test không phải chờ 25 ms thật. Nhưng **không** suy rằng TestScheduler tự biến mọi `setTimeout` hoặc `fetch` bên ngoài RxJS thành virtual time; các API đó cần fake/injection riêng.

### Cẩn trọng cùng frame

Nếu source và notifier cùng phát ở một frame, thứ tự xử lý có thể phụ thuộc thứ tự subscription và scheduler; đừng xây yêu cầu nghiệp vụ mơ hồ ở ranh giới đó. Khi đặc tả cần “hủy trước khi emit”, tạo timeline rõ và assert subscription marbles. Khi có mutation quan trọng, guard kết quả ở Store vẫn phải hoạt động nếu response xuất hiện ngay sát thời điểm cancel.

## 18. Resource factory và `using`: cách ràng buộc quyền sở hữu

RxJS có `using` để gắn một tài nguyên có khả năng unsubscribe với Observable:

```ts
// using-resource.spec.ts
import {
  Subscription,
  finalize,
  of,
  using,
} from 'rxjs';

it('using dọn tài nguyên sau khi Observable hoàn tất', () => {
  const events: string[] = [];

  const source$ = using(
    () => {
      events.push('acquire');
      return new Subscription(() => events.push('release'));
    },
    () => of('ready'),
  ).pipe(
    finalize(() => events.push('finalize')),
  );

  const seen: string[] = [];
  source$.subscribe(value => seen.push(value));

  expect(seen).toEqual(['ready']);
  expect(events).toEqual(['acquire', 'release', 'finalize']);
});
```

`using` hữu ích khi một tài nguyên (socket handle, file-like API, watcher) cần có vòng đời **khớp hoàn toàn với subscription**. Với các toán tử đã cung cấp teardown đúng như `fromEvent` hoặc `interval`, không cần bọc thêm `using` cho mọi chỗ.

**Điểm cần test:** một resource factory riêng cho mỗi subscription khi nguồn lạnh; cleanup xảy ra khi unsubscribe **hoặc** nguồn hoàn tất/lỗi. Đừng dùng `using` để “mượn” một kết nối shared root rồi tự động close nó mỗi khi một consumer unsubscribe.

## 19. WebSocket: phân biệt tài nguyên được **sở hữu** và **được mượn**

Giả sử một adapter socket có hai thao tác:

```ts
// socket-stream.ts
import { Observable } from 'rxjs';

export interface MessageSocket {
  listen(handler: (message: string) => void): () => void;
  close(): void;
}

export function ownedSocketMessages(
  createSocket: () => MessageSocket,
): Observable<string> {
  return new Observable<string>(subscriber => {
    const socket = createSocket();
    const unlisten = socket.listen(message => subscriber.next(message));

    return () => {
      unlisten();
      socket.close(); // Đúng vì stream đã tạo socket riêng.
    };
  });
}

export function sharedSocketMessages(
  socket: MessageSocket,
): Observable<string> {
  return new Observable<string>(subscriber => {
    // Socket do service khác sở hữu; chỉ gỡ listener của consumer.
    return socket.listen(message => subscriber.next(message));
  });
}
```

### Test ownership đúng

```ts
// socket-stream.spec.ts
import {
  ownedSocketMessages,
  sharedSocketMessages,
} from './socket-stream';
import type { MessageSocket } from './socket-stream';

it('socket riêng được gỡ listener và close khi unsubscribe', () => {
  const listeners = new Set<(value: string) => void>();
  let unlistenCount = 0;
  let closeCount = 0;

  const socket: MessageSocket = {
    listen(handler) {
      listeners.add(handler);
      return () => {
        listeners.delete(handler);
        unlistenCount++;
      };
    },
    close() { closeCount++; },
  };

  const values: string[] = [];
  const sub = ownedSocketMessages(() => socket)
    .subscribe(value => values.push(value));

  for (const listener of listeners) listener('hello');
  expect(values).toEqual(['hello']);
  sub.unsubscribe();
  expect(unlistenCount).toBe(1);
  expect(closeCount).toBe(1);
  expect(listeners.size).toBe(0);
});

it('socket shared không được close chỉ vì một consumer rời', () => {
  let unlistenCount = 0;
  let closeCount = 0;
  const socket: MessageSocket = {
    listen() {
      return () => { unlistenCount++; };
    },
    close() { closeCount++; },
  };

  const sub = sharedSocketMessages(socket).subscribe();
  sub.unsubscribe();

  expect(unlistenCount).toBe(1);
  expect(closeCount).toBe(0);
});
```

Test nên kiểm tra **đúng hợp đồng tài nguyên**. “Close mọi socket khi component bị hủy” có thể là một bug nếu nhiều component đang chia sẻ socket do service root quản lý. Ngược lại, stream mở socket riêng nhưng chỉ remove listener mà quên `close` vẫn giữ kết nối không cần thiết.

## 20. `shareReplay` và `refCount`: cleanup phụ thuộc số consumer

Một nguồn được multicast có semantics khác Observable lạnh:

```ts
import {
  Observable,
  shareReplay,
} from 'rxjs';

const shared$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Với `refCount:true`, khi consumer đầu đến thì upstream được subscribe; các consumer tiếp theo chia sẻ upstream. Khi consumer cuối unsubscribe, reference count về 0 và upstream có thể bị unsubscribe. Với nguồn **không tự complete** như interval/socket, đây là ranh giới rất quan trọng.

### Test hai consumer dùng chung một upstream

```ts
// share-replay.spec.ts
import {
  Observable,
  Subject,
  shareReplay,
} from 'rxjs';

it('chỉ unsubscribe upstream khi consumer cuối rời', () => {
  const signal = new Subject<number>();
  let upstreamStarts = 0;
  let upstreamReleases = 0;

  const source$ = new Observable<number>(subscriber => {
    upstreamStarts++;
    const child = signal.subscribe(subscriber);
    return () => {
      child.unsubscribe();
      upstreamReleases++;
    };
  });

  const shared$ = source$.pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const aValues: number[] = [];
  const bValues: number[] = [];
  const a = shared$.subscribe(v => aValues.push(v));
  const b = shared$.subscribe(v => bValues.push(v));

  expect(upstreamStarts).toBe(1); // Một upstream cho cả hai.
  signal.next(7);
  expect(aValues).toEqual([7]);
  expect(bValues).toEqual([7]);

  a.unsubscribe();
  expect(upstreamReleases).toBe(0); // b vẫn cần source.
  signal.next(8);
  expect(aValues).toEqual([7]);
  expect(bValues).toEqual([7, 8]);

  b.unsubscribe();
  expect(upstreamReleases).toBe(1);
});
```

### `refCount:false` có thể giữ upstream sau khi không còn view

```ts
import { Observable, Subject, shareReplay } from 'rxjs';

it('không refCount thì unsub consumer chưa chắc giải phóng upstream', () => {
  const sourceEvents = new Subject<number>();
  let releases = 0;
  const source$ = new Observable<number>(subscriber => {
    const inner = sourceEvents.subscribe(subscriber);
    return () => {
      inner.unsubscribe();
      releases++;
    };
  });

  const shared$ = source$.pipe(
    shareReplay({ bufferSize: 1, refCount: false }),
  );

  const sub = shared$.subscribe();
  sub.unsubscribe();
  expect(releases).toBe(0); // Upstream chưa được unsubscribe.

  // Dọn nguồn test có chủ đích; nguồn đã complete thì được release.
  sourceEvents.complete();
  expect(releases).toBe(1);
});
```

**Không kết luận mọi `shareReplay({refCount:false})` đều leak.** Với HTTP GET hữu hạn rồi complete, giữ giá trị cache có thể là chính sách chủ đích. Với stream vô hạn và Store/service root sống lâu, upstream có thể tiếp tục giữ timer/socket ngay cả khi mọi component đã unsubscribe. Hãy test đúng **cache lifetime** mà sản phẩm yêu cầu.

### Vị trí `finalize` trong shared pipeline

```ts
const sourceFinalize$ = source$.pipe(
  finalize(() => releaseUpstreamCount++),
  shareReplay({ bufferSize: 1, refCount: true }),
);

const consumerFinalize$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
  finalize(() => releaseConsumerCount++),
);
```

Trong minh họa trên, `finalize` **trước** `shareReplay` quan sát vòng đời subscription **upstream**; `finalize` **sau** `shareReplay` quan sát vòng đời **mỗi consumer**. Trong test có hai consumer, không nên assert hai bộ đếm bằng nhau.

## 21. Promise, fetch và `AbortController`: không nhầm hủy observer với hủy tác vụ

`from(promise)` không tự có quyền hủy một Promise đã bắt đầu. RxJS có thể ngừng chuyển giá trị tới subscriber đã đóng, trong khi network hoặc tác vụ vẫn chạy. Với `fetch`, phải cung cấp `AbortSignal` và gắn `abort` với teardown.

```ts
// fetch-json.ts
import { Observable } from 'rxjs';

export function fetchJson<T>(
  url: string,
  fetcher: typeof fetch = fetch,
): Observable<T> {
  return new Observable<T>(subscriber => {
    const controller = new AbortController();
    let settled = false;

    fetcher(url, { signal: controller.signal })
      .then(async response => {
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }
        return response.json() as Promise<T>;
      })
      .then(value => {
        settled = true;
        if (!subscriber.closed) {
          subscriber.next(value);
          subscriber.complete();
        }
      })
      .catch(error => {
        settled = true;
        if (!subscriber.closed) subscriber.error(error);
      });

    return () => {
      if (!settled) controller.abort();
    };
  });
}
```

### Test abort không cần gửi request thật

```ts
// fetch-json.spec.ts
import { fetchJson } from './fetch-json';

it('unsubscribe abort fetch đang pending', () => {
  let requestSignal!: AbortSignal;
  const fakeFetch = (
    _url: RequestInfo | URL,
    init?: RequestInit,
  ): Promise<Response> => {
    requestSignal = init!.signal as AbortSignal;
    // Promise giả cố ý pending, không có network/timer thật.
    return new Promise<Response>(() => {});
  };

  const sub = fetchJson<unknown>('/api/data', fakeFetch).subscribe();
  expect(requestSignal.aborted).toBeFalse();

  sub.unsubscribe();
  expect(requestSignal.aborted).toBeTrue();
});
```

Ở đây assertion kiểm tra **AbortSignal của chính fetch** bị bật, tốt hơn chỉ kiểm tra `finalize`. Nhưng nó **không** chứng minh server ngừng xử lý request: abort chủ yếu bảo vệ kết nối/consumer phía client. Với Angular HTTP thông thường, ưu tiên `HttpClient` và `HttpTestingController` như phần 26.

**Lưu ý triển khai thật:** xử lý timeout, trạng thái HTTP 401/403/429, schema JSON, interceptor và cancellation toàn lifecycle theo yêu cầu ứng dụng. `fetchJson` là mẫu mô tả ownership, không phải replacement bắt buộc của Angular `HttpClient`.

## 22. Angular `takeUntilDestroyed`: hủy subscription khi owner bị destroy

Angular cung cấp `takeUntilDestroyed` từ `@angular/core/rxjs-interop`. Nó liên kết vòng đời subscription với `DestroyRef`. Khi injection context sở hữu DestroyRef bị hủy, subscription đang dùng operator này được đóng.

### Component sử dụng DestroyRef cụ thể

```ts
// feed-host.component.ts
import {
  Component,
  DestroyRef,
  InjectionToken,
  inject,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import type { Observable } from 'rxjs';

export const FEED = new InjectionToken<Observable<number>>('FEED');

@Component({
  selector: 'app-feed-host',
  standalone: true,
  template: `<p>Số bản tin: {{ seen.length }}</p>`,
})
export class FeedHostComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly seen: number[] = [];

  constructor() {
    inject(FEED).pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(value => this.seen.push(value));
  }
}
```

Ở ví dụ này, component **thực sự cần subscription thủ công** để cập nhật một sink phi phản ứng (mảng để minh họa cleanup). Nếu chỉ render giá trị trong template, thường ưu tiên `AsyncPipe` hoặc `toSignal`, không subscribe rồi chép dữ liệu sang state thứ hai một cách không cần thiết.

### Test `fixture.destroy()` làm teardown

```ts
// feed-host.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';
import { FEED, FeedHostComponent } from './feed-host.component';

it('destroy component hủy subscription đúng một lần', () => {
  let send!: (value: number) => void;
  let starts = 0;
  let releases = 0;
  const source$ = new Observable<number>(subscriber => {
    starts++;
    send = value => subscriber.next(value);
    return () => { releases++; };
  });

  TestBed.configureTestingModule({
    imports: [FeedHostComponent],
    providers: [{ provide: FEED, useValue: source$ }],
  });

  const fixture = TestBed.createComponent(FeedHostComponent);
  expect(starts).toBe(1);

  send(1);
  send(2);
  expect(fixture.componentInstance.seen).toEqual([1, 2]);

  fixture.destroy();
  expect(releases).toBe(1);

  send(3);
  expect(fixture.componentInstance.seen).toEqual([1, 2]);
});
```

**Điều test chứng minh:** một component với subscription có `takeUntilDestroyed` đóng upstream khi fixture bị destroy. Không cần một Subject `destroy$` thủ công, không cần wall-clock timer.

### DestroyRef đến từ scope nào?

Một `takeUntilDestroyed()` gọi trong constructor/component injection context gắn với owner tương ứng. Nếu service có `providedIn:'root'` và dùng DestroyRef của **root injector**, hủy một component **không** đồng nghĩa service root bị destroy. Khi muốn subscription chỉ sống trong một view, đặt owner ở component hoặc cung cấp service theo component/route phù hợp; đừng dùng root-scope lifecycle rồi mong nó dừng khi người dùng chuyển trang.

## 23. Gọi `takeUntilDestroyed` ngoài injection context: cần truyền `DestroyRef`

Một lỗi thường gặp là gọi `takeUntilDestroyed()` không tham số trong callback chạy sau khi component đã được khởi tạo:

```ts
// Ý tưởng có thể báo lỗi injection context:
startListeningLater(source$: Observable<number>): void {
  source$.pipe(takeUntilDestroyed()).subscribe();
}
```

`takeUntilDestroyed()` không tham số cần chạy trong **injection context hợp lệ**. Nếu gọi ở method xảy ra sau đó, truyền `DestroyRef` đã inject khi component/service được tạo:

```ts
// Đoạn bên trong class Angular component/service.
private readonly destroyRef = inject(DestroyRef);
private active?: Subscription;

startListeningLater(source$: Observable<number>): void {
  this.active?.unsubscribe(); // Chính sách: chỉ có một listener active.
  this.active = source$.pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(value => this.handle(value));
}

private handle(value: number): void {
  // Nơi nhận tác vụ phù hợp với owner hiện hành.
}
```

Khối này cần import `DestroyRef`, `inject` từ `@angular/core`, `Subscription`/`Observable` từ `rxjs` và `takeUntilDestroyed` từ `@angular/core/rxjs-interop`; nó minh họa một phần class, không phải một file tự chạy.

**Tại sao vừa cần `active?.unsubscribe()` vừa có `takeUntilDestroyed`?** Hai điều kiện hủy khác nhau:

- `active?.unsubscribe()`: khi người dùng **thay một phiên nghe bằng phiên nghe mới** trong khi component vẫn còn.
- `takeUntilDestroyed`: khi **component/service owner bị destroy**, hủy session đang active.

Chỉ dùng `takeUntilDestroyed` không tự dọn các subscription cũ mỗi lần bạn gọi `startListeningLater`. Nếu bỏ `active?.unsubscribe()` và method được gọi năm lần, bạn vẫn có thể giữ năm subscription cho đến khi component bị destroy.

## 24. `AsyncPipe`: test lifecycle của embedded view

`AsyncPipe` subscribe Observable khi template sử dụng nó và unsubscribe khi view sử dụng pipe bị destroy hoặc source expression đổi. Hãy test **cả khi nhánh `@if` biến mất**, không chỉ khi toàn component bị destroy.

```ts
// async-host.component.ts
import {
  Component,
  InjectionToken,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import type { Observable } from 'rxjs';

export const LABELS = new InjectionToken<Observable<string>>('LABELS');

@Component({
  selector: 'app-async-host',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (show) {
      <span data-testid="label">{{ labels$ | async }}</span>
    }
  `,
})
export class AsyncHostComponent {
  show = true;
  readonly labels$ = inject(LABELS);
}
```

```ts
// async-host.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';
import { AsyncHostComponent, LABELS } from './async-host.component';

it('ẩn nhánh @if khiến AsyncPipe unsubscribe ngay', () => {
  let emit!: (label: string) => void;
  let subscribes = 0;
  let releases = 0;
  const source$ = new Observable<string>(subscriber => {
    subscribes++;
    emit = label => subscriber.next(label);
    return () => { releases++; };
  });

  TestBed.configureTestingModule({
    imports: [AsyncHostComponent],
    providers: [{ provide: LABELS, useValue: source$ }],
  });

  const fixture = TestBed.createComponent(AsyncHostComponent);
  fixture.detectChanges();
  expect(subscribes).toBe(1);

  emit('Ready');
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent).toContain('Ready');

  fixture.componentInstance.show = false;
  fixture.detectChanges();
  expect(releases).toBe(1);
  expect(fixture.nativeElement.querySelector('[data-testid="label"]'))
    .toBeNull();

  fixture.destroy();
  expect(releases).toBe(1); // Không cleanup hai lần.
});
```

Khi user đóng panel bằng cách làm nhánh `@if` biến mất nhưng component cha còn sống, cleanup vẫn phải xảy ra tại lifecycle của **embedded view**. Đây là khác biệt quan trọng so với chỉ gắn `takeUntilDestroyed` vào component cha (sẽ hủy khi component cha bị destroy, không phải khi panel ẩn).

### Tránh double-subscribe trong template

Nếu vừa dùng `AsyncPipe` trong template, vừa `subscribe` cùng một Observable lạnh trong class để “lấy dữ liệu cho biến”, bạn có thể vô tình khởi động **hai nguồn** (ví dụ hai GET). Kiểm thử `subscribes===1` sẽ bắt được thiết kế này. Khi cần cùng kết quả cho nhiều chỗ, dùng một VM stream/Signal phù hợp hoặc chia sẻ có chủ đích với lifecycle rõ.

## 25. `toSignal`: subscribe khi tạo, dọn khi injection context bị hủy

`toSignal` từ `@angular/core/rxjs-interop` chuyển Observable thành Angular Signal. Nó **subscribe ngay khi gọi**, không đợi template đọc giá trị. Theo cấu hình mặc định, subscription được tự dọn khi injection context chứa nó bị destroy.

```ts
// signal-host.component.ts
import {
  Component,
  InjectionToken,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import type { Observable } from 'rxjs';

export const NUMBERS = new InjectionToken<Observable<number>>('NUMBERS');

@Component({
  selector: 'app-signal-host',
  standalone: true,
  template: `<p>{{ current() }}</p>`,
})
export class SignalHostComponent {
  readonly current = toSignal(inject(NUMBERS), {
    initialValue: 0,
  });
}
```

```ts
// signal-host.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';
import { NUMBERS, SignalHostComponent } from './signal-host.component';

it('toSignal tự subscribe và dọn khi fixture.destroy', () => {
  let emit!: (v: number) => void;
  let starts = 0;
  let releases = 0;
  const source$ = new Observable<number>(subscriber => {
    starts++;
    emit = v => subscriber.next(v);
    return () => { releases++; };
  });

  TestBed.configureTestingModule({
    imports: [SignalHostComponent],
    providers: [{ provide: NUMBERS, useValue: source$ }],
  });

  const fixture = TestBed.createComponent(SignalHostComponent);
  expect(starts).toBe(1); // Subscribe ngay khi tạo Signal.
  expect(fixture.componentInstance.current()).toBe(0);

  emit(42);
  expect(fixture.componentInstance.current()).toBe(42);

  fixture.destroy();
  expect(releases).toBe(1);

  emit(99);
  expect(fixture.componentInstance.current()).toBe(42);
});
```

### Hai lựa chọn cần chú ý

- `toSignal(source$, { initialValue: ... })` cung cấp giá trị ban đầu khi nguồn chưa phát. Không dùng `requireSync:true` cho HTTP/nguồn async có thể chưa emit ngay; tùy chọn đó yêu cầu giá trị đồng bộ khi subscribe.
- `toSignal(source$, { manualCleanup:true })` không gắn auto teardown với DestroyRef; phù hợp khi nguồn có chính sách hoàn tất riêng. Nhưng nếu đó là stream vô hạn và caller không có điểm dừng, **có nguy cơ giữ subscription lâu hơn view**. Đừng bật `manualCleanup` chỉ để né lỗi injection context mà không thiết kế owner thay thế.

**Không gọi `toSignal` liên tục trong `computed` hay template.** Mỗi lần tạo một Signal từ Observable có thể sinh một subscription mới. Thường khởi tạo **một lần** tại injection context và tái sử dụng Signal đó.

## 26. HTTP integration: `HttpTestingController` xác minh cancellation

Đây là bài test quan trọng ở ranh giới Angular HTTP. Host component có một `Subject` nhận từ khóa tìm kiếm; `switchMap` mở GET tương ứng; `AsyncPipe` sở hữu subscription tới toàn pipeline.

```ts
// search-http-host.component.ts
import {
  Component,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  Subject,
  switchMap,
} from 'rxjs';

@Component({
  selector: 'app-search-http-host',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (results$ | async; as results) {
      <p>Đã nhận {{ results.length }} kết quả.</p>
    }
  `,
})
export class SearchHttpHostComponent {
  private readonly http = inject(HttpClient);
  private readonly query = new Subject<string>();

  readonly results$ = this.query.pipe(
    switchMap(q =>
      this.http.get<readonly string[]>('/api/search', {
        params: { q },
      }),
    ),
  );

  search(query: string): void {
    this.query.next(query);
  }
}
```

### Test đổi query hủy GET cũ và destroy hủy GET mới

```ts
// search-http-host.component.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SearchHttpHostComponent } from './search-http-host.component';

describe('SearchHttpHostComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [SearchHttpHostComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('query mới cancel GET cũ, fixture.destroy cancel GET pending', () => {
    const fixture = TestBed.createComponent(SearchHttpHostComponent);
    const backend = TestBed.inject(HttpTestingController);

    // AsyncPipe cần được tạo bằng một lần detectChanges đầu.
    fixture.detectChanges();
    const host = fixture.componentInstance;

    host.search('angular');
    const old = backend.expectOne(req =>
      req.url === '/api/search' && req.params.get('q') === 'angular',
    );
    expect(old.cancelled).toBeFalse();

    host.search('rxjs');
    expect(old.cancelled).toBeTrue();
    const current = backend.expectOne(req =>
      req.url === '/api/search' && req.params.get('q') === 'rxjs',
    );
    current.flush(['RxJS testing']);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('1 kết quả');

    host.search('signals');
    const pending = backend.expectOne(req =>
      req.url === '/api/search' && req.params.get('q') === 'signals',
    );
    expect(pending.cancelled).toBeFalse();

    fixture.destroy();
    expect(pending.cancelled).toBeTrue();
    backend.verify({ ignoreCancelled: true });
  });
});
```

**Điều test chứng minh:** `old.cancelled` và `pending.cancelled` chuyển từ false sang true khi tương ứng `switchMap` thay inner và `AsyncPipe`/fixture bị hủy. `backend.verify({ignoreCancelled:true})` chỉ dùng sau khi test **đã kiểm tra đúng request nào cần hủy**, không dùng để bỏ qua request còn pending mà ta quên đóng.

### Vì sao không `flush` request đã canceled?

Một `TestRequest` bị canceled không còn là một subscription live nhận response. Cố `flush` nó để “giả lập server về muộn” không phản ánh đúng cơ chế Angular HttpClient. Nếu ứng dụng có một **nguồn action khác** vẫn có thể phát result cũ, hãy test **reducer/state guard** riêng bằng việc dispatch action cũ sau khi request ID đã thay.

### Cancellation không phải là hoàn tác server

`HttpTestingController` kiểm tra hành vi unsubscribe/cancel ở Angular HTTP testing backend. Nó không cho biết máy chủ đã ngừng xử lý mutation nào hay chưa. Với các thao tác thay đổi dữ liệu, cần kiểm thử backend contract, idempotency và xử lý conflict ngoài bài test này.

## 27. Test lỗi HTTP: teardown và khả năng gửi request mới

Người dùng có thể tìm lại sau khi GET trả lỗi. Nếu `catchError` đặt sai **ngoài `switchMap`**, toàn pipeline có thể complete và không còn lắng nghe query tiếp theo. Đặt catch ở **inner** nếu hợp đồng là “một request lỗi, màn hình vẫn tiếp tục tìm được”.

```ts
// Ví dụ điều chỉnh riêng results$ trong SearchHttpHostComponent:
import {
  catchError,
  map,
  of,
  switchMap,
} from 'rxjs';

type SearchView =
  | { readonly kind: 'ready'; readonly items: readonly string[] }
  | { readonly kind: 'failed'; readonly message: string };

readonly results$ = this.query.pipe(
  switchMap(q =>
    this.http.get<readonly string[]>('/api/search', {
      params: { q },
    }).pipe(
      map(items => ({
        kind: 'ready' as const,
        items,
      })),
      catchError(() => of({
        kind: 'failed' as const,
        message: 'Không thể tìm kiếm.',
      })),
    ),
  ),
);
```

Biến thể này **thay thế field `results$`** trong class của phần 26, không đặt hai property cùng tên trong một class. Do output giờ là union `SearchView`, template cũng phải dùng `@switch (view.kind)` thay vì giả định `results.length` tồn tại ở mọi nhánh.

### Test teardown sau error

```ts
// Unit test Observable lỗi đồng bộ.
import { finalize, throwError } from 'rxjs';

it('error giải phóng subscription mà không cần manual unsubscribe', () => {
  let releases = 0;
  const source$ = throwError(() => new Error('503')).pipe(
    finalize(() => { releases++; }),
  );

  const sub = source$.subscribe({ error: () => {} });
  expect(sub.closed).toBeTrue();
  expect(releases).toBe(1);
});
```

Để kiểm thử HTTP cụ thể, dùng `backend.expectOne(...).flush('unavailable',{status:503,statusText:'Service Unavailable'})`, assert UI failed và sau đó phát query mới; `backend.expectOne(...)` thứ hai phải xuất hiện. **Không** chỉ assert callback finalize chạy rồi kết luận màn hình có thể retry.

## 28. `finalize` và cờ loading khi có nhiều request kế tiếp

Một anti-pattern thường thấy:

```ts
// Sai ý tưởng khi có nhiều request nối tiếp và shared loading flag.
search$.pipe(
  switchMap(query => {
    loading.set(true);
    return api.search(query).pipe(
      finalize(() => loading.set(false)),
    );
  }),
).subscribe();
```

Với `switchMap`, khi input mới tới, inner cũ được unsubscribe và `finalize` của inner cũ chạy trong quá trình thay inner. Nếu những nơi khác cùng ghi `loading`, hoặc callback cleanup bất đồng bộ, một request cũ có thể làm UI hiển thị **không loading** dù request mới vẫn đang chạy.

**Cách thiết kế ổn định hơn:** mỗi lượt có `requestId` và state được cập nhật bởi owner; chỉ kết quả/cleanup **đúng lượt đang active** mới được xóa loading:

```ts
// Ví dụ nguyên tắc tại owner của request, không phải một app đầy đủ.
function finishIfCurrent(requestId: string): void {
  if (activeRequestId() !== requestId) return;
  loading.set(false);
}
```

Ở NgRx Store, reducer nên kiểm tra `status==='loading'`, `activeRequestId` và ngữ cảnh trước khi chấp nhận action result. `finalize` có thể phục vụ **giải phóng tài nguyên hoặc telemetry**; không dùng nó vô điều kiện để kết luận “lượt hiện hành đã thành công/thất bại”.

### Test cần xác minh **trạng thái trung gian**

Kịch bản: r1 loading → user gửi r2 → r1 finalize do cancel → r2 vẫn pending. Test assert `loading===true` **ngay sau khi r1 bị hủy** và `activeRequestId===r2`; chỉ sau success/failure của r2 trạng thái mới chuyển. Một test chỉ xem state cuối ở r2 ready có thể bỏ sót nhấp nháy loading hoặc sai transition.

## 29. Angular Signal `effect(onCleanup)`: teardown khi dependency đổi

Angular Signal `effect` cũng có cơ chế cleanup riêng. Nó **không phải** RxJS `finalize` hay `Subscription`, nhưng cùng nguyên tắc ownership: khi effect chạy lại vì dependency đổi hoặc bị destroy, tài nguyên tạo ở lần chạy trước phải được dọn.

```ts
// pulse-host.component.ts
import {
  Component,
  InjectionToken,
  effect,
  inject,
  signal,
} from '@angular/core';

export interface PulseClock {
  every(callback: () => void): () => void;
}
export const PULSE_CLOCK = new InjectionToken<PulseClock>('PULSE_CLOCK');

@Component({
  selector: 'app-pulse-host',
  standalone: true,
  template: `<span>{{ count() }}</span>`,
})
export class PulseHostComponent {
  private readonly clock = inject(PULSE_CLOCK);
  readonly enabled = signal(true);
  readonly count = signal(0);

  constructor() {
    effect(onCleanup => {
      if (!this.enabled()) return;

      const stop = this.clock.every(() => {
        this.count.update(v => v + 1);
      });

      // Khi enabled đổi hoặc component bị destroy, dọn lần chạy cũ.
      onCleanup(stop);
    });
  }
}
```

**Không đặt một `setInterval` trực tiếp trong `effect` mà bỏ qua `onCleanup`**: mỗi lần dependency thay đổi, effect có thể mở thêm timer mới. Cũng không sử dụng Angular `effect` để “đẩy” các Signal tính toán sang Signal khác nếu `computed` đã mô tả được quan hệ mà không cần side effect.

### Test Angular effect với fake clock

```ts
// pulse-host.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { PULSE_CLOCK, PulseHostComponent }
  from './pulse-host.component';
import type { PulseClock } from './pulse-host.component';

it('effect cleanup khi enabled đổi và khi component destroy', async () => {
  const ticks = new Set<() => void>();
  let starts = 0;
  let stops = 0;

  const clock: PulseClock = {
    every(callback) {
      starts++;
      ticks.add(callback);
      return () => {
        ticks.delete(callback);
        stops++;
      };
    },
  };

  TestBed.configureTestingModule({
    imports: [PulseHostComponent],
    providers: [{ provide: PULSE_CLOCK, useValue: clock }],
  });
  const fixture = TestBed.createComponent(PulseHostComponent);
  fixture.detectChanges();
  await fixture.whenStable();

  expect(starts).toBe(1);
  expect(stops).toBe(0);
  expect(ticks.size).toBe(1);

  for (const tick of [...ticks]) tick();
  expect(fixture.componentInstance.count()).toBe(1);

  fixture.componentInstance.enabled.set(false);
  fixture.detectChanges();
  await fixture.whenStable();
  expect(stops).toBe(1);
  expect(ticks.size).toBe(0);

  fixture.componentInstance.enabled.set(true);
  fixture.detectChanges();
  await fixture.whenStable();
  expect(starts).toBe(2);
  expect(ticks.size).toBe(1);

  fixture.destroy();
  expect(stops).toBe(2);
  expect(ticks.size).toBe(0);
});
```

**Tùy phiên bản Angular và test runner**, lịch chạy effect/change detection có thể cần cơ chế flush phù hợp. `fixture.detectChanges()` và `await fixture.whenStable()` là cách diễn đạt ý định test ở đây; nếu project dùng testing API khác, áp dụng đúng scheduler mà phiên bản đó hỗ trợ. Không thay bằng `setTimeout(100)` rồi suy đoán effect đã chạy.

### So sánh nhanh ba dạng cleanup

| Cơ chế | Đăng ký tài nguyên ở đâu? | Điểm cleanup |
| --- | --- | --- |
| RxJS Observable | Callback `new Observable(subscriber => ...)` | Hàm teardown do producer trả về. |
| RxJS pipeline | `finalize(callback)` | Khi subscription ở vị trí đó kết thúc. |
| Angular Signal effect | `effect(onCleanup => { onCleanup(fn); ... })` | Trước lần chạy lại và khi effect bị destroy. |

Đặt cleanup **đúng scope**. Một `effect` chỉ nên close socket nếu chính nó tạo socket riêng; nếu socket là root-shared resource, chỉ gỡ listener đã đăng ký.

## 30. NgRx Effects và SignalStore: không đồng nhất lifecycle với component

### NgRx Effects

`createEffect` được NgRx subscribe khi Effects được đăng ký. Một Effect cấp root có thể sống suốt vòng đời root application; việc user rời route **không nhất thiết** destroy Effect đó. Vì vậy các request dài hạn được khởi động từ action phải có **tín hiệu hủy theo nghiệp vụ** khi reset/logout/context đổi.

```ts
// Ví dụ ý tưởng một Effect có nguồn hủy riêng.
import { EMPTY, catchError, map, of, switchMap, takeUntil } from 'rxjs';
import { createEffect, ofType } from '@ngrx/effects';

const loadItems = createEffect(
  (actions$ = inject(Actions), api = inject(ItemsApi)) =>
    actions$.pipe(
      ofType(PageActions.loadRequested),
      switchMap(({ workspaceId, requestId }) =>
        api.load(workspaceId).pipe(
          takeUntil(actions$.pipe(
            ofType(PageActions.cleared, SessionActions.loggedOut),
          )),
          map(items => ApiActions.loadSucceeded({
            requestId, items,
          })),
          catchError(() => of(ApiActions.loadFailed({
            requestId, message: 'Tải lỗi',
          }))),
        ),
      ),
    ),
  { functional: true },
);
```

Đây là **pseudocode có API giả định** (`ItemsApi`/action groups chưa được định nghĩa trong bài), dùng để minh họa **vị trí hủy** trong pipeline. Với hệ thống thật, payload cần `workspaceId`/session generation và reducer guard để action result lỗi thời từ nguồn khác không ghi lại dữ liệu. Khi reset xảy ra, `takeUntil` làm inner complete mà **không phát một success giả**, còn action reset được reducer xử lý theo hợp đồng riêng.

**Lưu ý thứ tự:** `takeUntil` ở inner giúp dọn GET khi reset/logout. Nếu Effect chỉ `ofType(loadRequested)` mà không nghe tín hiệu hủy, một `switchMap` đơn lẻ chỉ hủy request cũ khi có **loadRequested mới**, không hủy khi user logout mà không tải gì nữa.

### SignalStore và `rxMethod`

Với `rxMethod`, pipeline RxJS có owner theo injection lifecycle của SignalStore và thường được dọn khi Store provider bị destroy. Nhưng nếu Store dùng `{providedIn:'root'}`, việc destroy một component chưa hủy root Store. Khi cần hủy bởi logout/session change, thiết kế **explicit cancel/invalidate intent** qua cùng luồng điều phối hoặc dùng resource ownership đúng scope.

**Test đúng:** đặt Store ở **component providers** rồi `fixture.destroy()` nếu hợp đồng là lifecycle view. Đối với root Store cần kiểm tra **action logout/cancel** thực sự unsubscribe HTTP; không chỉ test destroy một fixture có parent injector khác.

### Test boundary thay vì đếm global subscription mơ hồ

NgRx Effects có thể subscribe Actions dài hạn một cách **hợp lệ**. Một assertion “mọi subscription phải bằng 0 ngay sau khi user rời trang” là sai nếu subscriber root vẫn cần nhận các action về sau. Thay vào đó, assert **inner HTTP/subscription của workspace cũ bị hủy**, không nhầm với **outer Effects subscription** tiếp tục chạy có chủ đích.

## 31. Một luồng hoàn tất không nhất thiết hủy inner đang chạy ngay

Một điều dễ bỏ qua trong RxJS là `switchMap` có **outer** và **inner**:

- Khi **outer phát giá trị mới**, inner trước bị unsubscribe.
- Khi **outer complete**, `switchMap` thường **đợi inner hiện tại hoàn tất** rồi mới complete downstream.
- Khi **toàn bộ subscription được unsubscribe**, inner hiện tại cũng bị hủy.

### Marble test: outer complete nhưng inner vẫn được nhận

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('outer complete không tự cancel inner hiện hành', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const outer$ = hot('-a--|');  // a frame 1, outer complete frame 4.
    const inner$ = cold('------x|'); // x sau 6 frames, complete sau 7.
    const result$ = outer$.pipe(switchMap(() => inner$));

    expectObservable(result$).toBe('-------x|');
    expectSubscriptions(inner$.subscriptions).toBe('-^------!');
  });
});
```

Tại frame 4, outer complete nhưng inner vẫn đang chờ; `x` được phát ở frame 7, inner complete frame 8 và lúc ấy output mới complete. Nếu ứng dụng cần “logout ngay lập tức ngừng request”, đừng chỉ complete stream trigger; cần **cancel hoặc unsubscribe** đúng subscription.

### `takeWhile` có cùng bẫy kiểm thử: chờ emission tiếp theo

`source$.pipe(takeWhile(() => componentAlive))` chỉ đánh giá predicate **khi source phát giá trị**. Nếu component bị destroy và source không phát thêm gì, subscription có thể còn sống. `takeUntilDestroyed`/`takeUntil(destroy$)` chủ động hủy bằng tín hiệu lifecycle, không phải đợi source tự phát tiếp. Hãy test với nguồn pending/`NEVER` chứ không chỉ với nguồn phát đều như interval.

## 32. Phương pháp tìm leak không phụ thuộc đo heap

**Đo heap trước/sau 100 lần mở màn hình** có thể hữu ích khi điều tra production nhưng thường là test tự động không ổn định: garbage collector, JIT, cache và nhiều tài nguyên nền khiến ngưỡng memory khó dự đoán. Trước tiên, hãy kiểm thử bằng **resource counters và lifecycle boundary**.

### Bảng chứng cứ theo tài nguyên

| Nguồn | Chứng cứ tạo | Chứng cứ dọn |
| --- | --- | --- |
| DOM event | `addEventListener` được gọi và callback nhận event. | `removeEventListener` được gọi với **cùng callback**; event sau hủy không còn xử lý. |
| Timer | Callback nằm trong fake clock/interval được mở. | Callback được loại khỏi fake clock hoặc `clearInterval` nhận đúng ID. |
| WebSocket owned | Factory tạo kết nối, listener gắn vào. | `unlisten` và `close` gọi một lần. |
| WebSocket shared | Consumer đăng ký listener riêng. | Chỉ gỡ listener consumer; **không close** socket dùng chung. |
| Cold Observable | Subscribe count tăng cho mỗi observer. | Teardown count tăng tương ứng khi mỗi subscription đóng. |
| Multicasted Observable | Upstream subscribe một lần dù nhiều consumer. | `refCount` giảm; upstream dừng khi consumer cuối rời, theo cấu hình. |
| HTTP GET | `HttpTestingController.expectOne(...)` tìm đúng request. | `TestRequest.cancelled` là true khi đổi query/destroy view. |
| `takeUntilDestroyed` | Source được subscribe trong component/service owner. | `fixture.destroy()` làm cleanup/`finalize` chạy. |
| `AsyncPipe` | Ngay sau render nhánh có pipe, upstream subscribe. | Ẩn nhánh/destroy view làm upstream unsubscribe. |
| `toSignal` | Source subscribe khi tạo Signal. | Destroy injection context làm subscription tự cleanup theo mặc định. |
| NgRx Effect | Outer Effects lắng nghe Actions đúng scope. | **Inner** request cũ dừng theo cancel/logout; outer còn sống nếu root Effect còn cần. |
| Angular `effect(onCleanup)` | Mỗi lần effect chạy tạo resource khi điều kiện đúng. | Callback dọn chạy trước rerun hoặc khi effect bị destroy. |

### Test leak theo chu kỳ mount/unmount

```ts
// Ý tưởng áp dụng cho component test có test resource counter.
// Mỗi fixture tạo instance mới và phải cleanup khi destroy.
for (let i = 0; i < 5; i++) {
  const fixture = TestBed.createComponent(FeedHostComponent);
  // Tại đây test có thể assert activeSubscriptions===1.
  fixture.destroy();
  // Ngay sau destroy phải activeSubscriptions===0.
}
```

Đây là **test pattern**, không phải test self-contained vì cần `FeedHostComponent` và provider fake ở phần 22. Dùng một fake có `active++` khi subscribe và `active--` trong teardown, rồi assert không còn nguồn active **sau mỗi chu kỳ**, không chỉ sau vòng lặp cuối.

**Điểm phân biệt:** listener count giảm về 0 có ý nghĩa khi bạn sở hữu tất cả listeners đang kiểm tra. Với nguồn chia sẻ có listener nền hợp lệ, hãy đo **chênh lệch do component tạo** thay vì đòi tất cả listeners toàn ứng dụng bằng 0.

## 33. Teardown do toán tử `take(1)`, `firstValueFrom` và nguồn đồng bộ

Không chỉ consumer gọi `unsubscribe` mới dọn resource. Nhiều toán tử có thể tự hủy upstream khi đạt điều kiện:

- `take(1)`: nhận một emission rồi complete downstream và dừng upstream.
- `firstValueFrom(source$)`: resolve Promise bằng giá trị đầu tiên và dừng subscription khi nhận giá trị ấy.
- `takeUntil(notifier$)`: notifier next làm source dừng.
- `switchMap`: thay inner trước bằng inner mới.

### Test source phát đồng bộ nhiều giá trị

```ts
// take-one-cleanup.spec.ts
import { Observable, take } from 'rxjs';

it('take(1) đóng nguồn sau giá trị đầu, vẫn chạy teardown', () => {
  const seen: number[] = [];
  let releases = 0;

  const source$ = new Observable<number>(subscriber => {
    subscriber.next(1);
    subscriber.next(2);
    subscriber.next(3);
    return () => { releases++; };
  });

  const sub = source$.pipe(take(1)).subscribe(v => seen.push(v));
  expect(seen).toEqual([1]);
  expect(sub.closed).toBeTrue();
  expect(releases).toBe(1);
});
```

**Lưu ý:** ở nguồn đồng bộ, producer vẫn có thể **gọi** `subscriber.next(2)` sau khi downstream đã đóng, nhưng notification sẽ không được nhận. Nếu mỗi lần tạo một giá trị là tác vụ nặng, producer có thể kiểm tra `subscriber.closed` trước mỗi bước để dừng việc tính toán. Teardown không thể quay ngược thời gian xóa các side effects đã xảy ra trước khi unsubscribe.

### `firstValueFrom` có thể treo nếu không có giá trị

`firstValueFrom(NEVER)` không có emission để resolve và nguồn cũng không complete; một Promise đang chờ có thể tồn tại rất lâu. Dùng `timeout`/`takeUntil` hoặc thiết kế nguồn hữu hạn nếu contract đòi timeout/cancellation. Test không nên tạo một Promise never-resolving rồi await nó. `lastValueFrom` còn cần source **complete** để trả giá trị cuối cùng.

**Bài học kiểm thử:** ngoài `unsubscribe` thủ công, cần có case cleanup **do toán tử tự kết thúc upstream**. Nếu code tự tạo Observable với timer/listener nhưng không trả teardown, `take(1)` có thể giúp observer dừng nhận emissions nhưng không giải phóng tài nguyên thực.

## 34. `retry` và `repeat` có thể tạo nhiều lần setup/teardown hợp lệ

Một lỗi kiểm thử thường gặp là assert “resource chỉ được mở một lần” trong pipeline có `retry`. Về ngữ nghĩa, `retry` có thể **subscribe lại nguồn** sau error, tức mỗi attempt có một vòng setup/teardown riêng.

```ts
// retry-cleanup.spec.ts
import { Observable, retry } from 'rxjs';

it('retry hai lần tạo ba nguồn, mỗi nguồn đều được cleanup', () => {
  let attempts = 0;
  let releases = 0;
  const values: string[] = [];

  const source$ = new Observable<string>(subscriber => {
    attempts++;
    if (attempts < 3) {
      subscriber.error(new Error('transient'));
    } else {
      subscriber.next('ready');
      subscriber.complete();
    }
    return () => { releases++; };
  });

  source$.pipe(
    retry({ count: 2 }),
  ).subscribe({
    next: value => values.push(value),
    error: () => fail('Không được lỗi sau hai retry'),
  });

  expect(attempts).toBe(3);
  expect(releases).toBe(3);
  expect(values).toEqual(['ready']);
});
```

**Cách đọc:** request logic có thể là một intent duy nhất nhưng có ba attempts. Mỗi HTTP subscription mới cần giải phóng attempt cũ khi nó error hoặc complete. `releases===3` là **đúng**, không phải leak hay “dọn quá nhiều”.

### Retry timer cũng phải được hủy

Nếu `retry({delay: (...) => timer(...)})` đang trong thời gian backoff mà user đổi query hoặc logout, toàn subscription phải được unsubscribe để **không mở attempt mới sau khi owner đã rời**. Kiểm thử bằng TestScheduler: đặt cancel ở giữa delay, assert source subscriptions không xuất hiện thêm một `^` sau cancel.

### `repeat` không phải “giữ một subscription mãi”

`repeat` có thể resubscribe sau source complete, tạo nhiều vòng acquire/release. Nếu source là timer/socket, phải xác định việc mở lại ấy có nằm trong workflow hợp lệ và có stop signal hay không. Tránh dùng `repeat()` vô hạn khi user không còn ở trang, rồi hy vọng `finalize` của source tự làm toàn pipeline dừng.

### Không đếm `unsubscribe()` trên API ngoài thay cho resource release

Một subscription có thể tự complete và chạy teardown mà test không hề gọi `sub.unsubscribe()` thủ công. Test đúng nên đếm **cleanup callback**, subscription logs hoặc resource handle được đóng, không chỉ đếm số lần code của bạn gọi một method unsubscribe.

## 35. Hai mươi hai lỗi thường gặp khi kiểm thử dọn dẹp

### Lỗi 1: Chỉ assert values, không assert subscription

Ba giá trị đầu có thể giống nhau dù nguồn vẫn giữ timer/listener. Dùng `expectSubscriptions` và resource counter.

### Lỗi 2: Coi `unsubscribe` là `complete`

Observer `complete` không chạy khi người dùng hủy subscription. Dùng `finalize` hoặc teardown, không chỉ `tap({complete})`.

### Lỗi 3: Có `finalize` nhưng không gọi `clearInterval`/`removeEventListener`

Callback log “finished” không đồng nghĩa tài nguyên thật đã được dọn. Test đúng API release.

### Lỗi 4: `removeEventListener` bằng arrow function mới

Handler reference khác với lúc đăng ký, listener cũ vẫn sống. Test cùng callback identity.

### Lỗi 5: Chỉ gọi `destroy$.complete()` với `takeUntil`

Notifier complete mà không next sẽ không làm `takeUntil` dừng source. Cần next trước complete hoặc dùng `takeUntilDestroyed`.

### Lỗi 6: Test với nguồn complete quá nhanh

`of(1)` tự complete nên không chứng minh cleanup khi view bị destroy **giữa một request pending**. Dùng `NEVER`, Subject có kiểm soát hoặc HTTP request chưa flush.

### Lỗi 7: Dùng `setTimeout` thật để xác minh unsubscribe

Test vừa chậm vừa dễ flake. Dùng `TestScheduler`, fake clock hoặc HTTP testing backend.

### Lỗi 8: Kiểm tra `takeUntilDestroyed` trên service root rồi destroy component

Destroy component không chắc dọn subscription của root service. Đặt owner ở đúng injector hoặc tạo explicit cancel policy.

### Lỗi 9: Gọi `takeUntilDestroyed()` không tham số ngoài injection context

Method chạy sau constructor có thể không còn injection context. Truyền `DestroyRef` đã inject.

### Lỗi 10: Tạo `toSignal` nhiều lần

Mỗi lần gọi có thể mở subscription mới. Khởi tạo Signal một lần ở scope đúng và reuse.

### Lỗi 11: Bật `manualCleanup:true` mà không có điều kiện dừng

Subscription không tự gắn vào DestroyRef; stream vô hạn có thể tồn tại lâu hơn view. Xác định owner hoặc để mặc định cleanup.

### Lỗi 12: Template dùng `AsyncPipe` còn class tự subscribe cùng HTTP

Observable lạnh có thể gửi hai request. Test số subscription/GET để phát hiện.

### Lỗi 13: Ẩn panel nhưng chỉ test destroy cả component

`AsyncPipe` trong embedded view phải unsubscribe khi `@if` bỏ nhánh, dù component cha còn sống. Test đúng boundary của view.

### Lỗi 14: `switchMap` nhận kết quả mới nhưng inner cũ không dọn

Nếu inner là custom Observable thiếu teardown, downstream có thể đúng mà interval cũ còn chạy. Test subscription logs và resource callback.

### Lỗi 15: Outer complete được hiểu là inner bị hủy

`switchMap` thường chờ inner active hoàn tất khi outer complete. Muốn dừng ngay cần unsubscribe/cancel đúng subscription.

### Lỗi 16: `shareReplay` trên stream vô hạn không xét `refCount`

Consumer cuối rời nhưng upstream vẫn có thể chạy. Đo count upstream, không chỉ count consumer.

### Lỗi 17: Đóng socket chia sẻ khi một consumer rời

Giải phóng quá mức cũng là bug. Socket owned có thể close; socket borrowed chỉ gỡ listener consumer.

### Lỗi 18: Chỉ kiểm tra `finalizeCount===1` cho pipeline có retry

Retry có nhiều nguồn con, teardown mỗi attempt là hợp lệ. Test count theo **số setup/attempt**.

### Lỗi 19: Unsubscribe từ Promise rồi cho rằng network đã abort

`from(promise)` không đảo ngược Promise đã khởi động. Dùng abort-capable API, truyền signal, assert signal được abort.

### Lỗi 20: Xem `TestRequest.cancelled` như bằng chứng server rollback

Nó chỉ phản ánh client transport trong Angular testing backend. Server mutation cần idempotency và hợp đồng xác nhận/rollback riêng.

### Lỗi 21: Một `finalize` cũ tắt cờ loading của request mới

Cleanup của r1 không được thay state của r2. Kiểm tra request ID/owner ở điểm commit và test state giữa hai response.

### Lỗi 22: Dùng ngưỡng heap duy nhất làm test chống memory leak

Heap phụ thuộc GC/JIT/cache, dễ flake. Ưu tiên counter listener, timer, subscription, HTTP, rồi mới dùng heap profiling để điều tra thực tế.

## 36. Bài tập thực hành: chứng minh cleanup ở đúng boundary

**Bối cảnh chung:** màn hình Angular có thanh tìm kiếm và danh sách tài liệu từ API. Người dùng có thể mở/đóng panel, đổi query, rời route hoặc đăng xuất. Một service có thể giữ WebSocket để cập nhật bản tin mới. Tất cả tình huống dưới đây **độc lập**, không cộng dồn subscription count, request ID hoặc số lần cleanup của tình huống này sang tình huống khác.

### Tình huống A — Một nguồn tùy chỉnh quên teardown

```ts
const stream$ = new Observable<number>(subscriber => {
  const id = setInterval(() => subscriber.next(1), 1000);
  // Quên return () => clearInterval(id).
});
```

**Nhiệm vụ:** giải thích vì sao observer có thể không nhận `next` sau `unsubscribe()` nhưng timer vẫn sống. Viết lại producer trả cleanup. Test với `RepeatingClock` fake ở phần 16, assert clock không còn callback sau unsubscribe và teardown được gọi đúng một lần.

### Tình huống B — Notifier chỉ complete

```ts
const destroy$ = new Subject<void>();
const data$ = source$.pipe(takeUntil(destroy$));

// Trong ngOnDestroy:
destroy$.complete();
```

**Nhiệm vụ:** dùng `TestScheduler` chứng minh notifier complete mà không next **không hủy** source. Sửa thành `destroy$.next(); destroy$.complete();` hoặc chuyển sang `takeUntilDestroyed`; kiểm tra subscription upstream kết thúc đúng frame hủy.

### Tình huống C — Hai request tìm kiếm

1. Frame 1: input `angular` tạo inner a, nguồn a có thể emit tại frame 11.
2. Frame 8: input `rxjs` tạo inner b, nguồn b emit tại frame 10.
3. Outer stream complete tại frame 19.

**Nhiệm vụ:** viết marble cho `switchMap`: inner a unsubscribe tại frame 8, inner b complete tại frame 11, output chỉ nhận b tại frame 10 và complete frame 19. Dùng **cả** `expectObservable` và `expectSubscriptions`.

### Tình huống D — Component bị destroy khi HTTP đang pending

1. Component đã render template với `results$ | async`.
2. GET r1 được gửi và chưa có response.
3. `fixture.destroy()` trước khi `flush`.

**Nhiệm vụ:** dùng `HttpTestingController.expectOne` lấy `TestRequest` và assert `cancelled===true` sau destroy. Giải thích vì sao không `flush` một request đã canceled và vì sao điều này không chứng minh server rollback.

### Tình huống E — Một panel ẩn nhưng component cha vẫn sống

Component dùng:

```html
@if (showDetails) {
  <p>{{ details$ | async }}</p>
}
```

**Nhiệm vụ:** nguồn là Observable fake có `subscribeCount`/`releaseCount`. Render khi `showDetails=true`, đổi false rồi gọi `fixture.detectChanges()`. Assert `releaseCount===1` khi panel ẩn, **không cần chờ destroy component cha**.

### Tình huống F — Shared socket và hai consumer

Consumer A và B cùng nghe một WebSocket do root service sở hữu.

1. A subscribe.
2. B subscribe.
3. A rời view.
4. B tiếp tục nhận message.
5. B rời view.

**Nhiệm vụ:** với nguồn shared, teardown của A chỉ gỡ listener A; socket không close ở bước 3. Nếu upstream được quản lý bằng `shareReplay({bufferSize:1,refCount:true})`, upstream có thể được unsubscribe khi subscriber cuối rời (bước 5). So sánh với một socket riêng do A tự tạo, khi ấy A phải close.

### Tình huống G — `shareReplay` không có `refCount`

Một service root dùng:

```ts
const cached$ = interval(1000).pipe(
  shareReplay({ bufferSize: 1, refCount: false }),
);
```

**Nhiệm vụ:** mở hai subscriptions, hủy cả hai, đo upstream teardown. Vì sao upstream có thể tiếp tục chạy? Thiết kế lại theo scope/cache lifetime phù hợp và test release khi consumer cuối rời. Không kết luận `refCount:false` luôn sai nếu source là GET hữu hạn được chủ động cache.

### Tình huống H — HTTP retry trong khi user đã logout

1. GET đầu nhận 503.
2. `retry({count:2,delay:...})` đang chờ trước attempt thứ hai.
3. User logout.

**Nhiệm vụ:** dùng `TestScheduler` để phát cancel **giữa backoff**, assert không có HTTP attempt nào được subscribe sau thời điểm logout. Dùng một logical request ID xuyên các attempts, rồi nêu lý do request ID không tự hủy timer.

### Tình huống I — Angular `effect` mở interval mỗi lần dependency đổi

```ts
effect(() => {
  if (!enabled()) return;
  setInterval(() => updateCounter(), 1000);
});
```

**Nhiệm vụ:** thêm `onCleanup` để dừng interval trước lần chạy kế tiếp và khi component bị destroy. Test với clock giả khi `enabled=true → false → true → destroy`. Assert ở mỗi bước số callback đang hoạt động lần lượt **1 → 0 → 1 → 0**.

### Tình huống J — `finalize` của r1 làm tắt spinner r2

1. r1 bắt đầu, loading true.
2. Người dùng gửi r2; r1 bị unsubscribe.
3. `finalize` của r1 gọi `loading.set(false)`.
4. GET r2 còn pending.

**Nhiệm vụ:** assert loading của r2 vẫn true ở bước 4, chỉ kết quả hợp lệ của r2 mới kết thúc loading. Dùng `activeRequestId`/context guard trong reducer hoặc owner method; không dùng callback cleanup của r1 để thay state của r2 vô điều kiện.

### Tự đối chiếu

| Ca | Điều cần chứng minh |
| --- | --- |
| A | Teardown thực sự `clearInterval`; không còn callback dù subscription đã đóng. |
| B | Notifier phải phát next; complete riêng nó không làm `takeUntil` unsubscribe. |
| C | Inner a `-^------!`, inner b `--------^--!`; kết quả `----------y--------|`. |
| D | HTTP canceled ở client khi destroy; không suy ra rollback ở server. |
| E | Embedded view ẩn → `AsyncPipe` unsubscribe dù component cha vẫn sống. |
| F | Unsubscribe consumer không close shared socket; owner socket quyết định khi nào close. |
| G | `refCount:false` có thể giữ upstream vô hạn; `refCount:true` theo số subscriber. |
| H | Cancel trong backoff ngăn attempt tiếp theo; retry budget hữu hạn. |
| I | Fake-clock callbacks: `1 → 0 → 1 → 0`; cleanup trước rerun/destroy. |
| J | Cleanup r1 không thể thay trạng thái request r2 nếu owner/ID khác. |

**Không dùng wall-clock sleep** cho bất kỳ tình huống nào; mỗi case có thể test bằng clock fake, TestScheduler hoặc HttpTestingController.

## 37. Checklist kiểm thử teardown trước khi merge

1. **Xác định owner:** resource do component, route, service root, NgRx Effect hay connection pool sở hữu?
2. **Biết lifecycle thật:** nguồn complete tự nhiên, chạy đến error hay chỉ dừng khi unsubscribe?
3. **Observable tùy chỉnh trả teardown:** listener/timer/socket/AbortController có hành động release cụ thể.
4. **Giữ callback identity:** `removeEventListener` dùng đúng function đã đăng ký.
5. **Không phụ thuộc `complete` để bắt unsubscribe:** test `finalize`/teardown riêng.
6. **Test đủ ba nhánh đóng:** success/complete, error và unsubscribe thủ công.
7. **Test cả source đồng bộ:** complete trước khi producer return teardown vẫn dọn đúng.
8. **Gọi unsubscribe lặp vẫn an toàn:** cleanup không chạy lại ngoài ý muốn.
9. **Test subscription marbles:** `^`, `!` ở đúng frame, không chỉ assert values.
10. **Notifier `takeUntil` phải next:** không nhầm việc notifier chỉ complete là tín hiệu hủy.
11. **`switchMap` có assertion inner cũ:** source cũ unsubscribe khi input mới tới.
12. **Outer complete không bị nhầm với cancel:** test inner pending nếu workflow có yêu cầu dừng ngay.
13. **Clock ảo hoặc fake clock:** không chờ `setTimeout` thật trong unit test.
14. **`Subscription.add` đúng owner:** parent bị hủy thì child/callback dọn một lần.
15. **Socket owned/shared được phân biệt:** không đóng tài nguyên của consumer khác.
16. **`shareReplay` có policy `refCount`/cache:** test upstream release khi consumer cuối rời.
17. **Promise/fetch có cancellation phù hợp:** nếu yêu cầu abort, kiểm tra đúng `AbortSignal`.
18. **`takeUntilDestroyed` gắn đúng DestroyRef:** root service khác component service.
19. **`AsyncPipe` được test ở boundary embedded view:** ẩn nhánh có thể unsubscribe trước destroy component.
20. **`toSignal` tạo một lần:** hiểu subscription tức thời và `manualCleanup`.
21. **Angular `effect(onCleanup)` dọn trước rerun:** test dependency bật/tắt và destroy.
22. **HttpTestingController kiểm tra `cancelled`:** dọn GET pending khi chuyển query/destroy; không flush request đã hủy.
23. **Effect root có tín hiệu cancel nghiệp vụ:** logout/clear/context change dừng inner request, outer Effects có thể tiếp tục lắng nghe Actions.
24. **Retry/repeat đếm theo attempts:** cleanup mỗi lượt là hợp lệ; hủy trong backoff ngăn lượt mới.
25. **Loading/error guard theo ID:** `finalize` của request cũ không ghi đè state của request mới.
26. **Test leak nhiều chu kỳ:** mount/unmount vài lần, assert active resources về baseline sau từng chu kỳ.
27. **Không dựa duy nhất vào heap:** resource counters và lifecycle evidence đáng tin cậy hơn trong unit/CI.
28. **Không nhầm client cancel với server rollback:** backend mutation cần idempotency/version contract.
29. **Không để timer/subject của test còn sống:** test tự dọn fake resource và verify HTTP.
30. **Căn đúng phiên bản:** đối chiếu RxJS TestScheduler, Angular `takeUntilDestroyed`, `AsyncPipe` và `toSignal` với dependencies thực của dự án.

## 38. Tổng kết

**Một Observable dừng phát giá trị không tự chứng minh tài nguyên của nó đã được giải phóng.** Kiểm thử teardown phải chứng minh **lúc nào subscription đóng, callback cleanup nào chạy và handle thực sự được dọn**:

- `complete`, `error` và `unsubscribe` đều kết thúc subscription, nhưng **unsubscribe không gửi complete notification** cho observer.
- Hàm teardown trả về từ `new Observable(...)` và `finalize` là hai nơi quan trọng để dọn/quan sát resource lifecycle.
- `TestScheduler.run` với `expectSubscriptions` cho phép kiểm tra đúng frame subscribe/unsubscribe; `expectObservable` riêng lẻ chỉ kiểm tra emissions.
- `switchMap` hủy inner cũ khi input mới đến; `takeUntil` cần notifier phát giá trị; `retry` có thể tạo nhiều lượt setup/teardown hợp lệ.
- `shareReplay` có thể duy trì upstream sau khi một consumer rời; `refCount` và ownership quyết định thời điểm dọn.
- `takeUntilDestroyed`, `AsyncPipe`, `toSignal` và Angular Signal `effect(onCleanup)` có các scope và thời điểm cleanup khác nhau; test cần destroy **đúng owner**.
- `HttpTestingController` cho biết GET phía client đã bị hủy, không chứng minh server rollback.
- Với NgRx Effects/SignalStore cấp root, cancel phải có nghĩa nghiệp vụ khi logout/context đổi; không chỉ dựa vào việc component khác bị destroy.
- Các test đáng tin cậy dùng **timeline ảo, fake handle, resource count và HTTP flush có chủ đích**, không dựa vào sleep ngẫu nhiên hoặc ngưỡng heap duy nhất.

### Tài liệu chính thức để tra cứu theo phiên bản sử dụng

- [RxJS — Observable và teardown](https://rxjs.dev/guide/observable).
- [RxJS — Subscription](https://rxjs.dev/guide/subscription).
- [RxJS — Marble testing / TestScheduler](https://rxjs.dev/guide/testing/marble-testing).
- [RxJS — `finalize`](https://rxjs.dev/api/operators/finalize).
- [RxJS — `takeUntil`](https://rxjs.dev/api/operators/takeUntil).
- [RxJS — `switchMap`](https://rxjs.dev/api/operators/switchMap).
- [RxJS — `shareReplay`](https://rxjs.dev/api/operators/shareReplay).
- [RxJS — `using`](https://rxjs.dev/api/index/function/using).
- [Angular — `takeUntilDestroyed`](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed).
- [Angular — `toSignal`](https://angular.dev/api/core/rxjs-interop/toSignal).
- [Angular — `AsyncPipe`](https://angular.dev/api/common/AsyncPipe).
- [Angular — Signal effect và cleanup](https://angular.dev/guide/signals).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).
- [NgRx — Effects và vòng đời async](https://ngrx.io/guide/effects).

**Nguyên tắc cuối:** với mỗi listener, timer, socket, request hay subscription, hãy chỉ ra **ai đã mở nó, điều kiện nào buộc nó phải dừng và assertion nào chứng minh việc dừng thực sự xảy ra**. Khi các câu trả lời ấy rõ ràng và có test tái hiện, code Angular reactive mới vừa đúng dữ liệu vừa không giữ tài nguyên thừa sau khi người dùng đổi ngữ cảnh hoặc rời màn hình.
