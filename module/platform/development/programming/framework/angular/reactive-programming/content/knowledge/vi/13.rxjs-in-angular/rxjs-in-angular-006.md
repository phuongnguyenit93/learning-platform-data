# Xử lý input thay đổi mà không giữ giá trị cũ trong closure

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular kết hợp **Signals, RxJS và NgRx** để xử lý trạng thái đồng bộ và dữ liệu bất đồng bộ. Một component không nhất thiết bị hủy rồi tạo lại khi người dùng chọn đối tượng khác: router, component cha hoặc form có thể **đổi input của cùng một instance**. Nếu callback đã giữ một giá trị đầu vào cũ trong closure, HTTP, timer hay thao tác lưu có thể tiếp tục dùng ID không còn phù hợp.

Bài học thuộc chương **RxJS trong Angular** và tập trung vào vấn đề:

> **Đừng biến input có khả năng thay đổi thành một biến chụp một lần rồi dùng mãi trong callback. Hãy biểu diễn input thành một nguồn phản ứng; tại mỗi sự kiện, lựa chọn toán tử xác định giá trị hiện tại nào được dùng và công việc cũ được xử lý ra sao.**

Sau khi học, bạn có thể:

1. Phân biệt **closure**, **bản chụp giá trị** (*snapshot*) và **tham chiếu có thể được đọc lại**; biết khi nào xảy ra lỗi dữ liệu cũ (*stale value*).
2. Nhận diện anti-pattern chụp `@Input`, `ActivatedRoute.snapshot` hoặc `FormControl.value` một lần trước khi tạo pipeline bất đồng bộ.
3. Dùng Angular **signal input** với `toObservable`, hoặc `@Input` setter / `ngOnChanges`, để tạo luồng phát khi input đổi.
4. Kết hợp `switchMap`, `combineLatest` và `withLatestFrom` theo đúng điều kiện kích hoạt, tránh nhầm “giá trị mới nhất” với “tự chạy lại khi giá trị đổi”.
5. Dùng `toSignal`, `AsyncPipe` hoặc `takeUntilDestroyed` để tiêu thụ luồng mà không tạo subscription thừa.
6. Kiểm thử input đổi trong lúc HTTP cũ chưa hoàn tất, lỗi mạng, refresh cùng ID và vòng đời component.

## 1. Vấn đề: component sống lâu hơn giá trị đầu vào ban đầu

Xét một trang xem chi tiết sản phẩm:

```text
Component được tạo
    │
    ├── productId = "p1" ──> gửi GET /api/products/p1
    │
    ├── component cha đổi productId = "p2"
    │                       └── phải gửi GET /api/products/p2
    │
    └── response p1 đến muộn: không được ghi đè dữ liệu p2
```

Trong Angular, input có thể thay đổi mà **component instance vẫn được giữ**. Ví dụ component cha:

```html
<app-product-details [productId]="selectedProductId()" />
```

`selectedProductId` là Signal của cha. Khi cha đổi từ `p1` sang `p2`, Angular cập nhật input tương ứng trên component con. Điều này không hàm ý `constructor` hoặc `ngOnInit` của con sẽ chạy lại.

Nhu cầu đúng là: **sự thay đổi input phải trở thành một emission mới**, rồi chính sách HTTP quyết định dùng request nào. Một biến `const` tạo ở thời điểm khởi tạo không thể đại diện cho giá trị input động suốt đời component.

### 1.1. Bug kinh điển: chụp một lần trong `ngOnInit`

```ts
import { Component, Input, OnInit, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Subject, switchMap } from 'rxjs';

interface Product {
  id: string;
  name: string;
}

@Component({
  selector: 'app-product-details',
  template: '<p>Ví dụ lỗi snapshot</p>'
})
export class BadProductDetailsComponent implements OnInit {
  @Input({ required: true }) productId = '';

  private readonly http = inject(HttpClient);
  private readonly reload$ = new Subject<void>();

  ngOnInit(): void {
    const initialId = this.productId; // Chụp đúng một lần.

    this.reload$.pipe(
      switchMap(() =>
        this.http.get<Product>('/api/products/' + initialId)
      )
    ).subscribe(product => console.log(product));
  }

  reload(): void {
    this.reload$.next();
  }
}
```

Nếu component đã khởi tạo với `productId = 'p1'`, sau đó input đổi thành `'p2'`:

- `initialId` **vẫn là `'p1'`**.
- `reload()` gửi request tới `/api/products/p1`.
- `switchMap` chỉ thay request khi **`reload$` phát**, nó không tự theo dõi `productId`.

Ví dụ cố tình sai và chưa quản lý vòng đời subscription; phần tiếp theo sẽ sửa cả **input động**, **trigger** và **teardown**.

### 1.2. Closure không tự động “đóng băng mọi biến”

Một closure trong JavaScript lưu quyền truy cập vào **binding ở phạm vi ngoài**. Điều gây stale không phải “cứ có closure là sai”, mà là **đã tạo một snapshot rồi chỉ đọc snapshot đó**.

```ts
let currentId = 'p1';

// Callback đọc biến currentId vào lúc được gọi.
const readCurrent = () => currentId;

// Callback đọc một giá trị đã chụp ở thời điểm tạo.
const capturedId = currentId;
const readCaptured = () => capturedId;

currentId = 'p2';

console.log(readCurrent());  // 'p2'
console.log(readCaptured()); // 'p1'
```

Cách dùng `this.productId` trực tiếp trong callback có thể đọc giá trị mới **khi callback chạy**. Nhưng nó vẫn có hai hạn chế:

1. Input đổi **không tự kích hoạt** callback hoặc HTTP nếu nguồn sự kiện không phát.
2. Một công việc bất đồng bộ đã được tạo từ giá trị cũ **không tự hủy** khi input đổi.

Vì vậy **đọc lại thuộc tính** có thể tránh stale snapshot trong một thời điểm, nhưng **không thay thế thiết kế luồng phản ứng theo thay đổi input**.

### 1.3. Snapshot hợp lệ khi nào?

Snapshot không phải lúc nào cũng sai. Một lần bấm **Xuất báo cáo** có thể cần “xuất đúng bộ lọc tại thời điểm bấm”, ngay cả khi người dùng đổi bộ lọc sau đó. Khi ấy snapshot là một phần của hợp đồng nghiệp vụ.

Ngược lại, màn hình **Chi tiết đang được chọn** thường phải hiển thị kết quả của ID đang được chọn; không thể tiếp tục dựa vào ID của lần mở đầu. Xác định yêu cầu trước khi chọn luồng:

| Câu hỏi nghiệp vụ | Cách dùng input |
| --- | --- |
| “Cứ đổi ID là tải lại” | Input là **nguồn emission**; dùng `switchMap` |
| “Chỉ khi bấm mới lấy ID hiện tại” | Click là nguồn chính; kết hợp giá trị gần nhất bằng `withLatestFrom` |
| “Đổi ID hoặc bấm refresh đều tải” | Kết hợp luồng ID và sự kiện refresh; dùng `combineLatest` với giá trị đầu cho refresh |
| “Tính nhãn từ ID hiện tại” | `computed` hoặc selector, không cần HTTP |
| “Lưu đúng payload đã xác nhận khi bấm” | Snapshot payload ở lúc bấm; chọn chính sách ghi phù hợp như `concatMap` hoặc `exhaustMap` |

## 2. Phân biệt input nguồn và công việc bất đồng bộ

Một pipeline đúng cần làm rõ **ba lớp**:

```mermaid
flowchart LR
    A["Nguồn input thay đổi"] --> B["Observable của input hiện tại"]
    B --> C["switchMap: tạo HTTP cho input"]
    C --> D["Observable kết quả/loading/error"]
    D --> E["toSignal hoặc AsyncPipe"]
    E --> F["Template Angular"]
    B -. "ID mới" .-> C
    C -. "unsubscribe HTTP cũ" .-> G["Request lỗi thời"]
```

- **Nguồn**: input từ cha, `FormControl.valueChanges`, route params hoặc Signal.
- **Điều phối**: `map` để chuẩn hóa, `distinctUntilChanged` để loại trùng, `switchMap` để hủy inner cũ và bắt đầu inner mới.
- **Kết quả UI**: một trạng thái tường minh `loading / loaded / error`, không chép dữ liệu qua các Subject trung gian.

Nếu input là Signal đồng bộ, Angular `computed` rất tốt cho phép tính đồng bộ. Nhưng HTTP có vòng đời bất đồng bộ nên cần mô hình hóa luồng yêu cầu riêng; trong bài này, ta dùng RxJS và interop Signals.

## 3. Cách ưu tiên trên Angular hiện đại: signal input + `toObservable`

Trong Angular hiện đại (ví dụ Angular 19+), input có thể được khai báo bằng API `input()` hoặc `input.required()`. Input là **Signal chỉ đọc** tại phía component con; component cha vẫn điều khiển giá trị thông qua binding.

```ts
import { Component, computed, input } from '@angular/core';

@Component({
  selector: 'app-product-label',
  standalone: true,
  template: `<p>ID hiện tại: {{ productId() }}</p>
    <p>Khóa chuẩn hóa: {{ normalizedId() }}</p>`
})
export class ProductLabelComponent {
  readonly productId = input.required<string>();

  // Công thức đồng bộ: tự cập nhật khi input đổi.
  readonly normalizedId = computed(() => this.productId().trim());
}
```

Trong trường hợp chỉ hiển thị ID và nhãn dẫn xuất, `computed` là đủ. **Không cần `Subject`, `effect` hay HTTP**.

Khi cần gửi HTTP theo input, có thể chuyển Signal thành Observable:

```ts
import { toObservable } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

// Các khai báo này nằm trong field initializer của component
// (injection context hợp lệ).
readonly productId = input.required<string>();

private readonly id$ = toObservable(this.productId).pipe(
  map(id => id.trim()),
  distinctUntilChanged()
);
```

`toObservable` dùng cơ chế interop với Signal. Observable của nó có thể phát giá trị hiện tại khi đã sẵn sàng và phát lại sau khi Signal ổn định. **Không nhất thiết có một emission cho từng lần `set` đồng bộ liên tiếp** ở phía cha: nếu giá trị Signal đổi nhiều lần trong cùng giai đoạn ổn định, người tiêu thụ có thể chỉ quan sát giá trị cuối. Đối với màn hình chi tiết cần ID cuối cùng, đó thường là hành vi phù hợp.

**Lưu ý quan trọng với required input:** đừng đọc `this.productId()` trong constructor/field initializer chỉ để chụp thành `const initialId`. Required input có thể chưa được Angular gán ở thời điểm đó và việc đọc sẽ báo lỗi. Dùng `computed` hoặc `toObservable` để theo dõi trong ngữ cảnh thích hợp.

### 3.1. Ví dụ Angular đầy đủ: input đổi tự tải, refresh cùng ID cũng tải

Giả định API `GET /api/products/<id>` trả sản phẩm. Component được dùng với `[productId]` từ component cha. Yêu cầu:

- ID mới tự tạo yêu cầu mới.
- Hủy đăng ký request cũ khi ID mới có hiệu lực.
- Nút **Tải lại** gửi request mới **dù ID không đổi**.
- HTTP lỗi hiển thị `error`, không làm chết luồng input.
- Template đọc trạng thái qua `toSignal`, không cần subscribe thủ công.
- Không có biến snapshot ID được sử dụng suốt đời component.

Đoạn mã dùng Angular 19+, standalone component, `HttpClient`, RxJS và `@angular/core/rxjs-interop`. Ứng dụng cần cấu hình `provideHttpClient()`. API và model sản phẩm là dữ liệu minh họa.

```ts
import { Component, inject, input } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  combineLatest,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
  price: number;
}

type DetailState =
  | { kind: 'loading'; product: null; message: null }
  | { kind: 'loaded'; product: Product; message: null }
  | { kind: 'empty-id'; product: null; message: null }
  | { kind: 'error'; product: null; message: string };

const INITIAL_STATE: DetailState = {
  kind: 'loading',
  product: null,
  message: null
};

@Component({
  selector: 'app-product-details',
  standalone: true,
  template: `
    <h2>Chi tiết sản phẩm</h2>
    <button type="button" (click)="reload()">Tải lại</button>

    @if (state().kind === 'loading') {
      <p>Đang tải sản phẩm...</p>
    }

    @if (state().kind === 'empty-id') {
      <p>Chưa chọn sản phẩm.</p>
    }

    @if (state().kind === 'error') {
      <p role="alert">{{ state().message }}</p>
    }

    @if (state().kind === 'loaded') {
      @if (state().product; as product) {
        <p>{{ product.name }} — {{ product.price }}</p>
      }
    }
  `
})
export class ProductDetailsComponent {
  private readonly http = inject(HttpClient);

  // Input gốc do component cha cung cấp.
  readonly productId = input.required<string>();

  // Subject này chỉ là SỰ KIỆN yêu cầu làm mới, không lưu bản sao ID.
  private readonly refreshRequested = new Subject<void>();

  private readonly id$ = toObservable(this.productId).pipe(
    map(id => id.trim()),
    distinctUntilChanged()
  );

  // ID đổi HOẶC nhấn refresh đều là một trigger tải.
  // startWith cho phép tải lần đầu dù chưa ai nhấn refresh.
  private readonly requestTrigger$ = combineLatest([
    this.id$,
    this.refreshRequested.pipe(startWith(undefined))
  ]);

  private readonly state$ = this.requestTrigger$.pipe(
    switchMap(([id]) => {
      if (!id) {
        return of<DetailState>({
          kind: 'empty-id',
          product: null,
          message: null
        });
      }

      return this.http.get<Product>(
        '/api/products/' + encodeURIComponent(id)
      ).pipe(
        map((product): DetailState => ({
          kind: 'loaded',
          product,
          message: null
        })),
        startWith({
          kind: 'loading',
          product: null,
          message: null
        } as DetailState),
        catchError(() => of<DetailState>({
          kind: 'error',
          product: null,
          message: 'Không tải được sản phẩm.'
        }))
      );
    })
  );

  // toSignal quản lý subscription theo vòng đời component.
  readonly state = toSignal(this.state$, {
    initialValue: INITIAL_STATE
  });

  reload(): void {
    this.refreshRequested.next();
  }
}
```

