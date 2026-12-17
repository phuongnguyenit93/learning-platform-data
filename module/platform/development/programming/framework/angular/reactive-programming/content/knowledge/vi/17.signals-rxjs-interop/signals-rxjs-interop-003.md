# Quản lý initial value, giá trị chưa có và giả định phát đồng bộ

> **Chương:** Signals và RxJS  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một `Signal<T>` luôn có giá trị để đọc **ngay lúc gọi signal**. Trong khi đó, `Observable<T>` có thể chưa phát giá trị nào khi được đăng ký: HTTP cần thời gian nhận phản hồi, sự kiện từ người dùng chỉ xuất hiện khi có tương tác, còn `Subject` thông thường không phát lại giá trị trước khi subscriber đến. Sự khác biệt này là vấn đề quan trọng khi kết nối RxJS với Angular Signals.

Hàm `toSignal()` chuyển Observable thành Signal và cho phép chỉ định `initialValue` hoặc xác nhận bằng `requireSync` rằng nguồn sẽ phát đồng bộ ngay khi subscribe. Chọn sai phương án có thể gây ra lỗi runtime, làm UI hiện “0 kết quả” khi thực tế còn đang tải, hoặc khiến kiểm thử phụ thuộc sai vào thứ tự phát. Bài này trình bày hợp đồng phát dữ liệu, cách biểu diễn **chưa có dữ liệu**, lỗi, danh sách rỗng, cũng như những giả định cần tránh khi chuyển ngược bằng `toObservable()`.

## 1. Khác biệt nền tảng: Signal có giá trị, Observable có thời điểm phát

```ts
import { signal } from '@angular/core';
import { Subject, BehaviorSubject, of } from 'rxjs';

const count = signal(0);
console.log(count()); // Đọc được 0 ngay lập tức.

const click$ = new Subject<number>();
// Không có giá trị nào cho subscriber mới tới khi click$.next(...).

const currentCount$ = new BehaviorSubject(0);
// Subscriber mới nhận ngay 0 khi subscribe.

const oneShot$ = of(42);
// Phát 42 đồng bộ khi subscribe, rồi complete.
```

Một Signal được đọc bằng hàm: `count()`. Một Observable được tiêu thụ qua subscription; nó **không có API đọc giá trị hiện tại chung cho mọi loại nguồn**. `BehaviorSubject` bổ sung một giá trị hiện tại và cơ chế phát lại cho subscriber mới, nhưng `Subject` thường và HTTP cold Observable không có đặc tính đó.

```mermaid
flowchart LR
    A[Observable: có thể chưa phát] -->|toSignal| B[Signal: phải đọc được ngay]
    C[initialValue hoặc undefined] --> B
    D[requireSync: xác nhận emission đồng bộ] --> B
    B -->|toObservable| E[Observable: emission theo lịch của Angular]
```

### Ba tình huống phát ban đầu

| Nguồn RxJS | Khi đăng ký mới | Có thể dùng `requireSync: true`? |
| --- | --- | --- |
| `of(value)` | Phát giá trị rồi complete ngay trong lần subscribe | Có, nếu không đặt operator trì hoãn phía sau |
| `BehaviorSubject<T>` | Phát giá trị hiện tại đồng bộ | Có, nếu chuỗi operator phía sau vẫn bảo đảm emission đầu đồng bộ |
| `ReplaySubject<T>(1)` đã chứa giá trị | Phát buffer đồng bộ | Có ở thời điểm buffer chắc chắn đã được nạp |
| `ReplaySubject<T>(1)` chưa có giá trị | Chờ emission đầu | Không |
| `new Subject<T>()` | Chờ gọi `next()` | Không |
| `HttpClient.get<T>(...)` | Chờ phản hồi bất đồng bộ | Không |
| `timer(0)`, stream có `delay`/`debounceTime` | Phát theo lịch, không có ngay lúc subscribe | Không |

**Quy tắc:** `requireSync` đòi hỏi **Observable cuối cùng được đưa vào `toSignal`** phải phát ít nhất một giá trị ngay trong lời gọi `subscribe()`. Không thể suy ra điều đó chỉ từ việc nguồn gốc là `BehaviorSubject`: một `filter` có thể bỏ emission đầu, `debounceTime` hoặc `observeOn` có thể chuyển emission sang lịch bất đồng bộ, và một `shareReplay(1)` chưa được “làm nóng” có thể chưa có gì để phát lại.

