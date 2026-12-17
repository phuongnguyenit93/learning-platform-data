# Kiểm thử chuyển route nhanh và dữ liệu đến không đúng thứ tự

> **Chương:** Router và sự kiện  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một lỗi khó tái hiện ở ứng dụng Angular là **race condition khi người dùng chuyển route nhanh**. Chẳng hạn người dùng mở `/products/P-1`, lập tức chuyển sang `/products/P-2`, nhưng HTTP response của P-1 đến sau P-2. Nếu component tự subscribe từng request và gán vào một biến chung, màn hình đang có URL P-2 vẫn có thể hiển thị nội dung P-1. Lỗi tương tự xuất hiện khi đổi `?page=1` sang `?page=2`, khi một request phụ thuộc sâu chưa xong, hoặc khi dữ liệu cache cũ được phát lại trước request mới.

Để kiểm thử đúng, không đủ chỉ assert rằng “cuối cùng giao diện hiển thị P-2”. Cần chứng minh **request cũ bị hủy/không còn ảnh hưởng**, **request mới dùng đúng khóa từ route**, **loading và error thuộc route hiện tại**, và **kết quả về trái thứ tự không ghi đè state**. Bài học này dùng Angular Router, RxJS `switchMap()`, Signals, `HttpTestingController`, các `Subject` điều khiển được và `RouterTestingHarness` để viết những phép kiểm thử có tính quyết định, không phụ thuộc tốc độ mạng hoặc `setTimeout()` ngẫu nhiên.

## 1. Hiểu chính xác lỗi race khi đổi route

Giả sử component hiển thị sản phẩm từ URL `/products/:productId`:

```text
t0  URL = /products/P-1
t1  GET /api/products/P-1 bắt đầu
t2  URL = /products/P-2
t3  GET /api/products/P-2 bắt đầu
t4  Response P-2 hoàn tất: UI hiển thị "Sản phẩm P-2"
t5  Response P-1 hoàn tất muộn: UI bị ghi đè thành "Sản phẩm P-1"
```

```mermaid
sequenceDiagram
    participant User as Người dùng
    participant Router as Router
    participant Comp as Component lỗi
    participant API as HTTP API
    User->>Router: /products/P-1
    Router->>Comp: ID = P-1
    Comp->>API: GET P-1
    User->>Router: /products/P-2
    Router->>Comp: ID = P-2
    Comp->>API: GET P-2
    API-->>Comp: Response P-2
    Note over Comp: Hiển thị P-2
    API-->>Comp: Response P-1 (đến muộn)
    Note over Comp: LỖI: hiển thị P-1 dưới URL P-2
```

Đây không phải vấn đề “HTTP sai dữ liệu”. Mỗi response riêng lẻ có thể hợp lệ; vấn đề là **response không còn thuộc về route đang active**. Người lập trình đã để các request cùng có quyền ghi vào một state mà không kiểm tra tính hiện hành.

### Các tình huống cần phân biệt

| Tình huống | Dấu hiệu | Hành vi mong muốn |
| --- | --- | --- |
| A đang tải, chuyển sang B | A chưa có response | Hủy A nếu có thể; B trở thành nguồn hiện hành |
| B hoàn tất trước A | Response không theo thứ tự bắt đầu | Không cho A ghi đè dữ liệu của B |
| A đã tải xong rồi chuyển B | Còn dữ liệu A trong state | Hiển thị loading B hoặc trạng thái stale có nhãn rõ |
| B lỗi sau khi A đã thành công | A có dữ liệu cache, B thất bại | Không gắn lỗi B vào A hoặc hiện A như B |
| Đổi query param, ID giữ nguyên | Trang/sort đổi | Chỉ những GET thực sự phụ thuộc query mới phải tải lại |
| Hai lần điều hướng rất sát nhau | Có thể có navigation bị hủy hoặc gộp thay đổi | UI phản ánh **route active**; không giả định mọi navigation đều hoàn tất |
| Rời component khi request đang chờ | Owner bị hủy | Dọn subscription; response không cập nhật component đã hủy |

**Mục tiêu kiểm thử** là xác nhận các invariant, không chỉ kiểm tra happy path:

1. Nếu trạng thái được ghi là `success(key = K)`, dữ liệu phải thực sự thuộc `K`.
2. Mỗi lần `routeId` đổi thành khóa khác, subscription thuộc khóa cũ không còn điều khiển UI.
3. Nếu query param không liên quan endpoint A, endpoint A không bị gọi lại chỉ vì query thay đổi.
4. Lỗi của request K không làm kết thúc khả năng tải K mới sau một navigation tiếp theo.
5. Khi không còn owner, request còn chờ không gây cập nhật ngoài vòng đời.

## 2. Anti-pattern: mỗi lần route đổi lại mở một subscribe

Ví dụ sau là nguồn tạo race:

```ts
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { ProductsApi, Product } from './products.api';

@Component({
  selector: 'app-bad-product',
  standalone: true,
  template: '<p>{{ product?.name }}</p>'
})
export class BadProductComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(ProductsApi);
  product: Product | null = null;

  constructor() {
    this.route.paramMap.subscribe(params => {
      const id = params.get('productId');
      if (id === null) return;

      // Inner subscribe không được quản lý bởi subscription ngoài.
      this.api.getProduct(id).subscribe(product => {
        this.product = product; // Request cũ vẫn có thể ghi đè.
      });
    });
  }
}
```

Có hai vấn đề:

- `route.paramMap` phát ID mới không tự hủy `getProduct(oldId).subscribe(...)` đã tạo bên trong callback.
- Ngay cả khi subscription ngoài được dọn khi component bị hủy, những subscription HTTP con đã tạo thủ công không tự động nằm trong cây hủy của subscription ngoài.

Một lỗi khác là chỉ đọc `route.snapshot.paramMap` trong constructor rồi dùng mãi. Khi Router **tái sử dụng component cùng cấu hình route** cho ID mới, constructor có thể không chạy lại, nên dữ liệu không đổi theo URL. Vì vậy việc chỉ kiểm thử tạo component lần đầu không đủ.

## 3. Phương án an toàn: mỗi route ID là một luồng request có thể thay thế

