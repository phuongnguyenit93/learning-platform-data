# Teardown và giải phóng tài nguyên khi subscription kết thúc

Trong Angular, `Observable` thường được dùng để biểu diễn sự kiện giao diện, kết quả HTTP, dữ liệu thời gian thực và những thay đổi trạng thái. Các luồng này có thể tạo hoặc nắm giữ tài nguyên: timer, event listener, kết nối mạng, bộ nhớ đệm và tác vụ bất đồng bộ. Nếu không xác định rõ việc dọn dẹp, một component đã biến mất vẫn có thể để lại tài nguyên đang hoạt động; hoặc một yêu cầu cũ vẫn tiêu tốn băng thông dù kết quả không còn được sử dụng.

Bài thuộc chương **Observable** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu lỗi thời và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là **teardown**: công việc giải phóng tài nguyên khi subscription không còn hoạt động.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt ba cách kết thúc một subscription: `complete`, `error` và `unsubscribe`.
2. Viết hàm teardown cho `new Observable(...)` để dọn timer, listener hoặc kết nối do nguồn tạo ra.
3. Dùng `finalize` để quan sát việc kết thúc luồng và phân biệt nó với callback `complete`.
4. Chọn đúng vòng đời tiêu thụ bằng `AsyncPipe`, `toSignal`, `takeUntilDestroyed` và các operator RxJS như `switchMap`.
5. Xác định trách nhiệm dọn tài nguyên khi nhiều consumer dùng chung một nguồn phát.
6. Viết kiểm thử xác nhận tài nguyên chỉ được tạo và giải phóng theo đúng hợp đồng vòng đời.

## 2. Subscription kết thúc như thế nào?

Trong RxJS, `subscribe()` tạo một `Subscription`, tức đại diện cho việc một consumer đang lắng nghe Observable. Với một Observable lạnh (*cold*), bước này cũng có thể bắt đầu công việc như gửi HTTP request hoặc khởi chạy timer. Nguồn phát có thể phát nhiều giá trị bằng `next()` cho đến khi một trong các tình huống sau xảy ra:

| Tình huống | Điều gì xảy ra? | Observer nhận callback nào? | Teardown có được chạy? |
| --- | --- | --- | --- |
| Nguồn gọi `complete()` | Luồng kết thúc bình thường, không còn phát giá trị. | `complete` | Có |
| Nguồn gọi `error(err)` | Luồng kết thúc do lỗi. | `error` | Có |
| Consumer gọi `subscription.unsubscribe()` | Consumer chủ động ngừng lắng nghe. | **Không tự gọi** `complete` hoặc `error` | Có |
| Operator hủy subscription phía trong | Ví dụ `switchMap` nhận một giá trị mới, bỏ yêu cầu trước. | Inner stream bị ngắt, **không đồng nghĩa** inner stream đã `complete` | Có, đối với inner subscription bị hủy |

**Teardown** là hàm hoặc tập hợp các hành động được RxJS thực thi khi subscription được đóng. Một teardown có thể chạy vì kết thúc tự nhiên, lỗi, hoặc hủy chủ động. Mọi nguồn hữu hạn như một HTTP request thành công thường tự hoàn tất; một nguồn dài hạn như event listener hay polling cần một chủ sở hữu rõ ràng quyết định khi nào ngừng.

```mermaid
flowchart TD
    A[Consumer subscribe] --> B[Thiết lập nguồn và tài nguyên]
    B --> C[Phát next zero hoặc nhiều lần]
    C --> D{Cách kết thúc?}
    D -->|complete| E[Gọi callback complete]
    D -->|error| F[Gọi callback error]
    D -->|unsubscribe| G[Không gọi callback complete]
    E --> H[Đóng subscription và chạy teardown]
    F --> H
    G --> H
    H --> I[Giải phóng timer, listener, request hoặc kết nối]
```

Một subscription đã đóng có thuộc tính `closed === true`; gọi `unsubscribe()` thêm lần nữa không làm cùng teardown chạy lặp lại. Cần nhớ rằng việc consumer hủy subscription **không đồng nghĩa** server đã ngừng xử lý công việc mà client gửi trước đó.

### `complete()` khác `unsubscribe()` ở điểm quan trọng nào?

