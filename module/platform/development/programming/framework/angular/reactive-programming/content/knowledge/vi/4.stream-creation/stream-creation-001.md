# Tạo luồng từ giá trị bằng of và từ iterable hoặc Promise bằng from

Trong RxJS, một `Observable<T>` mô tả cách một **nguồn** gửi các thông báo `next` (giá trị), `error` (lỗi) và `complete` (hoàn tất) tới nơi đăng ký. Đôi khi nguồn không phải click, HTTP hay WebSocket: ta đã có sẵn một giá trị, một danh sách, một iterable hoặc một Promise và chỉ cần đưa nó vào một chuỗi xử lý phản ứng.

Hai hàm tạo luồng thường dùng là:

- **`of(...values)`**: nhận các **đối số giá trị**; mỗi đối số trở thành **một lần phát** (`next`) riêng.
- **`from(input)`**: nhận một **nguồn có thể chuyển thành Observable**; với iterable, nó phát **từng phần tử**; với Promise, nó phát **giá trị Promise hoàn thành**, hoặc báo lỗi nếu Promise bị từ chối.

Bài học thuộc chương **Nguồn và tạo luồng** của module `ANGULAR_REACTIVE_PROGRAMMING`. Việc hiểu `of` và `from` giúp kết nối dữ liệu đồng bộ với bất đồng bộ trong Angular, phối hợp chúng bằng RxJS, chuyển kết quả sang Signals hoặc NgRx Store, đồng thời nhận biết khi nào unsubscribe thật sự dừng công việc.

## 1. Mô hình tư duy: nguồn, lần phát và vòng đời

Cùng có ba số `10`, `20`, `30` nhưng tạo luồng theo hai cách sẽ cho hình dạng khác nhau:

```ts
import { of, from } from 'rxjs';

of(10, 20, 30).subscribe(value => console.log('of:', value));

from([10, 20, 30]).subscribe(value => console.log('from:', value));
```

Cả hai đăng ký trên đều lần lượt in `10`, `20` và `30`, rồi hoàn tất. Khác biệt nằm ở **đầu vào**:

- `of(10, 20, 30)` có **ba đối số** nên phát ba lần.
- `from([10, 20, 30])` có **một đối số là mảng**, nhưng vì mảng là iterable nên phát từng phần tử của mảng.

Luồng mặc định có thể hình dung như sau:

```text
of(10, 20, 30)       subscribe ── next(10) ── next(20) ── next(30) ── complete
from([10,20,30])     subscribe ── next(10) ── next(20) ── next(30) ── complete

of([10,20,30])       subscribe ── next([10,20,30]) ── complete
from(Promise<...>)   subscribe ── chờ Promise ── next(kết quả) ── complete
                                            └── error(lý do) nếu bị reject
```

`Observable` không đồng nghĩa với xử lý bất đồng bộ. `of` và `from` với mảng thông thường phát **đồng bộ** theo mặc định; `from` với Promise phát kết quả **bất đồng bộ** sau khi Promise hoàn thành.

Các luồng trong ví dụ đều có thể kết thúc. Chúng khác với nguồn sự kiện lâu dài như `fromEvent(button, 'click')` hoặc `FormControl.valueChanges`, vốn không tự hoàn tất chỉ vì đã gửi một giá trị.

## 2. `of`: mỗi đối số là một giá trị được phát

Chữ ký sử dụng phổ biến:

```ts
import { of } from 'rxjs';

const numbers$ = of(1, 2, 3);       // Observable<number>
const status$ = of('idle');         // Observable<string>
const selected$ = of({ id: 'P01' }); // Observable<{ id: string }>
```

Khi đăng ký:

```ts
import { of } from 'rxjs';

of('idle', 'loading', 'success').subscribe({
  next: value => console.log('next:', value),
  complete: () => console.log('complete')
});

// next: idle
// next: loading
// next: success
// complete
```

`of` thích hợp cho:

1. Tạo nguồn dữ liệu nhỏ để minh họa hoặc kiểm thử một chuỗi toán tử.
2. Phát một giá trị dự phòng sau khi một luồng khác bị lỗi.
3. Trả về một giá trị đã có sẵn ở chỗ bắt buộc phải trả `Observable<T>`.
4. Tạo một thông báo trạng thái hữu hạn làm đầu vào cho pipeline.

Ví dụ, khi ô tìm kiếm rỗng, không cần gọi server:

```ts
import { of } from 'rxjs';

interface Product {
  id: string;
  name: string;
}

function emptySearchResult$() {
  return of<Product[]>([]);
}

emptySearchResult$().subscribe(products => {
  console.log(products.length); // 0: đã phát một mảng rỗng
});
```

Ở đây `of([])` **phát ra một mảng rỗng**, vì “không tìm thấy sản phẩm” là một kết quả có ý nghĩa. Điều đó **không giống** một Observable hoàn tất mà không phát kết quả nào.

### 2.1. Mảng là một giá trị, nếu truyền nguyên mảng vào `of`

```ts
import { of } from 'rxjs';

of([1, 2, 3]).subscribe(value => {
  console.log(value);       // [1, 2, 3]
  console.log(value.length); // 3
});
```

Cả mảng `[1, 2, 3]` được phát **một lần**; callback không chạy ba lần. Kiểu kết quả là `Observable<number[]>`, không phải `Observable<number>`.

Nếu cố ý muốn phát từng phần tử bằng `of`, có thể trải mảng thành nhiều đối số:

```ts
const values = [1, 2, 3];

of(...values).subscribe(value => console.log(value));
// 1
// 2
// 3
```

Tuy nhiên, khi dữ liệu đầu vào vốn là iterable, `from(values)` diễn đạt đúng mục đích hơn và không cần trải toàn bộ phần tử thành danh sách đối số.

### 2.2. Phân biệt `of()`, `of(undefined)` và `of([])`

```ts
import { of } from 'rxjs';

of().subscribe({
  next: value => console.log('A:', value),
  complete: () => console.log('A complete')
});
// Chỉ có A complete.

of(undefined).subscribe({
  next: value => console.log('B:', value),
  complete: () => console.log('B complete')
});
// B: undefined
// B complete

of([]).subscribe({
  next: value => console.log('C:', value),
  complete: () => console.log('C complete')
});
// C: []
// C complete
```

| Cách gọi | Số lần `next` | Nội dung lần phát | Ý nghĩa thường gặp |
|---|---:|---|---|
| `of()` | 0 | Không có | Luồng không có giá trị rồi hoàn tất |
| `of(undefined)` | 1 | `undefined` | Có một kết quả, chính là `undefined` |
| `of([])` | 1 | Mảng rỗng | Có một kết quả danh sách rỗng |
| `of(1, 2)` | 2 | `1` rồi `2` | Hai giá trị độc lập |

Trong code thực tế, khi cần luồng không phát gì rồi hoàn tất, `EMPTY` là một tên rõ nghĩa:

```ts
import { EMPTY } from 'rxjs';

const noValues$ = EMPTY;
```

## 3. `from` với mảng và iterable: phát lần lượt từng phần tử

Iterable là đối tượng có thể được duyệt bằng cơ chế `Symbol.iterator` của JavaScript. Các nguồn phổ biến gồm **mảng**, **chuỗi**, **Set**, **Map** và **generator**.

```ts
import { from } from 'rxjs';

from(['Signals', 'RxJS', 'NgRx']).subscribe(topic => {
  console.log(topic);
});
// Signals
// RxJS
// NgRx
```

Ví dụ thêm với `Set` và `Map`:

```ts
import { from } from 'rxjs';

const ids = new Set(['P01', 'P02', 'P01']);

from(ids).subscribe(id => console.log('ID:', id));
// ID: P01
// ID: P02

const prices = new Map([
  ['P01', 120_000],
  ['P02', 250_000]
]);

from(prices).subscribe(([id, price]) => {
  console.log(id, price);
});
// P01 120000
// P02 250000
```

`Set` loại phần tử trùng theo quy tắc của nó; `Map` phát mỗi phần tử dưới dạng cặp `[key, value]`. `from` không tự xử lý trùng lặp, không tự sắp xếp và không tự biến cặp dữ liệu thành object. Nó duyệt theo trình tự mà iterable cung cấp.

### 3.1. `from` không làm phẳng mảng lồng nhau

```ts
import { from } from 'rxjs';

from([[1, 2], [3, 4]]).subscribe(group => console.log(group));
// [1, 2]
// [3, 4]
```

Mỗi phần tử của iterable bên ngoài là **một mảng**. Nếu muốn đi sâu thêm một cấp, phải chỉ rõ thao tác biến đổi, chẳng hạn `concatMap` hoặc `mergeMap` trong pipeline.

### 3.2. Generator: dữ liệu được tạo khi duyệt

```ts
import { from } from 'rxjs';

function* generateCodes() {
  yield 'A01';
  yield 'A02';
  yield 'A03';
}

from(generateCodes()).subscribe(code => console.log(code));
// A01, A02, A03 (trên ba dòng)
```