## 2. Ba lựa chọn của `toSignal()` và kiểu giá trị nhận được

Import từ gói tương tác chính thức:

```ts
import { toSignal } from '@angular/core/rxjs-interop';
```

| Cách gọi | Giá trị trước lần phát đầu | Kiểu trả về thông thường | Khi dùng |
| --- | --- | --- | --- |
| `toSignal(source$)` | `undefined` | `Signal<T \| undefined>` | Chấp nhận trạng thái “chưa có” rõ ràng |
| `toSignal(source$, { initialValue: seed })` | `seed` | Signal có kiểu gồm `T` và kiểu của seed nếu khác | Cần một giá trị khởi tạo có ý nghĩa trong UI |
| `toSignal(source$, { requireSync: true })` | Không cần seed, vì nguồn **phải** phát đồng bộ | `Signal<T>` | Hợp đồng nguồn có emission đầu đồng bộ chắc chắn |

`initialValue` và `requireSync: true` là **hai cách giải quyết khác nhau**, không dùng kết hợp trong cùng lời gọi. `initialValue` cung cấp một giá trị trước emission đầu, còn `requireSync` **kiểm tra giả định về nguồn** và loại nhu cầu thêm `undefined` vào kiểu Signal.

### 2.1. Không cung cấp giá trị khởi tạo

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-profile-name',
  standalone: true,
  template: `
    @if (profile(); as p) {
      <p>Xin chào {{ p.name }}</p>
    } @else {
      <p>Chưa có dữ liệu hồ sơ.</p>
    }
  `
})
export class ProfileNameComponent {
  private readonly api = inject(ProfileApi);

  // Kiểu được suy ra: Signal<Profile | undefined>.
  readonly profile = toSignal(this.api.loadProfile());
}
```

Trước khi request phát dữ liệu, `profile()` là `undefined`. TypeScript buộc consumer xử lý trường hợp này hoặc kiểm tra bằng guard. Tuy vậy, `undefined` **không cho biết vì sao** chưa có dữ liệu: có thể chưa bắt đầu, đang tải, đang chờ tương tác hoặc nguồn chưa bao giờ phát. Nếu UI cần phân biệt các tình huống, hãy dùng mô hình trạng thái tường minh ở phần sau.

### 2.2. Dùng `initialValue` khi có giá trị mặc định thật sự có nghĩa

```ts
const status$ = http.get<'online' | 'offline'>('/api/connection-status');

const status = toSignal(status$, {
  initialValue: 'unknown' as const
});

