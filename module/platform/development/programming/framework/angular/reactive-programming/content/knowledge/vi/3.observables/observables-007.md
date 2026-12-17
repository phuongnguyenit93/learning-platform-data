# Observable đồng bộ và bất đồng bộ

> **Chương:** Observable  
> **Module:** ANGULAR_REACTIVE_PROGRAMMING — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một hiểu nhầm phổ biến là “đã dùng Observable thì mọi callback đều chạy bất đồng bộ”. Thực tế, **Observable không mặc định đồng bộ hay bất đồng bộ**. Nó mô tả một nguồn có thể phát nhiều thông báo theo thời gian; thời điểm phát do **nguồn**, **toán tử** và **scheduler** quyết định. Cùng một kiểu `Observable<T>` có thể phát toàn bộ giá trị ngay trong lệnh `subscribe()`, phát sau đó qua timer/HTTP, hoặc kết hợp cả hai.

Điều này đặc biệt quan trọng trong Angular: giá trị từ `of(...)` có thể cập nhật state ngay lúc đăng ký; dữ liệu từ `HttpClient` thường đến sau; `toSignal` có thể yêu cầu giá trị đầu tiên đồng bộ; còn `switchMap` phải giải quyết trường hợp một request cũ đang chạy khi người dùng đổi đầu vào.

**Mục tiêu học tập**

1. Phân biệt thời điểm **tạo Observable**, **đăng ký**, **thực thi producer** và **gửi thông báo** `next/error/complete`.
2. Nhận diện nguồn đồng bộ, bất đồng bộ và hỗn hợp; phân biệt với khái niệm hot/cold.
3. Dự đoán thứ tự log, biết scheduler và một số operator làm thay đổi thời điểm xử lý.
4. Quản lý teardown, hủy subscription và chuyển Observable thành Signals trong Angular.
5. Kiểm thử thứ tự, thời gian, hủy yêu cầu cũ bằng test đồng bộ hoặc thời gian ảo.

## 1. Observable phát giá trị như thế nào?

Một Observable truyền thông báo cho observer qua ba kênh:

| Thông báo | Ý nghĩa | Sau đó nguồn còn phát gì? |
| --- | --- | --- |
| `next(value)` | Gửi một giá trị mới, có thể gửi nhiều lần | Có thể phát tiếp `next` |
| `error(error)` | Báo lỗi kết thúc luồng | Không phát tiếp `next/complete` |
| `complete()` | Kết thúc luồng thành công | Không phát tiếp `next/error` |

Theo hợp đồng Observable, một subscription chỉ có thể nhận một thông báo kết thúc `error` hoặc `complete`. **Unsubscribe** chủ động dừng quan sát và thực hiện logic dọn dẹp, nhưng tự nó **không đồng nghĩa** với nhận `complete()`.

Một cách nhìn chính xác là:

1. **Tạo mô tả nguồn:** `const source$ = of(1, 2);`. Lúc này mới có một Observable.
2. **Đăng ký:** `source$.subscribe(observer)`. Với nguồn cold, thao tác này thường khởi chạy producer.
3. **Phát thông báo:** producer hoặc operator gọi `next/error/complete`. Các lời gọi có thể diễn ra ngay trong `subscribe` hoặc ở lượt thực thi sau.
4. **Kết thúc/dọn dẹp:** subscription complete, error hoặc bị unsubscribe; teardown giải phóng tài nguyên mà nó sở hữu.

`subscribe()` trả về một đối tượng `Subscription`. Nó không trả về trực tiếp giá trị dữ liệu như một hàm thông thường và cũng không trả một Promise để có thể `await subscribe()`. Với nguồn bất đồng bộ, callback `next` sẽ xảy ra sau khi `subscribe()` trả về; với nguồn đồng bộ, callback có thể đã chạy trước thời điểm đó.

## 2. Observable đồng bộ: `next` xảy ra trước khi `subscribe` trả về

### 2.1. Ví dụ cơ bản với `of`

~~~ts
import { of } from 'rxjs';

console.log('1. Trước subscribe');

of('Angular', 'RxJS').subscribe({
  next: value => console.log('next:', value),
  complete: () => console.log('complete')
});

console.log('2. Sau subscribe');
~~~

Kết quả theo đúng thứ tự:

~~~text
1. Trước subscribe
next: Angular
next: RxJS
complete
2. Sau subscribe
~~~

`of('Angular', 'RxJS')` phát tuần tự và hoàn tất **ngay trong lần đăng ký**. Đây là cách nguồn RxJS thông dụng hoạt động khi không có scheduler hoặc operator chuyển thời điểm phát. Các ví dụ tương tự:

~~~ts
import { from, Observable } from 'rxjs';

// Mảng và iterable được duyệt đồng bộ mặc định.
from([10, 20]).subscribe(value => console.log(value)); // 10, 20

// Observable tự tạo cũng có thể phát đồng bộ.
const immediate$ = new Observable<number>(subscriber => {
  subscriber.next(1);
  subscriber.next(2);
  subscriber.complete();
});

immediate$.subscribe(value => console.log(value)); // 1, 2
~~~

`subscribe` gọi hàm producer của `new Observable(...)`; các lệnh `next` ở đây là lời gọi hàm trực tiếp. Không có hàng đợi timer hay Promise nên không có lý do phải đợi.

### 2.2. Ảnh hưởng của tính đồng bộ

Sự đồng bộ rất hữu ích cho các giá trị có sẵn như cấu hình, bộ lọc và dữ liệu cache. Tuy vậy, nó có hai hệ quả cần chú ý:

- **Callback có thể chạy trước khi biến nhận `Subscription` được gán.** Tránh tự gọi `unsubscribe()` trong callback với giả định biến subscription đã được khởi tạo; dùng operator như `take(1)` để lấy giá trị đầu rồi tự kết thúc.
- **Tính toán nặng làm nghẽn luồng thực thi hiện tại.** Ví dụ `from(veryLargeArray)` kết hợp `map` tốn CPU vẫn có thể chặn giao diện. Observable không tự chuyển công việc sang một luồng nền.

~~~ts
import { of, take } from 'rxjs';

// Không phải quản lý biến subscription bên trong callback next.
of(10, 20, 30).pipe(take(1)).subscribe({
  next: value => console.log(value), // 10
  complete: () => console.log('Xong')
});
~~~

## 3. Observable bất đồng bộ: nguồn phát sau khi đã đăng ký

### 3.1. Ví dụ với `timer`

~~~ts
import { timer } from 'rxjs';

console.log('1. Trước subscribe');

timer(0).subscribe({
  next: value => console.log('3. next:', value),
  complete: () => console.log('4. complete')
});

console.log('2. Sau subscribe');
~~~

Kết quả:

~~~text
1. Trước subscribe
2. Sau subscribe
3. next: 0
4. complete
~~~

`timer(0)` vẫn **bất đồng bộ** dù thời gian chờ bằng 0: việc phát giá trị được lên lịch cho lượt xử lý sau. Với `interval(1000)`, nguồn phát số tăng dần theo chu kỳ một giây cho đến khi bị unsubscribe (mặc định không tự complete).

### 3.2. Ví dụ với Promise

~~~ts
import { from } from 'rxjs';

console.log('1. Trước subscribe');
from(Promise.resolve('Dữ liệu sẵn sàng')).subscribe(value => {
  console.log('3. next:', value);
});
console.log('2. Sau subscribe');
~~~

`from(Promise.resolve(...))` phát giá trị khi Promise đã được xử lý qua hàng đợi **microtask**, nên thứ tự vẫn là `1 → 2 → 3`. Điều này khác `from([1, 2])`, vốn phát đồng bộ.

**Điểm dễ nhầm:** `from(promise)` chuyển cách **quan sát kết quả** của Promise thành Observable; nó không biến Promise thành một tác vụ hủy được. Hủy subscription có thể ngăn observer nhận thông báo, nhưng không tự dừng công việc đã bắt đầu bên trong Promise.

### 3.3. Nguồn sự kiện và HTTP

~~~ts
import { fromEvent, timer } from 'rxjs';

const clicks$ = fromEvent<MouseEvent>(document, 'click');
const subscription = clicks$.subscribe(() => {
  console.log('Người dùng vừa nhấp');
});

// Khi nơi sở hữu listener bị hủy:
// subscription.unsubscribe();

timer(500).subscribe(() => console.log('Sau khoảng 500 ms'));
~~~

Đăng ký `fromEvent` **gắn listener ngay** nhưng thông báo `next` chỉ có khi event thực sự được phát. Callback của sự kiện chạy khi nền tảng gọi handler; việc đăng ký và việc nhận event là hai thời điểm khác nhau.

Trong Angular, `HttpClient.get<T>()` trả về Observable; dữ liệu HTTP trong ứng dụng thực thường đến **bất đồng bộ**. Tạo Observable HTTP chưa nhất thiết gửi request: request của `HttpClient` thường bắt đầu khi có subscription. Trong test có thể mô phỏng hoặc kiểm soát việc phát, vì thế đừng dùng kiểu dữ liệu `Observable<T>` để suy ra thời điểm trả kết quả.

### 3.4. Một luồng có thể vừa đồng bộ vừa bất đồng bộ

~~~ts
import { concat, map, of, timer } from 'rxjs';

console.log('A. Trước subscribe');

concat(
  of('Dữ liệu cache'),
  timer(0).pipe(map(() => 'Dữ liệu làm mới'))
).subscribe(value => console.log('next:', value));

console.log('B. Sau subscribe');
~~~

Thứ tự:

~~~text
A. Trước subscribe
next: Dữ liệu cache
B. Sau subscribe
next: Dữ liệu làm mới
~~~

Phần cache phát đồng bộ, phần làm mới phát bất đồng bộ. Vì vậy hãy xét **thời điểm của từng thông báo trên toàn pipeline**, không gắn nhãn vĩnh viễn cho mọi Observable.

## 4. Phân biệt tính đồng bộ với các khái niệm dễ nhầm

### 4.1. Đồng bộ/bất đồng bộ khác với cold/hot

**Đồng bộ/bất đồng bộ** trả lời: *Sau khi đăng ký, thông báo đến lúc nào?*  
**Cold/hot** trả lời: *Producer được tạo riêng theo từng subscription hay đã tồn tại/chia sẻ độc lập với người đăng ký?*

| Nguồn ví dụ | Kiểu chia sẻ producer thường gặp | Thời điểm gửi `next` |
| --- | --- | --- |
| `of(1, 2)` | Cold; mỗi subscription thực thi chuỗi riêng | Đồng bộ |
| `timer(1000)` | Cold; mỗi subscription đặt lịch riêng | Bất đồng bộ |
| `fromEvent(button, 'click')` | Mỗi subscription gắn listener riêng vào nguồn event bên ngoài | Event xảy ra sau khi đăng ký |
| `Subject.next(value)` | Multicast đến các observer đang đăng ký | Đồng bộ tại thời điểm gọi `next` nếu không qua scheduler |
| `BehaviorSubject` | Multicast, lưu giá trị hiện tại | Phát giá trị hiện tại ngay khi subscribe, các lần `next` tiếp theo thường đồng bộ |
| `shareReplay(...)` | Chia sẻ subscription nguồn và phát lại cache | Giá trị replay có thể đồng bộ ngay cả khi nguồn gốc là HTTP bất đồng bộ |

