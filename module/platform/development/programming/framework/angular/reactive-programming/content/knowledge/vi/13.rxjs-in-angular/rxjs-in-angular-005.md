# Phối hợp Observable với change detection và chiến lược OnPush

Trong Angular, một `Observable` có thể phát dữ liệu đúng lúc nhưng giao diện vẫn chưa hiển thị như mong đợi. Thường không phải RxJS làm mất giá trị, mà là **OnPush view chưa được đánh dấu cần kiểm tra**, property bị gán thủ công ngoài cơ chế thông báo Angular, hoặc object/array bị sửa tại chỗ khiến đầu vào của component con không đổi tham chiếu.

Bài thuộc chương **RxJS trong Angular**, module `ANGULAR_REACTIVE_PROGRAMMING`: tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, dọn subscription, hủy HTTP cũ và kiểm thử chuyển đổi trạng thái. Chủ đề là kết nối Observable với **change detection** và **`ChangeDetectionStrategy.OnPush`** một cách đúng ngữ nghĩa, không chỉ làm cho một ví dụ tình cờ hoạt động.

Sau bài này, bạn cần giải thích được điều kiện một OnPush view được kiểm tra, cách `AsyncPipe` và `toSignal` truyền thông báo thay đổi đến Angular, lý do cần cập nhật bất biến, vị trí `markForCheck()` khi subscribe thủ công, và cách chứng minh giao diện cập nhật bằng kiểm thử.

## 1. Phân biệt dòng dữ liệu và cơ chế kiểm tra giao diện

RxJS quyết định **nguồn có phát giá trị không**, còn Angular change detection quyết định **view nào được kiểm tra để cập nhật DOM**.

```text
HTTP / FormControl / Subject / NgRx Store
                 |
              Observable
                 |
             next(value)
                 |
        Subscriber nhận giá trị
                 |
                 +-- AsyncPipe đánh dấu view cần kiểm tra
                 +-- toSignal cập nhật Signal được template đọc
                 +-- Subscribe thủ công: có tự đánh dấu view không?
                                     |
                             Angular change detection
                                     |
                                  Cập nhật DOM
```

Xét code trong OnPush component:

```ts
status = 'idle';

ngOnInit(): void {
  this.status$.subscribe(nextStatus => {
    this.status = nextStatus;
  });
}
```

`nextStatus` chắc chắn được gán khi callback chạy; nhưng **việc gán một property TypeScript thông thường không tự bảo đảm OnPush view được đánh dấu dirty**. Một click xảy ra sau đó có thể vô tình khiến màn hình cập nhật; điều này không chứng minh pipeline đúng.

Cần giải quyết **hai việc tách biệt**:

1. Kết nối dữ liệu vào state của view và thông báo cho Angular biết có thay đổi.
2. Sở hữu và dọn subscription đúng vòng đời component, màn hình hoặc feature.

`AsyncPipe` và `toSignal` thường xử lý cả hai tốt hơn một `subscribe` chỉ để gán property.

## 2. `Default` và `OnPush` là chiến lược gì?

```ts
import {
  ChangeDetectionStrategy, Component
} from '@angular/core';

@Component({
  selector: 'app-status',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Trạng thái: {{ status }}</p>`
})
export class StatusComponent {
  status = 'idle';
}
```

- **`ChangeDetectionStrategy.Default`**: component có thể được kiểm tra trong các lượt traversal change detection thông thường.
- **`ChangeDetectionStrategy.OnPush`**: Angular có thể bỏ qua subtree của component khi chưa có lý do cần kiểm tra. Đây là cách tránh kiểm tra không cần thiết, **không phải đóng băng giao diện**.
- **OnPush khác zoneless**: OnPush quy định chiến lược check subtree; việc ứng dụng có dùng `Zone.js` để hỗ trợ lập lịch change detection là câu hỏi khác.

### 2.1. Những điều có thể khiến OnPush view được kiểm tra

Các đường quan trọng gồm:

1. **Input binding nhận giá trị mới từ parent**. Với object/array, nên tạo **tham chiếu mới** thay vì mutate tại chỗ.
2. **Sự kiện Angular xử lý trong subtree**, chẳng hạn `(click)` ở button của component hoặc phần tử con.
3. **`AsyncPipe` nhận emission phù hợp**, cập nhật giá trị lưu và đánh dấu view chứa binding cần kiểm tra.
4. **Signal đọc trong template thay đổi** theo quy tắc equality của Signal; Angular theo dõi dependency và đánh dấu view.
5. **`ChangeDetectorRef.markForCheck()`** được gọi bởi code sở hữu view khi cập nhật một property imperative.

Không nên suy diễn rằng việc có `Zone.js` hoặc có một HTTP callback bất đồng bộ đồng nghĩa OnPush component sẽ luôn được đánh dấu. Zone có thể hỗ trợ **lập lịch một lượt check**, nhưng subtree OnPush không dirty vẫn có thể bị bỏ qua.

### 2.2. OnPush không tự quản lý RxJS

`OnPush` không tự gọi `subscribe()`; không tự unsubscribe khi component bị destroy; không tự bắt lỗi Observable; không tự hủy request cũ khi query thay đổi; không giải quyết duplicate HTTP từ nhiều consumer.

Đừng xem OnPush là một toán tử RxJS. Một nguồn có thể phát rất nhiều lần, nhưng DOM không nhất thiết repaint sau **mỗi** emission riêng biệt: change detection và render có lịch xử lý riêng.

## 3. `AsyncPipe`: cầu nối Observable → OnPush template

`AsyncPipe` là lựa chọn ưu tiên khi template cần hiển thị một Observable. Pipe này:

- Subscribe vào Observable/Promise mà template đang bind.
- Giữ giá trị mới nhất và **mark view for check** khi có dữ liệu mới cần hiển thị.
- Unsubscribe khi view bị hủy **hoặc** binding chuyển sang một Observable khác.

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy, Component
} from '@angular/core';
import { interval, map, take } from 'rxjs';

@Component({
  selector: 'app-counter',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>{{ message$ | async }}</p>`
})
export class CounterComponent {
  readonly message$ = interval(1000).pipe(
    map(index => 'Tick ' + index),
    take(5)
  );
}
```

Ở đây, component không subscribe thủ công, nhưng giao diện vẫn thay đổi sau mỗi emission mà Angular kiểm tra. Khi nguồn hoàn tất sau năm giá trị, pipe giữ giá trị cuối cùng để hiển thị; **complete không tự xóa binding**.

### 3.1. Trước emission đầu tiên có thể chưa có dữ liệu

Một HTTP Observable bất đồng bộ chưa phát giá trị thì `AsyncPipe` chưa có response để trả về, thường biểu diễn bằng `null` ở template.

```ts
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';

