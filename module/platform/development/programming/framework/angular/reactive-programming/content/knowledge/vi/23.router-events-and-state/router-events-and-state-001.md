# Kết hợp route params, query params và dữ liệu màn hình

> **Chương:** Router và sự kiện  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

URL không chỉ cho biết người dùng đang ở màn hình nào. Với một trang sản phẩm, URL như `/products/P-42?tab=reviews&page=2&sort=newest` mang cả **danh tính tài nguyên** (`P-42`) lẫn **trạng thái điều hướng có thể chia sẻ** (tab đánh giá, trang 2, thứ tự mới nhất). Dữ liệu hiển thị lại đến từ HTTP; khi URL thay đổi, ứng dụng phải tải đúng tài nguyên, giữ các bộ lọc phù hợp, hủy yêu cầu cũ và không ghép kết quả của hai URL khác nhau.

Trong Angular, `ActivatedRoute.paramMap` và `ActivatedRoute.queryParamMap` là các Observable. Ta có thể kết hợp chúng với RxJS, dùng `switchMap()` cho HTTP mới nhất, `toSignal()` để cung cấp trạng thái cho template, và dùng `Router.navigate()` để ghi thay đổi của bộ lọc trở lại URL. Bài học này trình bày từ mô hình dữ liệu đến mã Angular, kiểm thử và những bẫy thường gặp khi URL, Signal và dữ liệu bất đồng bộ cùng thay đổi.

## 1. Phân biệt ba loại dữ liệu

Giả sử ứng dụng hỗ trợ các đường dẫn:

```text
/products/P-42
/products/P-42?tab=reviews
/products/P-42?tab=reviews&page=2&sort=highest
/products/P-77?tab=overview
```

| Nguồn | Ví dụ | Ý nghĩa và thời điểm đổi |
| --- | --- | --- |
| **Route parameter** | `productId = P-42` | Xác định đối tượng đang xem; đổi khi điều hướng sản phẩm |
| **Query parameter** | `tab=reviews`, `page=2` | Trạng thái xem có thể sao chép URL, bookmark, back/forward |
| **Dữ liệu màn hình** | `Product` và `ReviewPage` từ HTTP | Dữ liệu bất đồng bộ, có loading/error/success |
| **Local UI state** | Menu đang mở, ô đang focus | Tạm thời, thường không cần xuất hiện trong URL |

Quyết định quan trọng: **không chép mọi thứ từ URL sang các writable Signal khác rồi cập nhật qua hai chiều**. Nếu URL đã là nguồn sự thật cho `tab` và `page`, phần mã khác nên **đọc** URL và dùng navigation để sửa URL. Ngược lại, state cục bộ như việc một tooltip đang mở có thể nằm ở component mà không cần router.

```mermaid
flowchart LR
    A[URL /products/:productId] --> B[ActivatedRoute.paramMap]
    C[URL ?tab=&page=&sort=] --> D[ActivatedRoute.queryParamMap]
    B --> E[Route selection đã chuẩn hóa]
    D --> E
    E --> F[HTTP theo productId]
    E --> G[HTTP reviews theo ID + page + sort]
    F --> H[Signal dữ liệu sản phẩm]
    G --> I[Signal dữ liệu reviews]
    E --> J[Signal trạng thái URL]
    H --> K[View model an toàn]
    I --> K
    J --> K
    K --> L[Template]
```

**Hai cấp phụ thuộc:** dữ liệu sản phẩm thường chỉ phụ thuộc `productId`; danh sách đánh giá phụ thuộc `productId + tab + page + sort`. Do đó, đổi `page` không nên bắt buộc gọi lại endpoint chi tiết sản phẩm. Thiết kế dependency đúng giúp tránh request trùng và hiển thị nhất quán.

## 2. Đọc URL qua ActivatedRoute

Angular cung cấp `ActivatedRoute` tương ứng với **route đang sở hữu component/injection context**. Với cấu hình `path: 'products/:productId'`, ta đọc:

```ts
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';

@Component({
  selector: 'app-product-route-probe',
  standalone: true,
  template: '<p>Đang xem URL sản phẩm.</p>'
})
export class ProductRouteProbeComponent {
  private readonly route = inject(ActivatedRoute);

  constructor() {
    const initialId = this.route.snapshot.paramMap.get('productId');
    const initialTab = this.route.snapshot.queryParamMap.get('tab');
    console.log(initialId, initialTab);
  }
}
```

`snapshot` phản ánh **trạng thái tại một thời điểm**. Cách này hữu ích để đọc nhanh dữ liệu tại thời điểm khởi tạo, nhưng nếu Angular tái sử dụng cùng component khi chuyển `/products/P-42` sang `/products/P-77`, giá trị snapshot đã chép vào một biến ở constructor **không tự cập nhật**.

Để phản ứng với điều hướng, dùng Observable:

```ts
import { map } from 'rxjs';

const productId$ = this.route.paramMap.pipe(
  map(params => params.get('productId'))
);

const selectedTab$ = this.route.queryParamMap.pipe(
  map(query => query.get('tab') ?? 'overview')
);
```

Ở đây `paramMap` và `queryParamMap` phát dữ liệu khi các tham số tương ứng thay đổi. Các giá trị được lấy ra đều có kiểu `string | null`; TypeScript chưa thể biết mã sản phẩm hợp lệ hay trang là số nguyên.

### Path params, query params và fragment

| API | Ví dụ | Ghi chú |
| --- | --- | --- |
| `route.paramMap` | `:productId` | Đọc params của route đó; `get(name)` hoặc `getAll(name)` |
| `route.queryParamMap` | `?page=2&sort=newest` | Tham số query dùng chung URL/navigation |
| `route.fragment` | `#specifications` | Đoạn fragment, dùng cho mục tiêu điều hướng/anchor |
| `route.data` | Static data hoặc resolver result | Dữ liệu do cấu hình route và resolver cung cấp |
| `route.snapshot` | Các giá trị hiện tại | Đọc tức thời, không phải luồng thay đổi |
| `router.events` | `NavigationStart`, `NavigationEnd`, ... | Sự kiện toàn bộ quá trình điều hướng |

`paramMap` và `queryParamMap` thường tiện hơn `params` và `queryParams` kiểu object vì có API `get()`/`getAll()` rõ nghĩa; với query param lặp như `?tag=angular&tag=rxjs`, dùng `queryParamMap.getAll('tag')` khi hợp đồng ứng dụng hỗ trợ nhiều giá trị.

### Tham số ở route cha