`Subject` không phải “Observable bất đồng bộ”: khi gọi `subject.next('X')`, các observer hiện tại thông thường được gọi **ngay trong lời gọi đó**. Ngược lại, một Observable cold như `timer` lại phát bất đồng bộ.

~~~ts
import { BehaviorSubject } from 'rxjs';

const status$ = new BehaviorSubject('idle');

status$.subscribe(value => console.log('A:', value)); // A: idle ngay lập tức
status$.next('loading'); // A: loading ngay khi gọi next

status$.subscribe(value => console.log('B:', value)); // B: loading ngay
~~~

### 4.2. Lười thực thi không đồng nghĩa với bất đồng bộ

Đối với nhiều nguồn **cold**, khai báo Observable chưa làm producer chạy; đến khi `subscribe` thì mới chạy. Nhưng khi chạy, producer vẫn có thể phát **đồng bộ**:

~~~ts
import { defer, from, Observable } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('Producer đang chạy');
  subscriber.next(42);
  subscriber.complete();
});

console.log('Đã tạo Observable');
source$.subscribe(value => console.log('Nhận:', value));
// "Đã tạo Observable" → "Producer đang chạy" → "Nhận: 42"
~~~

Một Promise thông thường có hành vi khác: **executor bắt đầu ngay khi tạo Promise**, trước khi chuyển sang Observable.

~~~ts
const task = new Promise<number>(resolve => {
  console.log('Executor bắt đầu ngay');
  resolve(42);
});

const result$ = from(task);  // Observable quan sát Promise đã tạo
result$.subscribe(value => console.log('next:', value)); // bất đồng bộ
~~~

Khi cần chỉ tạo Promise ở thời điểm subscription, bọc bằng `defer`:

~~~ts
const lazyResult$ = defer(() => from(loadData()));

function loadData(): Promise<string> {
  console.log('Bắt đầu tác vụ khi có người đăng ký');
  return Promise.resolve('OK');
}

lazyResult$.subscribe(console.log);
~~~

Mỗi lần đăng ký `lazyResult$` sẽ gọi `loadData()` mới. Giá trị Promise hoàn tất vẫn được gửi bất đồng bộ. `defer` giải quyết **thời điểm bắt đầu tác vụ**, không tự thêm khả năng hủy tác vụ.

## 5. Scheduler và toán tử có thể thay đổi thời điểm xử lý

RxJS dùng các **scheduler** để lên lịch công việc. Có thể hình dung scheduler quyết định **khi nào** một tác vụ trong pipeline được thực thi. Một vài scheduler thường gặp:

| Scheduler | Tính chất thường gặp | Tình huống |
| --- | --- | --- |
| `queueScheduler` | Xử lý đồng bộ theo hàng đợi; hữu ích để tuần tự hóa tác vụ lồng nhau | Điều phối việc đồng bộ theo thứ tự |
| `asapScheduler` | Hoãn đến lượt microtask hoặc cơ chế tương đương của môi trường | Đưa xử lý ra sau code đồng bộ hiện tại |
| `asyncScheduler` | Lên lịch bất đồng bộ qua cơ chế timer | Timer, trì hoãn, `debounceTime` |
| `animationFrameScheduler` | Lên lịch gần vòng vẽ khung hình của trình duyệt | Đo/điều phối cập nhật giao diện theo frame |

Không nên phụ thuộc tuyệt đối vào thứ tự giữa nhiều cơ chế scheduling khác nhau hoặc chi tiết implementation của trình duyệt khi không có hợp đồng bảo đảm. Đối với kiểm thử, dùng thời gian ảo/giả lập thay vì đoán thời điểm timer thực.

### 5.1. `observeOn` và `subscribeOn` không giống nhau

- `observeOn(scheduler)` lên lịch **thông báo gửi đến observer phía sau operator**. Producer phía trước nó vẫn có thể chạy đồng bộ.
- `subscribeOn(scheduler)` lên lịch **việc đăng ký lên nguồn**. Với nguồn cold, thao tác này có thể dời cả lúc producer bắt đầu chạy.

~~~ts
import {
  Observable, asyncScheduler, observeOn, subscribeOn
} from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('producer');
  subscriber.next(1);
  subscriber.complete();
});

console.log('A. observeOn');
source$.pipe(observeOn(asyncScheduler)).subscribe(value => {
  console.log('observer:', value);
});
console.log('sau subscribe A');

// Producer chạy ngay; "observer: 1" đến sau "sau subscribe A".

console.log('B. subscribeOn');
source$.pipe(subscribeOn(asyncScheduler)).subscribe(value => {
  console.log('observer:', value);
});
console.log('sau subscribe B');

// "sau subscribe B" xuất hiện trước khi producer của B được chạy.
~~~

`observeOn` chỉ dời thông báo **sau** nó; nó không làm công việc nặng trong producer tự động chạy nền. `subscribeOn` cũng không biến JavaScript chạy CPU thành đa luồng: khi công việc được lên lịch bắt đầu, nó vẫn chiếm luồng thực thi tương ứng.

Nếu nguồn hot phát sự kiện trong khoảng chờ trước khi việc đăng ký do `subscribeOn` diễn ra, sự kiện ấy có thể bị bỏ lỡ. Với event streams, việc trì hoãn đăng ký phải là quyết định có chủ đích.

### 5.2. Operator biến nguồn đồng bộ thành thông báo bất đồng bộ

~~~ts
import { asyncScheduler, observeOn, of } from 'rxjs';

