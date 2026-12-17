# Chuyển Signal sang Observable bằng toObservable

Trong Angular, **Signal** phù hợp để biểu diễn trạng thái đồng bộ đang có: từ khóa tìm kiếm hiện tại, ID sản phẩm đang chọn, bộ lọc của người dùng hoặc chế độ xem. Trong khi đó, **RxJS Observable** rất mạnh khi cần kết hợp các nguồn, điều phối thời gian, xử lý HTTP và **hủy yêu cầu cũ**. Hàm `toObservable` thuộc `@angular/core/rxjs-interop` là cầu nối để sử dụng một Signal làm nguồn dữ liệu đầu vào cho pipeline RxJS.

Nhưng cầu nối này có hợp đồng khác với một event stream thuần túy: **`toObservable` phản ánh các giá trị Signal sau khi Angular đồng bộ hóa, không bảo đảm phát đủ mọi lần `set` trung gian**. Hiểu đúng việc đăng ký, thời điểm phát, injection context và cleanup sẽ giúp tránh request trùng, dữ liệu lỗi thời và kỳ vọng sai về số lượng emission.

Bài nằm trong chương **Signals và RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**, hướng tới tổ chức trạng thái và sự kiện trong Angular bằng Signals, RxJS, NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy request lỗi thời và kiểm thử chuyển đổi trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tạo Observable từ một Signal bằng `toObservable` và xác định đúng nơi gọi hàm trong Angular.
2. Phân biệt việc đọc Signal đồng bộ với việc nhận emission của Observable sau khi Signal **ổn định**.
3. Giải thích vai trò của Angular `effect` và bộ đệm phát lại một giá trị trong cơ chế `toObservable`.
4. Dự đoán vì sao nhiều lần `set` đồng bộ có thể chỉ tạo một emission và vì sao hai lần gán cùng giá trị không phải hai event riêng.
5. Dùng `computed` để chuẩn hóa/lựa chọn state trước khi đưa sang RxJS, và `distinctUntilChanged` khi cần lọc giá trị tương đương trong Observable.
6. Xây pipeline `toObservable` → `switchMap` → HTTP → state `loading/ready/error`, hủy request cũ và quản lý debounce.
7. Phân biệt `toObservable` với `toSignal`, `Subject` và xử lý event phải giữ **từng lần xảy ra**.
8. Hiểu vòng đời của bridge, `Injector`, `DestroyRef`, `AsyncPipe`, `shareReplay` và những thay đổi khi component bị hủy.
9. Viết kiểm thử thời điểm phát, tính ổn định, hủy request và phạm vi subscription.

## 2. Khi nào cần chuyển Signal thành Observable?

Giả sử một màn hình sản phẩm có các state:

- `selectedCategory = signal('all')`: danh mục đang chọn.
- `keyword = signal('')`: từ khóa hiện tại.
- `showInStockOnly = signal(false)`: chỉ hiển thị sản phẩm còn hàng.

Template Angular có thể đọc trực tiếp những Signal này. Nếu lọc một mảng đã có trong bộ nhớ, một `computed` thường là đủ:

```ts
import { computed, signal } from '@angular/core';

type Product = Readonly<{
  id: string;
  name: string;
  inStock: boolean;
}>;

const products = signal<readonly Product[]>([]);
const onlyInStock = signal(false);

const visibleProducts = computed(() => {
  const filter = onlyInStock();

  return products().filter(product =>
    !filter || product.inStock,
  );
});
```

Ở đây không có yêu cầu bất đồng bộ: `computed` biểu diễn **giá trị dẫn xuất hiện tại** mà không cần một subscription RxJS.

Tuy nhiên, nếu mỗi lần đổi `selectedCategory` cần gọi HTTP tới server, ta muốn dùng những operator như `switchMap`, `catchError`, `debounceTime`, `retry`, `combineLatest` hoặc `shareReplay`. `toObservable` giúp biến Signal thành **đầu vào RxJS** thay vì viết `effect` và tự subscribe HTTP ở mỗi lần giá trị đổi.

### 2.1. Bảng chọn hướng xử lý

| Nhu cầu | Công cụ thường phù hợp | Lý do |
| --- | --- | --- |
| Đọc giá trị hiện tại trong template | Signal | Đọc đồng bộ bằng `value()`. |
| Tính tổng, lọc mảng, suy ra nhãn từ các Signal | `computed` | Dẫn xuất đồng bộ, không tạo side effect. |
| Dùng ID Signal để gọi HTTP và hủy request cũ | `toObservable(id)` + `switchMap` | Chuyển state sang luồng điều phối bất đồng bộ. |
| Biến Observable HTTP thành giá trị cho template Signals | `toSignal` | Giữ giá trị emission mới nhất theo context. |
| Bắt **từng** click xuất báo cáo dù hai lần payload giống nhau | DOM event/`Subject`/NgRx action | State Signal không lưu tất cả event occurrence. |
| Cần lịch sử đầy đủ hoặc audit qua lần khởi động lại | Event journal/storage bền vững | Bridge Signal–Observable không tự lưu log. |

**Nguyên tắc:** Chuyển đổi khi cần năng lực luồng theo thời gian, không chuyển chỉ vì muốn thay một hàm `computed` thuần bằng pipeline dài hơn.

## 3. API cơ bản của `toObservable`

`toObservable` được import từ `@angular/core/rxjs-interop`:

```ts
import { Component, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-counter-interop',
  standalone: true,
  template: `
    <button (click)="increment()">Tăng</button>
    <p>Giá trị Signal: {{ count() }}</p>
  `,
})
export class CounterInteropComponent {
  readonly count = signal(0);

  // Được tạo trong injection context của component.
  readonly count$ = toObservable(this.count);

  increment(): void {
    this.count.update(value => value + 1);
  }
}
```

Hai giao diện có ý nghĩa khác nhau:

- `count()`: lấy **giá trị hiện hành đồng bộ**, ví dụ `0` hoặc `1`.
- `count$`: là một `Observable<number>` để dùng với `map`, `filter`, `distinctUntilChanged`, `switchMap` hoặc `AsyncPipe`.

Tên biến có ký hiệu `$` là quy ước phổ biến để dễ phân biệt Observable với Signal, không phải cú pháp bắt buộc của TypeScript.

Ví dụ sử dụng tiếp trong pipeline:

```ts
import { map } from 'rxjs';

readonly doubled$ = this.count$.pipe(
  map(value => value * 2),
);
```

Đoạn này là field minh họa đặt trong class trên. Nếu chỉ dùng `doubled$` để hiển thị gấp đôi, `computed(() => this.count() * 2)` có thể đơn giản hơn. Điểm mạnh của Observable xuất hiện khi có **thời gian, sự kiện hoặc request bất đồng bộ**.

### 3.1. Đường dữ liệu

```mermaid
flowchart LR
    A[Writable Signal: query] --> B[Angular effect theo dõi Signal]
    B --> C[toObservable bridge]
    C --> D[Observable query$]
    D --> E[RxJS switchMap / catchError]
    E --> F[HTTP response / view state]
    F --> G[AsyncPipe hoặc toSignal]
    G --> H[Angular template]
```

Bridge giữ việc **theo dõi state** ở một đầu và cung cấp notifications Observable cho đầu kia. Nó không làm `Signal` biến thành một `Subject` mà component được phép gọi `next()`; nguồn sự thật vẫn là Signal.

