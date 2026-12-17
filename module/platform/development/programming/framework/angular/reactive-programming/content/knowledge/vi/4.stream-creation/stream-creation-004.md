# Timer, interval và nguồn theo thời gian

Trong **ANGULAR_REACTIVE_PROGRAMMING**, thời gian thường là một nguồn phát sự kiện: cập nhật đồng hồ, đếm ngược, tải lại dữ liệu định kỳ, chờ người dùng ngừng nhập hoặc hết hạn một yêu cầu. Angular dùng **RxJS** để mô tả những sự kiện bất đồng bộ này, sau đó có thể đưa kết quả vào **Signals** hoặc trạng thái **NgRx**. Hai hàm tạo luồng quan trọng nhất là `timer()` và `interval()`. Dùng đúng chúng đòi hỏi hiểu **thời điểm phát đầu tiên**, **chu kỳ phát tiếp theo**, **thời điểm bắt đầu thực thi** và **cách dừng công việc**.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Tạo luồng phát một lần bằng `timer(dueTime)`, phát định kỳ bằng `interval(period)` và phát định kỳ sau một khoảng chờ bằng `timer(dueTime, period)`.
2. Dự đoán timeline phát giá trị, kể cả khi có nhiều subscriber, subscriber vào muộn hoặc hủy subscription.
3. Phân biệt **thời gian tương đối** (mili giây) với **thời điểm tuyệt đối** (`Date`), cũng như phân biệt số lần tick với thời gian thực đã trôi qua.
4. Kết hợp nguồn thời gian với `take`, `takeUntil`, `switchMap`, `exhaustMap`, `shareReplay` và vòng đời của Angular.
5. Kiểm thử timeline bằng `TestScheduler` thay vì phụ thuộc việc chờ thời gian thực.

## 2. `timer()` và `interval()` phát gì, vào lúc nào?

Các operator dưới đây nằm trong package `rxjs`. Đơn vị của tham số thời gian dạng số là **mili giây (ms)**, với `1_000 ms = 1 giây`. Mỗi nguồn phát một dãy số tăng từ **0**.

| Biểu thức | Lần phát đầu tiên | Lần phát tiếp theo | Có tự hoàn thành không? |
| --- | --- | --- | --- |
| `timer(2_000)` | Sau khoảng 2 giây: `0` | Không có | Có, ngay sau khi phát `0`. |
| `interval(1_000)` | Sau khoảng 1 giây: `0` | Mỗi khoảng 1 giây: `1`, `2`, ... | Không, nếu không có điều kiện dừng. |
| `timer(0, 1_000)` | Sớm nhất theo bộ lập lịch bất đồng bộ: `0` | Mỗi khoảng 1 giây: `1`, `2`, ... | Không, nếu không có điều kiện dừng. |
| `timer(3_000, 1_000)` | Sau khoảng 3 giây: `0` | Mỗi khoảng 1 giây sau đó: `1`, `2`, ... | Không, nếu không có điều kiện dừng. |
| `timer(new Date(...))` | Khi đến thời điểm `Date` chỉ định | Không có nếu không truyền chu kỳ | Có, ngay sau lần phát. |

Các mốc trên tính **từ lúc subscription bắt đầu** đối với tham số khoảng chờ dạng số. Thời điểm thực tế có thể trễ vì bộ lập lịch, tab trình duyệt bị giới hạn hoạt động, hoặc luồng JavaScript đang bận. `timer(0)` và lần phát đầu của `timer(0, period)` được lập lịch với độ trễ gần bằng 0 nhưng **không phát đồng bộ** trong cùng lời gọi `subscribe()` theo scheduler mặc định.

### 2.1. `timer(dueTime)`: chỉ phát một lần

```ts
import { timer } from 'rxjs';

console.log('Trước subscribe');

const subscription = timer(2_000).subscribe({
  next: value => console.log('Tick:', value),
  complete: () => console.log('Hoàn thành')
});

console.log('Sau subscribe');

// Khoảng 2 giây sau:
// Tick: 0
// Hoàn thành
```