Nếu cấu hình router lồng nhau như `/projects/:projectId/products/:productId`, component của route con có thể cần cả `projectId` ở route cha. Đừng giả định `route.paramMap` của mọi cấp luôn chứa mọi tham số; xem cách kế thừa params trong cấu hình dự án hoặc đọc từ `route.parent?.paramMap` và kết hợp theo đúng route sở hữu khóa. Khi chuyển cấp route, cần kiểm tra cách DI cấp `ActivatedRoute` cho service và component.

## 3. Chuẩn hóa và xác thực tham số từ URL

URL là **đầu vào không đáng tin cậy**. Người dùng có thể mở `?page=-10`, `?page=abc`, `?tab=unexpected`, hoặc truy cập đường dẫn có ID không hợp lệ. TypeScript không tự kiểm tra dữ liệu đến từ trình duyệt.

Ta định nghĩa kiểu đã được chuẩn hóa:

```ts
export type DetailTab = 'overview' | 'reviews';
export type ReviewSort = 'newest' | 'highest';

export interface ProductRouteSelection {
  readonly productId: string | null;
  readonly tab: DetailTab;
  readonly page: number;
  readonly sort: ReviewSort;
}

export function parseProductId(raw: string | null): string | null {
  // Ví dụ hợp đồng cho product ID trong hệ thống giả định.
  // Backend vẫn phải kiểm tra tài nguyên và phân quyền.
  return raw !== null && /^[A-Za-z0-9_-]{1,64}$/.test(raw)
    ? raw
    : null;
}

export function parsePage(raw: string | null): number {
  // Cho phép trang từ 1 đến 100 theo chính sách UX minh họa.
  if (raw === null || !/^[1-9][0-9]*$/.test(raw)) return 1;
  const value = Number(raw);
  if (!Number.isSafeInteger(value)) return 1;
  return Math.min(value, 100);
}

export function parseTab(raw: string | null): DetailTab {
  return raw === 'reviews' ? 'reviews' : 'overview';
}

export function parseSort(raw: string | null): ReviewSort {
  return raw === 'highest' ? 'highest' : 'newest';
}
```

Các giá trị mặc định trong ví dụ là **quy tắc UI**, không phải tính năng Angular áp đặt. Chúng giúp URL bất thường không làm hỏng phép tính phân trang hay sinh request với query không hợp lệ. Nếu không muốn âm thầm sửa `?page=abc` thành trang 1, ứng dụng có thể hiển thị lỗi 400/not-found hoặc điều hướng sang URL chuẩn; hãy quyết định theo yêu cầu sản phẩm.

| URL | Kết quả chuẩn hóa minh họa |
| --- | --- |
| `/products/P-42` | ID P-42, tab overview, trang 1, sort newest |
| `?tab=reviews&page=2` | Tab reviews, trang 2 |
| `?tab=unknown&page=-1` | Tab overview, trang 1 |
| `?tab=reviews&page=999` | Tab reviews, trang 100 theo giới hạn ví dụ |
| `?sort=highest` | Sort highest, chỉ có ý nghĩa khi mở reviews |

Nếu cùng một query xuất hiện nhiều lần, `get('page')` chỉ trả một giá trị; muốn hỗ trợ multi-value phải khai báo quy tắc `getAll('page')` hoặc coi URL đó không hợp lệ. Việc chuẩn hóa phải nhất quán giữa màn hình, link và backend.

## 4. Kết hợp route params và query params bằng RxJS

Vì `paramMap` và `queryParamMap` là hai Observable, dùng `combineLatest()` để lấy ảnh chụp các giá trị **mới nhất mỗi nguồn**:

```ts
import { ActivatedRoute } from '@angular/router';
import {
  combineLatest, distinctUntilChanged, map, shareReplay
} from 'rxjs';

function sameSelection(
  a: ProductRouteSelection,
  b: ProductRouteSelection
): boolean {
  return a.productId === b.productId &&
    a.tab === b.tab &&
    a.page === b.page &&
    a.sort === b.sort;
}

function makeSelectionStream(route: ActivatedRoute) {
  return combineLatest([
    route.paramMap,
    route.queryParamMap
  ]).pipe(
    map(([params, query]) => ({
      productId: parseProductId(params.get('productId')),
      tab: parseTab(query.get('tab')),
      page: parsePage(query.get('page')),
      sort: parseSort(query.get('sort'))
    } satisfies ProductRouteSelection)),
    distinctUntilChanged(sameSelection),
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

**Các bước thực thi:** `combineLatest` chờ cả hai nguồn phát ít nhất một lần; sau đó phát khi một nguồn đổi. `map` chuyển chuỗi sang dữ liệu typed và hợp lệ theo chính sách. `distinctUntilChanged` tránh xử lý lại những URL khác nhau nhưng tạo cùng giá trị chuẩn hóa. `shareReplay(1)` cho phép nhiều consumer của cùng service dùng một phép phân tích URL hiện tại.

Mã dùng toán tử `satisfies` của TypeScript để kiểm tra cấu trúc object mà không cần ép kiểu cưỡng bức. Nếu dự án dùng TypeScript phiên bản cũ không hỗ trợ `satisfies`, có thể khai báo kiểu trả về `: ProductRouteSelection` trong callback `map`.

### Cần hiểu giới hạn của combineLatest

`combineLatest([paramMap, queryParamMap])` **không phải transaction snapshot của một navigation**. Khi cả route params và query params cùng đổi trong một lần điều hướng, tùy thứ tự các nguồn phát, có thể xuất hiện tổ hợp trung gian (ID mới với query cũ, hoặc ngược lại) trước khi trạng thái mới hoàn tất. Nếu tổ hợp đó kích hoạt request ngay, có thể phát một GET ngắn hạn rồi hủy khi tổ hợp cuối đến.

Với GET truy vấn thuần, `switchMap` giúp không dùng kết quả đã lỗi thời; song nó không loại bỏ hoàn toàn mọi request trung gian. Khi ứng dụng cần **cặp params/query cùng một navigation đã kết thúc**, cân nhắc đọc `ActivatedRoute.snapshot` sau `NavigationEnd` (phần 9), hoặc xây một nguồn URL state duy nhất ở ranh giới Router.

## 5. Định nghĩa API và trạng thái dữ liệu màn hình

Màn hình sản phẩm có hai HTTP endpoint:

- `GET /api/products/:productId`: chi tiết sản phẩm, chỉ phụ thuộc `productId`.
- `GET /api/products/:productId/reviews?page=N&sort=...`: trang đánh giá, phụ thuộc ID, trang và thứ tự; chỉ cần gọi khi tab reviews đang mở.

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly description: string;
  readonly priceCents: number;
}

export interface Review {
  readonly id: string;
  readonly author: string;
  readonly rating: number;
  readonly text: string;
}

export interface ReviewPage {
  readonly items: readonly Review[];
  readonly page: number;
  readonly totalCount: number;
}

@Injectable({ providedIn: 'root' })
export class ProductDetailsApi {
  private readonly http = inject(HttpClient);

  getProduct(id: string): Observable<Product> {
    return this.http.get<Product>(
      '/api/products/' + encodeURIComponent(id)
    );
  }

  getReviews(
    id: string,
    page: number,
    sort: ReviewSort
  ): Observable<ReviewPage> {
    return this.http.get<ReviewPage>(
      '/api/products/' + encodeURIComponent(id) + '/reviews',
      { params: { page, sort } }
    );
  }
}
```

