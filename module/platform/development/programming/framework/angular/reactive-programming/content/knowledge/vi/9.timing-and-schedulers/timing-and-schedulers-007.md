# Ảnh hưởng của `subscribeOn` và `observeOn` đến thứ tự thực thi

Trong **ANGULAR_REACTIVE_PROGRAMMING**, một luồng RxJS có thể kết hợp dữ liệu đồng bộ từ Signals, sự kiện giao diện, phản hồi HTTP và trạng thái NgRx. Khi đó câu hỏi không chỉ là *giá trị nào được phát*, mà còn là **lúc nào producer bắt đầu**, **operator nào chạy trước**, **subscriber nhận thông báo khi nào** và **hủy đăng ký có kịp ngăn tác vụ chưa khởi chạy hay không**. Hai operator `subscribeOn` và `observeOn` cho phép điều chỉnh những thời điểm này thông qua **scheduler** của RxJS.

Bài thuộc chương **Thời gian và scheduler**, tập trung vào thứ tự thực thi có thể quan sát và kiểm thử. Nắm được điểm khác nhau giữa *lập lịch subscription* và *lập lịch notification* giúp tránh suy luận sai về HTTP, xử lý lỗi, giao diện Angular và những tác vụ bất đồng bộ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt ba thời điểm: **tạo Observable**, **subscribe vào producer** và **chuyển thông báo `next`/`error`/`complete` đến downstream**.
2. Giải thích vì sao `subscribeOn` thay đổi lịch bắt đầu subscription upstream, trong khi `observeOn` thay đổi lịch chuyển thông báo cho những operator nằm sau nó.
3. Dự đoán thứ tự log cho các nguồn đồng bộ như `of` và `new Observable` khi dùng `queueScheduler`, `asapScheduler`, `asyncScheduler`.
4. Phân tích vị trí `tap`, `map`, `finalize`, `subscribeOn` và `observeOn` trong pipeline, đặc biệt khi producer hoàn thành đồng bộ.
5. Đánh giá ảnh hưởng tới `HttpClient`, `toSignal`, `switchMap`, vòng đời component và NgRx Effects.
6. Viết kiểm thử sử dụng `TestScheduler` để xác nhận mốc subscribe, mốc phát giá trị và thứ tự hoàn thành.

## 2. Nền tảng: Observable, subscription, notification và scheduler

Một Observable mô tả cách một nguồn dữ liệu được quan sát. Với nguồn **cold**, mỗi subscription thường khởi tạo một producer riêng. Với nguồn **hot** như `Subject`, dữ liệu có thể được phát độc lập với một subscriber cụ thể. `subscribeOn` và `observeOn` không tự biến một nguồn cold thành hot, không tạo cache và không gộp các subscription độc lập thành một.

Khi đọc một pipeline, hãy phân biệt:

| Khái niệm | Khi nào xảy ra? | Ví dụ |
| --- | --- | --- |
| **Tạo Observable** | Chạy biểu thức JavaScript xây dựng đối tượng. | `const source$ = of(1, 2);` |
| **Subscribe** | Đăng ký observer và thực thi phần khởi tạo producer nếu nguồn cold. | `source$.subscribe(...)` |
| **Thông báo** | Producer gọi `next`, `error` hoặc `complete`; downstream nhận các thông báo đó. | `subscriber.next(1)` |
| **Teardown** | Subscription hoàn thành, lỗi hoặc bị hủy và giải phóng tài nguyên. | `return () => clearInterval(handle);` |
| **Scheduler** | Quy định *khi nào* và theo cơ chế nào một công việc RxJS được lập lịch. | `asyncScheduler`, `asapScheduler` |

Mặc định, nguồn đồng bộ có thể phát ngay trong lời gọi `subscribe()`:

```ts
import { of } from 'rxjs';

console.log('1. Trước subscribe');

of('A', 'B').subscribe({
  next: value => console.log('next', value),
  complete: () => console.log('complete')
});

console.log('2. Sau subscribe');

// 1. Trước subscribe
// next A
// next B
// complete
// 2. Sau subscribe
```

`of` mặc định phát đồng bộ. Điều này không đồng nghĩa *mọi Observable đều đồng bộ*: `HttpClient.get`, `interval` và sự kiện DOM vốn có thời điểm phát riêng. **Scheduler thay đổi cách thực thi một phần pipeline**, chứ không thể buộc toàn bộ nguồn bên ngoài chạy theo một đồng hồ chính xác.

### 2.1. Một cách nhìn trực quan

```text
Gọi subscribe()
    │
    ├── bước 1: subscription đi ngược upstream đến nguồn
    │              └─> nguồn bắt đầu công việc
    │
    └── bước 2: next/error/complete đi xuôi downstream đến observer
                   └─> xử lý giá trị và trạng thái hiển thị

subscribeOn(scheduler)  ── điều chỉnh lịch ở bước 1
observeOn(scheduler)    ── điều chỉnh lịch chuyển tiếp ở bước 2
```

Đây là mô hình tư duy về chiều đi của subscription và notification. Cách một operator tự cài đặt teardown hay scheduling cụ thể vẫn có thể ảnh hưởng thời điểm log; vì vậy cần kiểm tra cả vị trí operator trong pipeline.

## 3. `subscribeOn`: lập lịch việc đăng ký vào upstream

