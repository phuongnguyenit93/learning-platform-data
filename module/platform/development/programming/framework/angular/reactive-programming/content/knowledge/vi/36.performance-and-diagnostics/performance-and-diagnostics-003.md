# Phát hiện HTTP trùng do nhiều consumer hoặc chuyển đổi lặp

Trong ứng dụng **Angular Reactive Programming**, cùng một dữ liệu có thể được đọc bởi template, `computed`, `effect`, component con, RxJS stream và NgRx store. Khi mở trang, bạn thấy hai hoặc nhiều request `GET /api/products` giống hệt nhau trong tab Network dù người dùng chỉ thực hiện một thao tác. Đây là dấu hiệu cần chẩn đoán: nhiều consumer có thể đã **subscribe độc lập vào nguồn HTTP cold**, hoặc logic chuyển đổi giữa Observable và Signal vô tình tạo nhiều pipeline truy vấn.

Bài thuộc chương **Hiệu năng và chẩn đoán**, tập trung truy vết nguyên nhân, tái hiện lỗi có kiểm soát và thiết kế lại luồng dữ liệu để nhiều nơi có thể dùng chung một kết quả. Các ví dụ dùng `HttpClient`, `AsyncPipe`, `toSignal`, `toObservable`, RxJS `shareReplay` và `HttpTestingController`; đồng thời phân biệt request thật sự bị trùng với retry, tìm kiếm đang hủy request cũ và phát sinh do NgRx action.

## 1. Xác định chính xác thế nào là HTTP trùng

Một request "trùng" cần được đánh giá theo **ý nghĩa nghiệp vụ**, không chỉ số dòng trong Network. Ví dụ:

- Người dùng chỉ mở trang danh sách một lần, nhưng browser gửi hai `GET /api/products?page=1` gần như đồng thời mà không có lý do làm mới dữ liệu.
- Hai widget hiển thị cùng danh sách, mỗi widget gọi service trả về một Observable HTTP độc lập.
- Mỗi lần change detection, template gọi một phương thức tạo Observable mới; `AsyncPipe` thấy Observable đổi và unsubscribe/subscribe liên tục.
- Người dùng đổi từ khóa tìm kiếm: request cũ bị `switchMap` hủy, request mới được phát đi. Hai dòng Network trong trường hợp này **không nhất thiết là lỗi trùng**.

Vì sao nên quan tâm? Request thừa tốn băng thông, CPU phía server, thời gian xử lý, quota API; đồng thời tạo thêm điểm lỗi và có thể làm trạng thái loading hoặc kết quả cập nhật không nhất quán.

Trước khi thay đổi code, hãy trả lời bốn câu hỏi:

1. Các dòng Network có cùng **method, URL, query, request body và ngữ cảnh xác thực** không?
2. Chúng phát sinh **đồng thời**, sau một thao tác mới hay do retry/refresh có chủ đích?
3. Chúng có cùng **nguồn thực thi (Initiator/call stack)** hoặc cùng luồng action/service không?
4. Có bao nhiêu lần **subscribe thật sự** vào Observable phát HTTP?

## 2. Gốc rễ: `HttpClient` trả về Observable cold

`HttpClient.get` thường tạo một Observable **cold**: mỗi lần subscribe vào Observable đó, Angular có thể thực thi một lượt HTTP riêng. Chỉ tạo biến Observable chưa gửi request; subscription mới kích hoạt nó.

```ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

interface Product {
  id: number;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  list(): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products');
  }
}
```

Ngay cả khi hai consumer dùng **cùng một biến** `products$`, nếu biến đó trỏ trực tiếp tới HTTP Observable chưa chia sẻ, chúng vẫn tạo hai lần subscribe:

```ts
const products$ = api.list(); // Chua gui request

const subscriptionA = products$.subscribe(products => {
  console.log('Widget A', products.length);
});

const subscriptionB = products$.subscribe(products => {
  console.log('Widget B', products.length);
});

// Co the co 2 GET /api/products

subscriptionA.unsubscribe();
subscriptionB.unsubscribe();
```