// Kiểu logic: Signal<'online' | 'offline' | 'unknown'>.
```

`'unknown'` thể hiện rõ “chưa xác định”, khác với `'offline'` là trạng thái thật. Với bộ đếm, dùng `0` làm seed **chỉ đúng khi 0 là giá trị khởi tạo có ý nghĩa**, ví dụ một ô nhập số bắt đầu từ 0. Nếu đang tải tổng doanh thu, `0` có thể gây hiểu nhầm rằng server đã xác nhận doanh thu bằng 0.

Một số dạng seed nên cân nhắc:

| Dữ liệu | Seed gợi ý | Ý nghĩa |
| --- | --- | --- |
| Trạng thái kết nối | `'unknown'` | Chưa biết online/offline |
| Hồ sơ từ HTTP | `null` hoặc nhánh `loading` | Chưa có hồ sơ được xác nhận |
| Giá trị nhập liệu bắt đầu từ 0 | `0` | Giá trị mặc định hợp lệ |
| Danh sách từ API | `{ status: 'loading' }` | Chưa khẳng định danh sách rỗng |
| Bộ lọc do người dùng chọn | Giá trị mặc định hợp lệ | Có thể sử dụng ngay cả khi chưa tải API |

### 2.3. Dùng `requireSync: true` khi hợp đồng nguồn bảo đảm đồng bộ

```ts
import { BehaviorSubject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

const selectedRegion$ = new BehaviorSubject<string>('all');

const region = toSignal(selectedRegion$.asObservable(), {
  requireSync: true
});

console.log(region()); // 'all' — không phải string | undefined.
selectedRegion$.next('north');
console.log(region()); // 'north'.
```

Ở đây `BehaviorSubject` phát giá trị hiện tại trong lúc `toSignal` đăng ký, nên ràng buộc đồng bộ được đáp ứng. Cách này hợp lý khi nguồn là một store/state stream có **đảm bảo phát hiện tại ngay khi subscribe**, kể cả khi chưa có thay đổi nghiệp vụ nào.

**Nếu Observable không phát đồng bộ, `toSignal(..., { requireSync: true })` sẽ ném lỗi runtime.** Đây là một assertion về hợp đồng nguồn, không phải chức năng “bắt Observable chạy đồng bộ”. Nó không tăng tốc HTTP, không chờ dữ liệu, không tạo ra giá trị default và không phải cách loại bỏ `undefined` cho tiện.

## 3. Những cái bẫy khi tin rằng nguồn luôn phát đồng bộ

### 3.1. `BehaviorSubject` có thể bị lọc mất giá trị đầu

```ts
import { BehaviorSubject, filter } from 'rxjs';

const raw$ = new BehaviorSubject<number | null>(null);

const nonNull$ = raw$.pipe(
  filter((value): value is number => value !== null)
);

// Sai: khi subscribe, null bị filter bỏ. Chưa có number nào được phát.
// const value = toSignal(nonNull$, { requireSync: true });

// Đúng: thể hiện rõ trạng thái chưa có số thực sự.
const value = toSignal(nonNull$, { initialValue: null });
```

Nguồn gốc là `BehaviorSubject` không đủ; phải đánh giá **đầu ra sau operator cuối cùng**. Tương tự, `combineLatest([a$, b$])` chỉ phát khi **mọi nguồn đã phát ít nhất một lần**. Nếu một nguồn còn thiếu, `combineLatest` không thể cung cấp giá trị đồng bộ dù nguồn còn lại phát ngay.

### 3.2. `shareReplay(1)` không có nghĩa luôn phát ngay

```ts
import { shareReplay } from 'rxjs';

const sharedProfile$ = http.get<Profile>('/api/profile').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

// Sai giả định: request đầu vẫn phải chờ HTTP response.
// const profile = toSignal(sharedProfile$, { requireSync: true });

const profile = toSignal(sharedProfile$, {
  initialValue: null
});
```

Sau khi stream từng phát và được cache đúng chính sách, subscriber đến muộn **có thể** nhận lại giá trị đồng bộ. Nhưng tính đúng đắn của ứng dụng không nên phụ thuộc vào việc cache tình cờ đã nóng ở lần chạy trước. Nếu cache bị hủy, hết hạn hoặc chưa từng subscribe, hành vi ban đầu có thể khác.

### 3.3. `startWith` có thể thỏa `requireSync` bằng giá trị giả

```ts
import { startWith } from 'rxjs';

const profiles$ = http.get<readonly Profile[]>('/api/profiles').pipe(
  startWith([] as readonly Profile[])
);

// Có emission đồng bộ: []. Nhưng đó không phải dữ liệu HTTP đã xác nhận.
const profiles = toSignal(profiles$, { requireSync: true });
```

Ở đây yêu cầu phát đồng bộ có thể được đáp ứng nhờ `startWith([])`. Tuy nhiên UI không thể phân biệt “request vẫn đang tải” với “server đã trả mảng rỗng”. **Synchronous emission không đồng nghĩa dữ liệu đã sẵn sàng**. Nếu cần thể hiện loading, `startWith({ status: 'loading' })` hoặc `initialValue` của một union trạng thái sẽ diễn đạt đúng hơn.

### 3.4. Operator có scheduler có thể đổi thứ tự thực thi

```ts
import { asyncScheduler, observeOn, of } from 'rxjs';

const synchronous$ = of(7);
const scheduled$ = synchronous$.pipe(observeOn(asyncScheduler));

// toSignal(synchronous$, { requireSync: true }) hợp lệ.
// toSignal(scheduled$, { requireSync: true }) không đáp ứng điều kiện.
```

Hãy kiểm tra xem đoạn operator sau nguồn có dùng `delay`, `debounceTime`, `observeOn`, `timer` hoặc nguồn bất đồng bộ khác hay không. Các toán tử `map` và `filter` cũng không tự biến một nguồn bất đồng bộ thành đồng bộ; `filter` còn có thể bỏ emission đầu.

## 4. Thiết kế trạng thái UI rõ nghĩa: idle, loading, success, error

Giải pháp bền vững cho HTTP là không ép dữ liệu bất đồng bộ thành một mảng/giá trị giả. Hãy mô hình hóa trạng thái:

```ts
export type LoadState<T> =
  | { readonly status: 'idle' }
  | { readonly status: 'loading' }
  | { readonly status: 'success'; readonly data: T }
  | { readonly status: 'error'; readonly message: string };

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceCents: number;
}
```

Ta có thể tạo một Signal mà **giá trị khởi tạo là loading**, và kết quả HTTP đưa về success/error. Ví dụ một service Angular tải ngay khi instance được tạo:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of } from 'rxjs';

type CatalogState = LoadState<readonly Product[]>;

@Injectable()
export class ProductCatalog {
  private readonly http = inject(HttpClient);

  readonly state = toSignal(
    this.http.get<readonly Product[]>('/api/products').pipe(
      map(data => ({ status: 'success', data } as const)),
      catchError(() =>
        of({
          status: 'error',
          message: 'Không thể tải danh sách sản phẩm.'
        } as const)
      )
    ),
    { initialValue: { status: 'loading' } as CatalogState }
  );
}
```