`subscribeOn(scheduler, delay?)` yêu cầu RxJS **lên lịch subscription về phía nguồn** thay vì thực hiện ngay tại thời điểm subscriber cuối cùng gọi `subscribe()`. Với nguồn đồng bộ và `asyncScheduler`, cả việc thiết lập producer và các giá trị đồng bộ của producer sẽ bắt đầu trong tác vụ được lập lịch.

```ts
import { Observable, asyncScheduler, subscribeOn } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('3. Producer bắt đầu');
  subscriber.next(10);
  subscriber.next(20);
  subscriber.complete();
  return () => console.log('6. Teardown nguồn');
});

console.log('1. Trước subscribe');

source$.pipe(
  subscribeOn(asyncScheduler)
).subscribe({
  next: value => console.log('next', value),
  complete: () => console.log('complete')
});

console.log('2. Sau subscribe');

// Thứ tự, bỏ qua chi tiết vị trí giữa các giá trị:
// 1. Trước subscribe
// 2. Sau subscribe
// 3. Producer bắt đầu
// next 10
// next 20
// complete
// 6. Teardown nguồn
```

Điều quan trọng: **`source$` đã được tạo**, nhưng hàm truyền cho `new Observable` chưa được chạy cho đến khi scheduled subscription xảy ra. Vì thế `subscribeOn(asyncScheduler)` có thể trì hoãn tác vụ kích hoạt bên trong một Observable cold.

### 3.1. Vị trí của `subscribeOn` trong pipeline

`subscribeOn` điều khiển subscription đi về upstream qua nó. Khi đặt ở cuối pipeline đơn giản bên dưới, cả `tap` và producer upstream vẫn được subscribe theo lịch:

```ts
import { asyncScheduler, of, subscribeOn, tap } from 'rxjs';

const source$ = of('A', 'B').pipe(
  tap(value => console.log('upstream tap:', value))
);

source$.pipe(
  subscribeOn(asyncScheduler)
).subscribe(value => console.log('observer:', value));

console.log('Đã gọi subscribe');

// Đã gọi subscribe
// (tác vụ được lập lịch chạy sau đó)
// upstream tap: A
// observer: A
// upstream tap: B
// observer: B
```

Một `subscribeOn` thông thường có thể đặt ở nhiều vị trí trong pipeline đơn giản và vẫn trì hoãn subscription tới phần nguồn phía trên nó. Tuy nhiên, **không nên coi nó là bộ chuyển scheduler cho mọi operator bất kể vị trí**: khi chuỗi có các toán tử bậc cao, inner subscription, hoặc nhiều scheduler, phạm vi và thứ tự thực thi cần được phân tích ở từng cấp. Tránh lạm dụng nhiều `subscribeOn` trong cùng chuỗi khi chưa có mục đích rõ ràng.

### 3.2. `subscribeOn` không làm phép toán tốn CPU thành song song

JavaScript vẫn thực thi projection đồng bộ trên luồng thực thi hiện tại; `subscribeOn(asyncScheduler)` chỉ **trì hoãn thời điểm bắt đầu**. Khi đã đến lượt, một phép toán nặng có thể tiếp tục khóa main thread.

```ts
import { Observable, asyncScheduler, subscribeOn } from 'rxjs';

declare function calculateSynchronously(): number;

const expensive$ = new Observable<number>(subscriber => {
  const result = calculateSynchronously(); // Tác vụ CPU nặng đã có sẵn.
  subscriber.next(result);
  subscriber.complete();
});

const later$ = expensive$.pipe(subscribeOn(asyncScheduler));
```

Ví dụ này giả định đã khai báo `calculateSynchronously()`. `later$` sẽ chạy phép tính muộn hơn, **không chuyển nó sang Web Worker** và không tự chia nhỏ thời gian CPU. Nếu cần song song CPU, phải dùng cơ chế riêng như Web Workers phù hợp môi trường.

## 4. `observeOn`: lập lịch chuyển thông báo xuống downstream

`observeOn(scheduler, delay?)` **subscribe vào upstream ngay theo cách nguồn đang được thiết kế**, nhưng xếp lịch chuyển các thông báo `next`, `error` và `complete` cho **downstream phía sau** toán tử. Với nguồn đồng bộ, upstream có thể chạy xong hoàn toàn trước khi observer phía cuối nhận giá trị đầu tiên.

```ts
import {
  Observable, asyncScheduler, observeOn, tap
} from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('2. Producer bắt đầu');
  subscriber.next(10);
  subscriber.next(20);
  subscriber.complete();
  return () => console.log('5. Teardown nguồn');
});

console.log('1. Trước subscribe');

source$.pipe(
  tap(value => console.log('upstream tap:', value)),
  observeOn(asyncScheduler),
  tap(value => console.log('downstream tap:', value))
).subscribe({
  next: value => console.log('observer:', value),
  complete: () => console.log('observer complete')
});

console.log('6. Sau subscribe');

// Thứ tự có thể quan sát:
// 1. Trước subscribe
// 2. Producer bắt đầu
// upstream tap: 10
// upstream tap: 20
// 5. Teardown nguồn
// 6. Sau subscribe
// downstream tap: 10
// observer: 10
// downstream tap: 20
// observer: 20
// observer complete
```

Đoạn mã cho thấy hai khác biệt:

- `tap` **trước** `observeOn` chạy khi nguồn phát thông báo, ở đây là đồng bộ; `tap` **sau** `observeOn` chạy theo scheduler.
- Nguồn đã `complete` và chạy teardown đồng bộ trước khi phần observer phía sau được nhận thông báo `complete` theo lịch. **Teardown nguồn** và **notification hoàn thành đến downstream** không nhất thiết cùng thời điểm.

`observeOn` không làm chậm **thời điểm đăng ký nguồn**. Nếu nguồn là `HttpClient.get()`, việc subscribe vẫn có thể khởi chạy HTTP ngay; chỉ thông báo kết quả chuyển đến các operator sau `observeOn` mới được lập lịch. Nó không có chức năng debounce, throttling, lưu cache hay chia sẻ request.

### 4.1. Có làm thay đổi số lượng và thứ tự giá trị không?

Với một subscription và các notification được lên lịch trên **cùng scheduler** với cùng độ trễ, `observeOn` giữ **thứ tự tương đối** của `next`/`error`/`complete` do nguồn gửi. Ví dụ nguồn `A, B, complete` vẫn đến downstream theo `A, B, complete`, chỉ muộn hơn.

Tuy vậy, khi có **nhiều stream độc lập**, các timer khác nhau, nguồn hot, event loop và tác vụ từ bên ngoài, không nên suy ra một thứ tự toàn cục tuyệt đối giữa các sự kiện. Nếu ứng dụng yêu cầu thứ tự nghiệp vụ, phải mô hình hóa thứ tự bằng ID, chuỗi tuần tự hoặc operator phù hợp, chứ không dựa vào scheduler để “sắp hàng” các request độc lập.

## 5. So sánh nhanh và timeline

| Đặc điểm | `subscribeOn(asyncScheduler)` | `observeOn(asyncScheduler)` |
| --- | --- | --- |
| Công việc được lên lịch | Subscription hướng về upstream. | Chuyển notification xuống downstream. |
| Producer cold đồng bộ bắt đầu lúc nào? | Sau khi tác vụ subscribe được scheduler chạy. | Khi subscriber gọi `subscribe()`, nếu không có cơ chế trì hoãn khác. |
| `tap` ngay trước operator chạy lúc nào? | Được thực thi khi upstream thực sự được subscribe và phát. | Theo lịch phát của nguồn; với `of` là đồng bộ. |
| `tap` ngay sau operator chạy lúc nào? | Cùng thời điểm nhận thông báo từ producer đã được subscribe. | Theo scheduler do `observeOn` chỉ định. |
| Có đổi thứ tự hai `next` liên tiếp không? | Không tự đổi thứ tự trong một nguồn đồng bộ đơn giản. | Không tự đổi thứ tự trong một stream với cùng lịch. |
| Có tạo subscription mới / share nguồn không? | Không. | Không. |
| Có chạy CPU ở thread khác không? | Không. | Không. |

Sơ đồ thời gian khái niệm với `of(1, 2)`:

```text
                    Call subscribe()           Công việc được scheduler chạy
Không operator:     source -> next(1) -> next(2) -> complete

subscribeOn(async): schedule subscription ---> source -> next(1) -> next(2) -> complete

observeOn(async):   source -> schedule(1,2,complete)
                    return from subscribe() --> next(1) -> next(2) -> complete

subscribeOn + observeOn:
                    schedule subscription ---> source -> schedule(1,2,complete)
                                                ---> downstream nhận theo lịch
```

Mũi tên chỉ **quan hệ xảy ra trước/sau**, không biểu diễn khoảng thời gian cố định. `asyncScheduler` thường chạy các tác vụ không có delay trong lượt event loop sau; môi trường trình duyệt có thể chậm hơn do tải và quy định timer.

## 6. Các scheduler phổ biến và ảnh hưởng tới thứ tự

Scheduler xác định thời điểm thực thi công việc **do RxJS lên lịch**. Những lựa chọn thường gặp:

| Scheduler | Cách hiểu thực dụng | Kết quả nổi bật |
| --- | --- | --- |
| `queueScheduler` | Chạy đồng bộ theo hàng đợi trong cùng call stack nếu không có delay. | Giữ thực thi đồng bộ, hỗ trợ điều phối công việc lồng nhau theo thứ tự. |
| `asapScheduler` | Ưu tiên thực thi bất đồng bộ sớm, thường qua hàng đợi microtask khi delay bằng 0. | Chạy sau stack JavaScript hiện tại, thường trước tác vụ timer thông thường. |
| `asyncScheduler` | Lập lịch bất đồng bộ theo cơ chế timer của môi trường. | Chạy ở lượt event loop sau; phù hợp minh họa việc trì hoãn subscription/notification. |
| `animationFrameScheduler` | Căn việc chạy vào chu kỳ animation frame khi được hỗ trợ. | Hữu ích với công việc hiển thị theo khung hình; phụ thuộc môi trường trình duyệt. |

**Lưu ý về độ chính xác:** “microtask trước macrotask” là mô hình thông thường cho những tác vụ được lập lịch trong cùng ngữ cảnh, không phải cam kết thứ tự tuyệt đối với tất cả event bên ngoài hoặc mã ở những scheduler khác nhau. Khi kiểm thử, hãy dùng `TestScheduler` để đặt mốc thời gian ảo thay vì trông chờ thứ tự của timer thật trên mọi môi trường.

