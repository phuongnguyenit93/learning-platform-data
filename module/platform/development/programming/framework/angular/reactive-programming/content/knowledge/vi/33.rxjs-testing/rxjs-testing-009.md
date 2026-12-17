# Phân biệt thời gian ảo với Promise hoặc tác vụ ngoài scheduler kiểm thử

Một form tìm kiếm trong Angular nhận từ khóa `angular` rồi rất nhanh đổi sang `rxjs`. Code dùng `debounceTime(20)` và `switchMap` để hủy GET cũ. Bạn viết marble test với `TestScheduler.run()`, thấy kết quả được kiểm tra trong vài phần nghìn giây. Sau đó bạn thay API giả lập `cold('---a|')` bằng `Promise.resolve(data)` được bọc trong `from(...)`. Test bỗng không phát giá trị theo marble mong đợi, mặc dù production vẫn chạy.

Đây không phải dấu hiệu `Promise` “lỗi” hay `TestScheduler` “thiếu flush”. **TestScheduler chỉ mô phỏng thời gian của những tác vụ đã nằm trong hệ thống lịch của RxJS.** Promise chạy trên **microtask queue của JavaScript**, HTTP/fetch và callback DOM thuộc hệ thống tác vụ khác; chúng không tự biến thành virtual-time actions khi được đưa vào Observable. Ngược lại, `timer`, `interval`, `debounceTime`, `delay` và những operator dùng RxJS schedulers thường có thể được kiểm tra đồng bộ trong `TestScheduler.run()`.

Bài thuộc chương **Kiểm thử RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Mục tiêu trực tiếp của bài là **phân biệt thời gian ảo với Promise hoặc tác vụ nằm ngoài scheduler kiểm thử**, rồi chọn đúng tầng test để không có kết quả giả, race hoặc lời khẳng định sai về cancellation.

> **Phạm vi API:** ví dụ ưu tiên RxJS 7.x `TestScheduler.run`, Angular standalone/HttpTestingController và TypeScript. Ở `run` mode, một marble frame tương ứng một **mili giây ảo**; không đồng nhất nó với đồng hồ máy tính. Nếu dự án dùng RxJS/Angular/test runner phiên bản khác, đối chiếu API và scheduler semantics thực cài. Các URL, dữ liệu, mã sản phẩm và giá VND ở bài là giả định học tập; không có backend thật. Không có yêu cầu bổ sung từ `SPECIAL_NOTE`.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích **virtual frame**, RxJS scheduler queue, JavaScript microtask queue, browser timer và HTTP callback khác nhau thế nào.
2. Biết `TestScheduler.run` quản lý những gì: `cold`, `hot`, `timer`, `interval`, `debounceTime`, `delay`, `switchMap` phối hợp Observable giả và các operator dùng RxJS scheduler.
3. Phân biệt thời gian ảo do `run()` flush với thời gian thật của `Promise.then`, `async/await`, `fetch`, native `setTimeout` và sự kiện DOM.
4. Đọc ký pháp marble `-`, `a`, `|`, `#`, `(ab)`, `^`, `!`, `10ms` và hiểu `expectObservable` so với `expectSubscriptions`.
5. Viết test marble có kiểm tra **giá trị, thời điểm và unsubscribe** của HTTP Observable giả.
6. Nêu vì sao `from(Promise.resolve(...))` hoặc `switchMap(async ...)` không tạo timeline đáng tin trong `TestScheduler.run`.
7. Giải thích `firstValueFrom`/`lastValueFrom` chuyển Observable thành Promise, nhưng **continuation của Promise không nằm trong TestScheduler queue**.
8. Biết sử dụng `async/await`, Promise-controlled fake, `HttpTestingController.flush` hoặc `fakeAsync/flushMicrotasks/tick` khi phù hợp môi trường thay cho marble test.
9. Tránh trộn `TestScheduler`, Zone `fakeAsync` và fake timers của Jest/Vitest một cách không có kế hoạch.
10. Phân biệt “unsubscribed HTTP client” với “server đã dừng công việc”.
11. Viết API có boundary injectable để thay **Promise/HTTP thật bằng Observable cold** khi kiểm tra operator.
12. Kiểm thử retry/backoff, timeout và các thao tác dùng clock được inject.
13. Phân biệt test thuần RxJS, integration Angular HTTP và NgRx Effect; biết trách nhiệm mỗi tầng.
14. Chỉ ra anti-pattern làm test treo, pass giả, lệch frame hoặc đợi thời gian thật không cần thiết.
15. Giải bài thực hành có timeline, dự đoán sự kiện/response bị hủy và chọn loại kiểm thử chính xác.

## 2. Ba “đồng hồ” xuất hiện trong một luồng RxJS

### 2.1. Đồng hồ và hàng đợi không phải một thứ

| Cơ chế | Ai quản lý lịch chạy? | `TestScheduler.run` điều khiển trực tiếp? | Cách test phù hợp |
| --- | --- | --- | --- |
| `cold('---a|')` | TestScheduler virtual actions | **Có** | Marble `expectObservable` |
| `hot('--a---b|')` | TestScheduler virtual emissions | **Có** | Marble, có thể kiểm subscriptions |
| `timer(30)`, `interval(10)` | RxJS `asyncScheduler` mặc định | **Có trong run mode** | Marble/time progression |
| `debounceTime(20)`, `delay(20)` | RxJS scheduler mà operator dùng | **Có trong run mode** | Marble theo frame |
| `switchMap` giữa cold Observables | RxJS subscriptions; emissions đã được test scheduler cấp | **Có nếu inner cũng virtual** | `expectSubscriptions` và values |
| `Promise.resolve().then(...)` | JavaScript Promise microtask queue | **Không** | `await`/async test hoặc Zone-supported fakeAsync |
| `async function` / `await` | Promise microtasks | **Không** | Async test, controlled promises |
| `fetch(...)` | Browser/host network + Promise | **Không** | Mock fetch/port, integration |
| Native `setTimeout` tự gọi trong code | Host timers, không đi qua RxJS scheduler | **Không mặc định** | Fake timers/Zone fakeAsync |
| Angular `HttpClient` response | HTTP backend/network hoặc test backend | **Không tự virtual hóa** | `HttpTestingController` |
| User click, Router navigation | DOM/Router/platform | **Không** | Component/Router harness/E2E |
| `Date.now()`, `performance.now()` | Host wall-clock | **Không biến thành frame ảo** | Inject clock, kiểm tra bằng fake |
| DOM render/change detection | Angular render/lifecycle | **Không** | Angular TestBed/harness |
| `animationFrameScheduler` | Lịch khung hình của RxJS/host | **Cần hỗ trợ riêng** | `animate` helper hoặc browser fake theo mục 18 |

Tại thời điểm test, **một số nguồn có thể được ảo hóa trong khi nguồn khác vẫn thật**. Dùng `from(fetch(...))` đặt bên trong `switchMap` không làm thời gian fetch trở thành virtual chỉ vì outer stream đang chạy dưới `TestScheduler`.

### 2.2. Mô hình sự kiện

```mermaid
flowchart TD
  T["TestScheduler.run()"] --> VF["Virtual frames"]
  VF --> COLD["cold/hot Observables"]
  VF --> RX["RxJS scheduled timer/delay/debounce"]
  COLD --> MARBLE["expectObservable / expectSubscriptions"]
  RX --> MARBLE

  JS["JavaScript host event loop"] --> PROM["Promise microtasks"]
  JS --> NATIVE["Native setTimeout / fetch"]
  JS --> DOM["DOM / browser events"]
  PROM -. "Không tự chuyển thành virtual frame" .-> MARBLE
  NATIVE -. "Không tự chuyển thành virtual frame" .-> MARBLE
  DOM -. "Không tự chuyển thành virtual frame" .-> MARBLE

  HTTP["Angular HttpTestingController"] -->|flush do test điều khiển| COMP["HTTP integration assertions"]
```

### 2.3. Một cách hình dung khác

```text
Virtual time của TestScheduler:
  frame 0  → RxJS scheduled action
  frame 5  → RxJS scheduled next
  frame 20 → RxJS debounce timer
  frame 30 → virtual completion
  (toàn bộ có thể chạy đồng bộ khi run() flush)

Native JavaScript event loop:
  Call stack kết thúc
  ↓
  Promise microtask callbacks
  ↓
  Host timers / network events / UI events theo host
  (không chịu sự điều khiển của TestScheduler)
```

Từng môi trường runtime có chi tiết event loop khác nhau; sơ đồ là **ranh giới ownership của thời gian**, không phải định nghĩa tổng quát rằng một microtask luôn đến trước mọi loại task trong tất cả host.

## 3. `TestScheduler.run` làm gì và không làm gì?

Trong RxJS 7, `TestScheduler` kế thừa scheduler thời gian ảo. Khi gọi `run(callback)`:

1. Chế độ run tạm dùng **1 frame = 1 virtual millisecond** trong cú pháp marble.
2. Các helper `cold`/`hot` tạo những Observables có emissions được lập lịch trên TestScheduler.
3. Các RxJS schedulers phổ biến dùng cho timer/operator (như `asyncScheduler`) được **delegate tạm** vào TestScheduler trong run.
4. `expectObservable` và `expectSubscriptions` đăng ký những assertions sẽ được đánh giá khi scheduler flush.
5. Khi callback `run` trả về **đồng bộ**, scheduler tự flush các actions trong khoảng được kiểm thử.
6. Scheduler khôi phục delegate/cấu hình run sau đó.

**Không** có bước “tự chờ microtask Promise, network response, Router hoặc DOM”. Callback `run` **không phải một async environment thay cho JavaScript host**.

### 3.1. Test tối giản về `timer`

```ts
// rxjs-testing.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { timer } from 'rxjs';

function makeScheduler(): TestScheduler {
  return new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
}

it('timer phát ở frame 5, đồng bộ trong thời gian ảo', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ expectObservable }) => {
    const source$ = timer(5);

    // 5 dấu '-' là 5 frame; (a|) cùng frame.
    expectObservable(source$).toBe('-----(a|)', {
      a: 0
    });
  });
});
```

`timer(5)` mặc định dùng RxJS asyncScheduler. Trong `run` mode, nó phát và complete tại frame 5 ảo; test không cần `setTimeout(5)` hay đợi 5 ms thật.

### 3.2. `time` và `flush`

```ts
it('time() đọc vị trí của ký hiệu complete', () => {
  makeScheduler().run(({ time, expectObservable }) => {
    const wait = time('-----|'); // 5 virtual milliseconds

    // timer dùng RxJS asyncScheduler, được ảo hóa trong run.
    const result$ = timer(wait);

    expectObservable(result$).toBe('-----(a|)', {
      a: 0
    });
  });
});
```

`time('-----|')` trả thời điểm 5 ảo; `timer(wait)` phát giá trị 0 và complete tại frame 5. Khi test `delay` hoặc nguồn có nhiều events, phải tính cả thời điểm complete theo semantics operator, không suy từ ví dụ một giá trị. `flush()` thủ công chỉ cần khi muốn assert một side effect sau khi virtual actions chạy nhưng vẫn còn ở trong callback; trong test `expectObservable` thông thường không phải tự gọi `flush`.

### 3.3. Đừng `await` bên trong `run`

```ts
// PHẢN VÍ DỤ: run không chờ async callback trước khi flush.
it.skip('SAI: callback async không phù hợp run', async () => {
  await makeScheduler().run(async ({ expectObservable }) => {
    await Promise.resolve();
    expectObservable(timer(5)).toBe('-----(a|)', {
      a: 0
    });
  });
});
```

`run` gọi callback; khi callback trả **Promise chưa settled**, scheduler không “await callback” rồi mới chạy virtual actions như nhiều người tưởng. Assertion được đăng ký sau một `await` có thể đến **sau khi `run` đã flush/khôi phục**, nên thất bại khó hiểu. Giải pháp: giữ callback `run` đồng bộ và đưa phần Promise ra async test riêng.

