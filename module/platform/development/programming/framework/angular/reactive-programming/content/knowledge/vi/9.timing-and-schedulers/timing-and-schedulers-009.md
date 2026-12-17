# Thiết kế thời gian thành phụ thuộc có thể điều khiển khi kiểm thử

Một pipeline RxJS có thể đúng về mặt giá trị nhưng sai về **thời điểm**: gõ hai ký tự quá nhanh khiến một request cũ vẫn được gửi, bộ đếm thời gian tiếp tục phát sau khi component bị hủy, hoặc thông báo “hết hạn” xuất hiện trước mốc yêu cầu. Nếu test chỉ dùng `setTimeout` thật rồi chờ, kết quả dễ chậm và thiếu ổn định. Giải pháp là thiết kế **thời gian như một phụ thuộc có thể thay thế**, cho phép kiểm thử chủ động di chuyển đồng hồ hoặc lịch phát sự kiện.

Đây là bài thuộc chương **Thời gian và scheduler** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng tới tổ chức trạng thái và sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm bài này là cách đưa **scheduler, khoảng thời gian và đồng hồ nghiệp vụ** qua ranh giới API rõ ràng để kiểm thử những hành vi phụ thuộc thời gian mà không dựa vào tốc độ máy.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt *thời gian theo lịch* (khi nào callback được phát) và *thời gian đồng hồ* (bây giờ là mấy giờ, dữ liệu đã hết hạn chưa).
2. Biết khi nào dùng `SchedulerLike` của RxJS, `TestScheduler`, Angular `fakeAsync/tick` hoặc một interface `Clock` riêng.
3. Truyền scheduler và khoảng thời gian vào pipeline dùng `timer`, `interval`, `debounceTime`, `delay` hay `timeout`.
4. Dùng thời gian ảo kiểm tra thứ tự emission, hoàn tất, dọn subscription và hủy nhánh HTTP cũ.
5. Tránh các phép thử chờ timer thật, dựa vào `Date.now()` ngầm định hoặc kết hợp nhiều cơ chế đồng hồ mà không rõ ai quản lý.
6. Xây service Angular có một nguồn thời gian có thể thay thế trong test, đồng thời vẫn chạy theo lịch thực ở ứng dụng.

## 1. Thời gian là đầu vào của hành vi, không chỉ là một con số

Giả sử màn hình tìm khóa học dùng các quy tắc:

- Người dùng ngừng gõ **300 ms** mới gọi API.
- Tự làm mới danh sách mỗi **60 giây**.
- Sau khi mất phản hồi **5 giây**, hiển thị trạng thái lỗi timeout.
- Một bản dữ liệu được coi là cũ khi đã quá **15 phút** kể từ `updatedAt`.

Các quy tắc trông giống nhau vì đều nói về mili giây, nhưng có hai dạng phụ thuộc riêng:

| Dạng | Câu hỏi | Ví dụ | Cách điều khiển trong test |
| --- | --- | --- | --- |
| **Lịch thực thi** | *Khi nào* một hành động hoặc notification sẽ chạy? | Debounce 300 ms; timer 60 s | Scheduler ảo hoặc fake timers |
| **Thời điểm hiện tại** | *Bây giờ* là thời điểm nào để so sánh mốc nghiệp vụ? | Hết hạn sau 15 phút | Interface Clock trả `now()` có thể thay thế |
| **Thời lượng cấu hình** | Khoảng chờ dài bao nhiêu? | Timeout 5 s | Truyền tham số hoặc config |

**Đừng cho rằng có một API tự động điều khiển cả ba.** `TestScheduler` quản lý công việc được lập lịch qua RxJS scheduler; nó không tự làm cho một SDK bên thứ ba, WebSocket thật hay mọi lời gọi `Date.now()` trong ứng dụng sử dụng thời gian ảo của nó.

~~~mermaid
flowchart TD
    B["Quy tắc nghiệp vụ"] --> T{"Cần biết điều gì?"}
    T -->|"Thực thi sau bao lâu?"| S["SchedulerLike + duration"]
    T -->|"Bây giờ là lúc nào?"| C["Clock.now()"]
    S --> V["TestScheduler / fakeAsync"]
    C --> F["FakeClock"]
    V --> A["Kiểm thử không chờ thời gian thật"]
    F --> A
~~~

### Phân biệt latency, deadline và thời gian quan sát

`debounceTime(300)` là điều kiện *chờ nguồn yên lặng 300 ms*, không có nghĩa request mạng được giải quyết trong 300 ms. `timeout(5000)` có thể báo lỗi khi không nhận notification đúng hạn, nhưng không đồng nghĩa một server request đã bị hủy ở phía server. `Date.now()` trả một mốc thời gian đồng hồ hệ thống, có thể thay đổi do chỉnh giờ; nó không phải công cụ đo chính xác mọi khoảng thời gian. Mỗi khái niệm cần một hợp đồng kiểm thử riêng.

## 2. Scheduler của RxJS là gì?

Trong RxJS, scheduler quyết định cách một số công việc được **xếp lịch**, thứ tự và thời điểm những công việc đó được thực hiện. Nhiều toán tử nhận scheduler như tham số tùy chọn, ví dụ:

~~~typescript
import {
  asyncScheduler, debounceTime, delay, interval,
  observeOn, subscribeOn, timer, timeout
} from 'rxjs';

const delayed$ = timer(1000, asyncScheduler);
const ticks$ = interval(500, asyncScheduler);