console.log('trước');

of(1, 2).pipe(
  observeOn(asyncScheduler)
).subscribe(value => console.log('next:', value));

console.log('sau');
// "trước" → "sau" → "next: 1" → "next: 2"
~~~

Các operator liên quan thời gian như `delay`, `debounceTime`, `throttleTime`, `auditTime`, `timer` có thể tạo ranh giới scheduling, nhưng chi tiết của mỗi operator khác nhau. Ví dụ `startWith('loading')` thường phát đồng bộ **tại vị trí đặt nó**, còn `debounceTime(300)` làm giá trị sau operator chờ đến khi không nhận thêm giá trị trong 300 ms.

### 5.3. Vì sao thứ tự operator quyết định hành vi?

Xét hai pipeline dùng cùng nguồn `query$`:

~~~ts
import { debounceTime, switchMap, timer } from 'rxjs';

// A: HTTP cũ còn được theo dõi trong thời gian chờ debounce.
const resultsA$ = query$.pipe(
  debounceTime(300),
  switchMap(query => searchApi(query))
);

// B: từ khóa mới làm switchMap hủy ngay inner timer/HTTP cũ.
const resultsB$ = query$.pipe(
  switchMap(query => timer(300).pipe(
    switchMap(() => searchApi(query))
  ))
);
~~~

Trong cả hai trường hợp, một request mới chỉ bắt đầu khi thời gian chờ phù hợp kết thúc. Nhưng với **A**, việc hủy request cũ xảy ra sau khi từ khóa mới đi qua `debounceTime`; với **B**, việc hủy xảy ra ngay khi `query$` phát giá trị mới. Chọn hành vi theo yêu cầu dữ liệu cũ có còn được hiển thị/xử lý trong lúc người dùng gõ tiếp hay không.

Ví dụ trên giả định `query$` là Observable chuỗi từ khóa và `searchApi(query)` là hàm trả Observable kết quả HTTP. Chúng là ký hiệu minh họa cho hai pipeline tương đương về đầu vào.

## 6. Dọn dẹp và hủy khi nguồn còn đang chạy

### 6.1. Teardown của Observable bất đồng bộ

Hàm producer được truyền cho `new Observable` có thể trả về một hàm **teardown**, RxJS gọi khi subscription bị hủy hoặc kết thúc:

~~~ts
import { Observable } from 'rxjs';

const counter$ = new Observable<number>(subscriber => {
  let count = 0;
  const timerId = setInterval(() => {
    subscriber.next(++count);
  }, 1000);

  // Teardown: dừng tài nguyên đang tạo giá trị.
  return () => {
    clearInterval(timerId);
    console.log('Đã dừng bộ đếm');
  };
});

const subscription = counter$.subscribe(value => console.log(value));

setTimeout(() => {
  subscription.unsubscribe();
}, 2500);
~~~

Với ví dụ trên, trong môi trường chạy timer bình thường sẽ thấy khoảng hai giá trị, sau đó teardown dọn interval. `unsubscribe()` không kích hoạt callback `complete`, nhưng sẽ chạy teardown. Nếu gọi `unsubscribe` trước khi timer đầu tiên đến hạn, observer không nhận giá trị nào.

Teardown cũng chạy khi producer hoàn thành hoặc báo lỗi. Đối với Observable đã `complete()` đồng bộ ngay khi đăng ký, việc dọn dẹp cũng có thể hoàn thành trước khi câu lệnh sau `subscribe()` được thực thi.

### 6.2. Hủy quan sát khác với hủy công việc

| Nguồn | Unsubscribe có tác dụng gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| `timer`/`interval` | Hủy tác vụ đã đặt lịch, dọn timer | Không có thông báo `complete` tự phát cho observer |
| `fromEvent` | Gỡ listener gắn bởi subscription | Không thể “hoàn tác” một event đã xử lý |
| `from(Promise)` | Ngừng chuyển kết quả đến observer đã hủy | Không tự hủy Promise hoặc API đang thực thi bên dưới |
| Angular `HttpClient` | Thường hủy request đang chờ ở client | Server có thể đã bắt đầu xử lý; hủy theo dõi không đồng nghĩa rollback |
| `of(...)` đã phát đồng bộ và complete | Subscription đã đóng khi `subscribe` trả về | Không thể “hủy ngược” những `next` đã gửi |

Với Promise cần khả năng dừng tác vụ, API bên dưới phải cung cấp cơ chế riêng như `AbortController`, và teardown của Observable phải gọi cơ chế đó. Không chỉ đặt `unsubscribe()` rồi mặc định rằng network hoặc tính toán đã bị hủy.

### 6.3. Hủy nguồn cũ khi có đầu vào mới

`switchMap` dùng phổ biến cho tìm kiếm: khi nguồn phát từ khóa mới, subscription của luồng tìm kiếm trước bị hủy. Nếu inner là HTTP Observable có teardown thích hợp, request cũ cũng được hủy ở client.

Ngược lại, hành vi “bỏ cái cũ” thường không đúng với mọi thao tác ghi:

| Operator | Việc mới đến khi inner cũ chưa kết thúc | Trường hợp phù hợp |
| --- | --- | --- |
| `switchMap` | Hủy theo dõi inner cũ và chuyển sang inner mới | Tìm kiếm, chọn ID để xem chi tiết |
| `concatMap` | Xếp hàng và làm lần lượt | Gửi các bản cập nhật phải giữ thứ tự |
| `mergeMap` | Cho phép chạy đồng thời | Lấy nhiều tài nguyên độc lập |
| `exhaustMap` | Bỏ qua yêu cầu mới cho đến khi inner hiện tại kết thúc | Chống gửi form nhiều lần trong lúc submit |