## 4. Ký pháp marble: thời điểm, cùng frame và subscription

| Ký pháp | Nghĩa |
| --- | --- |
| `-` | Tiến một virtual frame ở run mode |
| `a`, `b`, `x` | Một thông báo `next`, map tới value tương ứng |
| `|` | Stream complete tại frame hiện hành |
| `#` | Stream error tại frame hiện hành |
| `(ab)` | `a` và `b` được emit trong cùng virtual frame |
| `(a|)` | Emit a rồi complete cùng frame |
| `^` | Thời điểm subscribe trong subscription marbles |
| `!` | Thời điểm unsubscribe trong subscription marbles |
| `10ms` | Tiến virtual time tương ứng trong run mode |
| `hot(...)` | Source có timeline tồn tại độc lập với lúc subscribe |
| `cold(...)` | Timeline bắt đầu tính từ lúc subscribe |

### 4.1. Marble ký tự là **khoảng**, không phải giây thật

```text
Marble:       --a---b--|
Frame:        0123456789
Value:          a   b  complete
                       ^
Ở run mode: frame 2 là 2 virtual ms, frame 6 là 6 virtual ms.
```

**Lưu ý khoảng trắng** có quy tắc cú pháp đặc thù; không dựa vào indentation của Markdown để đếm frame. Khi dùng time progression như `10ms`, đọc mốc theo **số frame đã tiêu thụ**, không đếm số ký tự trong chuỗi.

### 4.2. Cold và hot khác nhau ở đâu?

```ts
it('cold bắt đầu lại từ lúc mỗi observer subscribe', () => {
  makeScheduler().run(({
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const source$ = cold('--a--|');

    // Subscription bắt đầu ở frame 3.
    expectObservable(source$, '---^-------!')
      .toBe('-----a--|');

    expectSubscriptions(source$.subscriptions)
      .toBe('---^----!');
  });
});
```

Ở đây source cold phát a **2 frames sau khi subscribe**: subscribe tại frame 3 → a tại frame 5, complete tại frame 8. `expectSubscriptions` kiểm tra khoảng subscribe→completion thực sự, không chỉ việc thấy giá trị a.

`hot` hữu ích khi test user input, action bus hoặc route changes độc lập với thời điểm subscriber bắt đầu. `cold` hữu ích làm HTTP Observable giả: khi code subscribe mới thực sự có request, và khi unsubscribe, request ấy bị cắt ở thời điểm tương ứng.

### 4.3. Tại sao phải kiểm `expectSubscriptions`?

Nếu chỉ assert output “B thành công”, một implementation có thể **vẫn để A chạy ngầm**, rồi drop output ở tầng khác. `expectSubscriptions(apiA$.subscriptions)` chứng minh A **đã unsubscribe vào thời điểm B thay thế**, không chỉ kết quả B đúng. Tuy nhiên điều này chỉ chứng minh RxJS subscription của fake source; không có nghĩa server ngoài đời đã dừng xử lý.

## 5. Ranh giới RxJS scheduler trong code thực tế

Trong `run` mode, nhiều operator time-based tự dùng TestScheduler mà không cần pass explicit scheduler. Nhưng không phải mọi thứ “trông bất đồng bộ” đều được virtual.

### 5.1. Những thứ thường kiểm bằng virtual frames

```ts
import {
  debounceTime,
  delay,
  interval,
  map,
  take,
  timer
} from 'rxjs';

it('interval và take không đợi đồng hồ thật', () => {
  makeScheduler().run(({ expectObservable }) => {
    const result$ = interval(5).pipe(
      map(i => i + 1),
      take(3)
    );

    expectObservable(result$).toBe(
      '-----a----b----(c|)',
      { a: 1, b: 2, c: 3 }
    );
  });
});
```

`interval(5)` phát tại frame 5, 10, 15; `take(3)` complete **cùng frame với lần next thứ ba**. Ký pháp `(c|)` biểu diễn rõ điều này.

### 5.2. Những thứ có thể thoát ra khỏi virtual queue

- `Promise.then`, `async/await`, `queueMicrotask`.
- Native `setTimeout/setInterval` trực tiếp, nếu code không dùng RxJS scheduler.
- `fetch` trả Promise; WebSocket thật; DOM events; Router navigation.
- Angular HttpClient thật; code Angular render/change detection.
- `Date.now()` từ host; clock không inject.
- Library bên thứ ba có bộ lập lịch riêng, ví dụ throttle dùng browser timers nội bộ.
- `requestAnimationFrame` khi code gọi native browser API thay vì một abstraction có test support.

“Bọc vào Observable” **không đổi nguồn lập lịch**. `defer(() => fetch(url))` vẫn bắt đầu fetch thật khi subscribe; `from(promise)` vẫn nhận settlement từ Promise microtask ngoài scheduler.

### 5.3. Một ví dụ code **không scheduler-controlled**

```ts
import { Observable } from 'rxjs';

function fromNativeTimer(): Observable<string> {
  return new Observable(observer => {
    const id = setTimeout(() => {
      observer.next('ready');
      observer.complete();
    }, 20);

    return () => clearTimeout(id);
  });
}
```

Trong `TestScheduler.run`, `fromNativeTimer()` **không tự chạy ở frame 20** vì `setTimeout` là timer của host. Nếu cần kiểm logic timing bằng marble, thay dependency bằng một cold Observable hoặc viết `timer(20, scheduler).pipe(map(...))` có scheduler rõ. Nếu thật sự cần xác minh native timer integration, dùng fake timers/Zone hỗ trợ.

## 6. Promise microtask nằm ngoài TestScheduler

### 6.1. `from(Promise.resolve(...))` không đồng bộ

```ts
import { from } from 'rxjs';

it('Promise.resolve vẫn đưa callback vào JS microtask queue', async () => {
  const seen: string[] = [];

  from(Promise.resolve('ready')).subscribe(value => {
    seen.push(value);
  });

  // Promise callback chưa được host chạy ở cùng call stack.
  expect(seen).toEqual([]);

  await Promise.resolve(); // Cho microtask queue tiếp tục.

  expect(seen).toEqual(['ready']);
});
```

Đây là **async test thật** của Promise contract, không phải marble. Assertion sau một `await` chạy theo host microtasks. Với Promise settlement do HTTP hoặc user event, cần mock/controlled Promise để test không phụ thuộc network.

### 6.2. Một marble test sai, có chủ ý skip

```ts
import { from } from 'rxjs';

it.skip('PHẢN VÍ DỤ: Promise không phát trong run flush', () => {
  makeScheduler().run(({ expectObservable }) => {
    const source$ = from(Promise.resolve('ok'));

    // Sai giả định: Promise sẽ phát sync tại virtual frame 0.
    expectObservable(source$).toBe('(a|)', { a: 'ok' });
  });
});
```

`TestScheduler.run` có thể flush xong ngay trước khi `Promise.then` callback được host xử lý. Khi đó assertion thấy không có `next` tại frame 0, test fail. Không chữa bằng cách thêm `flush()` lần thứ hai trong callback; đó vẫn là flush **virtual actions**, không chạy microtasks của host.

### 6.3. `from(promise, scheduler)` có đủ không?

Không. Tùy phiên bản RxJS, `from(promise, scheduler)` có thể **lập lịch việc subscribe/notify** qua scheduler, nhưng **Promise resolution** vẫn nằm trong JavaScript host microtask queue. `TestScheduler` không tự điều khiển khi một Promise pending được resolve. Nếu cần virtual hóa completion time, thay promise bằng cold Observable có timeline được kiểm soát, ví dụ `cold('---a|')`.

### 6.4. Vì sao `switchMap(async () => ...)` là điểm nguy hiểm khi test marble?

```ts
// Code production hợp lệ, nhưng thời điểm async không virtual hóa.
const actual$ = source$.pipe(
  switchMap(async text => {
    return await someAsyncFunction(text);
  })
);
```

`async function` **luôn trả Promise**. `switchMap` có thể nhận Promise như ObservableInput, nhưng emission phụ thuộc microtask/native async. Đừng viết `expectObservable(actual$).toBe('---a|')` rồi giả Promise được gắn một frame; test loại này nên tách pure RxJS orchestration khỏi adapter Promise hoặc dùng async/controlled Promise test.

### 6.5. Hủy subscription có “hủy Promise” không?

Khi `switchMap` unsubscribe `from(promise)`, subscriber cũ không còn được nhận `next`. **Nhưng Promise bản thân có thể vẫn tiếp tục công việc**, như fetch hoặc CPU/network operation bên trong async function. Nếu cần hủy request network thật, phải dùng API hỗ trợ hủy (ví dụ `AbortController` cho fetch), owner teardown và chính sách rõ; Promise không có phương thức `cancel()` chung.

## 7. `firstValueFrom` và `lastValueFrom` qua ranh giới Promise

`firstValueFrom`/`lastValueFrom` trả Promise. Observable có thể chạy trên TestScheduler nhưng kết quả `await` là JavaScript microtask — một lớp lịch khác.

### 7.1. Có thể dùng `run` để flush Observable, rồi await Promise **bên ngoài**

```ts
import { firstValueFrom, timer } from 'rxjs';

it('Observable virtual, Promise await bên ngoài run', async () => {
  const scheduler = makeScheduler();
  let result!: Promise<number>;

  scheduler.run(() => {
    // firstValueFrom subscribe timer trong run.
    // Virtual timer được flush trước khi run trả về.
    result = firstValueFrom(timer(5));
  });

  // Continuation của Promise chạy trong host microtask.
  expect(await result).toBe(0);
});
```

Test này chấp nhận được nếu hiểu rằng **hai đồng hồ khác nhau** tham gia. Nó không chứng minh chuỗi `from(result).pipe(...)` cũng được virtual hóa trong `run`, và không dùng marble để assert continuation Promise.

### 7.2. Phản ví dụ `from(firstValueFrom(...))`

```ts
// PHẢN VÍ DỤ: một Observable qua Promise làm mất tính
// thuần virtual của chuỗi, ngay cả nếu nguồn đầu là timer.
it.skip('SAI: marble trên vòng Observable→Promise→Observable', () => {
  makeScheduler().run(({ expectObservable }) => {
    const promise = firstValueFrom(timer(5));
    const roundTrip$ = from(promise);

    expectObservable(roundTrip$).toBe('-----(a|)', {
      a: 0
    });
  });
});
```

`timer(5)` phát trong virtual frame 5, Promise được resolve khi callback chạy, nhưng `from(promise)` phải đợi microtask host để phát. Vì vậy vòng chuyển đổi làm mất khả năng assert cùng virtual frame 5 trong một flush đồng bộ.

### 7.3. Promise có thể không bao giờ settle

```ts
// PHẢN VÍ DỤ: nguồn không next/complete.
const neverResolving = firstValueFrom(NEVER);

// PHẢN VÍ DỤ: lastValueFrom đợi complete.
const alsoNeverResolving = lastValueFrom(
  interval(1000)
);
```

`firstValueFrom(NEVER)` không resolve vì không có first next/complete; `lastValueFrom(interval(1000))` không resolve vì Observable không complete. Khi dùng Promise bridge, phải có policy như `take(1)`, `timeout`, `takeUntil` và `defaultValue`/error handling theo contract. Không để tests `await` vô hạn.

### 7.4. Empty Observable có ngữ nghĩa riêng

```ts
import {
  EMPTY,
  EmptyError,
  firstValueFrom,
  lastValueFrom
} from 'rxjs';

it('EMPTY không có first/last value thì Promise reject', async () => {
  await expectAsync(firstValueFrom(EMPTY))
    .toBeRejectedWithError(EmptyError);

  await expectAsync(lastValueFrom(EMPTY))
    .toBeRejectedWithError(EmptyError);
});
```