Lưu ý `toSignal` **subscribe ngay khi được tạo**, nên HTTP GET bắt đầu khi service được khởi tạo trong một injection context hợp lệ. `initialValue` không tạo một emission mới trên Observable; nó chỉ xác định giá trị đọc được của Signal trước emission đầu.

Mỗi nhánh của union có ý nghĩa riêng:

| `state().status` | Giá trị hiện hữu | UI nên làm |
| --- | --- | --- |
| `loading` | Chưa có `data` được xác nhận | Thông báo đang tải |
| `success` với `data.length > 0` | Danh sách thật | Hiển thị bản ghi |
| `success` với `data.length === 0` | Server đã trả danh sách rỗng | Hiển thị empty state |
| `error` | Lỗi tải được chuẩn hóa | Hiển thị lỗi/thử lại |

Lúc này **không cần `requireSync`**, vì dữ liệu thật vẫn đến bất đồng bộ. Việc tách status giúp tránh suy đoán từ `null`, `undefined` hoặc một mảng rỗng.

### Template xử lý đầy đủ các nhánh

```ts
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-product-list',
  standalone: true,
  providers: [ProductCatalog],
  template: `
    @let vm = catalog.state();
    @switch (vm.status) {
      @case ('loading') {
        <p role="status">Đang tải sản phẩm...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm.message }}</p>
      }
      @case ('success') {
        @if (vm.data.length === 0) {
          <p>Chưa có sản phẩm nào.</p>
        } @else {
          @for (product of vm.data; track product.id) {
            <p>{{ product.name }}</p>
          }
        }
      }
      @default {
        <p>Chưa bắt đầu tải.</p>
      }
    }
  `
})
export class ProductListComponent {
  readonly catalog = inject(ProductCatalog);
}
```

Nhánh `success` đã xác thực việc request hoàn thành, nên `data.length === 0` mới là kết quả rỗng có ý nghĩa. Với trạng thái lỗi, nên giữ thông tin đủ hữu ích cho người dùng nhưng không hiển thị trực tiếp nội dung lỗi nội bộ từ server.

### Vì sao `null` không luôn đủ?

```ts
const user = toSignal(api.user$, { initialValue: null });
// Signal<User | null>
```

`null` có thể có nghĩa “chưa tải”, “người dùng không tồn tại”, “đã đăng xuất” hoặc “không có quyền”. Nếu các tình huống này dẫn đến UI/hành động khác nhau, một union trạng thái sẽ rõ hơn. Khi `null` là giá trị hợp lệ được phát từ chính Observable, consumer lại càng cần phân biệt “trước emission đầu” với “sau emission mang null”.

Nếu không truyền `initialValue` và nguồn cũng có thể phát `undefined` như một giá trị hợp lệ, việc đọc `undefined` không cho biết nguồn đã từng phát hay chưa. Giải pháp là thêm trạng thái phát minh bạch vào nguồn hoặc chuyển giá trị thành union ngay tại adapter.

## 5. Chiến lược dùng `startWith` và `initialValue`

Hai cách tạo giá trị ban đầu dễ bị nhầm nhưng có điểm khác nhau quan trọng:

```ts
// A: Giá trị ban đầu chỉ thuộc Signal được tạo.
const a = toSignal(source$, { initialValue: 0 });

// B: Giá trị ban đầu là một emission của Observable.
const b = toSignal(source$.pipe(startWith(0)));
```