Response JSON cần được xác thực ở ranh giới API nếu nguồn không đáng tin cậy: generic `get<Product>()` chỉ cung cấp giả định kiểu cho TypeScript. Mã trên tập trung vào cách kết hợp route và request; ứng dụng thật còn phải xử lý lỗi 404, 401/403, phân trang và kiểm tra quyền ở backend.

Không dùng `Product[]` hoặc `Review[]` để vừa biểu thị “đang tải” vừa biểu thị “kết quả thành công rỗng”. Định nghĩa trạng thái tường minh:

```ts
export type LoadState<T> =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly key: string }
  | { readonly kind: 'success'; readonly key: string; readonly data: T }
  | { readonly kind: 'error'; readonly key: string; readonly message: string };

export function reviewKey(s: ProductRouteSelection): string {
  return [s.productId, s.page, s.sort].join('|');
}
```

Trường `key` gắn response với **điều kiện request**. Nó giúp chống hiện tượng khi URL đã chuyển sang sản phẩm B nhưng Signal vẫn đang giữ kết quả cuối của sản phẩm A trước khi chu kỳ RxJS/Angular mới hoàn thành. Vì ID được giới hạn ký tự và không chứa `|`, mã key minh họa không bị nhập nhằng; trong sản phẩm có khóa phức tạp, có thể dùng object đồng nhất hoặc hàm tạo key có quy tắc encoding rõ ràng.

## 6. Facade: hai luồng HTTP theo đúng phụ thuộc URL

Ta đặt logic đọc Router và gọi HTTP ở một **facade**. Component chỉ đọc Signal và yêu cầu điều hướng. Facade được cung cấp ở phạm vi route để khi người dùng rời màn hình, các subscription do `toSignal()` quản lý được dọn theo vòng đời injector đó.

### 6.1. Triển khai ProductDetailsFacade

```ts
import { Injectable, Signal, computed, inject } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map, of, startWith, switchMap
} from 'rxjs';

@Injectable()
export class ProductDetailsFacade {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(ProductDetailsApi);

  // Một nguồn chuẩn hóa URL, chia sẻ cho nhiều luồng đọc.
  private readonly selection$ = makeSelectionStream(this.route);

  readonly selection: Signal<ProductRouteSelection | null> = toSignal(
    this.selection$,
    { initialValue: null }
  );

  // Chỉ phụ thuộc productId: đổi tab/page KHÔNG gọi lại GET product.
  readonly productState: Signal<LoadState<Product>> = toSignal(
    this.selection$.pipe(
      map(selection => selection.productId),
      distinctUntilChanged(),
      switchMap(id => {
        if (id === null) {
          return of({
            kind: 'error',
            key: 'invalid-id',
            message: 'Mã sản phẩm không hợp lệ.'
          } as LoadState<Product>);
        }

        return this.api.getProduct(id).pipe(
          map(data => ({
            kind: 'success',
            key: id,
            data
          } as LoadState<Product>)),
          startWith({
            kind: 'loading',
            key: id
          } as LoadState<Product>),
          catchError(() => of({
            kind: 'error',
            key: id,
            message: 'Không tải được sản phẩm.'
          } as LoadState<Product>))
        );
      })
    ),
    { initialValue: { kind: 'idle' } as LoadState<Product> }
  );

  // Phụ thuộc productId, tab, page, sort; chỉ tải khi tab reviews mở.
  readonly reviewsState: Signal<LoadState<ReviewPage>> = toSignal(
    this.selection$.pipe(
      switchMap(selection => {
        if (selection.productId === null) {
          return of({
            kind: 'error',
            key: 'invalid-id',
            message: 'Không thể tải đánh giá khi thiếu ID.'
          } as LoadState<ReviewPage>);
        }
        if (selection.tab !== 'reviews') {
          return of({ kind: 'idle' } as LoadState<ReviewPage>);
        }

        const key = reviewKey(selection);
        return this.api
          .getReviews(
            selection.productId,
            selection.page,
            selection.sort
          )
          .pipe(
            map(data => ({
              kind: 'success',
              key,
              data
            } as LoadState<ReviewPage>)),
            startWith({
              kind: 'loading',
              key
            } as LoadState<ReviewPage>),
            catchError(() => of({
              kind: 'error',
              key,
              message: 'Không tải được đánh giá.'
            } as LoadState<ReviewPage>))
          );
      })
    ),
    { initialValue: { kind: 'idle' } as LoadState<ReviewPage> }
  );

  // Không ghép response cũ với URL mới trong view.
  readonly productView = computed<LoadState<Product>>(() => {
    const selection = this.selection();
    if (selection === null) return { kind: 'idle' };
    if (selection.productId === null) {
      return {
        kind: 'error',
        key: 'invalid-id',
        message: 'Mã sản phẩm không hợp lệ.'
      };
    }

    const state = this.productState();
    if ('key' in state && state.key === selection.productId) {
      return state;
    }
    return { kind: 'loading', key: selection.productId };
  });

  readonly reviewsView = computed<LoadState<ReviewPage>>(() => {
    const selection = this.selection();
    if (selection === null || selection.tab !== 'reviews') {
      return { kind: 'idle' };
    }
    if (selection.productId === null) {
      return {
        kind: 'error',
        key: 'invalid-id',
        message: 'Mã sản phẩm không hợp lệ.'
      };
    }

    const key = reviewKey(selection);
    const state = this.reviewsState();
    if ('key' in state && state.key === key) {
      return state;
    }
    return { kind: 'loading', key };
  });

  showReviews(): Promise<boolean> {
    return this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        tab: 'reviews',
        page: 1,
        sort: 'newest'
      },
      queryParamsHandling: 'merge'
    });
  }

  showOverview(): Promise<boolean> {
    return this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        tab: 'overview',
        page: null, // Xóa page không còn ý nghĩa ở tab overview.
        sort: null
      },
      queryParamsHandling: 'merge'
    });
  }

  goToReviewsPage(page: number): Promise<boolean> {
    if (!Number.isSafeInteger(page) || page < 1 || page > 100) {
      return Promise.resolve(false);
    }
    return this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { tab: 'reviews', page },
      queryParamsHandling: 'merge'
    });
  }

  changeReviewSort(sort: ReviewSort): Promise<boolean> {
    return this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        tab: 'reviews',
        sort,
        page: 1 // Thứ tự mới: quay về trang đầu.
      },
      queryParamsHandling: 'merge'
    });
  }
}
```