// Trong pipeline:
const result$ = ticks$.pipe(
  debounceTime(300, asyncScheduler),
  delay(100, asyncScheduler)
);
~~~

Các scheduler thường gặp:

| Scheduler | Đặc điểm điển hình | Điều cần tránh giả định |
| --- | --- | --- |
| `queueScheduler` | Xếp công việc theo hàng đợi đồng bộ, giúp xử lý đệ quy có thứ tự | Không làm tác vụ trở thành bất đồng bộ chỉ vì có scheduler |
| `asapScheduler` | Thường đưa công việc về lượt bất đồng bộ sớm, gần cơ chế microtask | Không phải Promise tùy ý nào cũng do scheduler này kiểm soát |
| `asyncScheduler` | Lập lịch bằng cơ chế bất đồng bộ dựa trên timer; phù hợp delay/interval | Không bảo đảm callback chạy chính xác từng mili giây ngoài đời |
| `animationFrameScheduler` | Lập lịch theo khung hình giao diện | Không phù hợp làm đồng hồ nghiệp vụ hoặc kiểm thử trên server không có animation frame |
| `TestScheduler` | Đồng hồ và queue ảo cho kiểm thử RxJS | Không tự điều khiển HTTP/Promise/DOM hoặc code ngoài cơ chế đã kết nối |

Với `asyncScheduler`, code chạy theo lịch thật trong sản phẩm. Với `TestScheduler`, cùng **logic pipeline** có thể được kiểm tra trong thời gian ảo, phát ngay các sự kiện ở frame được mô tả mà không cần thật sự ngủ 300 ms hoặc 60 giây.

### observeOn khác subscribeOn

Hai toán tử có tên dễ nhầm:

- `observeOn(scheduler)` lên lịch **gửi notification** (`next`, `error`, `complete`) xuống observer.
- `subscribeOn(scheduler)` lên lịch **thao tác subscribe vào upstream**; có thể làm trễ lúc producer được bắt đầu.

~~~typescript
import { Observable, asyncScheduler, observeOn } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('producer chạy');
  subscriber.next(7);
  subscriber.complete();
});

console.log('trước subscribe');
source$.pipe(observeOn(asyncScheduler)).subscribe({
  next: value => console.log('next:', value),
  complete: () => console.log('complete')
});
console.log('sau subscribe');
~~~

Theo đúng thứ tự:

~~~text
trước subscribe
producer chạy
sau subscribe
next: 7
complete
~~~

Producer vẫn đồng bộ; chỉ **notification** được lên lịch bất đồng bộ. Nếu đổi `observeOn(asyncScheduler)` thành `subscribeOn(asyncScheduler)`, producer cũng bắt đầu sau dòng “sau subscribe”. Đây là ví dụ tại sao một test chỉ nhìn giá trị cuối mà không quan sát thứ tự thực thi có thể bỏ sót lỗi.

## 3. Thiết kế API: truyền cả khoảng thời gian lẫn scheduler

Một hàm khó kiểm thử thường giấu scheduler ngay trong phần triển khai:

~~~typescript
import { debounceTime, Observable } from 'rxjs';

function difficultToTest(query$: Observable<string>) {
  return query$.pipe(debounceTime(300)); // Ngầm dùng lịch mặc định.
}
~~~

Điều chỉnh bằng cách đưa **cấu hình thời gian** ra interface và nhận scheduler từ ngoài:

~~~typescript
import {
  asyncScheduler, debounceTime, distinctUntilChanged,
  map, Observable, SchedulerLike
} from 'rxjs';

export interface SearchTiming {
  readonly debounceMs: number;
}

export function normalizedQueries(
  query$: Observable<string>,
  timing: SearchTiming = { debounceMs: 300 },
  scheduler: SchedulerLike = asyncScheduler
): Observable<string> {
  return query$.pipe(
    map(value => value.trim()),
    distinctUntilChanged(),
    debounceTime(timing.debounceMs, scheduler)
  );
}
~~~

**Một hàm, hai môi trường:**

- Production gọi `normalizedQueries(source$)`, áp dụng 300 ms trên `asyncScheduler`.
- Test gọi `normalizedQueries(source$, { debounceMs: 3 }, testScheduler)`, mô tả chính xác giá trị nào còn tồn tại sau 3 frame ảo.

Không nên thay 300 ms thành 3 ms **chỉ vì test muốn nhanh** nếu mục tiêu là kiểm thử đúng cấu hình production. Bạn cũng có thể giữ 300 ms và cho `TestScheduler` tiến 300 frame tức thì. Khả năng đặt duration qua API chủ yếu giúp tái sử dụng hàm và cô lập chính sách, không bắt buộc thay quy tắc nghiệp vụ.

### Vì sao các toán tử cần dùng cùng scheduler?

Nếu một pipeline dùng `debounceTime(300, injectedScheduler)` nhưng `timer(1000)` lại giữ scheduler thật, test ảo có thể điều khiển một nửa pipeline, còn nửa kia phụ thuộc event loop thực. Hãy truyền cùng scheduler tới **mọi công việc dự kiến được ảo hóa**. Ví dụ sau cần chờ đủ 300 ms yên lặng, rồi chờ thêm 200 ms; cả hai khoảng đều dùng một scheduler:

~~~typescript
import {
  asyncScheduler, debounceTime, map, Observable,
  SchedulerLike, switchMap, timer
} from 'rxjs';

