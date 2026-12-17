# Mô hình hóa hot source và cold source trong test

Trong Angular, một trang tìm kiếm nhận chữ gõ từ form, gửi HTTP theo từ khóa rồi hiển thị kết quả. Người dùng gõ `A`, sau đó nhanh chóng gõ `B`. Test phải chứng minh **kết quả của yêu cầu A bị hủy** và chỉ kết quả B được hiển thị. Nếu dùng những `setTimeout` thật rồi “đợi khoảng nửa giây”, test có thể chậm, không ổn định và bỏ sót race condition. Nếu dựng sai nguồn thử nghiệm thành cold Observable trong khi thực tế nó là một luồng sự kiện đang phát chung, test còn có thể cho kết luận sai về thời điểm.

**RxJS TestScheduler** cho phép mô hình hóa các luồng bằng **virtual time** và cú pháp *marble*: cùng một test mô tả sự kiện, việc subscribe/unsubscribe, kết quả của toán tử và vị trí lỗi/completion. Nhưng muốn dùng TestScheduler đúng, phải phân biệt **hot source** và **cold source**:

- **Cold:** mỗi subscription bắt đầu một quá trình phát riêng từ đầu; timeline tương đối với lúc subscribe.
- **Hot:** producer/timeline tồn tại hoặc phát độc lập với từng subscription; người đến muộn có thể bỏ lỡ các sự kiện đã qua, trừ khi nguồn có cơ chế replay.

Bài thuộc chương **Kiểm thử RxJS** của module `ANGULAR_REACTIVE_PROGRAMMING`, nơi học cách tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Nội dung tập trung vào **“Mô hình hóa hot source và cold source trong test”**, đặc biệt là tác động của thời điểm subscription đối với `switchMap`, `takeUntil`, `shareReplay`, form events, Router, NgRx Actions và HTTP.

**Sau bài học, bạn sẽ có thể:**

- Giải thích producer, subscription, hot/cold và replay bằng sơ đồ thời gian.
- Viết test với `TestScheduler.run`, `cold`, `hot`, `expectObservable` và `expectSubscriptions`.
- Dùng `^`, `!`, `-`, `a`, `|`, `#` và `(...)` đúng ngữ nghĩa, không nhầm subscription diagram với source diagram.
- Mô hình người đăng ký muộn, nhiều subscriber, multicast và replay.
- Kiểm tra hủy request cũ với `switchMap`, dừng theo notifier với `takeUntil`, thời gian chờ với `debounceTime`.
- Kết hợp marble test với `HttpTestingController` mà không trộn lẫn hai cơ chế điều khiển thời gian.
- Nhận biết giới hạn của virtual time với Promise, browser events, scheduler và dữ liệu mutable.
- Viết test đủ chính xác để tìm lỗi về vòng đời, thay vì chỉ kiểm cuối cùng nhận được một giá trị.

## 1. Hot và cold là đặc tính của producer khi có subscriber

Hãy quan sát hai người nghe A và B:

```text
COLD: mỗi người đăng ký có phiên phát của riêng mình

Thời điểm tuyệt đối:  0 1 2 3 4 5 6 7 8 9
A subscribe           ^
A nhìn thấy:            --a-b-|
B subscribe                 ^
B nhìn thấy:                --a-b-|

HOT: một nguồn phát trên cùng một trục thời gian

Thời điểm tuyệt đối:  0 1 2 3 4 5 6 7 8 9
Producer:              --a-b--c-|
A subscribe           ^
A nhìn thấy:           --a-b--c-|
B subscribe              ^
B nhìn thấy:                 b--c-|
                              
B không nhận lại 'a' nếu nguồn không replay.
```

Các ví dụ thường gặp:

| Nguồn | Thường thuộc loại nào? | Điểm cần biết |
|---|---|---|
| `of(1, 2, 3)` | Cold | Chạy chuỗi phát lại khi mỗi người subscribe |
| `defer(() => makeRequest())` | Cold | Factory chạy theo subscription |
| `interval(1000)` | Cold mặc định | Mỗi subscription lập chu kỳ riêng theo scheduler |
| `HttpClient.get(...)` | Cold mặc định | Mỗi subscription thường gửi HTTP request riêng |
| `Subject` phát từ event handler | Hot | Nhiều subscriber cùng nhận lần `next` tương lai |
| DOM `fromEvent(button, 'click')` | Nguồn sự kiện hot theo thời gian thực | Mỗi subscriber gắn listener, nhưng click đã xảy ra không được tạo lại |
| `BehaviorSubject` | Hot + phát giá trị hiện tại cho subscriber mới | Không giống Subject thường |
| `ReplaySubject(1)` | Hot + replay tối đa một giá trị được lưu | Có bộ nhớ lịch sử |
| `store.select(...)` | State stream chia sẻ, cung cấp state hiện tại | Không coi như Subject không replay |
| `Actions` của NgRx Effects | Hot event stream | Action trước khi Effect subscribe không được phát lại tùy ý |

**Điểm tinh tế:** “hot” không có nghĩa “luôn phát dù không ai nghe” hoặc “không thể replay”. `share`, `shareReplay`, `BehaviorSubject` và `ReplaySubject` có hành vi kết nối/giữ bộ nhớ khác nhau. Phân loại hot/cold giúp dự đoán **subscription ảnh hưởng thời điểm và số lần producer được chạy như thế nào**; muốn biết subscriber muộn nhận gì còn phải biết **replay/buffering**.

### 1.1. Thời gian logic khác thời gian thực

Nếu test nói sự kiện `a` ở frame 2, `b` ở frame 4, những con số đó thuộc **virtual scheduler**, không phải 2 hoặc 4 giây chờ thật. Trong `TestScheduler.run`, mỗi ký tự `-` ứng với một frame ảo, thường được diễn giải là **1 ms ảo**. Mọi toán tử dùng scheduler phù hợp được điều khiển trong cùng trục thời gian.

Không dùng test “chờ 100 ms thật” để xác minh một cuộc đua có thể diễn ra trong vài frame ảo.

## 2. Subscription là chìa khóa để đọc marble đúng

Một Observable có thể được định nghĩa ở thời điểm lập trình, nhưng **không có nghĩa công việc đã chạy**.

```ts
import { defer, of } from 'rxjs';

let calls = 0;

const cold$ = defer(() => {
  calls += 1;
  return of('loaded');
});

console.log(calls); // 0, chưa subscribe.

cold$.subscribe();
console.log(calls); // 1

cold$.subscribe();
console.log(calls); // 2: hai subscription, hai factory calls.
```

Đây là cold producer: mỗi người đăng ký kích hoạt factory.

So với Subject:

```ts
import { Subject } from 'rxjs';

const events = new Subject<string>();

events.next('before');

events.subscribe(value => console.log('A', value));
events.next('after');

// In A after; không in A before.
```

`events.next('before')` đã xảy ra **trước** subscription A. Test nào phát lại `before` cho A thì đã mô hình sai dạng Subject thường.

### 2.1. Có bao nhiêu subscription quan trọng?

Với HTTP cold:

```ts
const request$ = http.get('/api/products/P01');

request$.subscribe(); // Thường gửi request HTTP thứ nhất.
request$.subscribe(); // Thường gửi request HTTP thứ hai.
```

Với `shareReplay`, hai subscriber có thể dùng chung một upstream request trong một thời gian nhất định. Vì vậy test **không chỉ kiểm những giá trị A/B nhận**, mà còn phải kiểm **producer được subscribe bao nhiêu lần và bị hủy lúc nào**.

### 2.2. Cần phân biệt ba hành động

- **Subscribe:** observer bắt đầu nhận notifications từ Observable.
- **Complete:** source kết thúc bình thường, không phát tiếp.
- **Unsubscribe:** consumer chủ động rời subscription; source **không bắt buộc** phát complete đến observer.

Trong test `switchMap`, inner Observable A thường bị **unsubscribe**, không phải “A complete thành công”. Một bài kiểm thử chỉ assert output B mà không assert subscription của A đã kết thúc sớm có thể bỏ sót lỗi hủy yêu cầu.

## 3. Thiết lập TestScheduler và chế độ `run`

Trong RxJS, import:

```ts
import { TestScheduler } from 'rxjs/testing';
```

Tạo TestScheduler dùng matcher của Jasmine/Jest. Ví dụ dưới đây dùng Jasmine:

```ts
import { TestScheduler } from 'rxjs/testing';

describe('marble basics', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('mô tả một cold Observable', () => {
    scheduler.run(({ cold, expectObservable }) => {
      const values = { a: 10, b: 20 };
      const source$ = cold('--a-b-|', values);

      expectObservable(source$)
        .toBe('--a-b-|', values);
    });
  });
});
```

### 3.1. Helpers trong `run`

```ts
scheduler.run(({
  cold,
  hot,
  expectObservable,
  expectSubscriptions,
  time,
  flush
}) => {
  // Khai báo source, operator, lịch subscription và kỳ vọng.
});
```

| Helper | Vai trò |
|---|---|
| `cold(marbles, values, error?)` | Tạo nguồn mà emissions tính từ mỗi subscription |
| `hot(marbles, values, error?)` | Tạo nguồn có một timeline chung theo virtual frame |
| `expectObservable(stream, subscriptionMarbles?)` | Lập lịch subscribe/unsubscribe rồi so notifications |
| `expectSubscriptions(source.subscriptions)` | So thời điểm upstream được subscribe/unsubscribe |
| `time(marbles)` | Chuyển khoảng thời gian minh họa ra virtual frames |
| `flush()` | Chạy các công việc scheduler đang xếp hàng đến điểm flush |
| `scheduler.run(callback)` | Gắn các helpers vào một môi trường virtual time ổn định |

**Khuyến nghị:** với test marble hiện đại, dùng `run` để các time-based operators như `debounceTime` sử dụng virtual scheduler đúng cách. Không trộn tự do cú pháp/test helper ngoài `run` với `run` trong cùng một assertion.

### 3.2. `run` không phải bộ giả lập mọi bất đồng bộ

`TestScheduler` điều khiển các Observable/tác vụ được lập lịch qua RxJS schedulers phù hợp. Nó **không tự động** làm virtual:

- HTTP thật qua trình duyệt hoặc backend.
- Native `Promise`/`async/await` theo mọi trường hợp.
- Event loop/browser APIs bất kỳ nằm ngoài RxJS scheduler.
- Angular lifecycle, change detection, Router navigation tự động.
- Thời gian `Date.now()` trong code thuần không dựa vào scheduler được test.