```ts
import { Observable } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  subscriber.next(1);
  subscriber.next(2);

  return () => console.log('teardown');
});

const subscription = source$.subscribe({
  next: value => console.log('next', value),
  complete: () => console.log('complete'),
});

subscription.unsubscribe();

// next 1
// next 2
// teardown
// Không có dòng 'complete': nguồn không hề gọi subscriber.complete().
```

Ví dụ trên phát giá trị đồng bộ khi đăng ký. Hàm teardown được giữ lại đến khi gọi `unsubscribe()`. Nếu thêm `subscriber.complete()` vào sau hai lần `next`, RxJS đóng subscription và chạy teardown ngay; lệnh `unsubscribe()` phía dưới khi đó không tạo thêm lần dọn dẹp nào.

## 3. Viết teardown ở nơi tạo tài nguyên

Hàm truyền vào `new Observable(subscriber => { ... })` diễn tả **cách thiết lập nguồn**. Giá trị `return` của hàm này có thể là một hàm teardown, nơi trả lại mọi tài nguyên mà chính lần đăng ký đó đã cấp phát.

### Ví dụ: timer và DOM event listener

```ts
import { Observable } from 'rxjs';

type Activity =
  | { kind: 'click' }
  | { kind: 'heartbeat'; sequence: number };

function observeActivity(element: HTMLElement): Observable<Activity> {
  return new Observable<Activity>(subscriber => {
    let sequence = 0;

    const onClick = () => subscriber.next({ kind: 'click' });
    element.addEventListener('click', onClick);

    const timerId = setInterval(() => {
      subscriber.next({ kind: 'heartbeat', sequence: ++sequence });
    }, 1000);

    // Mỗi subscription có listener và timer riêng.
    return () => {
      clearInterval(timerId);
      element.removeEventListener('click', onClick);
    };
  });
}

const subscription = observeActivity(buttonElement).subscribe(event => {
  console.log(event);
});

// Khi phần giao diện không còn cần dữ liệu:
subscription.unsubscribe();
```

Hàm `observeActivity` nhận một `HTMLElement` có sẵn tên `buttonElement` tại nơi gọi. Đây là ví dụ giải thích hợp đồng thiết lập/dọn dẹp, **không phải** hướng dẫn tạo event listener thủ công trong mọi Angular component: khi chỉ cần DOM event hoặc timer, RxJS đã có `fromEvent(...)` và `interval(...)` tự quản lý cleanup tương ứng.

Nếu thêm `subscribe()` lần thứ hai vào Observable lạnh trên, sẽ có hai timer và hai listener. Hủy subscription đầu tiên chỉ dọn bộ tài nguyên của lần đăng ký đầu tiên. Nếu muốn chia sẻ **một nguồn** cho nhiều consumer, cần chủ động chọn cơ chế chia sẻ và quy tắc dừng nguồn ở phần sau.

### Teardown trả về, `Subscription.add()` và tính một lần

Ngoài trả về một callback, có thể gắn nhiều finalizer vào một `Subscription`:

```ts
import { Subscription } from 'rxjs';

const resources = new Subscription();

const timer = setInterval(() => console.log('tick'), 1000);
resources.add(() => clearInterval(timer));

const anotherSubscription = someObservable$.subscribe();
resources.add(anotherSubscription);

// Dừng cả timer và subscription con:
resources.unsubscribe();
```

`someObservable$` được giả định là Observable đã có sẵn. Cách này hữu ích khi phải quản lý **một nhóm tài nguyên có chung vòng đời**. Nếu `Subscription` cha đã đóng, một finalizer thêm vào sau đó được thực thi ngay; do vậy việc thêm tài nguyên trễ cần được thiết kế cẩn thận. Trong Angular, ưu tiên các cơ chế vòng đời khai báo sẵn để giảm nhu cầu duy trì một danh sách `Subscription` thủ công.

> **Nguyên tắc sở hữu:** Nguồn nào tạo timer, listener, request hoặc kết nối thì nguồn đó phải biết cách dọn chúng. Consumer quyết định lúc nào thôi sử dụng; teardown của producer chịu trách nhiệm thực hiện việc dọn dẹp.

## 4. `finalize`: quan sát mọi cách kết thúc

`finalize(callback)` là operator RxJS đăng ký một callback chạy khi subscription của đoạn luồng tương ứng kết thúc bởi `complete`, `error` hoặc `unsubscribe`. Nó đặc biệt hữu ích khi muốn đo thời gian, kết thúc một thao tác theo dõi tài nguyên, đóng một handle hoặc ghi log.