| Tiêu chí | `toSignal(source$, { initialValue })` | `source$.pipe(startWith(value))` |
| --- | --- | --- |
| Ai nhìn thấy seed? | Signal vừa tạo | Mọi subscriber của Observable sau operator |
| Seed có phải emission Observable không? | Không | Có |
| Có thể thỏa `requireSync` không? | Không phải mục đích của option | Có, nếu pipeline sau nó không làm chậm emission |
| Có ảnh hưởng `scan`, `combineLatest` và logic downstream không? | Không tự đưa seed vào RxJS pipeline | Có, vì seed thật sự đi qua luồng |
| Dùng khi | Cần đọc Signal trước dữ liệu đầu | Nghiệp vụ Observable phải bắt đầu với một sự kiện/trạng thái xác định |

Đặt `startWith` ở vị trí nào trong chuỗi operator cũng quan trọng: nếu đặt trước `debounceTime`, ngay cả giá trị seed cũng có thể bị trì hoãn; nếu đặt sau chuỗi, seed có thể đến ngay nhưng cần bảo đảm nó không khiến UI hiểu nhầm là dữ liệu thật. Khi cả `startWith` và `initialValue` cùng xuất hiện, một giá trị initial có thể chỉ tồn tại rất ngắn trước khi stream phát seed đồng bộ; không nên dựa vào UI có thể nhìn thấy trạng thái trung gian đó.

Một nguyên tắc thực tiễn: dùng `initialValue` để **đảm bảo Signal có giá trị hợp lệ khi đọc lần đầu**, và dùng `startWith` khi **bản thân giao thức Observable** cần một emission bắt đầu.

## 6. Chiều ngược lại: `toObservable()` không bảo đảm phát đồng bộ mỗi lần Signal đổi

`toObservable()` cho phép đưa Signal vào chuỗi toán tử RxJS, đặc biệt hữu ích cho thao tác tìm kiếm theo input.

```ts
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, startWith, switchMap
} from 'rxjs';

type SearchState =
  | { readonly status: 'idle' }
  | { readonly status: 'loading' }
  | { readonly status: 'success'; readonly data: readonly Product[] }
  | { readonly status: 'error'; readonly message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  template: `
    <input
      aria-label="Tìm sản phẩm"
      [value]="query()"
      (input)="query.set($any($event.target).value)" />
    @let vm = results();
    @switch (vm.status) {
      @case ('idle') { <p>Nhập từ khóa để bắt đầu.</p> }
      @case ('loading') { <p>Đang tìm kiếm...</p> }
      @case ('error') { <p>{{ vm.message }}</p> }
      @case ('success') { <p>Tìm thấy {{ vm.data.length }} mục.</p> }
    }
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  // Chuyển sự thay đổi từ Signal sang Observable.
  private readonly query$ = toObservable(this.query);

  private readonly result$ = this.query$.pipe(
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(q => {
      if (!q) return of({ status: 'idle' } as SearchState);

      return this.http
        .get<readonly Product[]>('/api/products/search', {
          params: { q }
        })
        .pipe(
          map(data => ({ status: 'success', data } as const)),
          startWith({ status: 'loading' } as const),
          catchError(() =>
            of({ status: 'error', message: 'Tìm kiếm thất bại.' } as const)
          )
        );
    })
  );

  readonly results = toSignal(this.result$, {
    initialValue: { status: 'idle' } as SearchState
  });
}
```

`toObservable()` sử dụng cơ chế effect để theo dõi Signal và phát giá trị qua Observable. **Giá trị đầu tiên có thể được phát đồng bộ nếu đã sẵn sàng; các lần phát sau diễn ra bất đồng bộ sau khi Signal ổn định.** Nếu code đặt `query.set('a')` rồi `query.set('ab')` liên tiếp trước khi Angular đồng bộ effect, Observable có thể chỉ phát `'ab'`. Không thiết kế logic dựa trên giả định rằng `toObservable` sẽ phát **mỗi** trạng thái trung gian theo đúng thời điểm gọi setter.

Với tính năng tìm kiếm, việc chỉ nhận giá trị mới nhất thường là mong muốn. `debounceTime` giảm request quá dày và `switchMap` hủy subscription truy vấn cũ khi có truy vấn mới, giúp tránh kết quả cũ ghi đè kết quả mới. Nhưng với audit log bắt buộc ghi **mọi lần người dùng bấm nút**, cần phát sự kiện ở action/event handler; không lấy các snapshot Signal qua `toObservable` làm nhật ký đầy đủ.

### Vấn đề vòng đời và injection context

- `toSignal()` **subscribe ngay**. Tạo một lần trong field initializer, constructor, provider factory hoặc injection context hợp lệ; không gọi liên tục trong getter/template vì sẽ tạo nhiều subscription.
- Mặc định, `toSignal()` tự dọn subscription khi injection context chứa nó bị hủy. Nếu dùng `manualCleanup: true`, cần hiểu nguồn và cách quản lý vòng đời tương ứng.
- `toObservable()` cũng cần injection context hoặc option `injector` phù hợp để thiết lập cơ chế theo dõi Signal.
- Từ phía RxJS, `AsyncPipe` và `takeUntilDestroyed()` quản lý subscription ở vòng đời consumer; điều này khác việc hủy request cũ khi **tham số tìm kiếm thay đổi**, thường cần `switchMap`.
- `toSignal()` tự động giữ **giá trị cuối sau khi Observable complete**; completion không có nghĩa Signal trở về initial value. Nếu cần thể hiện “đã hoàn thành” hoặc “đã hết phiên”, đưa trạng thái đó thành một emission có ý nghĩa.

## 7. Lỗi Observable đi qua `toSignal()` như thế nào?

Nếu Observable phát lỗi và không được xử lý, việc **đọc Signal** tạo từ `toSignal()` có thể ném lại lỗi đó. Với UI, tốt hơn là chuẩn hóa lỗi thành dữ liệu trạng thái bằng `catchError`, để template không vô tình throw khi đọc:

```ts
import { catchError, map, of } from 'rxjs';