**Những điểm then chốt:**

1. `selection$` chuẩn hóa params/query params đúng một nơi. `toSignal()` cung cấp `selection()` cho template nhưng không biến nó thành một trạng thái có setter riêng.
2. `productState` chỉ đọc `productId` và dùng `distinctUntilChanged()`. Đổi `tab`, `page` hoặc `sort` **không tạo lại GET product**.
3. `reviewsState` theo dõi các tham số điều khiển review. Khi người dùng chuyển sang `overview`, `switchMap` unsubscribe request review đang chờ và trả `idle`.
4. `catchError` được đặt **bên trong `switchMap`**, nên lỗi một lần tải không làm kết thúc nguồn URL; người dùng vẫn chuyển ID, trang hoặc sort để tải tiếp được.
5. `productView`/`reviewsView` kiểm tra `key` trước khi đưa dữ liệu vào UI. Đây là bảo vệ bổ sung nếu URL đổi trước khi Signal kết quả cập nhật.
6. Hành động UI **điều hướng bằng Router**, không tự `selection.set(...)`. Nhờ vậy nút Back/Forward, deep link và URL hiển thị vẫn thống nhất.

**Lựa chọn kiến trúc:** ví dụ dùng hai luồng HTTP để tránh gọi lại chi tiết sản phẩm khi chỉ đổi trang đánh giá. Nếu nghiệp vụ yêu cầu một snapshot thống nhất từ nhiều endpoint phụ thuộc cùng một ID, có thể điều phối bằng `switchMap` + `forkJoin` rồi trả một view model tổng hợp. Nhưng nếu mọi đổi query đều kích hoạt lại cả `forkJoin`, request product không cần thiết có thể bị lặp; phải chọn key và ranh giới dữ liệu phù hợp.

### 6.2. Sơ đồ thay đổi trạng thái

```mermaid
sequenceDiagram
    participant User as Người dùng
    participant R as Angular Router
    participant F as Facade
    participant API as HTTP API
    User->>R: /products/P-42?tab=overview
    R->>F: productId=P-42, tab=overview
    F->>API: GET product P-42
    API-->>F: Product P-42
    User->>R: tab=reviews&page=1
    R->>F: productId giữ nguyên, tab=reviews
    Note over F,API: Không tải lại GET product
    F->>API: GET reviews P-42, page=1
    User->>R: page=2
    R->>F: productId=P-42, page=2
    F--xAPI: Hủy reviews page=1 nếu còn chờ
    F->>API: GET reviews P-42, page=2
    API-->>F: ReviewPage page=2
```

Trong cùng một màn hình, các đường đọc có nhu cầu khác nhau. Việc tách dependency theo endpoint vừa giảm request, vừa giúp điều kiện loading chính xác: đổi page đánh giá không nhất thiết đưa toàn bộ trang sản phẩm về loading.

## 7. Component standalone, route provider và template

Đặt facade ở **provider của route** để các thành phần bên trong route có cùng state và request owner. Cấu hình định tuyến minh họa:

```ts
import { Routes } from '@angular/router';
import { ProductDetailsComponent } from './product-details.component';
import { ProductDetailsFacade } from './product-details.facade';

export const routes: Routes = [
  {
    path: 'products/:productId',
    component: ProductDetailsComponent,
    providers: [ProductDetailsFacade]
  }
];
```

Nếu service được provide tại root, nhiều route hoặc nhiều component có thể dùng chung instance không đúng ý định. Ngược lại, nếu mỗi widget con tự `providers: [ProductDetailsFacade]`, nó có thể tạo nhiều pipeline HTTP trùng. Route-scoped provider là một lựa chọn hợp lý cho dữ liệu chỉ thuộc trang chi tiết, còn shared store toàn ứng dụng có thể đặt ở phạm vi cao hơn với cache/ownership rõ ràng.

Component chỉ đọc các giá trị:

```ts
import { Component, inject } from '@angular/core';
import { ProductDetailsFacade } from './product-details.facade';

@Component({
  selector: 'app-product-details',
  standalone: true,
  template: `
    @let selection = facade.selection();
    @if (selection) {
      <nav aria-label="Các phần của sản phẩm">
        <button type="button"
                (click)="facade.showOverview()">
          Tổng quan
        </button>
        <button type="button"
                (click)="facade.showReviews()">
          Đánh giá
        </button>
      </nav>
    }

    @let product = facade.productView();
    @switch (product.kind) {
      @case ('idle') {
        <p>Đang xác định sản phẩm...</p>
      }
      @case ('loading') {
        <p role="status">Đang tải sản phẩm...</p>
      }
      @case ('error') {
        <p role="alert">{{ product.message }}</p>
      }
      @case ('success') {
        <h1>{{ product.data.name }}</h1>
        <p>{{ product.data.description }}</p>
      }
    }

    @if (selection?.tab === 'reviews') {
      @let reviews = facade.reviewsView();
      @switch (reviews.kind) {
        @case ('loading') {
          <p role="status">Đang tải đánh giá...</p>
        }
        @case ('error') {
          <p role="alert">{{ reviews.message }}</p>
        }
        @case ('success') {
          @for (review of reviews.data.items; track review.id) {
            <p>{{ review.author }}: {{ review.text }}</p>
          } @empty {
            <p>Chưa có đánh giá nào.</p>
          }
          <p>Trang {{ reviews.data.page }}</p>
          <button
            type="button"
            [disabled]="reviews.data.page <= 1"
            (click)="facade.goToReviewsPage(reviews.data.page - 1)">
            Trang trước
          </button>
          <button
            type="button"
            [disabled]="reviews.data.page * 10 >= reviews.data.totalCount"
            (click)="facade.goToReviewsPage(reviews.data.page + 1)">
            Trang sau
          </button>
        }
        @default {
          <p>Chọn tab Đánh giá để xem.</p>
        }
      }
    }
  `
})
export class ProductDetailsComponent {
  readonly facade = inject(ProductDetailsFacade);
}
```