Component cha có thể dùng:

```ts
import { Component, signal } from '@angular/core';

@Component({
  selector: 'app-products-page',
  standalone: true,
  imports: [ProductDetailsComponent],
  template: `
    <button (click)="selectedId.set('p1')">Xem P1</button>
    <button (click)="selectedId.set('p2')">Xem P2</button>

    <app-product-details [productId]="selectedId()" />
  `
})
export class ProductsPageComponent {
  readonly selectedId = signal('p1');
}
```

### 3.2. Vì sao cách này không giữ giá trị cũ?

1. `productId` là nguồn thực tế của input, không được chụp thành một biến `initialId`.
2. `toObservable(this.productId)` biến thay đổi input thành các emission của `id$`.
3. `distinctUntilChanged()` tránh gửi lại chỉ vì cùng một ID được gán lặp, nếu không có sự kiện refresh.
4. `combineLatest` dùng giá trị ID mới nhất và sự kiện refresh; khi **ID thay đổi** hoặc **refresh phát**, pipeline phát một trigger.
5. `switchMap` thay thế inner HTTP cũ và theo dõi request cho ID mới nhất được phát.
6. `catchError` **bên trong inner** đổi lỗi thành trạng thái; lần đổi ID tiếp theo vẫn được xử lý.
7. `toSignal` cho template một giá trị hiện tại, đồng thời dọn subscription khi component bị hủy.

**Chú ý:** `combineLatest` đợi **mỗi nguồn phát ít nhất một giá trị**. `refreshRequested.pipe(startWith(undefined))` tạo giá trị đầu để việc tải lần đầu không phải chờ click. `Subject<void>` dùng làm event trigger là chính đáng; không tạo `BehaviorSubject<string>` chỉ để sao chép lại input Signal.

### 3.3. Diễn biến khi ID đổi nhanh

```text
t0: component nhận productId = p1
    -> request p1 được subscribe

t1: component cha cập nhật productId = p2
    -> Signal ổn định và id$ phát p2
    -> switchMap unsubscribe request p1
    -> request p2 được subscribe, state = loading

t2: request p2 hoàn tất
    -> state = loaded(product p2)

request p1 có thể đã được server xử lý,
nhưng kết quả của subscription đã hủy không được chuyển tiếp tới state$.
```

`switchMap` **không thu hồi giá trị đã phát trước khi ID mới xuất hiện**. Nếu p1 đã được hiển thị trước khi input đổi, giao diện có thể từng hiển thị p1; khi trigger mới phát, `startWith(loading)` chuyển state sang loading. Ngoài ra, `toObservable` có thể phát sau quá trình ổn định của Signal, nên việc ngắt subscription diễn ra khi **emission ID mới thực sự đến `switchMap`**, không thể coi là đồng bộ ngay với mỗi lệnh cập nhật của cha.

Với HTTP ghi dữ liệu, việc hủy ở client không bảo đảm server rollback; không áp dụng `switchMap` cho thao tác ghi bắt buộc hoàn tất chỉ vì ví dụ GET này hoạt động tốt.

### 3.4. Vì sao `reload()` không cần nhận ID làm tham số?

`reload()` chỉ thể hiện ý định: “tải lại **đối tượng hiện tại**”. Khi sự kiện refresh phát, `combineLatest` kết hợp nó với ID mới nhất của `id$`.

Điều đó khác với cách sai:

```ts
// Không nên nếu biến này chỉ được gán một lần khi khởi tạo.
private readonly idAtStartup = this.productId();

reload() {
  this.http.get('/api/products/' + this.idAtStartup).subscribe();
}
```

Đặc biệt, đọc required signal input trong field initializer còn có thể lỗi vì Angular chưa gán input. Luồng phản ứng giải quyết đồng thời vấn đề **thời điểm sẵn sàng** và **giá trị có thể đổi**.

## 4. Reactive Forms: luôn lấy dữ liệu từ `valueChanges`

Một ô tìm kiếm là nguồn thay đổi phổ biến. Anti-pattern:

```ts
const initialTerm = this.searchControl.value; // Snapshot.

this.reloadClick$.pipe(
  switchMap(() => this.http.get<Product[]>('/api/products', {
    params: { q: initialTerm }
  }))
).subscribe(...);
```

Khi người dùng gõ nội dung mới, `initialTerm` không đổi. Nếu đổi thành `this.searchControl.value` bên trong callback, nó có thể đọc giá trị hiện tại **tại lúc click**, nhưng bản thân việc gõ **không tự tạo HTTP request**.

Khi yêu cầu là “từ khóa đổi thì tìm lại”, dùng `valueChanges`:

```ts
import { FormControl } from '@angular/forms';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

const searchControl = new FormControl('', { nonNullable: true });

// Giả định http là HttpClient được inject trong component/service.
const searchResults$ = searchControl.valueChanges.pipe(
  startWith(searchControl.value),
  map(term => term.trim()),
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(term =>
    term
      ? http.get<Product[]>('/api/products', {
          params: { q: term }
        }).pipe(
          catchError(() => of<Product[]>([]))
        )
      : of<Product[]>([])
  )
);
```

- `startWith` cấp giá trị hiện có cho subscriber mới; `valueChanges` tự nó không phát lại giá trị hiện tại.
- `debounceTime` giảm số lượt gọi khi gõ; `distinctUntilChanged` loại từ khóa trùng sau chuẩn hóa.
- `switchMap` hủy subscription của request cũ khi **term mới đã đi qua debounce**.
- `of([])` cho từ khóa rỗng là **giá trị hợp lệ của chính sách UI**, không phải lỗi Observable.
- `catchError(() => of([]))` trong ví dụ ngắn cố ý đơn giản hóa UI; nếu cần phân biệt lỗi mạng với kết quả rỗng, ánh xạ HTTP lỗi thành `{ kind: 'error' }` thay vì che lỗi.

**Tránh snapshot trong callback bất đồng bộ:**

```ts
// Sai về ngữ nghĩa nếu kỳ vọng mỗi lần gõ đều tải lại.
const term = searchControl.value;
setTimeout(() => search(term), 300);

// Đúng với hành vi tìm kiếm khi gõ:
const results$ = searchControl.valueChanges.pipe(
  startWith(searchControl.value),
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(term => queryApi(term))
);
```

