# Dùng httpResource để truy vấn theo bộ lọc và đọc header phản hồi

> **Chương:** Tải dữ liệu với Signals  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trang quản lý sản phẩm thường có từ khóa tìm kiếm, danh mục, thứ tự sắp xếp và phân trang. Mỗi khi người dùng đổi một bộ lọc, ứng dụng phải gửi request mới, hủy request cũ nếu chưa hoàn thành, hiển thị loading/error chính xác và đọc metadata từ response như **tổng số kết quả** hoặc **ETag**. `httpResource()` trong Angular giúp kết nối những Signal bộ lọc với HTTP và công bố cả **body**, **response headers**, **HTTP status** dưới dạng Signal.

Bài này xây dựng một ví dụ tự chứa: `Signal<Filters>` điều khiển `httpResource`, `headers()` trả metadata dùng cho phân trang, còn `computed()` kết hợp trạng thái thành view model an toàn. Ta cũng kiểm tra trường hợp header thiếu hoặc bị CORS ẩn, response lỗi và các request về sai thứ tự. Các ví dụ dùng API Angular hiện đại; trên trang tài liệu Angular v22, `httpResource` đã ở trạng thái ổn định, trong khi các phiên bản cũ hơn có thể còn đánh dấu thử nghiệm.

## 1. Tư duy mô hình: bộ lọc là dữ liệu đầu vào của request

Với `HttpClient.get<T>()` thông thường, API trả một **cold Observable**: request bắt đầu khi subscribe. Khi tham số truy vấn thay đổi liên tục, ta thường kết hợp RxJS `switchMap` để hủy subscription cũ. `httpResource()` được thiết kế cho tác vụ đọc dữ liệu phản ứng với Signals: nó theo dõi các Signal được đọc trong **hàm dựng URL hoặc request object**, khởi tạo request khi cần và thay request khi dependency đổi.

```mermaid
flowchart LR
    A[Signal: q, category, page] --> B[Hàm dựng request]
    B --> C[httpResource]
    C --> D[GET /api/products]
    D --> E[response body]
    D --> F[response headers]
    D --> G[status code]
    C --> H[isLoading / error]
    E --> I[computed view model]
    F --> I
    G --> I
    H --> I
    I --> J[Angular template]
```

Những API cần biết:

| API | Giá trị | Vai trò |
| --- | --- | --- |
| `httpResource(() => url)` | `HttpResourceRef` | GET theo URL phụ thuộc Signal |
| `httpResource(() => request)` | `HttpResourceRef` | GET với `params`, request headers và các lựa chọn khác |
| `resource.isLoading()` | `boolean` | Đang tải hoặc làm mới |
| `resource.error()` | `Error \| undefined` | Lỗi khi tải/parse |
| `resource.hasValue()` | `boolean`, có hỗ trợ thu hẹp kiểu | Có giá trị được cung cấp để đọc |
| `resource.value()` | Body đã parse | Dữ liệu cần được guard trước khi đọc ở nhánh lỗi |
| `resource.headers()` | `HttpHeaders \| undefined` | Response headers nếu đã có |
| `resource.statusCode()` | `number \| undefined` | Mã HTTP nếu đã có |
| `resource.reload()` | `boolean` | Yêu cầu tải lại khi có thể |

`httpResource` được Angular khởi tạo và lên lịch request theo vòng đời resource; khác với `HttpClient.get()` không tự chạy nếu chưa subscribe. Khi Signal phụ thuộc đổi, request cũ đang chờ được hủy trước khi phát request mới. Tuy nhiên điều đó **không** đảm bảo backend dừng mọi xử lý đã nhận; cũng không tự thực hiện debounce khi người dùng gõ liên tục.

### Hai cách tạo request

Với đường dẫn đơn giản:

```ts
import { httpResource } from '@angular/common/http';
import { signal } from '@angular/core';

const productId = signal('p-15');
const detail = httpResource(
  () => '/api/products/' + encodeURIComponent(productId())
);
```

Với nhiều bộ lọc, nên dùng object:

```ts
const searchText = signal('angular');
const page = signal(2);

const products = httpResource(() => ({
  url: '/api/products',
  method: 'GET',
  params: {
    q: searchText().trim(),
    page: page(),
    pageSize: 20
  },
  headers: {
    Accept: 'application/json'
  }
}));
```