Thao tác thanh toán không nên chỉ dựa vào unsubscribe để chống giao dịch trùng; phía server vẫn cần idempotency và quy tắc giao dịch phù hợp.

## 7. Liên hệ Angular: Signals, template và HTTP

### 7.1. `toSignal` cần biết giá trị đầu tiên có đến đồng bộ không

`toSignal(source$)` **đăng ký nguồn ngay khi được tạo** trong ngữ cảnh injection phù hợp, sau đó cung cấp **giá trị mới nhất** cho Angular dưới dạng Signal. Nếu nguồn chưa phát, ứng dụng cần chính sách giá trị ban đầu.

~~~ts
import { Component } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { of, timer } from 'rxjs';

@Component({
  selector: 'app-observable-timing',
  standalone: true,
  template: `
    <p>Đồng bộ: {{ syncValue() }}</p>
    <p>Bất đồng bộ: {{ asyncValue() }}</p>
  `
})
export class ObservableTimingComponent {
  // of() phát ngay khi toSignal đăng ký, nên bảo đảm có giá trị.
  readonly syncValue = toSignal(of('Sẵn sàng'), {
    requireSync: true
  });

  // timer(0) chưa phát ở thời điểm đăng ký.
  readonly asyncValue = toSignal(timer(0), {
    initialValue: -1
  });
}
~~~

Ban đầu template đọc `syncValue()` là `'Sẵn sàng'` và `asyncValue()` là `-1`. Sau lượt timer, `asyncValue()` trở thành `0`.

- `requireSync: true` chỉ hợp lệ nếu nguồn **đảm bảo phát ít nhất một giá trị đồng bộ khi subscribe** (ví dụ nguồn `of(...)` không bị operator dời thời điểm, hoặc `BehaviorSubject` đang hoạt động). Nếu không có giá trị đồng bộ, `toSignal` báo lỗi khi tạo.
- `initialValue` cung cấp giá trị để đọc trong lúc chờ nguồn bất đồng bộ. Nếu không truyền `initialValue` và không có `requireSync`, Signal có thể trả về `undefined` trước thông báo đầu tiên.
- Khi nguồn Observable có lỗi mà không được xử lý, việc đọc Signal cũng có thể phát sinh lỗi. Hãy thiết kế state `loading/error/success` và dùng `catchError` ở ranh giới thích hợp.
- `toSignal` mặc định dọn subscription khi nơi sở hữu injection context bị hủy; đừng tạo lại nhiều `toSignal` cho cùng nguồn trong mỗi lần render.

**Lưu ý:** một Observable từng phát đồng bộ trong vài trường hợp không đủ điều kiện cho `requireSync: true` nếu ở trường hợp khác nó chờ HTTP/timer. Điều kiện là **bảo đảm ngay lần đăng ký**, không phải “thường rất nhanh”.

### 7.2. Ví dụ tìm kiếm: sự kiện input đồng bộ, dữ liệu HTTP bất đồng bộ

Màn hình sau có input `FormControl`, Observable `valueChanges`, timer chờ người dùng ngừng nhập và request HTTP. State trong template là Signal:

~~~ts
import { HttpClient } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap, timer
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

interface SearchState {
  status: 'idle' | 'loading' | 'success' | 'error';
  items: Product[];
  error?: string;
}

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="query" aria-label="Tìm sản phẩm" />
    @if (state().status === 'loading') {
      <p>Đang tìm kiếm...</p>
    }
    @if (state().status === 'error') {
      <p role="alert">{{ state().error }}</p>
    }
    @if (state().status === 'success') {
      @for (product of state().items; track product.id) {
        <p>{{ product.name }}</p>
      } @empty {
        <p>Không có sản phẩm phù hợp.</p>
      }
    }
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = new FormControl('', { nonNullable: true });

  readonly state = toSignal(
    this.query.valueChanges.pipe(
      startWith(this.query.value),
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<SearchState>({ status: 'idle', items: [] });
        }

        // Từ khóa mới hủy ngay cả timer hoặc HTTP của từ khóa cũ.
        return timer(300).pipe(
          switchMap(() => this.http.get<Product[]>('/api/products', {
            params: { q: query }
          })),
          map(items => ({
            status: 'success', items
          }) as SearchState),
          startWith({
            status: 'loading', items: []
          } as SearchState),
          catchError(() => of<SearchState>({
            status: 'error',
            items: [],
            error: 'Không tải được kết quả.'
          }))
        );
      })
    ),
    { initialValue: { status: 'idle', items: [] } as SearchState }
  );
}
~~~

Ví dụ giả định ứng dụng đã cấu hình `HttpClient` (chẳng hạn qua `provideHttpClient()`) và endpoint `/api/products` trả về mảng sản phẩm đúng cấu trúc.

**Đọc đúng trình tự:**

1. `startWith(this.query.value)` cung cấp giá trị đầu ngay lúc `toSignal` đăng ký. Với input ban đầu rỗng, nhánh `of(idle)` có thể phát **đồng bộ**.
2. Khi người dùng nhập, `valueChanges` thường phát ngay trong lúc control cập nhật. `switchMap` ngoài hủy inner cũ ở thời điểm đó.
3. `startWith(loading)` trong inner phát state “đang tìm” đồng bộ đối với từ khóa mới, nhưng `timer(300)` trì hoãn việc gửi HTTP.
4. HTTP trả dữ liệu hoặc lỗi **sau đó**; `map` cập nhật success, `catchError` nằm trong inner để sự kiện nhập lần tiếp theo vẫn còn được xử lý.
5. `toSignal` giúp template đọc state và tự quản lý subscription theo vòng đời component. Cùng một pipeline chứa cả thông báo đồng bộ (idle/loading) và bất đồng bộ (success/error).