const safeState$ = api.loadProfile().pipe(
  map(profile => ({ status: 'success', data: profile } as const)),
  catchError(() => of({
    status: 'error',
    message: 'Không lấy được hồ sơ.'
  } as const))
);

const profileState = toSignal(safeState$, {
  initialValue: { status: 'loading' } as
    LoadState<Profile>
});
```

Nếu có `retry`, hãy định nghĩa rõ khi nào quay lại loading và thông báo nào xuất hiện sau khi thử lại thất bại. Đừng biến lỗi mạng thành `[]` rồi báo “không có dữ liệu”, bởi một empty state sau success khác hẳn lỗi không thể xác định dữ liệu.

## 8. Kiểm thử hành vi giá trị ban đầu và nguồn đồng bộ

Không cần chờ mạng thật để kiểm tra hợp đồng này. `TestBed.runInInjectionContext()` cung cấp một injection context phù hợp khi tạo Signal trong test.

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { BehaviorSubject, Subject } from 'rxjs';

describe('toSignal và initial value', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({});
  });

  it('trả undefined trước emission đầu nếu không có initialValue', () => {
    const stream = new Subject<number>();
    const value = TestBed.runInInjectionContext(() =>
      toSignal(stream.asObservable())
    );

    expect(value()).toBeUndefined();
    stream.next(5);
    expect(value()).toBe(5);
    stream.complete();
  });

  it('giữ initialValue đến khi nguồn phát dữ liệu thật', () => {
    const stream = new Subject<number>();
    const value = TestBed.runInInjectionContext(() =>
      toSignal(stream.asObservable(), { initialValue: -1 })
    );

    expect(value()).toBe(-1);
    stream.next(0);
    expect(value()).toBe(0); // 0 là giá trị thật, không bị bỏ.
    stream.complete();
    expect(value()).toBe(0); // Complete giữ giá trị cuối.
  });

  it('requireSync đúng với BehaviorSubject có giá trị hiện tại', () => {
    const stream = new BehaviorSubject(10);
    const value = TestBed.runInInjectionContext(() =>
      toSignal(stream.asObservable(), { requireSync: true })
    );

    expect(value()).toBe(10);
    stream.next(12);
    expect(value()).toBe(12);
    stream.complete();
  });

  it('requireSync từ chối Subject chưa phát giá trị', () => {
    const stream = new Subject<number>();
    expect(() =>
      TestBed.runInInjectionContext(() =>
        toSignal(stream.asObservable(), { requireSync: true })
      )
    ).toThrow();
    stream.complete();
  });
});
```