Mấu chốt là: **tái sử dụng cùng biến Observable không đồng nghĩa tái sử dụng cùng HTTP execution**. Cần cơ chế multicast/chia sẻ subscription khi nhiều consumer thực sự muốn dùng chung một kết quả.

Ngược lại, việc một template đọc cùng **Signal đã tạo sẵn** nhiều lần không tự sinh request. Signal chỉ nắm giữ trạng thái hiện tại; quyết định có thêm HTTP hay không nằm ở cách luồng Observable phía trước được dựng và subscribe.

## 3. Hai `AsyncPipe` cùng đọc một nguồn cold

`AsyncPipe` tự subscribe khi view được tạo và tự unsubscribe khi view bị hủy. **Mỗi vị trí `AsyncPipe` là một subscription riêng**. Xét component:

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-product-summary',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (products$ | async; as first) {
      <p>Tổng số sản phẩm: {{ first.length }}</p>
    }
    @if (products$ | async; as second) {
      <p>Sản phẩm đầu: {{ second[0]?.name }}</p>
    }
  `,
})
export class ProductSummaryComponent {
  private readonly api = inject(ProductApi);
  readonly products$ = this.api.list();
}
```

Ở đây có **hai `AsyncPipe`**. Dù cả hai sử dụng thuộc tính `products$`, chúng tạo hai subscription tới cùng HTTP Observable cold, dẫn tới hai lượt request.

Có thể chỉ subscribe một lần trong template và tái sử dụng giá trị đã unwrap:

```html
@if (products$ | async; as products) {
  <p>Tổng số sản phẩm: {{ products.length }}</p>
  <p>Sản phẩm đầu: {{ products[0]?.name }}</p>
}
```

Cách này thích hợp khi dữ liệu chỉ dùng tại một vùng template. Nếu các consumer nằm ở **component khác nhau, service hoặc Signal khác**, cần cơ chế chia sẻ ở phạm vi lớn hơn.

### Bẫy: gọi factory Observable ngay trong template

```html
<!-- KHONG NEN: moi lan goi co the tao Observable moi -->
@if (api.list() | async; as products) {
  <app-product-list [products]="products" />
}
```

Nếu `list()` tạo một Observable mới, Angular có thể gọi phương thức này ở nhiều lượt kiểm tra template. `AsyncPipe` nhận tham chiếu Observable mới, hủy subscription trước và tạo subscription mới, dẫn tới nhiều request đang chạy/bị hủy. **Không gọi phương thức tạo HTTP Observable trực tiếp trong template**. Hãy tạo pipeline một lần trong component/service rồi truyền tham chiếu ổn định vào template.

## 4. Nhiều `toSignal` cũng là nhiều subscription

`toSignal(observable)` trong `@angular/core/rxjs-interop` chuyển Observable thành Signal và **subscribe ngay khi được tạo**. Subscription này được tự quản lý theo vòng đời injection context mặc định. Mỗi lần gọi `toSignal` tạo một subscription mới.

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-product-signals-bad',
  standalone: true,
  template: `
    <p>Số sản phẩm A: {{ first().length }}</p>
    <p>Số sản phẩm B: {{ second().length }}</p>
  `,
})
export class ProductSignalsBadComponent {
  private readonly api = inject(ProductApi);

  // Hai Observable HTTP cold, hai subscription ngay khi khoi tao component
  readonly first = toSignal(this.api.list(), {
    initialValue: [] as Product[],
  });

