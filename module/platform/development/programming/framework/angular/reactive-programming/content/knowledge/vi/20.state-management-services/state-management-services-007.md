# Xử lý nhiều component dùng chung dữ liệu mà không gọi nguồn trùng

> **Chương:** Dịch vụ trạng thái  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một trang thương mại có hai component: `ProductListComponent` hiển thị danh sách sản phẩm và `ProductCountComponent` hiển thị số sản phẩm. Cả hai đều cần dữ liệu từ `GET /api/products`. Nếu mỗi component tự gọi HTTP hoặc cùng subscribe vào một **cold Observable** nhưng không chia sẻ subscription, trình duyệt có thể gửi **hai request giống nhau**. Hệ quả là tăng tải backend, phí truyền dữ liệu, thời gian chờ và nguy cơ hai vùng UI hiển thị các snapshot khác thời điểm.

Giải pháp không đơn thuần là “đưa HTTP vào service”. Cần thiết kế rõ **ai sở hữu dữ liệu, instance service sống ở đâu, ai kích hoạt request, request có được chia sẻ hay cache không, và khi nào dữ liệu hết hạn**. Bài này xây một state service với Angular Signals + RxJS, so sánh với `shareReplay()` và NgRx, rồi kiểm thử rằng hai component đọc **cùng dữ liệu với đúng một request**. Chủ đề gắn trực tiếp với phạm vi `ANGULAR_REACTIVE_PROGRAMMING`: kết hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

## 1. Vì sao dùng chung service vẫn có thể gọi HTTP trùng?

Angular `HttpClient.get<T>()` trả về một Observable có tính chất **cold**: mỗi subscription mới thường khiến HttpClient thực hiện một yêu cầu HTTP riêng.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceCents: number;
}

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  getProducts(): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products');
  }
}
```

Ví dụ, nếu hai component đều gọi `api.getProducts()` rồi dùng `AsyncPipe`, chúng tạo **hai Observable/nhánh subscription** khác nhau và sẽ có hai request. Ngay cả khi dùng **cùng một biến Observable cold**, hai subscription độc lập cũng thường tạo hai request:

```ts
const source$ = api.getProducts();

const first = source$.subscribe(products => console.log('A', products));
const second = source$.subscribe(products => console.log('B', products));

// Hai subscription vào HttpClient cold Observable -> hai GET.
// Khi không còn cần nghe, consumer hủy subscription phù hợp.
first.unsubscribe();
second.unsubscribe();
```

Việc service có `providedIn: 'root'` chỉ làm cho các consumer trong **cùng injector gốc** chia sẻ một instance service; nó **không tự biến Observable do service tạo thành nguồn multicast**.

### Ba câu hỏi khác nhau

| Câu hỏi | Cơ chế | Điều cần hiểu |
| --- | --- | --- |
| Hai component có cùng **instance service** không? | Angular Dependency Injection (DI) | Phụ thuộc phạm vi provider |
| Hai subscription có dùng chung **một lần thực hiện nguồn** không? | RxJS multicasting, ví dụ `shareReplay` | Phụ thuộc nơi tạo và giữ observable chia sẻ |
| Dữ liệu đã tải có còn dùng lại ở lần truy cập sau không? | State service, cache, NgRx Store | Phụ thuộc chính sách lưu, làm mới và hủy |

Đó là ba cấp độ khác nhau. Cần xác định chính xác yêu cầu: **không gọi trùng khi hai widget đồng thời hiển thị**, **không gọi lại trong một khoảng TTL**, hay **chỉ gọi lại khi người dùng yêu cầu refresh**. Mỗi mục tiêu có cách thiết kế riêng.

## 2. Phạm vi DI quyết định có thật sự dùng chung state hay không

Giả sử `CatalogStore` giữ state và thao tác HTTP. Nếu mỗi component khai báo `providers: [CatalogStore]`, Angular tạo **mỗi component một instance**, dù cả hai import cùng class.

```ts
// Anti-pattern nếu mục tiêu là chia sẻ cùng một state:
@Component({
  selector: 'app-product-list',
  providers: [CatalogStore],
  template: '...'
})
export class ProductListComponent {}

@Component({
  selector: 'app-product-counter',
  providers: [CatalogStore],
  template: '...'
})
export class ProductCounterComponent {}
```

Hai instance có bộ nhớ và vòng đời khác nhau. Nếu mỗi instance tự khởi tạo một request, hiện tượng gọi nguồn trùng vẫn xảy ra.

| Nơi provide | Phạm vi dùng chung | Khi phù hợp |
| --- | --- | --- |
| `@Injectable({ providedIn: 'root' })` | Các consumer giải quyết cùng token qua injector gốc của ứng dụng | State cần dùng chung toàn ứng dụng |
| Provider ở route/feature | Component thuộc cùng nhánh injector route/feature | State thuộc một màn hình hoặc khu vực |
| Provider ở component cha | Component cha và các component con dùng cùng instance, trừ khi bị override | Hai widget trong cùng dashboard |
| Provider riêng ở mỗi component con | Mỗi con có instance riêng | Mỗi widget cố ý độc lập |

Một cấu trúc thường gặp:

```text
DashboardComponent  [providers: CatalogStore]
  ├── ProductListComponent     inject(CatalogStore)
  └── ProductCounterComponent  inject(CatalogStore)