Các giá trị trong `params` sẽ được thêm vào query string và mã hóa phù hợp. Điều này tránh lỗi khi từ khóa chứa dấu cách, ký tự Unicode, `&` hoặc dấu `?`. Nên để URL chỉ gồm đường dẫn và để Angular quản lý query parameters.

**Phân biệt hai hướng HTTP headers:** thuộc tính `headers` trong request object là **header gửi lên server** như `Accept`. Ngược lại, `resource.headers()` là **header của phản hồi server**, chẳng hạn `X-Total-Count` hay `ETag`. Hai nhóm này phục vụ mục đích khác nhau.

## 2. Xác định hợp đồng backend: body và metadata

Giả sử backend hỗ trợ `GET /api/products` với:

| Tham số | Kiểu | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| `q` | chuỗi | `angular` | Từ khóa tên sản phẩm |
| `category` | chuỗi | `books` hoặc `all` | Danh mục |
| `page` | số nguyên dương, từ 1 | `2` | Trang muốn tải |
| `pageSize` | số nguyên dương | `20` | Kích thước trang |

Một response thành công minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Total-Count: 43
ETag: "products-books-page2-rev7"

[
  { "id": "p-21", "name": "Sách Angular", "priceCents": 125000 },
  { "id": "p-22", "name": "Khóa học RxJS", "priceCents": 199000 }
]
```

Đây là **hợp đồng ví dụ**, không phải format Angular tự áp đặt. Các API khác có thể trả `{ items, total }` trong body hoặc dùng header `Link` để phân trang. Khi đó cần sửa cách parse và tính tổng tương ứng.

Chú ý: `X-Total-Count: 43` biểu thị **tổng số phần tử khớp bộ lọc** theo hợp đồng API, không phải số bản ghi của trang hiện tại. Nếu body có 2 mục thì không thể kết luận tổng bằng 2. `ETag` mô tả phiên bản biểu diễn của response, thường liên quan HTTP caching hoặc conditional request khi server hỗ trợ.

## 3. Tạo resource từ Signal bộ lọc

Ta đóng gói resource trong service để component chỉ đọc trạng thái và gửi ý định tìm kiếm/chuyển trang. Service giữ quyền kiểm soát bộ lọc và không công bố `WritableResource.value.set()` cho mọi consumer.

### 3.1. Định nghĩa kiểu và kiểm tra JSON

```ts
import { Injectable, computed, signal } from '@angular/core';
import { httpResource } from '@angular/common/http';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceCents: number;
}

export interface ProductFilters {
  readonly q: string;
  readonly category: string;
  readonly page: number;
  readonly pageSize: number;
}

export type CatalogView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'error'; readonly message: string }
  | {
      readonly kind: 'ready';
      readonly products: readonly Product[];
      readonly page: number;
      readonly pageSize: number;
      readonly totalCount: number | null;
      readonly etag: string | null;
      readonly httpStatus: number | null;
    };

function parseProducts(raw: unknown): readonly Product[] {
  if (!Array.isArray(raw)) {
    throw new Error('Response phải là mảng sản phẩm.');
  }

  return raw.map(item => {
    if (item === null || typeof item !== 'object') {
      throw new Error('Sản phẩm không phải object.');
    }
    const row = item as Record<string, unknown>;
    const valid =
      typeof row['id'] === 'string' &&
      row['id'].trim().length > 0 &&
      typeof row['name'] === 'string' &&
      typeof row['priceCents'] === 'number' &&
      Number.isSafeInteger(row['priceCents']) &&
      (row['priceCents'] as number) >= 0;
    if (!valid) throw new Error('Dữ liệu sản phẩm không hợp lệ.');

    return {
      id: row['id'] as string,
      name: row['name'] as string,
      priceCents: row['priceCents'] as number
    };
  });
}
```

Generic TypeScript cho JSON không tự chứng minh server thực sự gửi đúng kiểu. Option `parse` của `httpResource` nhận **body ở dạng raw** và có thể dùng để xác thực hoặc chuyển đổi dữ liệu. Nếu `parse` gặp lỗi, resource chuyển sang trạng thái lỗi thay vì phát một mảng sai hợp đồng. Với ứng dụng thực tế, có thể dùng một thư viện schema như Zod/Valibot để kiểm tra cấu trúc phức tạp.

### 3.2. Implement service

```ts
@Injectable()
export class ProductCatalog {
  private readonly enabled = signal(false);
  private readonly filters = signal<ProductFilters>({
    q: '',
    category: 'all',
    page: 1,
    pageSize: 20
  });