interface User {
  id: string;
  name: string;
}

@Component({
  selector: 'app-user',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (user$ | async; as user) {
      <p>Xin chào {{ user.name }}</p>
    } @else {
      <p>Đang tải người dùng...</p>
    }
  `
})
export class UserComponent {
  private readonly http = inject(HttpClient);
  readonly user$ = this.http.get<User>('/api/users/U01');
}
```

Giả định ứng dụng cấu hình `provideHttpClient()` và API trả đúng kiểu `User`. Ví dụ minh họa trạng thái ban đầu; ứng dụng thật cần xử lý lỗi HTTP để tránh hiện “Đang tải” mãi sau khi request lỗi.

### 3.2. Chỉ dùng một `AsyncPipe` khi cần đọc cùng giá trị nhiều lần

```html
<!-- Có thể tạo hai subscription nếu profile$ là HTTP cold chưa chia sẻ. -->
<p>{{ (profile$ | async)?.name }}</p>
<p>{{ (profile$ | async)?.role }}</p>
```

Mỗi instance pipe có subscription riêng. Có thể dùng alias:

```html
@if (profile$ | async; as profile) {
  <p>{{ profile.name }}</p>
  <p>{{ profile.role }}</p>
}
```

Lúc này chỉ có một binding `AsyncPipe` trong khối. Nếu **nhiều component** cùng cần một HTTP, đặt nguồn đã chia sẻ ở service/facade, ví dụ `shareReplay` trên **một Observable ổn định được tái sử dụng**. `AsyncPipe` không tự chia sẻ upstream giữa các component.

### 3.3. Không tạo Observable mới trong biểu thức template

```ts
// Không khuyến khích gọi liên tục từ template.
getProfile$() {
  return this.http.get('/api/profile');
}
```

```html
<p>{{ getProfile$() | async | json }}</p>
```

Hàm trên tạo một Observable mới mỗi lần chạy. `AsyncPipe` thấy identity của nguồn thay đổi có thể unsubscribe nguồn cũ rồi subscribe nguồn mới; HTTP cold bị khởi động lại.

Tạo property ổn định, hoặc cache/giữ một Observable trong service với khóa và vòng đời cụ thể:

```ts
readonly profile$ = this.http.get('/api/profile');
```

Một getter mới tạo `http.get(...).pipe(shareReplay(...))` mỗi lần gọi **vẫn** tạo nhiều Observable độc lập. Cần giữ đúng **cùng object Observable** nếu muốn chia sẻ.

## 4. OnPush và cập nhật bất biến

OnPush thường được dùng với dữ liệu bất biến: khi state mới có object/array reference mới, các input bindings và selector có tín hiệu thay đổi rõ ràng.

```ts
interface Product {
  id: string;
  name: string;
}

products: Product[] = [
  { id: 'P01', name: 'Bàn phím' }
];

// Không nên mutate trực tiếp để truyền qua input OnPush:
renameWrong(): void {
  this.products[0].name = 'Bàn phím mới';
}

// Tạo object con và mảng mới:
renameCorrect(): void {
  this.products = this.products.map(product =>
    product.id === 'P01'
      ? { ...product, name: 'Bàn phím mới' }
      : product
  );
}
```

Với child OnPush nhận `@Input() products`, Angular có thể không thấy một giá trị input mới nếu tham chiếu mảng giữ nguyên. Parent được kiểm tra không có nghĩa mọi OnPush child với input cũ sẽ được kiểm tra.

**Nuance:** nếu người dùng click trong child, subtree đó có thể được kiểm tra và vô tình nhìn thấy mutation. Điều này **không** khiến mutation tại chỗ trở thành chiến lược ổn định. Pure pipe, Signal equality và NgRx selector memoization vẫn có thể giữ kết quả cũ.

### Observable phát cùng object reference thì sao?

`AsyncPipe` có thể đánh dấu **view chứa pipe** khi nhận emission mới, kể cả payload là cùng object. Nhưng một child OnPush nhận object đó qua Input binding có thể không thấy identity mới; `distinctUntilChanged()` cũng có thể loại emission cùng tham chiếu.

```ts
import { BehaviorSubject } from 'rxjs';

interface Item {
  id: string;
  quantity: number;
}

const itemsSubject = new BehaviorSubject<readonly Item[]>([
  { id: 'P01', quantity: 1 }
]);

function increment(id: string): void {
  itemsSubject.next(
    itemsSubject.value.map(item =>
      item.id === id
        ? { ...item, quantity: item.quantity + 1 }
        : item
    )
  );
}
```

Với Signal, nên dùng `set`/`update` trả ra giá trị mới. Với NgRx, reducer trả state mới. Đừng mutate object rồi hy vọng một sự kiện khác sẽ kích hoạt render.

## 5. `toSignal`: chuyển Observable thành Signal có thể đọc đồng bộ

`toSignal` từ `@angular/core/rxjs-interop` tạo Signal được cập nhật theo Observable. Nó:

1. **Subscribe ngay lúc tạo** thay vì đợi template gọi Signal.
2. Giữ **giá trị mới nhất** được Observable phát.
3. Kết nối thay đổi Signal với view đọc Signal, phù hợp OnPush.
4. Theo mặc định dọn subscription theo vòng đời của injection context tạo Signal.

```ts
import {
  ChangeDetectionStrategy, Component, computed, inject
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith } from 'rxjs';

interface Profile {
  id: string;
  name: string;
}

type ProfileState =
  | { kind: 'loading' }
  | { kind: 'ready'; profile: Profile }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-profile',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>{{ summary() }}</p>
  `
})
export class ProfileComponent {
  private readonly http = inject(HttpClient);