Cần đặc biệt lưu ý **generator object thường là iterator chỉ duyệt một lượt**:

```ts
const oneShot = generateCodes();
const codes$ = from(oneShot);

codes$.subscribe(value => console.log('Lần 1:', value));
codes$.subscribe(value => console.log('Lần 2:', value));

// Lần 1 nhận A01, A02, A03;
// lần 2 không nhận mã nào vì cùng iterator đã được dùng hết.
```

Muốn mỗi subscriber có generator mới, dùng `defer`:

```ts
import { defer, from } from 'rxjs';

const freshCodes$ = defer(() => from(generateCodes()));

freshCodes$.subscribe(value => console.log('Lần 1:', value));
freshCodes$.subscribe(value => console.log('Lần 2:', value));

// Cả hai lần đều nhận A01, A02, A03.
```

Với mảng thông thường, mỗi subscription có thể duyệt lại mảng. Với một iterator đã tiêu thụ, khả năng phát lại phụ thuộc chính vào nguồn, chứ không được `from` bảo đảm một cách tự động.

## 4. `from` với Promise: phát kết quả hoặc lỗi sau khi hoàn thành

`Promise<T>` biểu diễn một công việc trả về kết quả trong tương lai: hoặc **fulfilled** với `T`, hoặc **rejected** với lý do lỗi. `from` chuyển hai nhánh này thành thông báo Observable.

```ts
import { from } from 'rxjs';

const userPromise = Promise.resolve({
  id: 'U01',
  displayName: 'Lan'
});

from(userPromise).subscribe({
  next: user => console.log(user.displayName),
  error: error => console.error('Lỗi:', error),
  complete: () => console.log('Đã xong')
});

// Sau khi Promise hoàn thành:
// Lan
// Đã xong
```

Với Promise thành công, `from(promise)` phát **một** giá trị `next(value)` rồi `complete()`. Với Promise bị từ chối, nó gọi `error(reason)` và **không** gửi `complete`:

```ts
import { from } from 'rxjs';

from(Promise.reject(new Error('Không thể tải cấu hình'))).subscribe({
  next: value => console.log(value),
  error: error => console.log('Nhận lỗi:', error.message),
  complete: () => console.log('Hoàn tất')
});

// Nhận lỗi: Không thể tải cấu hình
```

Những ví dụ trên gọi `subscribe` ngay sau khi tạo Promise, nên có nơi nhận lỗi đúng lúc. Trong ứng dụng thực, luôn xử lý kênh lỗi bằng `error`, `catchError` hoặc cơ chế quản lý lỗi tương ứng.

### 4.1. Promise phát bất đồng bộ dù đã resolve

Thứ tự chạy sau giúp phân biệt nguồn iterable đồng bộ và Promise:

```ts
import { from, of } from 'rxjs';

console.log('A');

of('of-value').subscribe(value => console.log(value));
from(['from-array']).subscribe(value => console.log(value));
from(Promise.resolve('from-promise'))
  .subscribe(value => console.log(value));

console.log('B');

// A
// of-value
// from-array
// B
// from-promise
```

Theo mặc định, `of` và `from(array)` phát ngay trong lần `subscribe`. Giá trị của Promise được giao qua cơ chế bất đồng bộ của Promise; `from(promise)` **không biến kết quả đã resolve thành lần phát đồng bộ**.

### 4.2. `of(promise)` khác hẳn `from(promise)`

```ts
import { of, from } from 'rxjs';

const countPromise = Promise.resolve(42);

of(countPromise).subscribe(value => {
  console.log(value === countPromise); // true
  // value là đối tượng Promise<number>.
});

from(countPromise).subscribe(value => {
  console.log(value); // 42
  // value là number, sau khi Promise hoàn thành.
});
```

| Biểu thức | Kiểu Observable về ý nghĩa | Giá trị `next` |
|---|---|---|
| `of(Promise.resolve(42))` | `Observable<Promise<number>>` | Bản thân Promise |
| `from(Promise.resolve(42))` | `Observable<number>` | `42` khi Promise thành công |
| `of([1, 2])` | `Observable<number[]>` | Một mảng `[1, 2]` |
| `from([1, 2])` | `Observable<number>` | `1` rồi `2` |

Đây là khác biệt thường gây lỗi khi code nhận đầu vào có lúc là giá trị đã sẵn, có lúc là Promise.

### 4.3. Mảng chứa các Promise không được tự chờ từng Promise