Trong đoạn sau, `queryApi(term)` là hàm trả `Observable<Result>`, không phải hàm tự gọi `subscribe`. RxJS quản lý chính sách về thời gian và hủy request; không phải tự viết `setTimeout` cho từng event.

## 5. Router: đọc `paramMap` động thay vì chụp `snapshot` một lần

Route cũng là “input” của màn hình. Nếu router tái sử dụng cùng component cho đường dẫn `/products/p1` và `/products/p2`, việc đọc route một lần trong `ngOnInit` có thể giữ ID cũ.

```ts
// Anti-pattern nếu cần phản ứng với thay đổi param trong cùng instance.
const initialId = this.route.snapshot.paramMap.get('id');

this.refresh$.pipe(
  switchMap(() =>
    this.http.get<Product>('/api/products/' + initialId)
  )
).subscribe(...);
```

Cách phù hợp là dùng Observable `ActivatedRoute.paramMap`:

```ts
import { ActivatedRoute } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  switchMap
} from 'rxjs';

class ProductRouteFacade {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);

  readonly product$ = this.route.paramMap.pipe(
    map(params => params.get('id')),
    distinctUntilChanged(),
    switchMap(id =>
      id === null
        ? of<Product | null>(null)
        : this.http.get<Product>(
            '/api/products/' + encodeURIComponent(id)
          ).pipe(
            catchError(() => of<Product | null>(null))
          )
    )
  );
}
```

Ở đây `product$` thay đổi khi route param đổi. Nhánh `null` chỉ là chính sách hiển thị minh họa: một ứng dụng thật có thể cần điều hướng sang trang lỗi và phân biệt rõ `404` với lỗi mạng.

**Đừng nhầm:** `ActivatedRoute.snapshot` hữu ích để đọc trạng thái route tại một thời điểm. Nó không sai khi tác vụ **cố ý chụp giá trị một lần**; nó sai khi ta dùng nó thay thế luồng `paramMap` trong một màn hình cần phản ứng với điều hướng tiếp theo.

## 6. Codebase còn dùng `@Input` truyền thống: setter và `ReplaySubject(1)`

Không phải mọi dự án đã chuyển sang signal input. Với Angular `@Input` kiểu cũ, một cách chuyển input thành Observable là dùng **setter** đẩy thay đổi vào một nguồn riêng:

```ts
import {
  Component,
  DestroyRef,
  Input,
  OnInit,
  inject,
  signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  ReplaySubject,
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Customer {
  id: string;
  fullName: string;
}

type CustomerState =
  | { kind: 'loading'; customer: null }
  | { kind: 'loaded'; customer: Customer }
  | { kind: 'error'; customer: null };

@Component({
  selector: 'app-customer-details',
  standalone: true,
  template: `
    @if (state().kind === 'loaded') {
      @if (state().customer; as customer) {
        <p>{{ customer.fullName }}</p>
      }
    } @else if (state().kind === 'error') {
      <p role="alert">Không tải được khách hàng.</p>
    } @else {
      <p>Đang tải...</p>
    }
  `
})
export class CustomerDetailsComponent implements OnInit {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  // Có buffer 1 để lần gán input trước subscription không bị bỏ lỡ.
  private readonly customerIdChanges$ = new ReplaySubject<string>(1);

  @Input({ required: true })
  set customerId(value: string) {
    this.customerIdChanges$.next(value.trim());
  }

  readonly state = signal<CustomerState>({
    kind: 'loading',
    customer: null
  });

  ngOnInit(): void {
    this.customerIdChanges$.pipe(
      distinctUntilChanged(),
      switchMap(id =>
        this.http.get<Customer>(
          '/api/customers/' + encodeURIComponent(id)
        ).pipe(
          map((customer): CustomerState => ({
            kind: 'loaded',
            customer
          })),
          startWith({
            kind: 'loading',
            customer: null
          } as CustomerState),
          catchError(() => of<CustomerState>({
            kind: 'error',
            customer: null
          }))
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(state => this.state.set(state));
  }
}
```

### 6.1. Tại sao `ReplaySubject<string>(1)` mà không phải `Subject<string>`?

Angular có thể gán input ban đầu **trước `ngOnInit`**. Trong mẫu trên, subscription được tạo ở `ngOnInit`; một `Subject` thường sẽ **bỏ lỡ** giá trị đã phát trước khi subscribe. `ReplaySubject(1)` giữ lần phát mới nhất để subscription trong `ngOnInit` nhận được ID ban đầu.

Không có nghĩa mọi input cần `ReplaySubject`: signal input + `toObservable` thường đơn giản hơn. Dùng mẫu setter này khi cần tích hợp cấu trúc `@Input` đã có và muốn luồng đồng nhất cho cả lần gán đầu và các lần cập nhật sau.

### 6.2. `ngOnChanges` là một lựa chọn khác

Nếu cần phát hiện thay đổi nhiều input cùng lúc hoặc xử lý thông tin `firstChange`/`previousValue`/`currentValue`, Angular `OnChanges` cho phép kiểm tra `SimpleChanges`:

```ts
import { Input, OnChanges, SimpleChanges } from '@angular/core';
import { ReplaySubject } from 'rxjs';

class LegacyPanel implements OnChanges {
  @Input() productId = '';
  @Input() locale = 'vi';

  private readonly queryChanges$ =
    new ReplaySubject<{ id: string; locale: string }>(1);

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['productId'] || changes['locale']) {
      this.queryChanges$.next({
        id: this.productId,
        locale: this.locale
      });
    }
  }
}
```

Bản thân `ngOnChanges` không tự hủy HTTP đang chạy. Nó chỉ chuyển thay đổi input thành emission; người dùng của `queryChanges$` vẫn cần `switchMap` và teardown phù hợp.

**Cẩn thận:** nếu query là object, `distinctUntilChanged()` mặc định so sánh bằng tham chiếu `===`, không tự phát hiện “cùng nội dung”. Có thể ánh xạ ra **key chuẩn hóa** hoặc cung cấp comparator rõ ràng.

## 7. Khi có nhiều input: tạo một mô hình truy vấn nhất quán

Màn hình có `productId`, `locale`, `currency`, `page` hoặc `category`. Nếu chúng đều quyết định kết quả API, không nên chụp từng giá trị trong những closure khác nhau rồi cố tự đồng bộ.

### 7.1. Nhiều Signals → một `computed` query → một luồng HTTP

```ts
import { computed, input } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map, switchMap } from 'rxjs';

readonly productId = input.required<string>();
readonly locale = input('vi');

readonly query = computed(() => ({
  productId: this.productId().trim(),
  locale: this.locale()
}));

private readonly query$ = toObservable(this.query).pipe(
  map(query => ({
    ...query,
    key: JSON.stringify([query.productId, query.locale])
  })),
  distinctUntilChanged((a, b) => a.key === b.key)
);

readonly response$ = this.query$.pipe(
  switchMap(query =>
    this.http.get<Product>(
      '/api/products/' + encodeURIComponent(query.productId),
      { params: { locale: query.locale } }
    )
  )
);
```

