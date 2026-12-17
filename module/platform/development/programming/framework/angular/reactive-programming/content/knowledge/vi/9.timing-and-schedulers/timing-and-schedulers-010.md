# Hủy timer và dừng polling theo vòng đời hoặc trạng thái ứng dụng

Trong ứng dụng Angular, một trang dashboard có thể làm mới dữ liệu sau mỗi 5 giây, hiển thị thông báo sau một khoảng chờ, hoặc tự tải lại danh sách khi người dùng quay về tab. Những công việc này thường dùng `timer`, `interval` và scheduler của RxJS. Nhưng nếu component đã bị hủy, tab không còn hoạt động hoặc người dùng tắt chế độ cập nhật, **timer và HTTP vẫn chạy** sẽ làm tốn tài nguyên, tạo request thừa và có thể gây cập nhật trạng thái không còn hợp lệ.

Bài thuộc chương **Thời gian và scheduler** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu của mô-đun là tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ và bất đồng bộ; kiểm soát đăng ký, hủy yêu cầu cũ; và kiểm thử chuyển đổi trạng thái. Ở đây, ta phân biệt rõ **tạo tác vụ theo lịch**, **ngừng nhận thông báo**, **hủy tác vụ đang chạy**, **tạm dừng rồi tiếp tục** và **kết thúc vĩnh viễn theo vòng đời**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thời điểm phát đầu tiên và hành vi hủy của `timer`, `interval`.
2. Biết vì sao unsubscribe có thể giải phóng timer RxJS nhưng không luôn hủy một Promise hoặc công việc đã được gửi tới máy chủ.
3. Dùng `takeUntil` và `takeUntilDestroyed` đúng vị trí để kết thúc chuỗi polling, kể cả Observable con.
4. Thiết kế polling không chồng HTTP bằng `exhaustMap`; phân biệt với `switchMap`, `concatMap` và `mergeMap`.
5. Tạm dừng và tiếp tục polling theo nút bật/tắt, khả năng hiển thị tab hoặc trạng thái ứng dụng.
6. Quản lý `loading/success/error/paused` bằng Signals, đưa luồng vào NgRx Effects, và kiểm thử bằng thời gian ảo.

## 2. `timer` và `interval` tạo lịch phát như thế nào?

`interval(periodMs)` phát các số nguyên tăng dần, bắt đầu từ `0` **sau khi đợi một chu kỳ**. `timer(dueMs)` phát `0` sau khoảng chờ đã chọn rồi **complete**. `timer(dueMs, periodMs)` phát `0` sau khoảng đầu, sau đó phát `1, 2, ...` theo chu kỳ.

```ts
import { interval, timer, take } from 'rxjs';

interval(1000).pipe(take(3)).subscribe(console.log);
// ~1 s: 0, ~2 s: 1, ~3 s: 2, rồi complete.

timer(1000).subscribe(console.log);
// ~1 s: 0, rồi complete.

timer(0, 5000).pipe(take(3)).subscribe(console.log);
// Gần như ngay lượt xử lý kế tiếp: 0;
// ~5 s sau: 1; ~10 s sau: 2; rồi complete.
```

| Biểu thức | Lần phát đầu tiên | Có tự hoàn tất? | Ứng dụng điển hình |
| --- | --- | --- | --- |
| `timer(500)` | Sau khoảng 500 ms | Có, sau một giá trị | Đợi trước khi chạy việc một lần |
| `interval(5000)` | Sau khoảng 5 giây | Không | Chu kỳ cập nhật, nếu chấp nhận đợi trước lần đầu |
| `timer(0, 5000)` | Được lên lịch gần như ngay, rồi mỗi 5 giây | Không | Polling cần một lượt tải ngay lúc bắt đầu |
| `interval(5000).pipe(take(3))` | Sau 5 giây | Có, sau ba lần phát | Lặp với số lượt giới hạn |

`timer(0, 5000)` **không phát đồng bộ trong cùng ngăn xếp lời gọi** `subscribe()` theo cấu hình mặc định; lần phát `0` vẫn được scheduler lên lịch. Mốc thời gian thực tế có thể trễ do event loop, tab chạy nền, giới hạn timer của trình duyệt và tải máy. Không dùng các khoảng này làm đồng hồ đo thời gian chính xác cho hệ thống giao dịch.

### Chỉ tạo Observable không có nghĩa timer đã chạy

```ts
import { timer } from 'rxjs';

const ticks$ = timer(0, 1000); // Chưa có subscription nên chưa bắt đầu lịch.
const subscription = ticks$.subscribe(value => console.log(value));

// Khi không còn cần:
subscription.unsubscribe();
```

`timer` và `interval` là nguồn *cold* theo nghĩa mỗi subscription thường có lịch riêng. Subscribe hai lần sẽ tạo hai lịch chạy độc lập. Khi unsubscribe, phần teardown của RxJS hủy công việc được lên lịch tương ứng; các lần phát về sau không tiếp tục đến subscriber đó.

## 3. Phân biệt bốn thao tác thường bị gọi chung là “hủy”

| Tình huống | Hành vi cần đạt | Cơ chế điển hình |
| --- | --- | --- |
| Không nhận tick về sau | Ngắt việc đăng ký với timer | `subscription.unsubscribe()` hoặc `takeUntil(...)` |
| Component bị hủy | Dừng cả luồng timer → HTTP và dọn subscription | `takeUntilDestroyed`, `AsyncPipe` hoặc `toSignal` |
| Người dùng tắt polling | Ngừng tick và hủy request hiện tại, có thể bật lại | `enabled$.pipe(switchMap(enabled => enabled ? poll$ : paused$))` |
| Không còn cần HTTP đang chạy | Ngăn kết quả cũ, yêu cầu abort request client nếu nguồn hỗ trợ | Unsubscribe Angular `HttpClient`; với `fetch` cần nối `AbortSignal` |

Ví dụ dùng `setTimeout` thủ công để thấy vì sao teardown quan trọng:

```ts
import { Observable } from 'rxjs';

function delayedMessage$(ms: number): Observable<string> {
  return new Observable(subscriber => {
    const id = setTimeout(() => {
      subscriber.next('Đã hết thời gian');
      subscriber.complete();
    }, ms);

    // RxJS gọi teardown khi complete, error hoặc unsubscribe.
    return () => clearTimeout(id);
  });
}

const sub = delayedMessage$(1000).subscribe(console.log);
sub.unsubscribe(); // Hủy bộ hẹn giờ trước khi callback chạy.
```

Nếu thay nguồn bằng `from(somePromise)`, unsubscribe chỉ bảo đảm dừng thông báo đến subscription đã đóng; Promise gốc có thể vẫn tiếp tục vì Promise thông thường không có API cancel. Với `HttpClient.get(...)` của Angular, unsubscribe một HTTP request đang chạy sẽ yêu cầu hủy request phía client. **Hủy ở client không bảo đảm máy chủ chưa thực hiện tác vụ**, đặc biệt với request ghi dữ liệu.

## 4. Ba cách gắn vòng đời Angular với subscription

Không cần tự lưu một mảng Subscription cho mọi component nếu có thể dùng cơ chế Angular phù hợp.

### 4.1. `takeUntilDestroyed` với subscribe thủ công

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({
  selector: 'app-clock',
  standalone: true,
  template: `<p>Đồng hồ đang chạy; xem log để quan sát tick.</p>`
})
export class ClockComponent {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    interval(1000).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => console.log('tick', value));
  }
}
```

`takeUntilDestroyed` phát tín hiệu kết thúc tương ứng với `DestroyRef`. Truyền `DestroyRef` tường minh giúp dùng operator cả trong callback/hàm được gọi ngoài injection context. Khi component bị hủy, subscription được kết thúc và lịch interval được dọn.

### 4.2. `AsyncPipe` nếu template chỉ hiển thị Observable

```ts
import { AsyncPipe } from '@angular/common';
import { Component } from '@angular/core';
import { interval, map } from 'rxjs';

@Component({
  selector: 'app-clock-async',
  standalone: true,
  imports: [AsyncPipe],
  template: `<p>{{ seconds$ | async }}</p>`
})
export class ClockAsyncComponent {
  readonly seconds$ = interval(1000).pipe(
    map(index => index + 1)
  );
}
```

`AsyncPipe` quản lý subscription theo vòng đời view và khi Observable binding thay đổi. Không cần thêm `subscribe()` chỉ để đẩy một giá trị ra template.

### 4.3. `toSignal` khi template hoặc `computed` cần giá trị hiện tại

```ts
import { Component } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { interval, map } from 'rxjs';

@Component({
  selector: 'app-clock-signal',
  standalone: true,
  template: `<p>{{ seconds() }} giây</p>`
})
export class ClockSignalComponent {
  readonly seconds = toSignal(
    interval(1000).pipe(map(index => index + 1)),
    { initialValue: 0 }
  );
}
```

`toSignal` subscribe ngay khi được tạo trong injection context, đọc được giá trị Signal hiện tại và **mặc định** tự dọn khi component bị hủy. Tránh gọi `toSignal(...)` lặp lại bên trong template hoặc `computed` vì điều đó có thể tạo subscription thừa; tạo một lần ở field của component hoặc service với vòng đời xác định.

## 5. `takeUntil`: vị trí có thể quyết định có dừng được HTTP con hay không

`takeUntil(notifier$)` kết thúc subscription nguồn khi `notifier$` **phát một giá trị `next`**. Chỉ việc notifier complete mà không phát giá trị sẽ không kích hoạt dừng.

```ts
import { Subject, interval, takeUntil } from 'rxjs';

const stop$ = new Subject<void>();
const sub = interval(1000).pipe(
  takeUntil(stop$)
).subscribe(console.log);

stop$.next();      // Kết thúc chuỗi interval.
stop$.complete();  // Dọn Subject; complete một mình không thay thế next.
```

Điểm tinh tế với **higher-order Observable**:

```ts
import { interval, switchMap, takeUntil } from 'rxjs';

// DỄ SAI nếu muốn stop$ hủy luôn inner:
const wrong$ = triggers$.pipe(
  takeUntil(stop$),
  switchMap(() => interval(1000))
);

// ĐÚNG: notifier kết thúc cả kết quả sau switchMap:
const correct$ = triggers$.pipe(
  switchMap(() => interval(1000)),
  takeUntil(stop$)
);
```

Ở `wrong$`, khi `stop$` phát, nguồn `triggers$` complete đối với `switchMap`, nhưng `switchMap` còn có thể giữ Observable **inner `interval(1000)` đang chạy**. `switchMap` chỉ complete khi outer và inner hiện tại đã hoàn tất. Vì inner interval vô hạn, kết quả có thể tiếp tục phát dù outer đã dừng. Ở `correct$`, `takeUntil` nằm sau `switchMap` nên hủy cả subscription kết quả, kéo theo inner.

**Ngoại lệ cần hiểu:** trong trường hợp notifier đã phát trước khi một subscription mới được tạo, `takeUntil` với một `Subject` thông thường **không nhớ lại** tín hiệu cũ. Khi cần bảo đảm tác vụ không được khởi chạy sau trạng thái “đã dừng”, hãy biểu diễn trạng thái bật/tắt bằng luồng trạng thái có giá trị hiện tại (`BehaviorSubject`, Signal được chuyển đổi phù hợp hoặc `FormControl` + `startWith`), thay vì phụ thuộc vào một sự kiện hủy đã đi qua.

## 6. Chọn chiến lược polling để HTTP không chồng nhau

Naive polling thường dùng một timer cứ 5 giây phát rồi gọi HTTP. Nhưng nếu HTTP mất 8 giây, đến giây thứ 5 đã có tick mới trong lúc request A chưa xong.

```ts
import { timer, mergeMap } from 'rxjs';