Ở ví dụ này, server được giả định có **pageSize = 10** khi trả trang đánh giá; trong ứng dụng thật hãy đặt pageSize thành một phần của hợp đồng API và type `ReviewPage` thay vì hard-code nếu backend cho phép đổi kích thước trang. Template phân biệt `success([])` với loading và error, nên chỉ sau khi GET thành công với `items: []` mới hiển thị “Chưa có đánh giá”.

**Ghi chú kiểu dữ liệu:** `@let`, `@if`, `@switch` và `@for` là cú pháp control flow của Angular hiện đại. Ở dự án Angular cũ, dùng `*ngIf`/`*ngFor`/`ngSwitch` tương ứng và import những directive cần thiết.

## 8. Đồng bộ URL khi người dùng đổi bộ lọc

Một lỗi thiết kế phổ biến là:

```ts
// Anti-pattern: page trong component đổi,
// nhưng URL vẫn giữ ?page=1.
const page = signal(1);
function nextPage() {
  page.update(n => n + 1);
}
```

Người dùng sao chép URL cho người khác thì trang 2 không được khôi phục; Back/Forward cũng không phản ánh thay đổi. Nếu phân trang là state cần bookmark, hãy cập nhật **URL** và để pipeline Router tự xử lý.

```ts
// Trong class có Router và ActivatedRoute đã inject.
await router.navigate([], {
  relativeTo: route,
  queryParams: { tab: 'reviews', page: 3 },
  queryParamsHandling: 'merge'
});
```

Ý nghĩa options:

| Option | Vai trò |
| --- | --- |
| `[]` với `relativeTo` | Điều hướng tương đối mà không đổi path segment hiện tại |
| `queryParams` | Tập query params muốn thay đổi |
| `queryParamsHandling: 'merge'` | Giữ query params khác không được đề cập |
| `queryParamsHandling: 'replace'` hoặc không truyền | Thay query params theo những gì cung cấp |
| `replaceUrl: true` | Thay entry lịch sử hiện tại thay vì thêm một entry mới |
| `queryParams: { page: null }` | Xóa một query param khi merge, theo hành vi router |

**Chọn chính sách history:** Chuyển tab và chuyển trang thường đáng lưu thành lịch sử để Back trở về trang trước. Với bộ lọc gõ từng ký tự, có thể dùng `replaceUrl: true` hoặc debounce trước khi cập nhật URL, tránh tạo hàng chục mục history. Chính sách này tùy UX, không phải quy tắc Angular bắt buộc.

**Với `merge`:** Các query params cũ được giữ lại. Điều này có lợi khi cùng một màn hình có nhiều bộ lọc, nhưng cũng có thể giữ những tham số không còn ý nghĩa. Khi đổi tab, hãy chủ động xóa `page` hoặc `sort` nếu chúng không hợp lệ ở tab mới; không mặc định “merge tất cả” là đúng.

### Đồng bộ có thể tạo vòng lặp nếu viết hai chiều

Không nên đồng thời làm cả hai việc không có điều kiện:

```ts
// Ví dụ chống chỉ định:
// route.queryParamMap.subscribe(q => pageSignal.set(Number(q.get('page'))));
// effect(() => router.navigate([], { queryParams: { page: pageSignal() } }));
```

Cặp này có thể sinh navigation lặp, mất trạng thái khi có nhiều tham số và khó xử lý lỗi. Nếu URL là nguồn sự thật, component chỉ cần **đọc URL và điều hướng khi có ý định cập nhật**. Nếu cần draft cục bộ (ví dụ người dùng chỉnh nhiều bộ lọc trước khi bấm Áp dụng), hãy giữ draft riêng có vòng đời rõ, và chỉ viết draft lên URL khi người dùng xác nhận.

## 9. Router.events khi cần snapshot sau điều hướng

`router.events` phát nhiều loại sự kiện:

```text
NavigationStart
RoutesRecognized
GuardsCheckStart / GuardsCheckEnd
ResolveStart / ResolveEnd (nếu có resolver)
ActivationStart / ActivationEnd (tùy route)
NavigationEnd hoặc NavigationCancel / NavigationError / NavigationSkipped
```

Không nên coi một sự kiện `NavigationStart` là bằng chứng URL mới đã được kích hoạt hoặc dữ liệu mới đã sẵn sàng. Navigation có thể bị hủy bởi guard, lỗi resolver hoặc chuyển hướng. Nếu mục tiêu là đọc **cặp params và query params sau navigation thành công**, dùng `NavigationEnd`:

```ts
import {
  ActivatedRoute, NavigationEnd, Router
} from '@angular/router';
import { filter, map } from 'rxjs';

const navigationSelection$ = router.events.pipe(
  filter((event): event is NavigationEnd =>
    event instanceof NavigationEnd
  ),
  map(() => {
    // route là ActivatedRoute sở hữu productId của màn hình này.
    const params = route.snapshot.paramMap;
    const query = route.snapshot.queryParamMap;
    return {
      productId: parseProductId(params.get('productId')),
      tab: parseTab(query.get('tab')),
      page: parsePage(query.get('page')),
      sort: parseSort(query.get('sort'))
    } satisfies ProductRouteSelection;
  }),
  distinctUntilChanged(sameSelection)
);
```

Đây là một **chiến lược khác** khi cần snapshot sau khi navigation kết thúc. Luồng này chỉ phát với navigation hoàn thành **sau khi subscription được tạo**. Nếu service được tạo khi trang đã active và không còn navigation mới, phải có một phương án đọc trạng thái ban đầu, ví dụ snapshot được kiểm tra tại lúc khởi tạo và `startWith` hoặc một cơ chế khởi tạo riêng:

```ts
function readCurrentSelection(
  route: ActivatedRoute
): ProductRouteSelection {
  const params = route.snapshot.paramMap;
  const query = route.snapshot.queryParamMap;
  return {
    productId: parseProductId(params.get('productId')),
    tab: parseTab(query.get('tab')),
    page: parsePage(query.get('page')),
    sort: parseSort(query.get('sort'))
  };
}

// Có thể dùng giá trị đọc được ngay tại thời điểm tạo stream.
const currentAfterNavigation$ = router.events.pipe(
  filter((event): event is NavigationEnd =>
    event instanceof NavigationEnd
  ),
  map(() => readCurrentSelection(route)),
  startWith(readCurrentSelection(route)),
  distinctUntilChanged(sameSelection)
);
```