Ta định nghĩa một lớp API không tự subscribe. `HttpClient.get<T>()` trả cold Observable: request thường bắt đầu khi có subscription và bị hủy ở phía client khi unsubscribe trong lúc còn chờ.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceCents: number;
}

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  getProduct(id: string): Observable<Product> {
    return this.http.get<Product>(
      '/api/products/' + encodeURIComponent(id)
    );
  }
}
```

Một union trạng thái giúp UI phân biệt việc chưa có route, đang tải, thành công và lỗi:

```ts
export type ProductLoadState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly key: string }
  | { readonly kind: 'success'; readonly key: string; readonly data: Product }
  | { readonly kind: 'error'; readonly key: string; readonly message: string };

export function parseProductId(value: string | null): string | null {
  // Quy tắc ID của API ví dụ. Backend vẫn phải xác thực quyền.
  return value && /^[A-Za-z0-9_-]{1,64}$/.test(value)
    ? value
    : null;
}
```

### 3.1. Facade kết hợp ActivatedRoute, switchMap và toSignal

```ts
import { Injectable, Signal, computed, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map, of,
  shareReplay, startWith, switchMap
} from 'rxjs';
import { ProductsApi, Product } from './products.api';

@Injectable()
export class ProductRouteFacade {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(ProductsApi);