const potentiallyOverlapping$ = timer(0, 5000).pipe(
  mergeMap(() => http.get('/api/dashboard'))
);
```

`mergeMap` cho phép request chạy song song; nếu không chủ đích, nó tạo request chồng nhau, dữ liệu đến đảo thứ tự và áp lực lên server.

| Operator ở sau `timer(0, 5000)` | Khi tick mới tới mà HTTP cũ còn chạy | Khi nên chọn |
| --- | --- | --- |
| `mergeMap` | Thêm một request chạy song song | Chỉ khi mỗi request độc lập và cần nhận đủ kết quả |
| `concatMap` | Xếp hàng tick, đợi request trước hoàn thành | Muốn giữ đủ mỗi tick; có thể tích hàng đợi nếu server chậm |
| `switchMap` | Hủy request cũ và bắt đầu request mới | Chỉ quan tâm kết quả của tick mới nhất; HTTP chậm hơn chu kỳ có thể bị hủy liên tục |
| `exhaustMap` | **Bỏ tick mới** cho đến khi request đang chạy hoàn tất | Polling định kỳ tránh chồng request, không cần xử lý từng tick |

### Ví dụ polling không chồng HTTP

```ts
import { catchError, exhaustMap, of, timer } from 'rxjs';

const polling$ = timer(0, 5000).pipe(
  exhaustMap(() =>
    http.get('/api/dashboard').pipe(
      catchError(error => {
        console.error('Lượt polling lỗi:', error);
        return of(null); // Kết thúc inner để lần tick sau còn chạy.
      })
    )
  )
);
```

Trong ví dụ:

- Tick đầu được lên lịch ở `t ≈ 0` và bắt đầu HTTP A.
- Nếu A vẫn chạy ở `t = 5 s`, tick đó bị `exhaustMap` **bỏ qua**, không xếp hàng.
- Nếu A hoàn tất ở `t = 8 s`, HTTP kế tiếp chờ tick ở khoảng `t = 10 s`.
- Nếu A lỗi và lỗi không được xử lý bên trong `exhaustMap`, cả luồng polling có thể kết thúc. `catchError` bên trong giúp một lần polling lỗi không giết timer dài hạn.

`exhaustMap` chọn **không chồng request**, nhưng nó không bảo đảm khoảng chờ luôn đủ đúng 5 giây **sau lần hoàn thành cuối**. Nếu hợp đồng nghiệp vụ là “xong request, đợi 5 giây rồi mới bắt đầu lượt sau”, có thể lặp lại một Observable HTTP hữu hạn **sau khi nó complete** bằng `repeat`.

### Polling theo khoảng nghỉ sau khi hoàn thành

```ts
import {
  catchError, defer, map, of, repeat, timer
} from 'rxjs';

type PollResult =
  | { status: 'success'; data: unknown }
  | { status: 'error' };

const once$ = defer(() =>
  http.get<unknown>('/api/dashboard').pipe(
    map((data): PollResult => ({ status: 'success', data })),
    catchError(() => of<PollResult>({ status: 'error' }))
  )
);

const afterCompletion$ = once$.pipe(
  repeat({ delay: () => timer(5000) })
);
```

`repeat` đăng ký lại `once$` khi lần trước **complete**, sau khoảng chờ của `timer(5000)`. `defer` bảo đảm mỗi subscription mới tạo một HTTP request mới. `catchError` nằm **bên trong `once$`** để một HTTP lỗi được đổi thành state `error` rồi complete, giúp chu kỳ tiếp tục. Nếu nguồn không bao giờ complete, lượt tiếp theo không bắt đầu. Khi component hủy subscription kết quả, timer đang chờ và HTTP hiện tại cũng được teardown nếu nguồn hỗ trợ.

## 7. Tạm dừng và tiếp tục polling theo trạng thái ứng dụng

`takeUntil(stop$)` là lựa chọn tốt cho **dừng một chiều**. Nếu người dùng có thể **tắt rồi bật lại**, nên biểu diễn trạng thái `enabled` như một luồng và dùng `switchMap` để tạo/hủy **toàn bộ nhánh polling**.

```ts
import {
  BehaviorSubject, distinctUntilChanged, exhaustMap,
  map, of, switchMap, timer
} from 'rxjs';

const enabled$ = new BehaviorSubject(true);

const controlled$ = enabled$.pipe(
  distinctUntilChanged(),
  switchMap(enabled => {
    if (!enabled) {
      return of({ status: 'paused' as const });
    }

    return timer(0, 5000).pipe(
      exhaustMap(() =>
        http.get('/api/dashboard').pipe(
          map(data => ({ status: 'success' as const, data }))
        )
      )
    );
  })
);