```ts
import { NEVER, of, throwError, finalize } from 'rxjs';

of('ok').pipe(
  finalize(() => console.log('complete -> finalize')),
).subscribe();

throwError(() => new Error('mất kết nối')).pipe(
  finalize(() => console.log('error -> finalize')),
).subscribe({ error: () => console.log('đã xử lý lỗi') });

const active = NEVER.pipe(
  finalize(() => console.log('unsubscribe -> finalize')),
).subscribe();

active.unsubscribe();
```

| Công cụ | Chạy khi nguồn `complete` | Chạy khi nguồn `error` | Chạy khi consumer `unsubscribe` | Mục đích |
| --- | --- | --- | --- | --- |
| `subscribe({ complete })` | Có | Không | Không | Xử lý sự kiện hoàn tất bình thường. |
| `subscribe({ error })` | Không | Có | Không | Xử lý lỗi đầu cuối của luồng. |
| `tap({ complete })` | Có | Không | Không | Quan sát sự kiện hoàn tất khi luồng đang chạy. |
| `finalize(callback)` | Có | Có | Có | Dọn dẹp hoặc ghi nhận việc kết thúc subscription. |
| Hàm teardown của `new Observable` | Có | Có | Có | Giải phóng tài nguyên do nguồn tạo ra. |

**Không dùng `finalize` để suy ra request đã thành công.** Nó cũng chạy khi request bị hủy hoặc lỗi. `finalize` không tự tạo cơ chế hủy: nó chạy **khi subscription đã kết thúc theo một cơ chế có sẵn**, chẳng hạn consumer unsubscribe, `switchMap` thay inner stream, hoặc nguồn hoàn tất.

### Vị trí `finalize` quyết định vòng đời nào đang được theo dõi

```ts
const requests$ = query$.pipe(
  switchMap(query => searchApi.search(query).pipe(
    finalize(() => console.log('Kết thúc yêu cầu', query)),
  )),
  finalize(() => console.log('Kết thúc subscription của cả chuỗi tìm kiếm')),
);
```

Giả định `query$` là Observable phát từ khóa và `searchApi.search(query)` trả Observable HTTP. `finalize` **bên trong** `switchMap` chạy mỗi khi yêu cầu riêng hoàn thành, lỗi hoặc bị thay bằng yêu cầu mới. `finalize` **bên ngoài** chạy khi toàn bộ subscription của chuỗi tìm kiếm kết thúc. Khi `query$` phát một từ khóa mới, nó có thể hủy request cũ nhưng **không** kết thúc subscription bên ngoài.

Một anti-pattern là đặt `finalize(() => loading.set(false))` lên một tài nguyên đang được thay liên tiếp rồi coi đó là state hiện tại của toàn màn hình. Cleanup của request cũ có thể xung đột với trạng thái request mới. Hãy biểu diễn `loading`, `ready`, `error` theo **yêu cầu đang có hiệu lực** trong cùng một luồng trạng thái.

## 5. Teardown trong vòng đời Angular

Trong Angular, câu hỏi thực tế là: **Ai giữ subscription và khi nào người đó biến mất hoặc thay đổi nhu cầu?**

| Consumer | Ai đăng ký Observable? | Ai dọn subscription? | Khi nào sử dụng? |
| --- | --- | --- | --- |
| Template `{{ stream$ \| async }}` | `AsyncPipe` | `AsyncPipe` khi view bị hủy hoặc đầu vào pipe đổi Observable | Hiển thị dữ liệu từ Observable. |
| Signal từ `toSignal(source$, ...)` | `toSignal` đăng ký ngay khi được gọi | Mặc định dọn theo `DestroyRef` của injection context | Component/service đọc dữ liệu như một Signal. |
| `source$.pipe(takeUntilDestroyed(destroyRef)).subscribe(...)` | Code gọi `subscribe()` | Operator `takeUntilDestroyed` khi context bị hủy | Side effect không phù hợp với template. |
| NgRx Effect | NgRx runtime đăng ký luồng effect | Runtime quản lý vòng đời đăng ký effect; operator xử lý hủy tác vụ con | Điều phối action và API theo vòng đời feature/ứng dụng. |

### 5.1. `AsyncPipe` là chủ subscription của template