  readonly second = toSignal(this.api.list(), {
    initialValue: [] as Product[],
  });
}
```

Ngay cả khi truyền **cùng một Observable cold** cho hai `toSignal`, kết quả cũng là hai subscription:

```ts
readonly source$ = this.api.list();
readonly first = toSignal(this.source$, { initialValue: [] as Product[] });
readonly second = toSignal(this.source$, { initialValue: [] as Product[] });
```

Nếu tất cả consumer chỉ cần một trạng thái, **tạo Signal một lần rồi dùng lại**:

```ts
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-product-signals-good',
  standalone: true,
  template: `
    <p>Số sản phẩm: {{ count() }}</p>
    @for (item of products(); track item.id) {
      <p>{{ item.name }}</p>
    }
  `,
})
export class ProductSignalsGoodComponent {
  private readonly api = inject(ProductApi);
  readonly products = toSignal(this.api.list(), {
    initialValue: [] as Product[],
  });
  readonly count = computed(() => this.products().length);
}
```

Cách này có **một** subscription HTTP cho mỗi instance của component. Nếu trang tạo ba instance của component, mỗi instance vẫn có thể gọi riêng. Khi cần chia sẻ **giữa các component**, đặt pipeline ở một service/store có vòng đời và phạm vi phù hợp.

> `toSignal` cần injection context (hoặc `Injector` truyền tường minh trong trường hợp phù hợp). Không tạo `toSignal` bên trong hàm template hoặc bên trong `computed`. Những vị trí đó không phải cơ chế cập nhật động hợp lệ và có thể dẫn đến lỗi injection/reactive context của Angular. Việc tạo `toSignal` nhiều lần trong các field hoặc constructor mới là tình huống sinh subscription lặp có thể tái hiện chính xác.

## 5. Chia sẻ cùng một HTTP pipeline bằng `shareReplay`

`shareReplay` cho nhiều consumer đăng ký **cùng một Observable instance** dùng chung subscription phía nguồn, đồng thời giữ lại giá trị đã phát gần nhất để consumer đến sau nhận lại.

```ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { shareReplay } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProductDataService {
  private readonly http = inject(HttpClient);

  // Tao mot lan trong service instance; nhieu consumer dung chung.
  readonly products$ = this.http.get<Product[]>('/api/products').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Với hai consumer subscribe khi request đang chạy, sơ đồ là:

```mermaid
flowchart LR
    A["AsyncPipe / Widget A"] --> S["products$ + shareReplay(1)"]
    B["toSignal / Widget B"] --> S
    C["Component C"] --> S
    S --> H["1 HttpClient GET /api/products"]
    H --> S
```

- `bufferSize: 1` giữ một giá trị mới nhất để phát lại cho subscriber đến sau.
- `refCount: true` cho phép ngắt subscription nguồn khi **không còn subscriber** trong lúc nguồn vẫn hoạt động; với HTTP đang chờ, việc ngắt có thể hủy request phía client.
- HTTP thông thường phát một response rồi complete; một `shareReplay` còn sống có thể **tiếp tục phục vụ response đã cache** cho subscriber đến sau, thay vì tự tải lại mỗi lần.
- Sharing xảy ra **trong phạm vi một instance của `products$`**. Nếu service bị tạo nhiều instance do provider scope, mỗi instance có cache/subscription riêng.

### Lỗi phổ biến: `shareReplay` nằm trong hàm tạo Observable mới

```ts
@Injectable({ providedIn: 'root' })
export class ProductDataWrongService {
  private readonly http = inject(HttpClient);

  list() {
    return this.http.get<Product[]>('/api/products').pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}

// Widget A: service.list().subscribe(...);
// Widget B: service.list().subscribe(...);
// Moi lan goi list() tao mot shareReplay doc lap => van co 2 GET.
```

Hãy đưa Observable chia sẻ ra **field** hoặc cache theo khóa truy vấn:

```ts
@Injectable({ providedIn: 'root' })
export class ProductDataGoodService {
  private readonly http = inject(HttpClient);

  readonly products$ = this.http.get<Product[]>('/api/products').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  // Moi consumer lay cung mot tham chieu Observable
  list() {
    return this.products$;
  }
}
```

Không cần mặc định cache mọi GET vĩnh viễn. Một cache dùng chung có thể trả **dữ liệu cũ** sau khi sản phẩm thay đổi, user đăng xuất/đổi quyền hoặc filter thay đổi. Chọn rõ **phạm vi sống**, **cache key** (URL + query và ngữ cảnh dữ liệu) và **cách refresh/invalidate**; bảo đảm không dùng kết quả của người dùng trước cho phiên khác.

## 6. Refresh có chủ đích, chỉ một request cho nhiều consumer

Một phương án đơn giản cho danh sách cần nút "Làm mới" là giữ một refresh trigger ở service, đặt `shareReplay` ở **sau** `switchMap` để chia sẻ cả pipeline HTTP. Mỗi lần refresh khi có consumer sẽ phát một request mới, dù có nhiều nơi đăng ký.

```ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Subject, shareReplay, startWith, switchMap } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProductStore {
  private readonly http = inject(HttpClient);
  private readonly refresh$ = new Subject<void>();

  readonly products$ = this.refresh$.pipe(
    startWith(undefined),
    switchMap(() => this.http.get<Product[]>('/api/products')),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  refresh(): void {
    this.refresh$.next();
  }
}
```

`startWith` phát một yêu cầu tải ban đầu khi pipeline có subscriber. `refresh()` phát tín hiệu tải lại. Nếu refresh xảy ra khi một request đang chờ, `switchMap` hủy subscription request cũ và bắt đầu request mới. Với HTTP đã được gửi, việc hủy ở client **không đảm bảo** server chưa nhận hoặc chưa xử lý request cũ.

Cần hiểu giới hạn: `refresh$` là `Subject` không lưu lịch sử; nếu không có consumer đang subscribe thì trigger refresh có thể không được quan sát. Khi consumer subscribe về sau, `startWith` vẫn khởi tạo lần tải phù hợp. Trong ứng dụng cần lưu trạng thái reload, cache theo phiên hoặc retry riêng, thiết kế store rõ ràng hơn.

Một lựa chọn khác là dùng cache map theo khóa. Tuy nhiên, cache key không thể chỉ là đường dẫn nếu query param, tenant, ngôn ngữ hoặc quyền truy cập khác nhau. Cũng cần chính sách xóa cache khi có cập nhật dữ liệu để không phát lại dữ liệu lỗi thời.

## 7. Chuyển đổi `Signal → Observable → Signal`: tìm chỗ nhân bản pipeline

`toObservable(signal)` chuyển các thay đổi của Signal thành một RxJS Observable; `toSignal(observable)` subscribe để đọc kết quả Observable như một Signal. **Một lần chuyển đổi tự nó không chắc tạo HTTP trùng**. Trùng thường xuất hiện khi ta nhân đôi các nhánh `switchMap` dẫn tới API, hoặc mỗi lần chuyển đổi sang Signal tạo thêm subscription vào nguồn cold.

Service tìm kiếm trong ví dụ có thể viết như sau. `HttpParams` xử lý việc mã hóa query; gọi `search` sẽ trả về một Observable HTTP cold:

```ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    const params = new HttpParams().set('q', query);
    return this.http.get<Product[]>('/api/products/search', { params });
  }
}
```

Ví dụ component tìm kiếm dưới đây có hai nhánh HTTP độc lập:

```ts
import { Component, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { switchMap } from 'rxjs';

@Component({
  selector: 'app-search-bad',
  standalone: true,
  template: '',
})
export class SearchBadComponent {
  private readonly api = inject(SearchApi);

  readonly query = signal('angular');
  readonly query$ = toObservable(this.query);

  // Hai switchMap duoc subscribe rieng => moi tu khoa co the tao 2 HTTP.
  readonly list = toSignal(
    this.query$.pipe(switchMap(q => this.api.search(q))),
    { initialValue: [] as Product[] },
  );

  readonly stats = toSignal(
    this.query$.pipe(switchMap(q => this.api.search(q))),
    { initialValue: [] as Product[] },
  );
}
```

Cách tổ chức tốt hơn là một pipeline tìm kiếm, một Signal kết quả và nhiều derived Signal:

```ts
import { Component, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  of,
  shareReplay,
  switchMap,
} from 'rxjs';

@Component({
  selector: 'app-search-good',
  standalone: true,
  template: `
    <input
      [value]="query()"
      (input)="setQuery($any($event.target).value)"
      aria-label="Tìm sản phẩm"
    />
    <p>Đã tìm thấy {{ count() }} sản phẩm</p>
  `,
})
export class SearchGoodComponent {
  private readonly api = inject(SearchApi);

  readonly query = signal('');
  readonly query$ = toObservable(this.query);

  readonly results$ = this.query$.pipe(
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(q =>
      q.trim()
        ? this.api.search(q).pipe(
            catchError(() => of([] as Product[])),
          )
        : of([] as Product[]),
    ),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  readonly results = toSignal(this.results$, {
    initialValue: [] as Product[],
  });

  readonly count = computed(() => this.results().length);

  setQuery(value: string): void {
    this.query.set(value);
  }
}
```

`SearchApi` ở trên chỉ thực hiện một request cho **mỗi subscription**; vì vậy hai nhánh `switchMap` độc lập trong `SearchBadComponent` vẫn có thể tạo hai request giống nhau dù dùng cùng service.

Ý nghĩa các toán tử:

- `debounceTime(250)` gom các cập nhật gần nhau khi người dùng đang gõ để tránh gọi quá nhiều request.
- `distinctUntilChanged()` bỏ qua từ khóa liên tiếp giống hệt theo `===`.
- `switchMap` chuyển sang request mới và unsubscribe request cũ nếu query thay đổi.
- `shareReplay` đặt **sau `switchMap`** để mọi consumer cùng chia sẻ luồng kết quả.
- `toSignal` được tạo **một lần**; `computed` phía sau chỉ đọc trạng thái đó.

Trong ví dụ tối giản, `catchError(() => of([]))` đổi lỗi thành danh sách rỗng để luồng tìm kiếm tiếp tục. Mã sản phẩm nên lưu trạng thái error/loading riêng, vì "không tìm thấy" và "HTTP thất bại" là hai tình huống khác nhau.

`toObservable` phát giá trị theo cơ chế ổn định/effect của Signals; nhiều lần `query.set` liên tiếp trong cùng một lượt đồng bộ có thể được gộp trước khi Observable phát giá trị. Đừng dựa vào giả định một lần `set` luôn tương ứng đúng một HTTP.

## 8. Quy trình chẩn đoán bằng Network và subscription log

Khi thấy nhiều dòng API giống nhau trong browser:

1. **Lọc đúng endpoint** trong DevTools Network; xem method, URL hoàn chỉnh, query, request body, status, Timing và Initiator. Bật Preserve log nếu cần quan sát chuyển route.
2. **Phân loại:** Các request là hai GET thật, một `OPTIONS` CORS preflight cộng một GET, một request bị `canceled` do `switchMap`, retry do interceptor/`retry`, polling theo chu kỳ hay refresh do tương tác?
3. **Đếm consumer:** Tìm các `AsyncPipe`, các `subscribe` thủ công, lần gọi `toSignal`, nơi gọi lại factory HTTP và component/provider cùng tạo nhiều instance.
4. **Lần theo pipeline:** Kiểm tra `shareReplay` có nằm trên **đúng một Observable instance** và ở **sau phần thực hiện HTTP** không; kiểm tra `switchMap` có bị nhân đôi trong các nhánh downstream.
5. **Đối chiếu với request thật:** Log subscription ở ranh giới HTTP và viết test `HttpTestingController` để khẳng định số request phát sinh. Dùng test để tránh phụ thuộc vào behavior của browser cache.

Ví dụ dùng `defer` để đếm subscription ở phía nguồn HTTP khi đang chẩn đoán:

```ts
import { defer, shareReplay } from 'rxjs';

// Trong service; bo log khi hoan thanh dieu tra.
readonly products$ = defer(() => {
  console.count('Subscribe HTTP /api/products');
  return this.http.get<Product[]>('/api/products');
}).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Đặt log `defer` **trước** `shareReplay` cho biết số lần nguồn HTTP được subscribe qua shared pipeline, kể cả request bị hủy trước response. Nếu đặt `tap` phía **sau** `shareReplay` thì mỗi consumer có thể nhận response một lần và log bị đếm thành nhiều, dù thực tế chỉ có một request upstream.

### Bảng nhận diện nhanh

| Quan sát | Nguyên nhân khả dĩ | Cách xác nhận |
| --- | --- | --- |
| Hai GET gần đồng thời, cùng URL, cùng component | Hai `AsyncPipe` hoặc hai `toSignal` | Đếm subscription và xem nơi khởi tạo |
| Cứ sau mỗi vòng render lại thấy HTTP bị hủy/gửi mới | Template gọi hàm tạo Observable | Gỡ lời gọi factory ra khỏi template |
| Có `shareReplay` nhưng vẫn hai GET | Hai instance Observable/cache độc lập | Kiểm tra vị trí gọi hàm và provider scope |
| Một GET `canceled`, một GET hoàn tất sau khi nhập từ khóa mới | `switchMap` đổi query | So sánh query/timestamp và ý định UX |
| Hai request cùng URL nhưng cách nhau đúng khoảng retry | `retry` hoặc retry interceptor | Xem policy retry/call stack |
| Có OPTIONS rồi GET | CORS preflight | Không tính OPTIONS như GET bị gửi trùng |
| Hai action `load` vào NgRx effect | Hai nơi dispatch hoặc route lifecycle | Quan sát action log và số request trong effect |
| Một lần subscribe mới không có HTTP, dữ liệu vẫn hiện | `shareReplay` đang replay cache đã hoàn tất | Kiểm tra TTL/refresh và độ mới dữ liệu |

Không kết luận ngay chỉ từ số dòng Network: browser cache, service worker, SSR/hydration, interceptor, thư viện giám sát hoặc proxy cũng có thể ảnh hưởng bức tranh quan sát được. Nếu cần phân biệt mức ứng dụng và server, đối chiếu cả log backend/correlation ID.

## 9. Kiểm thử số request thật bằng `HttpTestingController`

Để xác minh độ trùng lặp, đừng chỉ assert hai widget đều nhận dữ liệu. Cả hai có thể nhận đúng nhưng đã tốn **hai** HTTP. `HttpTestingController` cho phép kiểm tra chính xác có bao nhiêu request đã được Angular gửi tới test backend.

Ví dụ độc lập với component, sử dụng Angular API provider hiện đại:

```ts
// duplicate-http.spec.ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { shareReplay } from 'rxjs';

interface Product {
  id: number;
  name: string;
}

describe('HTTP duplication', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('tao 2 HTTP neu cung cold Observable co 2 subscribers', () => {
    const products$ = http.get<Product[]>('/api/products');
    const first = jasmine.createSpy('first');
    const second = jasmine.createSpy('second');

    const sub1 = products$.subscribe(first);
    const sub2 = products$.subscribe(second);

    const pending = httpMock.match('/api/products');
    expect(pending.length).toBe(2);

    pending.forEach(req => {
      expect(req.request.method).toBe('GET');
      req.flush([{ id: 1, name: 'Sach' }]);
    });

    expect(first).toHaveBeenCalledTimes(1);
    expect(second).toHaveBeenCalledTimes(1);

    sub1.unsubscribe();
    sub2.unsubscribe();
  });

  it('chi tao 1 HTTP khi 2 subscribers dung chung shareReplay', () => {
    const products$ = http.get<Product[]>('/api/products').pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
    const first = jasmine.createSpy('first');
    const second = jasmine.createSpy('second');

    const sub1 = products$.subscribe(first);
    const sub2 = products$.subscribe(second);

    // expectOne se fail neu co 0 hoac > 1 request trung URL.
    const req = httpMock.expectOne('/api/products');
    expect(req.request.method).toBe('GET');
    req.flush([{ id: 1, name: 'Sach' }]);

    expect(first).toHaveBeenCalledTimes(1);
    expect(second).toHaveBeenCalledTimes(1);

    // Nguon HTTP da complete; subscriber den sau nhan cache.
    const third = jasmine.createSpy('third');
    const sub3 = products$.subscribe(third);

    expect(third).toHaveBeenCalledTimes(1);
    httpMock.expectNone('/api/products');

    sub1.unsubscribe();
    sub2.unsubscribe();
    sub3.unsubscribe();
  });
});
```

Lưu ý:

- `provideHttpClient()` phải được khai báo trước `provideHttpClientTesting()` trong providers.
- `httpMock.match(url)` trả toàn bộ request khớp; khi kiểm tra trường hợp **cố ý tái hiện hai HTTP**, có thể assert `length === 2` rồi `flush` cả hai.
- `httpMock.expectOne(url)` là test chống hồi quy gọn: sẽ fail nếu không có hoặc có hơn một request đang chờ với tiêu chí đó.
- `httpMock.verify()` đảm bảo không còn request chưa xử lý khi test kết thúc.
- Test dedup chia sẻ cùng một Observable instance; nếu mỗi consumer gọi một phương thức `list()` tạo pipeline riêng, test phải dựng theo đúng cách đó mới tái hiện lỗi.

Có thể mở rộng test cho `toSignal` bằng cách tạo hai `toSignal` trong `TestBed.runInInjectionContext` rồi dùng `httpMock.match`. Trong thực tế, không cần kiểm tra mọi phiên bản conversion nếu test ở tầng tạo subscription đã bảo vệ đúng ranh giới.

## 10. Nhiều consumer trong NgRx không đồng nghĩa nhiều HTTP

Với NgRx, nhiều component cùng `store.select(selector)` thường chỉ đọc state từ store; **đọc selector không tự gọi HTTP**. Trùng request thường đến từ cách kích hoạt action/effect:

```ts
// Component A
store.dispatch(ProductsPageActions.load());