// enabled$.next(false) => unsubscribe timer và HTTP hiện tại.
// enabled$.next(true)  => tạo timer mới; tick đầu sau khi được lên lịch.
```

Đây là mẫu về mặt **cấu trúc**, cần `catchError` **bên trong HTTP** như mục 6 nếu muốn hồi phục sau lỗi. `BehaviorSubject` phát giá trị hiện tại khi subscription mới bắt đầu. Khi `enabled` đổi thành false, `switchMap` hủy nhánh timer/HTTP trước, rồi phát `paused`. Khi đổi thành true, nó tạo một subscription timer mới.

### Không nên đồng nhất “tạm dừng” với “lọc bỏ tick”

```ts
// Chỉ lọc tick trong khi disabled:
timer(0, 5000).pipe(
  filter(() => enabled)
);
```

Mẫu trên **vẫn giữ timer chạy** và cũng **không hủy request đang chạy** do tick trước tạo ra nếu các toán tử HTTP nằm ở vị trí khác. Nó có thể phù hợp khi chỉ muốn bỏ một vài sự kiện, nhưng không đáp ứng yêu cầu giải phóng tài nguyên lúc tạm dừng. Với yêu cầu dừng thật sự, cần unsubscribe nhánh có timer/HTTP.

## 8. Angular hoàn chỉnh: bật/tắt polling, lưu kết quả cuối và hồi phục sau lỗi

Ví dụ ứng dụng hiển thị danh sách khóa học, làm mới mỗi **5 giây** nếu tính năng được bật. Một request đang chạy lâu hơn 5 giây sẽ không làm phát sinh request chồng nhau. Tắt polling hủy ngay request/timer hiện tại; bật lại bắt đầu lượt mới. Nếu HTTP lỗi, UI hiển thị `error` và vẫn thử lại ở tick tiếp theo. Dữ liệu thành công cuối cùng được giữ trong state khi polling tạm dừng hoặc gặp lỗi.

Giả định ứng dụng đã cấu hình `provideHttpClient()` và API `GET /api/courses` trả một mảng khóa học.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, exhaustMap,
  map, of, scan, startWith, switchMap, timer
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type PollStatus = 'idle' | 'loading' | 'success' | 'error' | 'paused';

interface PollState {
  status: PollStatus;
  courses: Course[];
  lastUpdated: number | null;
  message: string | null;
}

type PollEvent =
  | { type: 'started' }
  | { type: 'loaded'; courses: Course[]; at: number }
  | { type: 'failed'; message: string }
  | { type: 'paused' };

const initialState: PollState = {
  status: 'idle',
  courses: [],
  lastUpdated: null,
  message: null
};

function reducePollState(state: PollState, event: PollEvent): PollState {
  switch (event.type) {
    case 'started':
      return { ...state, status: 'loading', message: null };
    case 'loaded':
      return {
        status: 'success',
        courses: event.courses,
        lastUpdated: event.at,
        message: null
      };
    case 'failed':
      return { ...state, status: 'error', message: event.message };
    case 'paused':
      return { ...state, status: 'paused', message: null };
  }
}

@Component({
  selector: 'app-course-polling',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      <input type="checkbox" [formControl]="enabled" />
      Tự động cập nhật mỗi 5 giây
    </label>

    @if (state(); as current) {
      @switch (current.status) {
        @case ('idle') { <p>Chưa tải dữ liệu.</p> }
        @case ('loading') { <p>Đang cập nhật...</p> }
        @case ('paused') { <p>Đã tạm dừng cập nhật.</p> }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
        }
        @case ('success') { <p>Đã cập nhật thành công.</p> }
      }

      @for (course of current.courses; track course.id) {
        <p>{{ course.title }}</p>
      } @empty {
        @if (current.status === 'success') {
          <p>Không có khóa học.</p>
        }
      }
    }
  `
})
export class CoursePollingComponent {
  private readonly http = inject(HttpClient);

  readonly enabled = new FormControl(true, { nonNullable: true });

  private readonly events$ = this.enabled.valueChanges.pipe(
    startWith(this.enabled.value),
    distinctUntilChanged(),
    switchMap(enabled => {
      if (!enabled) {
        return of<PollEvent>({ type: 'paused' });
      }

      return timer(0, 5000).pipe(
        exhaustMap(() =>
          this.http.get<Course[]>('/api/courses').pipe(
            map((courses): PollEvent => ({
              type: 'loaded',
              courses,
              at: Date.now()
            })),
            catchError(() => of<PollEvent>({
              type: 'failed',
              message: 'Không thể cập nhật khóa học.'
            })),
            startWith({ type: 'started' } as PollEvent)
          )
        )
      );
    })
  );

  readonly state$ = this.events$.pipe(
    scan(reducePollState, initialState),
    startWith(initialState)
  );

  readonly state = toSignal(this.state$, {
    initialValue: initialState
  });
}
```

### Vì sao thứ tự operator quan trọng?

1. `enabled.valueChanges` phát khi trạng thái bật/tắt đổi; `startWith` bảo đảm có giá trị hiện tại ngay lúc đăng ký. `distinctUntilChanged` tránh tạo lại timer nếu giá trị boolean không thực sự đổi.
2. **`switchMap` bên ngoài** sở hữu toàn bộ nhánh polling. Khi chuyển từ true sang false, nó unsubscribe `timer(0, 5000)` và HTTP con nếu còn chạy; nhánh false phát sự kiện `paused`.
3. Khi true, timer lên lịch tick đầu gần như ngay rồi lặp sau mỗi 5 giây. **`exhaustMap` bên trong** bỏ tick nếu HTTP vẫn chưa hoàn tất; không tạo nhiều request chồng nhau.
4. `startWith({ type: 'started' })` ở **trong nhánh HTTP** phát sự kiện loading cho từng request bắt đầu, không phát cho các tick bị `exhaustMap` bỏ qua.
5. `catchError` nằm **bên trong HTTP**. Lỗi được chuyển thành sự kiện `failed` rồi inner complete, timer ngoài vẫn chạy để tick kế tiếp có thể thử lại.
6. `scan` gom các sự kiện thành một `PollState`; khi `paused` hoặc `failed`, mảng khóa học và `lastUpdated` trước đó vẫn được giữ. Đây là chính sách UX, có thể thay đổi nếu dữ liệu cần xóa khi offline.
7. `toSignal` subscribe vào toàn bộ chuỗi trong ngữ cảnh component và mặc định dọn khi component bị hủy. Không cần subscribe thủ công thêm một lần cho `state$`.

**Lưu ý:** lần tick tại `t ≈ 0` là bất đồng bộ, nên `initialState` có thể được hiển thị thoáng qua trước `loading`. Nếu cần trạng thái mở màn khác, có thể đặt `initialState.status` theo nhu cầu, nhưng trạng thái đó phải nhất quán với chế độ bật/tắt ban đầu.

### Tình huống thời gian

```text
t = 0 s    enabled=true  -> timer phát tick đầu -> started -> HTTP A
t = 5 s    HTTP A còn chạy, exhaustMap bỏ tick
t = 7 s    HTTP A thành công -> loaded + lưu dữ liệu
t = 10 s   tick mới -> started -> HTTP B
t = 11 s   người dùng tắt -> switchMap hủy HTTP B, timer; paused
t = 20 s   vẫn disabled -> không có tick hoặc HTTP mới
t = 21 s   bật lại -> timer mới, gần như ngay -> started -> HTTP C
t = 22 s   HTTP C lỗi -> failed; timer vẫn hoạt động
t = 26 s   tick tiếp theo theo lịch mới -> started -> HTTP D
```

Mốc thời gian trên là minh họa, chịu ảnh hưởng việc lên lịch của môi trường. Điểm cần bảo đảm là **không phát HTTP khi disabled**, **không chồng request khi enabled** và **lỗi một lượt không kết thúc polling**.

## 9. Dừng theo trạng thái hiển thị của tab hoặc kết nối

Với trang dashboard, polling khi tab ẩn có thể không cần thiết. Trong ứng dụng chạy trên trình duyệt, `document.visibilityState` hoặc `document.hidden` phản ánh việc tab đang được hiển thị. Một số luồng trạng thái khác có thể là trạng thái đăng nhập, mạng online, route đang hoạt động hoặc lựa chọn của người dùng.

### 9.1. Tạo luồng visibility có giá trị ban đầu

```ts
import {
  distinctUntilChanged, fromEvent, map, merge, of
} from 'rxjs';