export function delayedSearchTerms(
  terms$: Observable<string>,
  scheduler: SchedulerLike = asyncScheduler
): Observable<string> {
  return terms$.pipe(
    debounceTime(300, scheduler),
    switchMap(term =>
      timer(200, scheduler).pipe(map(() => term))
    )
  );
}
~~~

Lưu ý: `debounceTime` đã bỏ những emission ở giai đoạn gõ nhanh, còn `switchMap` hủy khoảng chờ 200 ms của term trước nếu term khác vượt qua debounce và đến trong lúc chờ. **Thời gian được lập lịch** và **quy tắc hủy** là hai trách nhiệm khác nhau.

## 4. Kiểm thử debounce bằng TestScheduler

`TestScheduler` từ `rxjs/testing` cung cấp *virtual time*. Trong chế độ `run` của RxJS 7, **mỗi ký tự vị trí trong marble string thường biểu diễn 1 ms ảo**; các ký hiệu `a`/`b` biểu diễn emission, `|` biểu diễn complete và `#` biểu diễn error. Test scheduler không chạy `setTimeout` thật để chờ.

~~~typescript
import { debounceTime } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('debounce theo thời gian ảo', () => {
  it('chỉ giữ giá trị sau khi nguồn yên lặng đủ 3 ms', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, expectObservable }) => {
      const source$ = hot('a-b------|', {
        a: 'an',
        b: 'angular'
      });

      const output$ = source$.pipe(debounceTime(3, scheduler));

      expectObservable(output$).toBe('-----b---|', {
        b: 'angular'
      });
    });
  });
});
~~~

Diễn giải bằng frame:

| Frame ảo | Điều xảy ra |
| --- | --- |
| 0 | Nguồn phát `an`; lên lịch kiểm tra debounce |
| 2 | Nguồn phát `angular`; `an` bị thay thế |
| 5 | Đã im lặng 3 ms kể từ `angular`; phát `angular` |
| 9 | Nguồn complete; kết quả complete |

Không cần `await new Promise(resolve => setTimeout(resolve, 3))` và không phụ thuộc tốc độ thực thi của CI. Điểm quan trọng là thiết kế **trì hoãn theo scheduler** có thể được điều khiển.

### Kiểm thử cùng hàm dùng trong sản phẩm

~~~typescript
import { TestScheduler } from 'rxjs/testing';
import { normalizedQueries } from './search-timing';

it('loại whitespace và các chuỗi lặp trước debounce', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const queries$ = hot('a-b-----c----|', {
      a: ' an ',
      b: 'an',
      c: 'rxjs'
    });

    const result$ = normalizedQueries(
      queries$,
      { debounceMs: 3 },
      scheduler
    );

    expectObservable(result$).toBe('---a-------c-|', {
      a: 'an',
      c: 'rxjs'
    });
  });
});
~~~

Ở đây `a` được chuẩn hóa thành `an`, `b` cũng thành `an` nên `distinctUntilChanged` chặn `b` trước khi debounce. Giá trị `an` phát ở frame 3; `c` ở frame 8, phát ở frame 11; luồng hoàn tất ở frame 13. Việc dùng đúng hàm production trong test tránh tạo một phiên bản logic riêng chỉ để thử.

**Lưu ý về hoàn tất:** `debounceTime` có thể phát giá trị cuối còn đang chờ **ngay khi upstream complete**, không nhất thiết đợi hết toàn bộ thời gian debounce. Khi viết marble test, phải xét cả dấu `|` của nguồn, đặc biệt nếu nguồn là `of(...)` đồng bộ hoàn tất ngay.

## 5. Kiểm thử timer/interval mà không chờ từng giây

Một bộ timer phát theo chu kỳ có thể làm test chạy hàng phút nếu dùng đồng hồ thật. Khi scheduler được truyền vào, có thể tiến qua 60 giây hoặc một giờ **chỉ bằng thời gian ảo**.

~~~typescript
import { map, take, timer } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('phát ba tick theo lịch có kiểm soát', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ expectObservable }) => {
    const ticks$ = timer(0, 5, scheduler).pipe(
      take(3),
      map(tick => String(tick))
    );

    expectObservable(ticks$).toBe('a----b----(c|)', {
      a: '0',
      b: '1',
      c: '2'
    });
  });
});
~~~

`timer(0, 5, scheduler)` phát ở frame 0, 5, 10. `take(3)` hoàn tất **ngay cùng frame 10** sau giá trị thứ ba, nên marble dùng `(c|)` để biểu diễn `next` và `complete` trong cùng frame.

### Không dùng `interval` vô hạn mà quên teardown

`interval` tự thân thường không complete. Nếu test không cắt nguồn, một stream polling có thể tiếp tục sinh tác vụ lịch ảo. Trong test có thể dùng `take(n)`, `takeUntil` hoặc một cửa sổ subscription:

~~~typescript
import { interval } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chỉ quan sát 2 tick trước khi unsubscribe', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ expectObservable }) => {
    const source$ = interval(3, scheduler);
    const subscription = '^--------!'; // Từ frame 0 đến frame 9.

    expectObservable(source$, subscription).toBe(
      '---a--b--', { a: 0, b: 1 }
    );
  });
});
~~~

Trong khoảng `[0, 9)`, `interval(3)` phát ở frame 3 và 6. Lượt ở frame 9 bị hủy tại ranh giới unsubscribe nên không được tính. Đây là ví dụ tốt để kiểm tra **subscription lifetime**, thay vì kiểm tra những timer ngoài phạm vi component.