// Component B khoi tao cung luc
store.dispatch(ProductsPageActions.load());
```

Nếu effect nghe `load` và gọi API cho mỗi action, bạn có thể thấy hai lượt HTTP. Toán tử flattening ảnh hưởng hành vi nhưng không tự thay thế quy tắc "đã tải/đang tải":

- `mergeMap` cho phép các request chạy song song, nên hai action load có thể tạo hai request đồng thời.
- `concatMap` xếp các request nối tiếp, vẫn là hai request nếu có hai action.
- `switchMap` hủy subscription request trước để chỉ giữ kết quả mới, nhưng browser có thể đã gửi cả hai.
- `exhaustMap` bỏ qua action mới **khi request cũ còn đang chạy**; action load sau khi hoàn tất vẫn có thể tải lại.

Để giảm load trùng, đặt một đầu mối quyết định lúc nào cần dispatch, theo dõi trạng thái `loading/loaded`, hoặc guard ở effect dựa trên state; dành action refresh rõ ràng khi dữ liệu phải tải mới. Quy tắc tương tự áp dụng cho shared service: cache không phải lý do để mãi trả dữ liệu cũ.

## 11. Tránh sửa sai triệu chứng

Ba cách làm dễ gây hệ quả ngoài ý muốn:

**(1) Chỉ thêm `distinctUntilChanged()` vào sau HTTP:**

```ts
this.http.get<Product[]>('/api/products').pipe(
  distinctUntilChanged(),
);
```

Toán tử này so sánh **response được emit trong một subscription**; HTTP GET thông thường phát một response rồi complete. Nó không hợp nhất hai HTTP subscribe độc lập.

**(2) Cứ thêm `shareReplay` vào từng call site:** Khi hai nơi đều gọi một hàm factory và mỗi nơi có `shareReplay` của riêng mình, vẫn còn hai nguồn HTTP. Chia sẻ cần đặt ở một pipeline chung trước khi rẽ nhánh.

**(3) Dùng `shareReplay` làm cache vô hạn cho mọi URL:** Request có thể biến mất khỏi Network nhưng UI hiển thị giá trị cũ sau mutation, đổi quyền truy cập hoặc refresh nghiệp vụ. Cần phân biệt mục tiêu **chia sẻ request đang chạy** với **lưu cache lâu dài**, và xác định thời điểm hủy/refresh.

Tương tự, thêm `takeUntilDestroyed` đúng chỗ giúp ngăn leak từ subscription thủ công khi component bị hủy; nó không tự động giảm số request khi **nhiều** consumer còn sống vẫn subscribe vào HTTP cold.

## 12. Bài thực hành chẩn đoán

Một trang danh sách có một `ProductApi.list()` trả về `http.get('/api/products')` cold. Ba vùng UI cần số lượng và danh sách sản phẩm. Có các đoạn code sau:

**Ca A — hai nơi cùng dùng một cold Observable:**

```ts
readonly products$ = this.api.list();
// Template su dung products$ | async tai hai vi tri rieng.
```

**Ca B — hai nơi cùng dùng pipeline chia sẻ:**

```ts
readonly products$ = this.api.list().pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
// Template su dung products$ | async tai hai vi tri rieng.
```

**Ca C — mỗi nơi tự tạo pipeline chia sẻ:**

```ts
// Widget A
readonly products$ = this.api.list().pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