  readonly state = toSignal(
    this.http.get<Profile>('/api/profile').pipe(
      map(profile => ({ kind: 'ready' as const, profile })),
      catchError(() =>
        of({ kind: 'error' as const, message: 'Không thể tải' })
      ),
      startWith({ kind: 'loading' } as const)
    ),
    { initialValue: { kind: 'loading' } as const }
  );

  readonly summary = computed(() => {
    const current = this.state();

    switch (current.kind) {
      case 'loading': return 'Đang tải...';
      case 'ready': return 'Xin chào ' + current.profile.name;
      case 'error': return current.message;
    }
  });
}
```

Component dùng `computed` vì cần suy ra một giá trị từ **state hiện tại**. HTTP vẫn là Observable bất đồng bộ; Signal không trực tiếp quyết định request nào được hủy do input mới.

### 5.1. `initialValue` và `requireSync`

Khi không cung cấp `initialValue`, Signal từ một nguồn HTTP bất đồng bộ có thể trả `undefined` trước response:

```ts
const profile = toSignal(this.http.get<Profile>('/api/profile'));
// Kiểu giá trị có thể là Profile | undefined.
```

`requireSync: true` chỉ dùng khi nguồn **chắc chắn phát đồng bộ trong lúc subscribe**, ví dụ `BehaviorSubject` đang có giá trị. Với HTTP bất đồng bộ, dùng `requireSync: true` có thể làm runtime báo lỗi do không có emission đồng bộ.

### 5.2. Chỉ tạo một `toSignal` tại vị trí sở hữu phù hợp

Đừng tạo `toSignal` lại trong `computed`:

```ts
// Không nên:
// readonly name = computed(() => toSignal(this.profile$)()?.name);
```

Cách này vừa tạo subscription không cần thiết, vừa có thể chạy ngoài injection context phù hợp. Tạo property `readonly profile = toSignal(this.profile$, { ... })` một lần rồi đọc `this.profile()` trong `computed`.

`toSignal` cũng **không tự cache nhiều HTTP cold khác nhau**. Nếu hai component mỗi component tạo một `toSignal(this.http.get(...))`, có thể có hai request. Chia sẻ ở service/data-access hoặc Store nếu cần.

## 6. Khi nào chọn `AsyncPipe`, `toSignal` hay subscribe thủ công?

| Nhu cầu | Cách thường ưu tiên | Kết nối OnPush | Quản lý subscription |
|---|---|---|---|
| Chỉ hiển thị Observable trong template | `AsyncPipe` | Đánh dấu view khi nhận giá trị | Pipe dọn khi view destroy/nguồn đổi |
| Dùng Observable trong `computed`/nhiều giá trị suy ra | `toSignal` | Template đọc Signal được Angular theo dõi | Tự dọn theo injection context mặc định |
| Tác dụng phụ imperative (SDK, analytics, một lệnh điều hướng) | `subscribe` có chủ đích | Nếu sửa property UI, dùng Signal hoặc `markForCheck` | Chủ sở hữu tự dọn, ví dụ `takeUntilDestroyed` |
| Trạng thái chia sẻ nhiều màn hình | NgRx selector + `AsyncPipe` hoặc `selectSignal` | Pipe/Signal thông báo view | Theo vòng đời consumer |
| Search/route đổi khiến request cũ vô hiệu | `switchMap` trước lớp hiển thị | Chọn AsyncPipe/Signal sau pipeline | Quản lý cả inner và owner |

### Subscribe thủ công đúng cách khi thật sự cần

```ts
import {
  ChangeDetectionStrategy, ChangeDetectorRef,
  Component, DestroyRef, inject
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

@Component({
  selector: 'app-manual',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>{{ latest }}</p>`
})
export class ManualComponent {
  private readonly cdr = inject(ChangeDetectorRef);
  private readonly destroyRef = inject(DestroyRef);

  readonly messages$ = new Subject<string>();
  latest = 'Chưa có dữ liệu';

  constructor() {
    this.messages$.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(message => {
      this.latest = message;
      this.cdr.markForCheck();
    });
  }
}
```

`markForCheck` **đánh dấu** view cần kiểm tra; nó không đồng nghĩa render DOM đồng bộ ngay tại dòng đó. `detectChanges()` là phép kiểm tra tường minh theo phạm vi view và chỉ nên dùng khi thật sự cần; gọi nó trên mọi emission để “sửa OnPush” thường che lỗi thiết kế.

Nếu side effect không thay đổi state hiển thị, không cần gọi change detection chỉ vì có một subscription.

## 7. Zone.js và zoneless không đồng nghĩa OnPush

Một ứng dụng có thể dùng OnPush trong cấu hình có Zone.js, hoặc trong cấu hình zoneless. Không nên gắn hai khái niệm làm một:

- **OnPush:** quyết định Angular có cần kiểm tra subtree view hay không.
- **Zone.js:** có thể hỗ trợ thông báo về các tác vụ bất đồng bộ trong ứng dụng dùng zone để lập lịch change detection.
- **Zoneless:** dựa vào các cơ chế thông báo thay đổi được Angular hỗ trợ, như Signals, AsyncPipe, `markForCheck` và event bindings.

Ngay cả khi một callback chạy bên trong Angular zone và hệ thống lập lịch một vòng change detection, **OnPush view chưa được đánh dấu vẫn có thể bị bỏ qua**.

### Callback bên ngoài Angular

Một thư viện SDK có thể gọi callback không đi qua event binding của Angular:

```ts
// Pseudocode của SDK ngoài Angular:
externalSdk.onMessage((payload: Message) => {
  this.latest = payload.text;
  // Gán property thường không tự bảo đảm view OnPush được kiểm tra.
});
```

Các phương án:

1. Chuyển callback thành Observable có teardown, rồi dùng `AsyncPipe`.
2. Cập nhật một Signal được template đọc.
3. Nếu giữ property thường, gọi `ChangeDetectorRef.markForCheck()` và dọn callback đúng vòng đời.

Trong cấu hình dùng zone, `NgZone.run` có thể phù hợp để đưa callback vào Angular zone; nhưng **chỉ chạy trong zone không thay cho việc đánh dấu OnPush view**. Cách dùng `AsyncPipe` và Signal thường linh hoạt hơn giữa các cấu hình zone/zoneless.

### OnPush vẫn có thể render quá nhiều

Nếu một `interval(10)` phát liên tục, template OnPush đọc stream qua AsyncPipe vẫn có thể được đánh dấu thường xuyên. Các toán tử `debounceTime`, `auditTime`, `sampleTime`, `distinctUntilChanged` có thể giảm tần suất cập nhật **khi ngữ nghĩa cho phép**.

Không được vô tình bỏ sự kiện nghiệp vụ quan trọng chỉ vì muốn ít render. Ví dụ hai lần click thanh toán là hai lần xảy ra riêng biệt; không dùng `distinctUntilChanged` một cách mù quáng trên action stream.

## 8. Ví dụ Angular hoàn chỉnh: Search + OnPush + AsyncPipe

Mục tiêu: người dùng tìm sản phẩm theo từ khóa; có trạng thái `idle`, `loading`, `ready`, `error`; input mới làm request cũ không còn quyền ghi kết quả; không subscribe thủ công; template dùng OnPush và render list có khóa ổn định.

```ts
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  Observable, catchError, distinctUntilChanged, map,
  of, startWith, switchMap, timer
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type SearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-search',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="product-query">Từ khóa</label>
    <input id="product-query" [formControl]="queryControl" />

    @if (vm$ | async; as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập từ khóa để tìm.</p>
        }
        @case ('loading') {
          <p>Đang tìm "{{ vm.query }}"...</p>
        }
        @case ('ready') {
          <p>{{ vm.products.length }} kết quả cho "{{ vm.query }}"</p>
          <ul>
            @for (product of vm.products; track product.id) {
              <li>{{ product.name }}</li>
            } @empty {
              <li>Không tìm thấy sản phẩm.</li>
            }
          </ul>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
      }
    }
  `
})
export class SearchComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly vm$: Observable<SearchVm> =
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      map(query => query.trim()),
      distinctUntilChanged(),
      switchMap(query =>
        query === ''
          ? of({ kind: 'idle' } as const)
          : timer(250).pipe(
              switchMap(() =>
                this.http.get<Product[]>('/api/products', {
                  params: { q: query }
                })
              ),
              map(products => ({
                kind: 'ready' as const,
                query,
                products
              })),
              catchError(() =>
                of({
                  kind: 'error' as const,
                  query,
                  message: 'Không thể tải sản phẩm'
                })
              ),
              startWith({ kind: 'loading' as const, query })
            )
      )
    );
}
```

Giả định Angular đã cấu hình `provideHttpClient()` và API `GET /api/products?q=...` trả đúng mảng `Product[]`.

### 8.1. Phân tích pipeline

```text
FormControl.valueChanges
       |
 startWith + trim + distinctUntilChanged
       |
 switchMap(query)   <-- query mới tới, dừng inner của query cũ
       |
       +-- rỗng -> idle
       |
       +-- có query:
             startWith(loading)
             timer(250) -> HttpClient.get(query)
             map(response) -> ready
             catchError -> error
       |
     Observable<SearchVm>
       |
     AsyncPipe (một binding)
       |
     mark view OnPush -> Angular change detection -> DOM
