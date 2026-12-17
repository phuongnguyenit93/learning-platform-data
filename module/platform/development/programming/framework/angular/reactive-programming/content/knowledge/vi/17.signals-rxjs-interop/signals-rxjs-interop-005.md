# Quản lý vòng đời subscription do cơ chế chuyển đổi tạo ra

Trong Angular, **Signals** biểu diễn trạng thái đồng bộ có thể đọc hiện tại, còn **RxJS Observables** biểu diễn chuỗi giá trị theo thời gian. Hai hàm `toSignal` và `toObservable` trong `@angular/core/rxjs-interop` cho phép đưa dữ liệu qua lại giữa hai mô hình. Nhưng một dòng code chuyển đổi ngắn có thể **tạo subscription, effect và quan hệ sở hữu tài nguyên** mà người viết không nhìn thấy ngay.

Ví dụ: `toSignal(http.get(...))` có thể bắt đầu HTTP request ngay khi lời gọi chuyển đổi được thực hiện; nó không đợi template đọc Signal. Ngược lại, `toObservable(querySignal)` sử dụng một effect gắn với Angular injection context và một nguồn Observable cho consumer: **vòng đời của effect không đơn giản đồng nhất với vòng đời từng subscriber của Observable đó**.

Bài học thuộc chương **Signals và RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trọng tâm là quản lý các subscription và effect do cơ chế chuyển đổi tạo ra trong Angular, gắn với tổ chức state/event, dữ liệu đồng bộ và bất đồng bộ, hủy request cũ, xử lý lỗi và kiểm thử các chuyển trạng thái.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích chính xác **`toSignal` subscribe lúc nào**, auto-unsubscribe theo vòng đời nào và điều gì thay đổi khi dùng `manualCleanup`.
- Giải thích **`toObservable` tạo effect trong injection context**, phát ra Observable cho subscriber và tại sao unsubscribe subscriber không đồng nghĩa hủy effect bằng cùng một lệnh.
- Phân biệt **vòng đời component, view, feature injector, root injector và subscription** khi chuyển đổi qua lại.
- Tránh tạo **nhiều subscription vào cùng cold Observable** chỉ vì gọi `toSignal` nhiều lần; quyết định lúc nào cần `shareReplay`.
- Chọn `initialValue`, `requireSync`, `AsyncPipe` và `takeUntilDestroyed` theo tính chất nguồn.
- Xử lý lỗi, complete, cancellation và timing của `toObservable` mà không nhầm Signal state với event phải xử lý từng lần.
- Xây dựng một component tìm kiếm Signals ↔ RxJS có HTTP cancellation đúng scope và test chứng minh teardown.
- Thiết kế kiểm thử số subscription, lifecycle của bridge, lỗi, thứ tự response và trạng thái sau khi component bị hủy.

## 1. Trước khi chuyển đổi, xác định ai sở hữu nguồn

Một Signal và một Observable có hai cách tương tác khác nhau:

~~~ts
import { signal } from '@angular/core';
import { Subject } from 'rxjs';

const keyword = signal('angular');
const reloadClicks = new Subject<void>();

// Signal: đọc trạng thái tại thời điểm này.
console.log(keyword()); // angular

// Event: mỗi .next() biểu diễn một lần hành động.
reloadClicks.next();
reloadClicks.next();
~~~

Signal trả về **giá trị hiện tại** khi gọi `keyword()`; hai lần `set('angular')` liên tiếp không mặc nhiên là hai command. `Subject<void>` biểu diễn mỗi lần nhấn Tải lại độc lập, kể cả khi các tham số truy vấn không đổi.

Khi chuyển đổi, luôn hỏi ba câu:

1. **Nguồn thuộc ai?** Một component, feature service, root service hay một thao tác bất đồng bộ?
2. **Consumer tồn tại tới khi nào?** Chỉ khi view hiển thị, trong toàn component, qua nhiều route hay suốt phiên đăng nhập?
3. **Khi consumer biến mất, công việc nguồn có cần dừng không?** HTTP tìm kiếm thường có thể dừng; một giao dịch lưu cần hoàn tất có thể cần owner dài hơn view và cơ chế xác nhận server.

### 1.1. Các cơ chế và tài nguyên chúng tạo ra

| Cơ chế | Lúc bắt đầu | Tài nguyên chính | Cách kết thúc thông thường |
| --- | --- | --- | --- |
| `observable$.subscribe(...)` | Khi gọi subscribe | Subscription vào Observable | `unsubscribe` hoặc nguồn complete/error |
| `AsyncPipe` | Khi pipe hoạt động trong view | Subscription thuộc view | View bị hủy hoặc Observable reference đổi |
| `toSignal(observable$)` | **Ngay khi gọi `toSignal`** | Subscription vào Observable | Mặc định theo `DestroyRef` của injection context |
| `toObservable(sourceSignal)` | Khi **gọi `toObservable`** trong injection context | Effect theo dõi Signal + Observable có thể subscribe | Effect gắn với injector sở hữu; consumer tự quản lý subscription |
| `takeUntilDestroyed(destroyRef)` | Khi có subscription vào pipeline | Cơ chế kết thúc subscription khi owner destroy | DestroyRef phát tín hiệu hủy |
| `computed(() => ...)` | Được tính khi cần đọc | Giá trị dẫn xuất đồng bộ, không phải HTTP subscription | Dependency theo Signal, không cần `unsubscribe` thủ công |
| `effect(onCleanup => ...)` | Theo lịch effect của Angular | Effect và có thể có resource do callback tạo | Theo context; cleanup khi rerun/destroy |

**Một bridge có thể đồng thời có nhiều vòng đời.** Ví dụ `toObservable` tạo effect thuộc service, trong khi các consumer `AsyncPipe` của component có subscription riêng. Một component bị hủy chưa chắc làm service bị hủy.

## 2. `toSignal`: subscribe ngay, không phải khi template đọc

Ví dụ cơ bản:

~~~ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';

interface Profile {
  id: string;
  displayName: string;
}

@Component({
  selector: 'app-profile',
  standalone: true,
  template: `
    @if (profile(); as data) {
      <h2>{{ data.displayName }}</h2>
    } @else {
      <p>Đang tải hồ sơ...</p>
    }
  `,
})
export class ProfileComponent {
  private readonly http = inject(HttpClient);

  readonly profile = toSignal(
    this.http.get<Profile>('/api/me'),
    { initialValue: null as Profile | null },
  );
}
~~~

Giả định ứng dụng đã cấu hình `provideHttpClient()`. Khi Angular tạo instance của `ProfileComponent`, lời gọi `toSignal` trong field initializer **subscribe ngay** vào Observable HTTP. Request có thể bắt đầu **trước lần render đầu**. Template đọc `profile()` chỉ tiêu thụ giá trị đã được bridge giữ; nó không tạo một HTTP subscription mới mỗi lần render.

### 2.1. Chuỗi sự kiện

~~~text
Angular tạo ProfileComponent
    |
    v
Khởi tạo field profile = toSignal(http.get(...))
    |
    +--> Subscribe ngay vào HttpClient Observable
    |         |
    |         +--> HTTP được bắt đầu phía client
    |
    v
Signal profile() hiện là null
    |
    +--> Response đến: profile() = object
    |
    +--> Nguồn HTTP complete: Signal giữ giá trị cuối
    |
    v
Component bị destroy
    |
    +--> Angular cleanup subscription do toSignal sở hữu
~~~

Với HTTP request hữu hạn đã complete, subscription thường đã kết thúc từ trước khi component destroy. Với một nguồn vô hạn như `interval` hoặc WebSocket Observable, việc dọn theo component đặc biệt quan trọng.

### 2.2. Mặc định `toSignal` gắn vào ngữ cảnh nào?

Mặc định `toSignal` cần **injection context** để lấy `DestroyRef`; trong component field initializer hoặc constructor Angular, context thường có sẵn. Subscription được tự dọn khi context sở hữu nó bị destroy.

Nếu gọi `toSignal` trong một hàm tiện ích nằm ngoài injection context, cần chuyển vào một ngữ cảnh hợp lệ hoặc truyền `injector` tường minh:

~~~ts
import { Injector, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

export class ExampleComponent {
  private readonly injector = inject(Injector);

  createReadableValue(source$: Observable<number>) {
    return toSignal(source$, {
      initialValue: 0,
      injector: this.injector,
    });
  }
}
~~~

Đây là minh họa về **injector**; method chỉ có ý nghĩa khi `ExampleComponent` được Angular tạo và sở hữu đúng injector. **Không gọi method này lặp nhiều lần trong template**, vì mỗi lần gọi tạo một subscription mới. Nên khởi tạo bridge **một lần theo owner** rồi tái sử dụng Signal.

### 2.3. `toSignal` không phải là phép biến đổi thuần không có tác dụng phụ

~~~ts
// Hai lời gọi riêng có thể tạo hai HTTP subscriptions:
readonly first = toSignal(this.http.get('/api/stats'), {
  initialValue: null,
});

readonly second = toSignal(this.http.get('/api/stats'), {
  initialValue: null,
});
~~~

Mỗi `toSignal` subscribe riêng. Vì `HttpClient.get` thường là nguồn **cold**, có thể có hai request giống nhau.

Ngay cả khi dùng **cùng một Observable object**, vẫn có thể có hai subscription nếu nguồn đó cold:

~~~ts
const request$ = this.http.get('/api/stats');

const first = toSignal(request$, { initialValue: null });
const second = toSignal(request$, { initialValue: null });
~~~

Giải pháp đầu tiên không phải ngay lập tức thêm một operator phức tạp, mà là **chỉ tạo một bridge** nếu các consumer cần cùng state:

~~~ts
readonly stats = toSignal(this.http.get('/api/stats'), {
  initialValue: null,
});

// Cùng dùng stats() ở nhiều nơi.
~~~

## 3. Chọn `initialValue` và `requireSync` đúng hợp đồng nguồn

Observable không phải lúc nào cũng phát giá trị ngay khi được subscribe. Trong khi đó, Signal luôn có một giá trị có thể đọc hoặc phải có một quy tắc rõ khi chưa có giá trị.

### 3.1. HTTP và nguồn bất đồng bộ: cần trạng thái ban đầu

~~~ts
interface Product {
  id: number;
  name: string;
}

const products = toSignal(
  http.get<Product[]>('/api/products'),
  { initialValue: null as Product[] | null },
);
~~~

Ban đầu `products() === null` biểu thị **chưa có kết quả**, không phải “đã tải thành công danh sách rỗng”. Khi HTTP trả `[]`, đó là **kết quả thành công rỗng**.

Một cách rõ hơn là chuyển HTTP thành view-model:

~~~ts
type LoadState =
  | { kind: 'loading' }
  | { kind: 'ready'; items: Product[] }
  | { kind: 'error'; message: string };

const state = toSignal(
  http.get<Product[]>('/api/products').pipe(
    map((items): LoadState => ({
      kind: 'ready',
      items,
    })),
    catchError(() => of<LoadState>({
      kind: 'error',
      message: 'Không tải được sản phẩm.',
    })),
  ),
  { initialValue: { kind: 'loading' } as LoadState },
);
~~~

Đoạn thứ hai giả định đã import `map`, `catchError` và `of` từ RxJS. Một state có kiểu giúp phân biệt **loading**, **success/empty** và **error**, tránh lấy `[]` làm fallback cho lỗi rồi làm người dùng tưởng không có dữ liệu.

### 3.2. Nguồn phát đồng bộ: `requireSync: true`

Nếu **hợp đồng nguồn bảo đảm phát ngay trong lúc subscribe**, có thể dùng `requireSync: true` để không cần initial value:

~~~ts
import { BehaviorSubject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

const count$ = new BehaviorSubject(5);

const count = toSignal(count$, {
  requireSync: true,
});

console.log(count()); // 5
~~~

`BehaviorSubject` có giá trị hiện tại và phát đồng bộ khi đăng ký, nên phù hợp. `requireSync` là một **assertion runtime**: nếu nguồn không phát giá trị đồng bộ khi subscribe, `toSignal` có thể ném lỗi. **Đừng dùng `requireSync: true` cho HTTP GET** chỉ để né kiểu `undefined` hoặc `null`.

Nếu không truyền `initialValue` và cũng không yêu cầu đồng bộ, trước emission đầu `toSignal` có thể trả `undefined`; hãy phản ánh điều đó trong template/kiểu dữ liệu.

### 3.3. Phân biệt có giá trị ban đầu với có dữ liệu hợp lệ

Một `BehaviorSubject<Product[]>([])` có giá trị ngay, nhưng `[]` không cho biết liệu ứng dụng **đã tải thành công** hay **chưa từng tải**. `requireSync` giải quyết bài toán timing của subscription, **không** giải quyết trạng thái nghiệp vụ. Với load data nên giữ state rõ.

## 4. `toSignal` và chính sách cleanup mặc định

Giả sử một nguồn liên tục phát:

~~~ts
import { interval, map } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

readonly seconds = toSignal(
  interval(1000).pipe(
    map(value => value + 1),
  ),
  { initialValue: 0 },
);
~~~

Đặt trong component, lời gọi `toSignal` tạo một subscription cho `interval`. Khi component bị hủy, Angular tự unsubscribe theo injection context mặc định; cơ chế timer do RxJS source sở hữu được dọn.

**Điều quan trọng:** `toSignal` không trả về một `Subscription` cho ta tùy ý `unsubscribe()`. Nếu cần bắt đầu/dừng một phần công việc **nhiều lần trong cùng một component**, hãy mô hình hóa nguồn bật/tắt bằng RxJS (chẳng hạn `switchMap` theo trạng thái điều khiển), hoặc tạo/hủy một owner có vòng đời riêng.

### 4.1. Khi component sống nhưng công việc đã không còn cần

Một subscription sống tới khi component destroy vẫn có thể quá lâu nếu tác vụ chỉ cần tồn tại trong một **chế độ** của UI.

Ví dụ, chỉ cần đồng hồ khi chế độ đếm ngược bật:

~~~ts
import { signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { interval, map, of, switchMap } from 'rxjs';

// Các field nằm trong component Angular:
readonly running = signal(false);

readonly ticks = toSignal(
  toObservable(this.running).pipe(
    switchMap(isRunning =>
      isRunning
        ? interval(1000).pipe(map(value => value + 1))
        : of(0),
    ),
  ),
  { initialValue: 0 },
);
~~~

Khi `running` chuyển false, `switchMap` unsubscribe inner `interval` cũ. Khi chuyển true, một interval mới được tạo. Khi component bị destroy, `toSignal` dọn subscription toàn pipeline; effect do `toObservable` tạo cũng thuộc injection context của component.

Đây là **hai tầng cleanup**:

- **Đổi chế độ trong khi component còn sống:** `switchMap` dọn công việc inner không còn cần.
- **Component bị hủy:** lifecycle Angular dọn subscription và effect thuộc component.

`takeUntilDestroyed` không tự thay thế hành vi “đổi mode thì hủy interval”; nó chỉ kết thúc subscription khi owner bị destroy.

## 5. `manualCleanup`: chủ động bỏ auto-unsubscribe có điều kiện

`toSignal` có option `manualCleanup: true`. Khi bật, bridge **không đăng ký cleanup theo `DestroyRef`** và để subscription tiếp tục cho tới khi Observable tự hoàn tất (hoặc kết thúc vì error/teardown của chính nguồn).

~~~ts
import { of } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Nguồn hữu hạn hoàn tất đồng bộ:
const result = toSignal(of(1, 2, 3), {
  requireSync: true,
  manualCleanup: true,
});

console.log(result()); // 3
~~~

Trong ví dụ này, `of` tự complete, nên không có subscription vô hạn tồn tại. `manualCleanup` có thể phù hợp với một nguồn hữu hạn được chủ động thiết kế để hoàn tất độc lập với component, nhưng **không nên là lựa chọn mặc định**.

### 5.1. Rủi ro khi nguồn không tự hoàn tất

~~~ts
// Không nên dùng bừa bãi cho nguồn dài hạn:
const value = toSignal(interval(1000), {
  initialValue: 0,
  manualCleanup: true,
});
~~~

`interval` không tự complete. Vì không có cleanup tự động theo owner, subscription có thể tiếp tục hoạt động sau khi component/view không còn cần nó. Không có một Subscription public trả ra từ `toSignal` để tự gọi unsubscribe sau đó. Đây là nguy cơ giữ timer/tài nguyên và closure không cần thiết.

Nếu thực sự cần một nguồn sống dài hơn component, tốt hơn là **đặt owner ở service/feature có vòng đời đúng** hoặc tạo một cơ chế shutdown công khai. Chọn đúng owner thường rõ ràng hơn “đánh đổi” cleanup bằng `manualCleanup`.

### 5.2. Không hiểu `manualCleanup` là “tự hủy thủ công được”

Tên option dễ gây hiểu nhầm. Nó có nghĩa là **không dùng cơ chế tự dọn của `toSignal` theo injector**, không phải tự động cấp cho caller một hàm `dispose`. Nếu có nhu cầu điều khiển hủy thủ công theo event, thiết kế Observable nguồn với `takeUntil`/`switchMap` hoặc một owner có khả năng ngừng, và kiểm thử teardown.

### 5.3. So sánh nhanh

| Nguồn | Nên chọn | Giải thích |
| --- | --- | --- |
| HTTP GET của màn hình | Mặc định auto-cleanup | Rời màn hình thì không cần phản hồi cũ cập nhật UI |
| `interval`/WebSocket thuộc component | Mặc định auto-cleanup | Nguồn không tự hoàn tất |
| Observable hữu hạn tự complete, có lý do tồn tại qua destroy | Cân nhắc `manualCleanup` với hợp đồng rõ | Chấp nhận subscription tiếp tục tới khi hoàn tất |
| Công việc nghiệp vụ cần bền qua reload hoặc tab đóng | Không giải quyết chỉ bằng `manualCleanup` | Cần owner/queue/đảm bảo phía server |
| Nguồn cần bật/tắt nhiều lần trong component | `switchMap`/teardown tại source | Hủy từng công việc mà không hủy cả component |

**Đừng dùng `manualCleanup` để che một lỗi quyền sở hữu.** Cần xác định nguồn nào phải sống lâu và vì sao, rồi giao nó cho owner phù hợp.

## 6. `toObservable`: bridge tạo effect và một nguồn Observable

Chiều chuyển đổi ngược lại:

~~~ts
import { Component, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-filter-state',
  standalone: true,
  template: `
    <button (click)="category.set('books')">Sách</button>
    <button (click)="category.set('devices')">Thiết bị</button>
    <p>Danh mục: {{ category() }}</p>
  `,
})
export class FilterStateComponent {
  readonly category = signal('books');
  readonly category$ = toObservable(this.category);
}
~~~

`toObservable` sử dụng **effect** để quan sát Signal rồi phát giá trị sang Observable (có thể phát lại giá trị mới nhất cho subscriber). Effect cần **injection context**, giống như các effect Angular thông thường.

### 6.1. Phân biệt hai vòng đời

Đối với `category$`:

- **Effect nội bộ:** được tạo khi gọi `toObservable`, theo dõi `category` và gắn với injector của nơi tạo bridge.
- **Observable subscriber:** được tạo mỗi khi consumer gọi `category$.subscribe(...)`, dùng `AsyncPipe` hoặc chuyển qua `toSignal`.

Khi một consumer unsubscribe, nó ngừng nhận giá trị. **Không nên giả định rằng thao tác unsubscribe một consumer cũng hủy effect nội bộ của `toObservable`.** Effect thuộc injection context của bridge và được hủy theo vòng đời của context đó. Nếu `category$` được tạo trong root service, effect có thể tồn tại suốt vòng đời root service, ngay cả khi một component từng dùng nó đã biến mất.

~~~mermaid
flowchart TD
  A[Signal category] --> B[toObservable tạo effect]
  C[Injector tạo bridge] -->|Sở hữu vòng đời| B
  B --> D[Observable category$]
  D --> E[Subscriber A / AsyncPipe]
  D --> F[Subscriber B / RxJS pipeline]
  E -->|View destroy| G[Unsubscribe A]
  F -->|Consumer destroy| H[Unsubscribe B]
  C -->|Injector destroy| I[Destroy effect]
~~~

**Không đánh đồng:** `category$` là Observable; từng subscriber của nó có lifecycle riêng, còn effect nội bộ cần được dọn theo **owner của bridge**.

### 6.2. Nơi tạo bridge quyết định lifetime

Tạo ở component:

~~~ts
@Component({
  selector: 'app-search',
  standalone: true,
  template: `<p>{{ keyword() }}</p>`,
})
export class SearchComponent {
  readonly keyword = signal('');
  readonly keyword$ = toObservable(this.keyword);
}
~~~

Effect do `toObservable` tạo gắn với injection context của component. Khi component bị destroy, Angular dọn effect ấy.

Tạo ở root service:

~~~ts
import { Injectable, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Injectable({ providedIn: 'root' })
export class GlobalPreferences {
  readonly theme = signal<'light' | 'dark'>('light');
  readonly theme$ = toObservable(this.theme);
}
~~~

Effect gắn với injector sở hữu root service, nên **đóng một màn hình không hủy root service**. Điều này có thể hoàn toàn đúng nếu `theme$` là nguồn trạng thái toàn ứng dụng. Nó chỉ là vấn đề nếu bridge/nguồn thực chất thuộc một màn hình nhưng bị đặt nhầm scope root.

### 6.3. Dùng explicit injector ngoài injection context

~~~ts
import { Injector, inject } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { Signal } from '@angular/core';

export class AdapterComponent {
  private readonly injector = inject(Injector);

  bridge<T>(source: Signal<T>) {
    return toObservable(source, {
      injector: this.injector,
    });
  }
}
~~~

Method `bridge` chỉ nên tạo bridge theo chính sách owner, **không gọi lặp tùy tiện**. Mỗi lần gọi `toObservable` tạo một bridge/effect riêng, dù cùng source Signal, nên có thể nhân số hiệu ứng theo dõi nếu gọi trong getter, render hoặc vòng lặp.

## 7. Timing của `toObservable`: giá trị hiện tại, không phải mọi lệnh set

Một điểm khác biệt giữa Signals và RxJS là **lịch phát**.

`toObservable` lấy giá trị từ Signal qua cơ chế effect. Khi consumer subscribe, emission đầu **có thể đồng bộ nếu giá trị đã có sẵn** để replay, còn những emission sau được phát theo quá trình Angular ổn định state và chạy effect; chúng **có thể bất đồng bộ**.

~~~ts
readonly query = signal('a');
readonly query$ = toObservable(this.query);

changeQuickly(): void {
  this.query.set('ab');
  this.query.set('abc');
  this.query.set('angular');
}
~~~

Không nên khẳng định `query$` luôn phát đủ `ab`, `abc` và `angular`. Nếu nhiều cập nhật xảy ra trong cùng giai đoạn trước khi effect chạy, consumer có thể chỉ nhận trạng thái ổn định mới nhất.

### 7.1. Hệ quả đối với nghiệp vụ

| Yêu cầu | Nguồn phù hợp |
| --- | --- |
| Tự tải dữ liệu khi **truy vấn hiệu lực hiện tại** đổi | Signal/`computed` → `toObservable` → RxJS |
| Mỗi lần bấm Tải lại đều phải xử lý dù query không đổi | Một event stream `Subject<void>` hoặc handler rõ |
| Mỗi lệnh lưu đã chấp nhận phải được xử lý đúng lượt | Command event + operator điều phối, không dựa vào Signal state |
| Chỉ cần hiển thị giá trị latest | Signal/`computed` hoặc `toSignal` |
| Cần replay mọi bước trung gian như audit log | Event log có độ bền phù hợp, không dùng `toObservable` làm nhật ký |

### 7.2. Race khi vừa set Signal vừa phát click

Giả sử code thực hiện trong cùng một handler:

~~~ts
this.query.set('rxjs');
this.refreshClicks.next();
~~~

Nếu pipeline sử dụng `withLatestFrom(toObservable(this.query))`, latest Observable có thể vẫn là giá trị đã phát trước đó vì effect chưa kịp phát trạng thái mới. Nếu hợp đồng đòi **snapshot đúng tại thời điểm click**, hãy đọc trực tiếp Signal bên trong callback của event:

~~~ts
const reload$ = this.refreshClicks.pipe(
  switchMap(() => {
    const queryAtClick = this.query();

    return this.http.get('/api/search', {
      params: { q: queryAtClick },
    });
  }),
);
~~~

Đoạn này giả định các field nằm trong component đã có `http`, `query` và `refreshClicks`. Đây là khác biệt giữa **lấy trạng thái đồng bộ tại event** và **lấy emission mới nhất đã được bridge phát**.

## 8. Ví dụ Angular: tìm kiếm với một bridge và HTTP cancellation đúng scope

Yêu cầu giao diện:

1. Người dùng nhập từ khóa; state hiện tại là một Signal.
2. Sau khoảng ngừng nhập, gọi HTTP tìm kiếm.
3. Khi query hiệu lực mới được phát, hủy đăng ký request đọc dữ liệu cũ; chỉ hiển thị kết quả mới nhất.
4. Hiển thị `idle/loading/ready/error`; một lỗi HTTP không làm ngừng pipeline.
5. Khi component bị destroy, cả subscription do `toSignal` tạo và effect do `toObservable` tạo đều được dọn theo scope component.
6. Không gọi lại `toSignal` hoặc `toObservable` mỗi lần render.

### 8.1. Component hoàn chỉnh

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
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
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: Product[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-interop-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search">Tìm sản phẩm</label>
    <input
      id="search"
      [value]="query()"
      (input)="onQueryInput($event)"
    />

    <p>Từ khóa hiệu lực: "{{ normalizedQuery() }}"</p>

    @switch (state().kind) {
      @case ('idle') {
        <p>Nhập từ khóa để tìm kiếm.</p>
      }
      @case ('loading') {
        <p role="status">Đang tìm kiếm...</p>
      }
      @case ('ready') {
        <p>Đã tải {{ resultCount() }} sản phẩm.</p>
      }
      @case ('error') {
        <p role="alert">Không tải được kết quả.</p>
      }
    }
  `,
})
export class InteropSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = signal('');
  readonly normalizedQuery = computed(() =>
    this.query().trim(),
  );

  // Chuyển đổi duy nhất một lần, thuộc scope component.
  private readonly normalizedQuery$ = toObservable(
    this.normalizedQuery,
  );

  readonly state = toSignal(
    this.normalizedQuery$.pipe(
      debounceTime(250),
      distinctUntilChanged(),
      switchMap(query => {
        if (query === '') {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((items): SearchState => ({
            kind: 'ready',
            query,
            items,
          })),
          catchError(() => of<SearchState>({
            kind: 'error',
            query,
            message: 'Không tải được dữ liệu.',
          })),
          startWith({
            kind: 'loading' as const,
            query,
          }),
        );
      }),
    ),
    { initialValue: { kind: 'idle' } as SearchState },
  );

  readonly resultCount = computed(() => {
    const current = this.state();

    return current.kind === 'ready'
      ? current.items.length
      : 0;
  });

  onQueryInput(event: Event): void {
    const target = event.target as HTMLInputElement | null;

    if (target) {
      this.query.set(target.value);
    }
  }
}
~~~

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()`, API `GET /api/products?q=...` trả `Product[]`, và môi trường Angular hỗ trợ cú pháp template `@switch`.

### 8.2. Dòng chảy và trách nhiệm

~~~mermaid
flowchart TD
  A[Input event] --> B[query Signal]
  B --> C[normalizedQuery computed]
  C --> D[toObservable effect trong component injector]
  D --> E[debounceTime + distinctUntilChanged]
  E --> F[switchMap HTTP]
  F --> G[toSignal subscription thuộc component]
  G --> H[state Signal + resultCount computed]
  H --> I[Template]
  J[Component destroy] --> K[Dọn effect toObservable]
  J --> L[Unsubscribe toSignal pipeline]
  L --> M[Teardown HTTP còn chạy]
~~~

Giải thích:

- `normalizedQuery` là derived state đồng bộ. Khi query mới được nhập, Angular cập nhật Signal.
- `toObservable` phát theo lịch effect; các thay đổi liên tiếp có thể được gộp.
- `debounceTime(250)` giảm số lần gọi API khi gõ nhanh; `distinctUntilChanged` bỏ qua chuỗi hiệu lực trùng.
- `switchMap` điều phối các HTTP request **chỉ lấy mới nhất**. Hủy subscription HTTP cũ ở client không bảo đảm server chưa xử lý.
- `catchError` đặt **bên trong inner HTTP**, nên một request lỗi chỉ tạo `SearchState.error`; các query tiếp theo vẫn được xử lý.
- `toSignal` đăng ký pipeline ngay khi component được tạo và giữ state để template đọc.
- Khi component destroy, **hai cơ chế cleanup khác nhau** đều thuộc cùng context: effect của `toObservable` và subscription của `toSignal`.

### 8.3. Tại sao không tạo bridge trong template?

Không viết:

~~~ts
get results() {
  return toSignal(
    toObservable(this.normalizedQuery).pipe(
      switchMap(query => this.http.get('/api/products', {
        params: { q: query },
      })),
    ),
    { initialValue: null },
  );
}
~~~

Nếu getter bị gọi nhiều lần, mỗi lần tạo **effect mới, subscription mới và có thể HTTP mới**. Đoạn trên còn phụ thuộc injection context tại thời điểm getter chạy, vốn không được bảo đảm. Đây là anti-pattern.

Tạo các bridge **một lần trong field initializer hoặc constructor**, rồi dùng Signal đã có ở bất kỳ nơi nào cần render.

### 8.4. Khác biệt giữa view và component

Ẩn một phần template bằng CSS không destroy component, nên subscription do `toSignal` tạo trong component vẫn tiếp tục hoạt động. Nếu view/component thực sự bị tháo khỏi cây Angular, context của component được destroy và bridge theo scope đó được dọn.

Nếu sản phẩm muốn **dừng HTTP ngay khi panel ẩn dù component cha còn sống**, cần đặt bridge trong child component có thể tháo, hoặc điều phối trạng thái bật/tắt trong RxJS. Không nên chờ component destroy nếu thời điểm nghiệp vụ đòi dừng sớm hơn.

## 9. Khác nhau giữa lifecycle component, feature service và root service

Scope của injector là **quy tắc sở hữu**, không chỉ chi tiết DI.

| Nơi tạo bridge | Khi nào bridge thường được tạo? | Khi nào resource thường được dọn? | Phù hợp |
| --- | --- | --- | --- |
| Component field initializer | Khi tạo instance component | Khi instance bị destroy | State/HTTP phục vụ đúng một màn hình |
| Service trong `providers` của component | Khi service được inject dưới component | Khi injector/component scope đó kết thúc | Feature state cho một subtree |
| Service ở route/feature provider | Khi injector scope tương ứng được tạo | Khi scope injector bị destroy | State dùng giữa nhiều component trong feature |
| `providedIn: 'root'` | Khi root service được khởi tạo lần đầu | Theo lifetime root injector | State toàn ứng dụng |
| `AsyncPipe` trong một view | Khi view dùng pipe | Khi view/pipe bị hủy hoặc đổi nguồn | Dữ liệu chỉ cần hiển thị |
| `manualCleanup: true` ở `toSignal` | Khi gọi bridge | Khi nguồn tự kết thúc hoặc có teardown khác ở nguồn | Trường hợp hữu hạn có hợp đồng độc lập |

### 9.1. Service root trả Observable từ Signal

~~~ts
import { Injectable, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Injectable({ providedIn: 'root' })
export class ThemeStore {
  private readonly themeState = signal('light');

  readonly theme = this.themeState.asReadonly();
  readonly theme$ = toObservable(this.theme);

  setTheme(value: string): void {
    this.themeState.set(value);
  }
}
~~~

Component dùng `theme$ | async`:

~~~ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-theme-label',
  standalone: true,
  imports: [AsyncPipe],
  template: `<p>Giao diện: {{ store.theme$ | async }}</p>`,
})
export class ThemeLabelComponent {
  readonly store = inject(ThemeStore);
}
~~~

Khi `ThemeLabelComponent` bị hủy, `AsyncPipe` unsubscribe **consumer**. Nhưng effect trong `ThemeStore.theme$` được tạo theo lifetime **root service**; việc nó tiếp tục tồn tại phù hợp với state theme chung. Không nên tuyên bố có leak chỉ vì effect còn hoạt động sau khi một consumer rời màn hình.

### 9.2. Sai scope: một component tự tạo nhiều bridge trong root service

Nếu root service có method:

~~~ts
// Chỉ là mã minh họa anti-pattern:
watchQuery(source: Signal<string>) {
  return toObservable(source, {
    injector: this.rootInjector,
  });
}
~~~

Mỗi lần component gọi `watchQuery`, có thể tạo **một effect mới thuộc root injector** để theo dõi Signal thuộc component. Sau khi component bị hủy, effect thuộc root vẫn có thể giữ closure/reference tới Signal của component cho tới khi root injector kết thúc.

Vấn đề không phải `toObservable` “không cleanup”, mà là **giao một tài nguyên component cho owner root**. Hãy tạo bridge trong component/feature injector đúng scope, hoặc thiết kế API unsubscribe/shutdown có owner rõ; không ép hiệu ứng của một màn hình vào root để tránh phải suy nghĩ về lifecycle.

### 9.3. Root service có thể dùng `toSignal` an toàn khi nào?

Nếu một service root sở hữu một stream toàn ứng dụng, dùng `toSignal` ở service ấy có thể đúng: subscription theo root injector. Cần có quy tắc kết nối/logout và giới hạn chi phí nếu stream là nguồn dài hạn.

Nếu subscription chỉ nên tồn tại khi có consumer, có thể cân nhắc tạo Observable chia sẻ với `refCount` và để consumer cấp màn hình subscribe. Khi muốn share state bằng Signal ở root, phải chủ động chấp nhận rằng bridge có thể duy trì upstream suốt lifetime root, chứ không nhầm đó là hành vi tự tắt khi không ai đọc.

## 10. Nhiều consumer và trùng subscription sau chuyển đổi

`toSignal` không chia sẻ nguồn cold theo cách thần kỳ. Vấn đề tương tự `AsyncPipe`: hai consumer có thể gây hai request dù đều hiển thị cùng dữ liệu.

### 10.1. Hai bridge từ một cold Observable

~~~ts
import { defer, of } from 'rxjs';

let subscriptions = 0;

const source$ = defer(() => {
  subscriptions += 1;
  return of('ok');
});

const first = toSignal(source$, { initialValue: 'waiting' });
const second = toSignal(source$, { initialValue: 'waiting' });

expect(subscriptions).toBe(2);
~~~

Đoạn này phải chạy trong **Angular injection context** hoặc có `injector` tường minh; kiểm thử thực tế có thể dùng `TestBed.runInInjectionContext(...)`. Hai bridge là **hai subscription** dù cùng được cung cấp `source$`.

### 10.2. Tái sử dụng một Signal

Nếu nhiều component trong **cùng scope** đều cần một giá trị, cung cấp Signal từ service đúng owner rồi gọi nó nhiều lần:

~~~ts
@Injectable()
export class ProductFeatureStore {
  private readonly http = inject(HttpClient);

  readonly products = toSignal(
    this.http.get<Product[]>('/api/products'),
    { initialValue: [] as Product[] },
  );
}
~~~

Khi mỗi component con inject **cùng một `ProductFeatureStore`** được provide ở component cha, chúng dùng **cùng Signal và cùng subscription**. Tuy nhiên, `initialValue: []` ở ví dụ này không phân biệt “chưa tải” với “thành công rỗng”; trong giao diện thực tế nên dùng `LoadState`.

**Phạm vi DI quan trọng:** nếu provide `ProductFeatureStore` ở từng component con, mỗi con lại có một instance và một subscription HTTP; đó là hành vi riêng theo instance, không phải chia sẻ.

### 10.3. `shareReplay` khi thật sự cần nhiều Observable consumer

~~~ts
import { shareReplay } from 'rxjs';

readonly products$ = this.http.get<Product[]>('/api/products').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true,
  }),
);
~~~