  private readonly result = httpResource<readonly Product[]>(() => {
    if (!this.enabled()) return undefined; // Chưa có yêu cầu tải.

    const f = this.filters();
    return {
      url: '/api/products',
      method: 'GET',
      params: {
        q: f.q,
        category: f.category,
        page: f.page,
        pageSize: f.pageSize
      },
      headers: { Accept: 'application/json' }
    };
  }, { parse: parseProducts });

  private readTotalCount(): number | null {
    const raw = this.result.headers()?.get('X-Total-Count');
    if (raw === null || raw === undefined || !/^\d+$/.test(raw)) {
      return null;
    }

    const total = Number(raw);
    return Number.isSafeInteger(total) && total >= 0 ? total : null;
  }

  readonly view = computed<CatalogView>(() => {
    if (!this.enabled()) return { kind: 'idle' };
    if (this.result.isLoading()) return { kind: 'loading' };

    if (this.result.error()) {
      return {
        kind: 'error',
        message: 'Không thể tải danh sách sản phẩm.'
      };
    }

    // Guard quan trọng: value() có thể throw khi resource bị lỗi.
    if (!this.result.hasValue()) return { kind: 'loading' };

    const f = this.filters();
    return {
      kind: 'ready',
      products: this.result.value(),
      page: f.page,
      pageSize: f.pageSize,
      totalCount: this.readTotalCount(),
      etag: this.result.headers()?.get('ETag') ?? null,
      httpStatus: this.result.statusCode() ?? null
    };
  });

  search(query: string): void {
    this.filters.update(f => ({
      ...f,
      q: query.trim(),
      page: 1
    }));
    this.enabled.set(true);
  }

  setCategory(category: string): void {
    this.filters.update(f => ({
      ...f,
      category: category.trim() || 'all',
      page: 1
    }));
    this.enabled.set(true);
  }

  goToPage(page: number): void {
    if (!Number.isSafeInteger(page) || page < 1) return;
    this.filters.update(f => ({ ...f, page }));
  }

