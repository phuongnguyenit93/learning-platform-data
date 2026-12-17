# Phân biệt hủy một consumer với hủy nguồn được chia sẻ

Trong **ANGULAR_REACTIVE_PROGRAMMING**, một luồng dữ liệu có thể được nhiều thành phần Angular quan sát cùng lúc: hai component cùng hiển thị người dùng hiện tại, một trang thống kê vừa có biểu đồ vừa có thẻ KPI, hoặc Signals và NgRx cùng dùng kết quả của một tác vụ bất đồng bộ. Khi một component biến mất, câu hỏi quan trọng là: **chỉ dừng việc nhận dữ liệu của component đó, hay phải dừng luôn producer đang phục vụ những component khác?**

Bài thuộc chương **Vòng đời đăng ký** và tập trung vào sự khác nhau giữa **hủy một consumer** và **hủy nguồn đã được chia sẻ**. Hiểu đúng ranh giới này giúp tránh hủy nhầm HTTP, để sót polling/WebSocket sau khi rời màn hình, cập nhật trạng thái lỗi thời, đồng thời thiết kế và kiểm thử vòng đời RxJS, Signals và NgRx chính xác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **consumer subscription**, **subscription upstream** và **teardown của producer** trong Observable cold và luồng shared/multicast.
2. Dự đoán hành vi khi consumer A hủy đăng ký nhưng B vẫn nghe; giải thích vai trò của `share()` và `shareReplay({ bufferSize: 1, refCount: true })`.
3. So sánh việc nguồn tiếp tục chạy khi `refCount: false` với hành vi ngắt nguồn khi người nghe cuối rời đi và `refCount: true`.
4. Gắn subscription đúng vòng đời trong Angular bằng `AsyncPipe`, `takeUntilDestroyed`, `DestroyRef` và `toSignal`.
5. Phân biệt hủy một request do `switchMap` với hủy một request **đang được nhiều consumer cùng dùng**.
6. Kiểm thử số lần subscription upstream, teardown và tình huống HTTP bị hủy hoặc tiếp tục bằng Jasmine/RxJS/`HttpTestingController`.

## 2. Từ vựng: consumer, producer và kết nối upstream

Một Observable mô tả cách nhận dữ liệu; một lần gọi `subscribe()` tạo ra **một subscription** mà consumer có thể hủy. Tuy nhiên, số consumer subscription **không nhất thiết bằng** số lần kết nối vào producer.

| Thuật ngữ | Ý nghĩa | Ví dụ Angular |
| --- | --- | --- |
| **Producer** | Nơi sinh dữ liệu hoặc công việc. | Request HTTP, WebSocket, bộ đếm, nguồn sự kiện. |
| **Consumer** | Nơi cần nhận và sử dụng thông báo. | Component dùng `AsyncPipe`, một `toSignal`, callback `subscribe`. |
| **Consumer subscription** | Quyền nhận giá trị của **một consumer** từ pipeline. | Một `AsyncPipe` đang quan sát `users$`. |
| **Upstream subscription** | Kết nối từ pipeline dùng chung về phía nguồn gốc. | Một request `HttpClient.get()` phục vụ hai subscriber. |
| **Teardown** | Dọn tài nguyên khi một subscription kết thúc hoặc bị hủy. | Tháo event listener, dừng timer, hủy request còn chờ. |
| **Reference count** | Số consumer đang đăng ký vào một luồng shared. | `share()` ngắt upstream khi con số về 0 theo mặc định. |

Sơ đồ hai consumer của **một Observable đã chia sẻ**:

```text
Component A ── subscription A ──┐
                               ├── Shared Observable ── upstream ── Producer
Component B ── subscription B ──┘

A unsubscribe: ngắt cạnh A; B vẫn nhận next từ producer.
B unsubscribe: không còn consumer; tùy chính sách share/refCount
               mà upstream được hủy hoặc tiếp tục hoạt động.
```

**`unsubscribe()` luôn tác động lên subscription được gọi.** Việc đó có khiến producer ngừng hay không phụ thuộc **cấu trúc các subscription** và **cách pipeline quản lý upstream**. Không suy luận rằng chỉ cần một consumer hủy thì mọi consumer khác phải ngừng nhận dữ liệu.

### 2.1. Hủy khác hoàn thành và lỗi

- **`unsubscribe()`**: consumer chủ động ngừng theo dõi; teardown liên quan được thực thi. Observer đó **không nhận callback `complete` chỉ vì unsubscribe**.
- **`complete`**: producer thông báo kết thúc bình thường; observer còn đăng ký nhận `complete`, rồi subscription được đóng.
- **`error`**: producer thông báo thất bại; observer còn đăng ký nhận `error`, rồi subscription được đóng.
- **`finalize()`**: callback cleanup có thể chạy khi hoàn thành, lỗi hoặc bị hủy; nó không tự phân biệt nguyên nhân.

Trong trường hợp shared source, một consumer có thể đã hủy trước khi nguồn phát `complete`/`error`; chỉ những consumer còn nghe mới nhận được thông báo tương ứng.

## 3. Nguồn cold: hai subscriber thường có hai lần thực thi độc lập

Trước khi bàn về chia sẻ, xem một nguồn cold:

```ts
import { defer, finalize, interval, take, tap } from 'rxjs';

let started = 0;
let stopped = 0;

const cold$ = defer(() => {
  const id = ++started;
  console.log('Producer mới:', id);
  return interval(1_000).pipe(
    take(5),
    tap(value => console.log('Nguồn', id, 'phát', value)),
    finalize(() => {
      stopped++;
      console.log('Dọn producer:', id);
    })
  );
});

const a = cold$.subscribe(value => console.log('A:', value));
const b = cold$.subscribe(value => console.log('B:', value));

// Ngay sau hai subscribe: started === 2.
// A và B có các lịch interval riêng.
a.unsubscribe(); // Chỉ dọn producer của A.
// B vẫn có subscription riêng, không bị hủy.
b.unsubscribe(); // Dọn producer của B.
// stopped === 2.
```

`defer` tạo thực thi mới cho **mỗi subscription**. Hai subscriber có hai `interval` riêng; do đó hủy A không ảnh hưởng B. Hai lần gọi HTTP cold trực tiếp từ `HttpClient.get()` cũng thường tạo **hai request độc lập**:

```ts
const users$ = http.get<readonly UserDto[]>('/api/users');

const a = users$.subscribe(handleA); // HTTP request A.
const b = users$.subscribe(handleB); // HTTP request B.

a.unsubscribe(); // Hủy request A nếu còn chờ.
// Request B vẫn đang tồn tại độc lập.
```

Đoạn thứ hai giả định `http`, `UserDto`, `handleA` và `handleB` được khai báo trong component/service. Cùng **một biến `users$`** chưa đủ để biến HTTP cold thành một request chung. Muốn giảm request trùng, phải dùng cơ chế chia sẻ thích hợp.

## 4. `share()`: nhiều consumer cùng sử dụng một producer

`share()` chuyển một nguồn Observable thành một luồng **multicast** trong thời gian có các consumer. Với cấu hình mặc định của RxJS, subscriber đầu tạo kết nối upstream; các subscriber sau dùng cùng kết nối; khi người nghe cuối hủy, kết nối upstream bị hủy nếu nguồn chưa hoàn thành.

```ts
import { Observable, share } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('MỞ producer');
  let counter = 0;
  const handle = setInterval(() => {
    subscriber.next(counter++);
  }, 1_000);

  return () => {
    clearInterval(handle);
    console.log('ĐÓNG producer');
  };
});

// Chỉ có một shared$ instance.
const shared$ = source$.pipe(share());

const a = shared$.subscribe(value => console.log('A', value));
const b = shared$.subscribe(value => console.log('B', value));

// MỞ producer   (chỉ một lần)
// A và B nhận các tick tiếp theo từ cùng bộ đếm.

a.unsubscribe();
// Không log ĐÓNG producer; B vẫn nhận tick.

b.unsubscribe();
// ĐÓNG producer (không còn người nghe).
```

Trong ví dụ, `setInterval` là một producer đang chạy. `share()` khiến cả A và B dùng chung một timer, thay vì tạo hai timer. Khi A hủy, **chỉ subscription A bị đóng**. Timer chỉ bị dừng khi **B là consumer cuối** và cũng hủy.

### 4.1. Timeline reference count

```text
Thời điểm            t0          t1          t2          t3          t4
Hành động            A đăng ký    B đăng ký    A hủy       B hủy       C đăng ký
Consumer đang nghe   {A}         {A,B}       {B}         {}          {C}
refCount             1           2           1           0           1
Nguồn upstream       MỞ ==========================> ĐÓNG    MỞ mới =====>

A dừng ở t2; B vẫn được phục vụ cho đến t3.
C ở t4 tạo kết nối mới nếu share() đã reset khi refCount về 0.
```

Đây là hành vi mặc định khi `share()` dùng **reference counting và reset khi số subscriber về 0**. Subscriber C không nhận lại tick cũ: `share()` mặc định không có replay. Nếu nguồn vừa hoàn thành hoặc lỗi, `share()` có các quy tắc reset riêng; đừng giả định mọi kiểu nguồn được giữ cache như nhau.

### 4.2. `share()` không biến một nơi tạo stream thành singleton

```ts
function makeSharedCounter() {
  return interval(1_000).pipe(share());
}

const a$ = makeSharedCounter();
const b$ = makeSharedCounter();

// a$ và b$ là HAI Observable instance, mỗi cái có một kết nối riêng.
```

Nếu mỗi component tự gọi `makeSharedCounter()`, chúng vẫn tạo hai pipeline. Để thực sự dùng chung, lưu **một instance** ở service hoặc nơi có vòng đời phù hợp. Quy tắc này đặc biệt quan trọng với HTTP, polling và luồng kết nối server.

## 5. `shareReplay` và sự khác biệt giữa `refCount: true` với `false`

`shareReplay` vừa chia sẻ subscription upstream vừa có thể **phát lại các giá trị đã lưu** cho consumer đến muộn. Cấu hình thường gặp:

```ts
import { shareReplay } from 'rxjs';

const sharedLatest$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

- `bufferSize: 1`: giữ tối đa **một thông báo giá trị** gần nhất cho việc replay; nó không giới hạn số consumer.
- `refCount: true`: khi **mọi consumer rời đi trong lúc upstream còn chạy**, subscription upstream bị hủy. Với nguồn chưa hoàn thành, lần đăng ký sau có thể khởi tạo producer mới.
- `refCount: false`: số consumer trở về 0 **không tự ngắt upstream**. Điều này có thể chủ động dùng để request HTTP tiếp tục hoàn thành và lưu cache dù view biến mất, nhưng nguy hiểm với `interval`, WebSocket hoặc polling vô hạn.

### 5.1. Bảng dự đoán hành vi

| Tình huống | `share()` mặc định | `shareReplay({ bufferSize: 1, refCount: true })` | `shareReplay({ bufferSize: 1, refCount: false })` |
| --- | --- | --- | --- |
| A và B đồng thời subscribe | Chung một upstream. | Chung một upstream. | Chung một upstream. |
| A hủy, B còn nghe | Upstream tiếp tục. | Upstream tiếp tục. | Upstream tiếp tục. |
| A và B đều hủy trước khi upstream hoàn tất | Hủy upstream. | Hủy upstream và reset kết nối/cache của nguồn đang chạy. | Upstream tiếp tục nếu bản thân nguồn chưa kết thúc. |
| C đến muộn khi upstream còn chạy | Chỉ nhận giá trị mới. | Có thể nhận giá trị gần nhất đã cache rồi nhận tiếp. | Có thể nhận giá trị gần nhất đã cache rồi nhận tiếp. |
| HTTP đã hoàn thành, sau đó C subscribe cùng instance | Thường tạo subscription/request mới do mặc định reset khi complete. | Có thể nhận response đã cache mà không gửi lại HTTP. | Có thể nhận response đã cache mà không gửi lại HTTP. |
| Nguồn vô hạn, không còn người nghe | Ngừng subscription upstream. | Ngừng subscription upstream. | Vẫn có thể giữ subscription/timer; phải có chính sách dừng khác. |

**Lưu ý về HTTP đã hoàn thành:** `shareReplay({ bufferSize: 1, refCount: true })` thường **giữ giá trị đã cache sau khi nguồn hoàn thành** trong vòng đời của cùng Observable instance. `refCount: true` chủ yếu tác động lên trạng thái **chưa hoàn thành** khi số consumer về 0. Vì vậy không thể xem `refCount: true` là cơ chế tự xóa cache HTTP mỗi khi không còn component nào quan sát. Muốn làm mới response, cần thiết kế invalidation, TTL, khóa cache hoặc một stream refresh riêng.

### 5.2. Khi nào `refCount: false` là chủ đích hợp lý?

Ví dụ người dùng mở một trang, bắt đầu một HTTP GET ngắn rồi chuyển sang tab khác. Nếu nghiệp vụ muốn GET vẫn hoàn thành để cache có sẵn cho lần trở lại, một shared instance với `refCount: false` có thể phù hợp. Nhưng đổi sang nguồn polling vô hạn mà quên sửa cấu hình khiến subscription upstream tiếp tục chạy khi không còn người xem.

Không có cấu hình tối ưu cho mọi trường hợp. Cần trả lời ba câu: **upstream có tự kết thúc không, dữ liệu có cần replay không, và ai chịu trách nhiệm dừng nó?**

## 6. Angular `AsyncPipe`: một view rời đi không phải toàn bộ ứng dụng rời đi

Giả sử hai widget cùng lấy thông tin người dùng hiện tại. Một service ở scope dùng chung có Observable HTTP đã được chia sẻ:

```ts
// current-user.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

export interface UserDto {
  id: number;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class CurrentUserService {
  private readonly http = inject(HttpClient);

  readonly user$ = this.http.get<UserDto>('/api/current-user').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Hai component độc lập dùng cùng service instance:

```ts
// user-name.component.ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { CurrentUserService } from './current-user.service';

@Component({
  selector: 'app-user-name',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (user$ | async; as user) {
      <span>{{ user.name }}</span>
    }
  `
})
export class UserNameComponent {
  readonly user$ = inject(CurrentUserService).user$;
}
```

```ts
// user-id.component.ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { CurrentUserService } from './current-user.service';