Đây là đoạn đặt **bên trong một component có `HttpClient` được inject**. `query` là một `computed` đồng bộ; `toObservable` phát phiên bản query sau khi Signal ổn định; `switchMap` gọi API cho phiên bản mới. Key đưa cả ID lẫn locale vào vì cả hai ảnh hưởng response.

Không nên dùng `JSON.stringify(query)` một cách vô điều kiện cho mọi đối tượng phức tạp; với key có trường xác định rõ, tuple ổn định hoặc hàm chuẩn hóa chuyên biệt dễ kiểm soát hơn.

### 7.2. Nhiều Observable → `combineLatest`

Với FormControl hoặc router, nhiều input có thể cùng là Observable:

```ts
import { combineLatest, map, distinctUntilChanged, startWith } from 'rxjs';

// keywordControl và categoryControl là FormControl<string> nonNullable.
const query$ = combineLatest([
  keywordControl.valueChanges.pipe(
    startWith(keywordControl.value)
  ),
  categoryControl.valueChanges.pipe(
    startWith(categoryControl.value)
  )
]).pipe(
  map(([keyword, category]) => ({
    keyword: keyword.trim(),
    category
  })),
  distinctUntilChanged((a, b) =>
    a.keyword === b.keyword && a.category === b.category
  )
);
```

`combineLatest` phát lại khi **bất kỳ nguồn nào đổi**, sau khi mỗi nguồn đã có ít nhất một emission. `startWith` giúp các `FormControl.valueChanges` có giá trị ban đầu để không phải đợi người dùng thao tác cả hai ô.

Sau đó:

```ts
const searchResults$ = query$.pipe(
  switchMap(({ keyword, category }) =>
    http.get<Product[]>('/api/products', {
      params: { q: keyword, category }
    })
  )
);
```

### 7.3. Điều gì xảy ra nếu nhiều input thay đổi cùng lúc?

- Khi dùng Signal + `computed` + `toObservable`, nhiều lần cập nhật đồng bộ có thể được gom sau khi Signal ổn định; người tiêu thụ không nhất thiết nhìn thấy từng trạng thái trung gian.
- Khi dùng hai `FormControl.valueChanges` trong `combineLatest`, nếu gọi `setValue` từng control theo thứ tự, `combineLatest` có thể phát **hai lần**: một lần với input thứ nhất mới và thứ hai còn cũ, lần sau với cả hai mới.

Nếu cần cập nhật nhiều trường như **một giao dịch logic**, cân nhắc mô hình một `FormGroup`/một Signal query chung, hoặc chính sách debounce phù hợp. Không “sửa” bằng cách tạo nhiều `subscribe` để cập nhật các biến snapshot tùy tiện.

## 8. `withLatestFrom` và `combineLatest`: cùng lấy giá trị mới nhất, khác trigger

Đây là lỗi kiến trúc dễ bị nhầm:

```ts
// refreshClick$ là Observable<void>
// id$ là Observable<string>

const refreshOnly$ = refreshClick$.pipe(
  withLatestFrom(id$),
  switchMap(([, id]) =>
    http.get<Product>('/api/products/' + encodeURIComponent(id))
  )
);
```

`withLatestFrom` chỉ phát khi **nguồn chính `refreshClick$` phát**, đồng thời lấy ID mới nhất từ `id$`. Input ID đổi **một mình** không tải lại. Đây là lựa chọn đúng nếu yêu cầu là “chỉ tải khi bấm”, nhưng sai nếu yêu cầu là “input đổi cũng phải tải”.

Ngược lại:

```ts
const idOrRefresh$ = combineLatest([
  id$,
  refreshClick$.pipe(startWith(undefined))
]).pipe(
  switchMap(([id]) =>
    http.get<Product>('/api/products/' + encodeURIComponent(id))
  )
);
```

Mỗi lần **ID đổi** hoặc **refresh phát**, luồng mới kích hoạt. `startWith` cấp giá trị đầu để tải ngay khi ID lần đầu có mặt.

| Nhu cầu | Nguồn điều khiển | Cách kết hợp |
| --- | --- | --- |
| Chỉ click mới gửi request, dùng ID tại lúc click | `refreshClick$` | `withLatestFrom(id$)` |
| ID mới tự tải, click cũng làm mới cùng ID | Cả `id$` và `refreshClick$` | `combineLatest([id$, refresh$.pipe(startWith(...))])` |
| Mỗi lần ID đổi, cần lấy category hiện tại nhưng category đổi không tự tải | `id$` | `withLatestFrom(category$)` |
| ID hoặc category đổi đều ảnh hưởng kết quả tìm kiếm | Cả hai nguồn | `combineLatest([id$, category$])` |

**Điều kiện đầu:** `withLatestFrom` cần nguồn phụ `id$` đã phát ít nhất một lần. Với `toObservable(input.required(...))`, emission sẽ xuất hiện khi input khả dụng; với `FormControl.valueChanges`, thường cần `startWith(control.value)` nếu muốn có giá trị ban đầu.

### 8.1. Giá trị tại lúc bắt đầu tác vụ và giá trị lúc tác vụ hoàn thành

Một điểm khác cần phân biệt: sau khi `switchMap(([id]) => http.get(...id))` bắt đầu, inner request đó mang tham số **id của lần phát**. Việc tạo request từ một snapshot **ở thời điểm request bắt đầu** hoàn toàn hợp lý: đó là định danh công việc. Cái sai là **giữ snapshot của input từ lần khởi tạo component để dùng cho mọi request về sau**.

Do đó câu nói “không giữ giá trị cũ trong closure” nên được hiểu chính xác là **không dùng snapshot lỗi thời thay cho nguồn thay đổi**, chứ không phải cấm closure hoặc cấm chụp dữ liệu để gắn định danh một tác vụ.

## 9. Lỗi, hủy yêu cầu cũ và vòng đời component

### 9.1. Đặt `catchError` trong inner của `switchMap`

```ts
const products$ = id$.pipe(
  switchMap(id =>
    http.get<Product>(
      '/api/products/' + encodeURIComponent(id)
    ).pipe(
      catchError(() => of<Product | null>(null))
    )
  )
);
```

Khi request cho ID A lỗi, fallback `null` được phát cho lượt A, nhưng `id$` vẫn sống và có thể phát B. Trong UI thực tế, nên dùng trạng thái `{ kind: 'error', id }` thay vì `null` nếu cần phân biệt lỗi với dữ liệu không tồn tại.

Nếu `catchError` đặt **bên ngoài `switchMap`** và trả `of(null)`, một lỗi có thể làm cả luồng ID hoàn tất sau giá trị dự phòng; lần đổi input tiếp theo không còn kích hoạt HTTP.