## 4. Ngữ nghĩa phát giá trị: đồng bộ khi đọc, bất đồng bộ khi quan sát

Khi gọi `query()`, giá trị Signal có ngay trong ngữ cảnh JavaScript hiện tại:

```ts
const query = signal('angular');

query.set('rxjs');
console.log(query()); // 'rxjs', đọc đồng bộ.
```

Với `toObservable(query)`, Angular dùng một `effect` để theo dõi Signal và đưa giá trị vào cơ chế phát lại của Observable. Việc `effect` chạy và thông báo tới người nghe đi theo lịch đồng bộ hóa của Angular, **không được hiểu là mỗi `query.set(...)` lập tức gọi `subscriber.next(...)` ngay trong cùng call stack**.

Trong Angular hiện đại, mô tả quan trọng của `toObservable` là:

- Giá trị đầu tiên **nếu đã có trong bộ đệm bridge** có thể đến với subscriber **một cách đồng bộ**.
- Nếu effect chưa chạy để ghi giá trị đầu vào bridge, subscriber có thể phải đợi lượt đồng bộ hóa đầu tiên.
- Các giá trị mới sau đó được phát khi Angular chạy effect và Signal đã ổn định; không bảo đảm notification riêng cho mỗi lần `set` liên tiếp.
- Thứ tự quan sát nên được kiểm thử theo **mốc ổn định của Angular**, thay vì dựa vào timing ngầm của một dòng `subscribe()`.

### 4.1. Nhiều `set` liên tiếp có thể chỉ phát giá trị cuối

```ts
readonly keyword = signal('A');
readonly keyword$ = toObservable(this.keyword);

changeRapidly(): void {
  this.keyword.set('B');
  this.keyword.set('C');
  this.keyword.set('D');

  console.log(this.keyword()); // 'D' ngay lúc này.
}
```

Nếu không có một lần effect chạy xen giữa ba lệnh, `keyword$` **không được bảo đảm phát đủ B, C, D**; trong tình huống phổ biến nó sẽ chỉ phát giá trị đã ổn định là D.

```text
Các lần gán Signal (cùng một đợt JS):
  A -> B -> C -> D
                  |
             Signal hiện tại: D
                  |
         Angular đồng bộ hóa / effect
                  |
        Observable có thể phát D
        (không có emission riêng cho B, C)
```

Không xây bộ đếm lượt bấm, cơ chế audit hay hệ thống command với giả định `toObservable` bảo tồn mọi trạng thái trung gian.

### 4.2. Vì sao `toObservable` khác `Subject.next`?

```ts
import { Subject } from 'rxjs';

const events = new Subject<string>();
const seen: string[] = [];

const sub = events.subscribe(value => seen.push(value));

events.next('refresh');
events.next('refresh');
events.next('refresh');

console.log(seen); // ['refresh', 'refresh', 'refresh']
sub.unsubscribe();
```

Một `Subject` truyền ba emission cho subscriber đang nghe (nếu không có operator chặn/lọc). Trong khi đó, `signal('refresh')` rồi `set('refresh')` ba lần chỉ mô tả **một state hiện hành**, không phải ba event.

`Subject` cũng **không** giữ event cho subscriber đến sau. Nếu cần lưu đủ sự kiện, phải có một journal hoặc cơ chế storage rõ ràng. `toObservable` phù hợp nhất khi ta cần **trạng thái mới nhất** làm đầu vào cho một luồng RxJS.

## 5. Cơ chế đằng sau: effect và phát lại giá trị gần nhất

Ở mức khái niệm, `toObservable` sử dụng một Angular effect để quan sát Signal và một **`ReplaySubject<T>(1)` nội bộ** để phát lại giá trị đã quan sát gần nhất cho các subscriber Observable. Đây là chi tiết thực thi hữu ích để hiểu hành vi, không phải một Subject mà consumer có quyền gọi `next()`.

```text
       signal<T>
           |
           | đọc mỗi khi effect chạy
           v
    Angular effect
           |
           | ghi giá trị đã quan sát
           v
  bộ đệm phát lại gần nhất
           |
           +-------- subscriber A
           +-------- subscriber B
           +-------- subscriber đến sau
```

Đây là **mô hình tư duy**, không phải lời hứa API rằng ứng dụng có thể truy cập hoặc can thiệp vào Subject nội bộ. `toObservable` trả một Observable chỉ đọc.

Hệ quả hữu ích:

1. Gọi `toObservable` **một lần** để tạo bridge rồi đưa Observable đó tới nhiều consumer sẽ thuận lợi hơn tạo lại bridge cho mỗi người đọc.
2. Subscriber đến sau có thể nhận giá trị gần nhất từ bridge đã được effect cập nhật, thay vì phải đợi một lần `set` tiếp theo.
3. Khi consumer ngừng nghe, việc unsubscribe ngừng consumer đó nhận notification, nhưng **không nên suy rằng Angular effect nội bộ của bridge đã bị hủy ngay chỉ vì không còn subscriber**. Vòng đời bridge thuộc injection context.
4. `toObservable` không tự mở HTTP; chỉ những pipeline RxJS downstream có subscriber mới thực thi các nguồn cold như `HttpClient.get(...)`.

### 5.1. Bridge và pipeline HTTP có các vòng đời khác nhau

```ts
readonly selectedId$ = toObservable(this.selectedId);

readonly details$ = this.selectedId$.pipe(
  switchMap(id => this.api.getById(id)),
);
```

Giả sử `selectedId` là Signal ID và `api.getById` trả HTTP Observable:

- `toObservable` theo dõi Signal trong context nó được tạo.
- `details$` là một pipeline RxJS được định nghĩa nhưng **chưa gọi HTTP nếu không có subscriber downstream**.
- Khi `AsyncPipe` subscribe vào `details$`, nó kích hoạt pipeline HTTP theo ID được phát.
- Khi `AsyncPipe` unsubscribe, subscription tới HTTP đang chờ được đóng. Nhưng bridge `selectedId$` có thể vẫn tồn tại cho tới khi injector sở hữu nó bị hủy.
- Nếu có hai subscription độc lập trực tiếp vào `details$`, chúng có thể tạo **hai HTTP request**; muốn chia sẻ request phải cấu hình `shareReplay` hoặc một cache có ownership đúng.

`toObservable` **không phải** operator tự cache HTTP.

## 6. Injection context: tạo bridge đúng nơi

`toObservable` cần một Angular **injection context** để tạo effect và gắn nó với một injector có vòng đời được quản lý. Constructor hoặc field initializer của component/service do Angular tạo thường phù hợp.

### 6.1. Dùng trực tiếp trong field initializer

```ts
import { Component, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-category-view',
  standalone: true,
  template: '',
})
export class CategoryViewComponent {
  readonly category = signal('all');
  readonly category$ = toObservable(this.category);
}
```

Trong ví dụ này Angular tạo component và chạy các field initializer trong injection context. Khi context bị hủy, bridge cũng được dọn theo vòng đời tương ứng.

### 6.2. Gọi trong event handler cần truyền `Injector` rõ ràng

Không nên tạo `toObservable` mỗi lần người dùng bấm nút:

```ts
onRefresh(): void {
  // Anti-pattern nếu gọi ngoài injection context:
  const stream$ = toObservable(this.category);
  stream$.subscribe(...);
}
```