@Component({
  selector: 'app-user-id',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (user$ | async; as user) {
      <span>ID: {{ user.id }}</span>
    }
  `
})
export class UserIdComponent {
  readonly user$ = inject(CurrentUserService).user$;
}
```

`AsyncPipe` tự subscribe khi view cần giá trị và hủy subscription khi view bị hủy hoặc biểu thức Observable đổi reference. Nếu `UserNameComponent` bị hủy khi `UserIdComponent` còn hiển thị, chỉ **consumer subscription của UserName** bị hủy. HTTP chung vẫn có consumer UserId nên không bị ngắt. Nếu cả hai rời đi **trước khi HTTP hoàn thành**, `refCount: true` ngắt subscription upstream, khiến request còn chờ thường bị hủy ở phía client. Nếu HTTP đã thành công và hoàn thành, response được replay từ cache của `user$` cho view xuất hiện sau trong vòng đời của service.

**Giới hạn của hủy HTTP:** Unsubscribe một `HttpClient` request còn chờ thường abort request ở phía trình duyệt; server vẫn có thể đã nhận hoặc xử lý yêu cầu. Hủy client không tương đương rollback nghiệp vụ.

### 6.1. Nhiều `AsyncPipe` trong cùng template cũng là nhiều consumer

```html
<p>Người dùng: {{ (user$ | async)?.name }}</p>
<p>Mã: {{ (user$ | async)?.id }}</p>
```

Hai biểu thức `async` có thể tạo hai consumer subscription riêng, dù được viết trong cùng component. Nếu `user$` cold chưa chia sẻ, điều đó có thể dẫn đến hai request. Cách thực hành đơn giản là dùng một `@if (user$ | async; as user)` rồi sử dụng lại biến `user`; nếu có nhiều widget độc lập cần dữ liệu, lưu và chia sẻ stream trong service đúng scope.

## 7. `takeUntilDestroyed`: chỉ hủy subscription thuộc component

Nếu component bắt buộc phải gọi `subscribe()` thủ công (ví dụ cập nhật một trạng thái nội bộ), đặt `takeUntilDestroyed` ở **đầu ra dành riêng cho component**:

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TickerService } from './ticker.service';

// Component sở hữu subscription của chính nó; TickerService giữ stream chung.
@Component({
  selector: 'app-ticker',
  standalone: true,
  template: `<p>Tick: {{ lastTick() }}</p>`
})
export class TickerComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly ticker$ = inject(TickerService).ticks$;
  readonly lastTick = signal<number | null>(null);

  constructor() {
    this.ticker$.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => this.lastTick.set(value));
  }
}
```

Ở đây `TickerService` là một service đã cung cấp `ticks$` kiểu `Observable<number>` dùng chung; ví dụ triển khai ở dưới. Với `DestroyRef` được truyền rõ ràng, có thể dùng `takeUntilDestroyed` cả khi subscription được thiết lập ngoài injection context trực tiếp (chẳng hạn trong `ngOnInit`). Khi component bị hủy, subscription downstream riêng của component kết thúc. `takeUntilDestroyed` **không có quyền tự ý phá subscription của các consumer khác**.

Ví dụ service:

```ts
// ticker.service.ts
import { Injectable } from '@angular/core';
import { interval, share } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class TickerService {
  readonly ticks$ = interval(1_000).pipe(share());
}
```

Nếu một component A rời đi nhưng B còn subscribe vào `TickerService.ticks$`, upstream vẫn hoạt động. Sau khi B cuối cùng hủy, `share()` sẽ dừng timer. Nếu không có subscriber, timer không cần chạy.

### 7.1. Tránh gắn vòng đời của một component vào nguồn dùng chung

**Không nên** tạo một stream đặt trong service chung nhưng buộc nó tự hoàn thành khi *một component cụ thể* bị hủy:

```ts
// Ví dụ phản diện: component A gắn DestroyRef của chính mình
// vào phần upstream trước khi chia sẻ cho B.
const sharedBoundToA$ = source$.pipe(
  takeUntilDestroyed(destroyRefOfComponentA),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Đoạn minh họa giả định `source$` và `destroyRefOfComponentA` đã có. Khi A bị hủy, `takeUntilDestroyed` ở **phía trước** cơ chế chia sẻ hoàn thành nguồn upstream cho mọi consumer, kể cả B. Tùy operator/cấu hình, B có thể bị hoàn thành hoặc giữ cache nhưng không nhận dữ liệu mới. Nếu mục tiêu là nguồn được chia sẻ cho nhiều component, hãy đặt `takeUntilDestroyed(destroyRefA)` ở **nhánh riêng của A**, sau khi A truy cập Observable dùng chung:

```ts
// service.shared$ sống theo vòng đời do service quản lý.
const subscriptionA = service.shared$.pipe(
  takeUntilDestroyed(destroyRefA)
).subscribe(handleA);

const subscriptionB = service.shared$.pipe(
  takeUntilDestroyed(destroyRefB)
).subscribe(handleB);
```

Ở ví dụ trên `service`, `destroyRefA`/`destroyRefB` và handler được cung cấp ở scope tương ứng. Mỗi consumer có vòng đời độc lập. **Vị trí đặt operator quản lý vòng đời** quyết định phạm vi bị hủy; khi có `switchMap`/`mergeMap` tạo inner, nên đặt teardown ở điểm kết quả cuối mà component thực sự sở hữu nếu mục tiêu là dừng cả outer lẫn inner.

## 8. `toSignal` cũng tạo một consumer

`toSignal(observable$, options)` tạo Signal đọc đồng bộ từ Observable và **subscribe ngay khi được gọi trong injection context**. Nó là một consumer thực sự giống `AsyncPipe` hoặc `subscribe()`. Với cấu hình mặc định, Angular dọn subscription theo vòng đời của injection context tạo Signal.

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { CurrentUserService, UserDto } from './current-user.service';

@Component({
  selector: 'app-user-signal',
  standalone: true,
  template: `<p>{{ user()?.name ?? 'Đang tải...' }}</p>`
})
export class UserSignalComponent {
  private readonly api = inject(CurrentUserService);
  readonly user = toSignal(this.api.user$, {
    initialValue: null as UserDto | null
  });
}
```

Khi instance `UserSignalComponent` được tạo, `toSignal` subscribe vào `api.user$`. Nếu A dùng `AsyncPipe` và B dùng `toSignal` trên **cùng instance** `user$` chia sẻ, A bị hủy không làm B mất dữ liệu. Khi B bị hủy, subscription của `toSignal` cũng bị dọn.

### 8.1. Consumer sống lâu có thể giữ nguồn chạy mãi

Nếu một service `providedIn: 'root'` tạo `toSignal(polling$)` và service tồn tại suốt vòng đời ứng dụng, Signal đó có thể giữ **một subscription lâu dài**. Lúc mọi component dùng `polling$` đã rời đi, số consumer vẫn chưa về 0, vì Signal trong root service còn sống. `refCount: true` không thể ngắt nguồn khi **vẫn có một consumer**.

Điều này không nhất thiết là lỗi: trạng thái toàn ứng dụng có thể cần cập nhật liên tục. Nhưng nếu chỉ cần polling khi màn hình đang mở, nên đặt consumer trong vòng đời component hoặc quản lý cờ bật/tắt rõ ràng. **Scope của nguồn, scope của nơi giữ subscription và scope của view** phải phù hợp mục tiêu.

## 9. Polling: thấy rõ khác biệt giữa một người rời và tất cả cùng rời

Một bảng điều khiển có biểu đồ và chỉ số tổng quan đều cần response mới nhất từ API. Ta muốn chỉ có **một vòng polling** khi có ít nhất một widget đang mở, và ngừng gọi API khi không còn widget nào quan sát.

```ts
// live-stats.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  EMPTY, catchError, exhaustMap, shareReplay, timer
} from 'rxjs';