```ts
@Component({
  selector: 'app-clock',
  standalone: true,
  imports: [AsyncPipe],
  template: `<p>Giây: {{ seconds$ | async }}</p>`,
})
export class ClockComponent {
  readonly seconds$ = interval(1000);
}
```

Đoạn này cần import `Component` từ `@angular/core`, `AsyncPipe` từ `@angular/common` và `interval` từ `rxjs`. `interval(1000)` tạo nguồn lạnh phát số tuần tự; `AsyncPipe` subscribe khi template sử dụng và unsubscribe khi view bị hủy. Subscription bị hủy làm timer bên dưới ngừng hoạt động. Component không cần thêm một lệnh `subscribe()` chỉ để đưa số lên màn hình.

### 5.2. `toSignal` giữ subscription cho một vòng đời injection

```ts
import { Component } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { interval, map } from 'rxjs';

@Component({
  selector: 'app-clock-signal',
  standalone: true,
  template: `<p>{{ seconds() }} giây</p>`,
})
export class ClockSignalComponent {
  readonly seconds = toSignal(
    interval(1000).pipe(map(value => value + 1)),
    { initialValue: 0 },
  );
}
```

`toSignal` bắt đầu đăng ký ngay khi được tạo, không đợi đến lần đầu `seconds()` được đọc. Mặc định Angular dọn subscription khi context sở hữu nó bị hủy. Chỉ nên tạo cầu nối một lần ở vị trí có chủ sở hữu rõ ràng, chẳng hạn field initializer của component. Không gọi `toSignal(...)` mỗi lần thực thi getter hoặc `computed(...)` vì có thể tạo những đăng ký không mong muốn. Tùy chọn `manualCleanup` thay đổi cách dọn mặc định và chỉ nên dùng khi đã nắm chắc vòng đời tự hoàn tất của nguồn.

### 5.3. Side effect tường minh: `takeUntilDestroyed`

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { switchMap } from 'rxjs';

@Component({ selector: 'app-order-panel', standalone: true, template: '' })
export class OrderPanelComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly orders = inject(OrdersApi);

  startListening(orderId$: Observable<string>): void {
    orderId$.pipe(
      switchMap(id => this.orders.getById(id)),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(order => this.auditOrder(order));
  }

  private auditOrder(order: Order): void {
    // Một side effect nghiệp vụ đã được định nghĩa ở component này.
  }
}
```

Ví dụ giả định đã import `Observable` từ `rxjs`, và có các kiểu `Order`, service `OrdersApi` khả dụng. Phương thức `startListening()` phải được gọi **một lần** cho mỗi vòng đời mong muốn; `takeUntilDestroyed` không tự chống lại việc gọi `subscribe()` nhiều lần. `switchMap` quản lý việc hủy HTTP cũ khi ID đổi, còn `takeUntilDestroyed` quản lý việc hủy toàn bộ chuỗi khi component bị hủy.

**Vị trí của operator có ý nghĩa.** Đặt `takeUntilDestroyed` **sau** `switchMap` như trên giúp unsubscribe cả luồng và inner request khi component bị hủy. Nếu đặt một operator kiểu `takeUntil` **trước** `switchMap`, việc hoàn tất nguồn ngoài không nhất thiết hủy inner Observable đang chạy: `switchMap` có thể chờ inner hiện tại hoàn thành. Với luồng dài hạn, điều này có thể giữ tài nguyên ngoài ý muốn. Thông thường, đặt operator dọn vòng đời ở cuối chuỗi tiêu thụ là lựa chọn dễ kiểm chứng.

### 5.4. `effect` của Signals cũng cần cleanup khi tạo tài nguyên

Signal và `computed` không tạo một `Subscription` RxJS chỉ vì được đọc. Tuy nhiên, một Angular `effect` có thể tạo timer hoặc listener. Khi đó dùng callback `onCleanup` để giải phóng tài nguyên **trước khi effect chạy lại** hoặc khi effect bị hủy:

```ts
import { Component, effect, input } from '@angular/core';

@Component({ selector: 'app-periodic-label', standalone: true, template: '' })
export class PeriodicLabelComponent {
  readonly label = input.required<string>();