Cú pháp `expectAsync` trong ví dụ là Jasmine. Với Jest/Vitest, dùng `await expect(promise).rejects.toBeInstanceOf(EmptyError)` theo runner thực. Không suy rằng `EMPTY` sẽ resolve với `undefined` trừ khi có `defaultValue` được chỉ định.

## 8. Native timers, DOM, HTTP và những tác vụ ngoài scheduler

### 8.1. `setTimeout` không được `run` thay thế mặc định

```ts
// SAI NẾU mong setTimeout chạy ở frame 10 dưới TestScheduler.
it.skip('SAI: native timeout không phải virtual RxJS action', () => {
  makeScheduler().run(({ expectObservable }) => {
    const source$ = new Observable<number>(subscriber => {
      const id = setTimeout(() => {
        subscriber.next(1);
        subscriber.complete();
      }, 10);

      return () => clearTimeout(id);
    });

    expectObservable(source$).toBe('----------(a|)', {
      a: 1
    });
  });
});
```

Khi `run` auto-flush, native timer chưa đến thời gian nên assertion không thấy giá trị. Nếu production code cần scheduler injection, viết một adapter để dùng `timer(10,scheduler)`. Nếu production code thật sự gọi browser timer, fake timers hoặc Angular `fakeAsync` có thể kiểm tra nó với giới hạn runner tương ứng.

### 8.2. HTTP thật và `HttpTestingController`

`HttpClient.get` trả Observable, nhưng data tới từ Angular HTTP backend, **không được lập lịch bởi TestScheduler**. Trong unit Angular HTTP, TestBed inject `HttpTestingController` để test **chủ động phát `flush`** response/failure; đó là cơ chế **điều khiển nguồn**, không phải “RxJS virtual time”.

```text
component/service → HttpClient.get(...)
                 → HttpTestingController.expectOne(...)
test quyết định thời điểm:
                 → req.flush(data) / req.flush(error, status)
                 → Observable subscriber nhận dữ liệu
```

Với `debounceTime` trong cùng pipeline HTTP, có thể test phần debounce bằng marble ở tầng thuần, rồi test HTTP wiring ở tầng khác. Không cần ép Angular HttpTestingController chạy chung với `TestScheduler.run` nếu yêu cầu chỉ là “cancel GET cũ”.

### 8.3. DOM event/Router navigation

`fromEvent(button,'click')` nhận event theo lịch browser/test harness. `TestScheduler` không click button ở frame 30 cho bạn. Tách logic:

- `click$` là input Observable fake bằng `hot(...)` trong unit RxJS.
- Angular component test thực hiện `dispatchEvent(new Event('click'))` khi test DOM wiring.
- Router testing harness/E2E kiểm tra navigation/Back/Forward.
- Chỉ đưa các tác vụ RxJS scheduler-controlled vào marble test.

### 8.4. Một thư viện bên ngoài có scheduler riêng

Nếu một SDK tự gọi `queueMicrotask`/`setTimeout`/`fetch`, việc dùng nó trong `switchMap` không làm tác vụ biến thành virtual. Có thể inject **port** hoặc adapter để thay nó bằng fake Observable ở unit tests, rồi kiểm thử integration adapter độc lập.

## 9. Thiết kế API để test logic thời gian mà không cần Promise thật

Một ứng dụng tốt thường tách **orchestration** khỏi **I/O adapter**. Unit test có thể thay HTTP/Promise adapter bằng `cold Observable` điều khiển bởi TestScheduler, trong khi code production vẫn dùng Angular HttpClient.

### 9.1. Interface cổng tìm kiếm

```ts
// search-stream.ts
import {
  Observable,
  SchedulerLike,
  asyncScheduler,
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
}

export interface SearchApiPort {
  search(query: string): Observable<readonly Product[]>;
}

export type SearchView = {
  readonly kind: 'idle' | 'loading' | 'success' | 'error';
  readonly query: string;
  readonly rows: readonly Product[];
  readonly errorCode: 'network' | null;
};

const idle = (): SearchView => ({
  kind: 'idle',
  query: '',
  rows: [],
  errorCode: null
});

const loading = (query: string): SearchView => ({
  kind: 'loading',
  query,
  rows: [],
  errorCode: null
});

const success = (
  query: string,
  rows: readonly Product[]
): SearchView => ({
  kind: 'success',
  query,
  rows,
  errorCode: null
});

const failure = (query: string): SearchView => ({
  kind: 'error',
  query,
  rows: [],
  errorCode: 'network'
});

export function searchCatalog(
  input$: Observable<string>,
  api: SearchApiPort,
  debounceMs = 20,
  scheduler: SchedulerLike = asyncScheduler
): Observable<SearchView> {
  return input$.pipe(
    map(raw => raw.trim().toLocaleLowerCase('vi')),
    debounceTime(debounceMs, scheduler),
    distinctUntilChanged(),

    // Cả query rỗng cũng đi qua switchMap để
    // hủy GET trước và trả trạng thái idle.
    switchMap(query => {
      if (query.length === 0) return of(idle());

      return api.search(query).pipe(
        map(rows => success(query, rows)),
        catchError(() => of(failure(query))),
        startWith(loading(query))
      );
    })
  );
}
```

### 9.2. Tại sao đặt `catchError` **trong** `switchMap`?

Nếu GET `angular` thất bại, output chuyển sang `SearchView{kind:'error'}`, nhưng outer `input$` vẫn sống để nhận `rxjs` và retry. Nếu `catchError` nằm **ngoài toàn bộ pipe** rồi trả `of(error)`, outer stream có thể complete và không nhận input tiếp theo.

### 9.3. Tại sao không `filter(query.length>0)` trước `switchMap`?

Nếu user xóa input về chuỗi rỗng, lọc bỏ event trước `switchMap` khiến GET query trước **không bị hủy**. Ở đây nhánh `query===''` trả `idle` sau khi outer `switchMap` hủy inner cũ. UX có thể cần **hủy ngay** khi input trở thành rỗng thay vì đợi `debounceTime`; khi đó tách command clear khỏi nhánh debounce (được thảo luận ở mục 12).

### 9.4. Producer/consumer roles

`searchCatalog` trả Observable **chưa subscribe**, không tự giữ dữ liệu global. Angular component có thể dùng `toSignal` hoặc `AsyncPipe` để subscribe theo lifecycle. Nếu kết quả được ghi vào root NgRx Store/SignalStore, thêm guard query/request/session ở điểm ghi state; `switchMap` của một consumer không bảo vệ mọi producer khác.

## 10. Bài toán chính: ba query và hai GET đua nhau

Dữ kiện sau là **ví dụ riêng của bài**, không phụ thuộc dịch vụ thật:

| ID | Tên sản phẩm | Giá (VND) | Query trả về |
| --- | --- | ---: | --- |
| P-A | Angular Signals | 180.000 | `angular` |
| P-R | RxJS Operators | 230.000 | `rxjs` |
| P-N | NgRx Store | 260.000 | `ngrx` |

Lịch input được chọn sao cho ta kiểm được giá trị và subscription:

```text
Input hot:
  frame 0: 'angular'
  frame 4: 'rxjs'
  frame 12: input complete
debounceTime(2):
  frame 2: angular → mở API A
  frame 6: rxjs    → cancel API A, mở API B
API A cold('--?'):
  response sau 5 frames kể từ subscribe → dự kiến frame 7,
  nhưng bị cancel ở frame 6 → không được emit
API B cold:
  response sau 2 frames kể từ subscribe → frame 8
  complete sau 3 frames → frame 9
Output:
  frame 2: loading angular
  frame 6: loading rxjs
  frame 8: success rxjs [P-R]
  frame 12: complete
```

Đây là **thời gian ảo**. Đơn vị 2, 5, 12 ở đây là frames của `TestScheduler.run`, không phải độ trễ HTTP sản phẩm thực. Cùng tình huống sẽ được kiểm hai lần: marble unit bằng cold API, và Angular HttpTestingController kiểm adapter/cancellation ở một tầng khác.

**Không** cộng giá P-A với P-R vì đó là **hai response thay thế nhau**; chỉ P-R là kết quả hiện hành. Giá 230.000 VND là thông tin hiển thị; giao dịch thực tế cần backend kiểm tra giá và tồn kho.

## 11. Marble test hoàn chỉnh: `debounceTime`, `switchMap` và unsubscribe

Điều kiện chính của mục 10 là **A phải bị unsubscribe tại frame 6**, trước khi A có thể trả lời tại frame 7. Ta viết `expectObservable` cho output và `expectSubscriptions` cho cả hai cold API Observables.

### 11.1. Giá trị và subscriptions bằng một test

```ts
// search-stream.spec.ts
import { TestScheduler } from 'rxjs/testing';
import {
  Product,
  SearchApiPort,
  SearchView,
  searchCatalog
} from './search-stream';

const P_A: Product = {
  id: 'P-A',
  name: 'Angular Signals',
  priceVnd: 180_000
};

const P_R: Product = {
  id: 'P-R',
  name: 'RxJS Operators',
  priceVnd: 230_000
};

function schedulerForSpec(): TestScheduler {
  return new TestScheduler((actual, expected) =>
    expect(actual).toEqual(expected)
  );
}

it('A bị hủy; chỉ B success, không đợi thời gian thật', () => {
  const scheduler = schedulerForSpec();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const typed$ = hot('a---b-------|', {
      a: 'angular',
      b: 'rxjs'
    });

    const apiA$ = cold('-----x|', {
      x: [P_A] as readonly Product[]
    });

    const apiB$ = cold('--y|', {
      y: [P_R] as readonly Product[]
    });

    const api: SearchApiPort = {
      search: query => {
        if (query === 'angular') return apiA$;
        if (query === 'rxjs') return apiB$;
        throw new Error('Unexpected query: ' + query);
      }
    };

    const result$ = searchCatalog(
      typed$,
      api,
      2,         // debounce 2 virtual milliseconds
      scheduler  // explicit scheduler; run cũng hỗ trợ auto
    );

    const loadingA: SearchView = {
      kind: 'loading', query: 'angular',
      rows: [], errorCode: null
    };

    const loadingB: SearchView = {
      kind: 'loading', query: 'rxjs',
      rows: [], errorCode: null
    };

    const successB: SearchView = {
      kind: 'success', query: 'rxjs',
      rows: [P_R], errorCode: null
    };

    expectObservable(result$).toBe(
      '--l---m-r---|',
      {
        l: loadingA,
        m: loadingB,
        r: successB
      }
    );

    // API A subscribe frame 2, unsubscribe frame 6.
    expectSubscriptions(apiA$.subscriptions)
      .toBe('--^---!');

    // API B subscribe frame 6, complete frame 9.
    expectSubscriptions(apiB$.subscriptions)
      .toBe('------^--!');
  });
});
```

### 11.2. Giải mã từng frame

```text
Frame        0 1 2 3 4 5 6 7 8 9 10 11 12
Typed hot    a       b                |
Debounced        A       B
API A sub        ^       !        [x dự kiến ở 7, bị hủy]
API B sub                ^     y | 
Output           l       m   r           |
```

- Frame 0: input angular; `debounceTime(2)` chờ đến frame 2.
- Frame 2: Angular được phát sang `switchMap`; `startWith` phát loadingA, API A bắt đầu.
- Frame 4: input rxjs tới; Angular đang GET chưa bị hủy ngay vì theo policy ta debounce cả query input. Query B chỉ commit vào HTTP tại frame 6.
- Frame 6: B ra khỏi debounce, `switchMap` unsubscribe A rồi subscribe B; `startWith` phát loadingB.
- Frame 7: API A **đáng lẽ** trả x (5 frames sau khi subscribe tại 2), nhưng subscription đã kết thúc tại 6 nên x không xuất hiện.
- Frame 8: API B trả y (2 frames sau khi subscribe tại 6), output successB.
- Frame 9: API B complete.
- Frame 12: input hoàn tất nên output complete (inner đã complete từ frame 9).