```

Nếu service chỉ thuộc một dashboard, provide nó **một lần ở cha** thay vì ở từng con. Nếu nhiều route đều cần dữ liệu cùng phiên, có thể đặt `providedIn: 'root'` rồi xác định rõ chính sách cache và reset. Với ứng dụng có đăng nhập, chú ý rằng instance root có thể giữ dữ liệu cho đến khi phiên ứng dụng kết thúc; cần xóa hoặc thay dữ liệu theo người dùng khi đăng xuất/chuyển tài khoản.

**SSR:** Không tạo cache chứa dữ liệu cá nhân trong biến `static` hoặc biến module dùng chung giữa các HTTP request server. Cần giữ state trong phạm vi DI phù hợp với request/render và phân vùng cache theo quyền/tài khoản. Cũng đừng cho rằng “một lần trên server” tự đồng nghĩa “một lần trên browser”: server-side rendering và hydration có thể tạo hai vòng đời khác nhau; muốn tái sử dụng kết quả qua biên này phải dùng cơ chế transfer/cache của Angular phù hợp.

## 3. Cách tiếp cận A: một state service sở hữu subscription

Trong ứng dụng dùng Signals, cách dễ bảo trì là có **một service sở hữu HTTP stream**, chuyển stream thành **một Signal duy nhất** bằng `toSignal()`, rồi công bố những giá trị chỉ đọc cho mọi component. Các component **không tự subscribe HTTP** và cũng không tự tạo `toSignal(http.get(...))`.

### 3.1. Mô hình dữ liệu và trạng thái tải

Ta dùng một danh sách sản phẩm được tìm theo từ khóa. Không dùng `[]` để ngụ ý cả “đang tải” lẫn “server trả về danh sách rỗng”; thay vào đó dùng discriminated union.

```ts
export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceCents: number;
}

export type CatalogState =
  | { readonly status: 'idle' }
  | { readonly status: 'loading'; readonly query: string }
  | {
      readonly status: 'success';
      readonly query: string;
      readonly products: readonly Product[];
    }
  | {
      readonly status: 'error';
      readonly query: string;
      readonly message: string;
    };

interface CatalogRequest {
  readonly query: string;
  readonly revision: number;
}
```

`revision` là một **mã đổi phiên bản cục bộ** cho request: khi người dùng bấm Làm mới nhưng `query` không đổi, tăng `revision` để stream thực hiện một HTTP GET mới. Không gửi `revision` tới server nếu API không yêu cầu.

### 3.2. Cài đặt `CatalogStore`

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, Signal, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith, switchMap } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class CatalogStore {
  private readonly http = inject(HttpClient);

  // Chỉ có một nơi sở hữu tham số truy vấn và cách làm mới.
  private readonly _request = signal<CatalogRequest | null>(null);

  // Chuyển Signal -> Observable đúng một lần trong service.
  private readonly request$ = toObservable(this._request);

  private readonly state$ = this.request$.pipe(
    switchMap(request => {
      if (request === null) {
        return of({ status: 'idle' } as CatalogState);
      }

      return this.http
        .get<readonly Product[]>('/api/products', {
          params: { q: request.query }
        })
        .pipe(
          map(products => ({
            status: 'success',
            query: request.query,
            products
          } as CatalogState)),
          startWith({
            status: 'loading',
            query: request.query
          } as CatalogState),
          catchError(() => of({
            status: 'error',
            query: request.query,
            message: 'Không thể tải danh sách sản phẩm.'
          } as CatalogState))
        );
    })
  );

  // Chỉ một toSignal => chỉ một subscription thuộc quyền sở hữu store.
  readonly state: Signal<CatalogState> = toSignal(this.state$, {
    initialValue: { status: 'idle' } as CatalogState
  });

  // Góc nhìn dẫn xuất; consumer không có setter.
  readonly products = computed<readonly Product[]>(() => {
    const current = this.state();
    return current.status === 'success' ? current.products : [];
  });

  readonly productCount = computed(() => this.products().length);

  search(text: string): void {
    const query = text.trim();
    this._request.update(previous => {
      if (!query) return null; // Không tìm khi query rỗng.
      if (previous?.query === query) return previous;
      return { query, revision: 0 };
    });
  }

  reload(): void {
    this._request.update(previous =>
      previous === null
        ? null
        : { ...previous, revision: previous.revision + 1 }
    );
  }

  reset(): void {
    this._request.set(null);
  }
}
```

Luồng dữ liệu:

```mermaid
flowchart LR
    A[ProductList: search hoặc reload] --> B[CatalogStore._request Signal]
    B --> C[toObservable: một lần]
    C --> D[switchMap: HTTP GET]
    D --> E[toSignal: một subscription]
    E --> F[CatalogStore.state]
    F --> G[ProductList đọc state và products]
    F --> H[ProductCounter đọc state và productCount]
```

**Vì sao ví dụ này không gọi nguồn trùng?**

1. Hai component inject **cùng instance `CatalogStore`** qua root injector.
2. `toObservable(this._request)` và `toSignal(this.state$)` được khởi tạo **một lần khi service được tạo**, không phải mỗi lần một component render.
3. `toSignal` có một subscription vào `state$`. Mỗi thay đổi query chỉ đi qua một `switchMap`; do đó khi GET được phát, service có **một request đang hoạt động** tương ứng với query mới nhất.
4. `productCount` được tính từ state đã tải, không có request riêng để lấy count. Tuy nhiên trong khi `state.status !== 'success'`, `productCount() === 0` chỉ là giá trị phụ trợ, **không đồng nghĩa server đã trả 0 sản phẩm**.

**Hủy yêu cầu cũ:** Nếu query A đang tải rồi người dùng tìm query B, `switchMap` unsubscribe request A và thay bằng B. Với Angular `HttpClient`, unsubscribe thường hủy yêu cầu còn chờ. Backend vẫn có thể đã nhận request A, nhưng kết quả A không còn được dùng để cập nhật store cho query B.

**Thời điểm phát:** `toObservable` dùng cơ chế theo dõi Signal của Angular; các cập nhật liên tiếp trước khi Signal ổn định có thể được gộp. Vì thế, nếu gọi `search('a')` rồi ngay lập tức `search('angular')` trước khi Angular đồng bộ, có thể chỉ sinh request cho `angular`. Điều này phù hợp cho tìm kiếm; không sử dụng luồng này làm nhật ký bắt buộc lưu từng thao tác.

**Xử lý lỗi:** `catchError` được đặt bên trong `switchMap`. Lỗi của một HTTP request trở thành một nhánh `error`, còn stream ngoài vẫn có thể phục vụ lần tìm mới. Nếu đặt `catchError` ngoài `switchMap` và nguồn ngoài complete sau lỗi, những thay đổi query sau đó có thể không còn được xử lý như mong muốn.

## 4. Hai component tiêu thụ cùng một state service

Component danh sách hiển thị trạng thái chính xác:

```ts
import { Component, inject } from '@angular/core';
import { CatalogStore } from './catalog.store';

@Component({
  selector: 'app-product-list',
  standalone: true,
  template: `
    <label for="product-query">Từ khóa</label>
    <input id="product-query" #term type="search" />
    <button type="button" (click)="store.search(term.value)">
      Tìm sản phẩm
    </button>

    @let vm = store.state();
    @switch (vm.status) {
      @case ('idle') {
        <p>Nhập từ khóa để bắt đầu.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải sản phẩm...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm.message }}</p>
        <button type="button" (click)="store.reload()">Thử lại</button>
      }
      @case ('success') {
        @for (product of vm.products; track product.id) {
          <p>{{ product.name }}</p>
        } @empty {
          <p>Server trả về danh sách trống.</p>
        }
        <button type="button" (click)="store.reload()">
          Làm mới
        </button>
      }
    }
  `
})
export class ProductListComponent {
  readonly store = inject(CatalogStore);
}
```

Component đếm dùng lại service **mà không gọi HTTP**:

```ts
import { Component, inject } from '@angular/core';
import { CatalogStore } from './catalog.store';

@Component({
  selector: 'app-product-count',
  standalone: true,
  template: `
    @let status = store.state().status;
    @if (status === 'success') {
      <p>{{ store.productCount() }} sản phẩm trong kết quả.</p>
    } @else if (status === 'loading') {
      <p role="status">Đang tính số sản phẩm...</p>
    } @else if (status === 'error') {
      <p>Không có số liệu đáng tin cậy.</p>
    } @else {
      <p>Chưa tìm kiếm.</p>
    }
  `
})
export class ProductCountComponent {
  readonly store = inject(CatalogStore);
}
```

Khi hai component nằm trong cùng ứng dụng và không tự override provider `CatalogStore`, `inject(CatalogStore)` trả cùng instance. Mỗi lần Angular render template, chỉ có **đọc Signal**, không thêm subscription HttpClient.

**Lưu ý về bộ đếm:** `productCount()` ở đây là số sản phẩm có trong **response đã tải**. Nếu API phân trang và chỉ trả 20 sản phẩm cho một trang, đây là số bản ghi của trang, **không phải tổng số toàn bộ kết quả**. Tổng server phải lấy từ metadata (header `X-Total-Count` hoặc trường `total` trong body) và được mô hình hóa như một dữ kiện nguồn khác.

### Nếu chỉ muốn chia sẻ trong một dashboard

Thay vì `providedIn: 'root'`, có thể bỏ cấu hình root và khai báo `providers: [CatalogStore]` ở component cha:

```ts
import { Component } from '@angular/core';
import { ProductListComponent } from './product-list.component';
import { ProductCountComponent } from './product-count.component';
import { CatalogStore } from './catalog.store';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [ProductListComponent, ProductCountComponent],
  providers: [CatalogStore],
  template: `
    <app-product-list />
    <app-product-count />
  `
})
export class DashboardComponent {}
```

Trong trường hợp này, nên định nghĩa `@Injectable()` cho `CatalogStore` (không cung cấp ở root) để service chỉ tồn tại trong injector của dashboard. Hai component con vẫn chia sẻ một instance. Nếu nhiều dashboard xuất hiện cùng lúc, chúng sẽ có state độc lập; đó là sự cô lập có chủ đích, không nhất thiết là bug.

## 5. Cách tiếp cận B: multicast và cache một HTTP Observable bằng `shareReplay()`

Không phải ứng dụng nào cũng cần một Signal store. Nếu UI đã dùng RxJS + `AsyncPipe`, có thể để service trả một Observable chia sẻ. Điều kiện là **phải tạo và giữ cùng một Observable đã gắn `shareReplay`**, chứ không tạo nó mới ở mỗi lời gọi getter.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class SharedProductsApi {
  private readonly http = inject(HttpClient);
  private cached$?: Observable<readonly Product[]>;

  getProducts(): Observable<readonly Product[]> {
    return this.cached$ ??= this.http
      .get<readonly Product[]>('/api/products')
      .pipe(
        shareReplay({ bufferSize: 1, refCount: true })
      );
  }

  invalidate(): void {
    // Lần gọi getProducts() tiếp theo tạo Observable/GET mới.
    this.cached$ = undefined;
  }
}
```

Hai component cùng gọi `sharedApi.getProducts()` sẽ nhận **cùng một đối tượng Observable đã được lưu**, nên những subscription đồng thời chia sẻ một lần thực hiện nguồn. Với HTTP GET thông thường, khi response hoàn tất, `shareReplay({ bufferSize: 1, refCount: true })` có thể phát lại giá trị cuối cho subscriber tới sau mà không mở GET mới, miễn Observable được cache vẫn còn được tham chiếu.

### Ý nghĩa của các option

| Option | Tác dụng | Chú ý |
| --- | --- | --- |
| `bufferSize: 1` | Giữ lại tối đa một emission để replay | Không phải một cache nhiều key |
| `refCount: true` | Khi không còn subscriber, có thể unsubscribe nguồn đang chạy | Không có nghĩa “hết subscriber thì luôn xóa cache sau HTTP hoàn tất” |
| Giữ `cached$` trong service | Các lời gọi sử dụng cùng shared Observable | Phạm vi cache gắn với instance service |
| `invalidate()` | Bỏ reference để lời gọi sau tạo nguồn mới | **Không** tự cập nhật các subscription cũ đang giữ Observable trước đó |

**Bẫy quan trọng:** `shareReplay` không phải TTL/LRU và không bảo đảm dữ liệu luôn mới. Với nguồn HTTP hoàn tất, giá trị được replay có thể tồn tại lâu cho tới khi service giải phóng hoặc chủ động invalidate cache. Khi request còn chờ mà không còn subscriber, `refCount: true` có thể làm HttpClient unsubscribe/hủy request. Nếu một component vừa hủy theo route và một component khác subscribe muộn, tùy thời điểm có thể có một request khác được tạo; cần xác định hành vi đó có phù hợp yêu cầu hay không.

### Anti-pattern: đặt `shareReplay` bên trong method nhưng không lưu nó

```ts
@Injectable({ providedIn: 'root' })
export class StillDuplicateApi {
  private readonly http = inject(HttpClient);