Nếu workflow có HTTP thật của Angular, hãy dùng `HttpTestingController`; nếu có Router thật, dùng các công cụ Angular testing phù hợp. Marble test vẫn hữu ích để test **phần pipeline RxJS thuần** độc lập.

## 4. Ngôn ngữ marble: ký hiệu và cách đếm frame

| Ký hiệu | Trong sơ đồ Observable | Ý nghĩa |
|---|---|---|
| `-` | Một frame trôi qua | Chỗ chờ không emission |
| `a`, `b`, `x` | Notification `next` | Giá trị thực lấy từ mapping |
| `|` | Complete | Observable kết thúc thành công |
| `#` | Error | Observable kết thúc lỗi |
| `(...)` | Nhiều notifications ở cùng frame | Ví dụ replay tức thời và complete |
| `^` | Mốc subscribe/zero tùy loại sơ đồ | Xem khác biệt bên dưới |
| `!` | Unsubscribe | Chỉ dùng trong subscription diagram, không phải emission |

Giả sử:

```ts
const values = {
  a: { id: 'P01' },
  b: { id: 'P02' }
};

const source$ = cold('--a-b-|', values);
```

Đọc theo frame từ 0:

```text
Frame:       0 1 2 3 4 5 6
Marble:      - - a - b - |
Notification:    A   B   complete
```

`'-'` ở frame 0 và 1, `a` frame 2, `b` frame 4, `|` frame 6.

### 4.1. Giá trị trong `values`

Marble letter **không phải value thực nếu có mapping**. Trong ví dụ, `a` đại diện object `{id:'P01'}`. Nếu output chuyển thành `id`, expected mapping phải là string hoặc kiểu đúng sau operator.

```ts
scheduler.run(({ cold, expectObservable }) => {
  const input$ = cold('-a-b-|', {
    a: { id: 'P01' },
    b: { id: 'P02' }
  });

  const ids$ = input$.pipe(
    map(product => product.id)
  );

  expectObservable(ids$).toBe('-x-y-|', {
    x: 'P01',
    y: 'P02'
  });
});
```

Trong spec đầy đủ, import `map` từ `rxjs`. Chữ `x` không bắt buộc trùng chữ `a`; **các giá trị sau phép biến đổi mới quyết định expected**.

### 4.2. `^` có hai vai trò theo ngữ cảnh

- Trong **hot source marble**, `^` đánh dấu **frame 0** của timeline chung; ký tự bên trái mô tả emissions xảy ra **trước mốc 0**.
- Trong **subscription marble** như `'---^----!'`, `^` nghĩa là **bắt đầu subscribe** tại frame 3; `!` nghĩa là **unsubscribe** tại frame 8.

Không đặt `!` vào chuỗi emissions của `hot/cold` như một giá trị stream. `!` chỉ thuộc những chuỗi mô tả subscription/unsubscription.

### 4.3. `(...)` cho nhiều notifications cùng thời điểm

Ví dụ late subscriber vào `ReplaySubject` đã complete có thể nhận **giá trị đã cache** và **complete ngay cùng frame**:

```ts
expectObservable(shared$, '--------^')
  .toBe('--------(b|)');
```

Dấu ngoặc mô tả b và complete tại cùng virtual frame. Khi cần tính các sự kiện phía sau một group, chú ý parser marble còn tính các ký tự `(`, `)` trong biểu thức thời gian; tránh suy bằng cách đếm ký tự thô khi group nằm giữa nhiều sự kiện.

### 4.4. Khoảng trắng và biểu diễn thời gian

Trong `run`, cú pháp time progression như `'10ms a 5ms b |'` cho phép khoảng chờ dài dễ đọc hơn hàng chục dấu gạch. Dùng nhất quán trong một test, đặc biệt khi operator có `debounceTime(250)`.

Không gán ý nghĩa thời gian thực cố định cho một marble ngoài chế độ `run`; cấu hình scheduler/frame factor có thể khác.

## 5. Mô hình cold source: timeline bắt đầu khi subscribe

Đây là test cơ bản phải hiểu thật chắc.

```ts
import { TestScheduler } from 'rxjs/testing';

it('cold source phát từ đầu dù subscribe muộn', () => {
  const scheduler = new TestScheduler((actual, expected) =>
    expect(actual).toEqual(expected)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--a-b-|', {
      a: 'A',
      b: 'B'
    });

    // Người thứ nhất subscribe tại frame 0.
    expectObservable(source$).toBe('--a-b-|', {
      a: 'A',
      b: 'B'
    });

    // Người thứ hai subscribe tại frame 3.
    // a chuyển từ relative frame 2 -> absolute frame 5.
    expectObservable(source$, '---^')
      .toBe('-----a-b-|', { a: 'A', b: 'B' });

    expectSubscriptions(source$.subscriptions).toBe([
      '^-----!',      // Subscribe 0, source complete 6.
      '---^-----!'    // Subscribe 3, source complete 9.
    ]);
  });
});
```

### 5.1. Giải thích theo trục thời gian tuyệt đối

```text
Absolute:       0 1 2 3 4 5 6 7 8 9
Cold definition:    --a-b-|
Subscription S1:^
S1 output:         --a-b-|
Subscription S2:       ^
S2 output:               a-b-|
Expected S2:     -----a-b-|
```

S1 và S2 **không dùng chung tiến trình phát**. Cold source bắt đầu lại từ `a` đối với S2, ngay cả khi S1 đã phát `a` ở frame 2. Trong ứng dụng, điều này mô hình hai HTTP subscriptions đến cùng một Observable chưa share.

### 5.2. Vì sao `expectSubscriptions` cần thiết?

Nếu chỉ kiểm output, test không bảo đảm có bao nhiêu lần producer được subscribe hoặc chúng được hủy lúc nào. `source$.subscriptions` ghi các lần subscription của **test Observable** do `cold()` tạo. Trên một Observable tự viết bất kỳ, property này không mặc định tồn tại.

```ts
expectSubscriptions(source$.subscriptions).toBe([
  '^-----!',
  '---^-----!'
]);
```

Phép so sánh này chứng minh **hai upstream subscriptions riêng** và hai thời điểm kết thúc.

### 5.3. Nếu subscriber rời sớm?

```ts
scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
  const source$ = cold('--a-b-c-|', {
    a: 'A', b: 'B', c: 'C'
  });

  expectObservable(source$, '^----!')
    .toBe('--a-b', { a: 'A', b: 'B' });

  expectSubscriptions(source$.subscriptions)
    .toBe('^----!');
});
```

Ở frame 5, subscriber unsubscribe. `c` dự kiến ở frame 6 và `complete` ở frame 8 **không đến observer**. Expected không chứa `|` vì unsubscribe **không phát complete**.

## 6. Mô hình hot source: subscriber đến muộn bỏ lỡ sự kiện

Giữ nguyên timeline nhưng đổi `cold` thành `hot`.

```ts
it('hot source không phát lại a cho subscriber muộn', () => {
  const scheduler = new TestScheduler((actual, expected) =>
    expect(actual).toEqual(expected)
  );

  scheduler.run(({
    hot, expectObservable, expectSubscriptions
  }) => {
    const source$ = hot('--a-b-|', {
      a: 'A',
      b: 'B'
    });

    expectObservable(source$).toBe('--a-b-|', {
      a: 'A',
      b: 'B'
    });

    // Subscribe tại frame 3; a ở frame 2 đã phát rồi.
    expectObservable(source$, '---^')
      .toBe('----b-|', { b: 'B' });

    expectSubscriptions(source$.subscriptions).toBe([
      '^-----!',   // 0 -> complete frame 6
      '---^--!'    // 3 -> complete frame 6
    ]);
  });
});
```

### 6.1. Trục thời gian của hai người nghe

```text
Absolute:    0 1 2 3 4 5 6
Hot source:  - - a - b - |
A:          ^   a   b   complete
B:                ^
B:                    b   complete
```

S2 ở frame 3 **không khiến producer quay lại phát `a`**. Nó chỉ nhìn thấy `b` frame 4 và complete frame 6. Cả hai subscriptions thuộc **một timeline hot chung**.

### 6.2. Test đang mô hình điều gì?

`hot('--a-b-|')` phù hợp khi logic được test **lắng nghe events đã có timeline bên ngoài**, chẳng hạn:

- User click/input stream.
- Router/navigation events.
- NgRx Actions stream.
- WebSocket push stream đã được chia sẻ.
- Một event bus `Subject`.

Nhưng nó **không tự chứng minh** behavior của một `BehaviorSubject` hoặc `shareReplay(1)`. Những nguồn đó có thể phát lại giá trị cho subscriber muộn; cần test replay riêng.

### 6.3. Tại sao dùng hot cho event nguồn?

Nếu bạn tạo form events bằng `cold`, mỗi lần component hoặc operator subscribe có thể nhận lại mọi event lịch sử từ đầu. User thực tế **không gõ lại chữ `A`** chỉ vì một subscriber mới xuất hiện. Mô hình sai có thể khiến một pipeline trông như “tìm kiếm lại khi subscribe” dù production không làm thế.

## 7. Test tổng hợp: cùng marbles, đổi hot/cold thì expected khác nhau

```ts
it('cùng nguồn ký hiệu nhưng subscription timing khác', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({ cold, hot, expectObservable }) => {
    const values = { a: 'one', b: 'two', c: 'three' };

    const cold$ = cold('--a-b--c-|', values);
    const hot$ = hot('--a-b--c-|', values);

    // Cùng đăng ký tại frame 3.
    expectObservable(cold$, '---^')
      .toBe('-----a-b--c-|', values);

    expectObservable(hot$, '---^')
      .toBe('----b--c-|', values);
  });
});
```

Kiểm tra:

- Cold relative positions: a ở 2, b ở 4, c ở 7, complete ở 9. Subscribe frame 3 → a=5, b=7, c=10, complete=12.
- Hot absolute positions: a=2 đã trôi qua, b=4, c=7, complete=9. Subscribe frame 3 → chỉ có b và c.

**Mẹo:** khi marble sai, viết ra **frame tuyệt đối** cho từng emission và thời điểm subscribe, đừng chỉ thử thêm/bớt dấu `-` ngẫu nhiên.

## 8. `expectSubscriptions` kiểm hủy thật, không chỉ giá trị đúng

Giả sử một service được viết để chỉ tồn tại khi view còn mở:

```ts
import { takeUntil } from 'rxjs';

it('notifier dừng cold source trước emission tiếp theo', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({
    cold, hot, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--a-b-c-d-|', {
      a: 'A', b: 'B', c: 'C', d: 'D'
    });

    const stop$ = hot('-----x-----|', { x: true });
    const output$ = source$.pipe(takeUntil(stop$));

    expectObservable(output$).toBe('--a-b|', {
      a: 'A', b: 'B'
    });

    expectSubscriptions(source$.subscriptions)
      .toBe('^----!');
  });
});
```

Source dự kiến có c ở frame 6, nhưng notifier phát ở frame 5 nên output complete frame 5 và source bị unsubscribe frame 5. Khác với việc source tự complete ở frame 10.

### 8.1. `takeUntil` quan tâm `next`, không phải `complete` trống

`takeUntil(stop$)` cần notifier phát **giá trị** để dừng source. Nếu `stop$` chỉ complete mà không `next`, nó không tự hủy source.

```ts
scheduler.run(({ cold, hot, expectObservable }) => {
  const source$ = cold('--a-b-|', { a: 1, b: 2 });
  const silentStop$ = hot('---|');

  expectObservable(source$.pipe(takeUntil(silentStop$)))
    .toBe('--a-b-|', { a: 1, b: 2 });
});
```

Đây là lỗi thường gặp khi dùng `Subject<void>` làm tín hiệu destroy: `destroy$.complete()` **không thay thế** `destroy$.next()`. Với Angular hiện đại, `takeUntilDestroyed` là giải pháp lifecycle được framework hỗ trợ khi dùng đúng injection context.

### 8.2. Tại sao `!` không xuất hiện ở output?

Khi source bị unsubscribe, output của `takeUntil` hoàn tất vì notifier **phát next**, nên expected có `|`. Nhưng khi **observer tự hủy** bằng subscription diagram, expected không phát `|` chỉ vì `!`. Hai hiện tượng gần nhau nhưng khác nguồn điều khiển completion.

## 9. Test `Subject` thật bằng TestScheduler: hot không nhất thiết là `hot()` helper

`hot()` là một công cụ mô hình hóa; bạn cũng có thể dùng `Subject` thật và lập lịch các lần `next` bằng TestScheduler.

```ts
import { Subject } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('Subject thực: event trước khi subscribe bị bỏ lỡ', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({ expectObservable }) => {
    const subject = new Subject<string>();

    scheduler.schedule(() => subject.next('A'), 2);
    scheduler.schedule(() => subject.next('B'), 4);
    scheduler.schedule(() => subject.complete(), 6);

    // Observer chỉ bắt đầu tại frame 3.
    expectObservable(subject, '---^')
      .toBe('----b-|', { b: 'B' });
  });
});
```

`subject.next('A')` ở frame 2 đã trôi qua trước khi subscriber vào frame 3, nên subscriber chỉ nhận B ở frame 4 rồi complete frame 6.

### 9.1. Khi nào dùng `hot()`, khi nào dùng Subject thật?

- `hot()` dễ đọc khi producer đã được biểu diễn hoàn toàn bằng marble.
- `Subject` thật thích hợp khi test **bridge/event emitter** hoặc logic chủ động gọi `next/error/complete`.
- Không gọi `subject.next('A')` **ngay trong callback `run`** rồi kỳ vọng subscriber được lập lịch ở frame tương lai sẽ nhận A — hành động gọi đồng bộ xảy ra trước thời điểm virtual subscribe.
- TestScheduler lập lịch bằng `scheduler.schedule(..., frame)` trong test này; không cần `setTimeout` thật.

### 9.2. Một Subject là hot nhưng vẫn có completion

`Subject` phát trước khi có listener có thể mất event; sau khi complete, nó không phát các giá trị mới. **Hot ≠ không bao giờ complete**. Test có thể dùng cả `|` và `#` với hot/cold tùy hợp đồng.

## 10. BehaviorSubject, ReplaySubject và state stream: hot vẫn có thể replay

Xét `BehaviorSubject`:

```ts
import { BehaviorSubject } from 'rxjs';

const currentUser$ = new BehaviorSubject('guest');

currentUser$.next('alice');

currentUser$.subscribe(value => {
  // Subscriber mới nhận ngay 'alice'.
});
```

Người nghe muộn nhận **giá trị hiện hành**. Nếu mô phỏng nguồn này bằng `hot('--a-b-|')` rồi đăng ký sau `a`, late subscriber **không nhận lại a**; test sai behavior.

### 10.1. Hot source với replay khác hot source thuần

| Nguồn | Subscriber muộn | Test phù hợp |
|---|---|---|
| `Subject` | Chỉ sự kiện tương lai | `hot()` không replay |
| `BehaviorSubject` | Nhận giá trị hiện tại rồi các sự kiện mới | Subject thật hoặc mô hình replay rõ |
| `ReplaySubject(1)` | Nhận giá trị được lưu gần nhất | ReplaySubject thật / `shareReplay` test |
| `AsyncSubject` | Phát giá trị cuối khi complete theo contract | Test giá trị cuối và completion |
| NgRx `Store.select` | Có state hiện hành | Không mô phỏng như action hot không replay |
| NgRx `Actions` | Event mới trong stream | `hot()` thường phù hợp |

### 10.2. Test BehaviorSubject thật với virtual scheduler

```ts
import { BehaviorSubject } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('late subscriber nhận current value của BehaviorSubject', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({ expectObservable }) => {
    const state = new BehaviorSubject('initial');

    scheduler.schedule(() => state.next('A'), 2);
    scheduler.schedule(() => state.next('B'), 4);
    scheduler.schedule(() => state.complete(), 6);

    // Subscribe tại frame 3: nhận A ngay tại frame 3.
    expectObservable(state, '---^')
      .toBe('---ab-|', { a: 'A', b: 'B' });
  });
});
```

Timeline: A được state giữ ở frame 2; subscriber vào frame 3 nhận A **ngay khi subscribe**, sau đó nhận B ở frame 4 rồi complete frame 6. Expected `'---ab-|'` khác `'----b-|'` của Subject thường.

### 10.3. Angular form và Router có “giá trị hiện tại” không?

- `FormControl.valueChanges` phát **những lần giá trị đổi sau khi subscribe**; nếu cần initial value, thường dùng `startWith(control.value)` ở đúng boundary.
- `ActivatedRoute.paramMap` có trạng thái route hiện hành và phát khi route params đổi; subscription behavior không giống một DOM click stream đơn thuần. Test bằng `ActivatedRoute` stub có replay nếu application phụ thuộc initial route value.
- `NgRx Store.select` biểu diễn read model từ Store, có state đang tồn tại; không mô hình hóa như `Actions` là event stream không nhớ lịch sử.

Bất kỳ nguồn nào “có state hiện tại” cần đặc tả **giá trị được phát lúc subscribe**, không chỉ dán nhãn hot.

## 11. `share()` biến một cold upstream thành luồng dùng chung khi kết nối

Một Observable có thể xuất phát là cold nhưng được **multicast** qua `share`.

```ts
import { share } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('share: một upstream, subscriber đến muộn không replay', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--a-b-|', { a: 'A', b: 'B' });
    const shared$ = source$.pipe(share());

    // Subscriber 1 tạo kết nối cold upstream tại frame 0.
    expectObservable(shared$)
      .toBe('--a-b-|', { a: 'A', b: 'B' });

    // Subscriber 2 vào frame 3; a frame 2 đã qua.
    expectObservable(shared$, '---^')
      .toBe('----b-|', { b: 'B' });

    // Chỉ một subscription tới cold upstream.
    expectSubscriptions(source$.subscriptions)
      .toBe('^-----!');
  });
});
```

**Điểm đáng kiểm:** nếu bỏ `share()`, subscriber 2 của source cold sẽ nhận lại a/b theo timeline riêng và `source$.subscriptions` có **hai** entries. Với `share()`, khi cả hai cùng đang nghe, upstream chỉ có **một** subscription.

### 11.1. `share` không mặc định giữ lại lịch sử cho người đến muộn

Trong test trên, late subscriber bỏ lỡ A. Nếu UI cần giá trị cuối ngay lúc đăng ký, `shareReplay` hoặc một source có current-state contract có thể phù hợp hơn. Nhưng không thêm replay vào event như “nhấn Xóa” tùy tiện: một subscriber mới nhận lại click cũ có thể **thực hiện lại command**.

### 11.2. Khi người cuối unsubscribe thì sao?

`share` thường refCount tới upstream và có hành vi reset theo các điều kiện phù hợp. Nếu tất cả subscriber rời trước khi source complete, lần đăng ký tiếp theo có thể tạo **subscription cold mới**, nghĩa là nguồn upstream lại chạy từ đầu.

Vì thế “multicasted hot-like” không có nghĩa một producer toàn cục bất tử; phải kiểm **vòng đời kết nối** và các tùy chọn `share` nếu semantics reset là yêu cầu của ứng dụng.

## 12. `shareReplay`: người đến muộn có thể nhận giá trị đã cache

`shareReplay({bufferSize: 1, refCount: true})` chia sẻ một upstream và ghi nhớ giá trị gần nhất cho người đến muộn.

```ts
import { shareReplay } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('shareReplay(1): late subscriber nhận giá trị gần nhất', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--a-b-|', { a: 'A', b: 'B' });
    const shared$ = source$.pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );

    expectObservable(shared$)
      .toBe('--a-b-|', { a: 'A', b: 'B' });

    // Subscriber 2 tại frame 3: A được replay ngay,
    // B đến ở frame 4, complete ở frame 6.
    expectObservable(shared$, '---^')
      .toBe('---ab-|', { a: 'A', b: 'B' });

    expectSubscriptions(source$.subscriptions)
      .toBe('^-----!');
  });
});
```

So sánh expected của subscriber 2:

| Upstream được dùng trực tiếp | Đầu vào khi B vào frame 3 | Expected của B |
|---|---|---|
| `cold('--a-b-|')` | Subscription B bắt đầu nguồn mới | `'-----a-b-|'` |
| `hot('--a-b-|')` | Event A đã qua | `'----b-|'` |
| `cold(...).pipe(share())` | Dùng producer chung, không replay | `'----b-|'` |
| `cold(...).pipe(shareReplay(1))` | Dùng producer chung, replay A | `'---ab-|'` |

### 12.1. Subscriber xuất hiện sau khi source complete