**Nhận xét UX:** vì debounce áp dụng trước switchMap, request A chỉ hủy tại frame 6 khi query B được phát sau debounce, **không phải ngay frame 4 khi người dùng bắt đầu gõ B**. Nếu yêu cầu “input mới xuất hiện thì hủy ngay, nhưng chỉ chờ debounce để mở request mới”, cần pipeline khác (mục 13).

### 11.3. Kiểm tra chỉ output là chưa đủ

Nếu xóa `expectSubscriptions`, test output có thể vẫn đúng trong một số implementation giữ API A chạy rồi bỏ response cũ ở bước hậu xử lý. Với HTTP GET có thể cancel, việc chủ động unsubscribe giúp tiết kiệm tài nguyên. Test `expectSubscriptions` là bằng chứng chính xác cho **RxJS teardown**, không phải bằng chứng rằng backend dừng xử lý request.

## 12. Marble test lỗi và query rỗng

### 12.1. HTTP A lỗi nhưng search B vẫn hoạt động

```ts
it('inner catchError không làm chết stream query', () => {
  const scheduler = schedulerForSpec();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const input$ = hot('a---b------|', {
      a: 'angular',
      b: 'rxjs'
    });

    // A error 1 frame sau subscription.
    const apiA$ = cold('-#', undefined, new Error('503'));

    // B trả một product 2 frames sau subscription.
    const apiB$ = cold('--y|', {
      y: [P_R] as readonly Product[]
    });

    const api: SearchApiPort = {
      search: q => q === 'angular' ? apiA$ : apiB$
    };

    const state$ = searchCatalog(
      input$, api, 2, scheduler
    );

    expectObservable(state$).toBe(
      '--lf--m-r--|',
      {
        l: {
          kind: 'loading', query: 'angular',
          rows: [], errorCode: null
        },
        f: {
          kind: 'error', query: 'angular',
          rows: [], errorCode: 'network'
        },
        m: {
          kind: 'loading', query: 'rxjs',
          rows: [], errorCode: null
        },
        r: {
          kind: 'success', query: 'rxjs',
          rows: [P_R], errorCode: null
        }
      }
    );

    expectSubscriptions(apiA$.subscriptions)
      .toBe('--^!');
    expectSubscriptions(apiB$.subscriptions)
      .toBe('------^--!');
  });
});
```

Ở frame 3, `apiA$` error, `catchError` **nằm trong HTTP inner** nên nó biến error thành `SearchView error` nhưng outer input stream vẫn chạy. B được xử lý tại frame 6, trả success frame 8. Ngược lại, nếu đưa `catchError` ra ngoài toàn bộ stream rồi trả `of(errorView)`, outer có thể complete ngay sau A và không nhận B.

### 12.2. Query rỗng cần hủy request trước, không “lọc mất event”

```ts
it('xóa query đưa view về idle và cancel API', () => {
  const scheduler = schedulerForSpec();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const input$ = hot('a---b------|', {
      a: 'angular',
      b: '   '
    });

    const apiA$ = cold('--------x|', {
      x: [P_A] as readonly Product[]
    });

    const api: SearchApiPort = {
      search: () => apiA$
    };

    expectObservable(
      searchCatalog(input$, api, 2, scheduler)
    ).toBe('--l---i----|', {
      l: {
        kind: 'loading', query: 'angular',
        rows: [], errorCode: null
      },
      i: {
        kind: 'idle', query: '',
        rows: [], errorCode: null
      }
    });

    expectSubscriptions(apiA$.subscriptions)
      .toBe('--^---!');
  });
});
```

`filter(query => query.length>0)` trước `switchMap` sẽ **không** tạo nhánh idle và **không** cắt HTTP đang chạy khi người dùng xóa từ khóa. Bài chủ động giữ query rỗng như một command hủy. Nếu yêu cầu hủy ngay khi phím xóa được nhập (trước debounce), xem mục kế tiếp.

### 12.3. Lỗi HTTP khác empty success

`kind='error'`, `rows=[]` nghĩa GET thất bại. `kind='success'`, `rows=[]` nghĩa GET thành công rỗng. Marble test nên assert cả `kind` và `query`, không chỉ `rows.length===0`; điều này tránh xem lỗi network thành một kết quả tìm kiếm hợp lệ.

## 13. Scheduler injection và chính sách hủy ngay

### 13.1. Pass `SchedulerLike` có ích ngay cả khi `run` auto-delegates

Signature của `searchCatalog`:

```ts
export function searchCatalog(
  input$: Observable<string>,
  api: SearchApiPort,
  debounceMs = 20,
  scheduler: SchedulerLike = asyncScheduler
): Observable<SearchView>;
```

Ở production, `asyncScheduler` giữ hành vi RxJS thông thường. Trong unit test, truyền `TestScheduler` làm `scheduler` giúp thể hiện trực tiếp thời gian thuộc test. Trong `run` mode của RxJS 7, `debounceTime(2)` **cũng thường tự được delegate** vào TestScheduler, nên việc pass explicit scheduler không bắt buộc cho operator đó. Tuy nhiên DI/factory scheduler hữu ích khi code dùng scheduler custom hoặc cần test ngoài `run`.

### 13.2. Ví dụ timeout được ảo hóa rõ

```ts
import {
  of,
  timeout
} from 'rxjs';

it('timeout first sau 5 virtual frames, source unsub', () => {
  const scheduler = schedulerForSpec();

  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const slow$ = cold('--------a|');

    const result$ = slow$.pipe(
      timeout({
        first: 5,
        scheduler,
        with: () => of('timeout')
      })
    );

    expectObservable(result$).toBe('-----(t|)', {
      t: 'timeout'
    });
    expectSubscriptions(slow$.subscriptions).toBe('^----!');
  });
});
```

Ở frame 5, `timeout` cắt source trước khi a dự kiến tại frame 8. `of('timeout')` phát giá trị và complete cùng frame 5. Không cần đợi 5 ms thật.

### 13.3. Ví dụ retry/backoff và số lần subscribe

```ts
import { retry, timer } from 'rxjs';

it('retry 2 lần với 3ms virtual backoff, tổng 3 attempts', () => {
  const scheduler = schedulerForSpec();
  const error = new Error('network');

  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const api$ = cold('-#', undefined, error);

    const result$ = api$.pipe(
      retry({
        count: 2,
        delay: () => timer(3, scheduler)
      })
    );

    // error tại 1, 5, 9. Sau attempt thứ ba là lỗi cuối.
    expectObservable(result$).toBe('---------#', undefined, error);

    expectSubscriptions(api$.subscriptions).toBe([
      '^!',         // subscribe 0, error 1
      '----^!',     // subscribe 4, error 5
      '--------^!'  // subscribe 8, error 9
    ]);
  });
});
```

**Tính thời điểm:** attempt1 lỗi frame1 → backoff 3 → attempt2 subscribe frame4 → lỗi frame5 → backoff 3 → attempt3 subscribe frame8 → lỗi frame9. `retry({count:2})` có **hai lần retry sau lần đầu**, tức tổng **ba attempts**, không phải hai.

### 13.4. Debounce và cancel “ngay khi nhập” là hai policy khác

Ở mục 11, user gõ B frame 4 nhưng GET A bị cancel khi B qua debounce tại frame 6. Nếu yêu cầu sản phẩm là **cắt GET A ngay frame 4** trong khi **đợi đến frame 6 mới mở GET B**, cần tách hai luồng tín hiệu:

```ts
import {
  Observable,
  SchedulerLike,
  asyncScheduler,
  debounceTime,
  distinctUntilChanged,
  map,
  merge,
  of,
  switchMap,
  takeUntil
} from 'rxjs';

// Phác thảo khi mỗi input mới hủy ngay request cũ:
// 1) normalized$ shared/hot: phát mỗi lần user gõ.
// 2) debounced$ dùng normalized$.pipe(debounceTime(...)).
// 3) Với mỗi debounced query, inner HTTP bị takeUntil
//    bởi emission *tiếp theo* của normalized$.
// Cần share()/shareReplay refCount và định nghĩa chính xác
// query nào được xem là emission mới, tránh subscribe
// notifier quá muộn hoặc cancel bởi chính event đang xử lý.
```

Đây là **phác thảo chính sách**, không phải implementation hoàn chỉnh. Không khẳng định thêm `takeUntil(input$)` vào cùng một cold `input$` luôn đúng: nếu source bị resubscribe, notifier có thể đọc một timeline độc lập, hủy sai thời điểm hoặc gây duplicate producer. Khi cần semantics này, xây một command/controller có shared input và viết marble test kiểm các subscription times ngay tại frame user nhập mới.

## 14. Angular HTTP adapter: TestScheduler không tự `flush` network

Để nối ví dụ RxJS vào Angular, tạo adapter thực dùng `HttpClient`. **Không** đưa Angular HTTP thật vào marble unit; kiểm sự phối hợp RxJS bằng cold fake ở mục 11, kiểm HTTP bằng `HttpTestingController` tại tầng này.

### 14.1. Adapter HTTP có runtime validation

```ts
// catalog-http.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';
import {
  Product,
  SearchApiPort
} from './search-stream';

function parseRows(raw: unknown): readonly Product[] {
  if (!Array.isArray(raw)) {
    throw new Error('invalid_response');
  }

  return raw.map((item: unknown): Product => {
    if (!item || typeof item !== 'object') {
      throw new Error('invalid_response');
    }

    const row = item as Record<string, unknown>;

    if (
      typeof row['id'] !== 'string' ||
      row['id'].length === 0 ||
      typeof row['name'] !== 'string' ||
      typeof row['priceVnd'] !== 'number' ||
      !Number.isSafeInteger(row['priceVnd']) ||
      row['priceVnd'] < 0
    ) {
      throw new Error('invalid_response');
    }

    return {
      id: row['id'],
      name: row['name'],
      priceVnd: row['priceVnd']
    };
  });
}

@Injectable({ providedIn: 'root' })
export class CatalogHttpApi implements SearchApiPort {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<unknown>('/api/catalog/search', {
      params: { q: query }
    }).pipe(
      map(parseRows)
    );
  }
}
```

`HttpClient.get<Product[]>()` chỉ là type annotation, **không chứng minh JSON đúng cấu trúc ở runtime**; `parseRows` kiểm dữ liệu boundary. Backend vẫn kiểm tra quyền/cấp dữ liệu theo session thực.

### 14.2. Test thật phần subscribe/cancel của HttpClient

```ts
// catalog-http.api.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';
import { CatalogHttpApi } from './catalog-http.api';
import { Product } from './search-stream';

describe('CatalogHttpApi + switchMap', () => {
  let api: CatalogHttpApi;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    api = TestBed.inject(CatalogHttpApi);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('GET B hủy GET A; chỉ nhận product của B', () => {
    const query$ = new Subject<string>();
    const results: Array<readonly Product[]> = [];

    // Tầng integration kiểm switchMap + HttpClient.
    // Debounce đã được kiểm riêng bằng TestScheduler.
    const subscription = query$.pipe(
      switchMap(q => api.search(q))
    ).subscribe(rows => results.push(rows));

    query$.next('angular');

    const reqA = http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/catalog/search' &&
      request.params.get('q') === 'angular'
    );

    query$.next('rxjs');

    expect(reqA.cancelled).toBeTrue();

    const reqB = http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/catalog/search' &&
      request.params.get('q') === 'rxjs'
    );

    reqB.flush([{
      id: 'P-R',
      name: 'RxJS Operators',
      priceVnd: 230_000
    }]);

    expect(results.length).toBe(1);
    expect(results[0].map(item => item.id)).toEqual(['P-R']);

    subscription.unsubscribe();
  });
});
```

`provideHttpClient()` đứng **trước** `provideHttpClientTesting()`. `expectOne` bắt request A và B. Khi `switchMap` chuyển từ A sang B, `TestRequest.cancelled` của A trở thành true; B được `flush` có dữ liệu. `http.verify()` giúp phát hiện unmatched requests. Nếu bạn để một request bị hủy mà **chưa được match**, có thể dùng `verify({ignoreCancelled:true})` theo policy test; nhưng tránh dùng cờ đó để che việc test bỏ sót request.