### 9.2. `switchMap` hủy subscription HTTP khi ID mới phát

```text
id$:          A ───────── B ────────── |
HTTP(A):        ├──────────── x  (unsubscribe)
HTTP(B):                    ├──── b ─ |
output:                          b ───── |
```

Khi B phát, `switchMap` unsubscribe inner A đang hoạt động rồi subscribe inner B. Nếu HTTP(A) trả kết quả **sau thời điểm bị hủy**, subscription cũ không đưa kết quả đó vào output. Nhưng hủy ở trình duyệt không bảo đảm backend dừng công việc đã bắt đầu, đặc biệt với lệnh ghi.

Đối với thao tác ghi không được phép bỏ, cần chọn `concatMap`/`mergeMap`/`exhaustMap` tùy yêu cầu về thứ tự, song song và bỏ click; `switchMap` phù hợp nhất với **đọc kết quả theo lựa chọn mới nhất**.

### 9.3. Hủy theo input và hủy theo lifecycle là hai chuyện

- **Đổi input trong cùng component:** `switchMap` thay inner theo ID mới.
- **Hủy component:** `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` ngừng toàn subscription theo vòng đời Angular.

Ví dụ subscription thủ công:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

ngOnInit(): void {
  this.id$.pipe(
    switchMap(id => this.http.get<Product>(
      '/api/products/' + encodeURIComponent(id)
    )),
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(product => this.product.set(product));
}
```

Đoạn minh họa đặt trong một component có `id$` và Signal `product`. **`takeUntilDestroyed` đặt sau `switchMap`** để khi component bị hủy, subscription tới inner HTTP cũng được hủy. Nếu dùng `takeUntil` theo mẫu legacy, cùng nguyên tắc đặt sau higher-order operator vẫn quan trọng.

`toSignal` trong ví dụ đầy đủ ở mục 3 giúp tránh `subscribe` thủ công. Không tạo thêm một subscription chỉ để copy `state$` vào `BehaviorSubject`; mỗi subscription độc lập trên cold HTTP có thể gây request trùng nếu không chia sẻ nguồn.

### 9.4. `debounceTime` tạo khoảng trì hoãn cần hiểu đúng

Giả sử `id$` hoặc input tìm kiếm được debounce 300 ms. Tại thời điểm người dùng bắt đầu nhập giá trị mới, request cũ có thể **chưa bị hủy**: `switchMap` chỉ thấy giá trị mới **sau debounce**. Nếu sản phẩm yêu cầu không hiển thị dữ liệu lỗi thời ngay khi người dùng gõ, có thể:

- Xóa hoặc đánh dấu dữ liệu hiện tại là `stale` ngay trên luồng input thô.
- Dùng luồng hủy riêng từ input thô để ngắt request cũ.
- Giữ kết quả cũ theo kiểu stale-while-revalidate nhưng hiển thị rõ nó đang thuộc query trước.

Không nên chỉ nhìn thấy `switchMap` rồi khẳng định “không bao giờ có kết quả cũ trong 300 ms chờ”.

## 10. Signals, `effect` và giá trị dẫn xuất không cần đồng bộ tay

Một thiết kế dễ phát sinh lỗi snapshot là giữ hai bản sao độc lập của input:

```ts
readonly productId = input.required<string>();
readonly currentId = signal('');

// Không nên dùng effect chỉ để sao chép input vào state có quyền ghi.
constructor() {
  effect(() => {
    this.currentId.set(this.productId());
  });
}
```

Nếu `currentId` luôn bằng `productId` thì đây là trạng thái dẫn xuất, không cần `set` riêng. Dùng:

```ts
readonly productId = input.required<string>();
readonly normalizedId = computed(() => this.productId().trim());
```

Nếu cần HTTP bất đồng bộ, biến `normalizedId` thành Observable bằng `toObservable` và áp dụng `switchMap`. `effect` thích hợp cho side effect có chủ đích như kết nối API không phản ứng hoặc telemetry, không phải cách mặc định để nối một Signal nguồn vào một Signal bản sao khác.

### 10.1. Không đẩy input vào `BehaviorSubject` một cách thừa thãi

`BehaviorSubject` có thể là nguồn sự thật trong service RxJS truyền thống, nhưng đừng giữ cả input Signal và một `BehaviorSubject` copy chỉ vì muốn `pipe`. Với Angular hiện đại, `toObservable(signal)` đã cung cấp cầu nối. Một trạng thái có **hai chủ sở hữu ghi** sẽ khiến câu hỏi “ai mới là giá trị thật?” trở nên khó trả lời.

### 10.2. Khi nào `computed` và khi nào `switchMap`?

| Đầu ra cần có | Công cụ phù hợp |
| --- | --- |
| Chuỗi hiển thị từ `productId` | `computed` |
| Cờ `isValidId` theo ID hiện tại | `computed` |
| Danh sách lọc từ các Signal dữ liệu đã có | `computed` |
| Tải sản phẩm từ HTTP theo ID | `toObservable(input) + switchMap + toSignal` |
| Nhiều FormControl ảnh hưởng một truy vấn HTTP | `combineLatest + switchMap` |
| Tải theo ID được truyền bằng `@Input` legacy | `@Input` setter / `ngOnChanges` → Observable → `switchMap` |

## 11. Input thay đổi trong NgRx: action và selector phải giữ đúng danh tính

Trong ứng dụng có nhiều màn hình, chọn sản phẩm có thể được mô hình hóa bằng action:

```ts
// Ví dụ action đã được định nghĩa:
selectProduct({ id: 'p1' });
selectProduct({ id: 'p2' });
```

Một NgRx Effect nên lấy **ID từ action hiện tại** khi tạo HTTP, thay vì dùng một biến snapshot được khởi tạo ở thời điểm Effect/service được tạo.

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

@Injectable()
export class ProductEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ProductApi);

  loadSelected$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProductActions.selected),
      switchMap(({ id }) =>
        this.api.getById(id).pipe(
          map(product => ProductActions.loaded({ id, product })),
          catchError(() =>
            of(ProductActions.loadFailed({ id }))
          )
        )
      )
    )
  );
}
```

`ProductApi`, `ProductActions` là các thành phần ứng dụng giả định đã định nghĩa trước; ví dụ cho thấy **action chứa ID của lần lựa chọn**. `switchMap` thể hiện chính sách “chỉ giữ request của sản phẩm được chọn mới nhất”. Action kết quả có cả `id` để reducer hoặc store có thể kiểm tra/gắn đúng dữ liệu nếu cần.

Khi Effect xử lý nhiều yêu cầu **độc lập và đều phải hoàn tất**, `mergeMap` hoặc `concatMap` có thể phù hợp hơn. Một reducer/selector nên phân biệt dữ liệu theo ID thay vì ghi mọi response vào một trường “sản phẩm hiện tại” mà không kiểm tra ID, nhất là khi có những effect khác chạy song song.

`Store.select` và Signal Store computed state là cách tốt để **đọc trạng thái hiện tại**; chúng không tự thay thế việc định nghĩa hành vi khi ID mới xuất hiện trong lúc HTTP cũ còn chờ.

## 12. Kiểm thử: input mới không dùng snapshot cũ

### 12.1. Test RxJS độc lập: ID mới hủy inner của ID cũ

Kiểm thử này không cần chạy Angular component; nó xác minh chính sách điều phối lõi bằng `Subject` giả lập.

```ts
import { Subject, switchMap } from 'rxjs';

describe('reactive input changes', () => {
  it('bỏ kết quả inner lỗi thời khi ID mới xuất hiện', () => {
    const id$ = new Subject<string>();
    const innerById = new Map<string, Subject<string>>();
    const results: string[] = [];

    const subscription = id$.pipe(
      switchMap(id => {
        const inner$ = new Subject<string>();
        innerById.set(id, inner$);
        return inner$;
      })
    ).subscribe(value => results.push(value));

    id$.next('p1');
    const requestP1 = innerById.get('p1')!;

    id$.next('p2');
    const requestP2 = innerById.get('p2')!;

    expect(requestP1.observers.length).toBe(0);

    requestP1.next('Sản phẩm P1 đến muộn');
    requestP2.next('Sản phẩm P2');

    expect(results).toEqual(['Sản phẩm P2']);

    subscription.unsubscribe();
  });
});
```

Test thể hiện **bỏ kết quả của subscription đã hủy**, không chứng minh server dừng xử lý.

### 12.2. Test Angular HTTP: đổi ID tạo đúng request và hủy request cũ

Dùng `HttpTestingController` để xác minh rằng ID mới dẫn tới URL mới; request cũ bị hủy trước khi hoàn tất. Test dưới đây tập trung vào pipeline dựa trên input Observable thay vì phụ thuộc timing của Signal effects.

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

interface Product {
  id: string;
  name: string;
  price: number;
}

describe('HTTP driven by changing ID', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify({ ignoreCancelled: true }));

  it('hủy yêu cầu p1 khi nhận input p2', () => {
    const id$ = new Subject<string>();
    const seen: string[] = [];

    const subscription = id$.pipe(
      switchMap(id =>
        http.get<Product>(
          '/api/products/' + encodeURIComponent(id)
        )
      )
    ).subscribe(product => seen.push(product.id));

    id$.next('p1');
    const oldRequest = httpMock.expectOne('/api/products/p1');

    id$.next('p2');
    expect(oldRequest.cancelled).toBeTrue();

    const currentRequest = httpMock.expectOne('/api/products/p2');
    currentRequest.flush({ id: 'p2', name: 'Sản phẩm 2', price: 200 });

    expect(seen).toEqual(['p2']);
    subscription.unsubscribe();
  });
});
```

Với component thật sử dụng `input.required` và `toObservable`, test tích hợp còn nên dùng `fixture.componentRef.setInput('productId', 'p1')`, chạy change detection để ổn định Signal và kiểm tra URL p1; sau đó `setInput(..., 'p2')`, chạy change detection lần nữa rồi xác nhận request p1 đã bị hủy. Việc đồng bộ hóa các Signal effects trong test phải theo công cụ/lịch Angular của phiên bản đang dùng; đừng giả định mỗi lần `setInput` đều phát đồng bộ ngay trong cùng call stack.

### 12.3. Test thay ID, refresh cùng ID và không tải khi ID trống

| Thao tác | Kết quả mong đợi |
| --- | --- |
| Gán ID `p1` lần đầu | HTTP theo `p1`, state `loading → loaded` |
| Gán ID `p2` khi HTTP p1 đang chờ | Hủy subscription HTTP p1, tạo HTTP p2 |
| Response p1 đến sau khi đã hủy | Không cập nhật state cho p2 |
| Gán lại ID `p2` không đổi | `distinctUntilChanged` không tạo request chỉ do ID trùng |
| Nhấn `reload()` khi vẫn ở p2 | Gửi lại HTTP p2 |
| Input là chuỗi trắng | State `empty-id`, không gọi HTTP |
| HTTP p2 lỗi | State `error`; luồng input vẫn nghe ID mới |
| Đổi sang p3 sau lỗi | HTTP p3 hoạt động bình thường |
| Hủy component | Subscription do `toSignal` sở hữu được dọn |
| Dùng hai input ID + locale | Response có tham số đúng từ cùng một query mới |
| FormControl đổi khi debounce còn chờ | Hiểu rằng HTTP cũ chỉ bị thay khi emission mới thực sự đến `switchMap` |

### 12.4. Test sự khác biệt giữa `withLatestFrom` và `combineLatest`

```ts
import {
  BehaviorSubject,
  Subject,
  combineLatest,
  startWith,
  withLatestFrom
} from 'rxjs';