```ts
scheduler.run(({
  cold, expectObservable, expectSubscriptions
}) => {
  const source$ = cold('--a-b-|', { a: 'A', b: 'B' });
  const shared$ = source$.pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  expectObservable(shared$).toBe('--a-b-|', {
    a: 'A', b: 'B'
  });

  // Source complete frame 6. Subscriber vào frame 8.
  // B được replay rồi complete ngay cùng frame.
  expectObservable(shared$, '--------^')
    .toBe('--------(b|)', { b: 'B' });

  expectSubscriptions(source$.subscriptions)
    .toBe('^-----!');
});
```

Với một source đã complete thành công, `shareReplay` có thể giữ replay buffer cho subscriber đến sau; `refCount: true` không có nghĩa tự xóa tất cả cache ngay sau completion. Không đoán TTL hoặc invalidation từ tên `shareReplay`.

### 12.2. `refCount` và rời view trước completion

`refCount: true` cho phép upstream bị unsubscribe khi subscriber count về 0 **trước khi source hoàn tất**, theo cấu hình và ngữ nghĩa operator. Nếu test yêu cầu không giữ polling/socket khi view đóng, phải assert `source$.subscriptions` và teardown khi người cuối rời. Với `refCount:false`, upstream có thể tiếp tục chạy dù không còn subscriber, tùy nguồn/operator.

**Phân biệt hai câu hỏi:** “người mới nhận gì?” (**replay**) và “upstream còn chạy khi không ai nghe?” (**refCount/teardown**). Một test chỉ kiểm values không trả lời được cả hai.

## 13. `switchMap`: hot trigger và cold inner request

Đây là tình huống gần với Angular autocomplete nhất:

- **Nguồn trigger**: người dùng gõ từ khóa; các events phát trên một timeline chung → mô hình `hot()`.
- **Nguồn HTTP**: mỗi yêu cầu khi được gọi/subscribe có tiến trình riêng → mô hình `cold()`.
- **Operator**: `switchMap` hủy inner request cũ khi trigger mới đến.

### 13.1. Test cả kết quả lẫn cancellation

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('switchMap hủy request A khi trigger B đến', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const queries$ = hot('a---b----|', {
      a: 'A', b: 'B'
    });

    // Mỗi HTTP request là một cold source.
    // Kết quả A lẽ ra đến sau 6 frames.
    const requestA$ = cold('------x|', { x: 'result-A' });
    const requestB$ = cold('------y|', { y: 'result-B' });

    const results$ = queries$.pipe(
      switchMap(query =>
        query === 'A' ? requestA$ : requestB$
      )
    );

    // A bị hủy trước khi kịp phát result-A.
    // B bắt đầu ở frame 4, phát result-B ở frame 10.
    expectObservable(results$).toBe('----------b|', {
      b: 'result-B'
    });

    expectSubscriptions(requestA$.subscriptions)
      .toBe('^---!');       // A: 0 -> unsubscribe frame 4

    expectSubscriptions(requestB$.subscriptions)
      .toBe('----^------!'); // B: 4 -> complete frame 11
  });
});
```

### 13.2. Phân tích từng frame

```text
Absolute frame: 0 1 2 3 4 5 6 7 8 9 10 11

Queries (hot): a - - - b - - - - |
Request A:     ^ - - - !      (dự kiến x ở 6, đã hủy tại 4)
Request B:             ^ - - - - - y |
Output:        - - - - - - - - - - B  |
```

**Hai assertion bảo vệ hai hợp đồng khác nhau:**

- `expectObservable(results$)` kiểm kết quả UI: không có `result-A`.
- `expectSubscriptions(requestA$.subscriptions)` chứng minh **inner source A đã được unsubscribe tại frame 4**.

Nếu chỉ assert output B, một code có thể vẫn để A chạy tốn tài nguyên rồi dùng filter ở bước cuối; UI trông đúng nhưng cancellation policy sai.

### 13.3. RxJS unsubscribe và server work

`unsubscribe` khỏi `HttpClient` có thể abort request ở transport theo backend và browser capabilities, nhưng **không khẳng định** server đã rollback công việc, nhất là POST/PUT/DELETE. Test `switchMap` chứng minh một **subscription lifecycle** ở client. Khi mutation có hiệu lực server, cần idempotency/version hoặc reconciliation riêng.

### 13.4. Nếu mô hình HTTP bằng hot thì sai gì?

```ts
// Mô hình đáng ngờ cho HTTP bình thường:
const request$ = hot('------x|');
```

Lúc người dùng gõ B ở frame 4, HTTP “B” hot đã trôi 4 frames của timeline — dù thực tế GET B **chưa được gọi**. Kết quả B có thể xuất hiện ở frame 6 thay vì frame 10. Test sẽ đánh giá sai thời điểm của yêu cầu và hủy.

**Nguyên tắc:** event nguồn có thể là hot, nhưng **mỗi request async được tạo theo event** thường là một cold Observable trả từ API mock. Hãy test việc **gọi API và subscription** nếu đó là phần hợp đồng cần xác minh.

## 14. Query trở thành rỗng cũng phải hủy request cũ

Một lỗi thường gặp:

```ts
// Dễ sai: null/empty bị lọc trước switchMap,
// nên request đang chạy không nhất thiết bị hủy.
query$.pipe(
  filter(Boolean),
  switchMap(query => api.search(query))
);
```

Nếu user xóa toàn bộ input, `filter` bỏ emission rỗng trước khi `switchMap` nhìn thấy nó. Kết quả cũ có thể tiếp tục về.

### 14.1. Mô hình đúng: nhánh rỗng trả `EMPTY` bên trong `switchMap`

```ts
import { EMPTY, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('clear input hủy HTTP đang chờ', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const query$ = hot('a---n----|', {
      a: 'keyboard',
      n: null as string | null
    });

    const pending$ = cold('------x|', {
      x: ['P01', 'P02']
    });

    const results$ = query$.pipe(
      switchMap(query =>
        query === null ? EMPTY : pending$
      )
    );

    // Input được clear tại frame 4 trước khi pending
    // có thể phát kết quả ở frame 6.
    expectObservable(results$)
      .toBe('---------|');

    expectSubscriptions(pending$.subscriptions)
      .toBe('^---!');
  });
});
```

**Điểm cần nhớ:** `EMPTY` ở **trong** `switchMap` khiến operator nhận một trigger mới, hủy inner cũ rồi chuyển sang Observable hoàn tất ngay. `filter(Boolean)` ở **trước** `switchMap` không có tác dụng này.

### 14.2. Dữ liệu trong UI cũng cần reset

Marble output trống chưa đủ để kết luận UI đã xóa kết quả cũ. Component/Store còn phải có chính sách:

- Khi query rỗng, chuyển `phase` về `idle`.
- Xóa kết quả cũ hoặc ghi rõ đây là stale data.
- Không hiện một danh sách cũ dưới nhãn query mới.
- Nếu nguồn khác cũng có thể phát response, guard request ID/query key tại nơi commit.

Test cancellation và test state transition là **hai test bổ sung**, không thay thế nhau.

## 15. `debounceTime` bằng virtual time, không dùng sleep thật

Một input liên tục có thể gửi quá nhiều GET. `debounceTime` chờ một khoảng không có emission mới trước khi phát giá trị.

### 15.1. Dùng `time` để làm rõ thời gian

```ts
import { debounceTime } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('debounce chỉ phát khi input tạm ngừng', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({ hot, time, expectObservable }) => {
    const input$ = hot('a-b----c-----|', {
      a: 'a', b: 'ab', c: 'abc'
    });

    const duration = time('---|'); // 3 virtual frames
    const output$ = input$.pipe(
      debounceTime(duration)
    );

    // a tại 0, b tại 2 -> a bị thay.
    // b phát tại 5, c tại 7 -> c phát tại 10.
    expectObservable(output$).toBe('-----b----c--|', {
      b: 'ab', c: 'abc'
    });
  });
});
```

`debounceTime` trong `TestScheduler.run` dùng virtual scheduler cho các tác vụ RxJS được hỗ trợ. Test hoàn thành gần như tức thời dù mô hình nhiều frame.

### 15.2. Lưu ý trường hợp emission trùng đúng deadline

Nếu A được debounce trong 3 frames và B cũng đến đúng frame 3, thứ tự chạy scheduler có thể làm assertion khó đọc. Khi mục đích chỉ là kiểm hủy A trước B, **đừng cố ý đặt B đúng deadline** nếu không cần test boundary; chọn B tới sớm hơn hoặc muộn hơn một frame để kỳ vọng rõ.

Nếu business logic cần phân biệt chính xác frame biên, viết test riêng cho trường hợp đó và khẳng định rõ thứ tự mà scheduler/operator bảo đảm.

### 15.3. Debounce trước hay sau switchMap ảnh hưởng cancellation

Hai pipeline tưởng tương tự:

```ts
// P1: debounce query trước khi switchMap thấy nó.
query$.pipe(
  debounceTime(250),
  switchMap(query => api.search(query))
);