Nếu yêu cầu giao diện là không hiển thị loading trong khoảng chờ 300 ms, có thể chuyển `startWith(loading)` vào vị trí sau timer, hoặc thiết kế thêm state `debouncing`. Vị trí operator quyết định thời điểm giao diện đổi trạng thái.

### 7.3. Khi nào dùng `AsyncPipe` hoặc `takeUntilDestroyed`?

- **`AsyncPipe`:** template cần trực tiếp một Observable (danh sách, bộ đếm, route data); pipe tự subscribe và unsubscribe khi view bị hủy hoặc nguồn đổi.
- **`toSignal`:** template và logic component muốn đọc giá trị mới nhất qua Signal, kết hợp `computed` và template signal.
- **`takeUntilDestroyed`:** phải gọi `subscribe` thủ công để thực hiện side effect, cần gắn subscription với vòng đời component/service.

~~~ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({
  selector: 'app-heartbeat',
  standalone: true,
  template: '<p>Đang theo dõi heartbeat.</p>'
})
export class HeartbeatComponent {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    interval(1000)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(n => console.log('heartbeat', n));
  }
}
~~~

Khi component bị hủy, `takeUntilDestroyed` kết thúc việc quan sát và dọn timer của `interval`. Trong code thực tế, một UI đơn thuần hiển thị bộ đếm thường sẽ dùng `AsyncPipe` hoặc `toSignal`; ví dụ subscribe thủ công ở đây chỉ để minh họa vòng đời của side effect.

### 7.4. NgRx cũng phụ thuộc vào hành vi thời gian của Observable

Trong NgRx Store/Effects, Observable của action, selector và HTTP có thể đi qua nhiều operator. Một reducer nên là hàm thuần biến `(state, action)` thành state mới; Effects dùng luồng action kết hợp I/O bất đồng bộ. Việc dispatch một action **không bảo đảm HTTP đã hoàn thành** khi hàm dispatch trả về. Tests cần tách:

- **Reducer/selector:** kiểm tra kết quả chuyển state theo đầu vào xác định, không cần đợi HTTP.
- **Effect:** kiểm tra action đầu vào, kết quả success/error và lựa chọn `switchMap`, `concatMap`, `mergeMap` hoặc `exhaustMap`.
- **Component:** kiểm tra trạng thái quan sát được sau khi nguồn bất đồng bộ phát, cùng hành vi dọn dẹp khi route/component bị hủy.

Điều cốt lõi là phân biệt **nguồn state đồng bộ đang được đọc** với **một tác vụ chưa hoàn thành**, dù cả hai được biểu diễn thông qua Observable trong cùng ứng dụng.

## 8. Kiểm thử Observable đồng bộ và bất đồng bộ

### 8.1. Nguồn đồng bộ: assert thứ tự ngay trong một lần gọi

Với `of(...)` không có scheduler, kiểm thử không cần đồng hồ giả:

~~~ts
import { of } from 'rxjs';

it('phát và complete trước khi subscribe trả về', () => {
  const events: string[] = [];

  events.push('before');
  of('A', 'B').subscribe({
    next: value => events.push(value),
    complete: () => events.push('complete')
  });
  events.push('after');

  expect(events).toEqual([
    'before', 'A', 'B', 'complete', 'after'
  ]);
});
~~~

Đây là test đồng bộ thực sự: phép assert chạy ngay sau `subscribe()`. Nếu source đổi sang `timer`, `from(Promise)` hoặc operator có scheduler bất đồng bộ, cùng kỳ vọng sẽ không còn đúng.

### 8.2. Luồng theo thời gian: `TestScheduler` và marble

`TestScheduler` của RxJS dùng **thời gian ảo** để mô phỏng các thông báo đến ở những mốc khác nhau. Marble syntax là cách biểu diễn thời điểm:

- `-`: một đơn vị thời gian ảo.
- `a`, `b`, `x`: thông báo `next`, giá trị ánh xạ ở object kế bên.
- `|`: thông báo `complete`.
- `#`: thông báo `error`.
- `^`, `!`: thời điểm subscription bắt đầu và kết thúc trong biểu đồ subscription.

Ví dụ: hai từ khóa đến gần nhau; từ khóa thứ nhất trả kết quả sau thời điểm từ khóa thứ hai xuất hiện. `switchMap` phải hủy inner thứ nhất.

~~~ts
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs';

it('hủy luồng cũ khi từ khóa mới xuất hiện', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const queries$ = hot('a--b------|', {
      a: 'an',
      b: 'angular'
    });

    const oldResult$ = cold('----x|', { x: 'cũ' });
    const newResult$ = cold('----x|', { x: 'mới' });

    const result$ = queries$.pipe(
      switchMap(query =>
        query === 'an' ? oldResult$ : newResult$
      )
    );

    expectObservable(result$).toBe('-------x--|', {
      x: 'mới'
    });
    expectSubscriptions(oldResult$.subscriptions).toBe('^--!');
    expectSubscriptions(newResult$.subscriptions).toBe('---^----!');
  });
});
~~~

Diễn giải các mốc:

1. Ở mốc 0, query `a` bắt đầu inner cũ; lẽ ra inner này phát `x` ở mốc 4.
2. Ở mốc 3, query `b` xuất hiện, `switchMap` unsubscribe inner cũ **trước mốc 4**.
3. Inner mới phát `x` ở mốc 7, kết thúc ở mốc 8.
4. Nguồn queries hoàn tất ở mốc 10; kết quả chỉ có một `next('mới')` ở mốc 7 và `complete` ở mốc 10.