// Đoạn mẫu dành cho browser; doc là Document hợp lệ.
function visibleInBrowser$(doc: Document) {
  return merge(
    of(!doc.hidden),
    fromEvent(doc, 'visibilitychange').pipe(
      map(() => !doc.hidden)
    )
  ).pipe(distinctUntilChanged());
}
```

`fromEvent` chỉ phát **khi có sự kiện sau khi subscribe**, nên `of(!doc.hidden)` thêm trạng thái hiện tại ban đầu. `distinctUntilChanged` tránh kích hoạt lại nếu trạng thái được báo vẫn như cũ. Khi unsubscribe, `fromEvent` gỡ event listener.

Nếu Angular được server render (SSR), không truy cập trực tiếp `window`/`document` trong luồng khởi tạo dùng chung cho server. Có thể `inject(DOCUMENT)` kết hợp kiểm tra nền tảng với `isPlatformBrowser` và chỉ thiết lập listener khi chạy trong browser. Mã trên cố ý nhận `doc` làm đối số, để vị trí gọi chịu trách nhiệm về nền tảng.

### 9.2. Kết hợp nhiều điều kiện để quyết định có poll

```ts
import {
  combineLatest, distinctUntilChanged, map,
  of, switchMap
} from 'rxjs';

// Giả định:
// enabled$: Observable<boolean>   (có giá trị ban đầu)
// visible$: Observable<boolean>   (có giá trị ban đầu)
// online$: Observable<boolean>    (có giá trị ban đầu)
// poll$ là Observable tạo timer và HTTP theo một subscription.
const allowed$ = combineLatest([
  enabled$, visible$, online$
]).pipe(
  map(([enabled, visible, online]) =>
    enabled && visible && online
  ),
  distinctUntilChanged()
);

const controlled$ = allowed$.pipe(
  switchMap(allowed =>
    allowed ? poll$ : of({ status: 'paused' as const })
  )
);
```

**Chỉ khi tất cả nguồn điều kiện đã phát ít nhất một giá trị**, `combineLatest` mới phát kết quả đầu. Do đó các luồng từ sự kiện DOM/network thường cần `startWith` hoặc `BehaviorSubject` để có snapshot ban đầu. Tránh hiểu nhầm `navigator.onLine` là bảo đảm API truy cập được: nó chỉ là một tín hiệu môi trường, không thay thế xử lý lỗi HTTP.

Khi tab ẩn, `allowed` chuyển sang false và `switchMap` hủy toàn bộ nhánh polling; khi tab hiện lại, trạng thái true tạo một nhánh mới. Đối với ứng dụng có nhiều component cùng cần polling, nên đặt việc chia sẻ dữ liệu tại một service/store có vòng đời rõ ràng, thay vì để từng component tạo request trùng.

## 10. NgRx Effects: start, stop và tránh resubscribe nhầm

Nếu polling thuộc trạng thái dùng chung toàn ứng dụng, có thể điều phối bằng action `pollingStarted` và `pollingStopped`. Một Effect khởi chạy luồng timer → HTTP khi nhận Start; Stop phải khiến subscription timer và HTTP của lượt Start hiện tại bị hủy.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import {
  catchError, exhaustMap, map, of,
  switchMap, takeUntil, timer
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

export const pollingStarted = createAction('[Courses] Polling Started');
export const pollingStopped = createAction('[Courses] Polling Stopped');
export const coursesLoaded = createAction(
  '[Courses API] Loaded', props<{ courses: Course[] }>()
);
export const coursesLoadFailed = createAction(
  '[Courses API] Load Failed', props<{ message: string }>()
);

@Injectable()
export class CoursesPollingEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly polling$ = createEffect(() => this.actions$.pipe(
    ofType(pollingStarted),
    switchMap(() =>
      timer(0, 5000).pipe(
        exhaustMap(() =>
          this.http.get<Course[]>('/api/courses').pipe(
            map(courses => coursesLoaded({ courses })),
            catchError(() => of(coursesLoadFailed({
              message: 'Không tải được khóa học.'
            })))
          )
        ),
        // Stop hủy cả timer và HTTP bên trong exhaustMap.
        takeUntil(this.actions$.pipe(ofType(pollingStopped)))
      )
    )
  ));
}
```

Vì `takeUntil` nằm **sau `exhaustMap` trong nhánh polling**, Stop được truyền tới kết quả timer + HTTP và hủy subscription toàn nhánh. Nếu đặt nó trước `exhaustMap`, Stop có thể chỉ làm timer complete, còn HTTP hiện tại chạy đến khi complete, nên không đạt yêu cầu hủy ngay.

Nếu Start được dispatch nhiều lần, `switchMap` bên ngoài hủy nhánh cũ rồi bắt đầu lại. Với yêu cầu “Start trùng không reset chu kỳ”, cần một state machine hoặc `exhaustMap` điều phối Start/Stop phù hợp thay vì chấp nhận Start lặp; đây là quyết định nghiệp vụ. Không dispatch Start từ chính mỗi tick; một action Start là lệnh điều khiển cho cả chu kỳ.