```

`timer(250)` nằm **trong `switchMap`**, do đó query mới làm subscription cho inner cũ kết thúc **ngay khi đi đến outer `switchMap`**; request mới chờ 250 ms trước khi bắt đầu. Nếu đặt `debounceTime(250)` **trước** `switchMap`, request cũ có thể tiếp tục phát trong thời gian chờ debounce.

`startWith({ kind: 'loading', query })` trong inner đưa trạng thái loading tới template ngay; `catchError` trong inner giúp một lỗi API không kết thúc toàn bộ nguồn `valueChanges`.

### 8.2. Vì sao phải dùng `track product.id`?

Khóa `track` trong `@for` giúp Angular tái sử dụng phần tử DOM cho từng sản phẩm theo ID khi danh sách thay đổi. Nó **không tự đánh dấu OnPush view** và cũng không hủy request cũ. Cần kết hợp đúng cả ba tầng: RxJS concurrency, AsyncPipe notification và danh tính item khi render.

Nếu UX muốn giữ kết quả cũ trong lúc tải query mới, view model nên kèm **query của dữ liệu đang hiển thị** để tránh nhầm kết quả của từ khóa cũ là kết quả hiện tại.

### 8.3. Ngữ nghĩa unsubscribe và backend

`switchMap` hủy subscription tới HTTP cũ khi query mới đến, giúp kết quả cũ không ghi đè output mới. Điều đó không bảo đảm server chắc chắn ngừng công việc đã nhận, nhất là POST/giao dịch. Với command có tác dụng phụ phải chọn concurrency theo nghiệp vụ và có cơ chế idempotency, không mặc định dùng `switchMap` như nút “rollback”.

## 9. Biến thể với `toSignal` và `computed`

Nếu component cần đọc state đồng bộ ở nhiều phương thức hoặc `computed`, có thể giữ pipeline RxJS rồi tạo Signal một lần.

```ts
import {
  ChangeDetectionStrategy, Component, computed, inject
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, map, of, startWith, switchMap
} from 'rxjs';