**Lưu ý khi khởi tạo sớm:** Nếu route/service được tạo **trước khi navigation kích hoạt xong**, snapshot ban đầu có thể chưa đủ dữ liệu. Trường hợp đó cần guard cho ID thiếu và tránh request sai, hoặc chỉ phát snapshot sau navigation đã hoàn tất. Khi dùng router events toàn cục cho một component route lồng nhau, xác định đúng `ActivatedRoute` được kích hoạt (có thể phải tìm child route trong cây RouterState); không lấy mặc định `router.routerState.root.snapshot.paramMap` rồi cho rằng nó chứa mọi ID.

### Sự kiện không đồng nghĩa dữ liệu màn hình đã tải

`NavigationEnd` cho biết router điều hướng thành công, **không** cho biết HTTP request riêng được kích hoạt bởi facade đã hoàn thành. UI vẫn cần trạng thái loading/error/success của dữ liệu. `ActivatedRoute.data` chứa static data/resolved data theo hợp đồng route, nhưng resolver có thể chặn navigation cho tới khi hoàn thành; không phải mọi màn hình cần resolver, đặc biệt khi muốn render loading state ngay.

## 10. Những kiểu lỗi và cách xử lý

### 10.1. Route thay đổi nhưng component vẫn dùng ID cũ

```ts
// Không nên chép một lần rồi dùng mãi:
const id = route.snapshot.paramMap.get('productId');

// Nếu route được tái sử dụng, id này không tự cập nhật.
```

Giải pháp là subscribe `route.paramMap` thông qua RxJS/`AsyncPipe` hoặc tạo Signal một lần với `toSignal()`, tùy nhu cầu. Không tạo nhiều subscription trong các method event handler.

### 10.2. Đổi tab lại tải toàn bộ sản phẩm

Nếu `switchMap` gọi `getProduct()` trực tiếp sau `combineLatest([paramMap, queryParamMap])`, mỗi thay đổi `page` cũng có thể gọi lại product GET. Hãy **tách nhánh theo dependency thực** và `distinctUntilChanged()` trên ID riêng, như trong facade.

### 10.3. Lỗi cũ làm mất khả năng điều hướng tiếp

```ts
// Nên đặt catchError trong inner Observable:
productId$.pipe(
  switchMap(id => api.getProduct(id).pipe(
    catchError(() => of(null))
  ))
);
```

Ở đây `null` chỉ là minh họa xử lý lỗi đơn giản; UI thật nên dùng union lỗi có ý nghĩa. Nếu `catchError` nằm ngoài toàn bộ chuỗi mà lỗi làm Observable ngoài complete, các ID tiếp theo có thể không còn được xử lý. Lỗi một request không nên tự động kết thúc khả năng chọn tài nguyên mới.

### 10.4. Dữ liệu HTTP về không theo thứ tự

Request A có thể về **sau** B. Nếu tự subscribe riêng từng lần và `set(product)` khi response về, dữ liệu A có thể ghi đè B. `switchMap` hủy nhánh A khi ID mới phát, kết quả A không còn cập nhật state qua subscription đã hủy.

### 10.5. Parse trang bằng `Number(query.get('page'))` không kiểm tra

`Number(null)` bằng 0, `Number('abc')` là `NaN` và số rất lớn có thể mất độ chính xác. Kiểm tra cú pháp, tính nguyên an toàn và giới hạn trang trước khi gọi HTTP.

### 10.6. Không phân biệt URL state với form draft

Ô nhập tìm kiếm có thể đang chứa một từ khóa người dùng **chưa bấm áp dụng**. Đây là local draft, không nhất thiết được ghi lên URL từng ký tự. Khi bấm Áp dụng, cập nhật URL; request chạy theo URL và Back/Forward khôi phục bộ lọc đã áp dụng. Tránh tự đồng bộ hai chiều mà không định nghĩa rõ thời điểm commit.

### 10.7. Tin URL thay thế kiểm tra quyền

Ngay cả `/products/P-42` hợp lệ về cú pháp vẫn có thể trỏ tới sản phẩm không tồn tại hoặc không được phép xem. Backend phải kiểm tra quyền cho từng GET, còn UI phải xử lý `404`/`403` theo hợp đồng. Param validation ở frontend chỉ giảm lỗi không cần thiết, không phải cơ chế bảo mật.

## 11. Kiểm thử route params/query params và HTTP

Để kiểm tra logic điều phối độc lập, có thể **giả lập `ActivatedRoute` bằng các `BehaviorSubject<ParamMap>`**. Khi phát ID hoặc query mới, facade phản ứng theo cùng cơ chế như lúc Router thật phát thay đổi. `HttpTestingController` giúp khẳng định đúng request, hủy request cũ và không tải lại endpoint không phụ thuộc.

### 11.1. Setup unit test với route giả

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  ActivatedRoute,
  ParamMap,
  convertToParamMap,
  provideRouter
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';