```ts
import { from } from 'rxjs';

const tasks = [
  Promise.resolve('A'),
  Promise.resolve('B')
];

from(tasks).subscribe(task => {
  console.log(task instanceof Promise); // true, hai lần
});
```

`from(tasks)` nhìn thấy **iterable** và phát từng **phần tử Promise**. Nó không tự chờ từng Promise trong mảng. Nếu muốn một kết quả tổng hợp gồm `['A', 'B']`, có thể dùng:

```ts
from(Promise.all(tasks)).subscribe(values => {
  console.log(values); // ['A', 'B'] trong một lần next
});
```

Nếu muốn từng kết quả hoàn thành được phát riêng, chọn toán tử làm phẳng `mergeMap` hoặc `concatMap` theo yêu cầu **song song** hay **tuần tự**:

```ts
import { from, mergeMap } from 'rxjs';

from(tasks).pipe(
  mergeMap(task => from(task))
).subscribe(result => console.log(result));
// Phát riêng A và B khi các Promise tương ứng hoàn thành;
// thứ tự có thể khác thứ tự đầu vào khi Promise hoàn thành khác nhau.
```

## 5. Subscription quyết định khi nào nguồn bắt đầu?

Đối với `of` và đa số iterable thông thường, giá trị được gửi khi có `subscribe`:

```ts
import { of } from 'rxjs';

const greeting$ = of('Xin chào');

console.log('Đã khai báo Observable');
greeting$.subscribe(message => console.log(message));

// Đã khai báo Observable
// Xin chào
```

Tuy nhiên, **Promise có thể đã bắt đầu chạy từ lúc được tạo**, trước bất kỳ `subscribe` nào:

```ts
import { from } from 'rxjs';

let callCount = 0;

function getConfig(): Promise<string> {
  callCount += 1;
  return Promise.resolve('config-' + callCount);
}

const existingPromise = getConfig();  // Đã gọi lần 1.
const config$ = from(existingPromise);

config$.subscribe(value => console.log('A:', value));
config$.subscribe(value => console.log('B:', value));

console.log(callCount); // 1
// Sau đó A và B đều nhận cùng kết quả "config-1".
```

Hai subscription ở đây cùng chờ **một Promise đã được tạo**. `from` không gọi lại `getConfig()` cho từng subscriber.

### 5.1. `defer` để tạo Promise mới cho từng subscription

`defer(factory)` trì hoãn việc chạy factory cho đến khi có subscription:

```ts
import { defer, from } from 'rxjs';

let callCount = 0;

function getConfig(): Promise<string> {
  callCount += 1;
  return Promise.resolve('config-' + callCount);
}

const config$ = defer(() => from(getConfig()));

console.log(callCount); // 0: chưa gọi

config$.subscribe(value => console.log('A:', value));
config$.subscribe(value => console.log('B:', value));

console.log(callCount); // 2: mỗi subscription gọi một lần
// Sau đó A nhận "config-1", B nhận "config-2".
```

Ngữ nghĩa cần nhớ:

- `from(existingPromise)` theo dõi kết quả của Promise **đã tồn tại**.
- `defer(() => from(makePromise()))` **tạo một Promise mới** cho mỗi subscription.
- Dùng `defer` khi cần hoãn một thao tác bất đồng bộ do một hàm kích hoạt.
- Cả hai cách đều không tự chia sẻ kết quả cache giữa các lần gọi mới; muốn cache phải thiết kế chính sách riêng.

`defer` cũng hữu ích khi đọc dữ liệu thay đổi tại thời điểm subscribe, thay vì chụp dữ liệu quá sớm khi khai báo luồng.

## 6. `unsubscribe` và giới hạn hủy Promise

Một subscription của Observable là quyền **theo dõi** thông báo. Ngừng theo dõi không có nghĩa công việc bên ngoài chắc chắn đã bị hủy.

```ts
import { from } from 'rxjs';

let resolveTask!: (value: string) => void;

const promise = new Promise<string>(resolve => {
  resolveTask = resolve;
});

const subscription = from(promise).subscribe({
  next: value => console.log('Nhận:', value),
  complete: () => console.log('Hoàn tất')
});

subscription.unsubscribe();
resolveTask('Đã xử lý xong');

// Subscription đã đóng nên không có log "Nhận:" hay "Hoàn tất".
// Promise vẫn được resolve.
```

Điểm quan trọng khi đưa Promise vào Angular:

- `unsubscribe` chặn thông báo đến subscriber đã đóng.
- Nó **không mặc định hủy** request, timer hay tác vụ đang chạy bên trong Promise.
- Với `fetch`, cần thiết kế thêm `AbortController` nếu muốn thực sự hủy yêu cầu ở client; khả năng hủy còn phụ thuộc API.
- Nếu đang dùng `HttpClient` của Angular, nên giữ Observable mà nó cung cấp để tận dụng cơ chế hủy subscription của HTTP thay vì chuyển tùy tiện sang Promise rồi quay lại Observable.
- Ngay cả khi client hủy một HTTP request, lệnh ghi dữ liệu đã tới server vẫn **có thể được xử lý**. Không xem unsubscribe là rollback nghiệp vụ.

Ví dụ tìm kiếm có thể dùng `switchMap` để ngừng nhận kết quả truy vấn cũ khi truy vấn mới đến. Nếu nguồn bên trong là Promise, `switchMap` không dừng chính công việc Promise nhưng ngăn emission cũ tiếp tục tới subscriber đã chuyển nguồn.

## 7. Kết hợp với toán tử RxJS trong Angular

Giả sử một ứng dụng quản lý khóa học có API cũ trả `Promise<string[]>` cho danh sách chủ đề được đề xuất. Component có nút “Tải lại”. Mỗi lần bấm cần lấy danh sách mới; lần tải mới được ưu tiên hiển thị so với kết quả cũ.

Để minh họa, khai báo service dùng Promise (ứng dụng thật có thể thay bằng một API adapter):

```ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class TopicApi {
  async loadSuggestedTopics(): Promise<string[]> {
    // Giả lập dữ liệu do một API Promise trả về.
    // Thay phần thân bằng adapter thật khi tích hợp.
    return ['Angular Signals', 'RxJS', 'NgRx'];
  }
}
```

Component chuyển nguồn Promise thành Observable qua `from`, dùng `of` để phát trạng thái lỗi dự phòng, và Signal để hiển thị trạng thái hiện tại:

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, catchError, defer, from, map, of, startWith, switchMap } from 'rxjs';
import { TopicApi } from './topic-api';