## 6. Đồng hồ nghiệp vụ phải là phụ thuộc riêng

Một bài toán “khóa học được cập nhật trong 15 phút qua” cần so sánh **thời điểm hiện tại** với `updatedAt`, không chỉ quyết định khi nào gọi callback. Nếu hàm gọi thẳng `Date.now()`, test phải thay đổi đồng hồ toàn cục hoặc chấp nhận thời điểm chạy máy.

### Interface Clock và triển khai thật

~~~typescript
export interface Clock {
  /** Epoch milliseconds, cùng hệ quy chiếu với updatedAtMs. */
  now(): number;
}

export const systemClock: Clock = {
  now: () => Date.now()
};

export interface CourseSnapshot {
  readonly updatedAtMs: number;
}

export function isStale(
  snapshot: CourseSnapshot,
  ttlMs: number,
  clock: Clock = systemClock
): boolean {
  return clock.now() - snapshot.updatedAtMs >= ttlMs;
}
~~~

Trong test, thay `systemClock` bằng fake đơn giản:

~~~typescript
import { Clock, isStale } from './clock';

class FakeClock implements Clock {
  constructor(private currentMs: number) {}

  now(): number {
    return this.currentMs;
  }

  advanceBy(milliseconds: number): void {
    this.currentMs += milliseconds;
  }
}

it('chỉ hết hạn khi đã đủ 15 phút', () => {
  const start = 1_700_000_000_000;
  const clock = new FakeClock(start);
  const snapshot = { updatedAtMs: start };
  const ttlMs = 15 * 60 * 1000;

  expect(isStale(snapshot, ttlMs, clock)).toBe(false);

  clock.advanceBy(ttlMs - 1);
  expect(isStale(snapshot, ttlMs, clock)).toBe(false);

  clock.advanceBy(1);
  expect(isStale(snapshot, ttlMs, clock)).toBe(true);
});
~~~

Không có timer hoặc Promise ở đây. Test chứng minh chính xác ranh giới `ttlMs - 1` và `ttlMs`. Việc trừ hai epoch milliseconds có ý nghĩa vì cả hai dùng **cùng đơn vị và hệ quy chiếu**.

### Không nhầm đồng hồ và khoảng đo

`Clock.now()` ở ví dụ trên cung cấp mốc epoch do đồng hồ hệ thống quyết định. Nếu nghiệp vụ là đo **elapsed time** (độ trễ từ lúc bắt đầu đến lúc kết thúc), dùng nguồn thời gian đơn điệu phù hợp ở môi trường đó hoặc đo bằng scheduler chung trong kiểm thử. Đừng trộn `performance.now()` (tương đối theo ngữ cảnh chạy) với `Date.now()` (epoch milliseconds) rồi trừ trực tiếp.

Trong Angular, có thể đưa `Clock` qua `InjectionToken`:

~~~typescript
import { InjectionToken } from '@angular/core';
import { Clock, systemClock } from './clock';

export const APP_CLOCK = new InjectionToken<Clock>(
  'APP_CLOCK',
  { providedIn: 'root', factory: () => systemClock }
);
~~~

Khi test một service phụ thuộc thời điểm hiện tại, thay token bằng fake bằng cấu hình `providers`, thay vì mock `Date.now` trên toàn bộ bộ test. **Đồng hồ nghiệp vụ** và **scheduler RxJS** có thể được inject riêng để test đúng từng trách nhiệm.

## 7. Angular: inject scheduler vào service polling

Một service Angular cần tự tải danh sách khi có subscriber, làm mới mỗi 60 giây, đồng thời cho phép người dùng bấm nút làm mới. Ta dùng `InjectionToken<SchedulerLike>` để lịch timer có thể thay thế, còn logic HTTP và state ở service không đổi giữa production và test.

### Token scheduler

~~~typescript
import { InjectionToken } from '@angular/core';
import { asyncScheduler, SchedulerLike } from 'rxjs';

export const APP_SCHEDULER = new InjectionToken<SchedulerLike>(
  'APP_SCHEDULER',
  { providedIn: 'root', factory: () => asyncScheduler }
);
~~~

### Service giữ một luồng kết quả được chia sẻ

~~~typescript
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  catchError, concat, map, merge, of, shareReplay,
  Subject, switchMap, timer
} from 'rxjs';
import { APP_SCHEDULER } from './app-scheduler';

export interface Course {
  readonly id: number;
  readonly title: string;
}

type ReloadCause = 'timer' | 'manual';