  private readonly id$ = this.route.paramMap.pipe(
    map(params => parseProductId(params.get('productId'))),
    distinctUntilChanged(),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  readonly routeId: Signal<string | null> = toSignal(this.id$, {
    initialValue: null
  });

  private readonly load$ = this.id$.pipe(
    switchMap(id => {
      if (id === null) {
        return of({
          kind: 'error',
          key: 'invalid-id',
          message: 'Mã sản phẩm không hợp lệ.'
        } as ProductLoadState);
      }

      return this.api.getProduct(id).pipe(
        map(data => ({
          kind: 'success',
          key: id,
          data
        } as ProductLoadState)),
        startWith({
          kind: 'loading',
          key: id
        } as ProductLoadState),
        catchError(() => of({
          kind: 'error',
          key: id,
          message: 'Không tải được sản phẩm.'
        } as ProductLoadState))
      );
    })
  );

  // Một subscription có owner rõ ràng trong injection context.
  readonly state: Signal<ProductLoadState> = toSignal(this.load$, {
    initialValue: { kind: 'idle' } as ProductLoadState
  });

  // Guard phòng trường hợp URL mới đã nhận nhưng state chưa phát kịp.
  readonly view = computed<ProductLoadState>(() => {
    const id = this.routeId();
    if (id === null) {
      return {
        kind: 'error',
        key: 'invalid-id',
        message: 'Mã sản phẩm không hợp lệ.'
      };
    }

    const current = this.state();
    if ('key' in current && current.key === id) return current;
    return { kind: 'loading', key: id };
  });
}
```

**Vai trò từng cơ chế:**

- `distinctUntilChanged()` bỏ hai emission liên tiếp có cùng ID đã chuẩn hóa, tránh GET lặp khi router phát một giá trị không đổi.
- `switchMap()` unsubscribe inner HTTP của ID cũ khi ID mới phát, rồi subscribe HTTP mới. Lần GET cũ không còn quyền phát kết quả vào `load$`.
- `startWith({ kind: 'loading', key: id })` phát trạng thái tải **đúng khóa** ngay lúc đăng ký GET mới.
- `catchError()` ở **bên trong** `switchMap` chuyển lỗi một lần tải thành dữ liệu trạng thái; nguồn route bên ngoài vẫn sống để phục vụ lần chuyển route tiếp theo.
- `toSignal()` được gọi một lần khi facade được tạo. Không tạo Signal mới trong getter/template, vì điều đó có thể tạo thêm subscription HTTP.
- `view()` kiểm tra khóa của state so với route hiện tại; nếu phát hiện lệch, tạm hiển thị loading. Nó là lớp phòng vệ bổ sung, không thay thế hủy request bằng `switchMap`.

```mermaid
sequenceDiagram
    participant R as route.paramMap
    participant S as switchMap
    participant H as HttpClient
    participant V as Signal view
    R->>S: P-1
    S->>H: GET P-1
    S-->>V: loading(P-1)
    R->>S: P-2
    S--xH: unsubscribe GET P-1
    S->>H: GET P-2
    S-->>V: loading(P-2)
    H-->>S: response P-2
    S-->>V: success(P-2)
    Note over V: Không nhận response P-1 đã hủy
```

### 3.2. Component chỉ đọc state, không tự gọi HTTP

```ts
import { Component, inject } from '@angular/core';
import { ProductRouteFacade } from './product-route.facade';

@Component({
  selector: 'app-product-details',
  standalone: true,
  // Facade có phạm vi theo một component; có thể provide tại route
  // thay cho ở đây nếu nhiều widget con phải dùng cùng dữ liệu.
  providers: [ProductRouteFacade],
  template: `
    @let vm = facade.view();
    @switch (vm.kind) {
      @case ('idle') {
        <p>Chưa có dữ liệu sản phẩm.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải {{ vm.key }}...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm.message }}</p>
      }
      @case ('success') {
        <h1>{{ vm.data.name }}</h1>
        <p>Mã sản phẩm: {{ vm.key }}</p>
        <p>Giá: {{ vm.data.priceCents }} xu</p>
      }
    }
  `
})
export class ProductDetailsComponent {
  readonly facade = inject(ProductRouteFacade);
}
```

Component này không có `subscribe()` thủ công. Nó đọc `facade.view()`, vốn chỉ cho hiển thị dữ liệu thành công **khớp ID**. Khi route đổi, việc hủy HTTP thuộc facade và vòng đời của `toSignal()`, không phụ thuộc việc người dùng nhìn thấy component bao lâu.

**Về scope:** Nếu có cả danh sách sản phẩm, breadcrumb và số tồn kho cùng cần kết quả chi tiết, provide facade **một lần tại route hoặc component cha** và cho các con inject cùng instance; không đặt provider riêng ở từng widget nếu mục tiêu là dùng chung HTTP. Việc cùng dùng một class không có nghĩa chắc chắn cùng instance DI.

## 4. Thiết kế chiến lược kiểm thử: quan sát cả request lẫn state

Một test race có ít nhất bốn phần:

1. **Arrange:** Tạo nguồn route điều khiển được, service/facade và backend HTTP giả.
2. **Act 1:** Phát route A, giữ request A đang chờ, **chưa flush**.
3. **Act 2:** Phát route B, xác nhận A bị hủy và B được tạo. Flush B.
4. **Assert:** State cuối thuộc B; không có request thừa; nếu muốn mô phỏng emission A về sau dù nguồn không thực sự hủy được, dùng một Subject riêng để phát sau khi unsubscribed.

### Không dùng delay ngẫu nhiên

```ts
// Test không nên dựa vào “hy vọng trong 200 ms thì A sẽ tới muộn”.
// await new Promise(resolve => setTimeout(resolve, 200));
```

Mạng, máy CI và lịch thực thi của Angular không cố định. `HttpTestingController` cho phép giữ GET ở trạng thái pending tùy ý và trả response đúng lúc ta chọn; `Subject` cho phép điều khiển emission của Observable khác với HTTP. Test có thể chạy nhanh và có thứ tự sự kiện rõ ràng.

| Công cụ | Điều khiển được gì? | Không tự kiểm chứng điều gì? |
| --- | --- | --- |
| `BehaviorSubject<ParamMap>` | Emission route ID/query param theo thứ tự tùy chọn | Không chứng minh Router thật hoạt động chính xác |
| `HttpTestingController.expectOne()` | Số, URL và tham số GET | Không thay thế kiểm thử navigation hay CORS |
| `TestRequest.flush(...)` | Thời điểm và nội dung response HTTP | Không thể dùng để giả lập response của một request đã hủy |
| `TestRequest.cancelled` | HttpClient đã nhận hủy subscription | Không chứng minh backend thực tế dừng xử lý |
| `Subject<T>` giả nguồn API | Phát A sau khi đã unsubscribe để thử isolation | Không tự kiểm chứng khả năng hủy HTTP thật |
| `RouterTestingHarness` | Navigation thật, route reuse và tham số | Test HTTP cần backend giả hoặc API fake riêng |
| `TestBed.tick()` | Flush việc đồng bộ ứng dụng do Angular lên lịch | Không phải đồng hồ ảo của RxJS/fakeAsync |

## 5. Unit test: điều khiển route bằng BehaviorSubject và HTTP bằng HttpTestingController

Trong unit test tập trung vào facade, không nhất thiết phải chạy toàn bộ Router. Ta thay `ActivatedRoute.paramMap` bằng một `BehaviorSubject<ParamMap>` để chủ động phát ID mới; còn GET thật của `HttpClient` được thay bằng testing backend.

### 5.1. Setup cô lập cho mỗi test

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  ActivatedRoute, ParamMap, convertToParamMap
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { ProductRouteFacade } from './product-route.facade';
import { ProductsApi } from './products.api';

describe('ProductRouteFacade - race condition', () => {
  let ids: BehaviorSubject<ParamMap>;
  let facade: ProductRouteFacade;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    ids = new BehaviorSubject<ParamMap>(
      convertToParamMap({ productId: 'P-1' })
    );

    TestBed.configureTestingModule({
      providers: [
        ProductsApi,
        ProductRouteFacade,
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: ActivatedRoute,
          useValue: { paramMap: ids.asObservable() }
        }
      ]
    });

    // Lệnh inject tạo facade và toSignal subscribe vào nguồn route.
    facade = TestBed.inject(ProductRouteFacade);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    // Trước khi kết thúc test, không còn request chưa được xử lý.
    httpMock.verify();
    ids.complete();
  });

  function select(id: string): void {
    ids.next(convertToParamMap({ productId: id }));
  }

  function product(id: string): Product {
    return {
      id,
      name: 'Sản phẩm ' + id,
      priceCents: 100000
    };
  }

  // Các bài test ở phần kế tiếp nằm trong cùng describe này.
});
```

Trật tự provider `provideHttpClient()` rồi `provideHttpClientTesting()` là quan trọng: testing backend cần thay phần backend của HttpClient thông thường. Trong setup này, `BehaviorSubject` phát ID hiện tại **đồng bộ khi subscribe**, và `switchMap` tạo GET ngay khi facade được inject. Vì vậy test có thể gọi `expectOne()` ngay mà không cần chờ thời gian thực.

Nếu thay `BehaviorSubject` bằng signal chuyển qua `toObservable()` hoặc dùng Router thực, emission có thể theo lịch hiệu ứng Angular; khi đó cần đồng bộ bằng phương thức phù hợp (ví dụ `TestBed.tick()`) trước khi khẳng định request đã được tạo.

### 5.2. Test nhanh A → B khi A chưa trả response

```ts
it('hủy A và chỉ hiển thị B', () => {
  const oldRequest = httpMock.expectOne('/api/products/P-1');

  expect(facade.view()).toEqual({
    kind: 'loading',
    key: 'P-1'
  });

  // Route đổi trong khi A đang chờ.
  select('P-2');

  expect(oldRequest.cancelled).toBe(true);
  expect(facade.view()).toEqual({
    kind: 'loading',
    key: 'P-2'
  });

  const newRequest = httpMock.expectOne('/api/products/P-2');
  newRequest.flush(product('P-2'));

  expect(facade.view()).toEqual({
    kind: 'success',
    key: 'P-2',
    data: product('P-2')
  });
});
```

Điểm quan trọng ở test này là **assert `oldRequest.cancelled === true` trước khi flush B**. Nếu chỉ kiểm tra kết quả cuối thuộc B thì code vẫn có thể để A chạy, tiêu tốn tài nguyên và gây lỗi khi A thực sự hoàn thành muộn. Lệnh `expectOne()` cũng bảo đảm không có **hai GET trùng** khớp URL đó tại thời điểm kiểm tra.

**Không gọi `oldRequest.flush(...)` sau khi request đã bị hủy**: testing backend có thể ném lỗi vì request đã canceled. Để cố ý phát một “kết quả A đến muộn”, hãy kiểm thử với Observable giả bằng `Subject` ở phần 6.

### 5.3. Test chuyển A → B → C cực nhanh

```ts
it('hủy tuần tự A và B, chỉ hoàn tất C', () => {
  const requestA = httpMock.expectOne('/api/products/P-1');

  select('P-2');
  expect(requestA.cancelled).toBe(true);
  const requestB = httpMock.expectOne('/api/products/P-2');

  select('P-3');
  expect(requestB.cancelled).toBe(true);
  const requestC = httpMock.expectOne('/api/products/P-3');

  requestC.flush(product('P-3'));

  const state = facade.view();
  expect(state.kind).toBe('success');
  if (state.kind !== 'success') return;
  expect(state.key).toBe('P-3');
  expect(state.data.id).toBe('P-3');
});
```

Test này mô phỏng **ba emission đã được nguồn route phát**. Nếu cả ba lệnh điều hướng thực được yêu cầu trước khi Router ổn định, Router có thể hủy một số navigation trước khi chúng kích hoạt route: test với fake route không mô phỏng hành vi đó. Cần thêm RouterTestingHarness khi muốn kiểm thử semantics điều hướng thật, không chỉ logic hủy Observable.

### 5.4. Test route lặp không phát GET thừa

```ts
it('không GET lại khi productId không đổi', () => {
  const first = httpMock.expectOne('/api/products/P-1');
  first.flush(product('P-1'));

  select('P-1');

  httpMock.expectNone('/api/products/P-1');
  expect(facade.view().kind).toBe('success');
});
```

Vì `distinctUntilChanged()` so sánh ID đã chuẩn hóa, emission trùng không tạo request mới. Nếu nghiệp vụ cần một hành động làm mới với cùng ID, hãy bổ sung request key có revision hoặc lệnh reload rõ ràng; **không bỏ `distinctUntilChanged()` chỉ để làm mới tình cờ khi Router phát lại**.

### 5.5. Test lỗi của A không làm hỏng navigation sang B

```ts
it('lỗi của A không kết thúc luồng route', () => {
  const oldRequest = httpMock.expectOne('/api/products/P-1');
  oldRequest.flush('Service unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  expect(facade.view()).toEqual({
    kind: 'error',
    key: 'P-1',
    message: 'Không tải được sản phẩm.'
  });

  select('P-2');
  expect(facade.view()).toEqual({
    kind: 'loading',
    key: 'P-2'
  });

  httpMock.expectOne('/api/products/P-2')
    .flush(product('P-2'));
  expect(facade.view().kind).toBe('success');
});
```

Nếu `catchError()` đặt bên ngoài toàn bộ luồng ID và trả `of(errorState)`, nguồn ngoài có thể complete sau lần lỗi đầu; khi người dùng chọn B, không còn subscription hoạt động để tải B. Test này phát hiện đúng loại lỗi đó.

## 6. Giả lập phản hồi đến sai thứ tự bằng Subject

Kiểm tra cancellation qua `HttpTestingController` chứng minh HttpClient đã nhận unsubscribe. Nhưng request đã hủy **không nên được flush** qua testing backend. Muốn mô phỏng một nguồn ngoài vẫn cố phát bản ghi A sau khi đã bị ngừng nghe (ví dụ wrapper, WebSocket, Observable tự viết), ta dùng `Subject` làm đầu vào có thể điều khiển.

### 6.1. API fake trả một Subject cho từng ID

```ts
import { Subject } from 'rxjs';
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRoute, ParamMap, convertToParamMap
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';

describe('response sai thứ tự', () => {
  let ids: BehaviorSubject<ParamMap>;
  let facade: ProductRouteFacade;
  let streamA: Subject<Product>;
  let streamB: Subject<Product>;

  beforeEach(() => {
    ids = new BehaviorSubject<ParamMap>(
      convertToParamMap({ productId: 'P-A' })
    );
    streamA = new Subject<Product>();
    streamB = new Subject<Product>();

    TestBed.configureTestingModule({
      providers: [
        ProductRouteFacade,
        {
          provide: ActivatedRoute,
          useValue: { paramMap: ids.asObservable() }
        },
        {
          provide: ProductsApi,
          useValue: {
            getProduct: (id: string) =>
              id === 'P-A'
                ? streamA.asObservable()
                : streamB.asObservable()
          }
        }
      ]
    });
    facade = TestBed.inject(ProductRouteFacade);
  });

  afterEach(() => {
    ids.complete();
    streamA.complete();
    streamB.complete();
  });

  it('phát B trước rồi A, UI vẫn giữ B', () => {
    expect(facade.view()).toEqual({
      kind: 'loading', key: 'P-A'
    });

    ids.next(convertToParamMap({ productId: 'P-B' }));
    expect(facade.view()).toEqual({
      kind: 'loading', key: 'P-B'
    });

    streamB.next({
      id: 'P-B', name: 'Sản phẩm mới', priceCents: 200000
    });
    expect(facade.view().kind).toBe('success');

    // Nguồn A cố phát sau khi B đã hoàn tất:
    // switchMap đã unsubscribe observer của A.
    streamA.next({
      id: 'P-A', name: 'Kết quả cũ', priceCents: 100000
    });

    const vm = facade.view();
    expect(vm.kind).toBe('success');
    if (vm.kind !== 'success') return;
    expect(vm.key).toBe('P-B');
    expect(vm.data.name).toBe('Sản phẩm mới');
  });
});
```

**Cách hiểu kết quả:** `Subject.next()` sau khi subscription đã bị hủy không gửi đến observer đã unsubscribe. Test chứng minh rằng pipeline `switchMap()` không để kết quả cũ ghi đè state. Nó không chứng minh backend HTTP dừng xử lý; điều đó là trách nhiệm của lớp transport và backend.

### 6.2. Một biến thể nguy hiểm: Promise không tự bị hủy

`HttpClient` trả Observable, hủy subscription thường hủy request client. Nhưng `Promise` đã bắt đầu không có cơ chế hủy chung. Nếu chuyển trực tiếp Promise thành một Observable bằng `from(promise)`, `switchMap` vẫn bỏ qua kết quả khi inner đã bị unsubscribe, **nhưng tác vụ Promise thực tế có thể vẫn chạy**.

```ts
import { from, switchMap } from 'rxjs';

const details$ = productId$.pipe(
  switchMap(id => from(fetchSomeDataAsPromise(id)))
);
```

`fetchSomeDataAsPromise` ở đây là hàm giả định. Nếu nguồn thực sử dụng `fetch()`, muốn hủy network thực cần truyền `AbortSignal` qua `AbortController` và nối cleanup hợp lệ. Khi kiểm thử, phân biệt hai điều: **không dùng kết quả cũ** và **thực sự hủy công việc cũ**; chúng không phải một khẳng định giống nhau.

## 7. Query params và route params thay đổi cùng lúc

Một màn hình có thể nhận:

```text
/products/P-1?tab=reviews&page=3
/products/P-2?tab=reviews&page=1
```

Nếu component dùng `combineLatest([route.paramMap, route.queryParamMap])`, mỗi Observable có thể phát riêng. Trong một navigation, UI có thể nhìn thấy tổ hợp trung gian “ID P-2, page 3” trước “ID P-2, page 1”. Đây là điểm quan trọng khi kiểm thử **request thừa và key dữ liệu**.

### 7.1. Kết hợp có chuẩn hóa và key tường minh

```ts
import {
  ActivatedRoute
} from '@angular/router';
import {
  combineLatest, distinctUntilChanged, map
} from 'rxjs';

interface ReviewSelection {
  readonly productId: string | null;
  readonly page: number;
  readonly sort: 'newest' | 'highest';
}

function parsePage(raw: string | null): number {
  if (raw === null || !/^[1-9][0-9]*$/.test(raw)) return 1;
  const parsed = Number(raw);
  return Number.isSafeInteger(parsed) && parsed <= 100
    ? parsed
    : 1;
}

function reviewSelection(route: ActivatedRoute) {
  return combineLatest([
    route.paramMap,
    route.queryParamMap
  ]).pipe(
    map(([params, query]): ReviewSelection => ({
      productId: parseProductId(params.get('productId')),
      page: parsePage(query.get('page')),
      sort: query.get('sort') === 'highest' ? 'highest' : 'newest'
    })),
    distinctUntilChanged((a, b) =>
      a.productId === b.productId &&
      a.page === b.page &&
      a.sort === b.sort
    )
  );
}
```

`distinctUntilChanged()` giảm emission trùng cùng selection, **không** biến hai luồng thành một transaction. Khi thứ tự phát là ID mới rồi query mới, có thể tạo một request trung gian có key hợp lệ về cú pháp nhưng không phải selection cuối của navigation.

### 7.2. Chọn chính sách kiểm thử phù hợp

| Yêu cầu | Chiến lược | Điều cần test |
| --- | --- | --- |
| Chỉ cần UI cuối đúng, GET đọc an toàn | `combineLatest` + `switchMap` + guard key | Không nhận dữ liệu cũ; request trung gian bị hủy |
| Không muốn phát GET trung gian ở navigation | Phát selection thống nhất sau `NavigationEnd` hoặc dùng router state snapshot đã ổn định | Mỗi navigation thành công chỉ có request theo selection cuối |
| Màn hình dùng resolver | Đọc `route.data` theo cấu hình resolver | Navigation có thể chờ resolver; cần test hủy/lỗi resolver |
| Query input nhập liên tục, không phải navigation riêng | Debounce/commit filter trước khi gọi `Router.navigate()` | Không tạo request cho từng phím nếu không mong muốn |

**Không nên dùng `debounceTime(0)` như một bảo đảm cứng rằng mọi lần Router phát đều được gom thành đúng một navigation**. Đây chỉ là scheduling theo thời gian; nếu cần semantics navigation, dùng sự kiện Router và key transaction có chủ đích.

### 7.3. Phép thử khi hai nguồn phát lệch nhịp

```ts
import { convertToParamMap } from '@angular/router';
import { BehaviorSubject } from 'rxjs';

const params$ = new BehaviorSubject(
  convertToParamMap({ productId: 'P-1' })
);
const query$ = new BehaviorSubject(
  convertToParamMap({ page: '3', sort: 'newest' })
);

// Sau khi tạo selection$ từ hai Observable,
// mô phỏng thứ tự phát một navigation bị tách:
params$.next(convertToParamMap({ productId: 'P-2' }));
// Lúc này combineLatest có thể phát (P-2, page=3).
query$.next(convertToParamMap({ page: '1', sort: 'highest' }));
// Lúc này mới có (P-2, page=1, sort=highest).
```

Trong test facade, bắt giữ cả hai request nếu pipeline tạo chúng, assert cái trung gian bị hủy và chỉ dữ liệu cuối được render. Trong integration test yêu cầu “một request trên một navigation”, nên khởi tạo nguồn theo `NavigationEnd` rồi xác nhận chỉ có GET theo URL cuối; không dùng fake BehaviorSubject để suy ra Router thật sẽ phát cùng thứ tự đó.

## 8. Khi có nhiều endpoint phụ thuộc sâu vào route

Một trang đơn hàng yêu cầu tải `GET /orders/:id` trước, sau đó dùng `customerId` từ đơn để tải `GET /customers/:customerId`. Nếu người dùng đổi ID khi request customer của đơn cũ đang chờ, **phải hủy cả nhánh con**, không chỉ HTTP GET order.

```ts
import { switchMap, map, startWith, catchError, of } from 'rxjs';

const orderDetails$ = orderId$.pipe(
  switchMap(id =>
    api.getOrder(id).pipe(
      switchMap(order =>
        api.getCustomer(order.customerId).pipe(
          map(customer => ({
            kind: 'success' as const,
            key: id,
            order,
            customer
          })),
          startWith({
            kind: 'loading-customer' as const,
            key: id
          })
        )
      ),
      startWith({
        kind: 'loading-order' as const,
        key: id
      }),
      catchError(() => of({
        kind: 'error' as const,
        key: id
      }))
    )
  )
);
```

`orderId$`, `api.getOrder()` và `api.getCustomer()` là các nguồn được inject/cấp từ adapter thích hợp. Khi outer `switchMap` nhận ID mới, subscription cũ bị hủy **kể cả lúc đang chờ GET customer**. Nếu dùng nested `subscribe()` thủ công thay vì chuỗi Observables, nhánh customer có thể tồn tại độc lập.

### Test hủy nhánh sâu

```ts
it('hủy customer cũ nếu chuyển đơn sau khi đã lấy order', () => {
  facade.selectOrder('O-1');
  // Flush công việc Signals nếu facade dùng toObservable.
  TestBed.tick();

  httpMock.expectOne('/api/orders/O-1').flush({
    id: 'O-1',
    customerId: 'C-1'
  });
  const customerOld = httpMock.expectOne('/api/customers/C-1');

  facade.selectOrder('O-2');
  TestBed.tick();

  expect(customerOld.cancelled).toBeTrue();
  const orderNew = httpMock.expectOne('/api/orders/O-2');
  orderNew.flush({ id: 'O-2', customerId: 'C-2' });
  httpMock.expectOne('/api/customers/C-2')
    .flush({ id: 'C-2', displayName: 'Khách mới' });

  expect(facade.state().kind).toBe('success');
  expect(facade.state().key).toBe('O-2');
});
```

Đây là **phác thảo test dành cho một facade đơn hàng riêng** (giả định đã có `facade.selectOrder()`, `facade.state()`, `httpMock` và các kiểu response phù hợp); không đặt test này nguyên xi vào suite `ProductRouteFacade` ở phần 5. Mục tiêu kiểm thử là chứng minh request **phụ thuộc sâu** thật sự bị hủy, chứ không chỉ GET đầu tiên.

## 9. Kiểm thử Router thật bằng RouterTestingHarness

Fake `ActivatedRoute` giúp test nhanh và kiểm soát thời điểm phát, nhưng nó không chứng minh:

- `Router.navigateByUrl()` chọn đúng route.
- Cùng component có được tái sử dụng khi chỉ ID đổi không.
- Guard hoặc redirect có hủy navigation không.
- Query parameters, Back/Forward và lịch sử điều hướng có đúng không.

Khi cần những bằng chứng đó, dùng `RouterTestingHarness` với `provideRouter()`. Để không làm test navigation phụ thuộc HTTP, ta tạo một component probe chỉ đọc `ActivatedRoute`:

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  ActivatedRoute, Router, provideRouter
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { TestBed } from '@angular/core/testing';
import { map } from 'rxjs';

@Component({
  standalone: true,
  template: `
    <p data-testid="product-id">{{ id() }}</p>
    <p data-testid="page">{{ page() }}</p>
  `
})
class RouteProbeComponent {
  private readonly route = inject(ActivatedRoute);