Nhiều subscriber đồng thời vào `products$` có thể dùng chung upstream và nhận kết quả được replay. Khi không còn subscriber, `refCount` xử lý unsubscribing upstream theo quy tắc của toán tử; với nguồn đã complete, kết quả replay có thể được giữ lại, nên **không tự suy ra mỗi subscriber mới đều gọi HTTP lại**.

`shareReplay` là quyết định **cache/chia sẻ** cần xét độ mới dữ liệu, quyền truy cập và vòng đời; không phải thuốc chữa mọi trường hợp subscribe lặp. Đặc biệt, nếu pipeline có side effect quan trọng như thanh toán, cần owner nghiệp vụ rõ ràng thay vì dựa vào số lượng consumer.

### 10.4. Hai chiều chuyển đổi không loại bỏ chi phí

~~~ts
const stateSignal = signal(0);
const state$ = toObservable(stateSignal);
const stateAgain = toSignal(state$, { initialValue: 0 });
~~~

Kết quả `stateAgain()` có thể tương ứng với `stateSignal()` sau khi các emission đã ổn định, nhưng đường đi đã tạo **effect + subscription + scheduling**. Nếu chỉ cần dùng state trong component, **đọc `stateSignal()` trực tiếp** là đơn giản hơn.

Chỉ chuyển đổi khi có nhu cầu thực: dùng operator RxJS để debounce/cancel/merge hoặc API yêu cầu Observable, hay đưa kết quả Observable trở lại Signal cho template và `computed`.