export type CoursesState =
  | { kind: 'loading'; cause: ReloadCause }
  | { kind: 'success'; items: readonly Course[] }
  | { kind: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class CourseFeedService {
  private readonly http = inject(HttpClient);
  private readonly scheduler = inject(APP_SCHEDULER);
  private readonly refreshClickSubject = new Subject<void>();

  private readonly reload$ = merge(
    timer(0, 60_000, this.scheduler).pipe(
      map((): ReloadCause => 'timer')
    ),
    this.refreshClickSubject.pipe(
      map((): ReloadCause => 'manual')
    )
  );

  readonly state$ = this.reload$.pipe(
    switchMap(cause =>
      concat(
        of<CoursesState>({ kind: 'loading', cause }),
        this.http.get<readonly Course[]>('/api/courses').pipe(
          map((items): CoursesState => ({
            kind: 'success', items
          })),
          catchError(() => of<CoursesState>({
            kind: 'error',
            message: 'Không thể tải danh sách khóa học.'
          }))
        )
      )
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  refresh(): void {
    this.refreshClickSubject.next();
  }
}
~~~

Sơ đồ phụ thuộc:

~~~mermaid
flowchart TD
    CONFIG["APP_SCHEDULER"] --> T["timer(0, 60_000, scheduler)"]
    CLICK["refreshClickSubject"] --> M["merge trigger"]
    T --> M
    M --> SW["switchMap: thay HTTP cũ"]
    SW --> HTTP["HttpClient GET"]
    SW --> LO["loading"]
    HTTP --> OK["success / error state"]
    LO --> SH["shareReplay(refCount)"]
    OK --> SH
    SH --> VIEW["AsyncPipe / toSignal"]
    TEST["Kiểm thử"] -. "Thay APP_SCHEDULER" .-> CONFIG
~~~

Những điểm cần nắm:

1. `timer(0, 60_000, this.scheduler)` bắt đầu khi pipeline được subscribe, không phải khi chỉ tạo service. Khi timer phát, service bắt đầu HTTP ngay thông qua `switchMap`.
2. `switchMap` là chính sách **lượt tải mới nhất thắng**; nó unsubscribe request cũ khi có trigger mới. Nó không bảo đảm server đã hoàn tác công việc.
3. `catchError` nằm bên trong nhánh request để lỗi HTTP không làm chết lịch timer hoặc nút làm mới.
4. `shareReplay({ bufferSize: 1, refCount: true })` giúp các subscriber của cùng `state$` dùng chung nguồn. Khi tất cả rời đi, upstream timer và HTTP đang hoạt động được unsubscribe.
5. Scheduler và khoảng 60 giây có thể tách thành hai token/config nếu sản phẩm cần thay đổi chu kỳ theo môi trường; trong bài này chu kỳ là quy tắc cố định, còn scheduler là phụ thuộc cần điều khiển.

### Component dùng AsyncPipe

~~~typescript
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { CourseFeedService } from './course-feed.service';

@Component({
  selector: 'app-course-feed',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="feed.refresh()">Làm mới</button>
    @if (feed.state$ | async; as state) {
      @switch (state.kind) {
        @case ('loading') {
          <p role="status">Đang tải ({{ state.cause }})...</p>
        }
        @case ('error') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('success') {
          <ul>
            @for (course of state.items; track course.id) {
              <li>{{ course.title }}</li>
            } @empty {
              <li>Chưa có khóa học.</li>
            }
          </ul>
        }
      }
    }
  `
})
export class CourseFeedComponent {
  readonly feed = inject(CourseFeedService);
}
~~~

Nếu service được cung cấp ở phạm vi root thì nhiều component có thể chia sẻ cùng `state$` khi cùng subscribe. Nếu muốn lịch chỉ hoạt động theo **một màn hình độc lập**, đặt phạm vi service phù hợp với vòng đời feature. Không chỉ xét khả năng test mà còn cần xác định ai sở hữu timer và ai có quyền làm mới.

## 8. Angular fakeAsync/tick: kiểm tra scheduler thật dưới đồng hồ giả

Ở lớp test Angular, `fakeAsync` và `tick` cho phép điều khiển **timer bất đồng bộ mà Zone.js theo dõi**. Đây là cách thuận tiện khi cần kiểm tra phối hợp service/component với `HttpTestingController`. `TestScheduler` phù hợp hơn cho mô hình marble của pipeline RxJS thuần. Hai cơ chế phục vụ các tầng khác nhau; không nên pha chúng cùng lúc nếu không cần.

Ví dụ test service `CourseFeedService` ở trên, không chỉnh code production:

~~~typescript
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideHttpClient } from '@angular/common/http';
import { CourseFeedService, CoursesState } from './course-feed.service';

describe('CourseFeedService - thời gian kiểm soát', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('phát timer đầu, hủy request cũ và tải lại sau 60 giây',
    fakeAsync(() => {
      const feed = TestBed.inject(CourseFeedService);
      const http = TestBed.inject(HttpTestingController);
      const states: CoursesState[] = [];
      const subscription = feed.state$.subscribe(s => states.push(s));

      tick(0); // timer(0) phát trong vùng fakeAsync.
      const first = http.expectOne('/api/courses');
      expect(states.at(-1)?.kind).toBe('loading');

      feed.refresh();
      expect(first.cancelled).toBeTrue();
      const manual = http.expectOne('/api/courses');
      manual.flush([{ id: 1, title: 'RxJS' }]);
      expect(states.at(-1)).toEqual({
        kind: 'success',
        items: [{ id: 1, title: 'RxJS' }]
      });

      tick(60_000);
      const nextPeriodic = http.expectOne('/api/courses');
      nextPeriodic.flush([{ id: 2, title: 'Signals' }]);

      expect(states.at(-1)).toEqual({
        kind: 'success',
        items: [{ id: 2, title: 'Signals' }]
      });

      subscription.unsubscribe(); // Dọn timer định kỳ.
      http.verify({ ignoreCancelled: true });
    })
  );
});
~~~

Ở ví dụ này, gọi `tick(60_000)` không cần đợi một phút ngoài đời. Vì `asyncScheduler` dựa vào timer mà Zone.js có thể theo dõi, vùng `fakeAsync` điều khiển các mốc đó. `HttpTestingController` điều khiển **kết quả HTTP** độc lập với việc tiến timer.

**Lưu ý theo môi trường:** `fakeAsync` cần cấu hình test Angular có hỗ trợ Zone/fakeAsync phù hợp. Với môi trường zoneless hoặc test runner giả lập timer riêng, cách thiết lập và API flush có thể khác; khi đó có thể ưu tiên injection `TestScheduler` ở lớp logic thuần và mock HTTP riêng thay vì giả định `tick` áp dụng cho mọi runtime.

### Các điểm dễ sai khi dùng tick

- `tick(0)` không có nghĩa “không làm gì”: nó có thể kích hoạt timer có delay bằng 0 và xử lý các microtask đang chờ.
- `tick(60_000)` có thể kích hoạt **nhiều timer** nếu pipeline có các chu kỳ ngắn hơn; hãy biết chính xác timeline mong đợi.
- Test chỉ gọi `flush` cho request HTTP mà không `tick` timer sẽ không thấy một request do timer chưa tới hạn.
- `fakeAsync` không làm một Promise SDK bên ngoài trở thành **có thể hủy**; nó chỉ có thể kiểm soát phần async được hỗ trợ trong vùng kiểm thử.
- Với nguồn định kỳ, hãy unsubscribe hoặc dùng cơ chế dọn periodic task tương ứng, không để timer rò sang test khác.

## 9. Kiểm thử luồng bậc cao bằng scheduler: hủy đúng nhánh

Khi từ khóa mới đến, `switchMap` cần ngừng chờ request cũ. Thời gian ảo giúp dựng một tình huống mà response A **chắc chắn đến sau** thời điểm B được phát.

~~~typescript
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('switchMap cancellation', () => {
  it('loại kết quả của A khi B tới trước', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
      const query$ = hot('a---b----|', { a: 'A', b: 'B' });

      const requestA$ = cold('------x|', { x: 'A-result' });
      const requestB$ = cold('--y|', { y: 'B-result' });

      const results$ = query$.pipe(
        switchMap(query => query === 'A' ? requestA$ : requestB$)
      );

      expectObservable(results$).toBe('------y--|', {
        y: 'B-result'
      });

      // A: subscribe tại frame 0, hủy tại frame 4.
      expectSubscriptions(requestA$.subscriptions).toBe('^---!');
      // B: subscribe tại frame 4, hoàn tất ở frame 7.
      expectSubscriptions(requestB$.subscriptions).toBe('----^--!');
    });
  });
});
~~~

Diễn tiến:

~~~mermaid
sequenceDiagram
    participant Q as Query
    participant A as Inner A
    participant B as Inner B
    participant S as Subscriber
    Q->>A: A tại t=0
    Q->>A: unsubscribe A tại t=4
    Q->>B: subscribe B tại t=4
    B-->>S: B-result tại t=6
    Note over A: A-result dự kiến t=6 nhưng subscription đã đóng
    Note over Q,S: outer complete t=9, output complete
~~~

Kiểm thử này chứng minh **subscription A bị đóng** và kết quả A không đến observer. Nó **không** chứng minh một Promise không abort được đã thật sự ngừng làm việc, cũng không chứng minh server hủy transaction. Với SDK Promise, thêm test `deferred` cho work tiếp tục resolve nhưng UI không nhận dữ liệu cũ.

### Khi cần debounce trước switchMap

Một số pipeline viết `query$.pipe(debounceTime(300), switchMap(...))`. Trong **khoảng 300 ms trước khi từ khóa mới qua debounce**, request cũ vẫn có thể hoàn tất và phát kết quả; `switchMap` chưa nhận được sự kiện thay thế.

Nếu yêu cầu là **vô hiệu hóa kết quả cũ ngay khi phím đầu tiên của query mới được nhập**, điều phối event mới tại bước phía ngoài **trước khi chờ debounce của chính event đó**:

~~~typescript
import { switchMap, timer, map } from 'rxjs';

// Mỗi thay đổi query tới switchMap ngay lập tức:
const searchTerms$ = query$.pipe(
  switchMap(query => timer(300, scheduler).pipe(
    map(() => query)
  ))
);

// Nếu cần gọi HTTP, đặt HTTP trong cùng nhánh switchMap điều phối
// để request cũ bị unsubscribe NGAY khi query mới phát,
// thay vì chỉ chuyển query thành inner timer rồi tạo switchMap HTTP bên ngoài.
~~~

**Cảnh báo:** nếu chỉ dùng `searchTerms$.pipe(switchMap(query => http.get(...)))`, HTTP cũ vẫn không bị hủy ngay khi query mới đến, vì outer HTTP switchMap chỉ thấy query sau 300 ms. Để hủy tức thì, hãy đặt cả **timer chờ và HTTP trong cùng một switchMap ngoài**:

~~~typescript
import {
  catchError, concat, map, of, switchMap, timer
} from 'rxjs';

const searchState$ = query$.pipe(
  switchMap(query => {
    if (!query.trim()) return of({ kind: 'idle' as const });

    return concat(
      of({ kind: 'loading' as const, query }),
      timer(300, scheduler).pipe(
        switchMap(() => searchApi(query)),
        map(items => ({ kind: 'success' as const, query, items })),
        catchError(() => of({
          kind: 'error' as const,
          query,
          message: 'Không tải được dữ liệu'
        }))
      )
    );
  })
);
~~~

Ở đây toàn bộ nhánh chờ và request cũ bị unsubscribe khi `query$` phát bất kỳ giá trị mới nào. Điều kiện query rỗng cũng đi qua `switchMap` để đóng nhánh trước rồi phát `idle`. Lưu ý `searchApi` là adapter minh họa trả Observable và có thể thay bằng một hàm dependency inject được trong test.

## 10. Tách dependency khi timeout, retry và lịch làm mới

Các toán tử khác cũng có lịch cần điều khiển:

~~~typescript
import {
  Observable, SchedulerLike, asyncScheduler,
  retry, timeout, timer
} from 'rxjs';

export function withDeadline<T>(
  input$: Observable<T>,
  timeoutMs: number,
  scheduler: SchedulerLike = asyncScheduler
): Observable<T> {
  return input$.pipe(
    timeout({ first: timeoutMs, scheduler })
  );
}

export function retryWithDelay<T>(
  source$: Observable<T>,
  retryDelayMs: number,
  scheduler: SchedulerLike = asyncScheduler
): Observable<T> {
  return source$.pipe(
    retry({
      count: 2,
      delay: () => timer(retryDelayMs, scheduler)
    })
  );
}
~~~

Trong `timeout({ first: timeoutMs, scheduler })`, chỉ giới hạn **thời gian chờ emission đầu tiên**. Nếu yêu cầu là “không được quá 5 giây cho toàn bộ tác vụ từ đầu tới cuối”, cần một cơ chế deadline bao quanh toàn bộ vòng đời tương ứng, không chỉ timeout giữa các notification. Điều kiện deadline phải được định nghĩa rõ trong đặc tả.

Với `retry`, scheduler của timer chờ retry là dependency; **chính sách số lần thử** (`count`) là tham số riêng. Nếu API có side effect, retry có thể thực hiện lại công việc: phải xét idempotency và mã lỗi nào có thể thử lại.

### Kiểm thử timeout bằng marble

`timeout` phát đối tượng `TimeoutError` khi quá hạn. Nếu so sánh error trực tiếp bằng marble `#`, phải xác nhận đúng loại/đối tượng lỗi, không dùng `undefined` thay thế. Trong bài toán UI, thường dễ hiểu hơn khi dùng `catchError` chuyển timeout thành giá trị trạng thái trước khi so marble:

~~~typescript
import { catchError, of, timeout } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chuyển lỗi timeout thành trạng thái dễ kiểm tra', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-----a|', { a: 1 });

    const result$ = source$.pipe(
      timeout({ first: 3, scheduler }),
      catchError(() => of('TIMEOUT'))
    );

    expectObservable(result$).toBe('---(t|)', {
      t: 'TIMEOUT'
    });
  });
});
~~~