  getProducts() {
    return this.http.get<readonly Product[]>('/api/products').pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );
  }
}
```

Mỗi lần gọi `getProducts()` lại tạo **một Observable riêng** và một nhóm chia sẻ riêng. Hai component cùng gọi method này vẫn có thể phát hai GET. Hãy cache **Observable được share**, không chỉ đặt operator.

### Có cần `BehaviorSubject` không?

`BehaviorSubject<T>` hữu ích khi service cần công bố một **giá trị hiện tại có thể được chủ sở hữu cập nhật**, nhưng bản thân nó không tự hợp nhất các subscription vào HTTP. Nếu mỗi component gọi `refresh()` và mỗi lần service lại `http.get(...).subscribe(subject.next)`, vẫn có thể có hai request. Ngoài ra, nếu giữ `BehaviorSubject`, phải quản lý cẩn thận ai được gọi `next()`, loading/error, hủy request và vòng đời.

Vì vậy, với **chỉ đọc một GET và replay kết quả**, `shareReplay` thường đơn giản. Với **nhiều trạng thái nghiệp vụ, bộ lọc và hành động**, một Signal store/NgRx có thể thể hiện ownership tốt hơn.

## 6. Khi nhiều bộ lọc hoặc nhiều khóa: không dùng một cache cho mọi query

Giả sử hai component lần lượt cần sản phẩm danh mục `books` và `courses`. Một `cached$` duy nhất cho toàn endpoint sẽ khiến các filter khác nhau nhận nhầm dữ liệu. Ngược lại, một Signal `query` duy nhất trong root store như ví dụ phần 3 phù hợp **khi cả hai component xem cùng một truy vấn hiện tại**; nó không phù hợp nếu mỗi widget có truy vấn độc lập.

Có hai hướng:

1. **Mỗi màn hình sở hữu lựa chọn query riêng**, nhưng sử dụng một service cache request theo **key** khi cần chia sẻ các query trùng nhau.
2. **Ngữ cảnh chung (dashboard hoặc route) sở hữu query**, mọi component con hiển thị các góc nhìn của kết quả query đó.

Ví dụ cache Observable theo danh mục:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class CategoryProductsCache {
  private readonly http = inject(HttpClient);
  private readonly cache = new Map<
    string,
    Observable<readonly Product[]>
  >();

  getByCategory(category: string): Observable<readonly Product[]> {
    const key = category.trim().toLowerCase();
    const existing = this.cache.get(key);
    if (existing) return existing;

    const request$ = this.http
      .get<readonly Product[]>('/api/products', {
        params: { category: key }
      })
      .pipe(
        shareReplay({ bufferSize: 1, refCount: true })
      );

    this.cache.set(key, request$);
    return request$;
  }

  invalidate(category: string): void {
    this.cache.delete(category.trim().toLowerCase());
  }

  clear(): void {
    this.cache.clear();
  }
}
```

Đây là **ví dụ nguyên lý**, không phải cache production hoàn chỉnh. Một `Map` tăng mãi theo số khóa có thể giữ dữ liệu lớn; ứng dụng thật cần chính sách kích thước tối đa, TTL, LRU, invalidate theo mutation hoặc cơ chế cache chuyên biệt. Nếu response chứa dữ liệu phụ thuộc tài khoản/quyền, cache key phải phân biệt các phạm vi đó và cần **clear khi đăng xuất/chuyển tài khoản**. Không cache chung dữ liệu riêng tư giữa các user.

Với các request mang tham số phức tạp (nhiều điều kiện lọc, sort, phân trang), key cần biểu diễn **đầy đủ** tham số ảnh hưởng đến kết quả, được chuẩn hóa nhất quán. Không dùng mỗi tên endpoint làm key khi query khác nhau; cũng không vô tình trộn các tham số bảo mật vào khóa log được công khai.

### Invalidation, refresh và lỗi

Sau khi người dùng thêm hoặc sửa một sản phẩm, dữ liệu cache có thể hết hạn. Có các chiến lược:

- **Invalidate rồi fetch lại:** xóa cache entry và để lần subscribe/get tiếp theo tạo request mới.
- **Refresh chủ động trong store:** tăng request revision, resource reload hoặc phát action để tải lại, sau đó cập nhật cùng Signal/selector cho mọi consumer.
- **Stale-while-revalidate:** giữ kết quả cũ để UI xem, đồng thời hiển thị trạng thái refreshing; khi phản hồi mới tới, thay atomically cả dữ liệu và metadata.
- **Cache có TTL/giới hạn bộ nhớ:** tùy tải, dữ liệu và số khóa thực tế.

Trong `shareReplay`, cách xử lý lỗi còn phụ thuộc vị trí `catchError` và chính sách reset: không nên mặc định một lần lỗi có nghĩa stream luôn có cache “dữ liệu thành công”. Nếu chuyển lỗi thành một giá trị trạng thái `{ status: 'error' }` rồi replay, lần subscribe sau có thể nhận lại lỗi **đã được chuyển thành dữ liệu** cho tới khi invalidate. Hãy chọn chính sách retry rõ ràng, không dùng `catchError(() => of([]))` nếu `[]` có thể bị hiểu sai thành kết quả thành công rỗng.

## 7. Chia sẻ dữ liệu khác với chia sẻ mọi hành động

Nếu có hai widget cùng nhìn danh sách, chúng nên chia sẻ kết quả GET. Nhưng không phải mọi action đều được tự động gộp:

| Tình huống | Hành vi mong muốn | Cách nghĩ phù hợp |
| --- | --- | --- |
| Hai component cùng cần dữ liệu hiện tại | Một request, nhiều consumer | Service sở hữu một stream/Signal hoặc cache shared Observable |
| User nhập bộ lọc liên tục | Chỉ giữ query mới nhất | `switchMap`, debounce nếu cần |
| User bấm Refresh hai lần rất nhanh | Theo chính sách: gộp, hủy cũ hoặc gửi lại | Action refresh có guard hoặc request revision |
| User gửi form tạo đơn | Không gửi lặp ngoài ý muốn | Action có trạng thái pending, idempotency, có thể `exhaustMap` tùy nghiệp vụ |
| User muốn xử lý một hàng đợi tuần tự | Giữ thứ tự công việc | `concatMap` nếu phù hợp |
| Hai user/tài khoản có quyền khác nhau | Không chia sẻ kết quả nhạy cảm | Tách injector/cache key và kiểm tra quyền ở backend |