  constructor() {
    effect(onCleanup => {
      const currentLabel = this.label();
      const timer = setInterval(() => console.log(currentLabel), 1000);

      onCleanup(() => clearInterval(timer));
    });
  }
}
```

Khi input `label` thay đổi và effect cần chạy lại, timer cũ được dọn trước khi tạo timer mới. Khi component bị hủy, Angular cũng dọn effect theo scope mặc định. Đây là cơ chế cleanup của Signals, không phải `finalize` của RxJS. Nếu công việc chủ yếu là ghép sự kiện và yêu cầu HTTP có thể hủy, `Observable` với `switchMap` thường diễn tả luồng rõ ràng hơn.

## 6. Ví dụ Angular: hủy tìm kiếm cũ và ổn định trạng thái

Giả sử người dùng nhập liên tiếp `rx` rồi `rxjs`. Chỉ kết quả của từ khóa mới nhất còn hợp lệ. Đồng thời, khi rời màn hình, mọi request đang được template sử dụng phải ngừng ở phía client.

```ts
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, Injectable, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Observable, of } from 'rxjs';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  finalize,
  map,
  startWith,
  switchMap,
} from 'rxjs/operators';

type Product = { id: number; name: string };
type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'ready'; query: string; items: Product[] }
  | { status: 'error'; query: string; message: string };

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products', { params: { q: query } });
  }
}

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  template: `
    <input [formControl]="query" placeholder="Tìm sản phẩm" />
    @if (state$ | async; as state) {
      @switch (state.status) {
        @case ('idle') { <p>Nhập từ khóa để tìm kiếm.</p> }
        @case ('loading') { <p>Đang tìm: {{ state.query }}</p> }
        @case ('error') { <p>{{ state.message }}</p> }
        @case ('ready') {
          <p>Tìm thấy {{ state.items.length }} sản phẩm.</p>
          @for (item of state.items; track item.id) {
            <p>{{ item.name }}</p>
          }
        }
      }
    }
  `,
})
export class ProductSearchComponent {
  private readonly api = inject(ProductApi);
  readonly query = new FormControl('', { nonNullable: true });

  readonly state$: Observable<SearchState> = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query => {
      if (query === '') {
        return of<SearchState>({ status: 'idle' });
      }

      return this.api.search(query).pipe(
        map(items => ({ status: 'ready', query, items } as SearchState)),
        catchError(() => of<SearchState>({
          status: 'error', query, message: 'Tìm kiếm thất bại.',
        })),
        startWith({ status: 'loading', query } as SearchState),
        finalize(() => console.debug('Subscription tìm kiếm đã kết thúc:', query)),
      );
    }),
  );
}
```

Với ví dụ này, ứng dụng đã cấu hình `provideHttpClient()` ở nơi khởi tạo. Toàn bộ trạng thái render được phát từ một Observable và chỉ có một `AsyncPipe` đăng ký. Không cần duy trì `isLoading` độc lập để rồi sửa cờ đó trong `finalize`.

| Mốc | Hoạt động | Teardown / trạng thái |
| --- | --- | --- |
| `t0` | Nhập `rx`, hết 250 ms ổn định | `switchMap` tạo request `rx`; state `loading(rx)`. |
| `t1` | Nhập `rxjs`, hết 250 ms ổn định trước khi `rx` trả lời | `switchMap` unsubscribe request `rx`, gọi cleanup và `finalize` của `rx`; bắt đầu `loading(rxjs)`. |
| `t2` | Request `rxjs` trả về | State `ready(rxjs, items)`; request hoàn tất và `finalize` chạy. |
| `t3` | Rời component khi còn một request mới đang chạy | `AsyncPipe` unsubscribe, teardown HTTP phía client và `finalize` của request hiện tại chạy. |

**Lưu ý về debounce:** `debounceTime(250)` làm giá trị mới chỉ đến `switchMap` sau 250 ms không có thay đổi. Vì vậy, request cũ **chưa bị hủy ngay ở phím gõ đầu tiên**; nó bị hủy khi giá trị mới đi qua debounce. Nếu yêu cầu sản phẩm là vô hiệu hóa kết quả ngay khi người dùng bắt đầu gõ, cần thiết kế riêng tín hiệu vô hiệu hóa/cancel từ các sự kiện nhập thô thay vì giả định `debounceTime` tự hủy request tại thời điểm gõ.

`HttpClient` cung cấp Observable thường hoàn tất sau một response. Unsubscribe khi request chưa hoàn tất thường hủy hoạt động HTTP phía client; việc backend đã bắt đầu xử lý vẫn có thể tiếp diễn. Với lệnh ghi dữ liệu, không dùng việc hủy subscription làm bảo đảm transaction đã được hoàn tác.

## 7. Teardown khi có nhiều consumer hoặc nguồn dùng chung

Một `Observable` lạnh tạo timer/HTTP riêng cho từng subscription. Khi dùng `share()` hoặc cách chia sẻ có `refCount`, nhiều consumer có thể cùng nhận giá trị từ một lần đăng ký tới nguồn. Lúc đó cần phân biệt **hủy consumer** và **đóng nguồn dùng chung**.

```ts
import { Observable, share } from 'rxjs';