// Widget B
readonly products$ = this.api.list().pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

**Ca D — một Signal kết quả:**

```ts
readonly products = toSignal(this.api.list(), {
  initialValue: [] as Product[],
});
readonly count = computed(() => this.products().length);
// Template doc products() va count() nhieu lan.
```

Giả sử mọi consumer cùng khởi tạo một lần, URL giống nhau, không có browser cache/retry, request thành công và không refresh. Hãy dự đoán **số lần Angular thực hiện HTTP** cho từng ca; giải thích vì sao `shareReplay` ở ca C không đủ. Sau đó viết test `HttpTestingController` để bảo vệ ca B hoặc D khỏi hồi quy.

### Đáp án tự đối chiếu

| Ca | Số HTTP dự kiến | Giải thích |
| --- | ---: | --- |
| A | 2 | Hai `AsyncPipe` tạo hai subscription vào HTTP cold. |
| B | 1 | Hai subscription chia sẻ cùng một instance `shareReplay`. |
| C | 2 | Hai widget tạo hai pipeline chia sẻ riêng, mỗi pipeline một HTTP. |
| D | 1 | Một `toSignal` subscribe một lần; nhiều lần đọc Signal không tạo HTTP. |

**Nâng cao:** Người dùng nhập liên tiếp `a`, `an`, `ang` vào ô tìm kiếm. Xem Network có request nào `canceled`. Bổ sung `debounceTime`, `distinctUntilChanged` và `switchMap`; dùng test giả lập thời gian để kiểm tra **request nào thực sự được phát**, **request nào bị hủy**, và **kết quả cuối cùng**. Đừng gộp mọi dòng `canceled` vào nhóm "trùng request" khi chưa kiểm tra ý nghĩa của các query.