**Đặc biệt:** “Không gọi nguồn trùng” trong bài này là ngăn *những request đọc giống nhau ngoài ý muốn*. Không được dùng một cơ chế dedup mù quáng để bỏ qua thao tác nghiệp vụ mà người dùng thực sự muốn gửi. Với POST, thanh toán hay xóa dữ liệu, cần quyết định dựa trên semantics hành động và cơ chế idempotency server-side.

## 8. So sánh Signal service, `shareReplay`, `httpResource` và NgRx

| Cách tiếp cận | Điểm mạnh | Điều cần kiểm soát |
| --- | --- | --- |
| Một Signal service dùng `toSignal()` | UI đọc đồng bộ, trạng thái rõ, một nguồn subscribe | Vòng đời DI, request key, loading/error, refresh |
| Service giữ shared Observable bằng `shareReplay()` | Hợp với `AsyncPipe`, chia sẻ HTTP cold, replay giá trị | Cache lifecycle, lỗi, refCount, TTL/invalidation |
| `httpResource()` đặt một lần trong shared service | Bộ lọc Signal điều khiển GET; tích hợp loading/error/cancellation | Provider scope, tránh tạo resource ở mỗi component, quy định reloading |
| NgRx Store + selector/`selectSignal()` | Một state tập trung, nhiều consumer nhận góc nhìn memoized | Action/effect tải dữ liệu, chống dispatch load trùng, invalidate |

### Lựa chọn `httpResource`

Nếu dự án dùng Angular hiện đại và yêu cầu là GET phụ thuộc các Signal, `httpResource()` có thể thay phần kết nối `toObservable + switchMap + toSignal` của ví dụ. Tuy nhiên **phải tạo resource một lần trong service/store được chia sẻ**:

```ts
import { httpResource } from '@angular/common/http';
import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class SharedCatalogResource {
  readonly query = signal('angular');
  readonly result = httpResource<readonly Product[]>(() => ({
    url: '/api/products',
    params: { q: this.query() }
  }));
}
```

Hai component inject **cùng `SharedCatalogResource`** rồi đọc `result.value()` và trạng thái từ **một resource**. Nếu mỗi component tự gọi `httpResource(() => ...)` trong field của mình, chúng tạo hai resource riêng và có thể tạo request trùng; cú pháp giống nhau không làm chúng tự chia sẻ.

### Lựa chọn NgRx

Trong NgRx, các component có thể dùng `store.select(selectProducts)` hoặc `store.selectSignal(selectProducts)` để đọc cùng một feature state. Selector không tự gọi HTTP, nhưng nếu hai component cùng `dispatch(loadProducts())` ở `ngOnInit()` thì NgRx Effect xử lý hành động có thể gửi **hai request**.

Do đó cần quyết định load ở nơi có ownership rõ (route/facade), hoặc kiểm tra `status`/request key để bỏ action trùng khi đã loading/success. Khi cần làm mới, phát một action refresh riêng. **Selector tránh tính toán lặp và đồng bộ state**, không tự dedup HTTP requests.

## 9. Kiểm thử: hai component, đúng một GET

Kiểm thử có ích nhất ở đây là **kết hợp DI và hạ tầng HTTP giả**. Ta tạo hai component nhỏ cùng inject store rồi kiểm tra số request mà backend nhận được. Chỉ kiểm tra rằng hai component có số đếm giống nhau là chưa đủ: chúng có thể gửi hai GET trùng và tình cờ nhận cùng response.

### 9.1. Test cùng instance và cùng một HTTP request

```ts
import { Component, inject } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

@Component({
  standalone: true,
  template: '<p>{{ store.products().length }}</p>'
})
class ListProbeComponent {
  readonly store = inject(CatalogStore);
}

@Component({
  standalone: true,
  template: '<p>{{ store.productCount() }}</p>'
})
class CountProbeComponent {
  readonly store = inject(CatalogStore);
}

describe('CatalogStore dùng chung', () => {
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ListProbeComponent, CountProbeComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('hai component dùng một instance và một GET', () => {
    const list = TestBed.createComponent(ListProbeComponent);
    const count = TestBed.createComponent(CountProbeComponent);

    expect(list.componentInstance.store)
      .toBe(count.componentInstance.store);

    list.componentInstance.store.search('rxjs');
    TestBed.tick(); // Flush công việc Signals/effect còn chờ.

    // expectOne sẽ thất bại nếu có hai request khớp điều kiện.
    const req = httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.method === 'GET' &&
      request.params.get('q') === 'rxjs'
    );
    req.flush([
      { id: 'P-1', name: 'Sách RxJS', priceCents: 120000 }
    ]);

    expect(list.componentInstance.store.productCount()).toBe(1);
    expect(count.componentInstance.store.productCount()).toBe(1);

    // Component thứ hai đọc dữ liệu không gây thêm GET.
    count.detectChanges();
    httpMock.expectNone('/api/products');
  });
});
```