Trường hợp này thời gian thực thi test vẫn gần như tức thì: lỗi timeout xảy ra ở frame 3 ảo và được chuyển thành emission `TIMEOUT` rồi complete cùng frame.

## 11. Những sai lầm làm test thời gian thiếu ổn định

| Cách làm dễ lỗi | Rủi ro | Cách thiết kế phù hợp |
| --- | --- | --- |
| `await sleep(500)` để thử debounce 300 ms | Test chậm và vẫn có thể flaky trên CI tải cao | `TestScheduler` hoặc `fakeAsync/tick` |
| Gọi `Date.now()` bên trong logic nghiệp vụ | Test phụ thuộc đồng hồ máy | Inject `Clock.now()` |
| Dùng scheduler thật ở một phần pipeline, scheduler ảo ở phần khác | Timeline không được điều khiển nhất quán | Truyền scheduler vào toàn bộ chỗ lên lịch có liên quan |
| Đổi 300 ms thành 1 ms chỉ để test nhanh | Test không còn xác minh đúng chính sách production | Dùng 300 frame ảo hoặc config thời lượng chính thức |
| Chỉ test giá trị, không test unsubscribe | Bỏ sót timer hoặc request cũ còn sống | Assert cả emissions và `subscriptions` |
| Mặc định timer(0) là emission đồng bộ | Sai thứ tự log hoặc assert quá sớm | Ghi rõ scheduler và xử lý tick/frame 0 |
| Giả định `debounceTime` hủy HTTP cũ ngay khi input thay đổi | Request cũ có thể phát trong thời gian debounce | Đặt cả timer chờ và HTTP trong `switchMap` nhận input trực tiếp |
| Dùng `flush()` không giới hạn với stream vô hạn | Test có thể chạy quá nhiều tác vụ định kỳ | Cắt stream bằng `take`/unsubscribe |
| Giả định fakeAsync điều khiển mọi nguồn ngoài RxJS | SDK/web worker/socket thật không nhất thiết tuân theo | Mock adapter và kiểm tra quyền ghi state |
| Kiểm thử UI bằng một timer nhưng quên network | Không khống chế được thứ tự response | Kết hợp đồng hồ giả với mock HTTP hoặc deferred Promise |
| Trừ `Date.now()` cho `performance.now()` | Hai mốc không cùng hệ quy chiếu | Dùng cùng một Clock/mốc thời gian |