  readonly id = toSignal(
    this.route.paramMap.pipe(
      map(p => p.get('productId'))
    ),
    { initialValue: null }
  );

  readonly page = toSignal(
    this.route.queryParamMap.pipe(
      map(q => parsePage(q.get('page')))
    ),
    { initialValue: 1 }
  );
}

describe('RouterTestingHarness - chuyển route', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'products/:productId',
            component: RouteProbeComponent
          }
        ])
      ]
    });
  });

  it('cập nhật ID và page khi chuyển cùng route config', async () => {
    const harness = await RouterTestingHarness.create();

    const first = await harness.navigateByUrl(
      '/products/P-1?page=1',
      RouteProbeComponent
    );
    expect(first.id()).toBe('P-1');
    expect(first.page()).toBe(1);

    const second = await harness.navigateByUrl(
      '/products/P-2?page=3',
      RouteProbeComponent
    );
    expect(second.id()).toBe('P-2');
    expect(second.page()).toBe(3);

    const router = TestBed.inject(Router);
    expect(router.url).toBe('/products/P-2?page=3');
  });
});
```

Test này không tự tạo request HTTP; nó chứng minh Router phát những tham số mong đợi và component đang active đọc đúng ID/page sau điều hướng. Angular thường tái sử dụng component theo cấu hình route khi chỉ tham số thay đổi; việc kiểm tra identity của instance có thể bổ sung nếu chính yêu cầu là route reuse và dự án cấu hình `RouteReuseStrategy` tùy chỉnh.

### Test navigation cạnh tranh

Trong Router thật, hai lệnh điều hướng xảy ra sát nhau có thể dẫn đến **navigation đầu bị hủy**. Không nên viết assertion cứng “cả A và B đều phải chạy HTTP” nếu router chưa từng kích hoạt A. Thay vào đó, kiểm tra:

1. URL cuối đã active là B.
2. Probe/component/facade tương ứng B.
3. Những GET thuộc route A **đã thực sự khởi chạy** thì phải được hủy/không còn khả năng ghi vào UI.
4. Các navigation bị cancel/redirect không làm UI chuyển sang một state success của route chưa active.

Khi mục đích là assert thứ tự sự kiện `NavigationStart`, `NavigationCancel`, `NavigationEnd`, có thể đăng ký `router.events` trong test và ghi loại sự kiện theo ID navigation. Hãy nhớ Router có thể phát nhiều event trung gian; chỉ `NavigationEnd` là tín hiệu điều hướng thành công, còn request HTTP riêng có thể vẫn đang tải sau đó.

## 10. Test tình huống component bị hủy trước khi HTTP về

Ngoài thay ID trong cùng component, một đường điều hướng có thể **rời hẳn màn hình**, hủy component và facade có provider theo component/route. `toSignal()` tự dọn subscription theo injection context sở hữu nó theo mặc định.

Phác thảo test đơn vị với `TestBed.createComponent()`:

```ts
it('hủy GET khi component bị destroy', () => {
  const fixture = TestBed.createComponent(ProductDetailsComponent);
  fixture.detectChanges();

  const pending = httpMock.expectOne('/api/products/P-1');
  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
});
```

Test này cần setup có `ProductDetailsComponent`, `ProductsApi`, `provideHttpClient()`, `provideHttpClientTesting()` và fake `ActivatedRoute` giống phần 5. Vì component khai báo `providers: [ProductRouteFacade]`, destroy component sẽ destroy owner của `toSignal()`. Nếu facade được cung cấp ở **root**, destroy component không nhất thiết hủy request: root service vẫn sống để phục vụ consumer khác. Test phải khớp với **phạm vi DI thực tế**, không mặc định destroy mọi component đều hủy mọi request ứng dụng.

Trong Angular, `takeUntilDestroyed()` là lựa chọn phù hợp để quản lý một subscription thủ công theo `DestroyRef`; `AsyncPipe` quản lý subscription của template; `toSignal()` quản lý subscription của adapter Signal trong owner mặc định. Nhưng **dọn khi destroy** và **hủy request cũ khi params đổi** là hai yêu cầu riêng: vẫn cần `switchMap()` hoặc cơ chế tương đương cho request theo route mới nhất.

## 11. Các kiểm thử dễ cho kết luận sai

| Cách kiểm thử chưa đủ | Vì sao có thể bỏ lọt lỗi | Cách kiểm thử mạnh hơn |
| --- | --- | --- |
| Chỉ test `/products/P-1` khi component tạo lần đầu | Không thấy route reuse hay request lỗi thời | Chuyển P-1 → P-2 khi P-1 đang chờ |
| Chỉ assert `state.id === 'P-2'` sau khi flush B | A vẫn có thể đang chạy và về muộn | Assert `oldRequest.cancelled` và test late emission bằng `Subject` |
| Dùng `setTimeout(100)` cho request A | Phụ thuộc lịch máy/CI | Giữ request bằng `HttpTestingController`, flush có chủ đích |
| Flush request đã canceled | Testing backend có thể không cho flush | Dùng Subject fake cho late result; kiểm HTTP cancellation riêng |
| Test fake ActivatedRoute rồi kết luận Router có navigation semantics đúng | Fake không mô phỏng guard, redirect, reuse | Thêm RouterTestingHarness cho navigation thật |
| Test hai URL gần giống nhưng không kiểm request params | Endpoint có thể dùng query cũ | Assert URL/path và `request.params.get()` |
| Chỉ test response thành công | Lỗi có thể làm complete stream ngoài | Test 503 rồi chọn route mới |
| Chỉ kiểm tra GET đầu tiên bị hủy | Customer/reviews GET con có thể còn sống | Test hủy request phụ thuộc sâu |
| Trông đợi mọi lệnh điều hướng đều kích hoạt route | Router có thể cancel navigation trung gian | Assert navigation cuối và chỉ các route đã active |
| Chỉ so dữ liệu hiển thị sau khi chờ tất cả | Từng có thể hiển thị dữ liệu sai trong loading | Assert trạng thái ở mỗi mốc trước/sau chuyển route |
| Dùng `getRawValue()` hoặc cache không theo route key | State không thuộc route hiện tại | Guard key và tách cache theo ID/query |

### Khi response có key sai dù request URL đúng

Một lỗi thuộc backend hoặc mapping có thể khiến GET P-2 trả payload có `id: 'P-1'`. `switchMap` chỉ bảo đảm request P-2 được chọn; nó **không xác minh payload khớp ID**. Nếu tính toàn vẹn cần thiết, adapter nên validate:

```ts
import { map } from 'rxjs';