### 6.1. `queueScheduler` không đồng nghĩa bất đồng bộ

```ts
import { of, observeOn, queueScheduler } from 'rxjs';

console.log('start');
of('A', 'B').pipe(
  observeOn(queueScheduler)
).subscribe(value => console.log(value));
console.log('end');

// start
// A
// B
// end
```

`queueScheduler` có thể hữu ích để tuần tự hóa công việc được lên lịch lồng nhau, nhưng với ví dụ đơn giản và delay bằng 0, kết quả vẫn đồng bộ. Không sử dụng `queueScheduler` với kỳ vọng làm “nhường main thread” như `asyncScheduler`.

### 6.2. `asapScheduler` cho ví dụ có log dễ đọc

```ts
import { asapScheduler, observeOn, of, tap } from 'rxjs';

console.log('start');
of(1, 2).pipe(
  tap(value => console.log('upstream:', value)),
  observeOn(asapScheduler),
  tap(value => console.log('downstream:', value))
).subscribe();
console.log('end');

// start
// upstream: 1
// upstream: 2
// end
// downstream: 1
// downstream: 2
```

Upstream đã được subscribe ngay và phát đồng bộ; chỉ downstream được chuyển sang lịch `asapScheduler`. Nếu đổi `observeOn` thành `subscribeOn(asapScheduler)`, cả các dòng `upstream` cũng chỉ xuất hiện sau `end`, vì nguồn chưa được subscribe trước đó.

### 6.3. `animationFrameScheduler` và giao diện

`animationFrameScheduler` căn công việc vào lượt animation frame, nhưng **không bảo đảm animation luôn chạy ở 60 FPS**, đặc biệt khi tab nền hoặc môi trường không có `requestAnimationFrame`. Trong Angular, có thể kết hợp với `observeOn(animationFrameScheduler)` để trì hoãn công việc hiển thị downstream. Tuy nhiên muốn thực sự **giảm tần suất** các sự kiện di chuyển chuột/scroll, thường cần toán tử như `auditTime`, `throttleTime` hoặc lấy mẫu theo frame. Một mình `observeOn` vẫn lên lịch từng notification và không tự gộp nhiều giá trị thành một.

## 7. Vị trí operator quan trọng thế nào?

Pipeline có thể có nhiều giai đoạn đồng bộ và bất đồng bộ. **`observeOn` tạo một ranh giới scheduling tại vị trí đặt nó**; operator trước ranh giới giữ nhịp của upstream, operator sau ranh giới nhận notification theo lịch mới.

```ts
import { asyncScheduler, map, observeOn, of, tap } from 'rxjs';

const values$ = of(1, 2).pipe(
  tap(value => console.log('A:', value)),
  map(value => value * 10),
  observeOn(asyncScheduler),
  tap(value => console.log('B:', value)),
  map(value => value + 1)
);

console.log('before');
values$.subscribe(value => console.log('C:', value));
console.log('after');

// before
// A: 1
// A: 2
// after
// B: 10
// C: 11
// B: 20
// C: 21
```

Nếu bạn chuyển `observeOn(asyncScheduler)` **lên trước** `map(value => value * 10)`, phép nhân cũng được thực thi downstream theo scheduler. Với một phép tính nặng, điều này thay đổi *lúc nó bắt đầu*, nhưng **không biến nó thành xử lý song song** và vẫn có thể chặn main thread trong lúc chạy.

### 7.1. Khi dùng cả hai operator

```ts
import {
  asapScheduler, asyncScheduler, observeOn, of, subscribeOn, tap
} from 'rxjs';

const value$ = of('X', 'Y').pipe(
  tap(value => console.log('upstream:', value)),
  subscribeOn(asyncScheduler),
  observeOn(asapScheduler),
  tap(value => console.log('downstream:', value))
);

console.log('before');
value$.subscribe(value => console.log('observer:', value));
console.log('after');
```

Điều kiện thứ tự chính: **`before` → `after` → subscription được `asyncScheduler` thực thi → `upstream` chạy → downstream được `asapScheduler` giao thông báo**. Vì dùng hai scheduler, không nên dựa vào một số mili giây cố định giữa các bước; nhưng đối với nguồn `of` đồng bộ, phần downstream không thể chạy trước khi nguồn thực sự phát.

### 7.2. `finalize` và thời điểm dọn tài nguyên

`finalize` được kích hoạt khi **subscription của đoạn pipeline chứa nó** kết thúc, bị hủy hoặc lỗi. `observeOn` có thể khiến notification `complete` đến observer sau khi upstream đã teardown. Khi đặt `finalize` **trước** hoặc **sau** ranh giới `observeOn`, log dọn tài nguyên có thể xuất hiện ở các thời điểm khác nhau. Không dùng `finalize` như một cách chứng minh rằng observer đã thấy `complete` nếu giữa chúng có scheduling bất đồng bộ.

## 8. Angular HTTP: thời điểm request bắt đầu và kết quả được xử lý

`HttpClient.get<T>()` trả một **cold Observable**: tạo đối tượng bằng `get` chưa gửi request; thao tác subscribe vào HTTP mới kích hoạt request thông thường.

