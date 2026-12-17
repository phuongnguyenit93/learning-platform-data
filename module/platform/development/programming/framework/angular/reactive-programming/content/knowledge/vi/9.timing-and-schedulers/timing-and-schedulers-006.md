# Phân biệt scheduler với luồng xử lý của hệ điều hành

Trong một ứng dụng Angular, `debounceTime(300)` có thể làm một truy vấn chỉ bắt đầu khi người dùng ngừng gõ; `observeOn(asyncScheduler)` có thể khiến callback Observable chạy sau đoạn mã hiện tại; `animationFrameScheduler` có thể sắp lịch cập nhật gần khung hình trình duyệt. Các tác vụ ấy có điểm chung là **điều phối thời điểm thực thi**, nhưng **không có nghĩa JavaScript đã được chuyển sang một OS thread khác**.

Nếu một callback RxJS cần xử lý hàng trăm nghìn bản ghi trong 500 ms trên main thread, người dùng vẫn có thể thấy giao diện đứng trong 500 ms ấy, cho dù callback được gọi qua Scheduler bất đồng bộ. Để thực sự tách công việc CPU nặng khỏi main thread, browser cung cấp một công cụ khác: **Web Worker**.

Bài thuộc chương **Thời gian và scheduler** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, được xây dựng để tổ chức trạng thái và sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp của bài là **phân biệt Scheduler của RxJS với luồng xử lý do hệ điều hành lập lịch**.

Sau khi học, bạn cần giải thích được:

- Scheduler RxJS quyết định điều gì, event loop JavaScript đảm nhiệm điều gì và OS thread là gì.
- Sự khác nhau giữa `queueScheduler`, `asapScheduler`, `asyncScheduler` và `animationFrameScheduler`.
- Vì sao `observeOn`/`subscribeOn` không tự tạo worker thread.
- Khi nào nên giới hạn tần suất sự kiện, khi nào cần Web Worker và khi nào cần công cụ kiểm thử thời gian ảo.
- Cách các quyết định lập lịch liên hệ với HTTP, Signals, NgRx Effects và vòng đời subscription trong Angular.

## 1. Ba tầng lập lịch cần phân biệt

**Luồng hệ điều hành (OS thread)** là đơn vị thực thi được hệ điều hành lập lịch trên CPU. Các thread khác nhau có thể thực thi xen kẽ hoặc song song trên các lõi CPU thích hợp. Một ứng dụng browser có main thread cho phần lớn mã giao diện và có thể có những thread/ngữ cảnh làm việc khác, chẳng hạn Web Worker.

**JavaScript event loop** điều phối callback của các task, microtask và cơ hội xử lý render trong một ngữ cảnh thực thi JavaScript. Khi một task JavaScript đồng bộ đang chạy trên main thread, callback JavaScript khác trên cùng main thread thường phải chờ task đó nhường quyền. Browser có thể thực hiện mạng và các công việc hệ thống qua những cơ chế nội bộ, nhưng callback của ứng dụng vẫn cần được thực thi đúng ngữ cảnh.

**RxJS Scheduler** là một abstraction để lên lịch các **action hoặc notification** trong quá trình xử lý Observable. Nó có thể chạy đồng bộ, sắp vào đợt xử lý gần nhất, dựa trên timer hoặc khung hình. Việc lựa chọn Scheduler không tự yêu cầu OS cấp thêm CPU thread.

| Tầng | Chủ yếu quyết định | Ví dụ | Có tự tạo OS thread mới không? |
|---|---|---|---|
| OS thread scheduling | Thread nào được CPU thực thi, trong bao lâu | Main thread, worker thread | Thread do OS/runtime quản lý |
| JavaScript event loop | Callback nào được chạy từ các task/microtask | Promise, timer, DOM event | Không vì callback bất đồng bộ |
| RxJS Scheduler | Khi nào RxJS action/notification được thực thi | `queueScheduler`, `asyncScheduler` | **Không** |
| RxJS flattening operator | Có chạy nhiều inner Observable đồng thời không; hủy hay xếp hàng | `switchMap`, `concatMap`, `mergeMap` | **Không** |
| Web Worker API | Chạy mã trong ngữ cảnh JS worker độc lập | `postMessage` | Có ngữ cảnh thực thi khác, thường ở thread riêng |

Các khái niệm dễ nhầm:

- **Bất đồng bộ (asynchronous):** không cần chờ kết quả ngay trong lời gọi hiện tại; callback có thể chạy sau. Bất đồng bộ không đồng nghĩa song song.
- **Concurrency:** nhiều công việc có thể cùng đang chờ hoàn tất, ví dụ hai HTTP request còn pending.
- **Parallelism:** các tính toán thực sự có thể chạy cùng lúc trên nhiều bộ xử lý hoặc ngữ cảnh thực thi.
- **Scheduling:** quyết định thời điểm và thứ tự công việc được phép bắt đầu/thông báo tới consumer.
- **Cancellation:** ngừng subscription hoặc tài nguyên theo cơ chế nguồn; không tự đồng nghĩa hoàn tác nghiệp vụ phía server.