`timer(2_000)` không phải hàm ngủ chặn JavaScript: các dòng phía sau `subscribe()` vẫn chạy ngay. Nếu gọi `subscription.unsubscribe()` trước khi đủ 2 giây thì không nhận giá trị và callback `complete` cũng không được gọi do việc hủy này.

### 2.2. `interval(period)`: phát lặp lại

```ts
import { interval, take } from 'rxjs';

interval(1_000).pipe(take(3)).subscribe({
  next: value => console.log('Tick:', value),
  complete: () => console.log('Đã phát đủ 3 lần')
});

// Khoảng t = 1 giây: Tick: 0
// Khoảng t = 2 giây: Tick: 1
// Khoảng t = 3 giây: Tick: 2
// Sau Tick: 2: Đã phát đủ 3 lần
```

`interval(1_000)` không phát số `0` ngay khi đăng ký. Dùng `take(3)` để giới hạn số lần phát và tự hủy kết nối upstream khi đủ ba giá trị.

### 2.3. `timer(dueTime, period)`: chờ trước, rồi lặp

```ts
import { take, timer } from 'rxjs';

timer(3_000, 1_000).pipe(take(4)).subscribe(console.log);

// Khoảng t = 3 giây: 0
// Khoảng t = 4 giây: 1
// Khoảng t = 5 giây: 2
// Khoảng t = 6 giây: 3
```

Có thể hình dung timeline, trong đó `S` là lúc bắt đầu subscription:

```text
Thời gian        S        +1s       +2s       +3s       +4s       +5s
interval(1000)   |         0         1         2         3         4 ...
timer(3000)      |                             0|
timer(0, 1000)   0         1         2         3         4         5 ...
timer(3000,1000)|                             0         1         2 ...
```

Trong sơ đồ, ký hiệu `0` tại `S` của `timer(0, 1000)` có nghĩa là **được lập lịch sớm nhất sau subscription**, không cam kết phát ngay theo cách đồng bộ. Dấu `|` sau `timer(3000)` biểu thị hoàn thành.

## 3. Khoảng thời gian tương đối và mốc `Date` tuyệt đối

`timer(5_000)` chờ **5 giây tính từ khi đăng ký**. Ngược lại, `timer(targetDate)` hướng đến **một mốc thời gian lịch**; nếu người nghe đăng ký trễ, nguồn không đợi lại một khoảng tương đối tính từ lúc tạo `Date`.

```ts
import { timer } from 'rxjs';

// Hẹn kích hoạt ở phút tròn tiếp theo theo đồng hồ hệ thống.
const nextMinute = new Date(Math.ceil(Date.now() / 60_000) * 60_000);

timer(nextMinute).subscribe(() => {
  console.log('Đã đến mốc', nextMinute.toISOString());
});
```

Nếu thời điểm đích đã qua khi đăng ký, `timer(date)` sẽ lên lịch phát sớm nhất có thể. `Date` biểu diễn thời điểm tuyệt đối; chuỗi ngày/tháng được phân tích theo quy tắc múi giờ và định dạng của JavaScript. Với lịch nghiệp vụ theo ngày hoặc giờ địa phương, phải xác định rõ **múi giờ, thay đổi giờ mùa hè và quy tắc tái lập lịch**. Không dùng `interval(86_400_000)` thay cho lịch “mỗi ngày đúng 08:00” nếu yêu cầu phải bám giờ địa phương: khoảng 24 giờ và ngày lịch có thể khác nhau.

## 4. Khi nào công việc thực sự bắt đầu?

`timer()` và `interval()` mặc định tạo **cold Observable**: tạo biến Observable chưa bắt đầu chạy bộ đếm; mỗi subscription có lịch phát **riêng**. Số lần gọi `subscribe()` cũng ảnh hưởng số tài nguyên lập lịch và công việc xử lý phía sau nguồn.

```ts
import { interval, take, tap } from 'rxjs';

const ticks$ = interval(1_000).pipe(
  take(3),
  tap(value => console.log('Producer phát', value))
);

// Lúc tạo ticks$: không có producer nào đang chạy.
ticks$.subscribe(value => console.log('A:', value));

setTimeout(() => {
  ticks$.subscribe(value => console.log('B:', value));
}, 500);
```