```ts
import { HttpClient } from '@angular/common/http';
import {
  Observable, asyncScheduler, observeOn, subscribeOn
} from 'rxjs';

interface UserDto {
  id: number;
  name: string;
}

function buildUserStreams(http: HttpClient) {
  const source$ = http.get<UserDto>('/api/users/42');

  const delayedSubscription$: Observable<UserDto> = source$.pipe(
    subscribeOn(asyncScheduler)
  );

  const delayedNotification$: Observable<UserDto> = source$.pipe(
    observeOn(asyncScheduler)
  );

  return { delayedSubscription$, delayedNotification$ };
}
```

- `delayedSubscription$`: request bắt đầu khi scheduler thực hiện **subscription upstream**. Nếu hủy trước khi tác vụ subscribe được chạy, request có thể chưa từng được khởi tạo.
- `delayedNotification$`: khi subscriber gọi `subscribe()`, HTTP được subscribe ngay; khi response đến, việc giao `next`/`complete` downstream được lập lịch. **Request đã bắt đầu trước đó**, không bị trì hoãn chỉ bởi `observeOn`.
- Cả hai stream trên đều cold. Hai subscriber riêng biệt vẫn có thể tạo hai HTTP request. `subscribeOn` và `observeOn` không thay thế `shareReplay` khi nghiệp vụ cần dùng chung một lần tải dữ liệu.

Trong phần lớn màn hình, không cần thêm `subscribeOn`/`observeOn` chỉ để làm “HTTP bất đồng bộ”: HTTP vốn trả kết quả theo tiến trình bất đồng bộ. Chỉ dùng chúng khi có yêu cầu scheduling rõ ràng, được kiểm chứng bằng test; thêm chúng tùy tiện có thể làm thay đổi thời điểm spinner, kết quả hiển thị và xử lý lỗi.

### 8.1. Promise đã tạo trước khi subscribe là trường hợp khác

```ts
import { asyncScheduler, defer, from, subscribeOn } from 'rxjs';

const eagerPromise = fetch('/api/items'); // Request bắt đầu ngay tại đây.
const wrapped$ = from(eagerPromise).pipe(
  subscribeOn(asyncScheduler)
);
// Scheduling subscribe không trì hoãn lời gọi fetch đã thực hiện.

const lazy$ = defer(() => from(fetch('/api/items'))).pipe(
  subscribeOn(asyncScheduler)
);
// Với lazy$, fetch được tạo khi subscription thực sự chạy.
```

`from(Promise)` không tự abort Promise/fetch nếu unsubscribe. Khi cần hủy request bằng `fetch`, phải kết nối với `AbortController` hoặc dùng nguồn đã tích hợp teardown; `HttpClient` thông thường đã gắn việc hủy request với unsubscribe.

## 9. Signals, NgRx và vòng đời subscription

### 9.1. `toSignal` đăng ký ngay khi được tạo

`toSignal(observable$, options)` chuyển Observable thành Signal để template đọc đồng bộ. Việc tạo `toSignal` **thực hiện subscription ngay** trong injection context, không đợi lần đầu template đọc Signal. Vì vậy scheduling của nguồn ảnh hưởng đến thời điểm Signal nhận được giá trị ban đầu.

```ts
import { Component } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { asyncScheduler, observeOn, of } from 'rxjs';

@Component({
  selector: 'app-scheduled-value',
  standalone: true,
  template: `<p>Giá trị: {{ value() }}</p>`
})
export class ScheduledValueComponent {
  readonly value = toSignal(
    of(7).pipe(observeOn(asyncScheduler)),
    { initialValue: 0 }
  );
}
```

Mặc dù `of(7)` phát đồng bộ, `observeOn(asyncScheduler)` khiến `toSignal` nhận `7` **sau** lúc tạo Signal; trước thời điểm đó `value()` là `0`. Tương tự, `subscribeOn(asyncScheduler)` trì hoãn subscription tới `of(7)` nên kết quả cũng chưa đến đồng bộ.

Nếu dùng `toSignal(source$, { requireSync: true })`, nguồn **phải phát một giá trị đồng bộ ngay khi subscribe**. `of(7)` đáp ứng điều kiện; `of(7).pipe(observeOn(asyncScheduler))` hoặc `of(7).pipe(subscribeOn(asyncScheduler))` thì **không**. Đây là lý do cần xét scheduling khi dùng `requireSync`, `BehaviorSubject` hoặc nguồn trạng thái được chuyển thành Signal. Với nguồn không có giá trị đồng bộ, dùng `initialValue` phù hợp hoặc xử lý kiểu `undefined` của Signal cho đến khi có dữ liệu.

### 9.2. RxJS và NgRx có các điểm subscribe riêng

Trong NgRx, một Effect thường có subscription do framework quản lý, còn các inner HTTP được tạo và subscribe qua operator như `switchMap` hoặc `mergeMap`. Đặt `subscribeOn` **trong inner HTTP** có thể trì hoãn từng request; đặt nó trên cả luồng action lại điều chỉnh thời điểm subscribe của **Effect vào upstream**. Đặt `observeOn` sau một phép biến đổi chỉ thay đổi thời điểm notification/action đến downstream, không biến reducer hoặc các thao tác cập nhật Store thành công việc chạy ở thread khác.

Với Signals, khi chỉ cần suy ra một giá trị đồng bộ từ state khác, nên dùng `computed`. Không cần ép một chuỗi tính toán thuần đồng bộ qua scheduler RxJS trừ khi bạn có yêu cầu phối hợp sự kiện hoặc scheduling cụ thể.