~~~mermaid
flowchart TD
  A["Angular component và RxJS pipeline"] --> B["RxJS Scheduler
  chọn cách lên lịch action"]
  B --> C["Event loop của ngữ cảnh JS
  task / microtask / frame"]
  C --> D["Main thread
  chạy callback JS"]
  D --> E["State / template / DOM"]

  A --> F["Web Worker API
  postMessage"]
  F --> G["Worker JS context
  xử lý CPU riêng"]
  G -->|"message trả kết quả"| C

  D -. "OS sắp lịch thread lên CPU" .-> H["OS scheduler"]
  G -. "OS sắp lịch thread lên CPU" .-> H
~~~

Sơ đồ là mô hình khái niệm: từng browser có thể triển khai chi tiết thread và event loop khác nhau. Điểm cần giữ là **Scheduler RxJS nằm ở lớp điều phối công việc JavaScript**, còn tách thực thi khỏi main thread là quyết định dùng Worker hoặc một hệ thống xử lý khác.

## 2. Scheduler trong RxJS là gì?

Một Scheduler cung cấp cơ chế lên lịch một action theo thời gian hoặc theo hàng đợi riêng. RxJS dùng Scheduler trong những operator cần thời gian, ví dụ `delay`, `debounceTime`, `interval`, và có các toán tử để điều chỉnh thời điểm subscribe hay nhận notification.

~~~typescript
import { asyncScheduler } from 'rxjs';

console.log('A: trước khi lên lịch');

const action = asyncScheduler.schedule(() => {
  console.log('C: callback được thực thi sau');
}, 0);

console.log('B: tiếp tục đoạn đồng bộ');

// Thứ tự thường quan sát: A -> B -> C.
// Nếu action còn chờ và không còn cần nữa:
// action.unsubscribe();
~~~

Callback C được đặt lịch để chạy trong một lượt xử lý bất đồng bộ, không phải trên OS thread mới. Một callback C chứa vòng lặp tính toán nặng vẫn có thể giữ main thread bận.

Cần phân biệt **Observable** và **Scheduler**: Observable quy định nguồn phát dữ liệu và subscription; Scheduler điều chỉnh thời điểm một phần luồng phát hoặc thực thi action. Ví dụ cùng `of(1, 2, 3)` có thể thông báo đồng bộ hoặc được lên lịch delivery xuống downstream:

~~~typescript
import { asyncScheduler, observeOn, of } from 'rxjs';

of(1, 2, 3).subscribe((x) => console.log('sync', x));

of(1, 2, 3).pipe(
  observeOn(asyncScheduler)
).subscribe((x) => console.log('later', x));

console.log('Cuối đoạn đồng bộ');

// "sync" xuất hiện trong lúc subscribe.
// Dòng "Cuối đoạn đồng bộ" đứng trước các dòng "later".
~~~

`observeOn` dời thời điểm **đưa notification tới các toán tử nằm sau nó**. Nó không tự chuyển cả pipeline hay mọi logic upstream sang một thread mới.

## 3. So sánh queue, asap, async và animation frame

| Scheduler | Thời điểm thông thường | Cơ chế môi trường gần nhất | Tình huống thích hợp |
|---|---|---|---|
| `queueScheduler` | Đồng bộ theo queue, với delay bằng 0 | Call stack và hàng đợi action hiện tại | Điều phối các action đồng bộ, tránh đệ quy trực tiếp khó quản lý |
| `asapScheduler` | Bất đồng bộ sớm sau phần đồng bộ hiện tại | Thường tương tự cơ chế microtask | Hoãn delivery trong thời gian ngắn |
| `asyncScheduler` | Bất đồng bộ dựa trên timer | Task/timer của JS runtime | `delay`, `debounceTime`, `interval` |
| `animationFrameScheduler` | Gần lượt animation frame | `requestAnimationFrame` trong browser | Gộp/căn chỉnh cập nhật UI theo khung hình |

Các mô tả trên nói về **ngữ nghĩa quan sát được**. Không nên dựa vào một chi tiết nội bộ của Scheduler ở một phiên bản RxJS để đưa ra bảo đảm tuyệt đối về từng task queue của browser.

### 3.1. queueScheduler thực thi đồng bộ khi có thể

~~~typescript
import { queueScheduler } from 'rxjs';

const log: string[] = [];

queueScheduler.schedule(() => {
  log.push('scheduled');
});

log.push('after schedule');

console.log(log);
// ['scheduled', 'after schedule'].
~~~

Với delay bằng 0 và khi không có một flush khác đang chạy, action được thực hiện ngay. Scheduler có thể tổ chức action thông qua queue, nhưng không giúp một đoạn tính toán đồng bộ dài nhường main thread cho việc render một cách tự động.

### 3.2. asapScheduler dời công việc ra khỏi đoạn đồng bộ

~~~typescript
import { asapScheduler, asyncScheduler } from 'rxjs';

const log: string[] = [];

asapScheduler.schedule(() => log.push('asap'));
asyncScheduler.schedule(() => log.push('async'));
log.push('sync');

// Trong môi trường browser điển hình, thường:
// sync -> asap -> async.
~~~

`asapScheduler` thường dùng cơ chế sắp lịch gần với microtask. Song thứ tự tương đối giữa những callback của nhiều API độc lập, qua những nguồn sự kiện khác nhau, không nên được coi là hợp đồng nghiệp vụ. Tạo quá nhiều microtask liên tiếp cũng có thể giảm cơ hội render.

### 3.3. asyncScheduler dựa trên timer

~~~typescript
import { asyncScheduler } from 'rxjs';

const scheduled = asyncScheduler.schedule(() => {
  console.log('Đã đến lượt thực thi callback');
}, 200);

// Có thể hủy action nếu vẫn đang chờ:
scheduled.unsubscribe();
~~~

Con số 200 biểu thị thời gian yêu cầu trước khi đủ điều kiện chạy, không phải cam kết chính xác đến từng ms. Callback thực tế có thể bị trễ do main thread bận, policy tiết kiệm năng lượng, tab ở nền hoặc các task khác.

### 3.4. animationFrameScheduler gắn với khung hình browser

~~~typescript
import {
  animationFrameScheduler,
  auditTime,
  fromEvent,
  map,
} from 'rxjs';

const target = document.getElementById('drag-target');

if (target) {
  const subscription = fromEvent<PointerEvent>(
    target, 'pointermove'
  ).pipe(
    map((event) => event.clientX),
    auditTime(0, animationFrameScheduler)
  ).subscribe((x) => {
    target.style.transform = 'translateX(' + x + 'px)';
  });

  // Khi component/view không còn dùng:
  // subscription.unsubscribe();
}
~~~

`auditTime(0, animationFrameScheduler)` chọn một giá trị gần cuối của nhóm event trong khoảng chờ theo frame. Điều đó có thể giảm việc cập nhật DOM quá thường xuyên. Tuy nhiên, `animationFrameScheduler` không đưa TypeScript sang GPU hoặc thread khác; callback vẫn cần hoàn tất nhanh để không cản trở frame kế tiếp. Browser có thể giảm hoặc tạm ngừng animation frame khi tab ở nền.

## 4. JavaScript event loop và lý do callback chạy sau

Mô hình tổng quát ở browser:

1. Browser chọn và thực thi một task đủ điều kiện trong một ngữ cảnh JS.
2. Sau khi call stack của task trả quyền, runtime xử lý các microtask đã xếp, kể cả microtask phát sinh trong quá trình xử lý, cho đến khi đạt điểm kiểm tra phù hợp.
3. Browser có thể thực hiện bước render, animation frame và các công việc khác theo lịch trình.
4. Event loop tiếp tục xử lý task khác.

Ví dụ minh họa khác biệt giữa callback Promise và timer:

~~~typescript
console.log('A');

setTimeout(() => console.log('D: timer task'), 0);

Promise.resolve().then(() => {
  console.log('C: promise microtask');
});

console.log('B');

// Trong browser bình thường:
// A -> B -> C -> D.
~~~

`setTimeout(fn, 0)` không có nghĩa gọi `fn` ngay. Nó đăng ký callback timer để callback được xử lý khi đủ điều kiện và event loop có lượt thích hợp. Promise callback thường chạy ở microtask checkpoint sau đoạn đồng bộ hiện tại và trước một timer task tiếp theo.

~~~text
Main thread đang chạy: [ A, tạo timer, tạo Promise callback, B ]
                                                 |
                                                 v
Microtask:                                 [ C ]
                                                 |
                                                 v
Timer task (khi được chọn):               [ D ]
~~~

Browser còn phải quản lý render, sự kiện người dùng, I/O và nhiều loại task khác. Vì vậy không thể dùng sơ đồ đơn giản này để khẳng định mọi nguồn task đều có thứ tự toàn cục cố định.

**Một hiểu lầm quan trọng:** bất đồng bộ không tự tránh block. Nếu callback C hoặc D thực hiện một vòng lặp CPU nặng trong 500 ms trên main thread, UI có thể ngừng phản hồi trong khoảng thời gian đó. Thay đổi cách đặt lịch chỉ dời thời điểm bắt đầu công việc.

## 5. observeOn và subscribeOn: thay đổi vị trí nào?

Hai toán tử dùng Scheduler nhưng can thiệp vào **hai giai đoạn khác nhau**:

- `observeOn(scheduler)` lên lịch việc chuyển `next`/`error`/`complete` tới downstream.
- `subscribeOn(scheduler)` lên lịch **thời điểm bắt đầu subscription** vào upstream Observable.

### observeOn: downstream nhận sau

~~~typescript
import { asyncScheduler, map, observeOn, of } from 'rxjs';

const log: string[] = [];

of(2).pipe(
  map((value) => {
    log.push('upstream map');
    return value * 10;
  }),
  observeOn(asyncScheduler),
  map((value) => {
    log.push('downstream map');
    return value + 1;
  })
).subscribe(() => log.push('observer next'));

log.push('after subscribe');

// Ngay sau subscribe:
// ['upstream map', 'after subscribe'].
// Ở lượt async sau: thêm 'downstream map', 'observer next'.
~~~

Nếu việc tốn CPU nằm ở `map` **trước** `observeOn`, nó vẫn được thực hiện trong lời gọi đồng bộ ban đầu. Nếu nằm **sau**, nó chạy muộn hơn nhưng vẫn trên ngữ cảnh JS của consumer. Cả hai trường hợp không tạo thread mới.

### subscribeOn: dời thời điểm kết nối vào nguồn

~~~typescript
import {
  Observable,
  asyncScheduler,
  subscribeOn,
} from 'rxjs';

const log: string[] = [];

const source$ = new Observable<number>((subscriber) => {
  log.push('source subscribed');
  subscriber.next(42);
  subscriber.complete();
});

source$.pipe(
  subscribeOn(asyncScheduler)
).subscribe(() => log.push('value received'));

log.push('after subscribe');

// Ngay: ['after subscribe'].
// Sau đó: 'source subscribed' và 'value received'.
~~~

Với nguồn cold, `subscribeOn` có thể trì hoãn việc khởi tạo công việc bên trong subscription. Với nguồn hot như `Subject` hay DOM event, việc subscribe muộn có thể khiến consumer **bỏ lỡ sự kiện đã xảy ra trước đó**. Vì vậy không tự thêm `subscribeOn` vào một luồng nghiệp vụ cần nhận đủ event.

## 6. Các toán tử thời gian liên hệ thế nào với Scheduler?

| Toán tử | Thay đổi trong pipeline | Vai trò của lập lịch |
|---|---|---|
| `delay(300)` | Chuyển notification tới downstream muộn hơn | Lên lịch delivery |
| `debounceTime(300)` | Đợi 300 ms yên lặng rồi phát giá trị mới nhất | Dùng thời điểm để quyết định giá trị nào còn hợp lệ |
| `throttleTime(300)` | Giới hạn tần suất theo một cửa sổ | Đo thời gian cửa sổ |
| `auditTime(0, animationFrameScheduler)` | Lấy giá trị gần cuối trong mỗi đợt | Gắn việc phát với frame |
| `interval(1000)` | Phát tick định kỳ | Lập lịch các lượt tick |
| `timeout({ first: 5000 })` | Báo lỗi khi chờ dữ liệu quá lâu | Lập lịch deadline |
| `observeOn(scheduler)` | Dời delivery downstream | Điều phối thông báo |
| `subscribeOn(scheduler)` | Dời thời điểm subscribe upstream | Điều phối khởi động nguồn |

Nhiều toán tử thời gian dùng `asyncScheduler` làm Scheduler mặc định. Tự truyền Scheduler vào có thể hữu ích để kiểm thử với thời gian ảo hoặc để đồng bộ nhịp với khung hình, nhưng không làm công việc chuyển sang một CPU thread khác.

Ví dụ một luồng nhập liệu:

~~~typescript
import {
  Subject,
  debounceTime,
  distinctUntilChanged,
  switchMap,
} from 'rxjs';

// Giả định api.search(query): Observable<Product[]> đã được khai báo.
const query$ = new Subject<string>();

const results$ = query$.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap((query) => api.search(query))
);
~~~

Ở đây `debounceTime` điều tiết **nhịp phát từ khóa**; `switchMap` quyết định **unsubscribe request cũ khi từ khóa mới đến**. Cả hai hoạt động dựa trên hợp đồng RxJS, không tự spawn thread. Vì debounce nằm trước `switchMap`, request cũ chỉ bị hủy khi từ khóa mới đã đi qua cửa sổ debounce.

Với HTTP, việc unsubscribe có thể hủy request đang chờ phía client, nhưng không bảo đảm backend ngừng xử lý lệnh đã nhận. Nếu là nghiệp vụ ghi, vẫn cần cơ chế idempotency và kiểm soát phiên bản theo yêu cầu hệ thống.

## 7. Ví dụ Angular: Signals, RxJS và thời điểm gọi HTTP

Màn hình tìm kiếm sản phẩm cần:

1. Đọc từ khóa người dùng nhập dưới dạng **Signal**.
2. Chuyển từ khóa thành Observable bằng `toObservable`.
3. Giãn nhịp truy vấn với `debounceTime(300)`.
4. Theo dõi request mới nhất bằng `switchMap`.
5. Chuyển kết quả thành trạng thái `idle/loading/success/error` cho template qua `toSignal`.

Ví dụ giả định backend hỗ trợ `GET /api/products?q=...` trả JSON là `Product[]`.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

type SearchState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; items: Product[] }
  | { status: 'error'; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="product-query">Tìm sản phẩm</label>
    <input
      id="product-query"
      type="search"
      [value]="query()"
      (input)="onInput($event)"
    />

    @switch (state().status) {
      @case ('idle') {
        <p>Nhập từ khóa để bắt đầu.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải sản phẩm...</p>
      }
      @case ('success') {
        <p>Đã nhận kết quả tìm kiếm.</p>
      }
      @case ('error') {
        <p role="alert">Không thể tải kết quả.</p>
      }
    }
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = signal('');

  readonly state = toSignal(
    toObservable(this.query).pipe(
      map((value) => value.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap((value) => {
        if (value.length === 0) {
          return of<SearchState>({ status: 'idle' });
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: value },
        }).pipe(
          map((items): SearchState => ({
            status: 'success',
            items,
          })),
          startWith<SearchState>({ status: 'loading' }),
          catchError(() =>
            of<SearchState>({
              status: 'error',
              message: 'Không thể lấy sản phẩm.',
            })
          )
        );
      })
    ),
    { initialValue: { status: 'idle' } as SearchState }
  );

  onInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
~~~

Để dùng `HttpClient`, ứng dụng cần đăng ký `provideHttpClient()` trong providers. Ví dụ dùng cú pháp điều khiển luồng template hiện đại của Angular. `toSignal` được khởi tạo trong injection context của component, thường tự dọn subscription cùng vòng đời component.

Đoạn code minh họa rõ ba vai trò:

- **Signals:** `query()` và `state()` biểu diễn **giá trị hiện tại** mà template đọc.
- **RxJS:** `debounceTime` và `switchMap` xử lý **chuỗi sự kiện theo thời gian** và mối quan hệ giữa các request.
- **Scheduler:** các toán tử thời gian sử dụng cơ chế lập lịch của RxJS, nhưng không tạo OS thread mới.

Nếu trong `map` của request ta chạy một thuật toán sắp xếp hàng trăm nghìn sản phẩm đồng bộ, callback vẫn có thể giữ main thread bận. Thêm `observeOn(asyncScheduler)` trước thuật toán chỉ **dời thời điểm bắt đầu tính**, không khiến thuật toán chạy trên worker.

### Một lưu ý về toObservable

`toObservable(signal)` dùng cơ chế effect và quá trình ổn định hóa Signal để xuất giá trị sang Observable. Nhiều lần gọi `set()` liên tiếp đồng bộ có thể chỉ được phản ánh thành giá trị cuối trong luồng sau khi ổn định. Nếu nghiệp vụ cần xử lý **mọi sự kiện** theo thứ tự, hãy dùng một nguồn sự kiện thích hợp như `Subject` hoặc action NgRx; đừng xem `toObservable` là nhật ký bắt buộc phát mọi lần set.

## 8. Khi nào cần Web Worker thay vì đổi Scheduler?

Hãy xét hai loại công việc:

- **Đợi HTTP response:** browser có thể điều phối I/O bất đồng bộ; Angular/RxJS nhận kết quả khi sẵn sàng. `switchMap`, `timeout` và các công cụ xử lý lỗi có thể đủ cho yêu cầu quản lý luồng.
- **Tính toán CPU nặng:** duyệt và tổng hợp 500.000 bản ghi, xử lý hình ảnh hoặc một phép tính mất nhiều thời gian. Nếu chạy trên main thread, việc nhập và render có thể bị gián đoạn. **Web Worker** là giải pháp thường phù hợp nếu chi phí công việc đủ lớn.

Trong browser, Web Worker có một **JavaScript execution context riêng**, thường được chạy trên một thread khác. Main thread giao tiếp qua `postMessage` và nhận kết quả qua sự kiện `message`. Worker không trực tiếp thao tác DOM của trang.

Ví dụ chia phép tính tổng số thành hai phần:

~~~typescript
// heavy-computation.worker.ts
// File minh họa mã chạy trong Web Worker.

interface SumRequest {
  requestId: string;
  values: number[];
}

interface SumResult {
  requestId: string;
  total: number;
}

addEventListener('message', (event: MessageEvent<SumRequest>) => {
  const { requestId, values } = event.data;

  const total = values.reduce(
    (sum, value) => sum + value,
    0
  );

  const response: SumResult = { requestId, total };
  postMessage(response);
});
~~~

~~~typescript
// Mã phía main thread, trong browser có hỗ trợ Worker.

interface SumResult {
  requestId: string;
  total: number;
}

const worker = new Worker(
  new URL('./heavy-computation.worker', import.meta.url),
  { type: 'module' }
);

worker.addEventListener(
  'message',
  (event: MessageEvent<SumResult>) => {
    console.log(event.data.requestId, event.data.total);
  }
);

worker.postMessage({
  requestId: 'sum-001',
  values: [10, 20, 30],
});

// Khi không còn cần Worker:
// worker.terminate();
~~~

Ví dụ dùng cấu trúc file để giải thích; cần cấu hình build thực tế của dự án Angular cho worker module, và có phương án dự phòng khi chạy SSR hoặc runtime không có API `Worker`.

**Các giới hạn quan trọng:**

- Tạo worker và truyền dữ liệu có chi phí. Với phép tính rất nhỏ, dùng worker có thể chậm hơn.
- Dữ liệu thông thường được chuyển qua **structured clone** hoặc một số kiểu transferable đặc biệt; đừng mặc định chia sẻ cùng một object mutable giữa main và worker.
- Một message đến muộn có thể chứa kết quả của yêu cầu cũ. Gắn `requestId` và chỉ nhận đúng kết quả còn hợp lệ; nếu yêu cầu mới thay thế yêu cầu cũ, cần chính sách hủy hoặc bỏ qua response lỗi thời.
- Unsubscribe vào Observable của message **không tự ngắt thuật toán bên worker**. Muốn dừng phép tính, thiết kế hợp tác hủy hoặc chủ động terminate worker.
- Worker không thể trực tiếp gọi API thao tác DOM của Angular component. Kết quả được gửi trở lại main thread để cập nhật state rồi render.

### Đưa sự kiện worker vào RxJS

~~~typescript
import { fromEvent, map, take } from 'rxjs';

// Giả sử worker đã được tạo trên main thread.
const result$ = fromEvent<MessageEvent<{ total: number }>>(
  worker,
  'message'
).pipe(
  map((event) => event.data),
  take(1)
);

// Subscribe trước khi gửi yêu cầu để không bỏ lỡ response.
const subscription = result$.subscribe((result) => {
  console.log('Tổng:', result.total);
});

worker.postMessage({ values: [10, 20, 30] });

// Cần quản lý vòng đời worker riêng:
// subscription.unsubscribe() không thay thế worker.terminate().
~~~

Với nhiều yêu cầu, phiên bản trên cần cải tiến để kiểm tra `requestId`; `take(1)` chỉ lấy message đầu tiên, không tự nhận biết đó có phải phản hồi của request mong muốn hay không. Observable là cách tiêu thụ sự kiện; Web Worker mới là cơ chế tách nơi tính toán.

## 9. NgRx Effects không đồng nghĩa với thread xử lý nền

NgRx Effects xử lý action và công việc bất đồng bộ bằng RxJS. Có thể dùng `debounceTime`, `switchMap` cho truy vấn mới nhất hoặc `concatMap` để xếp lần lượt các thao tác ghi. Mỗi toán tử điều phối **subscription và thời điểm**, không thay thế OS scheduler.

Ví dụ phần logic Effect (giả định đã định nghĩa action, service API và lớp Effect):

~~~typescript
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, debounceTime, map, of, switchMap } from 'rxjs';

// Được dùng bên trong lớp Effect đã inject
// this.actions$: Actions và this.api.searchIds(query).
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(SearchActions.requested),
    debounceTime(300),
    switchMap(({ query }) =>
      this.api.searchIds(query).pipe(
        map((ids) => SearchActions.succeeded({ ids })),
        catchError(() =>
          of(SearchActions.failed({
            message: 'Không thể tìm kiếm.',
          }))
        )
      )
    )
  )
);
~~~