let started = 0;
let stopped = 0;

const shared$ = new Observable<number>(subscriber => {
  started++;
  const timer = setInterval(() => subscriber.next(Date.now()), 1000);

  return () => {
    stopped++;
    clearInterval(timer);
  };
}).pipe(share());

const first = shared$.subscribe();
const second = shared$.subscribe();
// started === 1; một timer cho hai consumer đồng thời.

first.unsubscribe();
// stopped === 0; consumer thứ hai vẫn dùng timer.

second.unsubscribe();
// stopped === 1; không còn consumer, source teardown chạy.
```

Với `share()` mặc định, nguồn đang hoạt động được unsubscribe khi số subscriber giảm về 0. Khi cần phát lại giá trị gần nhất cho consumer mới, có thể chọn `shareReplay({ bufferSize: 1, refCount: true })`; với nguồn dài hạn, `refCount: true` thường quan trọng để khi không còn consumer thì kết nối upstream không bị giữ mãi. Chiến lược cache sau khi nguồn **đã hoàn tất** có thể khác với nguồn còn sống, vì vậy cần mô tả rõ thời hạn lưu cache.

Đối với WebSocket hoặc listener dùng toàn ứng dụng, một service có thể chủ động sở hữu kết nối độc lập với số lượng component đang quan sát. Khi một component unsubscribe, chỉ phần lắng nghe của component đó phải kết thúc; việc có đóng socket hay không là hợp đồng của service. Gọi `socket.close()` từ mỗi component sẽ làm hỏng nhu cầu của các consumer khác.

### NgRx Effect và thời điểm kết thúc tác vụ con

NgRx thường đăng ký Effect ở phạm vi feature hoặc ứng dụng. Rời một component không mặc nhiên hủy mọi HTTP do Effect đã bắt đầu. Khi tác vụ thực sự chỉ hợp lệ trong thời gian trang mở, có thể kết hợp action rời trang với `takeUntil` **bên trong** inner stream:

```ts
readonly load$ = createEffect(() => this.actions$.pipe(
  ofType(PageActions.opened),
  switchMap(({ id }) => this.api.load(id).pipe(
    map(data => ApiActions.loaded({ data })),
    catchError(() => of(ApiActions.failed())),
    takeUntil(this.actions$.pipe(ofType(PageActions.closed))),
    finalize(() => console.debug('Đã kết thúc request trang', id)),
  )),
));
```

Đoạn mã trên nằm trong một lớp Effect đã inject `Actions` và API; các action được giả định đã khai báo. `switchMap` hủy request trước khi `opened` mới tới, còn `takeUntil` hủy request đang chạy khi có `closed`. `finalize` ở inner stream ghi nhận cả ba kết cục: thành công, lỗi và hủy. Action `loaded` được phát cho reducer nếu kết quả hợp lệ; logic reducer xử lý state, thay vì cho cleanup tự quyết định “thành công” hay “thất bại”.

## 8. Kiểm thử teardown thực sự xảy ra

Đoạn code “có `unsubscribe()`” chưa chứng minh listener được tháo hoặc timer ngừng. Kiểm thử nên quan sát một dấu hiệu cụ thể của việc giải phóng nguồn: callback dọn dẹp chạy, số subscription thay đổi, yêu cầu HTTP bị hủy hoặc không còn consumer nghe sự kiện.

### 8.1. Callback teardown chạy đúng một lần

```ts
import { Observable } from 'rxjs';