Giả sử các tác vụ được lập lịch gần đúng theo thời gian mong đợi:

| Thời gian từ lúc A đăng ký | Subscriber A | Subscriber B |
| --- | --- | --- |
| `0 ms` | Bắt đầu đợi 1 giây. | Chưa đăng ký. |
| `500 ms` | Vẫn đang đợi. | Đăng ký và bắt đầu đợi 1 giây của **B**. |
| `1_000 ms` | Nhận `0`. | Chưa nhận gì. |
| `1_500 ms` | — | Nhận `0`. |
| `2_000 ms` | Nhận `1`. | — |
| `2_500 ms` | — | Nhận `1`. |
| `3_000 ms` | Nhận `2`, hoàn thành. | — |
| `3_500 ms` | — | Nhận `2`, hoàn thành. |

Chính vì mỗi subscription có bộ đếm riêng, `tap()` trước mọi cơ chế chia sẻ cũng chạy riêng theo từng lần phát của từng subscription. Muốn mọi màn hình quan sát **cùng một đồng hồ**, phải chia sẻ đúng **một instance** của pipeline.

### 4.1. Chia sẻ nguồn định kỳ

```ts
import { interval, share } from 'rxjs';

const sharedTicks$ = interval(1_000).pipe(share());

const a = sharedTicks$.subscribe(value => console.log('A:', value));

// Một lúc sau:
const b = sharedTicks$.subscribe(value => console.log('B:', value));

// A và B nhận những tick tương lai từ cùng một producer.
// B không nhận lại các tick xảy ra trước lúc B đăng ký.

a.unsubscribe();
b.unsubscribe(); // Không còn người nghe: share() mặc định ngắt upstream.
```

`share()` dùng một kết nối nguồn cho các subscriber đồng thời và không lưu giá trị để phát lại cho người vào muộn. Nếu người mới cần nhận **giá trị gần nhất**, có thể cân nhắc:

```ts
import { interval, shareReplay } from 'rxjs';

const latestTick$ = interval(1_000).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

`bufferSize: 1` lưu một tick gần nhất; `refCount: true` giúp ngắt nguồn khi không còn subscriber trong khi nguồn đang chạy. Khi mọi subscriber đã rời và một subscriber mới xuất hiện sau đó, nguồn có thể được khởi chạy lại từ `0`. Nếu muốn một đồng hồ có thời gian thực xuyên suốt việc ẩn/hiện màn hình, hãy mô hình hóa **thời điểm bắt đầu** hoặc timestamp chung, thay vì mặc nhiên coi tick `0, 1, 2, ...` là thời gian thực bất biến.

**Lưu ý:** Mỗi lần gọi `interval(...).pipe(shareReplay(...))` tạo một Observable mới với nguồn/cache riêng. Cần dùng chung `sharedTicks$` hoặc `latestTick$` đã lưu ở scope thích hợp để việc chia sẻ thực sự xảy ra.

## 5. Kiểm soát vòng đời: hoàn thành, hủy và dừng theo điều kiện

Luồng phát định kỳ có thể kéo dài mãi. Nó cần một **chủ sở hữu subscription** và quy tắc dừng rõ ràng; trong Angular, chủ sở hữu thường là một component, service hoặc effect.

| Cơ chế | Ý nghĩa | Khi nên dùng |
| --- | --- | --- |
| `take(n)` | Hoàn thành sau `n` giá trị. | Đếm hữu hạn, lấy số tick cố định. |
| `takeUntil(notifier$)` | Hoàn thành khi notifier phát giá trị; giải phóng upstream. | Dừng theo một sự kiện khác hoặc một hạn thời gian. |
| `takeUntilDestroyed(destroyRef)` | Dừng theo vòng đời Angular. | Đăng ký thủ công trong component/directive/service có `DestroyRef` phù hợp. |
| `AsyncPipe` | View tự đăng ký và hủy khi view bị hủy hoặc đầu vào thay đổi. | Hiển thị Observable trực tiếp trong template. |
| `toSignal(...)` | Kết nối Observable vào Signal; mặc định quản lý teardown theo ngữ cảnh injection. | Trạng thái đồng bộ được template đọc bằng `signal()`. |
| `unsubscribe()` | Hủy subscription trực tiếp. | Khi quản lý vòng đời theo ý định đặc biệt. |

Ví dụ dừng sau 3,5 giây:

```ts
import { interval, takeUntil, timer } from 'rxjs';