Ở đây:

1. `debounceTime` điều tiết action truy vấn đến Effect.
2. `switchMap` bỏ subscription vào request cũ khi truy vấn mới đến toán tử.
3. Action thành công/thất bại được reducer xử lý để cập nhật state.
4. Selector hoặc `Store.selectSignal(...)` cung cấp state cho UI.

Nếu Effect cần chạy phép tính CPU nặng trên dữ liệu trả về, code tính toán vẫn chạy trong ngữ cảnh JavaScript nơi Effect thực thi, thường là main thread. Cần tách công việc sang worker/backend nếu bài toán hiệu năng yêu cầu. **NgRx giải quyết quy tắc thay đổi state, còn Scheduler giải quyết thời điểm, Worker giải quyết nơi thực thi.**

## 10. Kiểm thử thời gian ảo bằng TestScheduler

Đợi timer thực trong bài kiểm thử thường làm test chậm và thiếu ổn định. RxJS có `TestScheduler` để mô phỏng **thời gian ảo**, qua đó kiểm tra thứ tự emission và các operator có thời gian một cách xác định.

### 10.1. observeOn dời notification thêm hai frame

~~~typescript
import { observeOn } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('observeOn scheduling', () => {
  it('dời notification sang sau hai frame ảo', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('-a-b---|', {
        a: 1,
        b: 2,
      });

      const shifted$ = source$.pipe(
        observeOn(scheduler, 2)
      );

      expectObservable(shifted$).toBe('---a-b---|', {
        a: 1,
        b: 2,
      });
    });
  });
});
~~~