### 14.3. Điều `HttpTestingController` không chứng minh

- Nó không chứng minh server thực đã abort công việc sau client unsubscribe.
- Nó không xác nhận backend authorization hoặc revision.
- Nó không mô phỏng latency tự nhiên: test tự chọn thời điểm `flush`.
- Nó không kiểm `debounceTime`, trừ khi bạn thêm một cơ chế điều khiển timers thích hợp.
- Nó không thay thế E2E cho browser navigation, CORS hay networking.

**Kết luận:** marble test kiểm **operator timing**; HTTP test kiểm **adapter/HTTP teardown**; backend/integration thật kiểm **server contract**.

## 15. Kiểm thử Angular lifecycle và hủy khi component destroy

`takeUntilDestroyed` hủy Observable theo `DestroyRef` của Angular owner. Nhưng nó **không tự** làm `switchMap` latest-only khi owner vẫn tồn tại; hai loại hủy khác nhau.

### 15.1. Component mẫu dùng `AsyncPipe`

```ts
// search-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  debounceTime,
  distinctUntilChanged,
  startWith,
  switchMap
} from 'rxjs';
import { CatalogHttpApi } from './catalog-http.api';

@Component({
  selector: 'app-search-page',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input [formControl]="query" />
    @if (rows$ | async; as rows) {
      @for (product of rows; track product.id) {
        <p>{{ product.name }} — {{ product.priceVnd }} VND</p>
      }
    }
  `
})
export class SearchPageComponent {
  private readonly api = inject(CatalogHttpApi);

  readonly query = new FormControl('', {
    nonNullable: true
  });

  readonly rows$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    debounceTime(20),
    distinctUntilChanged(),
    switchMap(query => this.api.search(query))
  );
}
```

`AsyncPipe` subscribe khi view được tạo và unsubscribe khi view bị destroy. Vì `switchMap` giữ một inner HTTP subscription, unsubscribe outer sẽ teardown inner HTTP. Điều này không phụ thuộc vào `TestScheduler`; muốn test DOM/lifecycle, dùng Angular ComponentFixture và HttpTestingController.

### 15.2. Test vòng đời phải chủ động xử lý debounce

Nếu test khởi tạo component `SearchPageComponent` rồi gọi `query.setValue('rxjs')`, `debounceTime(20)` không mở HTTP **ngay** mà dùng timer host. Test `http.expectOne(...)` ngay sau `setValue` có thể fail vì chưa có request. Có ba cách:

1. Test pipeline debounce ở marble unit và test HttpClient/cancellation bằng `Subject` như mục 14.
2. Trong test runner có fake timers thích hợp, tiến **20 ms** rồi mới `expectOne`.
3. Tách scheduler injection cho form stream và dùng test scheduler khi kiểm logic thuần, nhưng không giả TestScheduler điều khiển toàn Angular renderer.

Đừng xóa `debounceTime` khỏi production chỉ để test đơn giản. Hãy chọn đúng tầng kiểm thử.

### 15.3. Destroy khác refresh

Một HTTP A có thể bị hủy khi user gõ B (**switchMap**), và một HTTP B có thể bị hủy khi component destroy (**AsyncPipe**). Test riêng hai trường hợp để tránh kết luận sai rằng “đã có takeUntilDestroyed thì request cũ tự bị hủy khi query đổi”.

## 16. Promise testing đúng cách: `await` hoặc deferred Promise

### 16.1. Promise đơn giản dùng async test

```ts
import { from } from 'rxjs';

it('Promise adapter được test bằng async/await', async () => {
  const seen: number[] = [];
  const source$ = from(Promise.resolve(42));

  const complete = new Promise<void>((resolve, reject) => {
    source$.subscribe({
      next: value => seen.push(value),
      error: reject,
      complete: resolve
    });
  });

  await complete;

  expect(seen).toEqual([42]);
});
```

Không có `TestScheduler`: thứ cần chứng minh ở đây là **Promise settlement và Observable adaptation**, không phải virtual frames. Nếu Promise không có deadline, test có thể treo; dùng runner timeout hoặc explicit timeout/abort có owner.

### 16.2. Deferred Promise để điều khiển thứ tự A/B

```ts
import {
  Subject,
  from,
  switchMap
} from 'rxjs';

interface Deferred<T> {
  readonly promise: Promise<T>;
  resolve(value: T): void;
  reject(reason: unknown): void;
}

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}

it('switchMap bỏ kết quả Promise A cũ, dù A vẫn resolve', async () => {
  const a = deferred<readonly string[]>();
  const b = deferred<readonly string[]>();

  const terms$ = new Subject<string>();
  const seen: string[] = [];

  const subscription = terms$.pipe(
    switchMap(query =>
      from(query === 'angular' ? a.promise : b.promise)
    )
  ).subscribe(rows => seen.push(rows.join(',')));

  terms$.next('angular'); // Subscribe from(a.promise)
  terms$.next('rxjs');    // Unsubscribe observer A, subscribe B

  a.resolve(['P-A']);
  await Promise.resolve();
  expect(seen).toEqual([]); // A không được nhận.

  b.resolve(['P-R']);
  await Promise.resolve();
  expect(seen).toEqual(['P-R']);

  subscription.unsubscribe();
});
```

**Kết luận chính xác:** `switchMap` đã bỏ notification từ Promise A khi unsubscribed, nhưng **không hủy công việc của Promise A**. Nếu A đại diện cho `fetch` đã bắt đầu, cần `AbortController` hoặc adapter hỗ trợ abort nếu muốn ngăn network work tiếp tục.

### 16.3. Lỗi Promise phải được xử lý

Promise rejection không được để thành unhandled rejection. Khi dùng `from(promise)`, subscribe error handler hoặc `catchError` trong inner; khi dùng `await`, dùng `try/catch` hoặc `await expect(...).rejects`. Đừng hoàn thành test trước khi rejection đã được xử lý, vì một unhandled error có thể báo sang test kế tiếp.

## 17. Angular `fakeAsync`, `tick`, `flushMicrotasks` và test runner

### 17.1. `fakeAsync` không phải `TestScheduler.run`

| Công cụ | Mục tiêu | Điều khiển cái gì? | Giới hạn |
| --- | --- | --- | --- |
| `TestScheduler.run` | RxJS operator virtual-time/marbles | RxJS scheduler actions & cold/hot test streams | Không tự flush Promise/DOM/HTTP |
| Angular `fakeAsync` + `tick` | Zone.js Angular unit tests | Timers và microtasks được Zone fakeAsync kiểm soát | **Cần Zone.js; không dùng với Vitest runner** |
| `flushMicrotasks` | Xử lý Promise microtasks trong fakeAsync zone | Microtask queue của fakeAsync Zone | Không phải virtual RxJS marble frames |
| Jest/Vitest fake timers | Unit code dùng host timers | Các global timers được runner fake hỗ trợ | Promise/microtasks cần policy/config riêng |
| `HttpTestingController` | Angular HttpClient requests | Test quyết định response/error bằng `flush` | Không ảo hóa debounce timer |
| Browser E2E | UI navigation/network thực | Host/browser automation | Không phải deterministic operator frame test |

Theo tài liệu Angular hiện hành, `fakeAsync` **yêu cầu Zone.js và không được dùng với Vitest test runner**. Không copy `fakeAsync` từ bài Jasmine/Zone vào một Angular/Vitest zoneless project rồi khẳng định nó sẽ chạy. <https://angular.dev/api/core/testing/fakeAsync>

### 17.2. Ví dụ `fakeAsync` cho Jasmine/Zone.js

```ts
// Chỉ dùng trong Angular test setup có Zone.js + runner hỗ trợ.
import {
  fakeAsync,
  flushMicrotasks,
  tick
} from '@angular/core/testing';

it('Zone fakeAsync tách Promise microtask và native timer', fakeAsync(() => {
  let microtaskValue: number | null = null;
  let timerDone = false;

  Promise.resolve(7).then(value => {
    microtaskValue = value;
  });

  setTimeout(() => {
    timerDone = true;
  }, 20);

  expect(microtaskValue).toBeNull();
  expect(timerDone).toBeFalse();

  flushMicrotasks();
  expect(microtaskValue).toBe(7);
  expect(timerDone).toBeFalse();

  tick(19);
  expect(timerDone).toBeFalse();

  tick(1);
  expect(timerDone).toBeTrue();
}));
```

`flushMicrotasks()` chạy Promise microtasks của Zone, còn `tick(20)` tiến host timers theo fakeAsync zone. **Không** gọi `testScheduler.flush()` rồi mong nó chạy cả hai queue. `flush()` của Angular fakeAsync cũng là một API khác `flush()` của TestScheduler dù trùng tên.

### 17.3. Với Vitest/Jest

Trong project dùng Vitest/Jest, có thể dùng `vi.useFakeTimers()/vi.advanceTimersByTimeAsync(...)` hoặc `jest.useFakeTimers()/jest.advanceTimersByTimeAsync(...)` theo runner và version thực cài. Nhưng:

- Dọn fake timers sau mỗi test (`useRealTimers`).
- Cân nhắc Promise microtask/native timer interplay và cách runner tiến giờ.
- Không cùng lúc bật fake timers host rồi gọi TestScheduler.run để quản lý cùng một delay nếu không thật sự hiểu scheduler nào sở hữu công việc.
- Async/await test với fake API/controlled Promise thường đơn giản hơn fake timers khi không cần assert số mili giây.

Ví dụ dưới đây là **mẫu minh họa Vitest**, không phải API của Jasmine:

```ts
// vitest-demo.spec.ts
import { afterEach, expect, it, vi } from 'vitest';

afterEach(() => {
  vi.useRealTimers();
});

it('native setTimeout được runner fake', async () => {
  vi.useFakeTimers();

  const calls: string[] = [];
  setTimeout(() => calls.push('ready'), 20);

  await vi.advanceTimersByTimeAsync(19);
  expect(calls).toEqual([]);

  await vi.advanceTimersByTimeAsync(1);
  expect(calls).toEqual(['ready']);
});
```

Đây là **test host timer**, không phải marble. Nếu muốn `debounceTime(20)` với Angular FormControl, runner fake timers có thể hữu ích, nhưng cấu hình fake timers phải tương thích cơ chế scheduler và change detection của ứng dụng.

## 18. Đồng hồ dùng trong business logic phải được inject

### 18.1. `Date.now()` không đồng nghĩa `TestScheduler.frame`

Nếu reducer/Effect đặt `lastUpdatedAtMs = Date.now()` trong khi test chỉ tiến `TestScheduler` 50 virtual ms, `Date.now()` có thể vẫn là host wall-clock thực. Không viết assertion “sau 50 virtual ms Date.now phải tăng 50” nếu không có clock adapter.

```ts
// clock.port.ts
export interface Clock {
  nowMs(): number;
}