  reload(): boolean {
    return this.result.reload();
  }
}
```

Đoạn mã chỉ đưa `httpResource` vào hoạt động sau khi người dùng bắt đầu tìm kiếm. Hàm request trả `undefined` thì **không có request được gửi**, resource ở trạng thái idle. Khi gọi `search()`, `enabled()` bật và resource bắt đầu đọc `filters()`; từ đó mỗi thay đổi filter sẽ kích hoạt một GET mới.

Ba điểm thiết kế quan trọng:

1. **Filter đồng nhất:** một Signal `ProductFilters` chứa từ khóa, danh mục và trang, giúp đổi query và reset trang trong cùng hành động. Không để page 5 của danh sách cũ tồn tại sau khi đổi bộ lọc.
2. **Đường ghi rõ ràng:** component gọi `search()`, `setCategory()` hoặc `goToPage()`. Nó không có khả năng sửa `result.value()` như một source of truth khác.
3. **View model có guard:** `isLoading()` và `error()` được kiểm tra trước `hasValue()`/`value()`; UI không đọc một body chưa có hoặc body trong trạng thái lỗi.

`reload()` dùng khi cần tải lại với cùng bộ lọc, chẳng hạn sau khi một thao tác cập nhật riêng đã thành công. Nếu đang tải hoặc request không thể tạo (hàm request trả `undefined`), `reload()` có thể trả `false`. Resource không tự đóng vai trò POST/PUT/DELETE.

## 4. Đọc response headers đúng thời điểm

`HttpResourceRef.headers` là `Signal<HttpHeaders | undefined>`; mỗi lần cần metadata, gọi hàm Signal rồi dùng `HttpHeaders.get(name)`:

```ts
// Đoạn này nằm bên trong class sở hữu this.result.
const totalRaw = this.result.headers()?.get('X-Total-Count');
const etag = this.result.headers()?.get('ETag');
const status = this.result.statusCode();
```

`HttpHeaders.get()` trả `string | null` nếu header không có, còn `headers()` có thể trả `undefined` trước khi phản hồi cung cấp headers. Vì vậy cần optional chaining; ngay cả sau HTTP 200, cũng không thể mặc định `X-Total-Count` tồn tại.

### Parse tổng bản ghi mà không làm sai ý nghĩa

Một cách viết dễ lỗi là:

```ts
// Sai: thiếu header bị biến thành tổng số 0.
const total = Number(headers?.get('X-Total-Count') ?? 0);
```

Trong ví dụ chuẩn, `readTotalCount()` kiểm tra regex chữ số, chuyển số và bảo đảm `Number.isSafeInteger(total)`. Nếu thiếu header, chuỗi không hợp lệ hoặc giá trị quá lớn, hàm trả `null`. Nghĩa của `null` là **không biết tổng**, khác với `0` là **backend xác nhận không có bản ghi**.

Một vài header phản hồi phổ biến:

| Header | Ví dụ | Lưu ý |
| --- | --- | --- |
| `X-Total-Count` | `43` | Tổng theo cùng bộ lọc; validate trước khi tính phân trang |
| `ETag` | `"rev7"` | Phiên bản biểu diễn; không tự có cơ chế conditional request chỉ vì đã đọc ETag |
| `Link` | URL trang tiếp theo | Parse theo hợp đồng API, không giả định mọi backend dùng chuẩn này |
| `Retry-After` | `30` | Gợi ý thử lại từ server khi trạng thái HTTP phù hợp |

Tránh dùng header cũ để giải thích body mới: khi đổi bộ lọc, view model phía trên ưu tiên nhánh `loading` trước khi đọc dữ liệu và metadata. Nếu sản phẩm muốn giữ kết quả cũ khi đang làm mới, hãy xây dựng trạng thái “stale/refreshing” tường minh và chỉ kích hoạt thao tác dựa trên dữ liệu cũ khi nghiệp vụ cho phép.

### Header khác origin và CORS

Nếu frontend gọi API **khác origin**, trình duyệt chỉ cho JavaScript đọc một số response header mặc định. Header không nằm trong danh sách được phép như `X-Total-Count` hoặc `ETag` phải được server đưa vào `Access-Control-Expose-Headers`:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: X-Total-Count, ETag
```

Nếu request dùng cookie hoặc thông tin xác thực qua CORS, backend cần cấu hình credential và origin tương ứng; wildcard không phù hợp với trường hợp sử dụng credentials. **Client không thể tự cấp quyền đọc bằng cách gửi `Access-Control-Expose-Headers` như request header**. Vì thế có thể xảy ra tình huống DevTools Network hiển thị `X-Total-Count`, nhưng `resource.headers()?.get('X-Total-Count')` trả `null` do server không expose. Với API cùng origin, hạn chế CORS cho custom response header thường không áp dụng.

## 5. Trạng thái loading, error và empty trong giao diện

`httpResource` trả các thông tin phản ứng để quyết định UI. Một response 200 với body `[]` khác với **chưa tải xong** và khác với **HTTP thất bại**. Có thể dùng view model để component không phải lặp lại điều kiện:

```ts
import { Component, inject } from '@angular/core';
import { ProductCatalog, CatalogView } from './product-catalog';

@Component({
  selector: 'app-product-catalog',
  standalone: true,
  providers: [ProductCatalog],
  template: `
    <label for="q">Từ khóa</label>
    <input id="q" #q type="search" />
    <button type="button" (click)="catalog.search(q.value)">
      Tìm
    </button>

    @let vm = catalog.view();
    @switch (vm.kind) {
      @case ('idle') {
        <p>Nhập từ khóa để bắt đầu.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải sản phẩm...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm.message }}</p>
        <button type="button" (click)="catalog.reload()">Thử lại</button>
      }
      @case ('ready') {
        @if (vm.products.length === 0) {
          <p>Không có sản phẩm trên trang này.</p>
        } @else {
          @for (product of vm.products; track product.id) {
            <p>{{ product.name }} — {{ product.priceCents }} xu</p>
          }
        }

        <p>Trang {{ vm.page }}
          @if (vm.totalCount !== null) {
            · Tổng {{ vm.totalCount }} sản phẩm
          } @else {
            · Chưa rõ tổng số bản ghi
          }
        </p>
        <button type="button"
          [disabled]="vm.page <= 1"
          (click)="catalog.goToPage(vm.page - 1)">
          Trang trước
        </button>
        <button type="button"
          [disabled]="!hasNext(vm)"
          (click)="catalog.goToPage(vm.page + 1)">
          Trang sau
        </button>
      }
    }
  `
})
export class ProductCatalogComponent {
  readonly catalog = inject(ProductCatalog);

  hasNext(vm: Extract<CatalogView, { kind: 'ready' }>): boolean {
    return vm.totalCount !== null &&
      vm.page * vm.pageSize < vm.totalCount;
  }
}
```