Ý nghĩa của marble:

~~~text
Nguồn:         -a-b---|
Delay 2 frame: ---a-b---|

Nguồn a ở frame 1, b ở frame 3, complete ở frame 7.
Sau observeOn với delay 2: a ở 3, b ở 5, complete ở 9.
~~~

Ở đây frame là đơn vị thời gian ảo của test, **không phải phép đo tốc độ CPU thật**.

### 10.2. debounceTime giữ giá trị cuối của đợt nhập

~~~typescript
import { debounceTime } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('debounceTime', () => {
  it('đợi 3 frame im lặng trước khi phát', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      // a: frame 1, b: frame 3, c: frame 9,
      // nguồn complete ở frame 13.
      const source$ = cold('-a-b-----c---|', {
        a: 'A',
        b: 'B',
        c: 'C',
      });

      expectObservable(
        source$.pipe(debounceTime(3, scheduler))
      ).toBe('------b-----c|', {
        b: 'B',
        c: 'C',
      });
    });
  });
});
~~~

A bị B thay thế trước khi đủ ba frame yên lặng. B và C có khoảng chờ đủ dài để phát. Bài kiểm thử chứng minh quy tắc phát theo thời gian ảo, không chứng minh browser luôn gọi timer đúng ở từng ms.

### Những gì TestScheduler không đo được