Test xác minh cả **kết quả nhìn thấy** lẫn **thời điểm hủy subscription**. Vì dùng thời gian ảo, không có độ trễ 300 ms ngoài đời, không phụ thuộc tải máy và không cần đợi request mạng.

Với timer/debounce trong pipeline, dùng scheduler được `TestScheduler.run` điều khiển để kiểm tra các mốc thời gian. Với HTTP thật trong Angular, nên kiểm thử thêm tại lớp service/component: cấu hình `provideHttpClient()` và `provideHttpClientTesting()`, dùng `HttpTestingController` để quan sát request, trả response có kiểm soát và xác minh yêu cầu cũ bị hủy. Một test marble tự nó không chứng minh server đã ngừng xử lý request.

### 8.3. Ma trận kiểm thử cần có

| Hành vi | Cần kiểm tra | Cách kiểm tra gợi ý |
| --- | --- | --- |
| `of`/`from(array)` | `next` và `complete` trước lệnh sau subscribe | Assert thứ tự trong một test đồng bộ |
| `timer(0)` | Callback không chạy trước lệnh tiếp theo | TestScheduler hoặc đồng hồ giả |
| `from(Promise)` | Observer nhận giá trị ở lượt microtask sau | Promise test; dùng `await`/flush microtasks đúng công cụ |
| `BehaviorSubject` | Subscriber mới nhận giá trị hiện tại ngay | Unit test không scheduler |
| `switchMap` | Inner cũ được unsubscribe trước khi có kết quả | TestScheduler với `expectSubscriptions` |
| HTTP trong Angular | Request bị cancel, lỗi được chuyển thành state | `HttpTestingController` + kiểm tra state template |
| Hủy component | Không nhận thông báo mới sau khi destroy | Component integration + fake source/spy teardown |
| `toSignal(requireSync: true)` | Source chắc chắn phát giá trị ngay khi subscribe | Test source đồng bộ; thử nguồn không bảo đảm và kiểm tra lỗi |

**Không dùng `setTimeout` thực để “chờ cho chắc” trong unit test.** Các ca kiểm thử theo thời gian phải điều khiển được thời gian và kết quả; nếu phụ thuộc event loop thật, test sẽ dễ chập chờn.

## 9. Những lỗi dễ mắc khi suy luận thời gian

1. **Cho rằng `subscribe()` luôn bất đồng bộ.** Với `of`, mảng hoặc producer gọi `next` trực tiếp, observer có thể chạy ngay trước khi câu lệnh tiếp theo được thực thi.
2. **Cho rằng `Observable<T>` luôn phát ít nhất một giá trị.** `NEVER` không phát cũng không kết thúc; `EMPTY` complete ngay mà không phát; một HTTP có thể lỗi trước khi có dữ liệu. Không dùng `toSignal(requireSync: true)` nếu không bảo đảm có `next` đồng bộ.
3. **Nhầm Promise lazy với Observable lazy.** Promise bắt đầu ngay khi được tạo; `from(promise)` không đổi tính chất đó. Dùng `defer` nếu cần tạo Promise riêng cho từng lần subscribe.
4. **Nghĩ rằng unsubscribe sẽ rollback server.** Unsubscribe thường chỉ dừng subscription hoặc hủy request ở client; server có thể vẫn hoàn thành thao tác.
5. **Đặt `catchError` ở ngoài nguồn sự kiện dài hạn.** Nếu luồng ngoài bị thay bằng `of(errorState)` rồi complete, những lần tìm kiếm tiếp theo có thể không còn được xử lý. Với trường hợp tìm kiếm, thường đặt `catchError` trong inner HTTP.
6. **Quên logic teardown.** `fromEvent`, `interval`, WebSocket hoặc custom Observable có thể tiếp tục giữ tài nguyên nếu chủ sở hữu không dọn subscription.
7. **Nhầm hot/cold với sync/async.** `BehaviorSubject` có thể phát ngay; `timer` cold nhưng bất đồng bộ. `shareReplay` có thể đồng bộ phát giá trị cache từng đến từ HTTP bất đồng bộ.
8. **Dời callback nhưng tưởng dời CPU work.** `observeOn(asyncScheduler)` không làm producer phía trước thành công việc đa luồng; xử lý CPU nặng vẫn cần cách tổ chức riêng.
9. **Dựa vào thứ tự thời gian ngẫu nhiên.** Hai HTTP độc lập không có bảo đảm response đến cùng thứ tự request. Phải dùng toán tử concurrency hoặc logic nhận diện request theo nghiệp vụ.
10. **Đồng nhất Signal với mọi Observable.** Signal luôn cho phép đọc “giá trị hiện tại”; Observable có thể chưa có giá trị, có nhiều giá trị, lỗi hoặc không bao giờ kết thúc. Khi chuyển đổi cần quyết định giá trị đầu, lỗi và cleanup.

### Trường hợp đặc biệt: `firstValueFrom`

`firstValueFrom(source$)` trả một **Promise**. Nó có thể đăng ký và nhận giá trị từ Observable đồng bộ ngay lập tức, nhưng code dùng `await firstValueFrom(...)` vẫn tiếp tục ở lượt xử lý Promise/microtask, không chạy đồng bộ như gọi một hàm trả giá trị thông thường:

~~~ts
import { firstValueFrom, of } from 'rxjs';

console.log('A');
firstValueFrom(of(123)).then(value => console.log('C:', value));
console.log('B');

// A → B → C: 123
~~~

Đồng thời, tránh dùng `firstValueFrom` với một nguồn có thể **không bao giờ phát hoặc complete** mà không có timeout/điều kiện dừng; Promise trả về có thể treo vô hạn.