// P2: query mới lập tức hủy request cũ;
// delay nằm trong inner trước khi gọi API.
query$.pipe(
  switchMap(query =>
    timer(250).pipe(
      switchMap(() => api.search(query))
    )
  )
);
```

**P1:** khi user bắt đầu gõ query mới, `debounceTime` giữ lại input trong 250 ms; request cũ có thể còn chạy cho tới khi giá trị mới tới `switchMap`.

**P2:** trigger mới vào `switchMap` ngay, nên inner cũ bị hủy trước, kể cả timer hoặc request HTTP cũ; sau đó mới chờ 250 ms để gọi API mới. Cần tính cả case query rỗng để hủy request và reset UI.

Không có một công thức đúng cho mọi màn hình. Test marble nên chứng minh **policy UX được chọn**, thay vì kiểm một tên operator được dùng ở đâu.

## 16. So sánh các toán tử concurrency theo timeline

Khi source hot phát A rồi B trong lúc A đang xử lý, các toán tử có ý nghĩa khác nhau:

| Toán tử | Khi B đến lúc A chưa xong | Hợp đồng thường phù hợp |
|---|---|---|
| `switchMap` | Hủy inner A, chuyển sang B | Tìm kiếm, detail theo route ID, latest wins |
| `mergeMap` | A và B chạy đồng thời | Nhiều mutation/GET theo ID độc lập |
| `concatMap` | B được xếp hàng sau A | Lệnh cần giữ thứ tự |
| `exhaustMap` | B bị bỏ cho tới khi A xong | Chặn double submit, nếu UX muốn bỏ lần kích hoạt mới |

### 16.1. Một test nhanh cho `exhaustMap`

```ts
import { exhaustMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('exhaustMap bỏ B khi A còn pending', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

scheduler.run(({ hot, cold, expectObservable }) => {
  const clicks$ = hot('a---b-----|', {
    a: 'A', b: 'B'
  });

  const requestA$ = cold('------x|', { x: 'A-done' });
  const requestB$ = cold('------y|', { y: 'B-done' });

  const output$ = clicks$.pipe(
    exhaustMap(id => id === 'A' ? requestA$ : requestB$)
  );

  // A phát kết quả ở frame 6, hoàn tất ở 7.
  // B đến ở frame 4 khi A đang chạy -> bị bỏ.
  // Outer source hoàn tất ở frame 10.
  expectObservable(output$).toBe('------x---|', {
    x: 'A-done'
  });
});
});
```

Với `switchMap`, B sẽ thay A; với `mergeMap`, cả A và B phát; với `concatMap`, B chờ A xong mới bắt đầu. Mỗi cách cần test output và (nếu cần) `expectSubscriptions` tương ứng.

### 16.2. Một trigger không đồng nghĩa một command được backend commit

Chọn `switchMap` cho tìm kiếm là hợp lý vì kết quả cũ không còn cần. Nhưng dùng `switchMap` để lưu tiền hoặc cập nhật profile có thể unsubscribe client khi user bấm lệnh mới, trong khi server đã commit lệnh cũ. Một test marble thuần không mô phỏng rollback server; với mutation cần unit/integration test thêm về idempotency, correlation và reconciliation.

## 17. Error và completion trong hot/cold tests

Marble dùng `|` cho complete, `#` cho error. Một source có thể complete bình thường hoặc fail; cách subscriber vào muộn vẫn phụ thuộc hot/cold và replay.

### 17.1. Test lỗi của cold Observable

```ts
import { catchError, of } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('HTTP giả lỗi rồi fallback ngay tại frame lỗi', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({ cold, expectObservable }) => {
    const offline = new Error('offline');
    const source$ = cold('--#', {}, offline);

    const recovered$ = source$.pipe(
      catchError(() => of('fallback'))
    );

    // Error frame 2, of() phát và complete đồng bộ ở frame 2.
    expectObservable(recovered$)
      .toBe('--(f|)', { f: 'fallback' });
  });
});
```

`of('fallback')` ở đây là cold nhưng phát đồng bộ khi subscribe. Dùng group `(f|)` vì next và complete cùng frame.

### 17.2. Error của inner không nên giết stream sự kiện ngoài

```ts
// Đúng: catchError trong mỗi inner.
actions$.pipe(
  switchMap(action =>
    api.load(action.id).pipe(
      catchError(() => of({ kind: 'error', id: action.id }))
    )
  )
);
```

Khi GET A fail, outer `actions$` vẫn có thể nhận B. Nếu `catchError` đặt ở ngoài `switchMap` rồi trả `EMPTY`, toàn bộ output có thể complete và không còn nhận action B. Test phải có ít nhất **hai triggers**, một trigger gây error và một trigger tiếp theo để chứng minh stream còn sống.

### 17.3. Test stream lỗi nhưng không nhầm with unsubscribe

```ts
scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
  const error = new Error('boom');
  const source$ = cold('--a-#', { a: 1 }, error);

  expectObservable(source$)
    .toBe('--a-#', { a: 1 }, error);

  expectSubscriptions(source$.subscriptions)
    .toBe('^---!');
});
```

Ở source `'--a-#'`, a ở frame 2 và error ở frame 4; subscription tự kết thúc ở frame 4. `expectSubscriptions` cũng thấy kết thúc, nhưng output biểu diễn bằng **`#`**, không phải `|`.

### 17.4. Completion không chứng minh cleanup bên ngoài

`finalize` có thể chạy khi stream complete, error **hoặc unsubscribe**. Nếu test cần chứng minh một resource được dọn khi view rời, assert cụ thể teardown hoặc hủy subscription:

```ts
import { finalize, take } from 'rxjs';

it('take(1) hủy upstream và gọi finalize', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );
  let finalized = 0;

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('---a---b|', { a: 'A', b: 'B' });
    const one$ = source$.pipe(
      take(1),
      finalize(() => { finalized += 1; })
    );

    expectObservable(one$)
      .toBe('---(a|)', { a: 'A' });
    expectSubscriptions(source$.subscriptions)
      .toBe('^--!');
  });

  expect(finalized).toBe(1);
});
```

Emission a ở frame 3 khiến `take(1)` emit và complete **cùng frame**, rồi unsubscribe upstream. Trong test khác, nếu consumer unsub chủ động, `finalize` vẫn chạy nhưng observer không nhất thiết nhận `complete` notification.

## 18. Angular `HttpClient`: cold source và `HttpTestingController`

`HttpClient.get` là ví dụ cold thực tế: mỗi subscription thường bắt đầu một HTTP request. Nhưng **không nên dùng TestScheduler.run để giả lập trình duyệt/backend**; dùng Angular HTTP testing APIs cho transport-level assertions.

### 18.1. Cấu hình test HTTP đúng thứ tự

```ts
// products-api.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  HttpClient, provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

interface Product {
  id: string;
  name: string;
}

describe('HttpClient cold observable', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  afterEach(() => {
    TestBed.inject(HttpTestingController).verify({
      ignoreCancelled: true
    });
  });

  // Các test ở dưới thuộc describe này.
});
```

`provideHttpClientTesting()` phải đứng **sau** `provideHttpClient()` trong providers của TestBed.

### 18.2. Chưa subscribe thì chưa có request

```ts
it('định nghĩa request$ chưa làm HTTP', () => {
  const http = TestBed.inject(HttpClient);
  const ctrl = TestBed.inject(HttpTestingController);

  const request$ = http.get<Product>('/api/products/P01');

  ctrl.expectNone('/api/products/P01');

  // Chỉ subscribe mới kích hoạt.
  const sub = request$.subscribe();
  const pending = ctrl.expectOne('/api/products/P01');

  expect(pending.request.method).toBe('GET');

  pending.flush({ id: 'P01', name: 'Bàn phím' });
  sub.unsubscribe();
});
```

### 18.3. Hai subscriptions tạo hai requests nếu không share

```ts
it('cùng cold HttpClient Observable có 2 subscribers -> 2 GETs', () => {
  const http = TestBed.inject(HttpClient);
  const ctrl = TestBed.inject(HttpTestingController);

  const request$ = http.get<Product>('/api/products/P01');
  const firstValues: Product[] = [];
  const secondValues: Product[] = [];

  const sub1 = request$.subscribe(p => firstValues.push(p));
  const req1 = ctrl.expectOne('/api/products/P01');

  const sub2 = request$.subscribe(p => secondValues.push(p));
  const req2 = ctrl.expectOne('/api/products/P01');

  expect(req1.request.method).toBe('GET');
  expect(req2.request.method).toBe('GET');

  req1.flush({ id: 'P01', name: 'Một' });
  req2.flush({ id: 'P01', name: 'Hai' });

  expect(firstValues[0].name).toBe('Một');
  expect(secondValues[0].name).toBe('Hai');

  sub1.unsubscribe();
  sub2.unsubscribe();
});
```

Không nhầm hai subscriber vào **cùng biến `request$`** với việc request đã tự cache. Cold Observable chỉ là mô tả công việc; nếu muốn share, phải áp dụng policy cụ thể, ví dụ `shareReplay` trong service hoặc cache theo key.

### 18.4. Unsubscribe khi GET đang chạy

```ts
it('unsubscribe trước flush làm request phía client cancelled', () => {
  const http = TestBed.inject(HttpClient);
  const ctrl = TestBed.inject(HttpTestingController);

  const sub = http
    .get<Product>('/api/products/P01')
    .subscribe();

  const pending = ctrl.expectOne('/api/products/P01');
  expect(pending.cancelled).toBeFalse();

  sub.unsubscribe();
  expect(pending.cancelled).toBeTrue();

  ctrl.verify({ ignoreCancelled: true });
});
```

`pending.cancelled === true` là bằng chứng subscription HTTP client bị hủy. Nó **không** chứng minh backend đã dừng computation hoặc rollback một transaction.

### 18.5. Có nên đưa `HttpTestingController` vào marble test?

Hai bộ công cụ giải quyết hai tầng khác nhau:

- **TestScheduler:** kiểm logic thời gian và subscription của Observable pipeline thuần, khi data-access trả cold Observable giả.
- **HttpTestingController:** kiểm URL, HTTP method, body/header, số request, flush success/error và hủy ở Angular HTTP layer.

Có thể kết hợp hai tầng trong một chiến lược kiểm thử, nhưng **không cần ép mọi TestBed async workflow chạy trong TestScheduler.run**. Hãy tách pure-marble specs và Angular-HTTP integration specs khi điều đó giúp test dễ hiểu, tránh `fakeAsync/tick` hoặc timers lẫn với virtual marbles không có lý do.

## 19. Angular Forms, Router và component lifecycle: chọn source đúng

### 19.1. FormControl.valueChanges thường là hot event stream

`FormControl.valueChanges` báo **sự thay đổi trong tương lai sau subscription**, không tự phát lại tất cả lần người dùng đã gõ trước đó. Trong marble test của autocomplete, có thể biểu diễn:

```ts
scheduler.run(({ hot, expectObservable }) => {
  const valueChanges$ = hot('---a--b---|', {
    a: 'k',
    b: 'keyboard'
  });

  expectObservable(valueChanges$)
    .toBe('---a--b---|', { a: 'k', b: 'keyboard' });
});
```

Nếu UI cần giá trị ban đầu, có thể dùng `startWith(control.value)` hoặc một read model dẫn xuất từ control. Nhưng cần hiểu thời điểm đọc `control.value`.

### 19.2. `startWith(control.value)` chụp giá trị khi tạo pipeline

```ts
const initialSnapshot = control.value;
const events$ = control.valueChanges.pipe(
  startWith(initialSnapshot)
);
```

Nếu control đổi từ lúc dựng `events$` đến lúc subscribe, `startWith(initialSnapshot)` vẫn dùng giá trị **đã chụp**. Nếu contract là “người subscribe mới nhận giá trị hiện tại tại thời điểm subscribe”, dùng `defer`:

```ts
import { defer, startWith } from 'rxjs';

const currentThenChanges$ = defer(() =>
  control.valueChanges.pipe(
    startWith(control.value)
  )
);
```

Đây là ví dụ vì sao một Observable có thể kết hợp **current value tại subscription** với **event hot trong tương lai**; không phải pipeline nào cũng hoàn toàn “hot” hay “cold” theo một nhãn đơn giản.

### 19.3. ActivatedRoute.paramMap có current route state

Router params là một stream phản ánh trạng thái route hiện tại và những lần nó đổi. Test cần bảo đảm component nhận ID ban đầu **và** ID mới khi cùng component được reuse:

```ts
// Một stub dạng current-state source trong TestBed:
import { BehaviorSubject } from 'rxjs';
import { convertToParamMap } from '@angular/router';

const paramMap$ = new BehaviorSubject(
  convertToParamMap({ id: 'A' })
);

const routeStub = {
  paramMap: paramMap$.asObservable(),
  snapshot: { paramMap: convertToParamMap({ id: 'A' }) }
};

// Khi test muốn mô phỏng navigation:
paramMap$.next(convertToParamMap({ id: 'B' }));
```

Nếu dùng `hot('---a---b-|')` mà không mô tả current route value, test late subscriber có thể không nhận ID hiện tại. Dùng source có semantics tương đương behavior production và kiểm đầy đủ vòng đời Angular với `TestBed`/Router test ở tầng khác.

### 19.4. takeUntilDestroyed không tự được kiểm chỉ bằng marble string

`takeUntilDestroyed(DestroyRef)` dùng lifecycle Angular. Trong unit test pipeline thuần, bạn có thể mô hình stop$ bằng `hot()` và kiểm `takeUntil`. Nhưng muốn chứng minh **component destroy** thực sự unsubscribe `form.valueChanges`/HTTP, cần test Angular owner với fixture:

```text
Component được tạo
      |
subscribe / gọi service load
      |
fixture.destroy()
      |
assert subscription teardown hoặc HTTP cancelled
```

**Kết luận:** một marble test bảo vệ **operator logic**, còn một integration test bảo vệ **wiring giữa Angular lifecycle và operator**.

## 20. NgRx Actions là hot, còn API mock cho Effect thường cold

NgRx Effects đọc `Actions` — một **dòng sự kiện đang diễn ra**. Khi test Effects, logic thường có dạng:

```ts
actions$.pipe(
  ofType(detailRequested),
  switchMap(({ id }) =>
    api.getById(id).pipe(
      map(detail => detailSucceeded({ id, detail })),
      catchError(() => of(detailFailed({ id })))
    )
  )
);
```

- `actions$` tương ứng **hot source**: action A được dispatch trước thời điểm Effect bắt đầu nghe không tự phát lại.
- `api.getById(id)` tương ứng **cold inner source**: một request chỉ bắt đầu khi Effect subscribe Observable kết quả.
- Nếu dùng `switchMap`, action B mới sẽ unsubscribe request A cũ.
- Action success/failure là **kết quả** của pipeline, không phải thứ được nguồn HTTP phát trực tiếp.

### 20.1. Test pipeline cốt lõi, không cần khởi tạo toàn bộ Angular

Ví dụ dưới đây kiểm ý nghĩa stream trước, dùng payload gần với typed Actions nhưng không phụ thuộc TestBed:

```ts
import { map, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

interface LoadRequested {
  type: 'load';
  id: string;
}

interface Detail {
  id: string;
}

interface LoadSucceeded {
  type: 'loaded';
  id: string;
}

it('hot Actions A/B làm Effect chỉ xuất loaded B', () => {
  const scheduler = new TestScheduler((a, b) =>
    expect(a).toEqual(b)
  );

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('-a---b----|', {
      a: { type: 'load', id: 'A' } as LoadRequested,
      b: { type: 'load', id: 'B' } as LoadRequested
    });

    const httpA$ = cold('------x|', {
      x: { id: 'A' } as Detail
    });
    const httpB$ = cold('--y|', {
      y: { id: 'B' } as Detail
    });

    const output$ = actions$.pipe(
      switchMap(action =>
        (action.id === 'A' ? httpA$ : httpB$).pipe(
          map(detail => ({
            type: 'loaded' as const,
            id: detail.id
          }))
        )
      )
    );

    // A trigger ở frame 1. B trigger ở frame 5.
    // A chưa trả vì cần 6 frames -> bị hủy tại 5.
    // B trả sau 2 frames -> output tại frame 7.
    // Actions complete frame 10 -> output complete frame 10.
    expectObservable(output$).toBe('-------s--|', {
      s: { type: 'loaded', id: 'B' } as LoadSucceeded
    });

    expectSubscriptions(httpA$.subscriptions)
      .toBe('-^---!'); // A: subscribe 1, cancel 5.

    expectSubscriptions(httpB$.subscriptions)
      .toBe('-----^--!'); // B: subscribe 5, complete 8.
  });
});
```

Đây là **unit test logic RxJS của Effect**. Trong project thật còn cần test rằng `ofType` chọn đúng action, mapping đúng action classes/creators và provider wiring đúng.

### 20.2. `provideMockActions` khi cần test NgRx Effect instance

Với NgRx Effect được khai báo trong một class injectable, thường dùng:

```ts
import { provideMockActions } from '@ngrx/effects/testing';

// Trong TestBed của Effect:
// providers: [
//   MyEffects,
//   { provide: DetailApi, useValue: apiSpy },
//   provideMockActions(() => actions$)
// ]
```

`actions$` là Observable do test kiểm soát, có thể gán từ `hot(...)` **trong `scheduler.run`** tùy cấu trúc spec. API spy nên trả Observable cold tạo bởi `cold(...)` trong cùng TestScheduler, để mỗi inner có lịch riêng. Khi kiểm typed actions, `expectObservable(effect.load$)` phải mong đúng **action objects** mà Effect thực sự phát.

**Không gộp Action stream và HTTP thành một hot timeline duy nhất.** Làm thế che mất chính hành vi subscription/cancellation của flattening operator cần kiểm.

### 20.3. Error của API mock và Effects tiếp tục nhận action mới

Cho A lỗi trước khi B đến và B thành công, test cần phân biệt:

- A phát `detailFailed(A)` ở đúng frame lỗi.
- B vẫn tạo HTTP subscription sau đó.
- Outer Effect **không complete ngay khi A lỗi** nếu vẫn đang lắng nghe Actions.

Nếu `catchError` đặt ngoài `switchMap` rồi trả một Observable complete, Effect có thể không còn nhận B. Một test chỉ bắn một action A không tìm được regression này.

### 20.4. NgRx Store selectors không giống NgRx Actions

Store giữ **state hiện hành**; Effects lắng nghe **events**. Hai thứ có thể cùng dùng Observable nhưng semantics khác:

| Dữ liệu | Cách mô hình thường hợp lý |
|---|---|
| `Actions`/button click | Hot timeline không replay tùy ý |
| `selectProducts` từ NgRx Store | Current-state source, có giá trị khi subscribe |
| HTTP GET của Effect | Cold inner Observable per request |
| WebSocket update broadcast | Hot push stream, có thể có reconnect/replay policy |
| NgRx Signal/`selectSignal` | Đọc giá trị đồng bộ; test state updates qua Store/TestBed, không ép Signal thành hot stream không replay |

Khi unit test data owner, đừng chỉ kiểm streams: reducer/state machine cần test riêng cho stale response, request IDs và bất biến.

## 21. Tránh false positive do mutation, side effect và clock không thống nhất

Virtual time giúp giảm flakiness nhưng **không tự làm code đúng**.

### 21.1. TestScheduler không deep-clone mọi emitted object

Một lỗi tinh vi: cùng object/mảng được mutate rồi phát nhiều lần.

```ts
import { scan } from 'rxjs';

// SAI: cùng accumulator array bị sửa ở mỗi emission.
const mutable$ = source$.pipe(
  scan((acc: number[], value: number) => {
    acc.push(value);
    return acc;
  }, [])
);
```

Nếu test scheduler hoặc matcher lưu reference emitted value để so sánh cuối lượt, mảng từng phát trước đó có thể đã bị mutation về nội dung mới, gây một test **pass giả** hoặc kết quả rất khó hiểu.

Thay bằng:

```ts
const immutable$ = source$.pipe(
  scan(
    (acc: readonly number[], value: number) =>
      [...acc, value],
    [] as readonly number[]
  )
);
```

Đây cũng là nguyên tắc tương thích với Angular OnPush và NgRx reducers: mỗi transition cần tạo dữ liệu mới khi nội dung thay đổi. Với nested objects, sao chép đúng tầng bị chỉnh, không chỉ array ngoài cùng.

### 21.2. Đừng dùng `Date.now()` như thời gian test

```ts
// Không bảo đảm cùng virtual clock:
map(event => ({ ...event, at: Date.now() }))
```

`TestScheduler` có virtual clock nhưng `Date.now()` trong code application không tự bị thay bằng nó. Nếu logic phụ thuộc thời điểm, inject một `Clock`/scheduler abstraction hoặc dùng API RxJS hỗ trợ scheduler, rồi test logic theo một nguồn thời gian rõ.

### 21.3. Không gọi subscribe ngoài lịch test rồi so expected giả

```ts
scheduler.run(({ cold, expectObservable }) => {
  const source$ = cold('--a-|', { a: 1 });

  // Không tạo thêm subscription thủ công chỉ để “kickstart”
  // source, trừ khi test đang cố ý kiểm side effect của nó.
  // source$.subscribe();

  expectObservable(source$).toBe('--a-|', { a: 1 });
});
```

Với cold source, mỗi `subscribe()` có thể tạo **một producer khác**. Nếu tự subscribe ngoài `expectObservable`, số lần gọi API/timer trong test có thể tăng. Khi đó `expectSubscriptions` cũng phải phản ánh mọi subscription thực sự, không chỉ một cái bạn “nghĩ” mình đã tạo.

### 21.4. Dùng `fakeAsync/tick` và TestScheduler cùng lúc chỉ khi hiểu rõ clock

Angular `fakeAsync/tick` kiểm soát các macro/microtasks trong Zone test (trong môi trường hỗ trợ). `TestScheduler.run` kiểm soát virtual scheduler của RxJS. Hai cơ chế **không mặc nhiên là một clock duy nhất**.

Nếu test có:

- RxJS `debounceTime` → ưu tiên một marble spec thuần.
- `HttpClient` → dùng `HttpTestingController`.
- Component lifecycle/Router → dùng TestBed/fixture/RouterTestingHarness.
- Native Promises hoặc timers ngoài RxJS → cân nhắc công cụ fake-time đúng API.

Không lồng nhiều fake-clock helpers để “đợi cho chắc” nếu không có cơ chế phối hợp được kiểm chứng.

### 21.5. Dùng scheduler nhất quán trong implementation

Một operator có scheduler tùy chọn, nhưng code tự dùng `setTimeout` hoặc `Promise.then` bên ngoài pipeline thì TestScheduler không làm mọi thứ virtual. Ví dụ `debounceTime(250)` chạy trên scheduler RxJS có thể test bằng marbles, còn callback dùng `window.setTimeout` riêng có thể vẫn là real timer.

Trong những phần logic yêu cầu test định lượng thời gian, **inject scheduler** hoặc gom việc lên RxJS operators; tách browser APIs ra một adapter để test theo tầng.

### 21.6. Chú ý completion và notifier ở cùng frame

Hai notifications phát cùng virtual frame có thể phụ thuộc thứ tự lập lịch, nhất là:

- Source emit và stop notifier emit đồng thời.
- Outer action mới và inner request complete cùng frame.
- `debounceTime` deadline trùng emission mới.

Nếu không cần kiểm thứ tự ranh giới, **tránh đặt các event đúng cùng frame**. Nếu cần, viết rõ test về thứ tự theo hợp đồng operator và chỉ ra tại sao hành vi ấy ổn định.

## 22. Mẫu quyết định: nên dùng hot, cold hay source có replay?

| Bối cảnh | Source khi test | Lý do | Điều cần assert |
|---|---|---|---|
| User click nút Save | `hot()` | Click đã qua không được replay cho listener mới | Action chỉ được xử lý khi đang nghe |
| `FormControl.valueChanges` | `hot()` | Phát các lần đổi, không toàn bộ lịch sử | Chỉ events sau subscribe |
| Giá trị FormControl ban đầu | `BehaviorSubject` hoặc `startWith`/`defer` | Current value lúc subscribe | Giá trị đầu + changes |
| NgRx Actions | `hot()` | Shared action timeline | `ofType`, flattening, no stale action |
| `HttpClient.get` | `cold()` mock hoặc HTTP testing backend | Mỗi subscription bắt đầu request | Số calls, cancel, output |
| Hàm `defer(() => ...)` | `cold()` hoặc factory spy | Factory chạy lúc subscribe | Calls per subscription |
| Router param change | Current-state stub + future events | Cần ID ban đầu và ID mới | Reuse component A→B |
| `Subject` event bus | `hot()` hoặc Subject thật | Không replay quá khứ | Late subscriber miss |
| `BehaviorSubject` state | BehaviorSubject thật | Replay current value | Late subscriber nhận giá trị cuối |
| `share()` trên cold stream | `cold().pipe(share())` | Producer chung khi connected | Một upstream, không replay |
| `shareReplay(1)` | `cold().pipe(shareReplay(...))` | Producer chung, có buffer | Late subscriber nhận buffer |
| Polling chỉ khi view visible | Cold interval + subscription/stop | Teardown theo owner | `expectSubscriptions` |
| WebSocket broadcast | `hot()`; có reconnection model riêng | Timeline chung giữa subscribers | Không double-connect, teardown |
| NgRx Store `select` | Store/TestBed hoặc replaying source | Current state, không phải event log | Initial + next state |
| Angular Signal computed | Unit test Signal/computed trực tiếp | Đọc đồng bộ, không phụ thuộc subscribe marble | Recompute khi input đổi |

**Nguyên tắc thực hành:** mô hình theo **nguồn production và hợp đồng subscription**, không mô hình theo tên operator đang muốn test. Nếu bạn đang test `switchMap` của HTTP search, hot trigger + cold requests thường mô tả đúng hơn hai hot streams.

## 23. Quy trình thiết kế một marble test có thể review

Khi một test marble khó hiểu, dùng trình tự sau.

### Bước 1: Liệt kê producers và xác định ownership

```text
Producer #1: input.valueChanges
  - Hot event stream
  - Emission mới khi user gõ
  - Owner: FormControl/component

Producer #2: api.search(query)
  - Cold Observable per request
  - Chỉ chạy khi subscribe
  - Owner: một inner của switchMap

Producer #3: cache hoặc selected state
  - Có thể replay value hiện hành
  - Owner: service/Store, không phải click stream
```

Nếu một pipeline có nhiều nguồn, **đánh nhãn cho từng nguồn**, không đánh nhãn cả bài “hệ thống này hot”.

### Bước 2: Vẽ thời điểm subscribe/unsubscribe

```text
hot input:    a---b----|
cold A:      ^---!       (B hủy A)
cold B:          ^------!
result:      ----------B|
```

Ghi rõ `^` và `!` trước khi viết expected output. Những test kiểm async request mà không nêu lúc unsubscribe thường rất dễ sai.

### Bước 3: Viết expected values và subscriptions độc lập

```ts
expectObservable(result$).toBe('...', { /* values */ });

expectSubscriptions(requestA$.subscriptions)
  .toBe('^---!');

expectSubscriptions(requestB$.subscriptions)
  .toBe('----^------!');
```

Nếu output đúng nhưng subscription sai, có thể đang xảy ra **leak** hoặc request cũ tiếp tục chạy. Không bỏ assertion subscription chỉ để test pass nếu cancellation là một phần yêu cầu.

### Bước 4: Kiểm các nhánh biên

Ít nhất nên có:

- Source không phát giá trị.
- Subscriber đến muộn.
- Unsubscribe trước emission.
- Inner error rồi có trigger tiếp theo.
- Clear/null input trong lúc inner pending.
- Hai subscribers đồng thời.
- Source complete nhưng inner còn pending.
- Lỗi đến gần cùng lúc với stop/next trigger (nếu domain cần).

### Bước 5: Tách kiến trúc ra nhiều tầng test

| Tầng | Câu hỏi | Công cụ |
|---|---|---|
| Pure RxJS | `switchMap` có cancel? debounce ra gì? | `TestScheduler.run` |
| Angular HTTP adapter | GET đúng URL? unsubscribe có cancel? | `HttpTestingController` |
| Component | DestroyRef có dọn subscription? | TestBed/fixture |
| NgRx Effect | Action vào đúng, output action nào? | `provideMockActions`, TestScheduler, API spy |
| NgRx reducer | Stale result có bị bỏ? | Pure reducer tests |
| Store/Signal template | Khi state đổi, OnPush hiển thị gì? | Store + TestBed/change detection |
| Backend contract | Retry có idempotent? version/check quyền? | Integration tests thật |

Không buộc một marble test gánh luôn network, Router, DOM và backend. Test nhỏ có ranh giới rõ dễ giữ đúng hơn một test lớn dùng nhiều clock.

### Bước 6: Đặt tên test theo hành vi, không chỉ operator

Chưa rõ:

```ts
it('should use switchMap', () => { /* ... */ });
```

Rõ hơn:

```ts
it('ID B đến khi GET A pending thì hủy A và chỉ hiển thị B',
   () => { /* ... */ });
```

Tên hành vi cho biết **vì sao operator được chọn** và loại regression cần ngăn.

## 24. Bài tập thực hành

### Bài A — Hai subscribers đến lệch nhau: hot hay cold?

Cho hai sources cùng diagram `'--a-b-|'`. Subscriber S1 vào frame 0; S2 vào frame 3.

1. Viết expected output của S2 nếu source **cold**.
2. Viết expected output của S2 nếu source **hot**.
3. Viết `expectSubscriptions` cho từng source.
4. Giải thích vì sao `a` có hoặc không có trong output S2.

<details>
<summary>Đáp án bài A</summary>

**Cold:** mỗi subscription phát lại timeline từ lúc subscribe. S2 bắt đầu frame 3, a phát frame 5, b frame 7, complete frame 9.

```ts
const source$ = cold('--a-b-|', { a: 'A', b: 'B' });

expectObservable(source$).toBe('--a-b-|', {
  a: 'A', b: 'B'
});
expectObservable(source$, '---^').toBe('-----a-b-|', {
  a: 'A', b: 'B'
});
expectSubscriptions(source$.subscriptions).toBe([
  '^-----!',
  '---^-----!'
]);
```

**Hot:** source phát a ở frame 2, b frame 4, complete frame 6 trên timeline chung; S2 vào frame 3 nên bỏ lỡ a.

```ts
const source$ = hot('--a-b-|', { a: 'A', b: 'B' });

expectObservable(source$).toBe('--a-b-|', {
  a: 'A', b: 'B'
});
expectObservable(source$, '---^').toBe('----b-|', {
  b: 'B'
});
expectSubscriptions(source$.subscriptions).toBe([
  '^-----!',
  '---^--!'
]);
```

Trong spec thực tế, hai đoạn trên cần hai biến/scope riêng nếu đều tên `source$`. Không cần sleep thật: toàn bộ timing nằm trong `TestScheduler.run`.

</details>

### Bài B — Test việc hủy request khi user gõ từ khóa mới

User gõ `A` tại frame 1, `B` tại frame 5; GET A cần 6 frames mới có result, GET B cần 2 frames. Actions/inputs là hot, GETs là cold.

1. Toán tử nào phù hợp để chỉ hiện kết quả B?
2. Request A unsubscribed ở frame nào?
3. Kết quả B được phát ở frame nào?
4. Viết `expectObservable` và `expectSubscriptions` cho cả hai HTTP mocks.

<details>
<summary>Đáp án bài B</summary>

`switchMap` phù hợp với chính sách **latest wins**. B đến frame 5 nên A unsubscribe frame 5; GET B là cold và phát sau 2 frames ở frame 7. Vì outer input complete frame 10 và B inner complete frame 8, output complete frame 10.

```ts
scheduler.run(({
  hot, cold, expectObservable, expectSubscriptions
}) => {
  const query$ = hot('-a---b----|', {
    a: 'A', b: 'B'
  });

  const a$ = cold('------x|', { x: 'A result' });
  const b$ = cold('--y|', { y: 'B result' });

  const result$ = query$.pipe(
    switchMap(query => query === 'A' ? a$ : b$)
  );

  expectObservable(result$).toBe('-------y--|', {
    y: 'B result'
  });

  expectSubscriptions(a$.subscriptions)
    .toBe('-^---!');
  expectSubscriptions(b$.subscriptions)
    .toBe('-----^--!');
});
```