TestScheduler **không** tạo OS thread, không kiểm tra độ mượt 60 FPS và không mô phỏng sự cạnh tranh CPU thật. Khi muốn đánh giá độ mượt của Angular UI, nên dùng công cụ profile hiệu năng trên browser, đo long tasks, thời gian tính toán, thời gian render và phản hồi đầu vào. Cũng nên kiểm thử việc hủy request, lỗi API và teardown của component với các công cụ kiểm thử Angular phù hợp.

## 11. Tình huống lựa chọn: đổi Scheduler hay đổi nơi chạy?

| Tình huống | Quyết định phù hợp | Lý do |
|---|---|---|
| Nhập tìm kiếm nhanh gây quá nhiều request | `debounceTime` kết hợp `switchMap` | Giảm tần suất và theo dõi truy vấn mới |
| Sự kiện pointermove cập nhật style nhiều lần mỗi frame | `auditTime(0, animationFrameScheduler)` hoặc giải pháp tương tự | Căn nhịp DOM update với khung hình |
| Muốn notification đến sau đoạn code đồng bộ | `observeOn(asapScheduler)` hoặc `asyncScheduler` theo nhu cầu | Thay đổi thời điểm delivery |
| Muốn trì hoãn việc subscribe cold Observable | `subscribeOn(...)` khi có lý do cụ thể | Thay đổi thời điểm tạo nguồn |
| Tính toán 500.000 dòng trên main thread khiến UI đứng | Cân nhắc Web Worker hoặc backend | Đưa CPU-bound work ra khỏi main thread |
| API phản hồi sau 2 giây vì mạng | Phân tích network, cache, timeout, trạng thái loading | Scheduler không làm mạng nhanh hơn |
| Gửi nhiều thao tác ghi cần giữ thứ tự | `concatMap` và API nhất quán | Kiểm soát thứ tự inner subscription |
| Hủy query cũ nhưng response server vẫn được xử lý | API idempotency/versioning và kiểm tra kết quả | Unsubscribe client không phải rollback |
| Muốn test thời gian debounce mà không đợi thật | `TestScheduler` | Kiểm thử timing bằng virtual time |