## 11. `AsyncPipe` hay `toSignal`: ai giữ subscription?

Hai công cụ đều quản lý subscription, nhưng **thời điểm subscribe và owner khác nhau**.

~~~ts
// Component:
readonly products$ = this.http.get<Product[]>('/api/products');

// Template:
@if (products$ | async; as products) {
  <p>{{ products.length }} sản phẩm</p>
}
~~~

`AsyncPipe` subscribe khi pipe được dùng trong view và tự unsubscribe khi view bị hủy hoặc Observable tham chiếu thay đổi.

~~~ts
// Component field:
readonly products = toSignal(
  this.http.get<Product[]>('/api/products'),
  { initialValue: [] as Product[] },
);

// Template đọc products().
~~~

`toSignal` subscribe **khi field được khởi tạo** và mặc định dọn theo injection context, không phụ thuộc liệu template hiện tại có đọc `products()` hay không.

| Câu hỏi | `AsyncPipe` | `toSignal` |
| --- | --- | --- |
| Khi nào subscribe? | Khi pipe được tạo/đánh giá trong view | Ngay lúc gọi `toSignal` |
| Giá trị tiêu thụ ở đâu? | Template | TypeScript và template qua Signal |
| Khi view phụ bị tháo nhưng component còn sống? | Pipe trong view đó unsubscribe | Bridge ở component vẫn sống nếu component không destroy |
| Cần initial value rõ ràng? | Pipe thường trả `null` trước emission | Có thể dùng `initialValue`/`requireSync` |
| Hai lần dùng có nhân subscription? | Hai pipe instance có thể subscribe hai lần | Hai lời gọi `toSignal` subscribe hai lần |
| Có thể dùng `computed` trên kết quả? | Muốn dùng trực tiếp cần chuyển sang Signal | Có, vì đã là Signal |