export function isFresh(
  lastSucceededAtMs: number,
  ttlMs: number,
  clock: Clock
): boolean {
  const age = clock.nowMs() - lastSucceededAtMs;
  return Number.isFinite(age) &&
    age >= 0 &&
    age < ttlMs;
}
```

### 18.2. Test thuần với fake clock

```ts
it('TTL 60 giây không cần tick thật', () => {
  let now = 1_700_000_000_000;
  const clock: Clock = { nowMs: () => now };
  const lastSucceeded = now;

  expect(isFresh(lastSucceeded, 60_000, clock)).toBeTrue();

  now += 59_999;
  expect(isFresh(lastSucceeded, 60_000, clock)).toBeTrue();

  now += 1;
  expect(isFresh(lastSucceeded, 60_000, clock)).toBeFalse();
});
```

Không có TestScheduler ở đây vì yêu cầu chỉ là phép tính TTL dựa trên một clock. **Hãy dùng công cụ nhỏ nhất điều khiển đúng dependency**.

### 18.3. Scheduler clock khác business clock

`scheduler.now()` biểu diễn đồng hồ của scheduler phục vụ operator và test. `Date.now()` biểu diễn host time; một backend revision/ETag là nguồn thứ ba. Nếu cần “thời gian trôi” theo TestScheduler trong operator, có thể inject `SchedulerLike`; nếu cần thời điểm hiển thị/hết hạn bền, inject `Clock` hoặc đọc authoritative timestamps từ backend. **Đừng đánh đồng** frame trong marble với UNIX epoch milliseconds.

## 19. `asapScheduler`, animation frames và microtask tự viết

Có hai cơ chế cùng “chạy sau call stack hiện tại” nhưng khả năng test khác nhau:

- `observeOn(asapScheduler)` đi qua **RxJS scheduling abstraction**: trong `TestScheduler.run` của RxJS 7, việc lập lịch có thể được delegate sang virtual scheduler.
- `Promise.resolve().then(...)` hoặc `queueMicrotask(...)` tự gọi đi qua **JavaScript host microtask queue**: TestScheduler không tự virtual hóa.

### 19.1. Scheduler tên `asap` không đồng nghĩa Promise

```ts
import { asapScheduler, observeOn, of } from 'rxjs';

it('RxJS asapScheduler nằm trong scheduler boundary', () => {
  makeScheduler().run(({ expectObservable }) => {
    const result$ = of('value').pipe(
      observeOn(asapScheduler)
    );

    // Emission và completion cùng virtual frame 0.
    expectObservable(result$).toBe('(a|)', {
      a: 'value'
    });
  });
});
```

Ở runtime thường, `asapScheduler` có hành vi microtask-like. Nhưng nó **vẫn là RxJS scheduler**; `Promise.then` trực tiếp thì không. Để quyết định dùng marble, kiểm tra **ai sở hữu lịch chạy**, không chỉ dựa vào nhãn “microtask” hoặc “async”.

### 19.2. `animationFrames` cần paint ticks

RxJS `TestScheduler.run` có helper `animate` mô phỏng khung hình cho những API RxJS animation-scheduled. Ví dụ:

```ts
import { animationFrames, map, take } from 'rxjs';

it('hai paint ticks của RxJS animationFrames', () => {
  makeScheduler().run(({ animate, expectObservable }) => {
    animate('--x---x---x');

    const frames$ = animationFrames().pipe(
      take(2),
      map(() => 'paint')
    );

    expectObservable(frames$).toBe('--a---(b|)', {
      a: 'paint',
      b: 'paint'
    });
  });
});
```

Test này kiểm **thời điểm và số emissions**, không so timestamp của native `requestAnimationFrame`. Nếu library gọi `window.requestAnimationFrame` trực tiếp hoặc phụ thuộc DOM rendering, helper `animate` không tự thay thế toàn bộ browser behavior; dùng fake browser API/Angular harness hoặc E2E khi cần.

### 19.3. Business time là một clock khác

Không assert `Date.now()` hoặc `performance.now()` tăng theo TestScheduler frames nếu chưa có clock adapter. `scheduler.now()` được dùng cho RxJS scheduling; thời gian bền/TTL hoặc backend revision có ownership khác. Fake `Clock` ở mục 18 mới là nơi kiểm business-time invariant.

## 20. Teardown, cancellation và công việc bên ngoài vẫn tiếp tục

| Khẳng định | Chứng cứ test hợp lý | Không thể suy ra |
| --- | --- | --- |
| `switchMap` unsubscribe cold API A | `expectSubscriptions` | Server đã dừng xử lý |
| Angular HttpClient GET A bị client cancel | `TestRequest.cancelled` | Backend đã rollback |
| Promise A không emit vào observer đã đóng | Deferred Promise test | Promise/`fetch` tự dừng |
| Component destroy cleanup stream | Angular TestBed/fixture | Các shared root producers cũng destroy |
| Backend transaction dừng hoặc hoàn tác | Backend integration/receipt | Một marble test thuần |

### 20.1. Test Observable teardown bằng virtual timeline

```ts
import { Observable, switchMap } from 'rxjs';

it('teardown A khi B đến; B teardown sau complete', () => {
  makeScheduler().run(({ hot, cold, flush }) => {
    const changes$ = hot('a---b------|', {
      a: 'A',
      b: 'B'
    });

    const cleaned: string[] = [];

    function inner(id: string): Observable<string> {
      return new Observable(observer => {
        const sub = cold('-------x|', {
          x: id
        }).subscribe(observer);

        return () => {
          cleaned.push(id);
          sub.unsubscribe();
        };
      });
    }

    const subscription = changes$.pipe(
      switchMap(inner)
    ).subscribe();

    flush();

    expect(cleaned).toEqual(['A', 'B']);
    subscription.unsubscribe();
  });
});
```

A bị unsubscribe khi B tới frame 4. Inner B phát ở frame 11 rồi complete frame 12; `flush()` chạy virtual actions trước khi assert mảng `cleaned`. Đây là **local teardown**, không phải dấu hiệu server đã dừng một request.

### 20.2. Adapter fetch hỗ trợ AbortController

```ts
import { Observable } from 'rxjs';

export function abortableJson(
  url: string
): Observable<unknown> {
  return new Observable(observer => {
    const controller = new AbortController();

    fetch(url, {
      signal: controller.signal
    }).then(response => {
      if (!response.ok) throw new Error('http_error');
      return response.json();
    }).then(
      value => {
        if (observer.closed) return;
        observer.next(value);
        observer.complete();
      },
      error => {
        if (!observer.closed) observer.error(error);
      }
    );

    return () => controller.abort();
  });
}
```

Teardown gọi `abort()` để yêu cầu trình duyệt hủy fetch. Tuy nhiên Promise callbacks **vẫn nằm ngoài TestScheduler** và server có thể đã nhận request. Unit marble nên dùng cold adapter giả; integration adapter nên fake fetch/AbortSignal và dùng async test. Production cần thêm JSON validation, status/error mapping, authz, và không dùng URL không tin cậy làm đầu vào fetch server-side tùy tiện.

## 21. NgRx Effects và Signals: test scheduler nào điều khiển tầng nào?

NgRx Actions, SignalStore `rxMethod`, `toObservable(signal)` và Angular renderer đều có lifecycle riêng. Chúng có thể dùng RxJS nhưng không phải toàn bộ công việc sẽ chạy trên TestScheduler.

### 21.1. Tách Effect core thuần khỏi Angular DI

Ta xây phần **Observable→Observable** để marble test timing, còn Angular Effect chỉ là wrapper đăng ký pipeline.

```ts
// catalog-effect-core.ts
import {
  Observable,
  EMPTY,
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';
import { createActionGroup, props } from '@ngrx/store';
import {
  Product,
  SearchApiPort
} from './search-stream';

export const SearchPageActions = createActionGroup({
  source: 'Catalog Page',
  events: {
    'Search Requested': props<{
      query: string;
      requestId: string;
      scopeKey: string;
      generation: number;
    }>(),
    'Session Changed': props<{
      scopeKey: string | null;
      generation: number;
    }>()
  }
});

export const SearchApiActions = createActionGroup({
  source: 'Catalog API',
  events: {
    'Search Succeeded': props<{
      requestId: string;
      scopeKey: string;
      generation: number;
      rows: readonly Product[];
    }>(),
    'Search Failed': props<{
      requestId: string;
      scopeKey: string;
      generation: number;
      code: 'network';
    }>()
  }
});

type SearchIntent =
  | ReturnType<typeof SearchPageActions.searchRequested>
  | ReturnType<typeof SearchPageActions.sessionChanged>;

export function searchOutcomes(
  inputs$: Observable<SearchIntent>,
  api: SearchApiPort
): Observable<
  | ReturnType<typeof SearchApiActions.searchSucceeded>
  | ReturnType<typeof SearchApiActions.searchFailed>
> {
  return inputs$.pipe(
    switchMap(action => {
      if (action.type === SearchPageActions.sessionChanged.type) {
        return EMPTY;
      }

      const meta = {
        requestId: action.requestId,
        scopeKey: action.scopeKey,
        generation: action.generation
      };

      return api.search(action.query).pipe(
        map(rows =>
          SearchApiActions.searchSucceeded({
            ...meta,
            rows
          })
        ),
        catchError(() =>
          of(SearchApiActions.searchFailed({
            ...meta,
            code: 'network'
          }))
        )
      );
    })
  );
}
```

Production wrapper sử dụng `Actions` và `createEffect`:

```ts
// catalog.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { CatalogHttpApi } from './catalog-http.api';
import {
  SearchPageActions,
  searchOutcomes
} from './catalog-effect-core';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogHttpApi);

  readonly load$ = createEffect(() =>
    searchOutcomes(
      this.actions$.pipe(
        ofType(
          SearchPageActions.searchRequested,
          SearchPageActions.sessionChanged
        )
      ),
      this.api
    )
  );
}
```

**Phạm vi core:** nó biểu diễn latest-only và sao chép correlation metadata vào outcome. Reducer phải từ chối `Search Requested` sai auth scope, và chỉ nhận `Succeeded/Failed` nếu `requestId/scopeKey/generation` còn hợp lệ. Đừng dùng action scope như bằng chứng phân quyền backend.

### 21.2. Marble Effect core: B cancel A

```ts
it('NgRx-style effect: B thắng A trước session change', () => {
  const scheduler = schedulerForSpec();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const a = SearchPageActions.searchRequested({
      query: 'angular',
      requestId: 'A',
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 3
    });

    const b = SearchPageActions.searchRequested({
      query: 'rxjs',
      requestId: 'B',
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 3
    });

    const session = SearchPageActions.sessionChanged({
      scopeKey: null,
      generation: 4
    });

    const actions$ = hot('a---b---s------|', {
      a, b, s: session
    });

    const apiA$ = cold('------x|', {
      x: [P_A] as readonly Product[]
    });
    const apiB$ = cold('--y|', {
      y: [P_R] as readonly Product[]
    });

    const api: SearchApiPort = {
      search: q => q === 'angular' ? apiA$ : apiB$
    };

    const successB = SearchApiActions.searchSucceeded({
      requestId: 'B',
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 3,
      rows: [P_R]
    });

    expectObservable(searchOutcomes(actions$, api))
      .toBe('------r--------|', { r: successB });

    expectSubscriptions(apiA$.subscriptions).toBe('^---!');
    expectSubscriptions(apiB$.subscriptions).toBe('----^--!');
  });
});
```

A subscribe frame0 và bị hủy khi B tới frame4. B trả ở frame6 và complete frame7. Session change frame8 (sau B hoàn tất) không mở request mới. Nếu muốn test **logout khi B còn pending**, thay B bằng `cold('-------y|')`: session frame8 hủy B trước response frame11. Expected output không có success, và subscription B `'----^---!'`.

### 21.3. Reducer guard được test **không cần** TestScheduler

```ts
interface SearchFeature {
  readonly activeRequestId: string | null;
  readonly scopeKey: string | null;
  readonly generation: number;
}