Trong nhiều trường hợp, giải pháp đầu tiên nên là **đo đạc**. Nếu vấn đề nằm ở mạng chậm, đổi `asyncScheduler` thành `asapScheduler` khó tạo khác biệt đáng kể. Nếu vấn đề nằm ở việc callback tính toán nặng, thêm debounce chỉ giảm số lần xử lý, còn phép tính mỗi lần vẫn có thể block.

## 12. Lỗi thiết kế thường gặp

| Triệu chứng hoặc nhận định | Vì sao sai? | Hướng sửa |
|---|---|---|
| “`asyncScheduler` chạy code ở thread khác” | Scheduler không tạo OS thread | Dùng Worker/backend khi cần tách CPU |
| “Thêm `observeOn` sẽ tối ưu toàn bộ pipeline” | Chỉ notification downstream bị dời; CPU vẫn phải chạy | Xác định đoạn nặng và điểm đặt operator |
| “`subscribeOn` không ảnh hưởng việc nhận hot event” | Subscribe muộn có thể bỏ lỡ sự kiện cũ | Chọn thời điểm subscribe hoặc nguồn có current/replay state |
| “`asapScheduler` luôn giúp browser render nhanh hơn” | Nhiều microtask có thể chiếm thời gian trước render | Giảm tải, chia việc hợp lý, frame scheduling |
| “`animationFrameScheduler` cho phép TypeScript chạy trên GPU” | Callback JS vẫn chạy trong JS context | Giữ callback nhẹ, tối ưu DOM/CSS phù hợp |
| Timer 300 ms nhưng callback chạy trễ | Main thread bận, tab nền, timer clamping | Không coi timer client là đồng hồ tuyệt đối |
| “`concatMap` là một hàng thread chờ CPU” | Nó chỉ xếp thứ tự inner Observable | Hiểu completion và subscription |
| Sau khi rời route vẫn nhận log từ Observable | Consumer không teardown nguồn lâu dài | `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` |
| HTTP đã được unsubscribe nhưng server vẫn ghi dữ liệu | Client ngừng nhận không có nghĩa giao dịch đã rollback | Thiết kế API an toàn và nhất quán |
| Marble test pass nhưng UI vẫn giật | Virtual time không đo tốc độ render hay CPU | Profile trên browser thực |