it('chọn đúng trigger khi input thay đổi', () => {
  const id$ = new BehaviorSubject('p1');
  const refresh$ = new Subject<void>();

  const clickOnly: string[] = [];
  const idOrRefresh: string[] = [];

  const a = refresh$.pipe(
    withLatestFrom(id$)
  ).subscribe(([, id]) => clickOnly.push(id));

  const b = combineLatest([
    id$,
    refresh$.pipe(startWith(undefined))
  ]).subscribe(([id]) => idOrRefresh.push(id));

  id$.next('p2');
  refresh$.next();
  id$.next('p3');

  expect(clickOnly).toEqual(['p2']);
  expect(idOrRefresh).toEqual(['p1', 'p2', 'p2', 'p3']);

  a.unsubscribe();
  b.unsubscribe();
});
```

`withLatestFrom` chỉ phát khi click; `combineLatest` phát vì ID đổi hoặc click. Đây là test rất hữu ích khi một bug bị gán nhầm là “stale closure” nhưng nguyên nhân thật là **chọn sai nguồn kích hoạt**.

## 13. Những lỗi thiết kế thường gặp

### 13.1. Chụp input trong constructor hoặc `ngOnInit` rồi dùng mãi

`const id = this.productId` là giá trị của **thời điểm chụp**. Nếu input có thể đổi, nó không thể là nguồn sự thật cho các request về sau.

### 13.2. Đọc `this.productId` mỗi lần click rồi tưởng tự xử lý thay đổi input

Giá trị được đọc ở **lần click** có thể là mới nhất, nhưng input đổi khi không click sẽ không tự chạy callback. Dùng input Observable khi nghiệp vụ cần cập nhật tự động.

### 13.3. Đọc `input.required()` quá sớm

Required signal input có thể chưa có giá trị ở thời điểm field initializer/constructor. Đừng chụp `const id = this.productId()` lúc khởi tạo. Dùng `computed` hoặc `toObservable` trong injection context phù hợp và để Angular cấp input.

### 13.4. Đặt `switchMap` bên ngoài nguồn input thực tế

Nếu chỉ lắng nghe `refreshClick$`, `switchMap` không tự biết input đã đổi. Kết nối input đổi vào luồng trước `switchMap`, hoặc dùng chính sách chỉ-refresh có chủ đích.

### 13.5. Dùng `Subject` thường trong `@Input` setter trước `ngOnInit`

Giá trị input đầu có thể bị phát trước khi có subscriber và bị mất. Với mẫu legacy cần subscription vào `ngOnInit`, `ReplaySubject(1)` có thể giữ giá trị cuối; signal input + `toObservable` thường là lựa chọn hiện đại hơn.

### 13.6. Dùng `distinctUntilChanged()` cho object rồi mong so sánh nội dung

Mặc định toán tử so sánh bằng `===`. Nếu mỗi thay đổi tạo object query mới, hai object có cùng trường vẫn có thể bị coi là khác. Chuẩn hóa key hoặc viết comparator theo thuộc tính nghiệp vụ.

### 13.7. Dùng `catchError` ngoài `switchMap` rồi mất input stream

Một lỗi HTTP có thể kết thúc toàn pipeline khi `catchError` bên ngoài thay lỗi bằng `of(...)`. Khi cần input tiếp tục hoạt động, bắt lỗi ở **mỗi inner HTTP**.

### 13.8. Dùng `subscribe` lồng nhau

Một subscription `valueChanges` lại gọi `http.get(...).subscribe(...)` sẽ tạo inner request riêng, khó hủy khi input đổi và dễ cập nhật bằng dữ liệu lỗi thời. Dùng flattening operator.

### 13.9. Đánh đồng request bị hủy với giao dịch bị rollback

`switchMap` unsubscribe HTTP GET cũ và tránh response cũ chảy tiếp, nhưng với lệnh ghi server có thể đã xử lý. Chính sách hủy/ghi là vấn đề nghiệp vụ, không chỉ là operator.

### 13.10. Sao chép input và kết quả sang nhiều state trung gian

`@Input` + `BehaviorSubject` + Signal `currentId` + Subject `selectedId` có thể tạo bốn “nguồn sự thật” cạnh tranh nhau. Chỉ giữ state gốc ở nơi thuộc quyền sở hữu; dẫn xuất bằng `computed`, `map` hoặc selector; nối sang RxJS khi cần side effect.

## 14. Bài tập thực hành

Một ứng dụng Angular có màn hình **chi tiết đơn hàng**. Component con nhận hai input từ cha:

- `orderId` là ID đơn hàng hiện tại, ví dụ `o1`, `o2`.
- `locale` là ngôn ngữ hiển thị, ví dụ `vi` hoặc `en`.

Backend giả định cung cấp:

```text
GET /api/orders/<orderId>?locale=<locale>