Ở đây nút Trang sau bị vô hiệu khi thiếu header tổng vì ứng dụng không có cơ sở để biết có còn trang hay không. Có thể dùng API cursor hoặc `Link` nếu backend hỗ trợ; nếu server cố ý không công bố tổng, cần thiết kế UX theo khả năng API thực tế. Với tổng `43` và `pageSize = 20`, có `Math.ceil(43 / 20) = 3` trang; trang 2 còn trang sau, trang 3 không.

Đối với tìm kiếm cập nhật theo **từng ký tự**, nên thêm debounce ở tầng event/RxJS hoặc chỉ cập nhật Signal bộ lọc khi người dùng bấm Tìm. `httpResource` hủy yêu cầu cũ nhưng không giảm tần suất tạo request theo mặc định. Cũng cần bảo đảm error view không lộ chi tiết lỗi nội bộ hoặc thông tin nhạy cảm từ server.

## 6. Hủy request cũ khi bộ lọc thay đổi

Giả sử người dùng tìm `a` rồi đổi thành `angular` khi request đầu đang chờ:

```mermaid
sequenceDiagram
    participant UI as Bộ lọc Signal
    participant HR as httpResource
    participant API as Server
    UI->>HR: q = a
    HR->>API: GET ?q=a
    UI->>HR: q = angular
    HR--xAPI: Hủy request a đang chờ
    HR->>API: GET ?q=angular
    API-->>HR: body + headers mới
    HR-->>UI: ready cho angular
```

Khi dependency thay đổi, resource có trách nhiệm hủy request đang chờ và thay bằng request mới. Điều này ngăn luồng response cũ ghi đè trạng thái của truy vấn mới. Tuy nhiên, nếu server đã nhận request và bắt đầu một tác vụ không thể đảo ngược, hủy ở client không tự hủy công việc server. Vì vậy `httpResource` nên dùng cho **truy vấn đọc dữ liệu**, còn mutation như POST/PUT/DELETE cần hành động nghiệp vụ và phương pháp xử lý lỗi/idempotency riêng.

Nếu phải kết hợp nhiều event streams, debounce, retry phức tạp hoặc xử lý các yêu cầu song song theo quy tắc riêng, RxJS với `switchMap`, `concatMap` hoặc `exhaustMap` có thể thích hợp hơn; trong trường hợp dùng `httpResource`, không cần mở thêm subscription HTTP bằng `effect()` chỉ để bám theo bộ lọc.

## 7. Kiểm thử httpResource bằng HttpTestingController

`httpResource` sử dụng hạ tầng `HttpClient`, nên có thể kiểm thử request, response headers và mã status với backend giả Angular. Trên Angular hiện đại, `TestBed.tick()` giúp chạy các công việc đồng bộ đã được lên lịch để resource phát request, còn `ApplicationRef.whenStable()` có thể dùng sau khi flush response trước khi assert.

### 7.1. Kiểm tra request params và response headers

```ts
import { ApplicationRef } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { HttpHeaders, provideHttpClient } from '@angular/common/http';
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

  it('gửi filter và đọc metadata', async () => {
    expect(catalog.view().kind).toBe('idle');
    catalog.search('  angular  ');

    TestBed.tick();
    const request = httpMock.expectOne(req =>
      req.url === '/api/products' &&
      req.method === 'GET' &&
      req.params.get('q') === 'angular' &&
      req.params.get('category') === 'all' &&
      req.params.get('page') === '1' &&
      req.params.get('pageSize') === '20'
    );
    expect(request.request.headers.get('Accept'))
      .toBe('application/json');

    request.flush(
      [{ id: 'p-1', name: 'Angular', priceCents: 125000 }],
      {
        status: 200,
        statusText: 'OK',
        headers: new HttpHeaders({
          'X-Total-Count': '43',
          ETag: '"revision-7"'
        })
      }
    );

    await TestBed.inject(ApplicationRef).whenStable();
    expect(catalog.view()).toEqual({
      kind: 'ready',
      products: [
        { id: 'p-1', name: 'Angular', priceCents: 125000 }
      ],
      page: 1,
      pageSize: 20,
      totalCount: 43,
      etag: '"revision-7"',
      httpStatus: 200
    });
  });
});
```