Với Angular, cần tách thêm **Signals và change detection** khỏi OS thread scheduling: `computed()` suy ra state, template theo dõi Signal đang đọc; những cơ chế này không tạo worker thread. `effect()` được Angular lập lịch theo vòng đời phản ứng, không nên xem như một cơ chế chạy công việc CPU nặng ngoài main thread.

## 13. Bài thực hành: nhận diện lớp lập lịch

Một trang quản trị Angular có các yêu cầu:

- Người dùng có thể gõ 5 ký tự trong 200 ms.
- Chỉ gửi tìm kiếm khi không có lần nhập mới trong 300 ms.
- Nếu có truy vấn mới trong lúc request cũ chưa trả lời, UI chỉ được hiển thị dữ liệu tương ứng từ truy vấn mới nhất.
- Mỗi response chứa khoảng 500.000 bản ghi cần tính tổng và phân nhóm.
- Người dùng phải tiếp tục nhập và cuộn mượt khi phép tính thống kê đang chạy.
- Ứng dụng dùng Signals cho UI state và NgRx Store cho dữ liệu nghiệp vụ chia sẻ.

**Câu hỏi:**

1. Toán tử nào giảm số request; toán tử nào quyết định ngừng theo dõi request cũ?
2. `debounceTime(300)` có spawn thêm OS thread chỉ để đợi không?
3. Nếu thêm `observeOn(asyncScheduler)` trước phép tổng hợp 500.000 bản ghi, có bảo đảm không block main thread không?
4. Phần tính toán nào nên cân nhắc Web Worker? Main thread và worker trao đổi dữ liệu thế nào?
5. Nếu kết quả worker của truy vấn A đến sau khi người dùng đã tạo truy vấn B, cần làm gì?
6. Trong NgRx, Effect và reducer/selector chịu trách nhiệm gì? Thêm NgRx có tự tạo worker không?
7. Nên dùng `TestScheduler` để kiểm thử yếu tố nào và dùng công cụ gì để kiểm chứng frame rate thật?