## 13. Checklist khi code review

- [ ] Observable HTTP được tạo ở một nơi rõ ràng, tránh dựng lại trong template hoặc các getter trả Observable mới.
- [ ] Xác định số subscription tới HTTP cold, kể cả từ `AsyncPipe`, `toSignal` và `subscribe` thủ công.
- [ ] Nếu nhiều consumer cần cùng kết quả, họ dùng **cùng Observable instance** đã multicast hoặc một Signal/store chung.
- [ ] `shareReplay` được đặt sau nguồn HTTP/`switchMap` cần chia sẻ, với cache scope và refresh có chủ đích.
- [ ] Mỗi pipeline tìm kiếm xử lý query trùng, gõ nhanh và hủy request cũ theo đúng UX.
- [ ] Phân biệt duplicate thật với CORS OPTIONS, retry, polling, route reload và request bị hủy.
- [ ] Test `HttpTestingController.expectOne` hoặc `match` khóa được **số request**, không chỉ giá trị kết quả.
- [ ] NgRx action load được điều phối rõ ràng; nhiều selector không bị đánh đồng với nhiều HTTP.

## Kết luận

HTTP trùng trong Angular Reactive Programming thường xuất hiện vì **một Observable cold có nhiều subscription** hoặc có **nhiều pipeline HTTP tương đương được tạo ra riêng rẽ**. Để tìm nguyên nhân, lần theo ranh giới từ consumer tới `HttpClient`, kiểm tra số subscription thực và phân loại đúng hành vi Network. Để sửa, tái sử dụng một pipeline `shareReplay` đúng phạm vi hoặc một Signal/store kết quả duy nhất, đồng thời thiết kế refresh và cache phù hợp. Cuối cùng, dùng `HttpTestingController` kiểm tra **số request thật** để ngăn lỗi tái diễn.

**Tài liệu tham khảo chính thức:**

- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Test requests](https://angular.dev/guide/http/testing)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [NgRx — Effects](https://ngrx.io/guide/effects)