Event handler thông thường **không có injection context hiện hành**. Đoạn trên có thể phát lỗi Angular vì thiếu context; nếu ép truyền injector mà vẫn tạo bridge mỗi lần bấm, sẽ có **nhiều effect, nhiều subscription** không cần thiết.

Nếu thực sự phải tạo bridge trong một phương thức, inject `Injector` lúc tạo class và truyền vào tùy chọn:

```ts
import { Component, Injector, inject, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

@Component({
  selector: 'app-lazy-bridge',
  standalone: true,
  template: '',
})
export class LazyBridgeComponent {
  private readonly injector = inject(Injector);
  readonly category = signal('all');

  // Tạo một lần và giữ lại nếu phải tạo qua một phương thức.
  private bridge$?: Observable<string>;

  getCategory$(): Observable<string> {
    return this.bridge$ ??= toObservable(this.category, {
      injector: this.injector,
    });
  }
}
```

Hành vi quan trọng không phải cú pháp `??=`, mà là **một bridge instance** được tái sử dụng và có `Injector` gắn vòng đời. Tùy yêu cầu, giải pháp field initializer ở mục 6.1 vẫn đơn giản nhất.

### 6.3. Khác biệt root service và component-scoped service

| Nơi tạo `toObservable` | Vòng đời bridge thường theo | Tình huống hợp lý |
| --- | --- | --- |
| Component | Injector/context component | Bộ lọc và ID chỉ phục vụ view đó. |
| Service được provide ở component | Injector/context của host component | Một phiên editor/feature UI. |
| Service `providedIn: 'root'` | Root application injector | State dùng chung toàn ứng dụng; cần reset/invalidation rõ. |
| Context qua `Injector` tường minh | Injector được truyền vào | Tạo ngoài constructor nhưng vẫn có owner rõ. |

Khi component dùng một bridge được tạo trong root service, việc component destroy không hủy root service. Ngược lại, nếu root service giữ một Observable được tạo bằng bridge thuộc một component đã bị hủy, nguồn đó không phù hợp làm dữ liệu sống mãi cho các component tương lai. Hãy đặt bridge ở **owner có vòng đời đúng**.

## 7. Equality và trạng thái dẫn xuất trước khi chuyển đổi

`toObservable` không thay thế cơ chế equality của Signal. Mặc định Writable Signal sử dụng `Object.is`, vì vậy cập nhật cùng một giá trị nguyên thủy không được xem là một thay đổi state mới.

```ts
const category = signal('all');
const category$ = toObservable(category);

category.set('all');    // Cùng giá trị, không có lý do state đổi.
category.set('fruit');  // Giá trị mới.
```

Với object, hãy chú ý tham chiếu và bất biến dữ liệu:

```ts
type Filter = Readonly<{
  term: string;
  inStockOnly: boolean;
}>;

readonly filter = signal<Filter>({
  term: '',
  inStockOnly: false,
});

changeTerm(term: string): void {
  this.filter.update(current => ({
    ...current,
    term,
  }));
}
```

Đoạn trên là thành viên class Angular minh họa. Tạo object mới giúp Angular thấy một state mới theo equality mặc định; nhưng nếu cùng một đợt JavaScript gán ba object khác nhau, `toObservable` vẫn không bảo đảm phát đủ cả ba object trung gian.

### 7.1. Chuẩn hóa với `computed` trước khi tạo Observable

```ts
import { computed, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

readonly rawQuery = signal('');
readonly normalizedQuery = computed(() =>
  this.rawQuery().trim().toLowerCase(),
);

readonly query$ = toObservable(this.normalizedQuery);
```

Ưu điểm:

- `rawQuery` giữ nội dung form người dùng nhập.
- `normalizedQuery` biểu diễn **giá trị cần đưa tới API**.
- `query$` có dữ liệu đã chuẩn hóa, thuận tiện kết hợp operator RxJS.
- Nếu nhiều lần nhập khác nhau về khoảng trắng/chữ hoa nhưng ra cùng giá trị chuẩn hóa, có thể không cần request mới.

Nếu query thực sự cần phân biệt chữ hoa/chữ thường hoặc cần giữ khoảng trắng, không được chuẩn hóa theo ví dụ. Chuẩn hóa phải theo contract API/UX, không chỉ để “giảm emission”.

### 7.2. `distinctUntilChanged` có còn cần thiết?

`toObservable` theo dõi Signal và equality của nó, nhưng downstream có thể có `map`, phép biến đổi hoặc các nguồn trộn khiến giá trị tương đương xuất hiện nhiều lần. `distinctUntilChanged` là cách thể hiện chính sách dedupe trong pipeline Observable.

```ts
readonly requestQuery$ = toObservable(this.rawQuery).pipe(
  map(query => query.trim().toLowerCase()),
  distinctUntilChanged(),
);
```

Đối với event mà **mỗi lần lặp đều quan trọng**, tránh dùng `distinctUntilChanged` vô ý vì nó loại bỏ emission hợp lệ. Nhưng với trạng thái truy vấn server, việc không gửi hai request cùng query chuẩn hóa thường hợp lý.

## 8. Ví dụ Angular hoàn chỉnh: Signal tìm kiếm + HTTP có hủy

Ta thiết kế một màn hình tìm sản phẩm. Yêu cầu:

1. Input lưu nội dung hiện tại trong một Signal.
2. Từ khóa được chuẩn hóa và chỉ truy vấn khi có tối thiểu hai ký tự.
3. Không gọi HTTP liên tục cho mỗi phím gõ; đợi khoảng **300 ms** trước khi thực hiện truy vấn.
4. Khi từ khóa mới đã được `toObservable` phát ra, **request cũ phải bị hủy ngay**, không đợi hết 300 ms của từ khóa mới.
5. Mỗi trạng thái tải/kết quả/lỗi phải mang **term** tương ứng, không hiển thị kết quả cũ như thể thuộc truy vấn mới.
6. Template sở hữu subscription qua `AsyncPipe`.

### 8.1. API service

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type Product = Readonly<{
  id: string;
  name: string;
  price: number;
}>;

@Injectable({ providedIn: 'root' })
export class ProductSearchApi {
  private readonly http = inject(HttpClient);

  search(term: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products', {
      params: { q: term },
    });
  }
}
```

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()` và backend có endpoint tương ứng. Generic TypeScript không tự xác thực schema response; với API bên ngoài hoặc dữ liệu không đáng tin cậy, cần kiểm tra dữ liệu trước khi đưa vào state.

### 8.2. State có kiểu rõ ràng

```ts
export type SearchState =
  | Readonly<{ kind: 'idle' }>
  | Readonly<{ kind: 'loading'; term: string }>
  | Readonly<{ kind: 'ready'; term: string; products: readonly Product[] }>
  | Readonly<{ kind: 'error'; term: string; message: string }>;
```

Dùng discriminated union giúp template biết mỗi nhánh có dữ liệu gì. Đừng dùng một boolean `isLoading` chung và một mảng kết quả được request cũ cập nhật không có khóa.

### 8.3. Component khai báo pipeline theo state