### Gợi ý tự đối chiếu

1. `debounceTime(300)` giới hạn nhịp gửi từ khóa; `switchMap` quản lý subscription của các HTTP request để ưu tiên truy vấn mới nhất. Nếu debounce nằm trước switchMap, request cũ chỉ bị unsubscribe khi giá trị mới tới toán tử.
2. Không. Timer tận dụng cơ chế của runtime; callback JavaScript vẫn thực thi trong ngữ cảnh JS thích hợp.
3. Không. `observeOn` có thể chuyển việc tính sang một lượt callback khác nhưng phép tính CPU vẫn block thread đang thực thi.
4. Phần tổng hợp lớn là ứng viên cho worker. Main thread gửi dữ liệu cùng `requestId`, worker trả kết quả cùng định danh. Chỉ định request còn hợp lệ mới được cập nhật state.
5. Bỏ qua response cũ hoặc thiết kế cơ chế hủy worker có kiểm soát; unsubscribe vào `fromEvent` không tự dừng tính toán đang chạy.
6. Effect điều phối action và I/O; reducer cập nhật state thuần, selector/Signal cho consumer đọc. NgRx không tự biến callback thành OS thread khác.
7. `TestScheduler` kiểm chứng thời điểm và thứ tự phát của RxJS; công cụ performance của browser đo long tasks, frame timing và độ phản hồi giao diện thật.

## 14. Checklist trước khi dùng Scheduler trong Angular

- [ ] Công việc chỉ cần **đổi thời điểm thực thi**, hay thực sự cần **tách khỏi main thread**?
- [ ] Đã phân biệt Scheduler RxJS, event loop JavaScript và OS thread chưa?
- [ ] Đoạn CPU nặng nằm trước hay sau `observeOn`? Có vẫn block JS thread không?
- [ ] `subscribeOn` có khiến nguồn hot bỏ lỡ sự kiện quan trọng không?
- [ ] Timer và deadline có bị ảnh hưởng bởi main thread bận hoặc browser tab nền không?
- [ ] Việc cập nhật DOM theo event có phù hợp với nhịp animation frame không?
- [ ] Nếu dùng Worker, đã có message contract, `requestId`, chiến lược hủy và dọn tài nguyên chưa?
- [ ] Các Observable dài hạn đã teardown theo vòng đời component/service chưa?
- [ ] Khi request mới đến, cần `switchMap`, `concatMap` hay `exhaustMap` theo nghiệp vụ?
- [ ] Test đã phân biệt **thời gian ảo của RxJS** với **đo hiệu năng thực tế** chưa?

**Nguyên tắc ghi nhớ:** Scheduler quyết định **khi nào** một action/notification RxJS được xử lý; event loop quyết định **khi nào callback JavaScript có lượt chạy** trong ngữ cảnh tương ứng; OS thread/Worker liên quan đến **nơi và tài nguyên thực thi**. Việc giữ các lớp này tách bạch giúp chọn đúng phương án cho từng vấn đề hiệu năng và nhất quán dữ liệu trong Angular.

### Tài liệu tham khảo

- [RxJS — Scheduler](https://rxjs.dev/guide/scheduler)
- [RxJS — observeOn](https://rxjs.dev/api/operators/observeOn)
- [RxJS — subscribeOn](https://rxjs.dev/api/operators/subscribeOn)
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime)
- [MDN — JavaScript execution model và event loop](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Execution_model)
- [MDN — Web Workers](https://developer.mozilla.org/en-US/docs/Web/API/Web_Workers_API)
- [MDN — requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Background processing using Web Workers](https://angular.dev/ecosystem/web-workers)
- [NgRx — Effects](https://ngrx.io/guide/effects)