**Khuyến nghị theo nhu cầu:** nếu dữ liệu chỉ được hiển thị bằng template, `AsyncPipe` có thể là cách trực tiếp. Nếu cần dùng giá trị async như state đồng bộ trong logic UI và `computed`, `toSignal` phù hợp hơn. Không nên dùng cả hai với cùng một nguồn cold nếu không chủ động chia sẻ.

## 12. Hủy công việc inner: bridge cleanup không thay quy tắc concurrency

Gắn subscription vào vòng đời component là cần thiết nhưng **không đủ** nếu một công việc phải bị hủy **trước khi component destroy**.

Ví dụ người dùng gõ nhiều từ khóa và chỉ cần kết quả truy vấn mới nhất:

~~~ts
readonly state = toSignal(
  toObservable(this.query).pipe(
    switchMap(query =>
      this.http.get<Product[]>('/api/search', {
        params: { q: query },
      }),
    ),
  ),
  { initialValue: [] as Product[] },
);
~~~

Ở đây có hai tầng:

1. `switchMap` unsubscribe HTTP request cũ khi query Observable phát giá trị mới (theo lịch effect).
2. `toSignal` unsubscribe toàn pipeline khi component bị hủy.

**Không thể thay `switchMap` bằng `toSignal`**: nếu dùng `mergeMap`, nhiều HTTP request vẫn có thể chạy cùng lúc trong khi component sống. Cũng không thể chỉ dùng `switchMap` mà bỏ owner lifecycle: nguồn dài hạn có thể còn hoạt động sau khi UI biến mất nếu subscription không được dọn.

### 12.1. Với command ghi, lựa chọn flattening phải theo nghiệp vụ

| Công việc | Operator thường phù hợp | Vì sao |
| --- | --- | --- |
| GET tìm kiếm chỉ cần dữ liệu mới nhất | `switchMap` | Hủy đăng ký request lỗi thời |
| Gửi biểu mẫu chỉ chấp nhận một lần khi bận | `exhaustMap` | Bỏ click mới trong lúc request đang chạy |
| Lưu tuần tự mọi bản thay đổi đã chấp nhận | `concatMap` | Xếp hàng theo thứ tự |
| Upload nhiều tệp độc lập có giới hạn song song | `mergeMap(upload, concurrency)` | Xử lý nhiều tác vụ cùng lúc |

**Hủy client không bảo đảm hoàn tác server.** Với POST/PUT quan trọng, cần idempotency, version/revision, xác nhận trạng thái hoặc queue bền nếu nghiệp vụ yêu cầu.

### 12.2. `takeUntilDestroyed` ở đâu trong higher-order pipeline?

Với subscription thủ công:

~~~ts
this.events$.pipe(
  switchMap(event => this.api.load(event)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(value => {
  this.result.set(value);
});
~~~

Đặt `takeUntilDestroyed` **sau `switchMap`** để khi owner destroy, toàn subscription bao gồm inner hiện hành được teardown.

Nếu đặt `takeUntilDestroyed` **trước `switchMap`**, outer có thể complete nhưng inner dài hạn vẫn hoạt động cho tới khi tự hoàn tất. Đây là một lỗi lifecycle dễ bỏ qua. Nếu dùng `toSignal` mặc định làm consumer cuối pipeline, nó tự dọn subscription theo context; không cần thêm `takeUntilDestroyed` chỉ để dọn cùng subscription ấy.

## 13. Lỗi và complete qua biên giới Observable → Signal

Một Observable có thể phát `next`, `error` hoặc `complete`. Signal không có ba loại thông báo tương ứng; nó giữ **một giá trị có thể đọc**.

### 13.1. Nguồn complete: Signal giữ giá trị cuối

~~~ts
import { of } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

const value = toSignal(
  of(1, 2, 3),
  { requireSync: true },
);

console.log(value()); // 3
~~~

Nguồn đã complete; lần đọc sau vẫn nhận giá trị cuối. `toSignal` không tự chuyển Signal về `undefined` khi nguồn complete. Nếu UI cần biết “đang thực hiện/đã hoàn tất”, hãy biểu diễn điều đó trong **state value** thay vì suy từ subscription bên ngoài.

### 13.2. Nguồn error: đọc Signal có thể ném lỗi

Nếu Observable được truyền vào `toSignal` phát error chưa được xử lý, lỗi có thể được **ném khi đọc Signal**. Điều này thường không tạo trải nghiệm lỗi tốt cho template.

Thay vì đưa thẳng HTTP error terminal qua bridge, hãy chuyển thành state:

~~~ts
type RequestVm =
  | { kind: 'loading' }
  | { kind: 'ready'; value: string }
  | { kind: 'error'; message: string };

const vm = toSignal(
  http.get<{ value: string }>('/api/value').pipe(
    map((response): RequestVm => ({
      kind: 'ready',
      value: response.value,
    })),
    catchError(() => of<RequestVm>({
      kind: 'error',
      message: 'Không tải được dữ liệu.',
    })),
  ),
  { initialValue: { kind: 'loading' } as RequestVm },
);
~~~

Cách này cho template một **giá trị lỗi có kiểu**, không để lỗi bật ra từ việc đọc `vm()`.

### 13.3. Đặt `catchError` bên trong từng request để giữ luồng lâu dài

~~~ts
const state$ = reloadClicks.pipe(
  switchMap(() =>
    api.load().pipe(
      map(data => ({ kind: 'ready' as const, data })),
      catchError(() => of({
        kind: 'error' as const,
        message: 'Không thể tải dữ liệu.',
      })),
    ),
  ),
);
~~~

`catchError` trong inner giúp một request lỗi không làm subscription của outer `reloadClicks` kết thúc. Nếu đặt `catchError` ở cuối toàn stream rồi thay bằng `of(errorVm)`, outer stream có thể complete và **lần nhấn Tải lại tiếp theo không còn được xử lý**.

### 13.4. `finalize` không có nghĩa thành công

`finalize` của Observable chạy khi complete, error hoặc unsubscribe. Nếu `switchMap` hủy request A do request B đến, `finalize` của A cũng chạy. Đừng để callback `finalize` của A tắt cờ loading hiện tại của B trong một shared state. Dùng state gắn với request ID/query hoặc phát `loading/ready/error` trong inner phù hợp.

## 14. Kiểm thử `toSignal` thật sự unsubscribe khi owner destroy

Vì lifecycle là chủ đề chính, test quan trọng nhất không chỉ assert `value()`, mà phải chứng minh **subscription đã được tạo, rồi được dọn đúng một lần**.

### 14.1. Observable đếm subscription và teardown

~~~ts
import { Observable } from 'rxjs';

let active = 0;
let started = 0;
let stopped = 0;

const counted$ = new Observable<number>(subscriber => {
  started += 1;
  active += 1;

  subscriber.next(10);

  return () => {
    active -= 1;
    stopped += 1;
  };
});
~~~

`counted$` phát một giá trị đồng bộ nhưng **không complete**, để subscription tiếp tục hoạt động và ta có thể quan sát teardown.

### 14.2. Test Angular component

~~~ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  template: `<p>{{ value() }}</p>`,
})
class CountedHostComponent {
  readonly value = toSignal(counted$, {
    initialValue: 0,
  });
}

it('toSignal subscribe ngay và dọn khi component bị hủy', () => {
  started = 0;
  stopped = 0;
  active = 0;

  TestBed.configureTestingModule({
    imports: [CountedHostComponent],
  });

  const fixture = TestBed.createComponent(CountedHostComponent);

  // Subscription đã tạo khi component được khởi tạo.
  expect(started).toBe(1);
  expect(active).toBe(1);
  expect(fixture.componentInstance.value()).toBe(10);

  fixture.detectChanges();
  fixture.destroy();

  expect(stopped).toBe(1);
  expect(active).toBe(0);
});
~~~

Test không cần chờ HTTP hay timer; nó kiểm tra trực tiếp **hợp đồng subscription** của `toSignal` và `DestroyRef`. Nếu fixture destroy không làm `active` về 0, nghĩa là owner hoặc cấu hình cleanup đang không đúng như kỳ vọng.

### 14.3. Tại sao test này tốt hơn chỉ nhìn DOM?

Một component có thể render “10” rồi biến mất khỏi DOM trong khi subscription nguồn vẫn tiếp tục sống. Test DOM đơn thuần không chứng minh teardown. Bộ đếm `active` và `stopped` cho thấy **số lần subscribe và unsubscribe** thực tế.

## 15. Kiểm thử tạo trùng subscription do nhiều bridge

Một test khác xác minh “một nguồn cold không tự được chia sẻ”:

~~~ts
import { Component } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { defer, of } from 'rxjs';
import { TestBed } from '@angular/core/testing';

let requested = 0;

const cold$ = defer(() => {
  requested += 1;
  return of('ready');
});

@Component({
  standalone: true,
  template: `<p>{{ first() }} / {{ second() }}</p>`,
})
class TwoBridgesComponent {
  readonly first = toSignal(cold$, {
    initialValue: 'waiting',
  });

  readonly second = toSignal(cold$, {
    initialValue: 'waiting',
  });
}

it('hai toSignal tạo hai subscription cold', () => {
  requested = 0;

  TestBed.configureTestingModule({
    imports: [TwoBridgesComponent],
  });

  const fixture = TestBed.createComponent(TwoBridgesComponent);

  expect(requested).toBe(2);

  fixture.destroy();
});
~~~

Mục tiêu của test là phát hiện việc tạo bridge lặp, không phải khẳng định cứ hai subscription là sai. Nếu hai công việc thực sự độc lập, hai subscription là hợp lệ. Nhưng nếu cả hai consumer chỉ cần cùng một snapshot, chia sẻ một Signal hoặc một upstream có `shareReplay` là rõ ràng hơn.

### 15.1. Kiểm thử `manualCleanup` theo tính chất nguồn

Với `manualCleanup: true` trên nguồn vô hạn, destroy component **không** làm `toSignal` tự unsubscribe theo context. Test có thể xác minh hành vi này bằng nguồn đếm `active` như mục 14, nhưng phải thiết kế cách kết thúc nguồn để không để test runner giữ timer hoặc subscription vĩnh viễn.

Một cách an toàn là dùng nguồn chủ động có thể complete và **complete ở cuối test**:

~~~ts
import { Subject } from 'rxjs';

const source = new Subject<number>();

// Ví dụ được tạo trong injection context:
const value = toSignal(source, {
  initialValue: 0,
  manualCleanup: true,
});

// Chủ sở hữu test sau đó chủ động:
source.next(1);
source.complete();
~~~

Với nguồn production không complete, không nên bật `manualCleanup` chỉ để làm test đơn giản hơn; hãy dùng đúng owner hoặc pipeline dọn được tài nguyên.

## 16. Kiểm thử `toObservable` và lịch phát của effect

Khác với `toSignal`, `toObservable` dùng effect nên kiểm thử không nên mặc định emission tiếp theo luôn xảy ra **đồng bộ ngay trong `signal.set`**.

### 16.1. Test trong Angular component

~~~ts
import {
  Component,
  signal,
} from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  template: `<p>{{ count() }}</p>`,
})
class CounterBridgeComponent {
  readonly count = signal(0);
  readonly count$ = toObservable(this.count);
}
~~~

Ví dụ test bất đồng bộ:

~~~ts
import { TestBed } from '@angular/core/testing';

it('bridge phát giá trị sau khi Angular ổn định', async () => {
  TestBed.configureTestingModule({
    imports: [CounterBridgeComponent],
  });

  const fixture = TestBed.createComponent(CounterBridgeComponent);
  const component = fixture.componentInstance;

  const observed: number[] = [];
  const subscription = component.count$.subscribe(
    value => observed.push(value),
  );

  fixture.detectChanges();
  await fixture.whenStable();

  expect(observed.at(-1)).toBe(0);

  component.count.set(1);
  component.count.set(2);

  fixture.detectChanges();
  await fixture.whenStable();

  expect(observed.at(-1)).toBe(2);

  // Không khẳng định chắc chắn có emission riêng cho giá trị 1.
  subscription.unsubscribe();
  fixture.destroy();
});
~~~

Test kiểm tra **giá trị trạng thái cuối đã ổn định**. Nó không giả định hai lần `set` liên tiếp tạo hai emission, cũng không dựa trên số lần effect chạy nội bộ.

### 16.2. Kiểm tra vòng đời theo đúng scope

Nếu `count$` thuộc component ở trên, khi fixture destroy, effect được Angular dọn theo component injection context. Nếu Observable có subscriber từ một owner khác, cần thiết kế rõ sự kết thúc của source và consumer; không nên giả định mọi subscriber ở nơi khác cũng tự được unsubscribe chỉ vì một component destroy, trừ khi chính owner subscriber cũng đã dọn nó.

Để test **teardown của consumer**, dùng một Observable wrapper đếm active subscriptions. Để test **effect ngừng phát sau destroy**, dùng component có `toObservable` và kiểm tra không nhận các state update sau khi context kết thúc, đồng thời chủ động unsubscribe consumer ở cuối test. Hai loại test đo hai vòng đời khác nhau.