const product$ = api.getProduct(id).pipe(
  map(product => {
    if (product.id !== id) {
      throw new Error('Response không khớp ID được yêu cầu.');
    }
    return product;
  })
);
```

Test nên flush một body sai ID và xác nhận UI không render như thành công. Việc guard `view.key` theo **request ID** không thay thế phép kiểm tra payload nếu server có thể trả nội dung sai hợp đồng.

## 12. Áp dụng cho Signals và NgRx Effects

### 12.1. Signals: không tự viết effect mở subscription HTTP

```ts
// Anti-pattern mô tả ý tưởng nguy hiểm:
// effect(() => {
//   const id = routeId();
//   api.getProduct(id).subscribe(p => product.set(p));
// });
```

Mỗi lần `routeId()` thay đổi, effect có thể tạo subscription mới mà không tự hủy subscription trước nếu không viết cleanup hợp lệ. Dù có cleanup, việc điều phối lỗi/loading và thứ tự phản hồi thường dễ hơn qua một pipeline RxJS hoặc `httpResource()` trong một service có vòng đời rõ.

Nếu dùng `httpResource()` với request builder đọc Signal ID, resource sẽ thay/hủy request đang chờ khi dependency đổi. Khi kiểm thử, vẫn nên assert `TestRequest.cancelled` và guard `hasValue()`/`error()` trước khi render; không nhầm việc “resource đang loading” với “đã có dữ liệu mới”.

### 12.2. NgRx: action chuyển route và response phải có key

Với NgRx Router Store (nếu ứng dụng đã cấu hình), route selection có thể trở thành dữ liệu đầu vào cho Effect tải sản phẩm. Dùng `switchMap()` để chỉ nhận kết quả của selection hiện hành:

```ts
// Phác thảo: actions$, api, các action đã được định nghĩa trước.
loadProduct$ = createEffect(() =>
  this.actions$.pipe(
    ofType(productRouteChanged),
    switchMap(({ id }) =>
      this.api.getProduct(id).pipe(
        map(product => productLoaded({ id, product })),
        catchError(() => of(productLoadFailed({ id })))
      )
    )
  )
);
```

Lưu ý mã là **phác thảo** (giả định đã khai báo/import `createEffect`, `ofType` và các action). Reducer cũng nên giữ `requestedId` hoặc `requestKey` để chỉ chấp nhận `productLoaded({ id })` khi ID đó còn là selection hiện hành. Điều này bảo vệ trước những nguồn/Effect khác không tuân theo cùng switchMap, sự kiện lỗi thời hoặc dữ liệu cache được phát sau khi route đổi.

Một test NgRx cần assert không dispatch `productLoaded` của A sau khi action B đã thay thế và response A đến muộn. Có thể dùng RxJS `TestScheduler` hoặc những subject điều khiển được trong fake API; đồng thời test reducer không ghi kết quả sai key vào state hiện hành.

## 13. Bài thực hành: quản lý đơn thuê theo route và bộ lọc

Một trang quản lý đơn thuê có URL:

```text
/rentals/R-101?tab=payments&page=1
/rentals/R-102?tab=payments&page=3
```

Backend minh họa:

- `GET /api/rentals/:rentalId` trả thông tin đơn thuê (có `id`, `customerId` và `totalCents`).
- `GET /api/rentals/:rentalId/payments?page=N` trả một trang thanh toán theo đúng đơn thuê.
- `GET /api/customers/:customerId` trả thông tin người thuê; chỉ gọi được sau khi có response đơn thuê.

Người dùng có thể mở R-101, chuyển nhanh sang R-102 rồi chuyển tab. Đôi lúc response R-101 đến chậm hơn R-102. Một số URL có `page=0` hoặc `page=abc`. Màn hình có thể bị destroy trước khi request hoàn thành.

**Yêu cầu thực hành:**

1. Phân loại path param `rentalId`, query params `tab/page` và dữ liệu HTTP; chuẩn hóa page thành số nguyên dương, tab thành enum hợp lệ.
2. Viết facade tạo luồng tải chi tiết theo ID (không tải lại khi chỉ page đổi) và luồng payments theo ID + tab + page.
3. Dùng `switchMap()` để hủy request theo selection mới; với customer phụ thuộc rental, bảo đảm đổi rental hủy luôn request customer cũ.
4. Công bố trạng thái bằng `toSignal()` hoặc resource; trong `success` lưu `requestKey` rõ ràng để UI không ghép dữ liệu từ hai đơn.
5. Viết test dùng `HttpTestingController` giữ R-101 đang chờ, phát R-102, xác nhận R-101 bị hủy, sau đó flush R-102. Không flush request đã bị canceled.
6. Viết test `Subject` cho trường hợp response cũ cố phát sau response mới; assert UI vẫn hiển thị R-102.
7. Viết test RouterTestingHarness để xác nhận `/rentals/R-102?tab=payments&page=3` sinh đúng params, và Back/Forward hoặc navigation tiếp theo đưa URL về selection cần kiểm tra.
8. Kiểm tra 503 ở một request rồi điều hướng sang ID khác: luồng phải tiếp tục hoạt động; kiểm tra destroy owner khi request còn pending.

**Dữ kiện tự đối chiếu:** R-101 có `customerId = C-1`, R-102 có `customerId = C-2`. Khi R-101 đã tải được nhưng GET C-1 còn chờ, người dùng chọn R-102: GET C-1 phải bị hủy hoặc không còn ảnh hưởng tới view; sau khi R-102 và C-2 hoàn tất, UI chỉ hiện dữ liệu thuộc R-102/C-2. Nếu chỉ `page` đổi từ 1 sang 3 trong cùng R-102, GET chi tiết rental **không** được gọi lại, chỉ GET payments theo page mới. Nếu `page=abc`, policy minh họa chuẩn hóa về 1; không đưa `NaN` vào request.

### Rubric tự kiểm tra

| Tiêu chí | Đạt khi |
| --- | --- |
| Đúng khóa route | Mọi view success khớp ID active |
| Hủy GET cũ | `oldRequest.cancelled === true` khi route B thay A |
| Không race | Late emission A không thay dữ liệu B |
| Đúng dependency | Chỉ endpoint bị ảnh hưởng bởi page/tab phải tải lại |
| Đúng lỗi | Error A không ngăn B tải thành công |
| Đúng lifecycle | Destroy facade theo owner dọn subscription |
| Đúng router | RouterTestingHarness xác nhận URL và param/query mới |
| Test quyết định | Không dựa vào timeout thực để tạo race |

## 14. Checklist trước khi hoàn tất kiểm thử

1. **Có test A → B khi A đang chờ?** Giữ request A, đổi route rồi kiểm `cancelled`.
2. **Có test A → B → C và response sai thứ tự?** Sử dụng Subject hoặc fake nguồn điều khiển được.
3. **Có assert loading/error gắn key?** Tránh render dữ liệu của ID cũ dưới URL mới.
4. **Có test query-only change?** Không tải lại endpoint chỉ phụ thuộc ID.
5. **Có test ID không đổi?** `distinctUntilChanged` hoặc policy dedup tránh request thừa.
6. **Có test HTTP 503 rồi chuyển route?** Nguồn ngoài phải tiếp tục phục vụ lần tải mới.
7. **Có test nested dependency?** Hủy request customer/child khi ID parent đổi.
8. **Có test component destroy?** Phân biệt scope provider component/route/root.
9. **Có phân biệt request đã hủy với response đến muộn?** Dùng `TestRequest.cancelled` cho HTTP; Subject cho late emission giả lập.
10. **Có test Router thật?** Dùng `RouterTestingHarness` cho navigation, reuse, params và query.
11. **Có xét navigation bị hủy?** Không mặc định mọi `navigateByUrl()` đều tạo route active.
12. **Có chuẩn hóa URL trước GET?** Chặn page sai, ID không hợp lệ hoặc params thiếu.
13. **Có kiểm tra response body hợp đồng?** Nếu cần, xác minh product.id đúng request key.
14. **Có bảo đảm không dùng mutation để xử lý GET race?** Hủy GET không thay thế idempotency của POST/PUT/DELETE.
15. **Có cô lập test?** Tạo Subject/TestBed mới mỗi test, verify HTTP outstanding và dọn subscription.

## Kết luận

Kiểm thử chuyển route nhanh trong Angular cần nhìn vào **thứ tự sự kiện và quyền cập nhật state**, không chỉ nội dung response cuối. `switchMap()` giúp hủy nhánh request cũ khi route ID hoặc query mới trở thành nguồn hiện hành; `toSignal()` đưa state có kiểu về UI; guard theo request key ngăn trộn dữ liệu khi Router và HTTP phát lệch nhịp. Với `HttpTestingController`, ta giữ, hủy và flush request một cách quyết định; với `Subject`, ta mô phỏng emission cũ cố đến muộn; với `RouterTestingHarness`, ta kiểm thử navigation thật thay vì suy diễn từ fake route. Một bộ test đầy đủ còn kiểm tra lỗi, request phụ thuộc sâu, query-only changes và vòng đời DI. Những kỹ thuật này giúp ứng dụng `ANGULAR_REACTIVE_PROGRAMMING` ổn định ngay cả khi mạng chậm, người dùng thao tác nhanh và dữ liệu đến không đúng thứ tự.

## Tài liệu tham khảo

- Angular — [Read route state](https://angular.dev/guide/routing/read-route-state): `ActivatedRoute`, `paramMap`, `queryParamMap`.
- Angular — [Router lifecycle and events](https://angular.dev/guide/routing/lifecycle-and-events): navigation thành công, hủy hoặc lỗi.
- Angular — [Router testing](https://angular.dev/guide/routing/testing): `RouterTestingHarness` và kiểm tra navigation.
- Angular — [HTTP client testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne()`, `flush()` và xác nhận request.
- Angular — [RxJS interop with Angular signals](https://angular.dev/ecosystem/rxjs-interop): `toSignal()`, lifecycle và tác động của lịch phát.
- RxJS — [switchMap](https://rxjs.dev/api/operators/switchMap): chuyển emission thành inner Observable và thay thế subscription cũ.