describe('ProductDetailsFacade', () => {
  let params$: BehaviorSubject<ParamMap>;
  let query$: BehaviorSubject<ParamMap>;
  let facade: ProductDetailsFacade;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    params$ = new BehaviorSubject<ParamMap>(
      convertToParamMap({ productId: 'P-1' })
    );
    query$ = new BehaviorSubject<ParamMap>(
      convertToParamMap({ tab: 'overview' })
    );

    TestBed.configureTestingModule({
      providers: [
        ProductDetailsFacade,
        ProductDetailsApi,
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: params$.asObservable(),
            queryParamMap: query$.asObservable()
          }
        }
      ]
    });

    facade = TestBed.inject(ProductDetailsFacade);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('GET product theo ID, không GET reviews ở overview', () => {
    const product = httpMock.expectOne('/api/products/P-1');
    product.flush({
      id: 'P-1',
      name: 'Sản phẩm 1',
      description: 'Mô tả',
      priceCents: 120000
    });

    expect(facade.productView().kind).toBe('success');
    expect(facade.reviewsView().kind).toBe('idle');
    httpMock.expectNone(r => r.url.endsWith('/reviews'));
  });
});
```

`BehaviorSubject` phát giá trị hiện tại đồng bộ khi facade subscribe. Với pipeline không đặt scheduler bất đồng bộ, GET có thể được tạo ngay lúc inject facade. Nếu thay `BehaviorSubject` bằng Router thật hoặc bổ sung `toObservable(signal)` vào pipeline, cần kiểm tra thời điểm phát trong test và có thể gọi `TestBed.tick()` để đồng bộ các tác vụ Angular đang chờ.

### 11.2. Đổi query chỉ tải reviews, không tải lại product

```ts
it('đổi tab/page không gọi lại GET product', () => {
  httpMock.expectOne('/api/products/P-1').flush({
    id: 'P-1',
    name: 'Sản phẩm 1',
    description: 'Mô tả',
    priceCents: 120000
  });

  query$.next(convertToParamMap({
    tab: 'reviews',
    page: '2',
    sort: 'highest'
  }));

  // Nếu productState phụ thuộc nhầm query params,
  // expectNone sẽ phát hiện một GET product dư thừa.
  httpMock.expectNone('/api/products/P-1');

  const reviewsReq = httpMock.expectOne(req =>
    req.url === '/api/products/P-1/reviews' &&
    req.method === 'GET' &&
    req.params.get('page') === '2' &&
    req.params.get('sort') === 'highest'
  );
  reviewsReq.flush({
    page: 2,
    totalCount: 25,
    items: [{ id: 'R-2', author: 'An', rating: 5, text: 'Tốt' }]
  });

  const state = facade.reviewsView();
  expect(state.kind).toBe('success');
  if (state.kind !== 'success') return;
  expect(state.data.page).toBe(2);
  expect(state.data.items[0].id).toBe('R-2');
});
```

Test chứng minh **sự phân chia dependency** quan trọng hơn việc chỉ xác minh kết quả cuối. Nếu cả GET product và GET review đều chạy lại khi query đổi, UI có thể vẫn hiển thị đúng nhưng gây request thừa.

### 11.3. Đổi ID khi request cũ còn chờ

```ts
it('hủy các request theo ID cũ', () => {
  // Ban đầu P-1 overview -> một GET product.
  const oldProduct = httpMock.expectOne('/api/products/P-1');

  // Sang tab reviews trước khi product GET hoàn thành.
  query$.next(convertToParamMap({
    tab: 'reviews',
    page: '1',
    sort: 'newest'
  }));
  const oldReviews = httpMock.expectOne(
    '/api/products/P-1/reviews?page=1&sort=newest'
  );

  params$.next(convertToParamMap({ productId: 'P-2' }));

  expect(oldProduct.cancelled).toBe(true);
  expect(oldReviews.cancelled).toBe(true);

  const newProduct = httpMock.expectOne('/api/products/P-2');
  const newReviews = httpMock.expectOne(req =>
    req.url === '/api/products/P-2/reviews' &&
    req.params.get('page') === '1'
  );

  // Chỉ flush response mới; dữ liệu cũ không được dùng.
  newProduct.flush({
    id: 'P-2',
    name: 'Sản phẩm 2',
    description: 'Đã đổi ID',
    priceCents: 250000
  });
  newReviews.flush({ page: 1, totalCount: 0, items: [] });

  const product = facade.productView();
  expect(product.kind).toBe('success');
  if (product.kind !== 'success') return;
  expect(product.data.id).toBe('P-2');
});
```

Ở test này, `query$.next(...)` và `params$.next(...)` được phát riêng để chủ động mô phỏng điều hướng. Khi dùng Router thật, các nguồn có thể phát trong cùng một navigation; hành vi trung gian cần được cân nhắc như phần 4 đã nêu. Test thêm `query$.next({ page: 'abc' })` để xác nhận `parsePage()` trả 1 và request không mang `NaN`.

### 11.4. Integration test với RouterTestingHarness

Test trên kiểm tra facade và HTTP với `ActivatedRoute` giả. Để chứng minh **Router.navigate() thật sự tạo URL và phát query params**, có thể dùng `RouterTestingHarness` với `provideRouter()`, một component probe và API fake trả Observable đồng bộ:

```ts
import { Component, inject } from '@angular/core';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

@Component({
  standalone: true,
  template: '<p>{{ facade.selection()?.page }}</p>'
})
class RouteProbeComponent {
  readonly facade = inject(ProductDetailsFacade);
}