Test thứ tư cố tình xác minh lỗi hợp đồng: `Subject` không có emission đồng bộ. Đừng xóa assertion chỉ để test xanh khi nguồn thật là HTTP; cần chọn `initialValue` hoặc mô hình state đúng. Các test tạo nguồn mới cho từng lần chạy, tránh để `Subject` hoặc `BehaviorSubject` dùng chung giữa các test.

### Kiểm thử đường HTTP và loading/empty/error

Với `ProductCatalog`, ta kiểm tra bằng backend HTTP giả của Angular: trước khi flush, trạng thái phải là loading; sau khi flush `[]`, trạng thái mới là success rỗng.

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

describe('ProductCatalog', () => {
  let catalog: ProductCatalog;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ProductCatalog,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    catalog = TestBed.inject(ProductCatalog);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('phân biệt loading với success([])', () => {
    expect(catalog.state().status).toBe('loading');

    const req = httpMock.expectOne('/api/products');
    req.flush([]);

    expect(catalog.state()).toEqual({
      status: 'success',
      data: []
    });
  });

  it('không biến lỗi API thành empty state', () => {
    const req = httpMock.expectOne('/api/products');
    req.flush('Service unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    expect(catalog.state()).toEqual({
      status: 'error',
      message: 'Không thể tải danh sách sản phẩm.'
    });
  });
});
```

Thứ tự `provideHttpClient()` rồi `provideHttpClientTesting()` là cần thiết để test backend được cài đúng. `HttpTestingController` kiểm tra việc gọi URL và cung cấp response giả; không tạo network request ngoài test. Nếu code có debounce/scheduler, dùng fake time hoặc `TestScheduler` cho phần RxJS phù hợp, không dùng timer thực tế để hy vọng chờ đủ lâu.

### Kiểm thử timing của `toObservable()`

Khi kiểm tra Signal → Observable, nhớ rằng emission của `toObservable()` gắn với cơ chế đồng bộ/effect của Angular. Trong các test Angular hiện đại, có thể dùng `TestBed.tick()` để flush các công việc đồng bộ đang chờ trước khi assert giá trị sau cập nhật Signal; không đồng nhất điều này với `tick()` trong `fakeAsync`. Test nên tập trung vào **giá trị cuối sau khi ổn định** thay vì đòi hỏi mỗi lần `set()` sinh một emission riêng.

## 9. Những lỗi thiết kế thường gặp

| Cách làm | Vì sao có vấn đề | Cách xử lý |
| --- | --- | --- |
| `toSignal(http$, { requireSync: true })` | HTTP không bảo đảm phát lúc subscribe | Dùng `initialValue` hoặc union loading/success/error |
| `toSignal(subject$)` rồi gọi thuộc tính không guard | Giá trị trước emission là `undefined` | Kiểm tra nullable hoặc dùng view state |
| `initialValue: []` cho danh sách HTTP rồi hiển thị “Không có mục” | Nhầm loading với success rỗng | Phân biệt trạng thái tải và dữ liệu |
| `requireSync` vì nguồn gốc là `BehaviorSubject` | `filter` hoặc scheduler có thể chặn/trì hoãn emission đầu | Kiểm tra hợp đồng của toàn pipeline |
| `startWith([])` để “đảm bảo có data” | [] có thể chỉ là seed, không phải kết quả server | Phát một trạng thái `loading` rõ nghĩa |
| Dùng `value() || fallback` | Loại nhầm 0, false, chuỗi rỗng | Dùng `??` khi fallback chỉ áp dụng cho null/undefined |
| Tạo `toSignal()` mỗi lần gọi getter | Nhiều subscription và tác dụng phụ ngoài ý muốn | Tạo một lần trong injection context |
| `toObservable()` được coi là phát mọi lần `set()` ngay lập tức | Phát theo lịch và có thể gộp các thay đổi liên tiếp | Ghi sự kiện nghiệp vụ ở action; không dựa vào snapshot |
| Bỏ qua lỗi của nguồn | Việc đọc Signal có thể throw | Chuẩn hóa lỗi bằng `catchError` thành trạng thái |
| Xem initial value là dữ liệu đã xác nhận | UI hiển thị thông tin sai | Dùng sentinel/union, gắn ngữ nghĩa rõ ràng |

## 10. Tình huống thực hành: báo cáo theo tài khoản

Một dashboard Angular tải báo cáo theo `accountId`. Người dùng có thể chuyển tài khoản nhanh, dữ liệu có thể bị lỗi mạng, và tổng doanh thu hợp lệ đôi khi bằng **0**. Có hai nguồn ban đầu:

- `selectedAccount$` là `BehaviorSubject<string | null>` với giá trị ban đầu `null`; sau khi đăng nhập mới có mã tài khoản.
- `getReport(accountId)` trả về `Observable<Report>` từ HTTP; `Report` có `revenueCents: number` và `orderCount: number`.

**Yêu cầu:** triển khai giao diện đọc tài khoản hiện tại mà không khẳng định đã có mã khi `selectedAccount$` còn `null`; tạo luồng tải báo cáo bằng `switchMap` để hủy request cũ khi tài khoản đổi; biểu diễn `idle/loading/success/error` bằng union; dùng `toSignal` với `initialValue` phù hợp. Khi response thành công và `revenueCents === 0`, phải hiển thị **0** là dữ liệu hợp lệ. Khi request lỗi, phải hiển thị lỗi thay vì “không có đơn”.

**Tự đối chiếu:** `toSignal(selectedAccount$, { requireSync: true })` có thể hợp lệ vì nguồn là `BehaviorSubject` và phát `null` ngay, nhưng kiểu kết quả vẫn là `Signal<string | null>`: **đồng bộ không đồng nghĩa khác null**. Nếu dùng `filter(accountId => accountId !== null)` trước `toSignal`, đừng giữ `requireSync: true` nếu emission `null` ban đầu bị bỏ. Với HTTP, `requireSync` là không phù hợp; dùng trạng thái `loading` và hủy request cũ. Kiểm thử ít nhất ba nhánh: tài khoản chưa chọn, success có tổng tiền 0, và lỗi request; thêm trường hợp response cũ về chậm sau khi người dùng chọn tài khoản khác.

## 11. Checklist trước khi chuyển đổi Observable/Signal

1. **Observable có phát ngay khi subscribe không?** Xác minh trên **toàn bộ pipeline**, không chỉ loại Subject gốc.
2. **Nếu chưa phát, giá trị đọc đầu tiên là gì?** Chọn `undefined`, `null` hoặc một nhánh trạng thái với nghĩa rõ ràng.
3. **Giá trị mặc định có phải dữ liệu thật không?** Không dùng 0, [] hoặc false để thay cho loading nếu chúng cũng là kết quả hợp lệ.
4. **Có đang dùng `requireSync` để né khai báo kiểu nullable?** Nếu có, sửa lại hợp đồng thay vì ép thời điểm phát.
5. **Có operator làm thay đổi lịch phát không?** Kiểm tra `filter`, `combineLatest`, `debounceTime`, `delay` và scheduler.
6. **Đã phân biệt loading, empty, error?** Với HTTP, ưu tiên một union trạng thái cho UI.
7. **Đã xử lý lỗi Observable?** Dùng `catchError` cho trạng thái hiển thị để tránh throw khi đọc Signal.
8. **Tạo `toSignal` đúng vòng đời?** Một instance trong injection context; tự dọn subscription phù hợp.
9. **Đã kiểm soát request cũ?** `switchMap` hoặc cơ chế tương đương khi tham số bất đồng bộ thay đổi.
10. **Kiểm thử đúng thời điểm?** Test `requireSync` với nguồn phát đồng bộ, HTTP với backend giả; `toObservable` cần đợi ổn định theo lịch Angular.

## Kết luận

`toSignal()` phải giải quyết khoảng trống giữa **Signal luôn có giá trị để đọc** và **Observable có thể chưa phát gì**. Không truyền `initialValue` thì trạng thái ban đầu thường là `undefined`; truyền `initialValue` là khai báo một giá trị tạm có ý nghĩa; dùng `requireSync: true` là xác nhận nghiêm ngặt rằng Observable phát đồng bộ khi subscribe. Khi dữ liệu có thể thiếu, lỗi hoặc rỗng, hãy biểu diễn rõ trạng thái và không đánh đồng emission đồng bộ với dữ liệu đã xác nhận. Ở chiều ngược lại, `toObservable()` tuân theo lịch cập nhật Signal của Angular, không phải công cụ ghi lại mọi lần setter được gọi. Nắm đúng những hợp đồng này giúp kết hợp RxJS, Signals và NgRx an toàn, dễ kiểm thử và ít lỗi hiển thị trong ứng dụng Angular.