interface DashboardStats {
  onlineUsers: number;
  activeJobs: number;
}

@Injectable({ providedIn: 'root' })
export class LiveStatsService {
  private readonly http = inject(HttpClient);

  readonly stats$ = timer(0, 10_000).pipe(
    exhaustMap(() =>
      this.http.get<DashboardStats>('/api/stats').pipe(
        catchError(() => EMPTY)
      )
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

- `timer(0, 10_000)` phát lần đầu sớm nhất theo bộ lập lịch rồi nhắc lại khoảng 10 giây. Nó là cold: nguồn polling được kích hoạt khi có subscription.
- `exhaustMap` tránh chồng request: nếu một request chưa hoàn tất khi tick tiếp theo tới, tick đó bị bỏ qua.
- `shareReplay({ bufferSize: 1, refCount: true })` chia sẻ vòng polling và kết quả mới nhất cho các widget đồng thời. Subscriber đến muộn có thể nhận kết quả đã cache.
- Nếu biểu đồ rời đi nhưng thẻ KPI còn nghe, polling tiếp tục. Nếu cả hai rời đi, upstream của `timer`/`HttpClient` bị hủy (khi chưa hoàn thành); lần trở lại sau tạo một vòng polling mới.

Ví dụ trên dùng `catchError(() => EMPTY)` để giữ luồng polling sống sau một lỗi HTTP; lỗi từng request bị bỏ qua và kết quả thành công trước đó vẫn có thể giữ ở cache. Ứng dụng thực tế nên biểu diễn **loading/error/stale** riêng nếu cần. Nếu thay bằng `shareReplay({ bufferSize: 1, refCount: false })`, timer có thể tiếp tục chạy **vô hạn** sau khi cả hai widget đã rời màn hình.

**Cảnh báo về thứ tự xử lý:** Nếu đặt `shareReplay` **bên trong** callback `exhaustMap`, mỗi request có thể có cache riêng, nhưng điều đó chưa chắc chia sẻ **nguồn timer** giữa nhiều widget. Muốn chia sẻ toàn bộ quá trình polling, đặt cơ chế share ở sau pipeline chung và tái sử dụng cùng `stats$` instance.

## 10. `switchMap` hủy inner của một consumer, còn shared request thì sao?

Trong ô tìm kiếm, `switchMap` hủy inner subscription cũ khi từ khóa mới đến. Nếu inner là HTTP cold không được chia sẻ, hủy inner có thể hủy request tương ứng. Nếu inner là một Observable đang được **nhiều consumer sử dụng**, hủy inner của A chỉ giảm reference count; request chung chỉ bị hủy khi **không còn consumer**.

Ví dụ service cache theo mã ID:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';

interface Profile {
  id: number;
  displayName: string;
}

@Injectable({ providedIn: 'root' })
export class ProfileService {
  private readonly http = inject(HttpClient);
  private readonly cache = new Map<number, Observable<Profile>>();

  getById(id: number): Observable<Profile> {
    let result$ = this.cache.get(id);
    if (!result$) {
      result$ = this.http.get<Profile>('/api/profiles/' + id).pipe(
        shareReplay({ bufferSize: 1, refCount: true })
      );
      this.cache.set(id, result$);
    }
    return result$;
  }

  invalidate(id: number): void {
    this.cache.delete(id);
  }
}
```

Giả sử component A và B đều quan sát `getById(7)`, nghĩa là cả hai nhận **cùng Observable instance** từ `Map`. Nếu A chuyển ID từ 7 sang 8:

```ts
// Trong component A, selectedId$ là Observable<number>.
const profileA$ = selectedId$.pipe(
  switchMap(id => profiles.getById(id))
);
```

`switchMap` của A bỏ subscription cho ID 7 và bắt đầu subscription ID 8. Nhưng B vẫn đang subscribe ID 7, nên shared HTTP của ID 7 **vẫn chạy** để trả dữ liệu cho B. Nếu B cũng hủy **trước khi HTTP hoàn thành**, lúc đó request ID 7 không còn consumer và `refCount: true` có thể hủy request ở client.

Nếu HTTP ID 7 đã hoàn thành, cùng instance trong `cache` còn giữ giá trị để replay. `invalidate(7)` chỉ khiến **lần gọi `getById(7)` sau** tạo Observable mới; nó không hủy những subscription cũ đang giữ tham chiếu đến Observable trước đó. Muốn làm mới cho tất cả consumer đang quan sát, cần thiết kế refresh stream chung hoặc cơ chế quản lý cache có tín hiệu thay đổi, thay vì chỉ xóa một entry.

**Chú ý quyền sở hữu:** Map cache trong service root có thể tăng mãi nếu nhận vô hạn ID; ứng dụng thật cần giới hạn số entry, TTL hoặc chính sách xóa. Đây là vấn đề **quản lý bộ nhớ/cache**, riêng với vấn đề hủy subscription.

## 11. NgRx Store và Effects: nguồn chung khác subscription của component

NgRx giúp quản lý trạng thái dùng chung. Khi nhiều component gọi `store.select(selector)`, mỗi component quan sát một phần của **cùng Store**; hủy subscription ở component A không xóa Store, không hủy selector đang được B dùng và không làm B mất dữ liệu. `Store` cũng không phải một `HttpClient.get` cold được tạo riêng cho mỗi `select`.

Trong Effect, việc gọi HTTP được điều phối bởi các action và operator flattening:

```ts
// Minh họa đường điều phối; giả định actions$, api và actions đã được định nghĩa.
const loadDetails$ = actions$.pipe(
  ofType(actions.loadDetails),
  switchMap(({ id }) =>
    api.loadDetails(id).pipe(
      map(details => actions.loadDetailsSuccess({ details }))
    )
  )
);
```

Effect thường sống theo scope đăng ký Effect trong ứng dụng. Component A rời đi **không có nghĩa** subscription Effect đã kết thúc, và do đó không mặc nhiên dừng request được Effect khởi chạy. Nếu request phải thuộc vòng đời của một màn hình, cần action `stop`/`cancel`, khóa phiên hoặc mô hình ownership rõ ràng trong Effect. Ngược lại, nếu hành động cập nhật dữ liệu toàn cục phải hoàn thành kể cả khi màn hình rời đi, Effect ở scope dài hơn có thể đúng.

Đừng coi `takeUntilDestroyed` của một component là bộ điều khiển vòng đời mặc định cho Effect toàn ứng dụng. Hủy consumer của Store và hủy **producer bất đồng bộ trong Effect** là hai mối quan hệ khác nhau.

## 12. Dùng `finalize` để quan sát hủy ở từng cấp

Vị trí đặt `finalize` giúp xác định **đang đóng consumer hay đang đóng upstream**:

```ts
import { defer, finalize, interval, share } from 'rxjs';

let created = 0;
const source$ = defer(() => {
  const id = ++created;
  console.log('upstream subscribe', id);
  return interval(1_000).pipe(
    finalize(() => console.log('upstream teardown', id))
  );
});

const shared$ = source$.pipe(share());

const a = shared$.pipe(
  finalize(() => console.log('consumer A teardown'))
).subscribe();

const b = shared$.pipe(
  finalize(() => console.log('consumer B teardown'))
).subscribe();

// upstream subscribe 1
a.unsubscribe();
// consumer A teardown
// Chưa có upstream teardown vì B vẫn nghe.

b.unsubscribe();
// upstream teardown 1
// consumer B teardown
```

`finalize` **trước** `share()` phản ánh vòng đời của kết nối upstream, còn `finalize` **sau** `share()` trong từng nhánh phản ánh vòng đời của consumer đó. Chính thứ tự cụ thể giữa các callback teardown đồng cấp có thể phụ thuộc cấu trúc pipeline, nhưng điều quan trọng là **hủy A không kích hoạt teardown upstream khi B vẫn còn nghe**.

Không đếm số dòng `tap(next)` để suy ra số lần source được subscribe: một producer có thể được tạo rồi lỗi trước khi phát bất kỳ giá trị nào. `defer` hoặc hàm subscribe của `new Observable` là vị trí chính xác hơn để đếm số lần nguồn bắt đầu.

## 13. Kiểm thử hành vi đa consumer

Nên kiểm thử theo **tình huống quan sát được**: có bao nhiêu lần kết nối upstream; khi A hủy, B còn nhận được dữ liệu không; sau khi B hủy, upstream đã teardown chưa; khi có consumer mới, nguồn có khởi chạy lại không.

### 13.1. Jasmine + Subject: A hủy, B tiếp tục

```ts
import { Subject, defer, finalize, share } from 'rxjs';

it('chỉ teardown upstream khi consumer cuối cùng hủy', () => {
  const producer = new Subject<number>();
  let connected = 0;
  let disconnected = 0;

  const source$ = defer(() => {
    connected++;
    return producer.pipe(
      finalize(() => disconnected++)
    );
  });

  const shared$ = source$.pipe(share());
  const aValues: number[] = [];
  const bValues: number[] = [];

  const a = shared$.subscribe(value => aValues.push(value));
  const b = shared$.subscribe(value => bValues.push(value));

  expect(connected).toBe(1);
  producer.next(1);

  a.unsubscribe();
  expect(disconnected).toBe(0);
  producer.next(2);

  expect(aValues).toEqual([1]);
  expect(bValues).toEqual([1, 2]);

  b.unsubscribe();
  expect(disconnected).toBe(1);

  const c = shared$.subscribe();
  expect(connected).toBe(2); // share kết nối upstream lại.
  c.unsubscribe();
  expect(disconnected).toBe(2);
});
```

Trong test này, `producer` là Subject do test chủ động phát. `connected`/`disconnected` đếm **subscription giữa `shared$` với Subject**, không đếm số lần tạo Subject. Vì thế kiểm thử chính xác hành vi chia sẻ và teardown của kết nối upstream khi có nhiều consumer.

### 13.2. Kiểm thử `refCount: false` trên nguồn chưa hoàn thành

```ts
import { Subject, defer, finalize, shareReplay } from 'rxjs';

it('refCount false giữ upstream dù không còn consumer', () => {
  const producer = new Subject<number>();
  let disconnected = 0;

  const shared$ = defer(() => producer.pipe(
    finalize(() => disconnected++)
  )).pipe(
    shareReplay({ bufferSize: 1, refCount: false })
  );

  const a = shared$.subscribe();
  const b = shared$.subscribe();
  a.unsubscribe();
  b.unsubscribe();

  expect(disconnected).toBe(0);
  producer.next(42); // Upstream vẫn nhận và giữ giá trị.

  const values: number[] = [];
  const c = shared$.subscribe(value => values.push(value));
  expect(values).toEqual([42]);

  c.unsubscribe();
  // Kết thúc producer để test không để subscription kéo dài.
  producer.complete();
  expect(disconnected).toBe(1);
});
```

Test minh họa vì sao `refCount: false` có thể giữ nguồn sống lâu hơn vòng đời view. Với nguồn vô hạn, ứng dụng cần một chính sách sở hữu/dừng riêng; chỉ hủy các consumer không đủ để teardown upstream.

### 13.3. Angular `HttpTestingController`: chỉ hủy request khi hết consumer

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { CurrentUserService, UserDto } from './current-user.service';

it('A hủy không hủy shared HTTP vì B còn nghe', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const api = TestBed.inject(CurrentUserService);
  const httpMock = TestBed.inject(HttpTestingController);

  const aValues: UserDto[] = [];
  const bValues: UserDto[] = [];
  const a = api.user$.subscribe(value => aValues.push(value));
  const b = api.user$.subscribe(value => bValues.push(value));

  const request = httpMock.expectOne('/api/current-user');
  a.unsubscribe();

  expect(request.cancelled).toBeFalse();
  request.flush({ id: 7, name: 'Linh' });

  expect(aValues).toEqual([]);
  expect(bValues).toEqual([{ id: 7, name: 'Linh' }]);

  b.unsubscribe();
  httpMock.verify();
});
```

Đây là test đối với HTTP chưa hoàn thành lúc A hủy. Nếu **A và B cùng hủy trước khi `flush`**, với `refCount: true` request đang chờ sẽ bị đánh dấu `cancelled` ở tầng test. Một consumer mới sau đó có thể khởi chạy request mới. Nếu response đã `flush` xong trước khi cả hai hủy, `shareReplay` giữ kết quả đã hoàn thành cho consumer đến muộn; cần test riêng hai nhánh này vì chính sách cache khác nhau.

### 13.4. Kiểm thử vòng đời bằng `TestScheduler`

Với nguồn theo thời gian, dùng `TestScheduler` để hủy A tại một mốc ảo trong khi B vẫn nghe. Có thể đặt `finalize` trước `share` rồi kiểm tra lần teardown upstream chỉ xảy ra khi B hủy. Điều này tránh chờ `setInterval` thật và làm rõ timeline khi subscriber đến muộn. Với pipeline có `switchMap`, dùng hai lần phát từ khóa trước khi response cũ hoàn thành và kiểm tra **chỉ consumer đang quan tâm request cũ** bị hủy, không phải một request còn được consumer khác dùng chung.

## 14. Các lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và sửa |
| --- | --- | --- |
| A rời trang khiến B mất dữ liệu. | Vòng đời `DestroyRef` của A được đặt **trước** cơ chế share hoặc B đang dùng nguồn thuộc riêng A. | Đưa vòng đời hủy vào nhánh consumer A; nâng scope của nguồn được chia sẻ lên service phù hợp. |
| A hủy nhưng HTTP vẫn chưa bị abort. | B vẫn đang nghe cùng shared HTTP, hoặc `refCount: false` giữ upstream. | Kiểm tra số consumer và cấu hình `shareReplay` trước khi kết luận là leak. |
| Hủy B cuối cùng nhưng polling vẫn chạy. | `shareReplay` không có `refCount: true`, còn consumer root `toSignal`, hoặc có subscription khác. | Theo dõi `finalize` upstream, subscription trong service và phạm vi Signal. |
| Hai component gọi API hai lần. | Nguồn `HttpClient.get` cold, hoặc mỗi component tạo một pipeline share khác nhau. | Dùng chung **một Observable instance** trong service, xét `shareReplay` nếu cần cache. |
| Consumer đến muộn không nhận giá trị hiện hành. | `share()` không replay. | Dùng `shareReplay` hoặc nơi lưu trạng thái phù hợp khi nghiệp vụ cần giá trị hiện hành. |
| Dữ liệu vẫn cũ dù mọi component đã rời. | HTTP `shareReplay` hoàn thành và cache vẫn tồn tại trong service. | Thiết kế refresh/invalidation/TTL; `refCount: true` không tự làm sạch cache đã hoàn thành. |
| Chuyển từ khóa vẫn thấy request cũ chạy. | Request đang được consumer khác dùng chung. | Phân biệt hủy **inner subscription của A** và hủy **upstream khi refCount bằng 0**. |
| Component `unsubscribe` mà `complete` không được gọi. | Unsubscribe không phát `complete` cho consumer. | Dùng `finalize` để kiểm tra cleanup; chỉ kỳ vọng `complete` khi có thông báo hoàn thành. |
| Dùng `takeUntilDestroyed` trong NgRx Effect root để gắn với một view. | Lẫn lộn vòng đời Effect với vòng đời component. | Dùng action dừng hoặc scope nghiệp vụ riêng; component chỉ hủy subscription của nó vào Store. |
| Hủy HTTP rồi coi nghiệp vụ đã hoàn tác. | Client abort không bảo đảm server rollback. | Dùng idempotency, trạng thái xác nhận và API nghiệp vụ phù hợp. |

## 15. Bài tập tự đối chiếu

### Bài 1 — Vẽ reference count

Cho `const shared$ = interval(1_000).pipe(share())`. A subscribe ở `t = 0`, B subscribe ở `t = 1_500 ms`; A hủy ở `t = 2_500 ms`, B hủy ở `t = 4_500 ms`. Với scheduler lý tưởng, hãy xác định lúc producer bắt đầu/dừng, B nhận các tick nào, và điều gì xảy ra nếu C subscribe ở `t = 6_000 ms`.

### Bài 2 — HTTP cache và subscriber cuối

Service dùng `http.get('/api/profile').pipe(shareReplay({ bufferSize: 1, refCount: true }))` và giữ **một instance**. A và B cùng subscribe, nhưng cả hai rời trang trước khi server phản hồi. Hỏi request có thể bị hủy không và C sau đó có tạo request mới không? Nếu B vẫn còn nghe khi A rời thì sao? Nếu HTTP đã hoàn thành trước khi hai người rời thì C có cần gọi lại API không?

### Bài 3 — Phát hiện scope sai

Một service trả nguồn đã dùng `takeUntilDestroyed(destroyRefOfA)` **trước** `shareReplay`. A và B cùng sử dụng, nhưng B vẫn cần dữ liệu sau khi A bị hủy. Chỉ ra ranh giới sai và vẽ lại vị trí nên đặt `takeUntilDestroyed`.

### Bài 4 — Cờ polling không dừng

Trang Dashboard có hai component dùng `stats$`. Sau khi cả hai rời, request vẫn xuất hiện mỗi 10 giây mặc dù `stats$` dùng `shareReplay({ bufferSize: 1, refCount: true })`. Một service root có `toSignal(stats$)` được tạo từ trước. Hãy giải thích vì sao nguồn vẫn chạy và đưa ra hai hướng sửa theo hai nhu cầu: chỉ polling khi trang mở; hoặc chủ đích polling toàn ứng dụng.

### Bài 5 — Bài kiểm thử tối thiểu

Viết một test với `Subject`, `share()` và hai subscriber A/B. Xác minh: upstream chỉ được subscribe một lần, A hủy không làm B ngừng nhận, và upstream chỉ teardown sau khi B hủy. Sau đó đổi sang `shareReplay({ bufferSize: 1, refCount: false })` với nguồn chưa hoàn thành và dự đoán thay đổi.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. `share()` khởi chạy timer khi A subscribe ở `t=0`. Các tick từ nguồn phát khoảng `1s:0`, `2s:1`, `3s:2`, `4s:3`. B vào lúc 1,5 giây nên nhận `1, 2, 3`; A hủy ở 2,5 giây nhưng B vẫn nghe nên timer tiếp tục; B hủy ở 4,5 giây khiến refCount về 0 và timer dừng. C vào lúc 6 giây làm một interval mới bắt đầu, tick mới khởi đầu lại từ `0` khoảng 7 giây.
2. Khi cả A/B hủy **trước khi HTTP hoàn thành**, `refCount: true` làm ngắt upstream; C có thể kích hoạt request mới. Nếu B còn nghe, A hủy không hủy request chung. Nếu HTTP đã hoàn thành, cùng Observable `shareReplay` có thể replay response cache cho C mà không gửi request lại.
3. Không đưa `DestroyRef` của A vào nguồn dùng chung trước `shareReplay`. Tạo `shared$` ở service với vòng đời/chính sách refCount độc lập; trong A dùng `shared$.pipe(takeUntilDestroyed(destroyRefA))`, trong B dùng `shared$.pipe(takeUntilDestroyed(destroyRefB))`.
4. Root `toSignal(stats$)` là một consumer còn sống nên refCount không bằng 0. Nếu chỉ polling khi trang mở, chuyển consumer vào component/scope dashboard hoặc dừng theo tín hiệu màn hình; nếu muốn toàn ứng dụng liên tục cập nhật, giữ root consumer và mô tả rõ ownership, giới hạn tài nguyên, chính sách tạm dừng khi cần.
5. Với `share()`, chỉ có một upstream subscription khi A/B đồng thời; A hủy giữ B hoạt động, B hủy mới teardown. Với `shareReplay` và `refCount: false`, upstream không tự teardown khi A/B hủy; consumer C đến muộn có thể nhận một giá trị mới nhất đã được lưu nếu nguồn còn chạy.

</details>

## 16. Checklist khi thiết kế vòng đời đăng ký

Trước khi thêm `unsubscribe` hoặc một operator chia sẻ, hãy xác định: **producer sống theo màn hình, theo service hay theo toàn ứng dụng; có bao nhiêu consumer đang nghe; nguồn cold có tạo công việc riêng không; ai sở hữu kết nối upstream; khi consumer cuối rời thì có phải dừng nguồn không; nguồn đã hoàn thành có cần replay/cache không; và việc hủy request có thể ảnh hưởng nghiệp vụ trên server không?**

Khi nhiều consumer dùng chung dữ liệu Angular, **hủy consumer là ngừng quyền nhận dữ liệu của một nơi sử dụng**, còn **hủy nguồn là giải phóng kết nối/công việc upstream** theo chính sách chia sẻ. `AsyncPipe`, `takeUntilDestroyed` và `toSignal` quản lý vòng đời consumer; `share`, `shareReplay` và `refCount` quyết định cách những consumer đó cùng sở hữu producer. Phân biệt hai cấp này giúp ứng dụng phối hợp Signals, RxJS và NgRx mà không làm mất dữ liệu của nơi khác, không giữ công việc bất đồng bộ quá lâu và có thể kiểm thử teardown một cách rõ ràng.