```ts
import { AsyncPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import {
  Observable,
  catchError,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

// Product, ProductSearchApi, SearchState đã được khai báo/import
// từ các file feature tương ứng.

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <label for="query">Tìm sản phẩm</label>
    <input
      id="query"
      #queryInput
      [value]="query()"
      (input)="query.set(queryInput.value)"
    />

    @if (state$ | async; as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p>Nhập ít nhất 2 ký tự để tìm kiếm.</p>
        }
        @case ('loading') {
          <p>Đang tìm: {{ state.term }}</p>
        }
        @case ('error') {
          @if (state.term === normalizedQuery()) {
            <p>{{ state.message }}</p>
          } @else {
            <p>Đang cập nhật truy vấn...</p>
          }
        }
        @case ('ready') {
          @if (state.term === normalizedQuery()) {
            <p>{{ state.products.length }} kết quả cho {{ state.term }}</p>
            @for (product of state.products; track product.id) {
              <p>{{ product.name }} — {{ product.price }}</p>
            } @empty {
              <p>Không có sản phẩm phù hợp.</p>
            }
          } @else {
            <p>Đang cập nhật truy vấn...</p>
          }
        }
      }
    }
  `,
})
export class ProductSearchComponent {
  private readonly api = inject(ProductSearchApi);

  readonly query = signal('');

  readonly normalizedQuery = computed(() =>
    this.query().trim().toLowerCase(),
  );

  private readonly normalizedQuery$ = toObservable(
    this.normalizedQuery,
  );

  readonly state$: Observable<SearchState> =
    this.normalizedQuery$.pipe(
      distinctUntilChanged(),
      switchMap(term => {
        if (term.length < 2) {
          return of<SearchState>({ kind: 'idle' });
        }

        // Debounce NẰM TRONG switchMap theo term.
        // Term mới thay thế toàn bộ timer và HTTP của term cũ.
        return timer(300).pipe(
          switchMap(() => this.api.search(term).pipe(
            map((products): SearchState => ({
              kind: 'ready',
              term,
              products,
            })),
            catchError(() => of<SearchState>({
              kind: 'error',
              term,
              message: 'Không thể tải sản phẩm.',
            })),
          )),
          startWith({ kind: 'loading', term } as SearchState),
        );
      }),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
}
```

Ứng dụng cần cấu hình HTTP provider; ví dụ chỉ minh họa component và API feature, không tạo request thật tới một backend chưa được triển khai.

### 8.4. Phân tích từng operator

| Thành phần | Trách nhiệm |
| --- | --- |
| `signal('')` | Giữ query mới nhất từ input. |
| `computed` | Chuẩn hóa query đồng bộ và giữ một nguồn sự thật duy nhất. |
| `toObservable` | Phát những query đã được Angular ổn định cho pipeline RxJS. |
| `distinctUntilChanged` | Không thực hiện lại một truy vấn chỉ vì emission cùng giá trị. |
| `switchMap(term => ...)` **ngoài** | Khi term mới xuất hiện, unsubscribe mọi timer/HTTP inner của term cũ. |
| `timer(300)` | Đợi 300 ms trước khi bắt đầu HTTP cho term đã được chọn. |
| `switchMap(() => api.search(term))` **trong** | Đưa kết quả nguồn timer vào HTTP; timer một lần nên không tạo các lần lặp. |
| `startWith(loading)` | Phát loading cho term hiện hành trước response. |
| `catchError` trong HTTP | Biến lỗi từng request thành state, để query sau vẫn hoạt động. |
| `shareReplay({refCount:true})` | Cho nhiều consumer của `state$` dùng cùng một pipeline HTTP và dừng upstream khi consumer cuối rời đi. |
| `AsyncPipe` | Tạo/hủy subscription của template theo vòng đời view. |

**Điểm đáng chú ý:** Đặt `debounceTime(300)` **trước** `switchMap` là một phương án phổ biến, nhưng trong khoảng chờ debounce, request cũ có thể vẫn hoạt động. Ví dụ này đặt timer **bên trong** outer `switchMap` để request cũ bị hủy **khi term mới được Observable phát ra**, rồi mới đợi 300 ms cho HTTP mới. Điều này vẫn chưa có nghĩa request bị hủy ngay tại **lệnh `query.set(...)`**, vì `toObservable` phát sau khi state ổn định.

### 8.5. Timeline hủy request

Giả sử effect của bridge đã phát từng query ở các bước khác nhau:

| Thời điểm | Hành động | Trạng thái HTTP |
| --- | --- | --- |
| `t=0ms` | Query thành `'an'`; pipeline nhận term. | Phát `loading(an)`, chưa gọi HTTP. |
| `t=300ms` | Timer hoàn tất; gọi HTTP A cho `'an'`. | HTTP A đang chờ. |
| `t=350ms` | Người dùng nhập `'ang'` và Angular ổn định để phát query mới. | Outer `switchMap` unsubscribe HTTP A; phát `loading(ang)`. |
| `t=650ms` | 300 ms cho `'ang'` đã qua. | Gọi HTTP B. |
| `t=750ms` | HTTP B trả danh sách. | Phát `ready(ang, products)`. |
| `t=900ms` | Input trở thành chuỗi một ký tự. | Phát `idle`, hủy phiên HTTP đang có nếu cần. |

Các mốc là ví dụ mô phỏng; Angular và event loop không hứa gọi callback đúng tuyệt đối theo mili giây. Đổi query trong một lượt update có thể được gộp ở `toObservable`; timeline giả định các lần cập nhật thực sự được ổn định thành emission riêng.

**Hạn chế UX quan trọng:** Trước khi Angular chạy effect của bridge, `normalizedQuery()` có thể đã là query mới trong khi `state$` còn giữ `ready` của query cũ. Template đã kiểm tra `state.term === normalizedQuery()` trước khi hiển thị kết quả, nhằm tránh gắn dữ liệu cũ với đầu vào mới trong khoảng chuyển tiếp. Trong ứng dụng có nhiều khóa như `tenantId`, `projectId`, hãy mang đủ khóa vào state và điều phối `switchMap` theo khóa đó.

## 9. Phân biệt cách debounce trước và sau `switchMap`

Cùng có mục tiêu “đợi 300 ms sau thao tác nhập” nhưng hai pipeline có chính sách hủy request khác nhau:

### 9.1. Debounce trước `switchMap`

```ts
const results$ = toObservable(query).pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(term => api.search(term)),
);
```

Ví dụ giả định `query`, `api` đã được khai báo trong injection context hợp lệ, và đã import `debounceTime`, `distinctUntilChanged`, `switchMap`. Nếu request `'an'` đang chạy mà người dùng vừa đổi input sang `'ang'`, query mới chỉ đi qua `debounceTime` sau 300 ms. Trong thời gian đó, inner HTTP cũ vẫn được subscribe. Có thể chấp nhận nếu UI muốn tiếp tục hiển thị dữ liệu cũ trong khi người dùng đang gõ.

### 9.2. Debounce trong `switchMap` theo khóa

```ts
const results$ = toObservable(query).pipe(
  distinctUntilChanged(),
  switchMap(term => timer(300).pipe(
    switchMap(() => api.search(term)),
  )),
);
```

Khi Observable phát term mới, outer `switchMap` hủy **cả timer hoặc HTTP của term trước**, rồi mới bắt đầu cửa sổ 300 ms của term mới.

Không có một cách luôn đúng: **hủy sớm hơn** giúp tránh kết quả cũ tiếp tục đến; **để request cũ sống trong debounce** có thể hữu ích cho stale-while-revalidate UI có chủ đích. Nhưng phải đặt tên, trạng thái và hợp đồng cancellation rõ ràng.

Dù cách nào, `toObservable` vẫn là cầu nối từ **state đã ổn định**. Nếu yêu cầu “ngay khi nhấn phím thì mọi request cũ phải bị hủy đồng bộ trong cùng event handler”, cần một tín hiệu hủy hành động riêng hoặc kiến trúc event/HTTP phù hợp, không chỉ trông cậy vào lịch của bridge.

## 10. `toObservable` không giữ mọi sự kiện người dùng

Phần quan trọng nhất khi kết hợp Signals với RxJS là **không nhầm state với event**.

```ts
readonly exportFormat = signal<'csv' | 'json'>('csv');
readonly format$ = toObservable(this.exportFormat);