it('Back/Forward và URL cập nhật qua Router', async () => {
  const fakeApi = {
    getProduct: (id: string) =>
      of({ id, name: id, description: '', priceCents: 0 }),
    getReviews: (_id: string, page: number, _sort: ReviewSort) =>
      of({ page, totalCount: 0, items: [] })
  };

  TestBed.configureTestingModule({
    providers: [
      provideRouter([{
        path: 'products/:productId',
        component: RouteProbeComponent,
        providers: [ProductDetailsFacade]
      }]),
      { provide: ProductDetailsApi, useValue: fakeApi }
    ]
  });

  const harness = await RouterTestingHarness.create();
  const component = await harness.navigateByUrl(
    '/products/P-1?tab=reviews&page=2',
    RouteProbeComponent
  );
  expect(component.facade.selection()?.page).toBe(2);

  await component.facade.goToReviewsPage(3);
  expect(component.facade.selection()?.page).toBe(3);
});
```

Ví dụ harness kiểm tra hai lần điều hướng và phản ứng của facade; thao tác Back/Forward thực tế có thể được kiểm tra thêm qua history/router trong integration hoặc E2E tùy môi trường. Với `RouterTestingHarness`, nên giữ API fake để test điều hướng không bị phụ thuộc thời gian mạng. Một test riêng dùng `HttpTestingController` thích hợp hơn để xác minh request/cancellation.

## 12. Router, Signals và NgRx: chọn nguồn sự thật

| Dữ liệu | Nguồn thường phù hợp | Tránh |
| --- | --- | --- |
| ID đang xem | URL path param | Lưu bản sao ID vào store rồi quên cập nhật khi Back |
| Tab/trang/sort muốn bookmark | URL query params | Dùng local state độc lập nhưng URL không đổi |
| Ô tìm kiếm chưa bấm Áp dụng | Local form/Signal | Navigation mỗi ký tự nếu sản phẩm không muốn |
| Chi tiết sản phẩm | HTTP resource, facade hoặc NgRx entity state | Đọc một lần rồi không xử lý ID mới |
| Sản phẩm đã cache cho nhiều màn | Shared service/NgRx với key và invalidation | Cache không phân biệt tài khoản hoặc query |
| Trạng thái modal tạm | Local Signal | Đưa mọi UI flag vào URL nếu không có nhu cầu chia sẻ |

Nếu dự án có NgRx, route selection có thể được lấy từ Angular Router thông qua facade/observable hoặc sử dụng tích hợp Router Store của NgRx khi đã cấu hình đúng. Selector trong NgRx chỉ nên dẫn xuất góc nhìn từ dữ liệu cần thiết, không tự tạo một bản sao có thể ghi của `productId` nếu URL mới là nguồn sự thật. Action tải dữ liệu cần có key (ID/filter) và chính sách bỏ kết quả lỗi thời; NgRx Effects thường dùng `switchMap` cho tác vụ hiển thị tài nguyên mới nhất.

Khi dùng `httpResource()`, có thể đặt request builder phụ thuộc một Signal route selection. Tuy nhiên chú ý **mỗi resource có dependency riêng**: resource product chỉ đọc ID; resource reviews đọc ID, trang, sort và trả `undefined` khi không mở tab reviews. Không tạo request mutation chỉ vì query param đổi.

## 13. Tình huống thực hành: dashboard báo cáo theo tổ chức

Ứng dụng có route `/organizations/:organizationId/reports/:reportId?period=month&page=2&sort=desc`. Backend hỗ trợ:

- `GET /api/organizations/:organizationId/reports/:reportId` trả metadata báo cáo.
- `GET /api/organizations/:organizationId/reports/:reportId/rows?period=...&page=...&sort=...` trả danh sách dòng báo cáo có phân trang.

Người dùng chuyển trang hoặc kỳ báo cáo, sau đó bấm Back để quay về bộ lọc cũ. Có thể mở báo cáo khác mà không rời component. Một số response đến chậm hơn request mới, và người dùng có thể nhập query bất hợp lệ.

**Yêu cầu thực hành:**

1. Xác định rõ `organizationId` và `reportId` thuộc route cấp nào; đọc đúng `paramMap` của route sở hữu chúng, không giả định ID cha luôn nằm trong params của route con.
2. Chuẩn hóa `period` thành enum, `page` thành số nguyên dương và `sort` thành enum trước khi gọi API.
3. Tạo một nguồn selection từ path/query params. Dùng `distinctUntilChanged` theo key phù hợp để endpoint metadata **không gọi lại** khi chỉ `page` hoặc `sort` đổi.
4. Tạo luồng rows riêng phụ thuộc đủ tổ chức, báo cáo, kỳ, trang và thứ tự; `switchMap` hủy request cũ khi một khóa thay đổi.
5. Chuyển bộ lọc bằng `Router.navigate()` và `queryParamsHandling: 'merge'`; khi đổi `period`, reset `page = 1`.
6. Công bố state `idle/loading/success/error` dưới dạng Signal hoặc selector. Không hiển thị rows của báo cáo cũ dưới tiêu đề báo cáo mới; guard theo key hoặc gộp view model tương ứng.
7. Viết test bằng `HttpTestingController`: thay page chỉ GET rows; đổi report ID hủy cả hai GET đang chờ; lỗi một GET không làm hỏng điều hướng tiếp theo.

**Dữ kiện tự đối chiếu:** giả sử ban đầu ở tổ chức `ORG-7`, báo cáo `R-12`, `period=month`, `page=2`, `sort=desc`. Người dùng đổi `page=3`: chỉ gọi lại endpoint rows của cùng báo cáo. Người dùng đổi sang `R-13`: metadata và rows của R-13 phải được tải, còn request R-12 đang chờ không được phép ghi đè giao diện. Nếu `page=-8` hoặc `page=abc`, quy tắc parse đưa về 1 (hoặc hiển thị lỗi theo chính sách nhóm đã chọn), không gửi `NaN`. Khi bấm Back, URL khôi phục bộ lọc trước đó; code không cần một biến `previousPage` độc lập để tự đồng bộ.

## 14. Checklist triển khai

1. **Phân loại đúng dữ liệu:** route param là identity, query param là URL UI state, HTTP là dữ liệu bất đồng bộ, draft cục bộ có owner riêng.
2. **Đọc qua Observable khi route có thể đổi:** tránh chỉ chụp `snapshot` ở constructor rồi dùng mãi.
3. **Xác định route sở hữu param:** với route lồng nhau, kiểm tra `parent` hoặc chính sách kế thừa.
4. **Chuẩn hóa input URL:** ID, trang, enum, multi-value và giới hạn phải có quy tắc.
5. **Kết hợp nguồn đúng semantics:** `combineLatest` cho latest values; cân nhắc `NavigationEnd` nếu cần snapshot sau một navigation thành công.
6. **Tách key phụ thuộc HTTP:** ID đổi thì tải sản phẩm; page/sort đổi chỉ tải danh sách tương ứng.
7. **Hủy request cũ:** `switchMap` cho truy vấn mới nhất, không dùng nested `subscribe`.
8. **Đừng ghép response cũ với URL mới:** dùng request key hoặc view model nhất quán khi đang chuyển trang.
9. **UI biểu diễn đủ trạng thái:** idle/loading/success rỗng/error là các tình huống khác nhau.
10. **Viết URL qua Router:** `navigate`, `relativeTo` và `queryParamsHandling`; tránh hai-way sync effect không kiểm soát.
11. **Chọn history UX rõ ràng:** Back/Forward, deep link, `replaceUrl` khi cần, xóa query không còn ý nghĩa.
12. **Quản lý subscription và DI scope:** `toSignal` một lần trong facade/route owner, không tạo mới trong template.
13. **Kiểm thử HTTP và Router riêng:** fake route + `HttpTestingController` cho cancellation/key; RouterTestingHarness cho navigation.
14. **Không tin URL về bảo mật:** backend luôn kiểm tra tồn tại, quyền và dữ liệu ngoài.

## Kết luận

Kết hợp route params, query params và dữ liệu màn hình trong Angular bắt đầu từ **xác định nguồn sự thật và quan hệ phụ thuộc**. `ActivatedRoute.paramMap` cho danh tính tài nguyên; `queryParamMap` cho trạng thái điều hướng có thể chia sẻ; `combineLatest` và `distinctUntilChanged` cung cấp selection có kiểu; `switchMap` hủy truy vấn lỗi thời; `toSignal` đưa trạng thái HTTP về giao diện. Hãy tách mỗi endpoint theo những tham số **thực sự ảnh hưởng đến nó**, guard response theo key và dùng `Router.navigate()` khi người dùng thay filter, thay vì duy trì nhiều bản state URL độc lập. Kết hợp kiểm thử request/cancellation với kiểm thử navigation giúp màn hình hoạt động đúng khi đổi URL, Back/Forward, loading, lỗi và dữ liệu về không đúng thứ tự — những yêu cầu cốt lõi của `ANGULAR_REACTIVE_PROGRAMMING`.

## Tài liệu tham khảo

- Angular — [Read route state](https://angular.dev/guide/routing/read-route-state): `ActivatedRoute`, path parameters, query parameters và route data.
- Angular — [Navigate to routes](https://angular.dev/guide/routing/navigate-to-routes): `Router.navigate()`, query params và điều hướng tương đối.
- Angular — [Router events](https://angular.dev/guide/routing/lifecycle-and-events): vòng đời điều hướng và `NavigationEnd`.
- Angular — [Routing testing](https://angular.dev/guide/routing/testing): `RouterTestingHarness` và kiểm thử điều hướng.
- Angular — [RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal()`, `toObservable()` và vòng đời của luồng.