**NgRx reducer** cập nhật trạng thái khi nhận `coursesLoaded` hay `coursesLoadFailed`; bản thân reducer phải thuần và đồng bộ, không tạo timer/HTTP. Khi rời feature/route, dispatch Stop nếu polling thuộc vòng đời feature; với service có lifecycle khác, dùng cơ chế dọn tương ứng.

## 11. Lỗi HTTP, retry và cơ chế dừng

Một lần HTTP lỗi là **kết quả của một lượt polling**, không nên mặc định giết luồng timer dài hạn. `catchError` thường đặt trong HTTP dưới `exhaustMap`, như mục 8 và 10.

Nếu muốn thử lại lỗi tạm thời:

```ts
import {
  catchError, exhaustMap, of, retry, timer
} from 'rxjs';

const pollingWithRetry$ = timer(0, 5000).pipe(
  exhaustMap(() =>
    http.get('/api/dashboard').pipe(
      retry({ count: 1, delay: 1000 }),
      catchError(() => of({ error: true }))
    )
  )
);
```

`retry({ count: 1, delay: 1000 })` cho tối đa **hai lần** thực hiện HTTP cho một tick (lần đầu và một retry). Trong lúc HTTP đang chạy hoặc đang chờ retry, `exhaustMap` coi inner chưa hoàn tất và bỏ tick mới; khi disabled hoặc component bị hủy, unsubscribe từ ngoài sẽ dọn cả retry timer và HTTP nếu nguồn hỗ trợ.

Đừng retry vô hạn trên lỗi xác thực, lỗi sai schema hoặc request ghi có tác dụng phụ. Nên có quy tắc phân loại lỗi, giới hạn retry, backoff và quan sát lỗi phù hợp. `retry` **trên toàn pipeline timer** có thể khởi động lại cả lịch, làm thay đổi cadence và phạm vi khôi phục, khác với retry **một HTTP trong một tick**.

### `finalize` chỉ mô tả teardown, không đồng nghĩa lỗi

```ts
import { finalize } from 'rxjs';

const request$ = http.get('/api/dashboard').pipe(
  finalize(() => console.log('Lượt request kết thúc hoặc bị hủy'))
);
```

`finalize` chạy khi complete, error **hoặc unsubscribe**. Khi người dùng tắt polling, HTTP bị unsubscribe và finalize cũng chạy, nhưng không có nghĩa server đã trả lỗi. Để tránh flicker ở giao diện, quản lý state bằng sự kiện `started/loaded/failed/paused` có gắn ngữ cảnh, không chỉ dùng một cờ boolean chung bị nhiều callback cạnh tranh ghi.

## 12. Scheduler và kiểm thử thời gian

`timer` và `interval` mặc định dùng `asyncScheduler`, vốn lên lịch qua cơ chế bất đồng bộ của môi trường. Scheduler ảnh hưởng **khi nào một công việc được thực hiện**, còn operator như `switchMap`, `exhaustMap`, `takeUntil` quyết định **công việc nào còn hợp lệ và khi nào subscription bị hủy**.

| Scheduler thường gặp | Đặc điểm khái quát | Lưu ý |
| --- | --- | --- |
| `queueScheduler` | Xếp hàng công việc trong tiến trình đồng bộ theo cách tuần tự | Không biến mọi I/O thành đồng bộ; cẩn thận với chuỗi lặp liên tục |
| `asapScheduler` | Lên lịch tác vụ sớm, trước nhiều tác vụ bất đồng bộ thông thường | Không phải thời gian thực chính xác |
| `asyncScheduler` | Tác vụ bất đồng bộ theo lịch thời gian | Mặc định của timer/interval |
| `animationFrameScheduler` | Gắn công việc với khung hình render của trình duyệt | Không thích hợp để duy trì polling mạng ổn định khi tab ẩn |
| `TestScheduler` | Thời gian ảo trong kiểm thử RxJS | Cho phép kiểm tra timeline và subscription, không phải scheduler production |

Trong unit test, **không cần chờ thời gian thật** để chứng minh polling bị dừng. Có thể dùng `TestScheduler.run` với marble test hoặc Angular `fakeAsync` và `tick` cho timer + `HttpTestingController`. Những test này kiểm tra hợp đồng của pipeline theo thời gian giả lập.

## 13. Kiểm thử RxJS bằng `TestScheduler`

### 13.1. Một timer vô hạn bị dừng theo notifier

```ts
import { timer, takeUntil } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('dừng phát tick ngay khi stop$ phát', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const stop$ = hot('-------s', { s: true });

    const ticks$ = timer(0, 2, scheduler).pipe(
      takeUntil(stop$)
    );

    expectObservable(ticks$).toBe('a-b-c-d|', {
      a: 0,
      b: 1,
      c: 2,
      d: 3
    });
  });
});
```

Trong `TestScheduler.run`, một dấu `-` là một đơn vị frame ảo (mặc định 1 ms theo run mode). Timer phát tại frame 0, 2, 4, 6; notifier phát tại frame 7 nên chuỗi **complete ở frame 7**. Nếu notifier chỉ complete mà không phát `s`, `takeUntil` sẽ không dừng timer; khi đó test cần đặt thời điểm unsubscribe tường minh.

### 13.2. Kiểm thử dừng cả HTTP giả lập

```ts
import { Subject, switchMap, takeUntil } from 'rxjs';

it('stop hủy inner của switchMap trước khi nó phát', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const starts$ = hot('-a--------', { a: 'start' });
    const stop$ = hot('----s-----', { s: true });
    const inner$ = cold('------x|', { x: 'loaded' });

    const result$ = starts$.pipe(
      switchMap(() => inner$),
      takeUntil(stop$)
    );

    expectObservable(result$).toBe('----|');
    expectSubscriptions(inner$.subscriptions).toBe('-^--!');
  });
});
```