function mayAcceptOutcome(
  state: SearchFeature,
  action: {
    requestId: string;
    scopeKey: string;
    generation: number;
  }
): boolean {
  return state.scopeKey !== null &&
    state.activeRequestId === action.requestId &&
    state.scopeKey === action.scopeKey &&
    state.generation === action.generation;
}
```

Test với cùng ID nhưng request cũ; logout; login lại cùng account với `generation` tăng. Không cần TestScheduler cho pure function. Với root Store có nhiều producer (cache, WebSocket, Effects), chỉ `switchMap` ở **một** Effect không bảo vệ tất cả đường ghi.

### 21.4. `toObservable`/`toSignal` không khiến Angular effects thành virtual frames

- Test marble cho hàm RxJS thuần với fake cold API.
- Test SignalStore `rxMethod` bằng TestBed/public methods/Signals và HTTP fake khi cần DI lifecycle.
- Test `toSignal`/`toObservable` theo Angular stabilization bằng fixture/harness; chúng có cơ chế effect scheduling riêng.
- Test NgRx reducer/selector thuần, Effect core marble, rồi integration Store + `provideEffects` + HttpTestingController nếu muốn xác minh wiring.
- Test browser render/Router ở component/E2E, không chỉ trong TestScheduler.

`TestScheduler` là **đồng hồ kiểm thử** cho RxJS, không phải state manager, không tự flush toàn bộ Angular change detection hoặc reset cache private khi logout.

## 22. Bảng chọn công cụ theo câu hỏi cần chứng minh

| Câu hỏi | Công cụ phù hợp | Giải thích |
| --- | --- | --- |
| Debounce 300ms chỉ phát cuối | `TestScheduler.run` | RxJS scheduler-controlled |
| SwitchMap cancel inner A đúng frame | Marble + `expectSubscriptions` | Virtual subscription teardown |
| Retry backoff/timer/timeout | Marble | Không cần đợi đồng hồ thật |
| Promise resolve/reject | Async `await`, controlled Promise | JS microtasks ngoài TestScheduler |
| `async function` trong `switchMap` | Async adapter test + cold orchestration unit | Promise boundary |
| Native `setTimeout` | Runner fake timers/Zone fakeAsync | Host timers |
| Angular HttpClient query chính xác | `HttpTestingController.expectOne` | Điều khiển HTTP fake backend |
| Angular GET A bị unsubscribe | `TestRequest.cancelled` | Client teardown |
| Component destroy cleanup | Angular TestBed/fixture | DI/render lifecycle |
| Router navigation/Back | Router harness/E2E | Browser/Router tasks |
| NgRx outcome cũ bị từ chối | Pure reducer test | Độc lập thời gian |
| TTL tính theo timestamp | Fake injected `Clock` | Business clock |
| Animation frames RxJS | `animate` trong `run` | Virtual paint ticks |
| Promise-based SDK abort | Controlled SDK/AbortSignal async test | Host I/O outside scheduler |
| Server transaction rollback | Backend integration/contract test | Client unsubscribe không đủ |

**Nguyên tắc chọn:** trước tiên xác định **bộ phận nào đang sở hữu thời gian**; chỉ sau đó chọn TestScheduler, fake timers, fake HTTP hay async test. Một Observable có thể chứa cả hai loại lịch, nên tách lớp kiểm thử thay vì cố ép tất cả vào một marble string.

## 23. Bài thực hành: dự đoán virtual frames và tác vụ ngoài scheduler

Bài gồm **ba phần độc lập** trên cùng một màn hình tìm kiếm minh họa. Không cần backend thật hoặc code module khác. Khi đọc, **phân biệt rõ** frame ảo với thời gian thật.

### 23.1. Bộ dữ kiện

Người dùng đang ở phiên **ACCOUNT-A/TENANT-1**, `generation=3`.

| Sản phẩm | ID | Giá hiển thị (VND) | Truy vấn |
| --- | --- | ---: | --- |
| Angular Signals | P-A | 180.000 | `angular` |
| RxJS Operators | P-R | 230.000 | `rxjs` |
| NgRx Store | P-N | 260.000 | `ngrx` |

Input `hot('a---b-------|', {a:'angular', b:'rxjs'})` tương ứng:

- A (`angular`) ở **frame 0**.
- B (`rxjs`) ở **frame 4**.
- Input complete ở **frame 12**.
- `debounceTime(2)` → A đi vào `switchMap` ở **frame 2**, B ở **frame 6**.
- API A `cold('-----x|')`: response x sau 5 frames kể từ subscribe.
- API B `cold('--y|')`: response y sau 2 frames kể từ subscribe.
- Khi B đi vào `switchMap`, A bị unsubscribe nếu còn active.
- Một Promise độc lập `Promise.resolve('OK')` được bọc bằng `from`.
- Native `setTimeout(handler,20)` được gọi trong một Observable tự viết.
- Angular HTTP GET `/api/catalog/search?q=rxjs` trong test dùng `HttpTestingController`.
- Một request C cho `ngrx` có thể bắt đầu trước logout A/gen3; sau đó user B/T1 login gen5.

### 23.2. Phần A — Virtual timeline

1. Viết bảng input, debounce, API subscribe và output theo frame 0–12.
2. Viết marble output đầy đủ và mapping `l/m/r` cho loading A, loading B, success B.
3. Viết `expectSubscriptions` của API A và B.
4. Tại sao API A dự kiến trả x frame 7 nhưng không xuất hiện?
5. Nếu đổi API A sang `cold('---x|')`, điều gì xảy ra ở frame 5 và tại sao không nhất thiết là stale?
6. Vì sao việc hủy A ở frame **6** có thể chưa đáp ứng UX muốn hủy **ngay khi người dùng nhập B tại frame 4**?
7. Nếu input B là chuỗi khoảng trắng và có `filter(q.length>0)` trước `switchMap`, GET A có được hủy không?
8. `retry({count:2,delay:()=>timer(3,scheduler)})` với API lỗi sau một frame mỗi attempt có những mốc retry nào?
9. `timeout({first:5})` với source đầu tiên phát ở frame 8 kết thúc ra sao?

### 23.3. Phần B — Promise và host tasks

10. `from(Promise.resolve('OK'))` có phát `(a|)` tại frame 0 của `TestScheduler.run` không?
11. Nếu `switchMap(async () => await fetch(...))` thay thế cold API, nên sửa thiết kế test thế nào?
12. `firstValueFrom(timer(5))` có thể được tạo trong `run`, nhưng phần `await` đặt ở đâu?
13. Vì sao `firstValueFrom(NEVER)` và `lastValueFrom(interval(1000))` có nguy cơ không settle?
14. Khi `switchMap` unsubscribe `from(promiseA)` rồi Promise A resolve, observer cũ có nhận dữ liệu nữa không? Có nghĩa Promise/backend tự bị hủy không?
15. Native `setTimeout(handler,20)` có tự chạy ở virtual frame 20 của `run` không? Chọn công cụ test thay thế.
16. `fakeAsync`/`flushMicrotasks` có dùng được trên Angular + Vitest mặc định không?
17. `Date.now()` có tự tăng thêm 100 khi TestScheduler tiến 100 virtual frames không?
18. Code dùng `animationFrames()` trong RxJS `run` có thể cần helper nào?
19. Nếu tính TTL 60 giây từ server timestamp, có nên dùng `TestScheduler.frame` làm UNIX timestamp không?

### 23.4. Phần C — Angular, NgRx, dữ liệu

20. Viết một test `HttpTestingController` cho GET A rồi GET B, kiểm `reqA.cancelled===true` trước khi `reqB.flush` P-R. Điều gì test đó **không** chứng minh ở backend?
21. Trong root NgRx Store, nếu outcome A từ nguồn khác đến sau B, cần guard những metadata nào?
22. Logout A/gen3 rồi login B/gen5 với cùng ID P-R, có được reuse kết quả private từ A không? Vì sao?
23. Nếu test Angular component có `debounceTime(20)` trên FormControl, gọi `http.expectOne` ngay sau `setValue` có đúng không?
24. Nếu Promise A resolve sau khi subscriber unsubscribe, nên test điều đó bằng marble hay deferred Promise?
25. P-A và P-R xuất hiện trong **hai response thay thế nhau**; tại frame 8, kết quả tìm kiếm đang có tổng đơn giá bao nhiêu? Có được cộng P-A và P-R không?
26. Một yêu cầu đặt hàng từ giá search snapshot có cần server xác minh giá/tồn kho không?
27. Với nghiệp vụ có cả marble operator, HTTP fake, Promise SDK và Angular rendering, hãy đề xuất **bốn tầng test** thay vì cố gộp vào một TestScheduler.

### 23.5. Hướng dẫn tự thực hiện

- **Đầu tiên**, vẽ timeline mà chưa nhìn mã test; ghi từng frame có input/debounce/subscribe/next/complete.
- **Thứ hai**, biến timeline thành `expectObservable` và `expectSubscriptions`, đặt scheduler riêng cho từng test.
- **Thứ ba**, viết test Promise dùng `await`/deferred, không đặt `await` vào callback `run`.
- **Thứ tư**, viết `HttpTestingController` test xác nhận HTTP client unsubscribe; không phải server contract test.
- **Cuối cùng**, so câu trả lời với mục 24 và chỉ ra ít nhất ba phép suy luận sai về “mọi thứ đều là thời gian ảo”.

## 24. Lời giải và phân tích chi tiết

### 24.1. Timeline chính

| Frame | Sự kiện | Output quan sát |
| ---: | --- | --- |
| 0 | Input A=angular | Không có output, debounce đang chờ |
| 2 | Debounce A hoàn tất | loading A, subscribe API A |
| 4 | Input B=rxjs | Debounce B bắt đầu, API A vẫn pending |
| 6 | Debounce B hoàn tất | Hủy API A, loading B, subscribe API B |
| 7 | API A đáng lẽ trả P-A | Không phát, vì unsubscribed ở frame 6 |
| 8 | API B trả P-R | success B, rows=[P-R] |
| 9 | API B complete | Complete inner B |
| 12 | Hot input complete | Output stream complete |

Marble output: `'--l---m-r---|'`. Subscriptions:

```ts
expectSubscriptions(apiA$.subscriptions).toBe('--^---!');
expectSubscriptions(apiB$.subscriptions).toBe('------^--!');
```

Trong cùng pipeline, **chỉ P-R xuất hiện ở cuối**. Không cộng giá P-A và P-R vì đó là **các kết quả thay thế**, không phải hai dòng trong một giỏ hàng.

### 24.2. Trường hợp API A trả nhanh hơn

Đổi API A thành `cold('---x|')`: subscribe frame 2, phát x frame **5**, complete frame **6**. Vì B chỉ được phát sau debounce ở frame 6, A đã có thể phát **success A tại frame 5**. Điều đó là đúng theo policy “query mới chỉ có hiệu lực khi debounce xong”. Nếu UX quy định “người dùng bắt đầu nhập B tại frame 4 thì A không được cập nhật UI nữa”, cần hủy A ngay theo raw input hoặc guard thêm raw-input revision; không thể kết luận `switchMap` sai.

### 24.3. Query rỗng và HTTP lỗi

- Lọc bỏ query rỗng **trước** `switchMap` làm mất tín hiệu hủy; để query rỗng đi vào nhánh idle/cancel.
- Đặt `catchError` **trong HTTP inner** để sau GET A lỗi, input B vẫn kích hoạt search.
- Error không phải `success[]`; UI nên phân biệt `kind='error'` và `kind='success',rows=[]`.

### 24.4. Retry, timeout và animation

- `retry`: attempt1 subscribe frame 0, lỗi frame 1; attempt2 subscribe frame 4, lỗi 5; attempt3 subscribe 8, lỗi 9. `count=2` nghĩa **hai lần thử lại**, tổng **ba attempts**.
- `timeout({first:5})`: source đầu tiên phát ở frame8 sẽ bị cắt tại **frame5**, nhận fallback hoặc TimeoutError tùy cấu hình; ví dụ dùng `with:()=>of('timeout')` phát `(t|)` tại frame 5.
- `animationFrames` trong RxJS `run` có thể cần `animate` để định nghĩa virtual paint ticks; native DOM/render vẫn có lifecycle riêng.

### 24.5. Promise và microtasks

`Promise.resolve('OK')` không phát trong frame 0 mà phải đợi **host microtask**. `TestScheduler.run` có thể flush RxJS `timer` nhưng không chờ `await` continuation. `await` cho Promise được đặt **sau `run`** nếu observable nguồn được settle dưới virtual scheduler.

Dùng cold Observable để kiểm operator và async test/deferred Promise để kiểm adapter. `from(promise)` không làm Promise có `cancel()`; unsubscribed observer không còn nhận `next`, nhưng Promise/fetch công việc bên ngoài có thể tiếp tục. `firstValueFrom(NEVER)` hay `lastValueFrom` trên nguồn không complete có thể treo; thêm `take/timeout/default` theo contract, đồng thời có runner timeout.

### 24.6. Native timer, clock và test runner

`setTimeout(handler,20)` không đi qua RxJS scheduler nếu gọi trực tiếp. Với Zone.js + test runner hỗ trợ, dùng Angular `fakeAsync/tick/flushMicrotasks`; với Jest/Vitest, dùng fake timers đúng runner hoặc async mock. Angular docs hiện hành ghi **fakeAsync cần Zone.js và không dùng với Vitest runner**. `Date.now()` không tăng cùng virtual frame; tính TTL phải có fake injected `Clock`. `TestScheduler.frame` không phải UNIX epoch.

### 24.7. Angular HTTP, NgRx và auth

`HttpTestingController` test được GET URL, response do `flush` quyết định và `TestRequest.cancelled` khi HttpClient unsubscribes. Nó **không chứng minh server dừng, rollback hoặc đã kiểm quyền**. Với root Store nhiều producers, outcome phải mang và được reducer so **requestId, queryKey, scopeKey và generation**. Logout A/gen3 clear private state, cancel request, cache invalidate; login B/gen5 không tái dùng dữ liệu private A dù product ID giống.

Angular `toObservable(signal)` có scheduling theo effect/stabilization, không tự được TestScheduler flush. TestBed/harness phù hợp cho component và Signals, không thay bằng marble khi phải xác minh DOM.

### 24.8. Đáp án tiền minh họa

Ở frame 8, kết quả hiện hành là **P-R giá 230.000 VND**. **Không** cộng thêm P-A giá 180.000 VND vì A đã bị hủy và không phải dòng hiện hành. Giá hiển thị tìm kiếm không phải receipt đặt hàng; backend phải xác minh tồn kho, giá, giảm giá và quyền khi thực hiện transaction.

### 24.9. Bốn tầng kiểm thử đề xuất

1. **Pure RxJS marble**: fake `hot` query/action, `cold` API; assert output, timing, subscription, timeout/backoff.
2. **Promise/third-party adapter**: controlled Promise/AbortController/fake native timer; async/await hoặc runner fake timers.
3. **Angular/NgRx integration**: `HttpTestingController`, TestBed providers, real reducers/selectors, SignalStore public methods, `DestroyRef` teardown.
4. **Browser/server contract**: E2E user events/navigation, authorization, cache invalidation, backend idempotency/receipt nơi thích hợp.

Mỗi tầng có **câu hỏi và quyền điều khiển riêng**; ghép test theo trách nhiệm, không dùng một kết quả “pass” ở tầng 1 để khẳng định tầng 4 đã đúng.

## 25. Phản ví dụ phổ biến

### 25.1. “Cứ là Observable thì TestScheduler sẽ ảo hóa”

Sai nếu Observable lấy nguồn từ Promise/native setTimeout/HTTP. **Sửa:** truy origin của scheduling, fake tại boundary.

### 25.2. “`from(Promise.resolve(x))` sẽ emit ở marble `(x|)`”

Sai: Promise callbacks chạy trên host microtask. **Sửa:** async test hoặc cold Observable.

### 25.3. “`run(async () => await promise)` sẽ đợi Promise trước flush”

Sai: `run` không làm callback trở thành async-aware scheduler. **Sửa:** callback `run` đồng bộ, `await` bên ngoài.

### 25.4. “`flush()` của TestScheduler cũng flush mọi microtask”

Sai: chỉ flush TestScheduler actions. **Sửa:** `await`/`flushMicrotasks` trong môi trường Zone thích hợp.

### 25.5. “`from(promise,scheduler)` virtual hóa promise resolution”

Sai: Promise settlement vẫn do host. **Sửa:** cold fake cho operator timing.

### 25.6. “Fake timers và TestScheduler là một”

Sai: runner fake timers can thiệp host timer APIs, TestScheduler điều khiển RxJS scheduled work. **Sửa:** chọn một owner cho mỗi delay và test ở tầng tương ứng.

### 25.7. “Angular `fakeAsync` chạy được trong Vitest”

Không theo tài liệu Angular hiện hành. **Sửa:** dùng async/await, Vitest fake timers, TestBed/harness tùy bài toán và setup.

### 25.8. “`expectObservable` output đúng là đủ chứng minh cancel”

Chưa chắc. **Sửa:** kiểm `expectSubscriptions` hoặc `TestRequest.cancelled` riêng.

### 25.9. “Unsubscribe `from(Promise)` hủy Promise”

Sai: chỉ đóng subscription. **Sửa:** adapter hỗ trợ AbortController/cancel nếu cần, test teardown riêng.

### 25.10. “HttpTestingController.flush là virtual frame”

Sai: flush chủ động đưa response vào HTTP test backend. **Sửa:** đừng gán marble frame cho nó nếu không có scheduling khác.

### 25.11. “`debounceTime` trước `switchMap` hủy ngay lúc user gõ”

Chỉ hủy khi input **đi qua debounce** và làm `switchMap` chuyển inner. **Sửa:** nếu UX muốn hủy ngay, thiết kế policy theo raw input.

### 25.12. “Lọc query rỗng sẽ tự cắt GET”

Sai nếu `filter` đứng trước `switchMap`; không có event tới inner để cancel. **Sửa:** phát command idle hoặc notifier.

### 25.13. “Đặt `catchError` ngoài stream không ảnh hưởng retry”

Có thể khiến outer input stream complete. **Sửa:** xử lý lỗi trong HTTP inner.

### 25.14. “Giá trị trong Promise luôn resolve nên test không cần deadline”

`NEVER`, non-completing streams hoặc SDK pending có thể treo. **Sửa:** timeout, take, default và test runner safeguards.

### 25.15. “`Date.now()` là đồng hồ TestScheduler”

Sai: wall-clock và virtual clock khác nhau. **Sửa:** inject Clock hoặc SchedulerLike đúng chỗ.

### 25.16. “Marble test đồng thời xác minh Angular DOM update”

Sai: Angular lifecycle/effect scheduling có boundary riêng. **Sửa:** TestBed/harness/DOM tests.

### 25.17. “Click/Router sẽ xảy ra ở frame vì viết `hot`”

`hot` chỉ mô phỏng event input cho pure RxJS test; không click DOM thật. **Sửa:** component/Router harness.

### 25.18. “Client cancel đồng nghĩa server không xử lý request”

Không có bảo đảm đó cho POST/PATCH hoặc ngay cả GET. **Sửa:** backend authorization, transaction/idempotency và reconciliation.

### 25.19. “Request mới nhất luôn là dữ liệu server mới nhất”

Không nhất thiết; server replica/cache/ETag có thể khác. **Sửa:** request correlation cho UI và revision/refresh policy từ backend.

### 25.20. “NgRx action từ session A cũ vẫn ghi vào session B nếu dùng switchMap”

Một Effect có thể hủy đúng, nhưng outcome từ source khác vẫn tới. **Sửa:** reducer guard requestId/queryKey/scopeKey/generation và reset private cache.

## 26. Checklist trước khi chấp nhận test

- **Nguồn thời gian:** tác vụ thuộc RxJS scheduler, host Promise microtask, native timer, HTTP hay Angular lifecycle?
- **Mục đích:** kiểm thời điểm next/error/complete, subscription teardown, DOM, HTTP adapter hay backend contract?
- **Run mode:** có dùng `testScheduler.run(callback)` đồng bộ? Đã nhớ 1 frame = 1 virtual ms cho RxJS 7 run?
- **Marble:** có tính đúng offset subscription cold, grouping `(a|)`, completion và time progression?
- **Values:** có so payload đầy đủ, không chỉ số lần events?
- **Subscriptions:** có kiểm `expectSubscriptions` khi yêu cầu cancellation?
- **Operator:** debounce, switchMap, timeout, retry có đúng flattening/teardown semantics?
- **Error:** có `catchError` trong inner để stream sau lỗi còn sống?
- **Promise:** có tách async boundary, không `await` bên trong `run`?
- **firstValueFrom:** có chính sách hoàn tất/timeout tránh pending?
- **Native timers:** có dùng fake timers/Zone đúng runner, không trộn clocks vô cớ?
- **Angular:** `HttpTestingController` có đúng provider order và `verify()`?
- **Lifecycle:** component destroy có hủy subscription/inner HTTP; root owner có reset theo session?
- **NgRx:** Effect core và reducer guards được test riêng; auth scope/generation không đoán từ URL?
- **Signals:** có kiểm stabilization/change detection bằng Angular tools thay vì TestScheduler?
- **Clock:** `Date.now()`, TTL, ETag/revision không bị đánh đồng với TestScheduler.frame?
- **Network:** không tuyên bố TestRequest.cancelled chứng minh server rollback?
- **Determinism:** không có real sleep/HTTP thật trong marble unit?
- **Runners:** Jasmine/Zone, Jest hoặc Vitest được phân biệt đúng API?
- **Cleanup:** fake timers được reset, subscriptions được unsubscribe, HTTP requests được verify?
- **SSR/security:** không đưa secrets vào action log/test output, không dùng browser global ngoài guard khi SSR?
- **Bài tập:** đã kiểm frame 2, 6, 8, 12; request A cancel ở 6; B success; không cộng hai response thay thế?

## 27. Tài liệu chính thức và kết luận

### RxJS

- [RxJS — Marble testing / TestScheduler.run](https://rxjs.dev/guide/testing/marble-testing): phân biệt run mode, hot/cold, subscription assertions và giới hạn Promise.
- [RxJS — TestScheduler API](https://rxjs.dev/api/testing/TestScheduler).
- [RxJS — Scheduler overview](https://rxjs.dev/guide/scheduler).
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime).
- [RxJS — retry](https://rxjs.dev/api/operators/retry).
- [RxJS — timeout](https://rxjs.dev/api/operators/timeout).
- [RxJS — firstValueFrom](https://rxjs.dev/api/index/function/firstValueFrom).
- [RxJS — lastValueFrom](https://rxjs.dev/api/index/function/lastValueFrom).
- [RxJS — animationFrames](https://rxjs.dev/api/index/function/animationFrames).

### Angular và NgRx

- [Angular — HttpClient testing](https://angular.dev/guide/http/testing).
- [Angular — HttpTestingController](https://angular.dev/api/common/http/testing/HttpTestingController).
- [Angular — fakeAsync (Zone.js-only; không dùng với Vitest)](https://angular.dev/api/core/testing/fakeAsync).
- [Angular — tick](https://angular.dev/api/core/testing/tick).
- [Angular — flushMicrotasks](https://angular.dev/api/core/testing/flushMicrotasks).
- [Angular — Zone.js testing utilities](https://angular.dev/guide/testing/zone-js-testing-utilities).
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop).
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests).
- [NgRx — Effects testing](https://ngrx.io/guide/effects/testing).
- [NgRx — Store testing](https://ngrx.io/guide/store/testing).
- [NgRx — SignalStore RxJS integration](https://ngrx.io/guide/signals/rxjs-integration).

**Ghi nhớ:** `TestScheduler.run` là **đồng hồ ảo cho những tác vụ được RxJS scheduler lập lịch**. `Promise.then/async-await` chạy trên JavaScript microtasks; native `setTimeout`, `fetch`, HTTP backend, DOM và Angular render có owners khác. Một pipeline `switchMap(from(promise))` có thể là code production hợp lệ nhưng không trở thành marble-deterministic. Hãy **marble-test phần RxJS thuần bằng cold/hot Observables**, **async-test Promise**, **dùng HttpTestingController cho HttpClient**, và **TestBed/fake timers đúng runner** cho Angular/host tasks. Luôn kiểm **cả kết quả lẫn unsubscribe**, bảo vệ stale response theo request/session khi ghi state chung và không nhầm hủy client với hủy công việc server.