type TopicLoadState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'ready'; topics: readonly string[] }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-topics',
  standalone: true,
  template: `
    <button type="button" (click)="reload()">Tải lại</button>

    @if (state().kind === 'loading') {
      <p>Đang tải...</p>
    }
    @if (state().kind === 'error') {
      <p>Không thể tải chủ đề.</p>
    }
    @if (state().kind === 'ready') {
      <ul>
        @for (topic of topics(); track topic) {
          <li>{{ topic }}</li>
        }
      </ul>
    }
  `
})
export class TopicsComponent {
  private readonly api = inject(TopicApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly reloadRequests$ = new Subject<void>();

  readonly state = signal<TopicLoadState>({ kind: 'idle' });

  // Trích dữ liệu hiện tại cho template, không kích hoạt API.
  readonly topics = () => {
    const current = this.state();
    return current.kind === 'ready' ? current.topics : [];
  };

  constructor() {
    this.reloadRequests$.pipe(
      switchMap(() =>
        defer(() => from(this.api.loadSuggestedTopics())).pipe(
          map(topics => ({ kind: 'ready', topics } as const)),
          startWith({ kind: 'loading' } as const),
          catchError(() =>
            of({ kind: 'error', message: 'Tải thất bại' } as const)
          )
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(nextState => this.state.set(nextState));
  }

  reload(): void {
    this.reloadRequests$.next();
  }
}
```

Ở ví dụ này:

1. `reloadRequests$` là stream **sự kiện bấm tải lại**. `Subject<void>` bảo toàn từng lần yêu cầu tải, khác với lưu một cờ boolean rồi gán `true` lặp lại.
2. `defer(() => from(this.api.loadSuggestedTopics()))` tạo Promise khi nút được bấm và pipeline đăng ký nguồn bên trong.
3. `startWith(...)` phát trạng thái `loading` ngay khi luồng tải bắt đầu.
4. `map(...)` biến danh sách trả về thành một trạng thái `ready`.
5. `catchError(...)` bắt lỗi bên trong tác vụ và dùng `of(...)` phát **một trạng thái lỗi có ý nghĩa**, nhờ đó stream của những lần bấm sau vẫn tiếp tục hoạt động.
6. `switchMap` chỉ nhận kết quả của lần tải đang được quan tâm mới nhất; Promise cũ có thể vẫn chạy nền vì bản thân Promise không hỗ trợ hủy bằng unsubscribe.
7. `takeUntilDestroyed(this.destroyRef)` dọn subscription khi component bị hủy.
8. `state` là Signal giữ **giá trị hiện tại** để template đọc. Nó không tự thay thế vai trò thời gian và hủy đăng ký của RxJS.

Trong ứng dụng thật, có thể thay `topics` ở đây bằng `computed(() => ...)` để có Signal dẫn xuất; ví dụ giữ dưới dạng hàm đọc đơn giản để tập trung vào `of` và `from`. Nếu `TopicApi` vốn trả `Observable<string[]>` từ Angular `HttpClient` thì dùng trực tiếp Observable đó, không cần `from`.

### Ranh giới với NgRx

Trong một NgRx Effect, API Promise có thể được bọc bằng `defer(() => from(api.load...()))` để được khởi tạo mỗi khi Effect nhận action. `of(actionFailed(...))` thường dùng trong `catchError` để phát **một action thất bại**; `of(actionSucceeded(...))` cũng có thể tạo một luồng action thành công đã biết trước. Reducer vẫn chỉ cập nhật state đồng bộ theo action; gọi API thuộc Effect hoặc lớp data-access.

Việc chọn `switchMap`, `concatMap`, `mergeMap` hay `exhaustMap` trong Effect phải theo hành vi nghiệp vụ. Lần tìm kiếm mới thường có thể thay thế lần cũ; một lệnh thanh toán không nên bị bỏ hoặc hủy theo dõi tùy tiện.

## 8. Từ Observable đến Signal: đừng nhầm một giá trị với stream sống

`from` và `of` tạo **luồng hữu hạn** từ dữ liệu được đưa vào. Chúng không tự biến một mảng hoặc Signal thành nguồn luôn theo dõi mọi thay đổi trong tương lai.

```ts
import { signal } from '@angular/core';
import { from, of } from 'rxjs';

const names = signal(['An', 'Bình']);

const currentList$ = of(names());
const eachCurrentName$ = from(names());

names.set(['Chi', 'Dung']);

// Hai Observable trên dùng giá trị đã đọc tại lúc được tạo.
// Chúng không tự đăng ký theo dõi các lần names.set(...) sau đó.
```

Nếu cần quan sát **những lần cập nhật** của một Signal, Angular có `toObservable(signal)` từ `@angular/core/rxjs-interop`; đây là cơ chế riêng, không phải chức năng của `from`. Ngược lại, `toSignal(observable$, { initialValue })` giữ giá trị mới nhất của một Observable cho template đọc và quản lý subscription theo Angular injection context. Giá trị khởi tạo quan trọng nếu Observable chưa phát ngay, đặc biệt với Promise.

Ví dụ tối thiểu trong thân component, ở ngữ cảnh injection:

```ts
import { toSignal } from '@angular/core/rxjs-interop';
import { from } from 'rxjs';

readonly greeting = toSignal(from(Promise.resolve('Xin chào')), {
  initialValue: 'Đang tải...'
});
```

Ban đầu `greeting()` có giá trị `'Đang tải...'`; sau khi Promise hoàn thành, `greeting()` trả `'Xin chào'`. Việc đổi sang Signal **không làm Promise có khả năng hủy tác vụ bên trong**.

## 9. Kiểm thử hành vi phát và hoàn tất

Các ví dụ nhỏ dưới đây có thể kiểm tra bằng unit test. Với `of` và `from(iterable)`, các lần phát diễn ra đồng bộ nên có thể kiểm tra ngay sau `subscribe`:

```ts
import { from, of } from 'rxjs';

describe('of và from với iterable', () => {
  it('of phát cả mảng như một giá trị', () => {
    const values: number[][] = [];
    let completed = false;

    of([1, 2]).subscribe({
      next: value => values.push(value),
      complete: () => { completed = true; }
    });

    expect(values).toEqual([[1, 2]]);
    expect(completed).toBeTrue();
  });

  it('from phát từng phần tử của mảng', () => {
    const values: number[] = [];

    from([1, 2]).subscribe(value => values.push(value));

    expect(values).toEqual([1, 2]);
  });
});
```

Với Promise, bài kiểm thử phải **đợi thao tác bất đồng bộ**; không nên assert `next` ngay sau `subscribe`:

```ts
import { firstValueFrom, from } from 'rxjs';

describe('from với Promise', () => {
  it('phát giá trị sau khi Promise resolve', async () => {
    const value = await firstValueFrom(from(Promise.resolve(42)));
    expect(value).toBe(42);
  });

  it('chuyển rejection thành lỗi Observable', async () => {
    await expectAsync(
      firstValueFrom(from(Promise.reject(new Error('Offline'))))
    ).toBeRejectedWithError('Offline');
  });
});
```

`firstValueFrom` chuyển **giá trị phát đầu tiên** của Observable thành Promise để tiện `await` trong kiểm thử. Đây là hướng chuyển đổi **Observable → Promise**; không nên nhầm với `from` là hướng chuyển đổi **Promise → Observable**.

Khi kiểm thử luồng Angular thực tế, kiểm thêm trường hợp yêu cầu mới đến trước phản hồi cũ, component bị hủy, Promise bị reject và phép biến đổi trả về mảng rỗng. Đừng chỉ kiểm rằng một mảng có đúng số phần tử: cần kiểm **số lần phát** và **thời điểm** phát.

## 10. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`of([1, 2])` phát hai số.” | Nó phát **một** giá trị là cả mảng; dùng `from([1, 2])` để phát từng số. |
| “`from(Promise.resolve(1))` phát ngay khi subscribe.” | Giá trị từ Promise được gửi bất đồng bộ qua cơ chế của Promise. |
| “`of(promise)` tự chờ Promise.” | Nó phát **đối tượng Promise**; dùng `from(promise)` để nhận kết quả resolve. |
| “`from([promiseA, promiseB])` tự chờ hai Promise.” | Nó phát từng Promise; muốn chờ kết quả phải dùng thêm cách chuyển/flatten phù hợp. |
| “Tạo `from(promise)` thì Promise chưa bắt đầu.” | Promise có thể đã chạy trước `subscribe`, từ lúc được tạo; `defer` có thể hoãn **việc tạo Promise mới**. |
| “`from(generator)` luôn phát lại từ đầu cho mọi subscriber.” | Một generator object có thể đã tiêu thụ hết; dùng factory với `defer` khi cần lượt mới. |
| “`unsubscribe` hủy Promise.” | Nó đóng subscription và ngăn nhận thông báo; Promise vốn có thể vẫn tiếp tục. |
| “`from(array)` biến array thành dữ liệu sống.” | Nó duyệt iterable tại lúc subscribe; không tự theo dõi cập nhật sau đó của array/Signal. |
| “Đưa nguồn qua `from` là tự thành bất đồng bộ.” | Iterable thông thường phát đồng bộ; chỉ nguồn bất đồng bộ hoặc toán tử lập lịch mới làm quá trình phát bất đồng bộ. |
| “`of([])` nghĩa là không có emission.” | Có **một** emission với giá trị `[]`; `EMPTY` mới hoàn tất mà không phát giá trị. |

### Cần lưu ý với dữ liệu lớn

`from` của mảng hoặc iterable đồng bộ có thể duyệt rất nhiều phần tử trong cùng một lượt subscribe. Việc tạo Observable **không tự đẩy vòng lặp sang thread khác**, cũng không tự phân trang. Với lượng dữ liệu lớn, cân nhắc phân trang, chia lô, thiết kế lịch phát phù hợp hoặc xử lý dữ liệu ở nơi thích hợp để giao diện không bị chặn.

## 11. Bài tập tự thực hành

### Bài A — Dự đoán số lần `next`

Không chạy code ngay; hãy ghi số lần `next` và giá trị nhận được cho từng nguồn:

```ts
import { of, from } from 'rxjs';

const a$ = of(7, 8);
const b$ = of([7, 8]);
const c$ = from([7, 8]);
const d$ = of([]);
const e$ = from([]);
const f$ = from(Promise.resolve([7, 8]));
```

Hỏi thêm: nguồn nào phát bất đồng bộ?

<details>
<summary>Đối chiếu bài A</summary>

| Nguồn | Số lần `next` | Giá trị được phát |
|---|---:|---|
| `a$` | 2 | `7` rồi `8` |
| `b$` | 1 | `[7, 8]` |
| `c$` | 2 | `7` rồi `8` |
| `d$` | 1 | `[]` |
| `e$` | 0 | Không có; hoàn tất |
| `f$` | 1 | `[7, 8]` sau khi Promise resolve |

`f$` phát bất đồng bộ. Các nguồn còn lại phát và hoàn tất đồng bộ theo mặc định.

</details>

### Bài B — Sửa lỗi kiểu dữ liệu

Một hàm yêu cầu `Observable<number>` để nhân đôi từng số trong danh sách. Đoạn code sau có phù hợp không?

```ts
import { of, map } from 'rxjs';

const scores$ = of([10, 20, 30]).pipe(
  map(score => score * 2)
);
```

Hãy viết lại, không cần thay đổi `map`.

<details>
<summary>Đối chiếu bài B</summary>

Không phù hợp: `score` là một `number[]` vì `of([10, 20, 30])` phát nguyên mảng. Có thể sửa thành:

```ts
import { from, map } from 'rxjs';

const scores$ = from([10, 20, 30]).pipe(
  map(score => score * 2)
);

// Phát 20, 40, 60.
```

</details>

### Bài C — Chọn thời điểm khởi tạo Promise

Giả sử `loadProfile(): Promise<Profile>` thực hiện một request mỗi khi được gọi. Thiết kế hai Observable:

1. Nhiều subscription dùng chung **một Promise đã tạo**.
2. Mỗi subscription gọi `loadProfile()` **một lần riêng**.

<details>
<summary>Đối chiếu bài C</summary>

```ts
import { defer, from } from 'rxjs';

// 1. Tạo Promise ngay; các subscription cùng quan sát kết quả đó.
const sharedPromise$ = from(loadProfile());

// 2. Tạo Promise riêng khi mỗi subscription bắt đầu.
const perSubscription$ = defer(() => from(loadProfile()));
```

Muốn chia sẻ request giữa nhiều subscriber nhưng vẫn quản lý vòng đời/cache và tải lại, cần thiết kế thêm chính sách chia sẻ (`shareReplay` hoặc tầng cache thích hợp), vì hai cách trên chưa mô tả đầy đủ vòng đời một cache.

</details>

### Bài D — Đánh giá hủy công việc

Người dùng bắt đầu tìm kiếm `"ang"` bằng một API trả Promise, sau đó đổi sang `"angular"`. `switchMap` chuyển sang Promise mới. Hãy trả lời:

- Kết quả cũ có còn được đẩy vào subscriber cuối cùng sau khi `switchMap` chuyển nguồn không?
- Promise cũ có chắc đã ngừng công việc mạng không?
- Nếu mục tiêu là thực sự hủy HTTP đang tải, nên xem xét API nào trong Angular?

<details>
<summary>Đối chiếu bài D</summary>

`switchMap` hủy subscription của nguồn trước nên kết quả cũ không tiếp tục phát tới subscriber đã chuyển nguồn. Tuy nhiên, Promise cũ **vẫn có thể đang thực hiện** request. Với Angular, `HttpClient` cung cấp Observable để có thể hủy subscription của yêu cầu HTTP; nếu dùng `fetch`, cần xét `AbortController` và hỗ trợ hủy của API. Cần kiểm thử phản hồi đến sai thứ tự và trạng thái UI cuối cùng.

</details>

## 12. Checklist trước khi dùng `of` hoặc `from`

- [ ] Muốn phát **cả giá trị** hay **từng phần tử của iterable**?
- [ ] Đầu vào là giá trị thường, iterable, Promise hay một Observable có sẵn?
- [ ] `of([])` có đúng là “một kết quả danh sách rỗng”, hay thực tế muốn hoàn tất không phát gì?
- [ ] Dữ liệu đã bị chụp tại thời điểm khai báo luồng, hay phải lấy mới khi subscribe?
- [ ] Nếu dùng generator, mỗi subscription có iterator mới không?
- [ ] Nếu dùng Promise, ai khởi động công việc và ai có khả năng hủy công việc thật?
- [ ] Luồng có cần tiếp tục hoạt động sau khi một Promise reject không? `catchError` đã đặt đúng chỗ chưa?
- [ ] Component đã quản lý vòng đời subscription, ví dụ bằng `takeUntilDestroyed` hay `toSignal` trong ngữ cảnh Angular chưa?
- [ ] Nếu kết quả được lưu ở Signal/NgRx, việc ghi trạng thái có tránh dữ liệu đến muộn ghi đè dữ liệu mới không?
- [ ] Kiểm thử đã xét đúng số lần `next`, lỗi, hoàn tất và khác biệt đồng bộ/bất đồng bộ chưa?

**Ghi nhớ:** `of` biến **mỗi đối số** thành một lần phát; `from` biến **mỗi phần tử iterable** hoặc **kết quả của Promise** thành thông báo Observable. Cả hai giúp đưa dữ liệu vào RxJS, nhưng không tự tạo lịch sử trạng thái, không tự giữ cache và không tự hủy tác vụ Promise. Khi đưa vào Angular, cần kết hợp đúng với Signal, RxJS operator và NgRx để kiểm soát luồng cũng như các chuyển đổi trạng thái.