Start đến ở frame 1, inner dự kiến phát sau 6 frame (frame 7). Stop đến ở frame 4, nên inner bị unsubscribe tại frame 4 và không có `loaded`. Kiểm tra `inner$.subscriptions` xác nhận **teardown** chứ không chỉ việc không nhận dữ liệu.

### 13.3. Test hành vi không chồng request với `exhaustMap`

```ts
import { exhaustMap } from 'rxjs';

it('bỏ tick mới khi inner chưa complete', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const ticks$ = hot('abc-----d---|', {
      a: 0, b: 1, c: 2, d: 3
    });
    const request$ = cold('---x|', { x: 'OK' });
    const result$ = ticks$.pipe(exhaustMap(() => request$));

    // Tick a ở frame 0 chạy request: x ở frame 3, complete frame 4.
    // Tick b (1), c (2) bị bỏ vì request A đang chạy;
    // tick d ở frame 8 chạy request: x ở frame 11.
    expectObservable(result$).toBe('---x-------x|', { x: 'OK' });
  });
});
```

**Chú ý ranh giới frame:** nếu inner complete đúng cùng frame một tick mới xuất hiện, kết quả có thể phụ thuộc thứ tự xử lý thông báo được scheduler xếp trong frame đó. Test trên đặt `b` và `c` lần lượt ở frame 1 và 2, rõ ràng trước lúc inner A complete ở frame 4, để chứng minh chắc chắn chúng bị bỏ qua.

## 14. Kiểm thử Angular: tắt/bật và lỗi không dừng polling

Với `CoursePollingComponent` ở mục 8, dùng `fakeAsync/tick` để điều khiển timer và `HttpTestingController` để mô phỏng HTTP. Kiểm tra request đang chạy bị hủy khi tắt và request mới xuất hiện khi bật lại.

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { CoursePollingComponent } from './course-polling.component';