`TestBed.tick()` ở đây là API đồng bộ công việc ứng dụng của Angular, **khác** hàm `tick()` của `fakeAsync` để tiến đồng hồ ảo. Lịch phát từ `toObservable()` gắn với hiệu ứng Signals, nên sau khi cập nhật query test cần flush công việc đang chờ trước khi dùng `HttpTestingController.expectOne()`. Với phiên bản/testing setup cũ, dùng cơ chế đồng bộ tương ứng với dự án.

### 9.2. Test request cũ được hủy và reload cùng query

```ts
it('hủy GET cũ, chỉ giữ kết quả query mới', () => {
  const store = TestBed.inject(CatalogStore);

  store.search('a');
  TestBed.tick();
  const old = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('q') === 'a'
  );

  store.search('angular');
  TestBed.tick();
  expect(old.cancelled).toBe(true);

  const current = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('q') === 'angular'
  );
  current.flush([
    { id: 'P-2', name: 'Angular', priceCents: 80000 }
  ]);

  expect(store.state().status).toBe('success');
  expect(store.products().map(p => p.id)).toEqual(['P-2']);

  // Cùng query -> search không tạo request mới.
  store.search('angular');
  TestBed.tick();
  httpMock.expectNone('/api/products');

  // Refresh tường minh -> request mới dù query vẫn vậy.
  store.reload();
  TestBed.tick();
  const refreshed = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('q') === 'angular'
  );
  refreshed.flush([]);
  expect(store.productCount()).toBe(0);
  expect(store.state().status).toBe('success');
});
```

Ví dụ test trên cùng dùng `beforeEach()` của suite trước đó. Phản hồi `[]` sau refresh là **success rỗng**; test cũng cần có nhánh lỗi để chứng minh `status: 'error'` không bị suy diễn thành `0 sản phẩm` đã xác nhận.

### 9.3. Test multicast với `shareReplay`

```ts
it('hai subscriber cùng chia sẻ một Observable HTTP', () => {
  const api = TestBed.inject(SharedProductsApi);
  const a: Array<readonly Product[]> = [];
  const b: Array<readonly Product[]> = [];

  const subA = api.getProducts().subscribe(items => a.push(items));
  const subB = api.getProducts().subscribe(items => b.push(items));

  const req = httpMock.expectOne('/api/products');
  req.flush([{ id: 'P-3', name: 'Signals', priceCents: 90000 }]);

  expect(a[0]).toEqual(b[0]);
  expect(a[0].length).toBe(1);
  subA.unsubscribe();
  subB.unsubscribe();
});
```

Để chạy test riêng này, phải cung cấp `SharedProductsApi` thông qua `providedIn: 'root'` như định nghĩa trước, cùng `provideHttpClient()` và `provideHttpClientTesting()` trong test setup. Kiểm thử thêm subscriber thứ ba sau khi request complete để xác minh replay từ cache, và gọi `invalidate()` trước một lần subscribe mới để xác minh chính sách làm mới.

## 10. Các lỗi thường gặp và cách sửa

| Anti-pattern | Vì sao vẫn gọi nguồn trùng hoặc sai state | Cách sửa |
| --- | --- | --- |
| Hai component cùng gọi `http.get()` | Mỗi lời gọi tạo cold Observable riêng | Một service sở hữu subscription hoặc shared Observable |
| `providedIn: 'root'` nhưng mỗi component tự subscribe HTTP cold | Cùng service không đồng nghĩa cùng subscription | Dùng `shareReplay` trên Observable được lưu hoặc `toSignal` một lần ở service |
| Đặt `providers: [Store]` trong cả hai component con | Hai instance và hai nguồn state | Provide một lần ở cha/route/root |
| `getData() { return http.get(...).pipe(shareReplay(...)); }` | Tạo multicast group mới ở mỗi lời gọi | Giữ Observable đã share thành field/cache |
| Hai component cùng `toSignal(api.getProducts())` | Hai subscription vào HTTP | Tạo một Signal trong shared service và chỉ expose quyền đọc |
| Hai `httpResource()` giống nhau ở hai component | Hai resource không tự chia sẻ | Đặt resource một lần trong service chung |
| Mọi component gọi `load()` trong `ngOnInit` | Nhiều trigger dù đã chia sẻ store | Một owner kích hoạt load, hoặc guard idle/loading/success |
| Cache chỉ dựa vào URL, bỏ qua query/user | Trả sai bộ lọc hoặc có nguy cơ lộ dữ liệu | Key theo mọi tham số và quyền truy cập; clear theo phiên |
| Cache vô hạn bằng `Map` | Tăng bộ nhớ theo thời gian | TTL, LRU, giới hạn kích thước và invalidation |
| Mọi lỗi được biến thành `[]` | UI hiểu nhầm lỗi là success rỗng | Union idle/loading/success/error |
| Không hủy tìm kiếm cũ | Response cũ ghi đè kết quả mới | `switchMap` hoặc resource có cancellation |
| Test chỉ so hai chuỗi UI | Không chứng minh một request | Assert `HttpTestingController.expectOne()` và cùng DI instance |