`TestBed.tick()` là cơ chế đồng bộ model/UI Angular, khác với hàm `tick()` của `fakeAsync` dành cho đồng hồ ảo. Khi test thời gian debounce, dùng fake time hoặc RxJS `TestScheduler` theo trường hợp; không thêm `setTimeout()` thực để hy vọng đủ lâu.

### 7.2. Kiểm tra response rỗng và thiếu header

```ts
it('thiếu tổng số không bị hiểu thành zero', async () => {
  catalog.search('không trùng');
  TestBed.tick();

  const req = httpMock.expectOne(r =>
    r.url === '/api/products' &&
    r.params.get('q') === 'không trùng'
  );
  req.flush([], { status: 200, statusText: 'OK' });

  await TestBed.inject(ApplicationRef).whenStable();
  const vm = catalog.view();
  expect(vm.kind).toBe('ready');
  if (vm.kind !== 'ready') return;

  expect(vm.products).toEqual([]);
  expect(vm.totalCount).toBeNull();
  expect(vm.etag).toBeNull();
});
```

Response có body `[]` và status 200 là **thành công nhưng trang rỗng**; vắng `X-Total-Count` chỉ có nghĩa **không rõ tổng số**. Hãy thử thêm header không phải số như `X-Total-Count: unknown` hoặc một số vượt `Number.MAX_SAFE_INTEGER`: view phải nhận `null`, tránh tạo `NaN` trong phân trang.

### 7.3. Kiểm tra hủy request cũ

```ts
it('hủy request cũ khi từ khóa đổi nhanh', async () => {
  catalog.search('a');
  TestBed.tick();
  const oldRequest = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('q') === 'a'
  );

  catalog.search('angular');
  TestBed.tick();
  expect(oldRequest.cancelled).toBe(true);

  const newRequest = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('q') === 'angular'
  );
  newRequest.flush(
    [{ id: 'p-2', name: 'Angular Guide', priceCents: 50000 }],
    { headers: new HttpHeaders({ 'X-Total-Count': '1' }) }
  );

  await TestBed.inject(ApplicationRef).whenStable();
  const vm = catalog.view();
  expect(vm.kind).toBe('ready');
  if (vm.kind !== 'ready') return;

  expect(vm.products.map(p => p.id)).toEqual(['p-2']);
  expect(vm.totalCount).toBe(1);
});
```

Một test lỗi riêng nên flush response `503` và xác nhận view chuyển sang `error`, không bị coi là success với danh sách rỗng. `HttpTestingController` cũng có thể mock header được server trả, nhưng **không mô phỏng hạn chế CORS của trình duyệt**: vẫn phải kiểm tra `Access-Control-Expose-Headers` nếu API khác origin.

## 8. Bẫy thực tế và cách xử lý

| Bẫy | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Tự nối `?q=A&B` | Từ khóa bị cắt, phát sinh tham số ngoài ý muốn | Dùng `params` |
| Hiểu `headers` trong request là response | Không đọc được metadata server | Dùng `resource.headers()` |
| Thiếu `X-Total-Count` mà mặc định về 0 | Hiển thị sai tổng số và phân trang | Dùng `number \| null`, validate |
| Không cấu hình CORS expose | Network thấy header, JavaScript không đọc được | Server trả `Access-Control-Expose-Headers` |
| Gọi `value()` ở trạng thái lỗi | Có thể throw khi render | Guard `error()` và `hasValue()` |
| Không reset page khi đổi category | Trang hiện tại vượt số kết quả mới | Đổi filter và page cùng một hành động |
| Dùng effect để tự subscribe HTTP | Request chồng nhau, khó hủy, khó xử lý lỗi | `httpResource` cho GET hoặc RxJS `switchMap` |
| Dùng `httpResource` để POST khi Signal đổi | Có thể lặp mutation không chủ ý | Action nghiệp vụ và `HttpClient` riêng |
| Cho mọi consumer `resource.value.set(...)` | Dễ tạo state body không đến từ server | Đóng resource trong service, expose view model |
| Đọc metadata cũ khi đang tải query mới | Tổng số và body không cùng bộ lọc | Phân biệt loading/stale rõ ràng |