### 9.3. Hủy theo vòng đời Angular

`takeUntilDestroyed`/`AsyncPipe` giúp dọn subscription khi component bị hủy. Cần phân biệt **hủy nguồn đã bắt đầu** và **hủy một tác vụ subscribe còn đang chờ**:

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { asyncScheduler, of, subscribeOn } from 'rxjs';

@Component({
  selector: 'app-subscription-demo',
  standalone: true,
  template: `<p>Quan sát vòng đời subscription</p>`
})
export class SubscriptionDemoComponent {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    of('ready').pipe(
      subscribeOn(asyncScheduler),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => console.log(value));
  }
}
```

Trong ví dụ, nếu component bị hủy **trước** khi scheduled subscription thực sự chạy, RxJS sẽ không subscribe vào nguồn. Nếu source đã chạy, hủy subscription sẽ teardown phần còn hoạt động. Việc đặt `takeUntilDestroyed` **sau** những operator tạo inner Observable thường giúp hủy **toàn bộ pipeline**, thay vì chỉ làm upstream hoàn thành trong khi inner vẫn đang được theo dõi.

## 10. Khi phối hợp với `switchMap` và yêu cầu bất đồng bộ

Đối với tìm kiếm, **thứ tự nghiệp vụ** thường quan trọng hơn thứ tự scheduling. Một request cũ có thể về sau request mới, nên cần `switchMap` để chỉ theo dõi inner mới nhất:

```ts
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  Observable, asyncScheduler, debounceTime,
  map, observeOn, switchMap
} from 'rxjs';

interface SearchDto {
  items: readonly string[];
}

function createSearch(http: HttpClient, keyword: FormControl<string>) {
  const results$: Observable<readonly string[]> = keyword.valueChanges.pipe(
    debounceTime(300),
    map(text => text.trim()),
    switchMap(q => http.get<SearchDto>('/api/search', {
      params: { q }
    })),
    map(response => response.items),
    observeOn(asyncScheduler)
  );

  return results$;
}
```

Trong đoạn ví dụ, `observeOn` làm downstream nhận mỗi kết quả sau một lịch bổ sung; nó **không chọn request mới nhất**. `switchMap` mới là thành phần loại subscription cũ khi có từ khóa mới. Nếu còn các notification đã được lập lịch từ một lần chạy trước, khi chuyển inner hoặc hủy subscription, RxJS có thể hủy các scheduled action thuộc subscription bị hủy; tuy nhiên không nên biến timing thành bảo đảm rollback của request trên server.

Chọn đúng vị trí `observeOn` cũng có ý nghĩa. Đặt nó sau `switchMap` sẽ lập lịch delivery toàn pipeline cho subscriber cuối; đặt ở **trong inner HTTP** sẽ lập lịch các notification của inner. Sự khác biệt có thể tác động thời điểm teardown, xử lý lỗi và việc một kết quả có bị loại khi nguồn ngoài phát giá trị mới. Khi mục tiêu là “chỉ hiện kết quả mới nhất”, hãy kiểm thử thay đổi từ khóa trong lúc response cũ vừa đến, kể cả trường hợp sát ranh giới scheduling.

### 10.1. Ví dụ: thông báo cũ đã chờ ở downstream

Sự khác biệt về vị trí scheduling thể hiện ngay cả khi inner chỉ là `of`. Hai phép phát liên tiếp xảy ra **trước** khi `asyncScheduler` chạy:

```ts
import { Subject, asyncScheduler, observeOn, of, switchMap } from 'rxjs';

const queries$ = new Subject<string>();

// Ranh giới scheduler nằm SAU switchMap.
const scheduledAfter$ = queries$.pipe(
  switchMap(query => of(query)),
  observeOn(asyncScheduler)
);

// Ranh giới scheduler nằm TRONG inner của switchMap.
const scheduledInside$ = queries$.pipe(
  switchMap(query => of(query).pipe(observeOn(asyncScheduler)))
);

scheduledAfter$.subscribe(value => console.log('after:', value));
scheduledInside$.subscribe(value => console.log('inside:', value));

queries$.next('old');
queries$.next('new');