exportCsvTwice(): void {
  this.exportFormat.set('csv');
  this.exportFormat.set('csv');
}
```

Điều này **không bảo đảm** tạo hai emission `'csv'` để hệ thống xuất báo cáo hai lần. Cả hai lần chỉ biểu diễn cùng một giá trị state hiện tại. Tương tự, thay `'csv' → 'json' → 'csv'` liên tiếp trước khi Angular ổn định có thể chỉ phát lại giá trị cuối.

Nếu mỗi click cần là một command:

```ts
import { Subject } from 'rxjs';

type ExportRequested = Readonly<{
  format: 'csv' | 'json';
  requestId: string;
}>;

private readonly exportSubject =
  new Subject<ExportRequested>();

readonly exportRequests$ = this.exportSubject.asObservable();

requestExport(format: 'csv' | 'json', requestId: string): void {
  this.exportSubject.next({ format, requestId });
}
```

Đây là các thành viên minh họa của một service, với `requestId` được cung cấp theo chính sách nghiệp vụ. Mỗi lần `next` được chuyển tới subscriber đang hoạt động. Nếu mọi lệnh phải được thực hiện đủ, chọn chính sách queue/concurrency và **storage bền vững** nếu không được mất sau crash; một `Subject` không tự giữ event khi không có subscriber.

| Dữ liệu | `toObservable` phù hợp? | Lý do |
| --- | --- | --- |
| Từ khóa tìm kiếm hiện hành | **Có** | Chỉ giá trị cuối cùng có ý nghĩa; request cũ có thể bị hủy. |
| Tab/đơn hàng đang chọn | **Có** | Cần snapshot để fetch dữ liệu tương ứng. |
| Cấu hình sắp xếp hiện tại | **Có** | Mọi state trung gian thường không cần truy vấn. |
| Mọi lần bấm “Thanh toán” | **Không dùng một mình** | Mỗi lệnh là một occurrence nghiệp vụ riêng. |
| Mọi tin nhắn WebSocket nhận được | **Không dùng một mình** | Có thể cần xử lý từng emission và thứ tự. |
| Lịch sử đầy đủ các lần chuyển trạng thái | **Không dùng một mình** | Bridge không cung cấp journal mọi lần `set`. |

## 11. Quan hệ với `toSignal`: hai chiều nhưng không đối xứng

`toObservable` và `toSignal` đều nằm trong `@angular/core/rxjs-interop`, nhưng có hai vai trò khác nhau:

| Thuộc tính | `toObservable(signal)` | `toSignal(observable, ...)` |
| --- | --- | --- |
| Hướng chuyển | Signal → Observable | Observable → Signal |
| Dữ liệu được giữ | Giá trị Signal được effect quan sát khi ổn định. | Giá trị emission gần nhất của Observable. |
| Thời điểm khởi tạo | Tạo bridge/effect trong injection context. | Subscribe vào Observable ngay khi tạo. |
| Consumer | RxJS pipeline, `AsyncPipe`, subscriber. | Template, `computed`, `effect` và code đọc Signal. |
| Nhận đủ mọi lần xảy ra? | **Không**: có thể gộp các lần `set`. | **Không** dưới dạng lịch sử: chỉ giữ giá trị cuối. |
| Vòng đời mặc định | Theo injector sở hữu bridge. | Subscription được dọn theo injection context. |
| Giá trị đầu | Có thể được phát đồng bộ nếu bridge đã có replay; nếu chưa, đợi effect. | Cần `initialValue`, hoặc dùng nguồn đồng bộ với `requireSync` khi phù hợp. |

**Đừng suy rằng hai phép chuyển đổi là nghịch đảo không mất mát.** Ví dụ:

```ts
// Trong component có injection context:
readonly count = signal(0);
readonly count$ = toObservable(this.count);
readonly countAgain = toSignal(this.count$, {
  initialValue: 0,
});
```

Cách nối này thường không cần thiết: đã có `count()` để đọc đồng bộ, và việc nối hai bridge tạo thêm cơ chế effect/subscription không mang lại thông tin mới. Nó cũng không biến thành nhật ký mọi lần đếm.

### 11.1. `requireSync` không nên áp vào `toObservable` một cách mù quáng

`toSignal(source$, { requireSync: true })` yêu cầu nguồn Observable phát một giá trị **ngay trong lúc subscribe**. `toObservable(signal)` **không bảo đảm** subscriber đầu tiên luôn nhận emission đồng bộ, vì effect có thể chưa chạy để ghi giá trị vào bridge.

Do đó, đoạn sau có thể không thỏa hợp đồng của `requireSync`:

```ts
// Không khuyến nghị giả định toObservable luôn phát đồng bộ:
const live = toSignal(toObservable(someSignal), {
  requireSync: true,
});
```

Tốt hơn là dùng Signal gốc hoặc cung cấp `initialValue` phù hợp. Chỉ dùng `requireSync` khi source Observable thực sự có hợp đồng phát đồng bộ tại subscribe (ví dụ `BehaviorSubject` đang hoạt động) và đã được kiểm chứng.

## 12. Subscription và cleanup theo đúng chủ sở hữu

### 12.1. Template với `AsyncPipe`

```ts
@Component({
  selector: 'app-current-filter',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <p>Filter Signal: {{ category() }}</p>
    <p>Filter Observable: {{ category$ | async }}</p>
  `,
})
export class CurrentFilterComponent {
  readonly category = signal('all');
  readonly category$ = toObservable(this.category);
}
```

`AsyncPipe` tạo subscription để đưa Observable vào template và unsubscribe khi view bị hủy. `toObservable` được tạo trong component nên bridge cũng gắn với injector component. Đây là hai cơ chế có phạm vi khác nhau nhưng cùng hội tụ ở vòng đời view.

### 12.2. Subscribe thủ công có cleanup

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { toObservable, takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-filter-logger',
  standalone: true,
  template: '',
})
export class FilterLoggerComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly category = signal('all');
  readonly category$ = toObservable(this.category);

  constructor() {
    this.category$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(category => {
      console.log('Danh mục đã ổn định:', category);
    });
  }
}
```

`takeUntilDestroyed` ngắt **subscription tiêu thụ** khi component bị destroy. Nếu pipeline còn có `switchMap` tạo inner HTTP, nên đặt operator dọn vòng đời **sau higher-order operator** để hủy cả cây:

```ts
this.category$.pipe(
  switchMap(id => this.api.loadCategory(id)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(result => this.consume(result));
```

Đoạn sau là khung minh họa trong class có `api`, `consume`; không ghép hai constructor/owner khác nhau làm một ví dụ. Nếu đặt `takeUntilDestroyed` trước `switchMap`, việc hoàn tất outer không tự buộc inner HTTP phải dừng ngay.

### 12.3. Khi component destroy, subscriber thấy gì?

Nguồn Signal **không tự phát `complete` hay `error` mỗi khi giá trị thay đổi**. Vòng đời bridge gắn với injector; khi context chứa bridge bị hủy, effect của bridge được dọn và Observable có thể hoàn tất theo cơ chế interop.

Cần phân biệt:

- Consumer gọi `unsubscribe()` trực tiếp: consumer đó **không nhận một callback `complete` tự động** chỉ vì nó hủy.
- Observable của bridge kết thúc theo lifecycle/context: những subscription còn lắng nghe tại thời điểm đó có thể nhận terminal notification theo cách bridge được quản lý.
- Với `AsyncPipe`, Angular có thể unsubscribe consumer do view bị hủy; không xây logic nghiệp vụ quan trọng chỉ dựa vào callback `complete` của một view đã biến mất.

Không dùng `complete` làm tín hiệu “HTTP đã lưu thành công”: nó có thể phản ánh việc một luồng đã hết vòng đời, không phải business outcome.

## 13. Chia sẻ Observable và cache sau khi chuyển đổi

`toObservable` chia sẻ một nguồn phát lại state Signal đã quan sát, **nhưng không tự chia sẻ những pipeline HTTP downstream được tạo độc lập cho mỗi subscriber**.

```ts
readonly id$ = toObservable(this.selectedId);

readonly details$ = this.id$.pipe(
  switchMap(id => this.http.get<Detail>('/api/details/' + id)),
);
```

Nếu hai `AsyncPipe` độc lập cùng dùng `details$`, hoặc một `AsyncPipe` và một `toSignal` cùng subscribe, có thể có hai subscription vào HTTP. Với nhu cầu share kết quả:

```ts
readonly sharedDetails$ = this.id$.pipe(
  switchMap(id => this.http.get<Detail>(
    '/api/details/' + encodeURIComponent(id),
  )),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`Detail` là kiểu dữ liệu do feature định nghĩa; ví dụ giả định `http` đã inject. `shareReplay` cho các consumer chia sẻ subscription upstream còn hoạt động và replay kết quả gần nhất.

**Lưu ý về cache:** Nếu một Observable HTTP hữu hạn complete, `shareReplay` có thể giữ kết quả cuối sau complete. Nhưng trong pipeline này, **outer `id$` là nguồn state sống lâu**, vì thế toàn `sharedDetails$` không nhất thiết complete khi một HTTP inner complete. Nếu consumer cuối rời đi và `refCount: true`, upstream đang sống có thể được ngắt/reset; người đăng ký sau có thể khởi động lại request theo ID hiện hành. Không đánh đồng hai tình huống này.

### 13.1. Khi nào cần giữ cache ở root service?

Nếu danh sách sản phẩm dùng chung toàn ứng dụng, một root keyed cache hoặc NgRx Store có thể phù hợp hơn cache phụ thuộc vòng đời một component. Tuy nhiên, một root service nắm `toObservable` của **Signal local component** là ràng buộc vòng đời sai: sau khi component bị hủy, bridge có thể ngừng phát và cache trở nên lỗi thời.

Hãy chọn:

- State chỉ thuộc view: bridge và HTTP state tại component/facade theo host.
- State chia sẻ giữa các view: Signal hoặc Store do service root/feature sở hữu, bridge cũng thuộc owner đó.
- State theo user/tenant: cache có khóa và invalidation khi đổi ngữ cảnh, không replay dữ liệu nhạy cảm từ phiên cũ.

## 14. SSR và hydration: không trông cậy vào một thời điểm subscribe cố định

Trong server-side rendering, Angular cũng có injection context và lifecycle, nhưng thời điểm effect chạy, việc dữ liệu đến và việc tái tạo component phía client không nên bị giả định giống hệt một tương tác browser.

Một component có thể được tạo trên server, sau đó một instance/context tương ứng được tạo lại trên client; đừng tự xây logic “HTTP chỉ chạy một lần trên toàn bộ server + client” chỉ vì dùng `toObservable` hay `shareReplay`.

Nếu cần tránh tải lặp giữa SSR và hydration, dùng cơ chế truyền dữ liệu server→client phù hợp của Angular và cấu hình HTTP transfer cache theo phiên bản ứng dụng, đồng thời bảo đảm dữ liệu phân vùng đúng tài khoản. `toObservable` **không phải** cơ chế transfer-state.

### 14.1. Tác vụ browser-only phải được tách riêng

Ví dụ thao tác với `window`, local storage hoặc event của DOM phải được thực hiện theo môi trường browser. Chỉ việc dùng `toObservable` không làm một callback `switchMap` hoặc `tap` an toàn để truy cập `window` phía server.

Nếu pipeline chạy HTTP trên server, cần xét quyền truy cập, endpoint, cookie/session và chính sách timeout riêng. Nếu một tác vụ chỉ dành cho browser, hãy bảo vệ tại owner phù hợp (`isPlatformBrowser` hoặc cơ chế render sau trên client) thay vì đặt một lệnh DOM thẳng trong constructor mà không kiểm tra.

## 15. Kiểm thử `toObservable` theo thời gian Angular

Vì `toObservable` được điều khiển bởi effect, bài test cần **cho Angular cơ hội chạy đồng bộ hóa** sau khi thay Signal. Không assert mặc định rằng `subscriber.next` chạy ngay trong cùng dòng `signal.set(...)`.

### 15.1. Component kiểm thử nhỏ

```ts
import { Component, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-interop-test-host',
  standalone: true,
  template: '',
})
class InteropTestHost {
  readonly query = signal('A');
  readonly query$ = toObservable(this.query);
}
```

### 15.2. Nhiều lần gán cùng lượt có thể chỉ thấy kết quả cuối

```ts
import { TestBed } from '@angular/core/testing';

describe('toObservable Signal stabilization', () => {
  it('phát giá trị sau khi Angular ổn định, không buộc phát B và C', () => {
    TestBed.configureTestingModule({
      imports: [InteropTestHost],
    });

    const fixture = TestBed.createComponent(InteropTestHost);
    const component = fixture.componentInstance;

    const emitted: string[] = [];
    const sub = component.query$.subscribe(value => emitted.push(value));

    fixture.detectChanges(); // Cho component effect chạy.
    expect(emitted.at(-1)).toBe('A');

    component.query.set('B');
    component.query.set('C');
    component.query.set('D');

    // Không giả định mỗi set() gọi subscriber đồng bộ.
    fixture.detectChanges();

    expect(component.query()).toBe('D');
    expect(emitted.at(-1)).toBe('D');
    expect(emitted).not.toContain('B');
    expect(emitted).not.toContain('C');

    sub.unsubscribe();
    fixture.destroy();
  });
});
```

Đây là ví dụ dành cho cấu hình Angular nơi `fixture.detectChanges()` chạy component effect. Nếu phiên bản/runtime kiểm thử có quy tắc flush effect khác, dùng cơ chế đồng bộ hóa được TestBed hỗ trợ trước khi assert (`TestBed.tick()` ở các phiên bản cung cấp API này). Nội dung cần giữ ổn định là **ngữ nghĩa state sau khi effect chạy**, không phải giả định callback đồng bộ tại `set`.

### 15.3. Late subscriber và giá trị mới nhất

```ts
it('subscriber đến sau đọc được giá trị bridge đã quan sát', () => {
  TestBed.configureTestingModule({
    imports: [InteropTestHost],
  });

  const fixture = TestBed.createComponent(InteropTestHost);
  const host = fixture.componentInstance;

  fixture.detectChanges(); // Bridge đã có cơ hội ghi A.

  host.query.set('B');
  fixture.detectChanges();

  const late: string[] = [];
  const sub = host.query$.subscribe(value => late.push(value));

  expect(late.at(-1)).toBe('B');

  sub.unsubscribe();
  fixture.destroy();
});
```

Không nên kết luận từ test này rằng **mọi lần subscribe lần đầu** đều nhận giá trị đồng bộ. Nó kiểm tra đúng trường hợp **bridge đã có một snapshot được effect ghi trước khi subscriber đến**.

### 15.4. Kiểm thử HTTP: hủy request A khi term B được phát

Có thể dùng `HttpTestingController` để kiểm tra pipeline của `ProductSearchComponent` từ mục 8:

```ts
import {
  ComponentFixture,
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ProductSearchComponent', () => {
  let fixture: ComponentFixture<ProductSearchComponent>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ProductSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    fixture = TestBed.createComponent(ProductSearchComponent);
    http = TestBed.inject(HttpTestingController);
    fixture.detectChanges(); // AsyncPipe subscribe vào state$.
  });

  afterEach(() => {
    fixture.destroy();
    http.verify();
  });

  it('hủy A khi bridge phát B và chỉ giữ dữ liệu B', fakeAsync(() => {
    const component = fixture.componentInstance;

    component.query.set('angular');
    fixture.detectChanges();
    tick(300);

    const requestA = http.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('q') === 'angular',
    );

    component.query.set('rxjs');
    fixture.detectChanges();

    expect(requestA.cancelled).toBeTrue();

    tick(300);

    const requestB = http.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('q') === 'rxjs',
    );

    requestB.flush([
      { id: 'b1', name: 'Sản phẩm B', price: 50 },
    ]);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Sản phẩm B');

    http.expectNone(req =>
      req.url === '/api/products' &&
      req.params.get('q') === 'angular',
    );
  }));
});
```

Test minh họa cấu hình Angular sử dụng `fakeAsync`, `tick` và `fixture.detectChanges()` để xử lý timer + component effects. Khi chuyển sang phiên bản Angular có API flush/synchronization khác hoặc sử dụng zoneless, cần dùng cơ chế test tương ứng để cho bridge phát query trước khi assert HTTP. `requestA.cancelled` chỉ xác nhận **hủy phía client**; backend có thể vẫn xử lý request đã nhận.

### 15.5. Kiểm tra consumer cuối hủy request đang chờ

Nếu template là consumer duy nhất:

1. Tạo component và cho bridge phát query hợp lệ.
2. Điều khiển thời gian 300 ms để HTTP bắt đầu.
3. Giữ request ở trạng thái pending.
4. Hủy fixture **trước khi flush response**.
5. Kiểm tra `TestRequest.cancelled === true` và không có state mới được ghi vào view.

Khi component bị hủy, `AsyncPipe` unsubscribe và `shareReplay({ refCount: true })` ngắt pipeline upstream. Dùng một fake response hoặc `HttpTestingController` để chứng minh **cleanup**, không chỉ kiểm tra phần tử DOM biến mất.

### 15.6. Ma trận test cần có

| Kịch bản | Điều cần kiểm chứng |
| --- | --- |
| Giá trị Signal trước khi bridge được tạo | Bridge eventually phát snapshot hiện hành khi Angular chạy effect. |
| Subscriber đến khi buffer đã có dữ liệu | Có thể nhận giá trị replay gần nhất ngay lúc subscribe. |
| Nhiều `set` liên tiếp trước khi effect chạy | Không dựa vào emission của các state trung gian; giá trị cuối đúng. |
| `set` cùng giá trị nguyên thủy | Không coi đây là một event mới cần xử lý riêng. |
| `computed` chuẩn hóa đầu vào | Dữ liệu HTTP sử dụng term đã chuẩn hóa. |
| Đổi term khi HTTP đang chờ | Outer `switchMap` hủy inner request cũ khi term mới được phát. |
| Đổi term trong lúc chờ debounce | Timer cũ bị unsubscribe; không tạo request của term cũ. |
| Request HTTP lỗi | State `error` được phát; term sau vẫn kích hoạt request mới. |
| Term ít hơn 2 ký tự | Trả `idle`, không gọi HTTP. |
| Component bị destroy khi request đang chờ | `AsyncPipe`/refCount ngắt HTTP phía client. |
| Hai consumer subscribe vào cùng `state$` | Nếu chia sẻ đúng, không tạo hai HTTP request cho cùng phiên. |
| `toObservable` được tạo trong phương thức ngoài injection context | Truyền `Injector` hoặc tạo bridge ở field initializer. |
| Yêu cầu mọi click/tin nhắn phải được xử lý | Sử dụng event stream; không chuyển Signal state rồi đếm emission. |

## 16. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cho rằng `toObservable` phát mỗi lần `signal.set()` | Bỏ sót các lần cập nhật trung gian đồng bộ. | Dùng bridge cho state mới nhất; event stream cho từng occurrence. |
| Gọi `toObservable` bên trong event handler mà không có injector | Lỗi thiếu injection context. | Tạo trong constructor/field initializer hoặc truyền `Injector`. |
| Tạo bridge mới mỗi lần subscribe/click | Nhiều effect, khó quản lý owner và tài nguyên. | Tạo một bridge, công khai lại cùng Observable. |
| Mong Observable phát đồng bộ ngay khi `subscribe()` lần đầu | Effect có thể chưa ghi giá trị đầu vào bộ đệm. | Kiểm thử sau synchronization, không dùng `requireSync` thiếu căn cứ. |
| Dùng `toObservable` rồi dùng `toSignal` ngay để đọc lại cùng Signal | Vòng chuyển đổi dư thừa và tạo thêm subscription. | Đọc Signal gốc nếu không cần pipeline RxJS. |
| Đặt `debounceTime` trước `switchMap` nhưng yêu cầu hủy HTTP cũ ngay khi term mới phát | HTTP cũ vẫn sống trong cửa sổ debounce. | Đưa debounce vào outer `switchMap` khi cần cancel sớm. |
| Tưởng `switchMap` hủy HTTP ngay tại `signal.set()` | Bridge phát sau khi Signal ổn định, có độ trễ lịch. | Nêu rõ mốc hủy hoặc dùng event hủy riêng nếu bắt buộc. |
| Không gắn term/ID trong remote state | Có thể hiển thị dữ liệu cũ với input mới trong khoảng chuyển tiếp. | Union state có khóa; kiểm tra khóa trong UI. |
| Đặt `catchError` ngoài chuỗi input dài hạn | Một lỗi HTTP có thể kết thúc khả năng tìm kiếm tiếp. | Bắt lỗi trong inner request và phát state. |
| Tưởng `toObservable` tự cache HTTP | Hai consumer downstream vẫn có thể tạo hai request. | `shareReplay`/root cache có chính sách rõ ràng. |
| Tạo bridge của component rồi giữ trong root service để dùng mãi | Bridge có thể hết vòng đời khi component bị destroy. | Đặt bridge cùng owner lâu dài hoặc chuyển state ownership. |
| Dùng `Subject` làm state hiện hành mà không seed | Subscriber muộn không biết state hiện tại. | Signal/BehaviorSubject/Store selector nếu cần snapshot. |
| Dùng `windowTime` của cache để suy ra refetch tự động | Replay buffer hết hạn không tự tạo request mới. | Thiết kế invalidation/TTL refresh thực sự. |
| Coi unsubscribe HTTP là server đã rollback | Sai hợp đồng nghiệp vụ. | Dùng API idempotency/transaction status, backend xác nhận. |

## 17. Bài thực hành: bộ lọc tìm sản phẩm và yêu cầu xuất CSV

Một trang Angular có **bộ lọc từ khóa sản phẩm** và nút **Xuất CSV**. Bộ lọc là state hiện hành, còn bấm xuất là một command riêng. Backend tìm sản phẩm bằng endpoint `GET /api/products?q={term}`. Trang đang mở và có thể bị hủy khi request còn chờ.

### 17.1. Dữ kiện tình huống

| Mốc tương đối | Hành động | Kỳ vọng |
| --- | --- | --- |
| `t=0ms` | Input có `' a '`. | Query chuẩn hóa `'a'`, chưa gọi HTTP do thiếu 2 ký tự. |
| `t=100ms` | Input thành `' an '`. | Query chuẩn hóa `'an'`, bắt đầu đợi debounce 300 ms. |
| `t=400ms` | Debounce của `'an'` hoàn tất. | Gọi HTTP A với `q=an`. |
| `t=450ms` | Input thành `'ang'` khi HTTP A chưa xong. | Khi bridge phát `'ang'`, hủy A và đợi debounce mới. |
| `t=750ms` | Debounce của `'ang'` hoàn tất. | Gọi HTTP B với `q=ang`. |
| `t=800ms` | Người dùng bấm “Xuất CSV” hai lần. | Có **2 command** xuất CSV, dù format cùng `csv`. |
| `t=900ms` | HTTP B trả dữ liệu. | Hiển thị `ready(ang)`, không gắn dữ liệu A với B. |
| `t=1000ms` | Người dùng rời màn hình. | Subscription view và request còn chờ được dọn. |

Các mốc giả định Angular đã có cơ hội chạy effect của bridge ở mỗi lần cập nhật được mô tả; không coi đây là SLA về thời điểm notification.

### 17.2. Nhiệm vụ

1. Viết `signal` giữ input thô và `computed` trả query chuẩn hóa bằng `trim()` (hoặc chuẩn hóa khác nếu hợp đồng API yêu cầu).
2. Dùng `toObservable(normalizedQuery)` để cấp query cho RxJS. Giải thích vì sao không kỳ vọng các lần `set` trung gian cùng JavaScript turn đều thành emission.
3. Tạo pipeline tải HTTP có `switchMap`, debounce 300 ms, `catchError`, `startWith` và union state gắn `term`. Chọn vị trí debounce để hủy A khi query `'ang'` được bridge phát.
4. Dùng `AsyncPipe` để hiển thị `idle/loading/ready/error`; không hiển thị `ready(an)` nếu input hiện hành đã là `'ang'`.
5. Giải thích tại `t=800ms` vì sao `signal<'csv'>` không bảo đảm tạo hai lần xuất. Tạo command stream riêng và nêu chính sách xử lý song song hay xếp hàng.
6. Xác định ai sở hữu bridge (component hay service) và thời điểm cleanup khi view bị hủy.
7. Viết ít nhất bốn test: seed giá trị đầu, coalescing, request bị hủy khi đổi term và request B trả state đúng khóa.
8. Thêm test “hai consumer cùng `state$`” để chứng minh có đúng một HTTP nếu dùng `shareReplay` theo hợp đồng.

### 17.3. Gợi ý tự đối chiếu

- Query `' a '` chuẩn hóa thành `'a'` và không gọi HTTP vì ngắn hơn hai ký tự.
- `' an '` chuẩn hóa thành `'an'`; sau 300 ms tạo request A.
- `'ang'` làm outer `switchMap` unsubscribe inner A và timer cũ ngay **khi nó được Observable phát**; request B chỉ bắt đầu sau 300 ms tiếp theo.
- HTTP B trả ở `t=900ms` tạo `ready({term:'ang'})`. Mọi state trả về phải gắn đúng term.
- Hai lần bấm Export CSV là **hai event occurrence**, cần `Subject`/event handler/action; Signal format hiện hành không thay thế hai command.
- Nếu component là owner, `toObservable` được dọn theo injector component; `AsyncPipe` unsubscribe pipeline HTTP khi view bị hủy.
- Một cache chia sẻ phải có owner, key và chính sách invalidation. `shareReplay` không tự tạo lịch refetch hay bảo đảm hoàn tất server transaction.

## 18. Checklist trước khi dùng `toObservable`

- [ ] Signal nguồn biểu diễn **state hiện tại**, không phải event cần lưu mọi lần phát.
- [ ] `toObservable` được gọi trong injection context hoặc có `Injector` truyền tường minh.
- [ ] Không tạo bridge lặp lại vô ý trong event handler, getter hay `computed`.
- [ ] Đã hiểu snapshot Signal được đọc đồng bộ, còn Observable phát sau khi effect đồng bộ hóa.
- [ ] Không assert mỗi `set` trung gian phải tương ứng một `next`.
- [ ] Nếu cần lọc state tương đương, đã chọn đúng equality, `computed` hoặc `distinctUntilChanged`.
- [ ] Pipeline RxJS xử lý loading/ready/error và lỗi từng request đúng scope.
- [ ] `switchMap` hủy inner cũ khi emission mới đến; chính sách debounce có chủ đích.
- [ ] Khi có khoảng chuyển tiếp, state mang ID/query và UI kiểm tra khóa hợp lệ.
- [ ] `AsyncPipe`/`toSignal`/`takeUntilDestroyed` sở hữu subscription rõ ràng; bridge có owner đúng.
- [ ] Nếu có nhiều consumer HTTP, đã xem xét `shareReplay` hoặc cache keyed.
- [ ] SSR/hydration và dữ liệu user/tenant được xử lý theo kiến trúc ứng dụng.
- [ ] Test kiểm soát synchronization, hủy HTTP, event occurrence và cleanup; không dựa vào giả định scheduler ngầm.
- [ ] Khi cần xử lý mọi click/lệnh, dùng event stream/journal chứ không dùng Signal `lastCommand`.

**Ghi nhớ:** `toObservable` là cầu nối **Signal state → RxJS Observable** để dùng operator điều phối thời gian và HTTP. Nó dựa trên effect theo dõi Signal, giữ giá trị quan sát gần nhất, và phát khi Signal đã ổn định; không bảo đảm biến mọi lần `set` thành một event. Hãy tạo bridge trong đúng injection context, dùng `switchMap` để quản lý request lỗi thời, gắn khóa cho state, và để `AsyncPipe` hoặc owner phù hợp dọn subscription. Những quyết định đó giúp Signals, RxJS và NgRx phối hợp nhất quán trong ứng dụng Angular.