### Trường hợp đặc biệt: `toObservable` từ Angular Signal

Khi chuyển một Signal sang Observable bằng `toObservable`, Angular dùng cơ chế phản ứng của Signals để phát thay đổi. Giá trị đầu tiên **nếu đã có** có thể được phát đồng bộ cho người đăng ký, còn các thay đổi Signal về sau thường được phát bất đồng bộ sau khi Signal ổn định. Vì vậy đừng mặc định mỗi lần gọi `signal.set(...)` sẽ tạo ngay một lần `next` trước khi `set` trả về.

Điểm này càng cho thấy tính đồng bộ là thuộc tính của **đường đi thông báo thực tế**, không phải tên loại nguồn.

## 10. Bài tập vận dụng và tự đối chiếu

### Bài 1 — Dự đoán thứ tự

Không chạy code ngay. Hãy viết thứ tự log rồi mới thực thi để kiểm tra suy luận:

~~~ts
import { concat, map, of, timer } from 'rxjs';

console.log('A');
concat(
  of('cache'),
  timer(0).pipe(map(() => 'network'))
).subscribe(value => console.log(value));
console.log('B');
~~~

**Câu hỏi:** `A`, `cache`, `network`, `B` xuất hiện theo thứ tự nào? Phần nào đồng bộ, phần nào bất đồng bộ?

### Bài 2 — Dừng nguồn

Giả sử:

~~~ts
import { interval, take } from 'rxjs';

const source$ = interval(1000).pipe(take(5));
const subscription = source$.subscribe({
  next: value => console.log('value', value),
  complete: () => console.log('complete')
});

setTimeout(() => subscription.unsubscribe(), 2500);
~~~

**Câu hỏi:** Trong điều kiện timer chạy bình thường, có bao nhiêu `next` và callback `complete` có chạy không? Điều gì xảy ra nếu bỏ lời gọi unsubscribe?

### Bài 3 — Thiết kế Angular

Màn hình tìm kiếm sản phẩm cần:

- Hiển thị giá trị mặc định ngay khi component được tạo.
- Người dùng gõ từ khóa; sau 300 ms mới gửi HTTP.
- Khi gõ tiếp, kết quả HTTP của từ khóa cũ không được ghi đè kết quả mới.
- Thoát màn hình phải dọn subscription; HTTP lỗi phải cho phép tìm lại.

**Yêu cầu:** chọn cách kết hợp Signal, Observable, toán tử flattening và cleanup; liệt kê bốn ca kiểm thử có thể xác định đúng/sai.

### Đáp án tự đối chiếu

**Bài 1:** `A → cache → B → network`. `of('cache')` phát ngay trong subscription của `concat`, rồi `timer(0)` lên lịch bất đồng bộ.

**Bài 2:** Thông thường nhận giá trị `0` ở khoảng 1 giây và `1` ở khoảng 2 giây; unsubscribe ở khoảng 2,5 giây làm nguồn dừng, **không gọi complete**. Nếu không unsubscribe, `take(5)` cho phép nhận đủ `0, 1, 2, 3, 4` rồi complete sau khoảng 5 giây. Thời gian thực có thể bị trễ bởi event loop; đây là lý do unit test nên điều khiển thời gian.

**Bài 3:** Có thể dùng Signal cho state cần đọc ở template và `toSignal(source$, { initialValue: idleState })`; nguồn query đến từ form hoặc Signal; `switchMap` bao quanh timer/HTTP để hủy việc cũ ngay; `catchError` nằm trong inner để luồng nhập vẫn hoạt động. Trong component, `toSignal` tự quản lý subscription; nếu subscribe thủ công thì dùng `takeUntilDestroyed`. Bốn ca tiêu biểu: có state ban đầu ngay; gõ hai từ khóa liên tục chỉ hiện kết quả mới; lỗi HTTP rồi tìm lại thành công; destroy khi đang chờ timer/HTTP không còn cập nhật state và có teardown.

## 11. Ghi nhớ và checklist áp dụng

| Câu hỏi trước khi dùng Observable | Hành động thiết kế |
| --- | --- |
| Nguồn bắt đầu hoạt động lúc tạo hay lúc subscribe? | Kiểm tra cold/hot, Promise eager, `defer` và side effect |
| Có phát giá trị **ngay** khi subscribe không? | Dự đoán thứ tự callback, `startWith`, `BehaviorSubject`, yêu cầu `toSignal(requireSync)` |
| Có operator/scheduler dời thời điểm phát không? | Xem đúng vị trí `observeOn`, `subscribeOn`, `debounceTime`, `delay`, `timer` |
| Việc cũ có còn hợp lệ khi sự kiện mới đến? | Chọn `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` theo nghiệp vụ |
| Ai sở hữu subscription, ai dọn tài nguyên? | `AsyncPipe`, `toSignal`, `takeUntilDestroyed`, teardown rõ ràng |
| Kiểm thử cần kiểm tra thứ tự hay thời gian? | Test trực tiếp cho nguồn đồng bộ; `TestScheduler`/HTTP testing cho luồng theo thời gian |

**Nguyên tắc chính:** Observable là giao diện cho một luồng thông báo; nó không tự bảo đảm thời điểm phát. Hãy xác định **điểm đăng ký → thời điểm producer hoạt động → thời điểm thông báo đến → lúc teardown** trước khi ghép RxJS với Signals hoặc NgRx. Khi hiểu chính xác trình tự này, người học sẽ tránh được lỗi trạng thái chưa sẵn sàng, race condition, hủy request sai thời điểm và các bài kiểm thử phụ thuộc vào đồng hồ thực.