// Sau khi scheduler chạy, thường thấy:
// after: old
// after: new
// inside: new
```

Ở `scheduledAfter$`, `switchMap` đã đưa `old` xuống toán tử `observeOn` chung, nơi notification được xếp lịch; chuyển inner sau đó không thu hồi một notification đã nằm ở **downstream** của `switchMap`. Với `scheduledInside$`, việc chuyển từ khóa hủy inner của `old` cùng các thông báo chưa giao nằm trong `observeOn` **bên trong inner**, vì vậy chỉ `new` tới observer. Đây là một lý do thực tế để đặt ranh giới scheduling theo đúng phạm vi hủy, thay vì chỉ nhìn thứ tự biểu thức. Trong ứng dụng có HTTP, còn phải kiểm tra luồng bị hủy và thời điểm response thực sự đến.

## 11. Kiểm thử bằng `TestScheduler`

Kiểm thử thứ tự dựa trên `setTimeout` thật có thể chậm và thiếu ổn định. `TestScheduler` của RxJS cho phép đưa scheduler ảo vào `subscribeOn` và `observeOn`, sau đó dùng marble để kiểm tra mốc subscription/notification.

### 11.1. `subscribeOn` dời thời điểm đăng ký nguồn

```ts
import { subscribeOn } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('subscribeOn làm lùi mọi lần phát của cold source', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    // a ở 2 ms, b ở 4 ms, complete ở 6 ms tính từ lúc subscribe.
    const source$ = cold('--a-b-|', { a: 'A', b: 'B' });

    const delayed$ = source$.pipe(subscribeOn(scheduler, 3));

    // Subscribe nguồn ở 3 ms: a ở 5, b ở 7, complete ở 9 ms.
    expectObservable(delayed$).toBe('-----a-b-|', {
      a: 'A', b: 'B'
    });
  });
});
```

Lưu ý: thứ tự marble phụ thuộc thời gian đăng ký **cold Observable**. Khi dùng `subscribeOn(scheduler, 3)`, mốc `--a` của nguồn được tính từ `3 ms`, không phải thời điểm gọi `expectObservable`.

### 11.2. `observeOn` dời notification mà không dời subscription

```ts
import { observeOn } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('observeOn giữ timeline upstream, dời notification 2 ms', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--a-b-|', { a: 'A', b: 'B' });

    const delayed$ = source$.pipe(observeOn(scheduler, 2));

    // a: 2+2=4 ms; b: 4+2=6 ms; complete: 6+2=8 ms.
    expectObservable(delayed$).toBe('----a-b-|', {
      a: 'A', b: 'B'
    });
  });
});
```

Nếu sử dụng cả `subscribeOn(scheduler, 3)` và `observeOn(scheduler, 2)` với nguồn cold trên, timeline dự kiến là `'-------a-b-|'`: lần subscribe trễ 3 ms rồi mỗi notification trễ thêm 2 ms.

### 11.3. Quan sát việc producer đã chạy hay chưa

```ts
import {
  Observable, observeOn, subscribeOn
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('phân biệt trì hoãn subscribe và trì hoãn next', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  const log: string[] = [];
  const source$ = new Observable<number>(subscriber => {
    log.push('producer');
    subscriber.next(1);
    subscriber.complete();
  });

  source$.pipe(
    subscribeOn(scheduler, 3)
  ).subscribe(value => log.push('subscribed:' + value));

  expect(log).toEqual([]); // Chưa subscribe vào producer.
  scheduler.flush();
  expect(log).toEqual(['producer', 'subscribed:1']);
});

it('observeOn nhận producer ngay, giao giá trị sau', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  const log: string[] = [];
  const source$ = new Observable<number>(subscriber => {
    log.push('producer');
    subscriber.next(1);
    subscriber.complete();
  });

  source$.pipe(
    observeOn(scheduler, 3)
  ).subscribe(value => log.push('received:' + value));

  expect(log).toEqual(['producer']);
  scheduler.flush();
  expect(log).toEqual(['producer', 'received:1']);
});
```

Ở hai bài thử sau, việc gọi `flush()` cho scheduler ảo là điểm kích hoạt công việc đang chờ. Khi kiểm thử HTTP Angular, có thể kết hợp `HttpTestingController` để xác nhận **request có được tạo trước/sau scheduled subscribe** và **response được đưa tới subscriber lúc nào**. Không lấy mốc thời gian thật làm chuẩn nếu có thể dùng scheduler ảo.

## 12. Những hiểu nhầm thường gặp

| Hiện tượng | Nguyên nhân dễ nhầm | Cách kiểm tra và sửa |
| --- | --- | --- |
| Thêm `subscribeOn(asyncScheduler)` nhưng `fetch` đã chạy. | Promise/fetch được tạo trước Observable. | Dùng `defer` để hoãn *việc tạo Promise*; nếu cần abort phải nối teardown. |
| Thêm `observeOn` nhưng HTTP vẫn bắt đầu ngay. | Nó chuyển lịch notification, không chuyển lịch subscribe. | Dùng `subscribeOn` khi thật sự cần trì hoãn subscription. |
| `observeOn(queueScheduler)` vẫn log trước dòng “after”. | `queueScheduler` có thể chạy đồng bộ với delay 0. | Chọn scheduler phù hợp và kiểm thử thứ tự log. |
| `tap` trước `observeOn` vẫn chạy đồng bộ. | Ranh giới scheduling chỉ ảnh hưởng phía sau nó. | Đặt `observeOn` trước operator cần được lập lịch. |
| `toSignal(..., { requireSync: true })` không có giá trị đồng bộ. | `subscribeOn` hoặc `observeOn` đã làm hoãn lần phát đầu. | Cấp `initialValue` hoặc giữ nguồn thực sự phát đồng bộ. |
| Dùng scheduler để “giảm” số lần phát. | `observeOn` không phải debounce/throttle. | Dùng `debounceTime`/`auditTime`/`throttleTime` nếu cần giới hạn tần suất. |
| UI hiện kết quả request cũ sau request mới. | Không có chính sách hủy/loại kết quả cũ. | Dùng `switchMap` cho latest-only và kiểm thử race. |
| Hai subscriber vẫn gửi hai request. | Scheduler không chia sẻ cold source. | Cân nhắc `share`/`shareReplay` và dùng chung Observable instance. |
| Công việc CPU vẫn làm đơ giao diện. | Scheduler chỉ đổi thời điểm chạy, không tạo thread mới. | Chia nhỏ tác vụ hoặc sử dụng Web Worker theo nhu cầu. |
| Test dựa timer thật chạy không ổn định. | Môi trường lập lịch thay đổi. | Dùng `TestScheduler` và xác nhận timeline ảo. |

## 13. Bài tập tự đối chiếu

### Bài 1 — Thứ tự log

Cho đoạn mã:

```ts
import { asyncScheduler, observeOn, of, tap } from 'rxjs';