## 12. Quy trình thiết kế và kiểm thử từng bước

Đối với một feature Angular có timing, có thể theo thứ tự:

1. **Viết yêu cầu thành các mốc đo được:** “Gửi sau 300 ms yên lặng”, “báo timeout khi quá 5 giây chưa có phản hồi đầu”, “tải mỗi 60 giây”.
2. **Xác định nguồn và điểm hủy:** event đầu vào, inner Observable, lúc component rời view và những callback có thể còn chạy.
3. **Tách dependency:** duration thành config, `SchedulerLike` vào toán tử, `Clock` vào logic kiểm tra deadline/cache.
4. **Đưa state thành các nhánh rõ:** `idle/loading/success/error`; không suy trạng thái chỉ từ việc timer đã chạy.
5. **Viết timeline trước:** ghi ra frame nào phát event, frame nào bị hủy, frame nào xuất hiện HTTP response.
6. **Kiểm thử logic thuần bằng `TestScheduler`:** emission, complete, error và subscription.
7. **Kiểm thử tích hợp Angular:** dùng `HttpTestingController` với `fakeAsync/tick` khi môi trường hỗ trợ hoặc mock scheduler/adapter phù hợp.
8. **Kiểm thử trường hợp đan xen:** input B đến trong debounce của A, B đến khi HTTP A đang chạy, hủy view, retry, timeout sát ranh giới.
9. **Kiểm tra tài nguyên:** không còn timer/HTTP subscriber sau khi không có người đọc; các Promise không hủy được vẫn không ghi state sau khi bị thay thế.