interval(1_000).pipe(
  takeUntil(timer(3_500))
).subscribe({
  next: n => console.log(n),
  complete: () => console.log('Đã dừng')
});

// Gần t=1s, 2s, 3s: 0, 1, 2
// Gần t=3.5s: Đã dừng
```

`takeUntil(timer(3_500))` thiết lập thêm một lịch hẹn kể từ khi subscription của luồng kết quả bắt đầu. Khi notifier phát, subscription vào `interval` bị hủy. Nếu tự gọi `unsubscribe()` thay vì để `takeUntil()` hoàn thành, callback `complete` trên subscriber **không** được gọi; cả hai cách đều chạy teardown của nguồn.

### 5.1. Một đồng hồ trong Angular với Signal

```ts
import { Component } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { map, timer } from 'rxjs';

@Component({
  selector: 'app-elapsed-clock',
  standalone: true,
  template: `<p>Đã đếm: {{ seconds() }} giây</p>`
})
export class ElapsedClockComponent {
  readonly seconds = toSignal(
    timer(0, 1_000).pipe(map(n => n)),
    { initialValue: 0 }
  );
}
```

Khi Angular tạo component, `toSignal()` **đăng ký vào `timer()` ngay**, không phải lúc template gọi `seconds()`. Dòng `timer(0, 1_000)` lập lịch tick đầu sớm nhất có thể và sau đó phát các số `1`, `2`, ... theo chu kỳ. `initialValue: 0` cung cấp giá trị cho Signal trước tick đầu. Theo vòng đời mặc định của `toSignal`, subscription được dọn khi ngữ cảnh tạo Signal bị hủy.

Ví dụ trên **đếm số tick**; nếu cần thời gian đã trôi qua chính xác hơn, hãy lưu `startedAt = Date.now()` và trong mỗi tick tính `Math.floor((Date.now() - startedAt) / 1_000)`. Scheduler có thể chậm hoặc bị throttle, nên `n` không phải đồng hồ thời gian thực chính xác tuyệt đối.

Nếu cần subscribe thủ công trong `ngOnInit`, hãy truyền `DestroyRef` khi `takeUntilDestroyed()` được gọi ngoài injection context:

```ts
import { Component, DestroyRef, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({
  selector: 'app-pulse-log',
  standalone: true,
  template: `<p>Đang theo dõi nhịp cập nhật</p>`
})
export class PulseLogComponent implements OnInit {
  private readonly destroyRef = inject(DestroyRef);

  ngOnInit(): void {
    interval(1_000)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(tick => console.log('Pulse', tick));
  }
}
```

## 6. Nguồn thời gian điều phối tác vụ HTTP

Trường hợp thực tế: màn hình giám sát cần làm mới dữ liệu ngay khi được mở, sau đó **mỗi 30 giây** thử gọi API một lần. `timer(0, 30_000)` tạo nhịp kiểm tra; `HttpClient.get()` tạo request cold cho từng nhịp.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { EMPTY, catchError, exhaustMap, shareReplay, timer } from 'rxjs';

interface DashboardStats {
  activeUsers: number;
  pendingJobs: number;
}

@Injectable({ providedIn: 'root' })
export class DashboardStatsService {
  private readonly http = inject(HttpClient);

  readonly stats$ = timer(0, 30_000).pipe(
    exhaustMap(() =>
      this.http.get<DashboardStats>('/api/dashboard/stats').pipe(
        // Lỗi một lần tải không kết thúc toàn bộ lịch polling.
        catchError(() => EMPTY)
      )
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Giải thích lựa chọn:

1. `timer(0, 30_000)` phát lần đầu sớm nhất theo scheduler sau khi có subscriber; các tick sau cách nhau khoảng 30 giây.
2. `exhaustMap` **bỏ qua tick mới khi request trước chưa hoàn tất**, tránh request chồng nhau. Nếu API chậm hơn chu kỳ, một số tick bị bỏ qua; không có hàng đợi tích tụ.
3. `catchError` **nằm bên trong** `exhaustMap` để lỗi một request không chấm dứt `stats$`. Ví dụ đơn giản này bỏ qua lần lỗi và giữ giá trị thành công gần nhất; hệ thống thực tế nên biểu diễn riêng trạng thái lỗi, loading và retry theo nhu cầu.
4. `shareReplay({ bufferSize: 1, refCount: true })` giúp nhiều nơi đang quan sát dùng chung một bộ phát nhịp và một request đang chạy, đồng thời cho người đến muộn nhận kết quả thành công đã cache.
5. Khi không còn subscriber, nguồn định kỳ và request đang hoạt động có thể được hủy thông qua teardown. Việc hủy HTTP phía client không đảm bảo server chưa bắt đầu xử lý.

Các operator flattening thay đổi chính sách cho **tick đến khi request cũ còn chạy**:

| Operator | Khi tick mới xuất hiện trong lúc request cũ chưa xong | Phù hợp với |
| --- | --- | --- |
| `switchMap` | Hủy subscription vào request cũ và chỉ theo dõi request mới. | Chỉ kết quả mới nhất có ý nghĩa; có thể bỏ kết quả cũ. |
| `exhaustMap` | Bỏ qua tick mới cho đến khi request cũ hoàn tất. | Không muốn chồng request và không cần thực hiện mọi tick. |
| `concatMap` | Xếp công việc mới vào hàng đợi, chạy tuần tự. | Mọi tác vụ đều phải được xử lý theo thứ tự; cần tránh backlog. |
| `mergeMap` | Cho phép nhiều request đồng thời (có thể giới hạn concurrency). | Tác vụ độc lập, kết quả có thể đến không theo thứ tự. |

Với tìm kiếm theo thay đổi từ khóa, `switchMap` thường đúng vì yêu cầu cũ đã lỗi thời. Với polling, `exhaustMap` thường phù hợp khi không muốn request chồng nhau. `interval` hoặc `timer` chỉ phát tick; **operator phía sau** mới quyết định chính sách bất đồng bộ.

### 6.1. Dừng và tiếp tục polling theo trạng thái Signal

Khi điều kiện bật/tắt là Signal (ví dụ công tắc làm mới tự động), có thể chuyển nó thành Observable và dùng `switchMap` để **tạo/hủy nguồn thời gian theo trạng thái**:

```ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import { EMPTY, catchError, exhaustMap, of, switchMap, timer } from 'rxjs';

@Injectable()
export class AutoRefreshState {
  private readonly http = inject(HttpClient);
  readonly enabled = signal(false);

  private readonly stream$ = toObservable(this.enabled).pipe(
    switchMap(isEnabled => isEnabled
      ? timer(0, 10_000).pipe(
          exhaustMap(() => this.http.get<number>('/api/active-count').pipe(
            catchError(() => EMPTY)
          ))
        )
      : of(null)
    )
  );

  readonly activeCount = toSignal(this.stream$, {
    initialValue: null as number | null
  });

  readonly isPaused = computed(() => !this.enabled());
}
```

Khi `enabled` chuyển thành `true`, `switchMap` đăng ký vào một `timer(0, 10_000)` mới; khi chuyển thành `false`, nó hủy nguồn định kỳ và các tác vụ HTTP đang theo dõi trong nhánh cũ, rồi phát `null`. `toSignal` giúp Angular template đọc giá trị hiện hành mà không tự subscribe. Trong ví dụ này, `AutoRefreshState` cần được cung cấp ở scope thích hợp cho vòng đời sử dụng; không nên tạo một instance mới mỗi lần đọc dữ liệu nếu mục tiêu là dùng chung trạng thái.

`toObservable(signal)` phát giá trị theo cơ chế ổn định/scheduling của Signal và có thể gộp những thay đổi đồng bộ xảy ra rất sát nhau; không dùng nó để đếm từng lệnh `set()` như một hàng đợi sự kiện. NgRx có thể áp dụng cùng nguyên lý trong Effects: action bắt đầu/dừng quyết định vòng đời polling, còn operator flattening xác định xử lý từng tick và cập nhật Store. Một Effect đăng ký toàn cục sẽ không tự dừng chỉ vì component điều khiển đã rời màn hình; cần action dừng hoặc một tín hiệu hủy rõ ràng.

## 7. Các operator liên quan đến thời gian

`timer`/`interval` **tạo nguồn theo thời gian**. Một số operator khác **thay đổi hoặc quan sát thời gian** trên nguồn đã có:

| Công cụ | Tác dụng | Ví dụ ứng dụng |
| --- | --- | --- |
| `delay(500)` | Dời thời điểm chuyển tiếp các giá trị theo khoảng chờ. | Mô phỏng độ trễ khi trình diễn giao diện. |
| `debounceTime(300)` | Chỉ phát khi nguồn yên lặng đủ 300 ms. | Chờ người dùng ngừng gõ trước khi tìm kiếm. |
| `throttleTime(1_000)` | Hạn chế tần suất phát, mặc định phát giá trị đầu trong mỗi cửa sổ. | Giảm số lần xử lý các sự kiện cuộn dày đặc. |
| `auditTime(1_000)` | Phát giá trị cuối được ghi nhận khi cửa sổ 1 giây khép lại. | Lấy trạng thái mới nhất ở nhịp thưa hơn. |
| `sampleTime(1_000)` | Ở mỗi nhịp lấy giá trị gần nhất, nếu có giá trị để lấy mẫu. | Quan sát dữ liệu cảm biến với tốc độ cố định. |
| `timeout({ first: 5_000 })` | Báo lỗi nếu giá trị đầu không đến trong giới hạn đã cấu hình. | Chặn trạng thái chờ vô thời hạn. |
| `timestamp()` | Gắn thời điểm phát vào từng giá trị. | Ghi log lúc dữ liệu đến. |
| `timeInterval()` | Đo khoảng thời gian giữa các lần phát. | Phát hiện luồng cập nhật bất thường. |

Ví dụ với nguồn nhập liệu:

```ts
import { debounceTime, distinctUntilChanged, switchMap } from 'rxjs';

const results$ = searchControl.valueChanges.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(keyword => http.get('/api/search', { params: { q: keyword } }))
);
```

Trong ví dụ giả định `searchControl` và `http` đã được khởi tạo trong component/service Angular. `debounceTime` đợi 300 ms không có giá trị mới; `switchMap` bỏ subscription HTTP cũ khi giá trị mới đến. Không nhầm `debounceTime(300)` với `interval(300)`: một bên **lọc sự kiện theo khoảng im lặng**, một bên **tạo sự kiện mới theo chu kỳ**.

## 8. Vấn đề thường gặp khi làm việc với đồng hồ

| Triệu chứng | Cách lý giải và xử lý |
| --- | --- |
| `interval(1_000)` không log gì ngay | Tick đầu ở khoảng giây thứ nhất. Cần phát sớm thì dùng `timer(0, 1_000)`. |
| Tạo biến `ticks$` nhưng chưa thấy timer chạy | Đây là cold Observable; cần có subscriber (`AsyncPipe`, `toSignal`, `subscribe`, ...) để bắt đầu. |
| Hai widget đếm lệch nhau | Hai subscription cold bắt đầu khác thời điểm. Dùng chung một luồng được share hoặc suy thời gian từ timestamp chung. |
| Rời trang nhưng polling vẫn diễn ra | Subscription còn sống ở component/service/effect hoặc luồng chia sẻ không teardown đúng. Dùng `AsyncPipe`, `takeUntilDestroyed` hoặc ownership rõ ràng. |
| Đồng hồ chạy chậm khi tab nền | Trình duyệt throttle timer; scheduler không có cam kết real-time. Đo elapsed từ mốc thời gian thực thay vì chỉ đếm tick. |
| API liên tục gọi chồng nhau | `interval` tạo tick độc lập với thời gian hoàn tất HTTP. Chọn `exhaustMap`, `switchMap` hoặc giới hạn concurrency tùy nghiệp vụ. |
| Dừng bằng `unsubscribe()` nhưng không thấy `complete` | Hủy subscription chạy teardown, không gọi callback `complete` của observer. |
| Cần chạy đúng một lần vào giờ cố định | Dùng `timer(Date)` với quy tắc múi giờ rõ ràng; khi cần lặp theo lịch, tái lập lịch dựa trên đồng hồ lịch. |

**Độ chính xác:** Bộ lập lịch mặc định RxJS là `asyncScheduler` cho các nguồn định thời. Nó phối hợp với cơ chế timer của môi trường chạy; tick có thể đến muộn, nhất là khi tab ở nền hoặc event loop bận. `interval` không nên là nguồn sự thật duy nhất cho thời hạn thanh toán, quyền truy cập hay lịch hệ thống. Với yêu cầu đó, cần dựa trên timestamp đáng tin cậy, đồng bộ với backend khi cần, rồi dùng tick để **cập nhật hiển thị**.

## 9. Kiểm thử timeline bằng thời gian ảo

Kiểm thử dùng `setTimeout` thật thường chậm và khó ổn định. `TestScheduler` của RxJS cho phép mô phỏng thời gian, kiểm tra cả thứ tự giá trị lẫn thời điểm hoàn thành.

```ts
import { interval, take, timer } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('nguồn theo thời gian', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('timer phát một lần sau 300 ms rồi hoàn thành', () => {
    scheduler.run(({ expectObservable }) => {
      expectObservable(timer(300)).toBe('300ms (a|)', { a: 0 });
    });
  });

  it('interval phát 0, 1, 2 rồi hoàn thành nhờ take(3)', () => {
    scheduler.run(({ expectObservable }) => {
      expectObservable(interval(100).pipe(take(3))).toBe(
        '100ms a 99ms b 99ms (c|)',
        { a: 0, b: 1, c: 2 }
      );
    });
  });
});
```

Trong cú pháp marble của `TestScheduler.run`, `100ms` di chuyển thời gian ảo 100 ms, `a` là một lần phát và `(c|)` nghĩa là phát `c` rồi hoàn thành **cùng một thời điểm**. Việc ghi `99ms` giữa hai ký hiệu là do ký tự phát (`a` hoặc `b`) tự chiếm một frame trong chuỗi marble ở chế độ `run`. Kiểm thử không cần đợi 300 ms thực.

Có thể xác minh teardown bằng `finalize` và marble đánh dấu unsubscribe (`!`):

```ts
import { finalize, interval } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('dừng công việc sau khi unsubscribe', () => {
  let teardowns = 0;
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ expectObservable }) => {
    const source$ = interval(100).pipe(
      finalize(() => teardowns++)
    );

    expectObservable(source$, '250ms !').toBe(
      '100ms a 99ms b',
      { a: 0, b: 1 }
    );
  });

  expect(teardowns).toBe(1);
});
```

`!` ở 250 ms hủy subscription trước tick thứ ba (300 ms); `finalize()` chạy một lần. Khi kiểm thử HTTP polling trong Angular, kết hợp cách kiểm soát thời gian với `HttpTestingController` để khẳng định số request và chính sách hủy; nên kiểm thử các tình huống request chậm, response lỗi, hai subscriber đồng thời và component bị hủy.

## 10. Bài tập thực hành và tự đối chiếu

### Bài 1 — Vẽ timeline

Cho `timer(2_000, 500).pipe(take(4))` và giả sử môi trường lập lịch lý tưởng. Hãy liệt kê thời điểm tương đối của từng giá trị và thời điểm hoàn thành. Nếu thay bằng `interval(500).pipe(take(4))`, những mốc nào thay đổi?

### Bài 2 — Subscriber đến muộn

Một component A subscribe vào `interval(1_000)` ở `t = 0`, component B subscribe cùng biến Observable ở `t = 1_500 ms`. Hãy cho biết B nhận `0` vào lúc nào nếu chưa có `share()`. Nếu thêm `share()` vào một instance chung trước khi A và B subscribe, B sẽ nhận gì đầu tiên? Giả sử tick đầu của A xảy ra ở `t = 1_000 ms` và tick tiếp theo ở `t = 2_000 ms`.

### Bài 3 — Chọn chính sách polling

Ứng dụng theo dõi đơn hàng kiểm tra trạng thái mỗi 5 giây. Request A mất 8 giây. Nêu kết quả khác nhau khi dùng `switchMap`, `exhaustMap`, `concatMap`. Với yêu cầu không bỏ dở request đã gửi và không tích lũy hàng đợi, bạn chọn operator nào? Nếu cần hiển thị dữ liệu gần nhất cho hai component, cần chia sẻ stream ở đâu?

### Bài 4 — Bắt lỗi vòng đời

Component gọi `interval(1_000).subscribe()` trong `ngOnInit` nhưng không dọn khi rời trang. Nêu rủi ro và hai cách sửa theo Angular. Nếu người viết sửa bằng `take(3)`, điều đó có phù hợp với một đồng hồ cần chạy liên tục trong suốt thời gian màn hình tồn tại không?

<details>
<summary>Đáp án gợi ý để tự kiểm tra</summary>

1. `timer(2_000, 500).pipe(take(4))` phát `0` ở khoảng 2.000 ms, `1` ở 2.500 ms, `2` ở 3.000 ms và `3` ở 3.500 ms rồi hoàn thành. `interval(500).pipe(take(4))` phát ở 500, 1.000, 1.500 và 2.000 ms.
2. Nếu nguồn vẫn cold, B có bộ đếm riêng: `0` của B khoảng `t = 2_500 ms`. Nếu dùng chung một instance có `share()` và A đã kích hoạt nguồn ở `t = 0`, B bỏ lỡ tick ở 1.000 ms và nhận `1` đầu tiên ở khoảng 2.000 ms.
3. `switchMap` hủy subscription A ở tick giây thứ 5 để khởi chạy request mới; `exhaustMap` bỏ qua tick đó và tiếp tục A đến khi xong; `concatMap` đưa request của tick thứ 5 vào hàng đợi. Với chính sách được hỏi, chọn `exhaustMap`. Tạo một Observable polling dùng chung ở service/scope tương ứng và dùng `shareReplay({ bufferSize: 1, refCount: true })` nếu subscriber đến muộn cần kết quả cuối.
4. Subscription còn hoạt động có thể tiếp tục phát và giữ tài nguyên/cập nhật khi component đã bị hủy. Dùng `AsyncPipe` trong template hoặc `takeUntilDestroyed(destroyRef)` cho subscription thủ công; `toSignal` cũng hữu ích khi trạng thái được đọc dưới dạng Signal. `take(3)` kết thúc cố định sau ba tick nên không đáp ứng đồng hồ chạy suốt vòng đời màn hình.

</details>

## 11. Tóm lược quy tắc thiết kế

Trước khi tạo nguồn theo thời gian, xác định rõ **điểm bắt đầu**, **nhịp phát**, **điều kiện kết thúc**, **người sở hữu subscription** và **cách xử lý khi công việc bất đồng bộ chưa xong**. `timer(dueTime)` hẹn một lần, `interval(period)` phát lặp sau khoảng đầu tiên, còn `timer(dueTime, period)` cho phép tách riêng độ trễ ban đầu khỏi chu kỳ. Khi cần dùng chung, chia sẻ **một instance**; khi hiển thị trong Angular, gắn vòng đời của luồng với component, Signal hoặc Store/Effect; khi kiểm thử, dùng thời gian ảo để xác nhận từng tick và teardown. Nhờ đó, dòng sự kiện theo thời gian kết hợp được với dữ liệu đồng bộ và bất đồng bộ mà vẫn dự đoán, kiểm soát và kiểm thử được.