describe('Observable teardown', () => {
  it('dọn tài nguyên một lần khi unsubscribe nhiều lần', () => {
    let cleaned = 0;
    const source$ = new Observable<number>(() => {
      return () => { cleaned++; };
    });

    const subscription = source$.subscribe();
    expect(cleaned).toBe(0);

    subscription.unsubscribe();
    subscription.unsubscribe();

    expect(cleaned).toBe(1);
    expect(subscription.closed).toBeTrue();
  });

  it('cũng dọn khi complete hoặc error', () => {
    let cleaned = 0;

    new Observable<void>(subscriber => {
      subscriber.complete();
      return () => { cleaned++; };
    }).subscribe();

    new Observable<void>(subscriber => {
      subscriber.error(new Error('test'));
      return () => { cleaned++; };
    }).subscribe({ error: () => undefined });

    expect(cleaned).toBe(2);
  });
});
```

Trường hợp `complete()`/`error()` ngay trong lúc `subscribe` đang thiết lập nguồn vẫn được dọn: RxJS nhận teardown trả về sau đó và thực hiện nó vì subscription đã đóng.

### 8.2. `switchMap` dọn inner stream cũ khi có đầu vào mới

```ts
import { Observable, Subject, switchMap } from 'rxjs';

it('hủy A khi chuyển sang B và hủy B khi consumer rời đi', () => {
  const ids$ = new Subject<string>();
  const released: string[] = [];

  const work = (id: string) => new Observable<string>(() => {
    return () => released.push(id);
  });

  const subscription = ids$.pipe(switchMap(work)).subscribe();

  ids$.next('A');
  expect(released).toEqual([]);

  ids$.next('B');
  expect(released).toEqual(['A']);

  subscription.unsubscribe();
  expect(released).toEqual(['A', 'B']);
});
```

Test này kiểm tra **thời điểm teardown**, khác với chỉ kiểm tra dữ liệu sau cùng. Trong bài kiểm thử tích hợp Angular HTTP, `HttpTestingController.expectOne(...)` trả `TestRequest` có thuộc tính `cancelled`: nếu hủy trước response, có thể xác nhận `requestA.cancelled === true` trước khi trả response cho `B`.

### 8.3. Các kịch bản cần có khi tích hợp Angular

| Kịch bản | Kỳ vọng |
| --- | --- |
| Ngắt component đang nghe `interval` hoặc `fromEvent` | Teardown chạy; callback không tiếp tục tác động đến view đã hủy. |
| HTTP `A` đang chờ, đầu vào đổi sang `B` | Inner `A` bị unsubscribe; không có state `ready(A)` từ response trễ; `B` bắt đầu. |
| HTTP hiện tại trả lỗi | Luồng phản ứng vẫn cho phép đầu vào mới nếu lỗi đã được `catchError` trong inner request. |
| Hai consumer đang nghe nguồn `share()` | Hủy người thứ nhất không đóng nguồn; hủy người thứ hai mới chạy teardown upstream. |
| Unsubscribe thủ công | Callback `complete` không bị gọi như thể nguồn hoàn thành. |
| Request ghi đã được server tiếp nhận | Hủy client không được xem là bằng chứng server đã hoàn tác thao tác. |

Test với timer nên dùng fake timer hoặc scheduler để kiểm soát thời gian; đừng để `setInterval` thật tiếp tục chạy trong test runner. Nếu dùng `HttpTestingController`, luôn hoàn tất hoặc xác nhận hủy các request mong đợi và gọi `verify()` để phát hiện request không được xử lý.

## 9. Sai lầm thường gặp khi cleanup

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ bỏ callback `next` mà không unsubscribe nguồn dài hạn | Timer/listener/request có thể tiếp tục tồn tại. | Dùng `AsyncPipe`, `toSignal` hoặc một cơ chế dọn khi destroy. |
| `subscribe()` lồng nhau vào HTTP khi input thay đổi | Request cũ tiếp tục chạy, có thể cập nhật dữ liệu lỗi thời. | Dùng `switchMap` với chính sách “mới nhất thắng”. |
| Chỉ dựa vào `complete` callback để dọn tài nguyên | Cleanup không chạy khi lỗi hoặc unsubscribe. | Trả về teardown ở producer hoặc dùng `finalize`. |
| `takeUntilDestroyed` nằm trước một higher-order mapping và cho rằng đã hủy mọi inner | Inner hiện tại có thể tiếp tục sau khi outer hoàn tất. | Đặt dọn vòng đời sau `switchMap` hoặc thiết kế cơ chế hủy inner tường minh. |
| Dùng `finalize` làm dấu hiệu thành công | Hủy hoặc lỗi cũng đánh dấu thành công. | State thành công đi theo emission hợp lệ, `finalize` chỉ dọn/ghi nhận kết thúc. |
| Chia sẻ nguồn nhưng để từng component tự đóng socket | Một component vô tình cắt kết nối consumer khác. | Service sở hữu vòng đời kết nối dùng chung. |
| `shareReplay` giữ nguồn dài hạn mà không xác định `refCount` | Upstream có thể được giữ sau khi mọi view đã rời đi. | Xác định rõ cần giữ kết nối hay dọn khi hết consumer. |
| Gọi `toSignal` lặp lại trong getter | Có thể phát sinh nhiều subscription với vòng đời khó kiểm soát. | Khởi tạo một lần trong injection context phù hợp. |

## 10. Bài thực hành: hợp đồng giải phóng tài nguyên cho dashboard

Một dashboard Angular hiển thị số liệu vận hành. Khi mở trang, component cần nhận nhịp cập nhật mỗi 5 giây, gọi HTTP lấy số liệu mới và hiển thị trong template. Người dùng có thể đổi bộ lọc từ `north` sang `south`, rời trang, hoặc mở cùng số liệu trong hai widget. Kết nối socket thông báo dùng chung cho thanh điều hướng và dashboard được quản lý ở service cấp ứng dụng.

**Nhiệm vụ:**

1. Vẽ đường đi từ bộ lọc và timer đến HTTP, state hiển thị, rồi đến consumer trong template. Ghi rõ ai tạo/dọn từng timer, subscription, request và socket.
2. Chọn operator để kết quả HTTP với bộ lọc cũ không ghi đè dữ liệu của bộ lọc mới. Xác định việc đổi bộ lọc và rời trang khác nhau ở điểm hủy nào.
3. Quyết định hai widget nên đăng ký HTTP độc lập hay chia sẻ một Observable, cùng điều kiện nào khiến upstream có thể kết thúc.
4. Đề xuất ít nhất bốn kiểm thử: đổi filter khi request chưa hoàn tất, rời trang khi timer đang hoạt động, hủy một trong hai widget đang dùng nguồn chia sẻ, và callback `finalize` khi request lỗi.

**Gợi ý tự đối chiếu:** Xây dựng một luồng trạng thái cho filter hiện tại với `switchMap` để thay công việc của filter cũ; bên trong có thể dùng `timer(0, 5000)` để lấy dữ liệu định kỳ và một `switchMap` nữa cho request HTTP, tùy chính sách cho phép hủy request ở nhịp mới. `AsyncPipe` sở hữu subscription của template. Nếu hai widget thực sự dùng chung một nguồn và cùng vòng đời, `share()` hoặc `shareReplay` có `refCount` giúp chia sẻ upstream với điều kiện dừng rõ ràng. Socket cấp ứng dụng vẫn thuộc về service; việc dashboard bị hủy chỉ gỡ consumer của dashboard. Cần kiểm thử cả việc **không còn request/timer** lẫn việc **không phát state lỗi thời**.

## 11. Checklist khi review

- [ ] Mỗi lần `subscribe()` có chủ sở hữu và thời điểm kết thúc rõ ràng.
- [ ] Mỗi tài nguyên được tạo trong producer có teardown tương ứng.
- [ ] Đã phân biệt callback `complete` với teardown khi `unsubscribe`.
- [ ] `finalize` được đặt đúng cấp: inner request hay cả chuỗi consumer.
- [ ] Nguồn dài hạn được dọn khi component/service ngừng cần dữ liệu.
- [ ] Hủy do thay đầu vào và hủy do destroy được kiểm soát độc lập.
- [ ] Có chính sách riêng cho nguồn dùng chung, cache và kết nối socket.
- [ ] Đã kiểm thử teardown một lần, hủy request cũ, lỗi và consumer cuối cùng.

**Ghi nhớ:** `subscribe()` là lúc consumer bắt đầu sử dụng nguồn; `unsubscribe()` là tín hiệu consumer ngừng sử dụng; **teardown là trách nhiệm của nguồn trong việc thu hồi tài nguyên mà nguồn đã tạo**. Khi ghép Angular Signals, RxJS và NgRx, hãy thiết kế cả đường tạo tài nguyên lẫn đường dọn tài nguyên trước khi cho luồng chạy lâu dài.