## 13. Bài tập thực hành

**Tình huống:** màn hình khóa học có một ô tìm kiếm và một chức năng làm mới:

- Người dùng nhập từ khóa; chỉ gửi request khi từ khóa đã yên lặng **400 ms**.
- Khi từ khóa mới đến, dữ liệu của request trước không được ghi đè kết quả mới.
- Màn hình tự làm mới theo bộ lọc hiện hành mỗi **30 giây**.
- Nếu một yêu cầu chưa có phản hồi đầu sau **2 giây**, hiển thị lỗi timeout.
- Kết quả cache được coi là cũ khi đã quá **10 phút** kể từ lần cập nhật.
- Màn hình có thể bị hủy bất cứ lúc nào.

### Yêu cầu

1. Phân loại các mốc trên thành **Scheduler**, **duration config** và **Clock**. Mốc nào cần kiểm tra ở điểm commit state?
2. Thiết kế chữ ký hàm nhận `SchedulerLike`, khoảng 400 ms và adapter HTTP hoặc SDK giả.
3. Vẽ flowchart điều phối event, chờ 400 ms, thay request cũ, timeout 2 giây và cập nhật state.
4. Viết `TestScheduler` để kiểm tra hai từ khóa cách nhau 100 ms: từ khóa đầu không gửi request.
5. Viết kiểm thử khi request đầu đã bắt đầu, từ khóa mới đến và phản hồi đầu về muộn.
6. Viết test `FakeClock` tại ranh giới hết hạn 10 phút trừ 1 ms và đúng 10 phút.
7. Xác nhận timer làm mới ngừng hoạt động sau khi người đọc cuối cùng unsubscribe.

### Gợi ý tự đối chiếu

| Quy tắc | Phụ thuộc phù hợp |
| --- | --- |
| Đợi 400 ms yên lặng | `debounceTime(400, scheduler)` hoặc một nhánh `timer(400, scheduler)` có điều phối phù hợp |
| Làm mới mỗi 30 s | `timer(0, 30_000, scheduler)` |
| Timeout 2 s | Toán tử `timeout` với scheduler và hợp đồng “first/each” rõ ràng |
| Cache cũ sau 10 phút | `Clock.now()` so với `updatedAtMs` |
| Không ghi đè kết quả cũ | `switchMap` và/hoặc kiểm tra `requestId` tại điểm ghi |
| Rời màn hình | `AsyncPipe`/`toSignal`/`takeUntilDestroyed` hoặc unsubscribe theo vòng đời |

Một API nhỏ để test phần yên lặng có thể là:

~~~typescript
import {
  asyncScheduler, debounceTime, Observable, SchedulerLike
} from 'rxjs';

export function stableTerms(
  source$: Observable<string>,
  quietMs = 400,
  scheduler: SchedulerLike = asyncScheduler
): Observable<string> {
  return source$.pipe(debounceTime(quietMs, scheduler));
}
~~~

Nếu cần hủy request đang chạy **ngay** khi ký tự mới xuất hiện, chỉ đặt `debounceTime` trước `switchMap` là chưa đủ. Hãy tổ chức cả thời gian chờ lẫn lời gọi API trong **một nhánh `switchMap` nhận sự kiện đầu vào tức thì**. Và nếu nguồn không thể abort, tiếp tục bảo đảm kết quả cũ không có quyền cập nhật state bằng subscription và kiểm tra request ID khi có đường ghi nằm ngoài pipeline.

## Tổng kết

Thiết kế thời gian có thể kiểm thử nghĩa là **không giấu thời gian trong code nghiệp vụ**. Hãy đưa `SchedulerLike` vào các toán tử lập lịch, đưa khoảng thời lượng ra cấu hình có ý nghĩa, đưa `Clock.now()` vào các quyết định theo mốc thời gian và dùng `TestScheduler` hoặc Angular `fakeAsync/tick` để mô phỏng timeline. Sau cùng, kiểm tra **cả thứ tự emission, thời điểm hủy và quyền cập nhật trạng thái**. Khi tách rõ những phụ thuộc này, các tình huống debounce, timeout, polling, response đảo thứ tự và component teardown có thể được thử nhanh, tái lập được và phản ánh đúng quy tắc của ứng dụng Angular.