it('không chồng HTTP; tắt thì hủy, bật lại thì chạy', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CoursePollingComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const fixture = TestBed.createComponent(CoursePollingComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  tick(0);
  const first = http.expectOne('/api/courses');
  expect(component.state().status).toBe('loading');

  tick(10_000);
  // Hai tick mới đã đến nhưng bị exhaustMap bỏ vì first còn chạy.
  http.expectNone('/api/courses');

  component.enabled.setValue(false);
  expect(first.cancelled).toBeTrue();
  expect(component.state().status).toBe('paused');

  tick(10_000);
  http.expectNone('/api/courses'); // Không có tick mới khi disabled.

  component.enabled.setValue(true);
  tick(0);
  const second = http.expectOne('/api/courses');
  second.flush([{ id: 'c1', title: 'RxJS căn bản' }]);

  expect(component.state().status).toBe('success');
  expect(component.state().courses[0].id).toBe('c1');

  tick(5000);
  const third = http.expectOne('/api/courses');
  third.flush({ message: 'Unavailable' }, {
    status: 503, statusText: 'Service Unavailable'
  });
  expect(component.state().status).toBe('error');
  expect(component.state().courses[0].id).toBe('c1');

  tick(5000);
  const fourth = http.expectOne('/api/courses');
  fourth.flush([{ id: 'c2', title: 'Angular Signals' }]);
  expect(component.state().status).toBe('success');

  fixture.destroy(); // toSignal dọn subscription và timer.
  http.verify({ ignoreCancelled: true });
}));
```

Những ca bổ sung khi đưa vào sản phẩm: component bị hủy lúc HTTP đang pending thì `cancelled` phải thành true; bật/tắt liên tục không tạo subscription song song; trạng thái visibility hidden và offline làm tắt polling; lỗi nhiều lần liên tiếp không làm chuỗi timer chết; dữ liệu cũ được giữ hoặc xóa đúng quy tắc UX.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hậu quả | Cách xử lý |
| --- | --- | --- |
| “`interval(5000)` phát ngay lúc subscribe” | Đợt tải đầu bị chậm 5 giây | Dùng `timer(0, 5000)` nếu muốn có lượt đầu gần như ngay |
| Chỉ `filter` tick khi disabled | Timer vẫn chạy, HTTP cũ có thể vẫn pending | Dùng luồng trạng thái + `switchMap` hủy cả nhánh polling |
| Dùng `takeUntil` trước `switchMap`/`exhaustMap` | Outer complete nhưng inner đang chạy vẫn có thể tồn tại | Đặt `takeUntil` sau operator làm phẳng nếu cần hủy toàn bộ kết quả |
| Nghĩ notifier chỉ `complete` là đủ dừng `takeUntil` | Timer tiếp tục chạy | Notifier phải phát `next` |
| Dùng `switchMap` với timer nhanh hơn HTTP | Request có thể bị hủy liên tục, không có kết quả | Dùng `exhaustMap` nếu muốn bỏ tick khi HTTP đang chạy |
| Dùng `concatMap` khi HTTP rất chậm | Tick có thể xếp hàng ngày càng nhiều | Cân nhắc `exhaustMap` hoặc lịch dựa trên thời điểm hoàn tất |
| Để lỗi HTTP thoát ra ngoài `exhaustMap` | Luồng polling kết thúc sau lỗi đầu | `catchError` bên trong request |
| `catchError(() => EMPTY)` nhưng UI chỉ chờ response để đổi state | UI có thể treo `loading` | Phát một state `error`/`failed` rõ ràng |
| Dùng `finalize` như callback “HTTP lỗi” | Hủy bình thường cũng bị ghi thành lỗi | Phân biệt complete, error và unsubscribe |
| Subscribe hai lần vào cùng timer cold | Hai lịch và có thể hai nhóm HTTP | Chỉ tạo một người tiêu thụ hoặc dùng chia sẻ có quản lý vòng đời |
| Chuyển HTTP qua `firstValueFrom` rồi `from(promise)` | Có thể mất đường hủy subscription đến HTTP gốc | Giữ trực tiếp `HttpClient` Observable khi cần hủy |
| Tin rằng tắt tab hoặc abort client ngăn mọi tác vụ server | Server có thể đã xử lý, browser timer có thể bị throttle | Đảm bảo idempotency/logic server khi có mutation, không chỉ dựa client |
| Không làm test trạng thái tắt/bật | Rò rỉ timer hoặc request chạy ngầm | Test tick, subscription, abort và restart |

## 16. Bài tập thực hành

### Bài 1 — Dự đoán các tick

So sánh thời điểm phát `interval(2000).pipe(take(3))` với `timer(0, 2000).pipe(take(3))`. Trong hai biểu thức, khi nào lần phát đầu tiên xảy ra và khi nào chúng complete?

### Bài 2 — Polling chậm hơn chu kỳ

Timer phát ở `t = 0, 5, 10, 15` giây; request A bắt đầu tại 0 và kết thúc tại 8. Nếu dùng `mergeMap`, `concatMap`, `switchMap` và `exhaustMap`, mỗi toán tử xử lý tick ở giây thứ 5 như thế nào? Muốn tránh chồng request mà không hủy request A, bạn chọn toán tử nào?

### Bài 3 — Tìm lỗi về vị trí dừng

```ts
const result$ = timer(0, 5000).pipe(
  takeUntil(stop$),
  switchMap(() => http.get('/api/dashboard'))
);
```

Nếu Stop đến khi HTTP đang chạy, HTTP có chắc bị abort không? Viết lại để Stop hủy cả timer và request hiện tại.

### Bài 4 — Pause và resume

Có `enabled$: Observable<boolean>` phát `true`, sau đó `false`, rồi `true`. Thiết kế pipeline mà: lần true đầu khởi động polling; false hủy timer và HTTP; true sau tạo lịch mới và tải ngay. Tại sao `filter(enabled => enabled)` chưa đáp ứng yêu cầu?

### Bài 5 — Chuyển đổi trạng thái UI

Cho component Angular từ mục 8: request đầu thành công với hai khóa học, request sau lỗi 503, người dùng tắt polling. Hãy nêu chuỗi `status` và giải thích liệu danh sách thành công cuối có còn giữ không. Nếu sản phẩm yêu cầu xóa danh sách khi tắt, phải sửa phần nào?

### Bài 6 — Viết test dừng bằng thời gian ảo

Nguồn `timer(0, 2, scheduler)` sẽ phát ở frame 0, 2, 4, 6, ...; `stop$` phát ở frame 7. Viết marble kết quả, kiểm tra nguồn complete ở frame nào. Sau đó thay `stop$` thành nguồn chỉ complete không phát giá trị; giải thích kết quả.

### Gợi ý và đáp án tự đối chiếu

1. `interval(2000)` phát `0,1,2` sau khoảng 2, 4, 6 giây rồi complete; `timer(0,2000)` phát `0` ở lượt lên lịch đầu gần như ngay, `1` sau 2 giây, `2` sau 4 giây rồi complete.
2. `mergeMap` chạy thêm request B; `concatMap` xếp tick thứ hai chờ A hoàn tất; `switchMap` hủy A để chạy B; `exhaustMap` bỏ tick thứ hai vì A còn chạy. Chọn `exhaustMap` cho yêu cầu không chồng và không hủy A.
3. `takeUntil` trước `switchMap` có thể khiến inner HTTP tiếp tục; sửa thành `timer(0,5000).pipe(switchMap(() => http.get(...)), takeUntil(stop$))`.
4. Dùng `enabled$.pipe(distinctUntilChanged(), switchMap(enabled => enabled ? poll$ : of(pausedState)))`. `filter` chỉ bỏ sự kiện, không unsubscribe timer/HTTP hiện tại.
5. Ví dụ có thể lần lượt phát `idle → loading → success → loading → error → paused`. Reducer dùng `...state` ở nhánh error/paused, nên vẫn giữ danh sách cũ. Nếu muốn xóa, sửa `reducePollState` trong case `paused` hoặc `failed` theo yêu cầu cụ thể.
6. Kết quả `a-b-c-d|` với các giá trị `0,1,2,3`, complete ở frame 7. Nếu notifier chỉ complete mà không phát `next`, `takeUntil` không dừng timer vô hạn; test cần có giới hạn unsubscribe để kết thúc.

## 17. Ghi nhớ

**`timer` và `interval` quyết định lúc phát tick; higher-order operator quyết định HTTP nào được chạy; teardown quyết định việc gì được dọn khi không còn cần.** Với polling Angular, mẫu phổ biến là **trạng thái bật/tắt → `switchMap` tạo hoặc hủy cả nhánh → `timer(0, period)` → `exhaustMap` tránh chồng HTTP → `catchError` trong từng HTTP → cập nhật state**. Component dùng `toSignal`, `AsyncPipe` hoặc `takeUntilDestroyed` để ràng buộc subscription với vòng đời.

Khi đánh giá một pipeline, hãy kiểm tra ba tình huống đặc biệt: **HTTP chậm hơn chu kỳ**, **người dùng tắt/ẩn màn hình khi HTTP còn chạy**, và **HTTP lỗi nhưng kỳ polling tiếp theo vẫn phải hoạt động**. Test cần xác minh cả giá trị state, thời điểm phát và việc request thực sự bị unsubscribe.

## Tài liệu tham khảo

- [RxJS — timer](https://rxjs.dev/api/index/function/timer): lịch phát một lần hoặc định kỳ.
- [RxJS — interval](https://rxjs.dev/api/index/function/interval): phát các số thứ tự theo chu kỳ.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): hoàn tất theo tín hiệu notifier.
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap) và [switchMap](https://rxjs.dev/api/operators/switchMap): kiểm soát inner Observable.
- [RxJS — Schedulers](https://rxjs.dev/guide/scheduler): cơ chế lên lịch thực thi.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): `TestScheduler` và thời gian ảo.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed` và `toSignal`.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): Observable HTTP và hủy request khi unsubscribe.
- [NgRx — Effects](https://ngrx.io/guide/effects): điều khiển luồng action và xử lý tác vụ ngoài reducer.
- [MDN — Document visibility](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event): sự kiện ẩn/hiện tab.