## 9. Bài thực hành: danh sách đơn hàng theo trạng thái

Một dashboard truy vấn `GET /api/orders` với `status` (`'all' | 'pending' | 'paid'`), `q`, `page` và `pageSize`. Backend trả body là `Order[]`, có thể kèm `X-Total-Count` và `ETag`. Trang 1 có 20 đơn, backend trả `X-Total-Count: 42`. Với `pageSize = 20`, số trang là `Math.ceil(42 / 20) = 3`, trang 2 còn trang sau và trang 3 hết.

**Yêu cầu:**

1. Định nghĩa `OrderFilters` và một Signal giữ toàn bộ bộ lọc; tạo `httpResource` dùng object `params` phản ứng với bộ lọc.
2. Reset `page = 1` khi đổi trạng thái đơn hoặc từ khóa; bảo đảm bộ lọc mới thay request cũ.
3. Expose view model phân biệt `idle/loading/error/ready`; chỉ khi có response phù hợp mới đọc body, `headers()` và `statusCode()`.
4. Parse `X-Total-Count` an toàn. Khi header vắng hoặc không phải số, hiển thị “Không rõ tổng số” và không tự suy 0.
5. Dùng `HttpTestingController` kiểm tra bộ lọc, header trả về, lỗi và cancellation. Với backend khác origin, kiểm tra server expose header trong trình duyệt.

**Tự đối chiếu:** Khi đổi `pending → paid`, request pending đang chờ phải bị hủy; UI không nhận đơn từ kết quả pending đến muộn. HTTP 503 phải dẫn đến error state, không phải danh sách rỗng. Header `X-Total-Count: abc` phải trả tổng `null`; header `X-Total-Count: 42` cho tổng trang 3.

## 10. Checklist triển khai và kiểm thử

1. Request đọc đúng Signal bộ lọc và dùng `params` để mã hóa query.
2. Resource chỉ chạy khi bộ lọc có ý nghĩa; trạng thái chưa gửi request khác với loading.
3. Có cách phân biệt loading, error, success rỗng và dữ liệu có thật.
4. `value()` chỉ được đọc sau khi có guard phù hợp; lỗi không làm template throw.
5. Response metadata được đọc bằng `headers()`/`statusCode()`, không nhầm request headers.
6. Header tổng số được parse thành số an toàn hoặc `null`, không mặc định thiếu thành 0.
7. Backend khác origin đã expose các response header cần đọc qua CORS.
8. Khi đổi bộ lọc, request cũ bị hủy; có cơ chế debounce nếu nhập liệu quá nhanh.
9. Mutation được điều phối bằng hành động riêng; `reload()` dùng khi cần làm mới dữ liệu GET.
10. Test mô phỏng được body, response headers, HTTP status, request params, lỗi và cancellation.

## Kết luận

`httpResource()` nối trực tiếp **Signal bộ lọc → request GET → Signal trạng thái/body/headers**. Dùng request object và `params` để tạo truy vấn chính xác; dùng `isLoading()`, `error()` và `hasValue()` để đọc `value()` an toàn; dùng `headers()` cùng `statusCode()` để giải thích metadata. Tổng số bản ghi là **hợp đồng backend**, nên phải validate và expose qua CORS nếu khác origin. Khi người dùng đổi bộ lọc, resource xử lý hủy request cũ, còn `HttpTestingController` giúp kiểm chứng request, response và chuyển đổi trạng thái một cách có kiểm soát.

## Tài liệu tham khảo

- Angular, [Reactive data fetching with httpResource](https://angular.dev/guide/http/http-resource).
- Angular, [HttpResourceRef API](https://angular.dev/api/common/http/HttpResourceRef).
- Angular, [HttpResourceRequest API](https://angular.dev/api/common/http/HttpResourceRequest).
- Angular, [HTTP Client testing](https://angular.dev/guide/http/testing).
- MDN, [Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers).