### 16.3. Dùng `TestBed.runInInjectionContext` khi không có component

~~~ts
import { TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

TestBed.configureTestingModule({});

const value = signal(1);

const value$ = TestBed.runInInjectionContext(
  () => toObservable(value),
);
~~~

Bridge trên dùng injector do `TestBed` cung cấp. Test runner cần quản lý vòng đời injector và cleanup subscriber; không nên lưu bridge của test này trong một biến toàn cục rồi tái dùng qua nhiều test với injector đã bị reset.

## 17. Kiểm thử HTTP cancellation do `toSignal` kết thúc

Một GET đang chạy là ca kiểm thử hữu ích: khi component destroy, subscription do `toSignal` quản lý phải bị dừng; HTTP testing có thể quan sát hủy request ở phía client.

~~~ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TestBed } from '@angular/core/testing';

@Component({
  standalone: true,
  template: `<p>Đang tải...</p>`,
})
class HttpBridgeComponent {
  private readonly http = inject(HttpClient);

  readonly data = toSignal(
    this.http.get('/api/slow'),
    { initialValue: null },
  );
}

it('destroy component hủy đăng ký HTTP đang chờ', () => {
  TestBed.configureTestingModule({
    imports: [HttpBridgeComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(HttpBridgeComponent);
  const http = TestBed.inject(HttpTestingController);

  // toSignal subscribe ngay khi component được khởi tạo.
  const pending = http.expectOne('/api/slow');

  fixture.destroy();

  expect(pending.cancelled).toBe(true);

  http.verify({ ignoreCancelled: true });
});
~~~

Test này không khẳng định server chưa nhận request; nó chỉ khẳng định **HTTP subscription phía Angular đã bị hủy**. Đối với thao tác ghi, yêu cầu có thể đã đến backend dù UI rời trang.

### 17.1. Test hủy request cũ khi query mới đến

Đối với ví dụ `InteropSearchComponent` ở mục 8, cần kiểm soát cả `debounceTime` và effect từ `toObservable`. Có thể dùng thời gian ảo/test scheduler phù hợp cùng `HttpTestingController`. Kịch bản cần assert:

1. Query đầu đã qua debounce → request A bắt đầu.
2. Query thứ hai phát và qua debounce → `switchMap` unsubscribe A.
3. HTTP testing cho A biết request bị cancel.
4. Response B cập nhật `state().kind === 'ready'` và `resultCount()`.
5. Destroy component → không còn subscription active.

Đừng chỉ gọi `query.set('a')` và ngay lập tức `http.expectOne(...)` khi có `toObservable` và `debounceTime`. Cần cho effect/clock tiến đến đúng mốc, nếu không test sẽ sai vì **chưa tới thời điểm emission** chứ không phải pipeline lỗi.

## 18. Trường hợp NgRx Effects và các bridge xuyên scope

Trong NgRx, **Store** cung cấp state dùng chung, **selectors** cung cấp trạng thái dẫn xuất và **Effects** xử lý side effect theo action. Một component có thể lấy Observable selector rồi dùng `toSignal`:

~~~ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-current-user',
  standalone: true,
  template: `<p>{{ currentUser()?.displayName ?? 'Khách' }}</p>`,
})
export class CurrentUserComponent {
  private readonly store = inject(Store);

  readonly currentUser = toSignal(
    this.store.select(UserSelectors.selectCurrentUser),
    { initialValue: null },
  );
}
~~~

Giả định `UserSelectors` được định nghĩa trong feature và selector trả về user hoặc null. Subscription vào selector được `toSignal` quản lý theo component. **Hủy component không hủy NgRx Store** hay Effects cấp ứng dụng; điều đó đúng vì store/effect thường sống ở scope rộng hơn.

### 18.1. Ngược lại: dùng `toObservable` của feature state trong root effect

Nếu một root effect inject feature service có Signal, chuyển nó qua `toObservable` với root injector và giữ nó sống, phải xác định feature service có còn hợp lệ sau khi route đổi không. Không tự đưa source thuộc màn hình vào owner root chỉ để tránh phải unsubscribe.

Một cấu trúc dễ kiểm soát hơn thường là:

- State dùng chung lâu dài: store/service ở scope chung.
- State chỉ thuộc màn hình: component/feature provider ở scope đó.
- Action nghiệp vụ: luồng event rõ, có owner xử lý.
- View đọc state: `AsyncPipe` hoặc `toSignal` theo scope view/component.
- Tác vụ HTTP: effect/service với concurrency và retry theo hợp đồng API.

### 18.2. Một action không phải một lần Signal đổi

Nếu người dùng dispatch `refreshRequested` hai lần với cùng filter, cả hai là hai action. Không nên chuyển hai action thành cùng một Signal value rồi mong `toObservable` phát hai emission riêng để bảo toàn công việc. Signals là **state**, Actions/Subjects là **event**. Chuyển đổi giữa hai mô hình phải giữ đúng ngữ nghĩa của dữ liệu.

## 19. Các lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| API gọi khi component mới tạo, chưa render | `toSignal` subscribe ngay | Nếu chưa muốn chạy, điều phối bằng event/visibility hoặc dùng `AsyncPipe` theo view |
| Hai request giống nhau | Hai `toSignal` vào HTTP cold | Tạo một Signal chung hoặc chia sẻ upstream có chủ ý |
| Component bị hủy mà root effect vẫn chạy | `toObservable` được tạo ở root injector | Kiểm tra owner; chuyển bridge vào scope component nếu chỉ dành cho màn hình |
| Unsubscribe consumer nhưng effect vẫn tồn tại | Nhầm lifetime của `toObservable` effect và subscriber | Dọn đúng injector tạo bridge; đừng giả định consumer unsubscribe hủy effect |
| `interval` còn chạy sau destroy | `manualCleanup: true` trên nguồn không complete | Bỏ manualCleanup hoặc dùng nguồn có teardown/scope phù hợp |
| `toSignal` ném lỗi khi đọc | Observable nguồn phát error terminal | `catchError` thành state error trước khi bridge |
| `requireSync` lỗi với HTTP | HTTP không phát đồng bộ khi subscribe | Dùng `initialValue` hoặc state loading |
| Signal không phản ánh mọi lần `set` trung gian qua Observable | `toObservable` phát theo effect stabilization | Dùng event stream nếu phải giữ từng command |
| Click ngay sau `signal.set` mà dùng latest Observable cũ | Effect chưa phát state mới | Đọc Signal trực tiếp tại click nếu cần snapshot đồng bộ |
| Hủy component nhưng inner listener vẫn chạy | `takeUntilDestroyed` đặt trước higher-order operator | Dọn toàn pipeline sau flattening hoặc dùng bridge auto cleanup đúng owner |
| HTTP lỗi một lần rồi search không chạy nữa | `catchError` đặt ngoài outer stream | Bắt lỗi trong từng inner request |
| Cached HTTP không đổi sau refresh | `shareReplay` không có invalidation | Định nghĩa refresh/cache lifetime theo state/người dùng |
| Dùng `toSignal(toObservable(signal))` chỉ để lấy state | Chuyển đổi vòng quanh không cần thiết | Đọc Signal gốc, dùng computed trực tiếp |
| Dùng `toObservable` trong getter được gọi nhiều lần | Mỗi lần tạo effect mới | Khởi tạo một bridge field/service, tái sử dụng |
| Nghĩ auto-unsubscribe đồng nghĩa server hủy giao dịch | Client cancel không bảo đảm rollback | Hợp đồng idempotency, phiên bản, xác nhận server |
| Test giả định mỗi `set` phát ngay Observable emission | Không tính lịch effect | Chờ Angular ổn định; test state cuối có ý nghĩa |

## 20. Checklist thiết kế bridge Signals ↔ RxJS

Trước khi viết `toSignal` hoặc `toObservable`, hãy trả lời:

1. **Nguồn là state hay event?** Mỗi thao tác có cần được xử lý, kể cả khi giá trị giống nhau không?
2. **Bridge có thật sự cần không?** Nếu chỉ đọc Signal hiện tại, dùng Signal trực tiếp.
3. **Đang tạo bridge ở đâu?** Component, feature service, root service hay một hàm bị gọi lặp?
4. **Injection context có hợp lệ không?** Field initializer/constructor hoặc `injector` tường minh.
5. **Ai sở hữu subscription do `toSignal` tạo?** Mặc định là injection context; có lý do đặc biệt để bật `manualCleanup` không?
6. **Ai sở hữu effect do `toObservable` tạo?** Injector tạo bridge có cùng lifetime với source state không?
7. **Nguồn Observable có phát đồng bộ?** Chọn `requireSync` chỉ khi được bảo đảm; nếu không, `initialValue`/state loading.
8. **Nguồn có thể lỗi hoặc complete?** Quy định `error`, `empty`, `loading` thành state có kiểu; biết value cuối được giữ.
9. **Có nhiều subscriber/bridge vào nguồn cold?** Đếm request, cân nhắc một Signal chung, `share` hoặc `shareReplay`.
10. **Có công việc inner phải hủy trước khi owner destroy?** Dùng `switchMap`/operator tương ứng.
11. **View ẩn nhưng component còn sống thì sao?** Có cần dừng stream theo visibility/feature state?
12. **Khi nguồn là root, consumer là component thì sao?** Hủy consumer không có nghĩa hủy root source.
13. **Có snapshot synchronous cần đúng lúc click không?** Đọc Signal tại handler thay vì tin rằng `toObservable` đã kịp phát.
14. **Đã viết test teardown?** Assert subscription count, HTTP cancellation và không phát thêm sau destroy theo từng scope.

### 20.1. Quy tắc chọn nhanh

| Bài toán | Cách tiếp cận ưu tiên |
| --- | --- |
| Template hiển thị Observable | `AsyncPipe` nếu chỉ cần view |
| Component cần dùng Observable như state đồng bộ | Một `toSignal` theo component |
| Service root giữ state toàn ứng dụng | Signal/service đúng root scope |
| Signal state cần RxJS debounce/cancel | `toObservable` → operator → `toSignal` hoặc AsyncPipe |
| Click phải thực hiện mọi lần | Handler/`Subject`/NgRx action |
| Cần dừng inner khi mode đổi | `switchMap` hoặc teardown theo mode |
| Cần dọn subscription thủ công theo component | `takeUntilDestroyed` sau higher-order operators |
| Cần bridge ngoài injection context | Truyền `injector` phù hợp, không lấy injector sống quá lâu |
| Nguồn cold dùng bởi nhiều consumer | Một bridge chung hoặc `shareReplay` có chính sách |
| Nguồn vô hạn | Không bật `manualCleanup` thiếu shutdown rõ |

## 21. Bài tập tự luyện

**Bài 1 — Thời điểm subscribe.** Một component khai báo `readonly data = toSignal(http.get('/api/data'), {initialValue: null})` nhưng template không đọc `data()`. HTTP có thể bắt đầu không? Nếu component bị destroy trước response, subscription nào bị hủy?

**Bài 2 — So sánh bridge và consumer.** Root service tạo `theme$ = toObservable(themeSignal)`. Component dùng `theme$ | async` rồi bị destroy. Điều gì xảy ra với AsyncPipe subscription? Có thể khẳng định effect nội bộ đã được dọn ngay không? Vì sao?

**Bài 3 — `manualCleanup`.** Một component dùng `toSignal(interval(1000), {initialValue: 0, manualCleanup: true})`. Nêu rủi ro khi điều hướng khỏi component. Viết hướng thay thế để nguồn được dọn theo component hoặc dừng khi người dùng tắt đồng hồ.

**Bài 4 — Nguồn cold bị subscribe hai lần.** Hai field gọi `toSignal` từ cùng một `http.get(...)`. Giải thích số request có thể tạo và đề xuất cách dùng một Signal chung. Nếu hai component độc lập cần dữ liệu chung, đưa owner về đâu?

**Bài 5 — Timing.** Trong một handler, gọi `query.set('rxjs')` rồi `refreshClicks.next()`. Nếu pipeline refresh dùng `withLatestFrom(toObservable(query))`, có bảo đảm latest là `rxjs` không? Viết cách lấy snapshot đồng bộ tại thời điểm click.

**Bài 6 — Lỗi.** Một HTTP source phát lỗi và được chuyển thẳng bằng `toSignal`, template đọc Signal. Điều gì có thể xảy ra? Hãy viết pipeline chuyển lỗi thành `{kind:'error', message:...}`, để người dùng thấy thông báo.

**Bài 7 — Kiểm thử cleanup.** Tạo một `Observable` đếm số lần subscribe và teardown. Dùng nó trong `toSignal` của component, rồi gọi `fixture.destroy()`. Viết assertion chứng minh số active subscribers bằng 0.

**Bài 8 — Nguồn mới nhất.** Người dùng nhập `angular` rồi `rxjs`; request cũ vẫn đang chạy. Chọn operator để chỉ giữ kết quả của query mới nhất và mô tả cách kiểm thử bằng `HttpTestingController` với debounce/effect stabilization.

**Bài 9 — Scope DI.** Hai component dùng cùng một feature store được provide ở component cha. Feature store có một `toSignal(http.get(...))`. Có bao nhiêu subscription HTTP từ store này khi cả hai con đọc cùng Signal? Điều gì khác nếu mỗi component con tự provide store?

**Bài 10 — NgRx action.** Một người dùng bấm “Làm mới” ba lần với filter không đổi. Vì sao không nên biến cả ba action thành ba lời gọi `filterSignal.set(sameValue)` rồi dựa vào `toObservable`? Hãy biểu diễn event và state đúng vai trò.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Có. `toSignal` subscribe ngay khi được tạo, không chờ template đọc. Mặc định Angular unsubscribe theo component injection context khi component bị destroy.
2. AsyncPipe unsubscribe consumer của component. Effect của `toObservable` thuộc root service vẫn có lifecycle theo root injector, không bị quyết định bởi một consumer rời view.
3. `interval` không tự complete, nên có nguy cơ timer/subscription tồn tại sau destroy. Bỏ `manualCleanup` để auto-cleanup; nếu cần bật/tắt khi component còn sống, dùng `switchMap` trên luồng mode.
4. Hai `toSignal` vào nguồn cold có thể gây hai request. Tạo một Signal chung thuộc component/feature store đúng scope; hai component đọc cùng store instance sẽ dùng cùng bridge.
5. Không luôn bảo đảm: `toObservable` cập nhật qua effect và có thể chưa phát state mới. Đọc `query()` trực tiếp trong callback refresh để lấy snapshot khi click.
6. `toSignal` có thể ném lỗi khi đọc. `catchError(() => of({kind:'error', message:'...'}))` trong nguồn, kết hợp initial state loading, giúp biến error thành dữ liệu UI.
7. Khi tạo fixture, active phải tăng; sau `fixture.destroy()`, active về 0 và teardown đếm đúng số subscription đã tạo.
8. `switchMap` sau luồng query hiệu lực, xử lý lỗi ở inner. Trong test, để effect/debounce chạy tới mốc hợp lệ, request mới làm request cũ có `cancelled === true`; chỉ response mới cập nhật state.
9. Một instance store chung tạo một `toSignal` nên một subscription upstream; nếu mỗi component provide store riêng thì mỗi instance tạo bridge và có thể thêm request HTTP.
10. Signal state không phải nhật ký event, và cùng giá trị thường không tạo thay đổi. Dùng mỗi click/NgRx action làm event riêng, đọc filter Signal/selector ở thời điểm xử lý.

</details>

## Ghi nhớ

- **`toSignal` subscribe ngay khi được gọi**, mặc định dọn subscription theo `DestroyRef` của injection context; không đợi template đọc.
- **`toObservable` tạo effect gắn injector**, còn từng subscriber Observable có vòng đời riêng; unsubscribe consumer **không phải** lệnh hủy effect của bridge ở scope khác.
- **`manualCleanup: true` bỏ auto-cleanup theo context**, nên chỉ cân nhắc khi nguồn có hợp đồng hoàn tất rõ; đặc biệt tránh dùng vô tội vạ với nguồn vô hạn.
- **`initialValue` và `requireSync` giải quyết trạng thái trước emission đầu**, không thay thế mô hình loading/error/empty của nghiệp vụ.
- **Một bridge tạo một tài nguyên:** tạo nhiều `toSignal` từ HTTP cold có thể lặp request; tạo nhiều `toObservable` có thể lặp effect.
- **Bridge cleanup và operator concurrency là hai nhiệm vụ khác nhau.** `switchMap` dọn request cũ khi state hiệu lực đổi; lifecycle dọn pipeline khi owner kết thúc.
- **Signals là state, Subjects/NgRx actions là event.** `toObservable` có thể phát theo trạng thái đã ổn định, không bảo đảm lưu đủ mọi lần `set` trung gian.
- **Kiểm thử phải đo lifecycle thật**: active subscriptions, teardown, HTTP cancellation, nguồn gắn đúng injector và trạng thái UI sau lỗi.

Khi chuyển đổi giữa Signals và RxJS, câu hỏi quyết định không chỉ là **“lấy giá trị bằng cách nào?”**, mà còn là **“ai sở hữu bridge, subscription và effect này, và lúc nào chúng phải kết thúc?”** Nắm chắc ba yếu tố đó giúp ứng dụng Angular dùng nguồn đồng bộ, bất đồng bộ và quản lý state dễ dự đoán, ít rò rỉ và dễ kiểm thử.