// Product và SearchVm có kiểu như ví dụ trên.
@Component({
  selector: 'app-search-signal',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input [formControl]="queryControl" />
    <p>{{ summary() }}</p>
  `
})
export class SearchSignalComponent {
  private readonly http = inject(HttpClient);
  readonly queryControl = new FormControl('', { nonNullable: true });

  private readonly state$ = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    switchMap(query =>
      query === ''
        ? of({ kind: 'idle' } as const)
        : this.http.get<Product[]>('/api/products', {
            params: { q: query }
          }).pipe(
            map(products => ({
              kind: 'ready' as const, query, products
            })),
            catchError(() =>
              of({
                kind: 'error' as const, query,
                message: 'Lỗi tải'
              })
            ),
            startWith({ kind: 'loading' as const, query })
          )
    )
  );

  readonly state = toSignal(this.state$, {
    initialValue: { kind: 'idle' } as const
  });

  readonly summary = computed(() => {
    const state = this.state();
    switch (state.kind) {
      case 'idle': return 'Chưa tìm kiếm';
      case 'loading': return 'Đang tải ' + state.query;
      case 'error': return state.message;
      case 'ready': return 'Tìm thấy ' + state.products.length;
    }
  });
}
```

Ví dụ này giản lược debounce để tập trung vào kết nối Signal; nó vẫn dùng `switchMap` để bỏ request cũ.

- `toSignal` nhận các emission và lưu **state cuối cùng**.
- `computed` tính từ Signal, không tạo HTTP mới.
- OnPush template đọc `summary()` được Angular theo dõi.
- Không cần thêm `AsyncPipe` cho **cùng nguồn** chỉ để OnPush hoạt động.

Nếu user gõ nhanh, chính logic `switchMap` quyết định hủy HTTP; `toSignal` không tự chọn request nào “mới nhất”.

## 10. NgRx Store, selector và OnPush

Với NgRx, Store là nguồn state chia sẻ; reducer cập nhật state từ action, selector suy ra view model; Effect điều phối HTTP.

Ví dụ một selector:

```ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';

interface Product {
  id: string;
  name: string;
}

interface CatalogState {
  products: readonly Product[];
  loading: boolean;
  error: string | null;
}

const selectCatalogState =
  createFeatureSelector<CatalogState>('catalog');

export const selectCatalogVm = createSelector(
  selectCatalogState,
  state => ({
    products: state.products,
    loading: state.loading,
    error: state.error
  })
);
```

Component OnPush có thể dùng Observable selector qua AsyncPipe:

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import { selectCatalogVm } from './catalog.selectors';

@Component({
  selector: 'app-catalog',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      @if (vm.loading) {
        <p>Đang tải catalog...</p>
      } @else {
        <p>{{ vm.products.length }} sản phẩm.</p>
      }
    }
  `
})
export class CatalogComponent {
  private readonly store = inject(Store);
  readonly vm$ = this.store.select(selectCatalogVm);
}
```

Hoặc dùng API Signal của Store:

```ts
// Trong component đã inject Store:
readonly vm = this.store.selectSignal(selectCatalogVm);

// Template OnPush:
// <p>{{ vm().products.length }} sản phẩm</p>
```

Hai cách đều phù hợp OnPush. Không cần `subscribe` thủ công vào mọi selector để gán property rồi gọi `detectChanges()`.

### 10.1. Reducer cập nhật bất biến để selectors và OnPush hoạt động đúng

```ts
import { createReducer, on } from '@ngrx/store';
import { catalogLoaded } from './catalog.actions';

// Giả định initialState: CatalogState đã được định nghĩa.
export const catalogReducer = createReducer(
  initialState,
  on(catalogLoaded, (state, { products }) => ({
    ...state,
    products: [...products],
    loading: false,
    error: null
  }))
);
```

Reducer nên là hàm thuần và không mutate state cũ. `state.products.push(...)` hoặc sửa nested field tại chỗ có thể làm selector memoization bỏ qua thay đổi và child OnPush không nhìn thấy input identity mới.

### 10.2. Không dùng `shareReplay` vô điều kiện trên selector

Store đã quản lý state chia sẻ. `store.select(...)` khác HTTP cold tạo request mới mỗi subscription. Thêm `shareReplay(1)` lên mọi selector có thể tạo lớp cache/vòng đời thừa và khiến khó xác định nguồn sự thật.

`shareReplay` hữu ích khi nhiều consumer cần **cùng một nguồn HTTP/polling** ngoài Store; lúc đó còn phải quản lý cache invalidation và quyền sở hữu subscription. Nếu response đã được nạp vào Store, nên dùng selector để UI đọc state thay vì tạo cache thứ hai thiếu đồng bộ.

### 10.3. OnPush không sửa được state nghiệp vụ sai

Nếu Effect xử lý chọn sản phẩm A rồi B nhưng response A đến sau B và reducer ghi response A vào state chung, OnPush vẫn render **state A đã bị ghi sai**. Sửa ở tầng `switchMap` hoặc đối chiếu `requestId`/`entityId` trong Effect/reducer; Change Detection chỉ phản ánh state được cung cấp, không quyết định response nào hợp lệ.

## 11. Bảng chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| `subscribe` log data mới nhưng OnPush property không đổi | Gán property thủ công, view chưa được mark | `AsyncPipe`, Signal hoặc `cdr.markForCheck()`; dọn subscription |
| Parent đổi field của object nhưng child OnPush không đổi | Object/array reference input không đổi | Cập nhật bằng object/array mới |
| Template danh sách đứng yên | Chưa có emission vào bridge, hoặc state bị mutate | Kiểm tra source, Signal/AsyncPipe và tính bất biến |
| Mỗi change detection lại gửi HTTP | Template gọi getter tạo Observable mới | Property ổn định, cache đúng scope |
| Lỗi HTTP nhưng UI mãi loading | Không mô hình hóa trạng thái lỗi | `catchError` thành state error có kiểu |
| Query mới nhưng hiện result của query cũ | HTTP cũ không hủy hoặc debounce hủy muộn | `switchMap` theo query, kiểm timing/response ID |
| Component destroy mà timer vẫn chạy | Subscribe thủ công thiếu teardown, hoặc shared stream refCount sai | `takeUntilDestroyed`, `AsyncPipe`/`toSignal`, lifecycle của cache |
| Click làm UI cập nhật, còn callback bên ngoài không | Click đánh dấu view, callback không thông báo | Dùng cầu nối chính thức thay vì dựa vào click |
| Signal bị mutate trực tiếp, không phản ứng | Identity giữ nguyên, không `set`/`update` đúng | Cập nhật bất biến |
| Selector không tính lại | Reducer mutate state cũ, selector memoized | Return state/field mới |
| Rất nhiều lần mark view | Stream emit quá dày | `auditTime`/`distinctUntilChanged` nếu semantics cho phép |
| Hai AsyncPipe đọc HTTP độc lập | Hai pipe subscription nguồn cold | Alias hoặc dùng một Observable chia sẻ ổn định |

Để debug, tách ba tầng:

1. **Nguồn:** dùng `tap(value => console.log('source', value))` để xác nhận emission.
2. **State bridge:** xác nhận AsyncPipe/Signal/property nhận giá trị và nguồn không bị complete/error bất ngờ.
3. **View:** kiểm tra OnPush trigger, input reference và thời điểm Angular kiểm tra template.

Không thêm `detectChanges()` vào mọi callback như một giải pháp chung vì nó có thể che vấn đề ownership, tạo kiểm tra lặp hoặc tác động hiệu năng.

## 12. Lỗi, vòng đời và chia sẻ nguồn trong OnPush

### 12.1. `AsyncPipe` dọn pipeline, `switchMap` dọn request cũ

```ts
readonly results$ = this.query.valueChanges.pipe(
  switchMap(query =>
    this.http.get('/api/search', { params: { q: query } })
  )
);
```

- `AsyncPipe` unsubscribe **toàn pipeline** khi view bị destroy hoặc nguồn binding đổi.
- `switchMap` unsubscribe **inner HTTP trước** khi query mới đến.
- Một trong hai **không tự thay** tầng còn lại.

Với subscribe thủ công, dùng `takeUntilDestroyed` ở vị trí bảo đảm upstream **và inner** đều được dọn. Đặt operator lifecycle trước một higher-order operator đôi khi chỉ complete outer và để inner chạy tới lúc hoàn tất, sai yêu cầu hủy ngay.

### 12.2. Lỗi không nên biến UI thành loading vĩnh viễn

`AsyncPipe` không tự tạo một state lỗi hiển thị cho HTTP error; `toSignal` cũng không tự thiết kế trạng thái error cho người dùng. Dùng union type:

```ts
type LoadState<T> =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; data: T }
  | { kind: 'error'; message: string };
```

và xử lý `catchError` có chủ đích. Khi HTTP inner lỗi, đặt `catchError` **trong `switchMap`** để các thay đổi query sau vẫn có thể được xử lý. Tránh `catchError(() => of([]))` nếu mảng rỗng cũng là dữ liệu hợp lệ và UX cần phân biệt lỗi.

### 12.3. `shareReplay` không phải một tính năng của OnPush

```ts
readonly products$ = this.http.get<Product[]>('/api/products').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Nếu cùng một property trên được giữ ở service và nhiều component subscribe, nguồn HTTP có thể được chia sẻ/replay. Nhưng nếu mỗi component tự tạo property tương tự, vẫn có nhiều HTTP request.

`AsyncPipe`/`toSignal` xử lý thông báo view và dọn consumer; `shareReplay` xử lý upstream sharing. Sau khi HTTP đã complete, replay buffer có thể vẫn tồn tại cho consumer muộn, dù `refCount: true`. Cần cache invalidation khi server thay đổi.

### 12.4. Signal cập nhật có ý nghĩa với OnPush

```ts
import { signal } from '@angular/core';

interface CounterState {
  count: number;
  history: readonly number[];
}

const counter = signal<CounterState>({ count: 0, history: [] });

counter.update(previous => {
  const count = previous.count + 1;
  return {
    count,
    history: [...previous.history, count]
  };
});
```

Đây là phép cập nhật bất biến tạo object/mảng mới. Trái lại, mutate `counter().history` trực tiếp không tự thông báo Angular về một state mới.

## 13. Kiểm thử UI OnPush, input identity và hủy HTTP

Bài học này cần test cả **dữ liệu RxJS** lẫn **kết quả DOM**. Unit test của `map` chưa chứng minh view OnPush hiển thị đúng sau emission.

### 13.1. `AsyncPipe` cập nhật OnPush template

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy, Component
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';

@Component({
  selector: 'app-status-test',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>{{ status$ | async }}</p>`
})
class StatusTestComponent {
  readonly status$ = new Subject<string>();
}

describe('OnPush + AsyncPipe', () => {
  it('hiển thị emission mới', async () => {
    const fixture = TestBed.createComponent(StatusTestComponent);
    fixture.detectChanges(); // AsyncPipe bắt đầu subscribe.

    fixture.componentInstance.status$.next('ready');

    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('ready');
  });
});
```

Test khẳng định OnPush template có cập nhật khi Observable phát; không chỉ kiểm mảng giá trị của một subscriber. Dùng `whenStable()` và công cụ test change detection phù hợp, không chờ timer thật bằng sleep ngẫu nhiên.

### 13.2. OnPush nhận input object mới

```ts
import {
  ChangeDetectionStrategy, Component, Input
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

interface Profile {
  name: string;
}

@Component({
  selector: 'app-name-child',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span>{{ profile.name }}</span>`
})
class NameChildComponent {
  @Input({ required: true }) profile!: Profile;
}

it('render khi input nhận object mới', () => {
  const fixture = TestBed.createComponent(NameChildComponent);

  fixture.componentRef.setInput('profile', { name: 'A' });
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent).toContain('A');

  fixture.componentRef.setInput('profile', { name: 'B' });
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent).toContain('B');
});
```

`setInput` là API test phù hợp để Angular xử lý input binding và đánh dấu OnPush view. Việc gán trực tiếp `fixture.componentInstance.profile = ...` không luôn mô phỏng chính xác thay đổi input từ parent.

### 13.3. `HttpTestingController` kiểm thử request cũ bị hủy

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

describe('search HTTP', () => {
  it('không giữ request cũ sau query mới', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });

    const http = TestBed.inject(HttpClient);
    const httpMock = TestBed.inject(HttpTestingController);
    const queries$ = new Subject<string>();
    const received: string[][] = [];

    const sub = queries$.pipe(
      switchMap(query =>
        http.get<string[]>('/api/search', {
          params: { q: query }
        })
      )
    ).subscribe(values => received.push(values));

    queries$.next('A');
    const oldReq = httpMock.expectOne(request =>
      request.url === '/api/search' &&
      request.params.get('q') === 'A'
    );

    queries$.next('B');
    expect(oldReq.cancelled).toBeTrue();

    const newReq = httpMock.expectOne(request =>
      request.url === '/api/search' &&
      request.params.get('q') === 'B'
    );
    newReq.flush(['B/1']);

    expect(received).toEqual([['B/1']]);

    sub.unsubscribe();
    httpMock.verify();
  });
});
```

Test này kiểm tra subscription/transport phía Angular, không chứng minh backend đã rollback việc của request A. Để kiểm UI cuối cùng, kết hợp với component test OnPush và khẳng định DOM hiển thị dữ liệu B.

### 13.4. Danh sách ca cần kiểm

- Nguồn chưa phát thì UI hiện loading hoặc empty state hợp lệ.
- Nguồn error thì UI có state lỗi, không kẹt loading.
- Component destroy thì không còn subscription ngoài ý muốn.
- Input object/array tham chiếu mới khiến OnPush child cập nhật.
- Mutation tại chỗ không được dùng như quy tắc gửi tín hiệu cập nhật.
- Query A/B đến liên tiếp, response cũ không ghi đè kết quả mới.
- Callback bên ngoài Angular có đường notification hợp lệ.
- Nhiều consumer chung một data-access source có số lần HTTP dự kiến.
- NgRx reducer immutable và selector cập nhật đúng khi action đến.
- Stream phát dày không khiến ứng dụng xử lý DOM thừa trái kỳ vọng.

## 14. Bài tập tự thực hành

### Bài A — Vì sao log mới nhưng OnPush không cập nhật?

```ts
@Component({
  selector: 'app-a',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>{{ message }}</p>`
})
export class AComponent {
  message = 'Chờ';

  constructor(service: EventService) {
    service.message$.subscribe(value => {
      this.message = value;
    });
  }
}
```

Hãy chỉ ra hai vấn đề và nêu hai hướng sửa.

<details>
<summary>Đáp án bài A</summary>

Một: việc gán property không tự bảo đảm OnPush view được đánh dấu. Hai: subscription không có teardown theo vòng đời.

Cách gọn: để template dùng `{{ message$ | async }}` với `readonly message$ = service.message$` và import `AsyncPipe`. Nếu imperative subscription thật sự cần, dùng `takeUntilDestroyed` và `ChangeDetectorRef.markForCheck()` sau khi gán property.

</details>

### Bài B — Vì sao child không nhận state mới?

Parent truyền mảng sản phẩm cho child OnPush, rồi chạy:

```ts
this.products[0].name = 'Tên mới';
```

Hãy sửa theo nguyên tắc bất biến.

<details>
<summary>Đáp án bài B</summary>

Mảng vẫn là cùng một tham chiếu, object con cũng được mutate tại chỗ. Có thể dùng:

```ts
this.products = this.products.map((item, index) =>
  index === 0
    ? { ...item, name: 'Tên mới' }
    : item
);
```

Nếu state ở Signal, dùng `productsSignal.update(items => items.map(...))`. Điều này tạo tham chiếu mới giúp child input, selector và view nhận thay đổi đúng.

</details>

### Bài C — Chọn cầu nối theo nhu cầu

Chọn `AsyncPipe`, `toSignal`, hoặc subscribe có teardown và `markForCheck` khi phù hợp:

1. Template chỉ hiển thị trạng thái mới nhất của `status$`.
2. Component cần dùng `computed` suy ra giá trị từ Observable.
3. Một callback SDK phải cập nhật property của OnPush component.
4. Luồng tìm kiếm cần hủy HTTP cũ khi query mới đến.

<details>
<summary>Đáp án bài C</summary>

1. Dùng `AsyncPipe`.
2. Dùng `toSignal` một lần và `computed`; có initial value nếu nguồn không phát đồng bộ.
3. Có thể chuyển SDK event thành Observable/Signal; nếu imperative subscribe thì cleanup và `markForCheck` khi gán property UI.
4. Dùng `switchMap` cho concurrency, sau đó dùng `AsyncPipe` hoặc `toSignal` để kết nối UI. Hủy HTTP và thông báo OnPush view là hai trách nhiệm khác nhau.

</details>

### Bài D — UI render đúng nhưng dữ liệu sai

Một NgRx Effect đang tải sản phẩm A; người dùng chuyển sang B; response A về sau response B và reducer ghi dữ liệu A vào state đang chọn B. Component dùng `OnPush` và `selectSignal`.

1. Chuyển sang Default change detection có sửa lỗi không?
2. Cần sửa ở tầng nào?
3. Vì sao chỉ test selector chưa đủ?

<details>
<summary>Gợi ý bài D</summary>

1. **Không**. OnPush đang hiển thị đúng state nhưng state đó sai nghiệp vụ.
2. Xử lý concurrency tại Effect (`switchMap` nếu chỉ quan tâm lựa chọn mới nhất) hoặc đối chiếu `requestId`/entity ID trước khi reducer cập nhật; reducer phải immutable.
3. Test selector chỉ chứng minh state được biến thành view model, chưa kiểm thứ tự HTTP response và chưa chứng minh DOM OnPush cập nhật. Cần test Effect/request lifecycle và UI.

</details>

## 15. Checklist phối hợp RxJS Observable và OnPush

- [ ] Đã phân biệt Observable emission với thông báo view cần kiểm tra?
- [ ] Dữ liệu chỉ hiển thị có thể dùng `AsyncPipe` thay vì subscribe thủ công?
- [ ] Khi cần `computed`, đã dùng `toSignal` một lần ở injection context với initial value phù hợp?
- [ ] Có vô tình tạo Observable/HTTP mới mỗi lần template được kiểm tra không?
- [ ] Nhiều binding của cùng giá trị đã dùng alias hoặc sharing có danh tính Observable ổn định?
- [ ] Child OnPush nhận input object/array mới khi state thay đổi?
- [ ] Signal/NgRx reducer không mutate state tại chỗ?
- [ ] Subscribe thủ công có cleanup và `markForCheck` nếu cập nhật property UI?
- [ ] Có phân biệt OnPush với Zone.js/zoneless và không phụ thuộc callback ngoài Angular?
- [ ] `switchMap` hủy inner đúng lúc query/route param mới đến?
- [ ] `catchError` ở đúng nơi để một request lỗi không giết luồng input?
- [ ] Có tránh dùng `complete`/`finalize` làm bằng chứng nghiệp vụ thành công?
- [ ] Nếu dùng `shareReplay`, các consumer có dùng đúng cùng Observable và cache có invalidation?
- [ ] NgRx Effect xử lý concurrency, reducer immutable, selector trả state đúng?
- [ ] Đã kiểm thử OnPush DOM khi Observable emit, response đến muộn và component destroy?
- [ ] Với stream phát dày, có kiểm tra nhu cầu sampling mà không mất event quan trọng?

**Ghi nhớ:** `OnPush` quyết định **khi nào Angular cần kiểm tra view**, còn `Observable` quyết định **giá trị nào được phát**. `AsyncPipe` và `toSignal` là cầu nối tiêu chuẩn; subscribe thủ công cần teardown và đôi khi `markForCheck()`. State nên cập nhật bất biến, request cũ cần chính sách `switchMap` hoặc đối chiếu ID, còn NgRx/Signal cung cấp giá trị hiện tại đúng phạm vi. **Change detection hiển thị state được đưa tới nó, không tự sửa state nghiệp vụ sai.**