console.log('A');
of(1, 2).pipe(
  tap(x => console.log('B', x)),
  observeOn(asyncScheduler),
  tap(x => console.log('C', x))
).subscribe();
console.log('D');
```

Hãy ghi thứ tự các dòng log và giải thích vì sao `B` và `C` có thời điểm khác nhau. Sau đó thay `observeOn(asyncScheduler)` bằng `subscribeOn(asyncScheduler)` và dự đoán lại.

### Bài 2 — Subscription hay notification?

Một màn hình gọi `HttpClient.get('/api/user')`. Yêu cầu A: hoãn việc **khởi chạy request** đến lượt event loop sau; yêu cầu B: khởi chạy HTTP bình thường nhưng xử lý thông báo response ở lượt scheduler sau. Chọn `subscribeOn` hay `observeOn` cho mỗi yêu cầu. Nếu lỡ tạo `const promise = fetch(...)` trước đó, `subscribeOn` có trì hoãn request không?

### Bài 3 — Timeline ảo

Nguồn cold marble `'--a-b-|'`, và pipeline `source$.pipe(subscribeOn(scheduler, 2), observeOn(scheduler, 3))`. Tính frame phát `a`, `b` và `complete`. Viết marble kết quả.

### Bài 4 — `toSignal` và giá trị ban đầu

So sánh `toSignal(of(5), { requireSync: true })` với `toSignal(of(5).pipe(observeOn(asyncScheduler)), { requireSync: true })`. Trường hợp nào đáp ứng yêu cầu phát đồng bộ? Làm thế nào để hiển thị giá trị dự phòng khi dùng nguồn bất đồng bộ?

### Bài 5 — Chọn đúng công cụ cho tìm kiếm

Người dùng gõ từ khóa liên tục. Các response có thể đến không theo thứ tự; cần chỉ hiển thị kết quả mới nhất, giảm số HTTP khi gõ nhanh và quản lý dọn subscription khi rời màn hình. `observeOn(asyncScheduler)` có giải quyết cả ba yêu cầu không? Hãy chỉ ra vai trò của `debounceTime`, `switchMap` và `takeUntilDestroyed` hoặc `AsyncPipe`.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Với `observeOn(asyncScheduler)`: `A`, `B 1`, `B 2`, `D`, sau đó `C 1`, `C 2`. `tap` B ở upstream đồng bộ; C ở downstream được lên lịch. Nếu thay bằng `subscribeOn(asyncScheduler)`: `A`, `D`, rồi `B 1`, `C 1`, `B 2`, `C 2` khi subscription bắt đầu và nguồn `of` phát đồng bộ.
2. A dùng `subscribeOn(asyncScheduler)` vì phải trì hoãn subscription; B dùng `observeOn(asyncScheduler)` vì chỉ dời thời điểm chuyển notification. `fetch` đã được gọi thì request đã bắt đầu; cần `defer(() => from(fetch(...)))` để hoãn việc tạo Promise.
3. Nguồn gốc: `a` tại frame 2, `b` tại 4, `complete` tại 6. Dời subscription 2 frame rồi dời notification 3 frame: `a` ở 7, `b` ở 9, `complete` ở 11; marble kết quả `'-------a-b-|'`.
4. `of(5)` phát đồng bộ nên đáp ứng `requireSync: true`. `observeOn(asyncScheduler)` hoãn notification nên không đáp ứng; thay bằng `initialValue`, ví dụ `toSignal(source$, { initialValue: 0 })`, hoặc xử lý giá trị chưa có.
5. `observeOn` chỉ đổi lịch giao thông báo, không tự debounce, hủy yêu cầu cũ hay dọn theo vòng đời. `debounceTime` giảm các lần phát khi nhập dồn; `switchMap` chuyển sang request mới nhất; `takeUntilDestroyed`/`AsyncPipe` dọn subscription khi component/view kết thúc.

</details>

## 14. Checklist khi thiết kế scheduling

Trước khi thêm một scheduler, hãy trả lời: **muốn trì hoãn subscription hay chỉ notification; nguồn có đồng bộ không; tác vụ có bắt đầu eager trước khi tạo Observable không; operator nào nằm trước/sau ranh giới scheduling; ai sở hữu subscription và có thể hủy trước khi công việc chạy không; pipeline có cần bảo toàn thứ tự nghiệp vụ hoặc chỉ nhận kết quả mới nhất không?**

`subscribeOn` và `observeOn` phục vụ hai cơ chế khác nhau: **lên lịch khởi tạo subscription upstream** và **lên lịch chuyển thông báo downstream**. Cả hai giúp làm rõ thời điểm trong một hệ thống Angular kết hợp dữ liệu đồng bộ, bất đồng bộ, Signals và NgRx, nhưng không thay thế các toán tử điều phối yêu cầu, cơ chế chia sẻ hoặc xử lý đa luồng. Đọc đúng timeline và kiểm chứng với `TestScheduler` sẽ giúp luồng sự kiện dễ dự đoán, dễ hủy và dễ kiểm thử hơn.