## 11. Bài thực hành: dashboard đơn hàng có nhiều widget

Một dashboard có ba component: `OrdersTable`, `OrdersSummary` và `OrdersStatusChart`. Cả ba cần kết quả từ `GET /api/orders?status=pending`. Response gồm danh sách `Order[]` với `id`, `amountCents`, `status`. Người dùng có thể chuyển bộ lọc thành `paid`; request `pending` có thể trả về chậm. Sau khi thay đổi trạng thái một đơn bằng hành động nghiệp vụ, dashboard cần làm mới dữ liệu.

**Yêu cầu:**

1. Chọn phạm vi DI để cả ba widget dùng **cùng một state service** trong dashboard, nhưng dashboard khác có thể tách state nếu cần.
2. Xây luồng tải một lần theo status, dùng `switchMap` hoặc `httpResource`. Phân biệt `idle/loading/success/error` và hủy request cũ khi status đổi.
3. Dùng `computed()` hoặc selector tính tổng `amountCents` và số đơn từ **dữ liệu đã tải**. Không mở endpoint danh sách lần thứ hai chỉ để tính số lượng của cùng response.
4. Cung cấp một hành động `reload()` sau khi cập nhật đơn. Không để mỗi widget tự gọi `load()` trong `ngOnInit()`.
5. Viết test bằng `HttpTestingController`: cả ba widget cùng hiển thị chỉ tạo một GET; thay pending thành paid hủy request cũ; reload tạo request mới; lỗi hiển thị đúng trạng thái.

**Dữ kiện tự đối chiếu:** nếu response có ba đơn pending với `amountCents` lần lượt `120_000`, `80_000` và `50_000`, tổng của **các đơn đã tải** là `250_000` xu. Nếu backend còn phân trang và tổng số đơn thực tế lớn hơn ba, không được coi kết quả computed này là tổng toàn hệ thống. Header `X-Total-Count` hoặc kết quả tổng hợp từ backend là **nguồn dữ liệu riêng** khi yêu cầu báo cáo toàn bộ tập kết quả.

**Điểm cần tự kiểm tra:** Hai widget có thể cùng nhận Observable cold mà vẫn tạo hai HTTP request; việc gọi chung một service class không phải chứng minh dedup. Chỉ khi xác nhận cùng DI instance, cùng shared subscription/resource và một kết quả được công bố cho nhiều consumer mới đạt mục tiêu.

## 12. Checklist trước khi triển khai

1. **Ai sở hữu nguồn HTTP?** Chỉ một facade/store/cache quản lý việc gọi và công bố dữ liệu chung.
2. **DI scope có đúng?** Root/route/cha theo phạm vi cần chia sẻ, không vô tình tạo provider ở từng con.
3. **Observable có thật sự được share?** `shareReplay` phải áp dụng trên đối tượng Observable được giữ, không tạo mới trong getter.
4. **Có nhiều query độc lập không?** Nếu có, dùng cache theo key hoặc scope store riêng; một query toàn cục không thể đại diện tất cả.
5. **Dữ liệu có lúc hết hạn không?** Định nghĩa reload/invalidate/TTL và hành vi stale.
6. **Có kiểm soát người dùng/tài khoản không?** Phân vùng và xóa cache nhạy cảm khi đổi phiên; kiểm tra quyền tại backend.
7. **Có phân biệt tải/lỗi/rỗng?** Dùng union hoặc trạng thái resource; không coi `[]` là câu trả lời cho mọi tình huống.
8. **Đã quản lý cancellation?** `switchMap` cho tìm kiếm mới nhất; lựa chọn khác tùy semantics hành động.
9. **Có lặp giá trị dẫn xuất?** Dùng `computed` hoặc selector cho count/tổng thay vì lưu thêm state hay mở request mới.
10. **Đã kiểm thử đúng một GET?** Dùng `HttpTestingController.expectOne()` với hai hay nhiều consumer, cùng test refresh và request hủy.

## Kết luận

Để nhiều component Angular dùng chung dữ liệu mà không gọi nguồn trùng, cần kết hợp **phạm vi Dependency Injection phù hợp**, **một nơi sở hữu request** và **cơ chế chia sẻ kết quả**. Trong ứng dụng Signals, một state service có `toSignal()` được tạo một lần (hoặc một `httpResource()` được đặt một lần trong shared service) cho phép nhiều template đọc cùng dữ liệu. Với RxJS, giữ một Observable đã gắn `shareReplay()` để nhiều subscription chia sẻ HTTP request; với NgRx, đặt nguồn vào Store và kiểm soát action tải dữ liệu. Dù chọn cách nào, vẫn phải có chính sách key cache, làm mới, lỗi, hủy request cũ, quyền truy cập và test chứng minh **chỉ một GET cho cùng nhu cầu đọc**.