Response:
{
  "id": "o1",
  "status": "shipping",
  "total": 1250000
}
```

Yêu cầu:

- Component con **không bị tạo lại** khi cha chuyển từ `o1` sang `o2`.
- Cứ `orderId` hoặc `locale` đổi thì tải lại dữ liệu đúng cặp input.
- Nếu request cũ chưa xong, phản hồi cũ không được ghi đè trạng thái đang hiển thị.
- Nút **Tải lại** phải tải lại ngay cả khi cả hai input không đổi.
- UI thể hiện `loading / loaded / error`; lỗi mạng không được giết luồng input.
- Khi component bị hủy, không còn subscription HTTP hoặc timer thuộc component.
- Không tự tạo một `BehaviorSubject` để lưu bản sao của mỗi input nếu đã dùng signal input.

### Yêu cầu thực hiện

1. Viết ví dụ lỗi có `const orderIdAtStartup = ...` được chụp một lần. Giải thích đúng thời điểm lỗi, không quy hết cho “closure”.
2. Dùng `input.required<string>()` cho `orderId` và `input('vi')` cho `locale`; tạo `computed` query và dùng `toObservable`.
3. Dùng comparator hoặc key chuẩn hóa để chỉ phát query mới khi cặp `(orderId, locale)` thực sự thay đổi.
4. Kết hợp query với một `Subject<void>` đại diện sự kiện **Tải lại**, có emission đầu để tải lần đầu.
5. Dùng `switchMap` gọi HTTP, đặt `catchError` bên trong inner và `toSignal` đưa kết quả lên template.
6. Kiểm thử: ID đổi từ o1 sang o2 khi request o1 chưa hoàn tất; locale đổi; refresh cùng ID; HTTP lỗi rồi input mới; destroy.
7. Viết phương án tương đương với `@Input` setter + `ReplaySubject(1)` nếu codebase chưa dùng signal input.
8. So sánh việc dùng `withLatestFrom` với `combineLatest`: cách nào khiến input đổi tự tải lại, cách nào chỉ tải khi bấm nút?

### Gợi ý tự đối chiếu

Lưu ý **phải tách dữ liệu nguồn khỏi snapshot của một lần làm việc**. Các input mới đi vào `computed` query; `toObservable` phát khi Signal ổn định; `switchMap` hủy inner HTTP cũ khi query mới có hiệu lực. `combineLatest([query$, refresh$.pipe(startWith(...))])` có thể kích hoạt cả khi query đổi lẫn khi bấm refresh. `withLatestFrom` chỉ kích hoạt khi nguồn click phát, nên không đáp ứng yêu cầu tự tải theo input mới nếu dùng click làm nguồn chính. Lỗi HTTP nên được ánh xạ thành `error` trong inner; `toSignal` quản lý subscription theo vòng đời component.

## Ghi nhớ

- **Closure không tự gây lỗi**, nhưng một `const` chụp từ input ở thời điểm khởi tạo sẽ trở thành stale nếu dùng mãi khi input thay đổi.
- **Input phải là nguồn phản ứng** khi nghiệp vụ yêu cầu tự cập nhật: `input() + toObservable`, `FormControl.valueChanges`, `ActivatedRoute.paramMap` hoặc `@Input` setter/`ngOnChanges`.
- **`switchMap` điều phối HTTP theo input mới nhất được phát**, không cần tự subscribe lồng nhau; nhớ phân biệt thời điểm input đổi với thời điểm emission đi qua debounce hoặc Signal stabilization.
- **`combineLatest` và `withLatestFrom` có trigger khác nhau**. Chọn theo việc thay đổi input có tự kích hoạt tác vụ hay không.
- **Signals và NgRx** giữ trạng thái/giá trị dẫn xuất rõ chủ sở hữu; `toSignal`, `AsyncPipe` hoặc `takeUntilDestroyed` giúp quản lý vòng đời subscription.
- **Kiểm thử cả tính đúng đắn và thời điểm**: input ban đầu, input đổi, request cũ đến muộn, refresh cùng ID, lỗi, query nhiều trường và destroy.