Assertion output bảo vệ UI. Assertion subscription bảo vệ cancellation. Test này chỉ chứng minh unsubscribe client, không phải server đã rollback một command.

</details>

### Bài C — `share` khác `shareReplay` với subscriber muộn

Nguồn ban đầu cold `'--a-b-|'`. S1 subscribe tại frame 0, S2 subscribe tại frame 3.

1. Nếu dùng `share()`, S2 nhìn thấy gì?
2. Nếu dùng `shareReplay({bufferSize:1, refCount:true})`, S2 nhìn thấy gì?
3. Cả hai trường hợp có bao nhiêu upstream subscriptions khi S1/S2 cùng active?
4. Nếu S3 subscribe sau completion, có thể nhận dữ liệu gì với `shareReplay`?

<details>
<summary>Đáp án bài C</summary>

- Với `share()`, a đã phát ở frame 2, S2 vào frame 3 nên không được replay a. S2 chỉ nhận b ở frame 4 rồi complete frame 6: `'----b-|'`.
- Với `shareReplay(1)`, S2 nhận a được cache ngay frame 3 rồi b frame 4: `'---ab-|'`.
- Với một S1 đã kích hoạt upstream và cả hai cùng active, cold upstream được subscribe **một lần**, kiểm bằng `expectSubscriptions(source$.subscriptions).toBe('^-----!')`.
- Với một `shareReplay(1)` đã source complete thành công, S3 vào frame 8 có thể nhận cached b rồi complete ngay: `'--------(b|)'`.

```ts
const source$ = cold('--a-b-|', { a: 'A', b: 'B' });
const shared$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

expectObservable(shared$).toBe('--a-b-|', {
  a: 'A', b: 'B'
});
expectObservable(shared$, '---^')
  .toBe('---ab-|', { a: 'A', b: 'B' });
expectObservable(shared$, '--------^')
  .toBe('--------(b|)', { b: 'B' });
expectSubscriptions(source$.subscriptions)
  .toBe('^-----!');
```

Chú ý: `refCount:true` không tự suy ra chính sách cache TTL. Cần test thêm khi **tất cả subscribers unsubscribe trước source completion** nếu ứng dụng dựa vào reset upstream.

</details>

### Bài D — Chọn đúng source cho Angular và xử lý input rỗng

Một trang Angular có `FormControl.valueChanges`, `ActivatedRoute.paramMap`, `HttpClient.get` và một NgRx Effect lắng nghe `Actions`. Trả lời:

1. Nguồn nào nên mô hình là hot event stream, nguồn nào là cold request?
2. Vì sao `paramMap` không nhất thiết mô hình đúng bằng một hot stream không replay?
3. Đoạn `filter(Boolean), switchMap(api.search)` sai ở đâu khi user clear input?
4. Đề xuất test nào cho RxJS logic và test nào cho Angular integration.

<details>
<summary>Đáp án bài D</summary>

1. `valueChanges` và `Actions` là những event streams đang diễn ra → `hot()` thường phù hợp. `HttpClient.get` là cold per subscription → `cold()` mock khi test flattening, hoặc `HttpTestingController` trong Angular integration. Router `paramMap` phản ánh current route state và các thay đổi tiếp theo, cần source có semantics current value.
2. Một component vào route muộn vẫn cần biết **ID hiện hành**; dùng `BehaviorSubject(convertToParamMap(...))` hoặc Router test harness để mô hình initial state + updates, không chỉ một click-like hot stream bỏ hết lịch sử.
3. Khi query trở thành `''`/`null`, `filter(Boolean)` bỏ trigger trước `switchMap`. Inner request cũ có thể không bị hủy. Đưa nhánh empty vào trong `switchMap`, trả `EMPTY` và reset UI state; assert subscription A kết thúc đúng frame clear.
4. **Marble unit test**: hot valueChanges, cold api.search, `switchMap` hủy A, input rỗng, debounce, error→retry. **Angular integration test**: `HttpTestingController` xác minh URL và `cancelled`, TestBed/fixture xác minh `takeUntilDestroyed`, RouterTestingHarness xác minh param change và component reuse, NgRx Effect test xác minh mapping typed actions và reducer guard cho stale results.

</details>

## 25. Checklist mô hình hóa hot/cold source trong test

**Hiểu nguồn**

- [ ] Đã xác định producer bắt đầu lúc nào: định nghĩa Observable, lúc subscribe hay từ external event?
- [ ] Mỗi subscriber có producer riêng hay cùng một producer?
- [ ] Subscriber đến muộn có nhận lại quá khứ, current value hay chỉ event tương lai?
- [ ] Source có thể complete/error hay chạy lâu vô hạn?
- [ ] `HttpClient` cold có bị chia sẻ bởi `share`/`shareReplay` hay cache layer khác không?
- [ ] Một `Subject` hot có bị nhầm với `BehaviorSubject`/`ReplaySubject` không?

**Marble và TestScheduler**

- [ ] Đang dùng `TestScheduler.run` nhất quán?
- [ ] Hiểu `-` là virtual frame, `|` complete, `#` error?
- [ ] Hiểu `^` trong hot source khác `^` trong subscription diagram?
- [ ] `!` chỉ dùng trong subscription diagram?
- [ ] Expected marbles được tính theo **frame tuyệt đối** sau subscription?
- [ ] Event cùng frame/group `(...)` có được lý giải rõ?
- [ ] Giá trị trong `values` mapping đúng kiểu sau operator?
- [ ] Test có `expectSubscriptions` khi cleanup là yêu cầu?

**Operator và cancellation**

- [ ] `switchMap` có thực sự unsubscribe request A khi query B đến?
- [ ] Input rỗng có đi tới `switchMap` để hủy request cũ?
- [ ] `debounceTime` đã được test bằng virtual time thay vì sleep?
- [ ] `takeUntil` dừng khi notifier phát `next`; không nhầm notifier complete trống?
- [ ] `catchError` trong inner giữ outer event stream hoạt động sau lỗi?
- [ ] `exhaustMap/concatMap/mergeMap` được chọn theo policy concurrency?
- [ ] Có phân biệt unsubscribe client với backend đã rollback mutation?

**Angular và NgRx**

- [ ] `FormControl.valueChanges` được coi là event stream, initial value thêm có chủ đích?
- [ ] `ActivatedRoute.paramMap` test được cả ID ban đầu và ID mới?
- [ ] NgRx `Actions` hot không bị nhầm với Store selector current-state stream?
- [ ] HTTP API mock trả cold Observable per request trong Effect test?
- [ ] `HttpTestingController` dùng để kiểm GET thực của Angular HttpClient?
- [ ] `takeUntilDestroyed`/component destroy được kiểm bằng TestBed đúng owner?
- [ ] OnPush/Signals đọc state được kiểm riêng ở tầng component/Store nếu cần?

**Giảm test flakiness và false positives**

- [ ] Không dùng real `setTimeout`/`sleep` để “chờ” marble output?
- [ ] Không trộn `fakeAsync/tick` với TestScheduler mà không hiểu clock?
- [ ] Không mutate object/array đã phát qua Observable và làm sai recorded values?
- [ ] Không tự tạo subscription thừa trong test mà quên assert source subscriptions?
- [ ] Không cho subscriber đăng ký cùng frame với boundary event nếu không kiểm thứ tự rõ?
- [ ] Không phụ thuộc `Date.now()` khi implementation cần virtual scheduler?
- [ ] Test có nhánh lỗi, hoàn tất, hủy và subscriber đến muộn?

**Tự kiểm lần cuối**

- [ ] Nếu đổi `hot` ↔ `cold` trong test, expected values/subscriptions có đổi theo đúng hợp đồng?
- [ ] Test bảo vệ cả **kết quả**, **số upstream subscriptions** và **thời điểm dừng** khi cần?
- [ ] Các ví dụ chọn source dựa trên behavior production thay vì chỉ để test pass?
- [ ] Những gì marbles không chứng minh (HTTP thật, backend commit, Angular view lifecycle) đã có test ở tầng phù hợp?

**Ghi nhớ:** `cold()` mô hình **mỗi subscription có một timeline phát riêng**, còn `hot()` mô hình **một timeline chung** mà subscriber đến muộn có thể bỏ lỡ event. **Hot không đồng nghĩa không replay**: `BehaviorSubject`, `ReplaySubject` và `shareReplay` cần test giá trị hiện hành/buffer riêng. Với Angular, input/Actions thường là trigger hot và HTTP trả về là cold inner stream; hãy dùng `TestScheduler.run` để kiểm logic RxJS, `expectSubscriptions` để kiểm hủy nguồn, và `HttpTestingController`/TestBed để chứng minh các kết nối lifecycle thực. Khi test mô hình đúng subscription, bạn có thể phát hiện race, request thừa và cleanup sai **trước khi** chúng thành lỗi khó tái hiện trên UI.

---

### Tài liệu tham khảo

- [RxJS — Testing RxJS Code with Marble Diagrams](https://rxjs.dev/guide/testing/marble-testing): TestScheduler, cú pháp marbles và virtual time.
- [RxJS — TestScheduler API](https://rxjs.dev/api/testing/TestScheduler): `run`, `cold`, `hot`, `expectObservable`, `expectSubscriptions`.
- [RxJS — Observable](https://rxjs.dev/guide/observable): subscriptions và producer semantics.
- [RxJS — Subject](https://rxjs.dev/guide/subject): Subject, BehaviorSubject, ReplaySubject và multicasting.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `mergeMap`, `concatMap`, `exhaustMap`, `debounceTime`, `takeUntil`.
- [Angular — HttpClient](https://angular.dev/guide/http): HTTP Observables và request lifecycle.
- [Angular — Testing HTTP](https://angular.dev/guide/http/testing): `HttpTestingController`, số request và cancel.
- [Angular — Reactive forms](https://angular.dev/guide/forms/reactive-forms): `FormControl.valueChanges`.
- [Angular — Router testing](https://angular.dev/guide/routing/testing): testing navigation và Router state.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed`, `toSignal` và vòng đời.
- [NgRx — Effects](https://ngrx.io/guide/effects): `Actions`, `ofType`, HTTP và cancellation.
- [NgRx — Effects testing](https://ngrx.io/guide/effects/testing): `provideMockActions` và unit tests.
