# Chuyển thay đổi tham số thành tải dữ liệu có hủy yêu cầu cũ

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Router chính là một nguồn dữ liệu phản ứng quan trọng: đường dẫn `/catalog/10?page=1` có thể đổi thành `/catalog/20?page=2` trong khi component vẫn được Angular tái sử dụng và HTTP cũ còn đang chạy.

Nếu chỉ lấy `ActivatedRoute.snapshot` ở một thời điểm hoặc tự `subscribe()` mỗi lần tham số đổi rồi lồng thêm `http.get(...).subscribe()`, kết quả của đường dẫn cũ có thể trở về muộn và ghi đè dữ liệu của đường dẫn hiện hành. Bài thuộc chương **Router và sự kiện**, tập trung vào cách **chuyển thay đổi tham số thành tải dữ liệu có hủy yêu cầu cũ** bằng `paramMap`, `queryParamMap`, `distinctUntilChanged` và `switchMap`; đưa kết quả vào Signal hoặc template, dọn subscription đúng vòng đời, và viết test chứng minh request cũ không còn được theo dõi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `route.snapshot.paramMap` với `route.paramMap`, `queryParamMap` và luồng `Router.events`.
2. Xác định chính xác param nào ảnh hưởng đến request; chuẩn hóa, validate và so sánh **khóa tải dữ liệu** trước khi gọi HTTP.
3. Dùng `switchMap` để chuyển từ một khóa route sang **HTTP GET mới nhất**, đồng thời hủy subscription của GET cũ.
4. Giữ riêng `idle/invalid/loading/success/error` thay vì đặt dữ liệu cũ vào nhầm màn hình mới.
5. Kết nối stream với `toSignal`/`computed` hoặc `AsyncPipe` trong một owner đúng scope, không subscribe HTTP lồng nhau.
6. Xử lý route cha/con, query params, refresh cùng URL, các navigation bị cancel và race condition.
7. Chọn chính sách khác cho **command ghi dữ liệu**: `switchMap` không phải lựa chọn mặc định cho mọi POST/PATCH.
8. Viết test dùng `BehaviorSubject`, `HttpTestingController` và kiểm tra `TestRequest.cancelled` khi chuyển route.

## 2. Tình huống: điều hướng nhanh nhưng HTTP đến chậm

Giả sử trang danh mục có URL:

```text
/catalog/10?page=1&sort=name
          │       │          │
      categoryId  page        sort
         path     query       query
```

Người dùng chuyển sang danh mục 20 trước khi GET danh mục 10 hoàn thành:

```text
t0  URL catalog/10   → GET A (/categories/10/products) đang chờ
t1  URL catalog/20   → GET B (/categories/20/products) bắt đầu
t2  GET B trả 200    → UI hiển thị danh mục 20
t3  GET A trả 200    → KẾT QUẢ LỖI THỜI
```

Nếu hai request được subscribe độc lập rồi cùng `products.set(...)`, response A ở `t3` có thể ghi đè danh mục 20. Cần đặt **request hiện hành dưới quyền sở hữu của một stream phụ thuộc route**, để khi khóa route mới phát ra, subscription GET cũ bị hủy.

### 2.1. Hai luồng khác nhau

| Luồng | Dữ liệu biểu diễn | Nhiệm vụ |
| --- | --- | --- |
| **Tham số route** | Category ID, page, sort hiện hành. | Xác định **đang xem gì**. |
| **HTTP GET** | Kết quả tải ứng với chính bộ tham số đó. | Lấy **dữ liệu đang xem**. |
| **View state** | Loading/success/error gắn với bộ tham số. | Hiển thị **đúng trạng thái cho đúng URL**. |
| **Command ghi** | Yêu cầu tạo/sửa/xóa dữ liệu. | Có chính sách xử lý/ACK **riêng**, không tự bỏ lệnh. |

Điều hướng là **nguồn sự kiện/thay đổi state**, không phải bằng chứng server đã trả dữ liệu. Một URL mới dẫn đến một *ý định đọc*, còn response từ server là một sự kiện khác đến sau.

## 3. `snapshot` đọc một thời điểm; `paramMap` phát qua các lần điều hướng

### 3.1. Cách dễ bỏ sót thay đổi

```ts
// Trong Angular component có route: ActivatedRoute.
const idAtCreation = route.snapshot.paramMap.get('categoryId');

// idAtCreation chỉ là một snapshot.
// Nếu Router tái sử dụng component khi /catalog/10 → /catalog/20,
// biến này không tự cập nhật thành 20.
```

`snapshot` hữu ích khi bạn **chủ đích chỉ cần dữ liệu tại thời điểm đó**, nhưng không phải nguồn reactive chính cho một component tiếp tục sống qua các thay đổi URL.

### 3.2. Đọc tham số qua Observable

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

@Component({
  selector: 'app-route-param-inspect',
  standalone: true,
  template: `<p>Kiểm tra console để xem category ID.</p>`
})
export class RouteParamInspectComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.route.paramMap.pipe(
      map(params => params.get('categoryId')),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(id => console.log('Category ID:', id));
  }
}
```

Ở đây `paramMap` phát `ParamMap` cho những thay đổi path parameters của **ActivatedRoute này**. `params.get('categoryId')` có kiểu `string | null`, không phải `number`. Nếu parameter nằm ở **route cha**, phải truy cập `route.parent?.paramMap` hoặc thiết kế scope route tương ứng; không giả định mọi parameter đều nằm ở route con đang inject.

`queryParamMap` biểu diễn tham số truy vấn như `?page=2&sort=price`. Hai loại param có thể cùng ảnh hưởng một HTTP GET, vì vậy thường cần kết hợp chúng thành **một khóa yêu cầu**.

### 3.3. `Router.events` không phải nguồn tối giản cho GET theo param

`Router.events` phát nhiều lớp sự kiện điều hướng: `NavigationStart`, `RoutesRecognized`, `GuardsCheckStart`, `NavigationEnd`, `NavigationCancel`, `NavigationError`, v.v. Chúng hữu ích cho loading indicator toàn ứng dụng, telemetry hoặc nghiệp vụ theo navigation lifecycle, nhưng thường không cần dùng trực tiếp nếu chỉ muốn tải sản phẩm theo `ActivatedRoute.paramMap`.

Một `NavigationStart` có thể được **hủy bởi guard**, redirect hoặc navigation mới. Nếu gọi API ngay theo URL tại `NavigationStart`, bạn có thể tải dữ liệu cho một route **chưa bao giờ được kích hoạt**. Với dữ liệu thuộc component route đang active, ưu tiên luồng param đã được Angular cung cấp.

## 4. Bản đồ toán tử: route → key → GET → view state

```text
ActivatedRoute.paramMap ────┐
                            ├─ combineLatest ─ map(parse/validate)
ActivatedRoute.queryParamMap┘                  │
                                               ▼
                                      distinctUntilChanged
                                               │
                                        route selection
                                               │
                                  optional refresh trigger
                                               │
                                           switchMap
                                    ┌──────────┴──────────┐
                                invalid route         valid route
                                    │                      │
                              invalid state           HttpClient.get
                                                           │
                                            map(success) / catchError
                                                           │
                                                     startWith(loading)
                                                           │
                                                      toSignal / async
                                                           │
                                                     Angular template
```

Mỗi toán tử có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
| --- | --- |
| `combineLatest` | Ghép giá trị **mới nhất** của path và query params sau khi mỗi nguồn đã phát. |
| `map` | Parse ID/page/sort, loại input không hợp lệ, tạo khóa có kiểu. |
| `distinctUntilChanged` | Không refetch chỉ vì Router phát lại một tập param **tương đương theo hợp đồng tải dữ liệu**. |
| `switchMap` | Khi khóa mới xuất hiện, **unsubscribe inner GET cũ**, subscribe GET mới. |
| `startWith({status:'loading'})` | Phát loading **cho từng GET hợp lệ**, không để success cũ đứng yên như dữ liệu route mới. |
| `catchError` **trong inner** | Biến lỗi một request thành view state; luồng param bên ngoài tiếp tục hoạt động. |
| `toSignal`/`AsyncPipe` | Sở hữu subscription ở đúng injection context/view lifecycle. |

**Điểm cốt lõi:** Việc viết `http.get()` bên trong `switchMap` **chưa làm request chạy**. Request thực thi khi toàn pipeline có consumer subscribe — ví dụ `toSignal` hoặc `AsyncPipe`.

## 5. Parse route thành một khóa tải có kiểu

Trước khi gửi HTTP, cần quy ước:

- Path `categoryId` phải là **số nguyên dương an toàn**; nếu không, trả state `invalid` và không gọi API.
- Query `page` mặc định `1` khi thiếu/không hợp lệ, thay vì gửi `NaN` đến server.
- Query `sort` chỉ chấp nhận `name` hoặc `price`; giá trị khác dùng mặc định `name`.
- Những query khác như `utm_source` hay fragment không ảnh hưởng GET danh mục, nên **không** cần làm khóa đổi.

```ts
// catalog-route.model.ts
import { ParamMap } from '@angular/router';

export type CatalogSort = 'name' | 'price';

export interface CatalogRequestKey {
  readonly categoryId: number;
  readonly page: number;
  readonly sort: CatalogSort;
}

export type CatalogRouteSelection =
  | { readonly kind: 'valid'; readonly key: CatalogRequestKey }
  | { readonly kind: 'invalid'; readonly reason: string };

export function parseCatalogRoute(
  pathParams: ParamMap,
  queryParams: ParamMap
): CatalogRouteSelection {
  const rawId = pathParams.get('categoryId');
  const categoryId = rawId === null ? NaN : Number(rawId);

  if (
    rawId === null ||
    !/^[1-9]\d*$/.test(rawId) ||
    !Number.isSafeInteger(categoryId)
  ) {
    return { kind: 'invalid', reason: 'Mã danh mục không hợp lệ' };
  }

  const rawPage = queryParams.get('page') ?? '1';
  const parsedPage = Number(rawPage);
  const page =
    /^[1-9]\d*$/.test(rawPage) && Number.isSafeInteger(parsedPage)
      ? parsedPage
      : 1;

  const sort: CatalogSort =
    queryParams.get('sort') === 'price' ? 'price' : 'name';

  return {
    kind: 'valid',
    key: { categoryId, page, sort }
  };
}

export function sameCatalogSelection(
  left: CatalogRouteSelection,
  right: CatalogRouteSelection
): boolean {
  if (left.kind !== right.kind) return false;
  if (left.kind === 'invalid' && right.kind === 'invalid') {
    return left.reason === right.reason;
  }
  if (left.kind === 'valid' && right.kind === 'valid') {
    return (
      left.key.categoryId === right.key.categoryId &&
      left.key.page === right.key.page &&
      left.key.sort === right.key.sort
    );
  }
  return false;
}
```

Hàm parse **thuần** và dễ unit test. Không có `HttpClient`, `Router.navigate`, `subscribe` hoặc side effect trong computation. Ta dùng `ParamMap.get()` vì một parameter có thể **không tồn tại**; không gọi `Number(null)` trực tiếp rồi vô tình nhận `0`.

### 5.1. Vì sao so sánh key thay vì so sánh object bằng tham chiếu?

`combineLatest` + `map` tạo object mới cho mỗi lần phát. `distinctUntilChanged()` mặc định so sánh các object theo **tham chiếu**; hai object có `categoryId=10, page=1, sort='name'` nhưng tạo ở hai thời điểm khác nhau vẫn được coi là khác. `sameCatalogSelection` so sánh **giá trị có ý nghĩa với API**, ngăn refetch không cần thiết.

Tuy nhiên, **không** đưa trường thật sự ảnh hưởng kết quả ra khỏi key chỉ để tránh request. Nếu API còn phụ thuộc locale, tenant, quyền, filter hoặc currency, những chiều đó phải nằm trong khóa hoặc trong scope nguồn dữ liệu tương ứng.

## 6. Triển khai hoàn chỉnh: service theo route và GET latest-only

Ví dụ này dùng route dạng `/catalog/:categoryId`, kết hợp `page` và `sort`. Đặt service tại `providers` của component route để vòng đời tải dữ liệu thuộc **màn hình danh mục**.

### 6.1. Định nghĩa response và view state

```ts
// catalog-route.state.ts — kiểu dữ liệu
import { CatalogRequestKey } from './catalog-route.model';

export interface CatalogProductDto {
  readonly id: number;
  readonly title: string;
  readonly priceVnd: number;
}

export interface CatalogResponse {
  readonly items: readonly CatalogProductDto[];
  readonly total: number;
}

export type CatalogViewState =
  | { readonly status: 'idle' }
  | { readonly status: 'invalid'; readonly message: string }
  | {
      readonly status: 'loading';
      readonly key: CatalogRequestKey;
    }
  | {
      readonly status: 'success';
      readonly key: CatalogRequestKey;
      readonly items: readonly CatalogProductDto[];
      readonly total: number;
    }
  | {
      readonly status: 'error';
      readonly key: CatalogRequestKey;
      readonly message: string;
      readonly httpStatus: number | null;
    };
```

Một mảng rỗng **thành công** khác với trạng thái **HTTP lỗi**. Union state giúp template biểu diễn loading/empty/error đúng. Field `key` trên các trạng thái hợp lệ gắn response với category/page/sort mà nó đại diện; không còn dựa vào “mảng products toàn cục vừa được ai đó cập nhật”.

### 6.2. Service điều phối route và HTTP

```ts
// catalog-route.state.ts — triển khai đầy đủ
import { Injectable, computed, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { ActivatedRoute, Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, combineLatest, distinctUntilChanged,
  map, of, shareReplay, startWith, switchMap
} from 'rxjs';
import {
  CatalogRequestKey, CatalogRouteSelection, CatalogSort,
  parseCatalogRoute, sameCatalogSelection
} from './catalog-route.model';

export interface CatalogProductDto {
  readonly id: number;
  readonly title: string;
  readonly priceVnd: number;
}

export interface CatalogResponse {
  readonly items: readonly CatalogProductDto[];
  readonly total: number;
}

export type CatalogViewState =
  | { readonly status: 'idle' }
  | { readonly status: 'invalid'; readonly message: string }
  | { readonly status: 'loading'; readonly key: CatalogRequestKey }
  | {
      readonly status: 'success';
      readonly key: CatalogRequestKey;
      readonly items: readonly CatalogProductDto[];
      readonly total: number;
    }
  | {
      readonly status: 'error';
      readonly key: CatalogRequestKey;
      readonly message: string;
      readonly httpStatus: number | null;
    };

@Injectable()
export class CatalogRouteState {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly http = inject(HttpClient);
  private readonly refreshRequests = new Subject<void>();

  private readonly selection$ = combineLatest([
    this.route.paramMap,
    this.route.queryParamMap
  ]).pipe(
    map(([pathParams, queryParams]) =>
      parseCatalogRoute(pathParams, queryParams)
    ),
    distinctUntilChanged(sameCatalogSelection),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  // Một refresh event cho phép GET lại ngay cả khi URL không đổi.
  // Một route selection mới cũng tự kích hoạt GET.
  private readonly requestKey$ = combineLatest([
    this.selection$,
    this.refreshRequests.pipe(startWith(void 0))
  ]).pipe(
    map(([selection]) => selection)
  );

  private readonly state$ = this.requestKey$.pipe(
    switchMap(selection => this.loadSelection(selection))
  );

  // toSignal subscribe ngay tại lúc service được Angular tạo trong DI context.
  readonly state = toSignal(this.state$, {
    initialValue: { status: 'idle' } as CatalogViewState
  });

  readonly resultCount = computed(() => {
    const view = this.state();
    return view.status === 'success' ? view.items.length : 0;
  });

  private loadSelection(selection: CatalogRouteSelection) {
    if (selection.kind === 'invalid') {
      return of<CatalogViewState>({
        status: 'invalid',
        message: selection.reason
      });
    }

    const key = selection.key;
    return this.http.get<CatalogResponse>(
      '/api/categories/' + key.categoryId + '/products',
      {
        params: {
          page: String(key.page),
          sort: key.sort
        }
      }
    ).pipe(
      map((response): CatalogViewState => ({
        status: 'success',
        key,
        items: response.items,
        total: response.total
      })),
      catchError((error: unknown) => {
        const status = error instanceof HttpErrorResponse
          ? error.status
          : null;
        return of<CatalogViewState>({
          status: 'error',
          key,
          httpStatus: status,
          message: status === 404
            ? 'Danh mục không tồn tại'
            : 'Không tải được danh mục'
        });
      }),
      startWith({
        status: 'loading',
        key
      } as CatalogViewState)
    );
  }

  // Command URL: Router là nguồn sự thật của page/sort.
  goToPage(page: number): void {
    if (!Number.isSafeInteger(page) || page < 1) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page },
      queryParamsHandling: 'merge'
    });
  }

  changeSort(sort: CatalogSort): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { sort, page: 1 },
      queryParamsHandling: 'merge'
    });
  }

  refresh(): void {
    this.refreshRequests.next();
  }
}
```

Lưu ý chi tiết TypeScript: `loadSelection` không cần được gọi thủ công trong component. `switchMap` nhận selection và trả stream tương ứng; TypeScript suy luận kiểu Observable từ các nhánh của `loadSelection`.

### 6.3. Tại sao đặt `catchError` **bên trong** `switchMap`?

```text
route key A ─> GET A ─> 500 ─> error state A
route key B ─> GET B ─> 200 ─> success state B
```

Nếu HTTP lỗi làm **toàn bộ** observable `state$` kết thúc, lần đổi URL kế tiếp có thể không còn được lắng nghe. Bằng cách xử lý lỗi **bên trong inner GET**, error trở thành một `CatalogViewState`, còn subscription vào `paramMap`/`queryParamMap` tiếp tục sống cho tới khi owner bị hủy.

### 6.4. Vì sao `startWith(loading)` nằm trong mỗi GET?

Khi khóa đổi từ 10 sang 20, `switchMap` phát `loading` ngay cho key 20 rồi mới phát `success` hoặc `error` sau GET. Điều đó tránh UI giữ sản phẩm danh mục 10 **như thể** đã là sản phẩm của danh mục 20. Một UI có chính sách stale-while-revalidate có thể chủ động giữ dữ liệu cũ kèm nhãn `stale/refreshing`; ví dụ này chọn cách **không hiển thị dữ liệu sai ngữ cảnh**.

### 6.5. Vì sao service không tự `subscribe()` trong `loadSelection`?

`loadSelection` tạo Observable nhưng **không tự đăng ký**. Subscription duy nhất được `toSignal(this.state$)` tạo và sở hữu theo injection context của `CatalogRouteState`. Khi selection mới đến, `switchMap` kiểm soát inner subscription. Khi service/context bị hủy, `toSignal` mặc định ngừng subscription. Như vậy có **một đường rõ ràng** từ URL đến HTTP, không có những `subscribe` bị thất lạc trong callback.

## 7. Dùng state trong Angular template

Đây là component route tương ứng. Nó **chỉ đọc** một Signal `state()`, không tự gọi HTTP ở template hoặc `ngOnInit`.

```ts
// catalog-page.component.ts
import { Component, inject } from '@angular/core';
import { CatalogRouteState } from './catalog-route.state';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  providers: [CatalogRouteState],
  template: `
    <h1>Danh mục sản phẩm</h1>

    @if (catalog.state(); as view) {
      @switch (view.status) {
        @case ('idle') {
          <p>Đang khởi tạo màn hình...</p>
        }
        @case ('invalid') {
          <p role="alert">{{ view.message }}</p>
        }
        @case ('loading') {
          <p role="status">
            Đang tải danh mục {{ view.key.categoryId }},
            trang {{ view.key.page }}...
          </p>
        }
        @case ('error') {
          <p role="alert">{{ view.message }}</p>
          <button type="button" (click)="catalog.refresh()">
            Thử lại
          </button>
        }
        @case ('success') {
          <p>
            Danh mục {{ view.key.categoryId }} —
            tổng {{ view.total }} sản phẩm
          </p>
          @for (product of view.items; track product.id) {
            <article>
              <h2>{{ product.title }}</h2>
              <p>Giá (VND): {{ product.priceVnd }}</p>
            </article>
          } @empty {
            <p>Danh mục chưa có sản phẩm.</p>
          }

          <button
            type="button"
            [disabled]="view.key.page <= 1"
            (click)="catalog.goToPage(view.key.page - 1)"
          >
            Trang trước
          </button>
          <button
            type="button"
            (click)="catalog.goToPage(view.key.page + 1)"
          >
            Trang sau
          </button>
          <button
            type="button"
            (click)="catalog.changeSort('price')"
          >
            Sắp xếp theo giá
          </button>
        }
      }
    }
  `
})
export class CatalogPageComponent {
  readonly catalog = inject(CatalogRouteState);
}
```

Đọc `state()` **một lần** vào biến template `view` giúp phần `@switch` phân biệt đầy đủ các union type theo `status`. Component chỉ phát ý định đổi trang/sort bằng method; **Router** cập nhật URL, và stream route mới quyết định request tiếp theo. Không giữ thêm một writable `page` độc lập với query string, tránh mâu thuẫn khi người dùng dùng nút Back/Forward.

### 7.1. Khai báo route và HTTP provider

```ts
// app.routes.ts
import { Routes } from '@angular/router';
import { CatalogPageComponent } from './catalog-page.component';

export const routes: Routes = [
  {
    path: 'catalog/:categoryId',
    component: CatalogPageComponent
  }
];
```

```ts
// app.config.ts — ví dụ với standalone bootstrap
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient()
  ]
};
```

Ví dụ không định nghĩa auth/guard; ứng dụng thực cần cấu hình xác thực, phân quyền và error handling phù hợp. **Path parameter chỉ là input do URL cung cấp**, không phải bằng chứng caller có quyền xem dữ liệu; backend phải kiểm tra quyền trên category/product.

### 7.2. Trạng thái hiển thị có thật sự đổi khi component được tái sử dụng?

Angular Router thường có thể **tái sử dụng instance component** khi điều hướng giữa hai URL có cùng route configuration và chỉ khác parameter. Nếu chỉ gọi `load(categoryId)` trong `ngOnInit`, code có thể không chạy lại. Ví dụ sử dụng `route.paramMap` nên vẫn nhận thay đổi category khi component còn sống.

Ngược lại, khi Router thật sự hủy component route, provider `CatalogRouteState` do component sở hữu cũng được dọn; `toSignal` ngừng subscription theo injection context. **Đừng suy rằng component chắc chắn bị destroy mỗi lần URL thay đổi** — điều đó phụ thuộc route config và reuse behavior.

## 8. Query params là state điều hướng, không phải bản sao local

Một danh sách có page, sort và filter thường cần **deep link** và nút Back/Forward. Nếu giữ page chỉ bằng `signal(1)` trong component, URL `?page=3` có thể khác state hiển thị. Trong ví dụ, `queryParamMap` là **nguồn sự thật cho page/sort**.

```text
Người dùng bấm Trang sau
    └── router.navigate(...?page=2)
            └── Router cập nhật URL
                    └── queryParamMap phát bộ param mới
                            └── selection mới, page=2
                                    └── switchMap GET trang 2
                                            └── view success trang 2
```

`queryParamsHandling: 'merge'` giữ các query params khác đang có thay vì xóa toàn bộ. Phải cẩn thận với các filter thật sự ảnh hưởng API: nếu URL có `?categoryId=...` hoặc `?q=...` mà parser không đưa chúng vào request key, giao diện có thể hiển thị sai dữ liệu dù URL đã đổi.

### 8.1. Tại sao `distinctUntilChanged` không làm mất dữ liệu đúng?

Khi page hoặc sort **thực sự thay đổi**, `sameCatalogSelection` trả false; pipeline gọi GET mới. Khi Router phát lại cùng page/sort và category, comparator trả true, tránh tải trùng.

Tuy vậy, một người dùng có thể yêu cầu **Thử lại** trên chính URL cũ. Nếu chỉ phụ thuộc selection với `distinctUntilChanged`, lần thử lại không phát key mới. Vì vậy service cung cấp `refreshRequests` và `refresh()`: một refresh event kích hoạt GET lại **dù key không thay đổi**.

### 8.2. Refresh là event, route selection là state

```text
routeSelection$ ───────────────────────────┐
                                          ├─ combineLatest → GET
refreshRequests: Subject<void> ───────────┘

URL đổi       → tải key mới
Click Thử lại → tải cùng key lần nữa
```

Tại sao không tự gọi `catalog.state.set(...)`? `state` là Signal **chỉ đọc** lấy từ Observable. Refresh phải đi qua **đường command/event** của service để cancellation, loading/error và request hiện hành vẫn có một owner.

`Subject<void>` ở đây không lưu lịch sử click refresh khi chưa có subscriber. Điều đó phù hợp vì refresh chỉ có nghĩa trong khi màn hình đang hoạt động. Nếu một command cần bảo đảm được xử lý dù UI đóng, phải thiết kế event/queue khác, không lấy `Subject` của route làm nhật ký bền vững.

## 9. Chuyển key nhanh: hủy request và tránh race condition

`switchMap` bảo đảm khi upstream phát giá trị mới, nó **unsubscribe inner Observable cũ** trước khi theo dõi inner mới.

```text
route key 10 ─────> [ GET A ───────────── X ]   (unsubscribe)
                              │
route key 20 ─────────────────└──> [ GET B ───── success ]
                                              │
                                              ▼
                                        state key 20
```

Trong Angular, unsubscribe một `HttpClient` request đang chờ thường dẫn đến **abort ở phía client**, và subscriber của inner A không còn nhận `next`. Nhưng **hủy subscription không bảo đảm server chưa nhận/xử lý request**; đặc biệt với POST/PATCH, một request có thể đã commit.

### 9.1. Trình tự nào thực sự được bảo vệ?

Giả sử A đang chờ. Khi `paramMap`/`queryParamMap` phát **key B**, `switchMap` unsubscribe A, sau đó subscribe B. Từ điểm ấy, response A **không được phép cập nhật state qua subscription của pipeline này**.

Nếu GET A **đã hoàn thành trước khi key B được phát**, success A có thể đã xuất hiện trên UI của URL cũ. Điều đó không phải race bị sai; sau khi key B phát, pipeline sẽ chuyển sang loading B và sau đó success B.

Tương tự, nếu người dùng vừa **bắt đầu** navigation nhưng guard chưa cho phép activation, `paramMap` của component có thể **chưa phát key mới**. Không được nói `switchMap` “hủy GET ngay ở mọi `NavigationStart`”. Nó hủy khi upstream của nó phát selection mới, thường là khi active route params đổi.

### 9.2. Hai nguồn param không nhất thiết cập nhật như một transaction

Nếu một navigation thay **cả path params và query params**, `combineLatest([paramMap,queryParamMap])` có thể trong một số tình huống quan sát **tổ hợp trung gian** trước khi cả hai nguồn cập nhật xong. `switchMap` sẽ nhanh chóng hủy request của tổ hợp cũ khi key tiếp theo phát, nhưng có thể tạo một GET ngắn không cần thiết.

Các cách xử lý tùy yêu cầu:

- Với màn hình thông thường, chấp nhận cancellation và tránh tối ưu sớm.
- Nếu cần lấy **một snapshot nhất quán của navigation đã commit**, dùng `NavigationEnd` để đọc đồng thời `route.snapshot.paramMap` và `route.snapshot.queryParamMap` (có giá trị khởi tạo tường minh).
- Nếu use case phụ thuộc dữ liệu **trước khi kích hoạt route**, cân nhắc resolver hoặc data-loading mechanism tương ứng, đồng thời hiểu chính sách điều hướng bị cancel/redirect.

**Không** chữa vấn đề bằng `setTimeout` tùy ý hoặc `debounceTime(0)` mà chưa kiểm tra semantics và test: scheduling chỉ là một phần; mục tiêu thực tế là chọn nguồn đồng bộ đúng theo ranh giới navigation.

### 9.3. Bản thay thế khi cần chỉ phát sau `NavigationEnd`

Mẫu sau lấy snapshot của **chính ActivatedRoute đang inject** sau navigation thành công, thay vì kết hợp hai Observable param riêng:

```ts
import { ActivatedRoute, NavigationEnd, Router } from '@angular/router';
import { filter, map, startWith, distinctUntilChanged } from 'rxjs';
import {
  parseCatalogRoute, sameCatalogSelection
} from './catalog-route.model';

// Trong service/component đã có route và router được inject:
const committedSelection$ = router.events.pipe(
  filter((event): event is NavigationEnd =>
    event instanceof NavigationEnd
  ),
  startWith(null),
  map(() => parseCatalogRoute(
    route.snapshot.paramMap,
    route.snapshot.queryParamMap
  )),
  distinctUntilChanged(sameCatalogSelection)
);
```

Đây là **đoạn thay thế cho nguồn `selection$`**, không phải một subscription bổ sung cần chạy song song với luồng chính. Các biến `router` và `route` là instance DI có sẵn trong scope. `startWith(null)` lấy snapshot khi component/service bắt đầu; các lần sau chỉ đọc khi Router phát `NavigationEnd`. Mỗi lần đọc là đồng bộ, nhưng **điểm kích hoạt** của nó là navigation event.

**Giới hạn:** Cần chọn `ActivatedRoute` đúng cấp; nếu category ID thuộc route cha, `route.snapshot` ở cấp con có thể không chứa nó. Nếu Router reuse component theo cấu hình đặc biệt, cập nhật navigation hoặc refresh do tác vụ bên ngoài cần được thiết kế phù hợp. Mẫu này không tự nghe invalidation của backend; muốn refresh khi dữ liệu đổi mà URL giữ nguyên, vẫn cần một trigger riêng.

## 10. Parent route, child route và tham số cùng tên

Với cấu hình:

```ts
import { Routes } from '@angular/router';
import { CategoryShellComponent } from './category-shell.component';
import { CategoryProductsComponent } from './category-products.component';

export const routes: Routes = [
  {
    path: 'catalog/:categoryId',
    component: CategoryShellComponent,
    children: [
      { path: 'products', component: CategoryProductsComponent }
    ]
  }
];
```

Nếu `CategoryProductsComponent` inject `ActivatedRoute` của chính nó, `categoryId` có thể nằm ở **parent route**:

```ts
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { map } from 'rxjs';

@Component({
  selector: 'app-category-products',
  standalone: true,
  template: `<p>Sản phẩm của danh mục đang chọn</p>`
})
export class CategoryProductsComponent {
  private readonly route = inject(ActivatedRoute);

  // Cấu hình ví dụ biết categoryId nằm ở parent.
  readonly parentCategoryId$ = this.route.parent!.paramMap.pipe(
    map(params => params.get('categoryId'))
  );
}
```

Dấu `!` trong ví dụ là một assertion dựa trên **cấu hình route cụ thể**; nếu component có thể được dùng ở route khác, không nên bỏ qua khả năng `parent === null`. Hãy xử lý null rõ hoặc cung cấp route context đã được chuẩn hóa từ ancestor hợp lệ.

Nếu đặt `CatalogRouteState` ở component con nhưng tiếp tục đọc `this.route.paramMap` của route con, service có thể không thấy `categoryId`. **Thiết kế owner của route key phải khớp cấp route chứa parameter**, không chỉ cấp UI đang render.

## 11. Dùng `AsyncPipe` thay cho `toSignal` khi phù hợp

Trong ví dụ chính, `toSignal` được tạo **một lần** trong service, đăng ký vào stream route và cung cấp một Signal cho mọi phần template. Đây là lựa chọn hợp lý khi component cần các giá trị dẫn xuất bằng `computed` hoặc nhiều consumer đồng bộ.

Một lựa chọn khác là giữ toàn bộ view model dạng `Observable<CatalogViewState>` và dùng `AsyncPipe`:

```ts
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { ActivatedRoute } from '@angular/router';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap
} from 'rxjs';
import { CatalogResponse } from './catalog-route.state';

@Component({
  selector: 'app-catalog-async',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (view$ | async; as view) {
      <p>Trạng thái: {{ view.status }}</p>
      <p>Số kết quả: {{ view.total }}</p>
    }
  `
})
export class CatalogAsyncComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);

  // Biến thể tối giản: chỉ theo dõi path categoryId,
  // luôn GET page=1; bài chính còn hỗ trợ query page/sort.
  readonly view$ = this.route.paramMap.pipe(
    map(params => params.get('categoryId')),
    distinctUntilChanged(),
    switchMap(id => {
      if (!id || !/^[1-9]\d*$/.test(id)) {
        return of({ status: 'invalid' as const, total: 0 });
      }

      return this.http.get<CatalogResponse>(
        '/api/categories/' + id + '/products',
        { params: { page: '1', sort: 'name' } }
      ).pipe(
        map(response => ({
          status: 'success' as const,
          total: response.total
        })),
        catchError(() =>
          of({ status: 'error' as const, total: 0 })
        ),
        startWith({ status: 'loading' as const, total: 0 })
      );
    })
  );
}
```

Đây là một **biến thể tối giản, tự chứa** cho thấy `AsyncPipe` có thể sở hữu subscription của chuỗi `paramMap → switchMap → HTTP` mà không cần `toSignal`. Để hỗ trợ đầy đủ `page/sort`, thay pipeline `paramMap` đơn lẻ bằng parser `combineLatest` trong mục 5–6; không tạo hai luồng GET song song. Khi triển khai một trong hai cách, hãy **chọn một đường consumer chính**: không đồng thời tạo `toSignal(view$)` và hai `AsyncPipe` độc lập lên cùng cold stream rồi vô tình gửi nhiều GET.

`AsyncPipe` tự subscribe và unsubscribe theo view. `toSignal` subscribe **ngay khi được tạo** trong injection context và mặc định dọn khi context bị hủy. Với nhiều consumer cùng đọc một HTTP resource, cần một owner hoặc shared stream `shareReplay` đúng scope; việc tạo `shareReplay` ở một factory gọi hai lần **không tự chia sẻ** hai Observable khác nhau.

### 11.1. Có cần `takeUntilDestroyed` với `toSignal` không?

Thông thường **không** cần gắn thêm `takeUntilDestroyed` chỉ để dọn chính subscription mà `toSignal` đã tạo và sở hữu theo injection context. Khi tự `subscribe()` thủ công cho một side effect khác, nên dùng `takeUntilDestroyed(destroyRef)` hoặc quản lý subscription rõ ràng.

Nếu dùng `toSignal` trong root service, subscription cũng có thể sống theo **root injector**, lâu hơn một component. Cách an toàn cho dữ liệu chỉ thuộc một màn hình là provide state service trong scope màn hình, thay vì mặc định đưa hết vào root.

## 12. Không dùng `switchMap` cho mọi tác vụ từ Router

`switchMap` phù hợp với GET đọc **giá trị hiện hành**; nó có chính sách *latest-only*. Nhưng nếu route change kích hoạt **một command ghi bắt buộc xử lý đủ**, việc dùng `switchMap` sẽ chủ động bỏ subscription cũ.

| Nhu cầu | Chính sách RxJS hay gặp | Lưu ý |
| --- | --- | --- |
| Đọc chi tiết của route đang active | `switchMap` | GET cũ không còn được phép ghi đè view mới. |
| Người dùng search/filter latest-only | `debounceTime` + `switchMap` | Có thể bỏ trạng thái query trung gian đúng chủ ý. |
| Mọi command cần gửi tuần tự | `concatMap` | Queue trong bộ nhớ; cần xử lý lỗi, ACK và persistence khi cần. |
| Các công việc độc lập, giới hạn concurrency | `mergeMap(project, N)` | Không bảo đảm thứ tự hoàn thành. |
| Tránh nhấn Submit lặp khi còn xử lý | Guard/`exhaustMap` | Chấp nhận bỏ các event mới khi bận. |
| POST/PATCH phải được server xác nhận chính xác | Command ID + idempotency + revision | Không được suy ra thành công từ việc chuyển route hoặc client unsub. |

Một lệnh ghi đã gửi có thể **được server xử lý** dù view chuyển route và client unsubscribe. Nếu yêu cầu tác vụ hoàn tất bất kể view đóng, owner của command phải là service/Effect có vòng đời và quy tắc tiếp tục phù hợp, không phụ thuộc subscription GET của màn hình.

### 12.1. NgRx và Router

Trong ứng dụng dùng NgRx:

```text
Router URL/params
      │
      ▼
route-aware component hoặc router-store action
      │
      ▼
dispatch loadProducts({ categoryId, page, sort })
      │
      ▼
NgRx Effect ─ switchMap/flattening policy ─> HTTP GET
      │
      ▼
loadSuccess({ key, products }) / loadFailure({ key, error })
      │
      ▼
Reducer và selector ─> Angular template
```

Nếu dùng NgRx Router Store, action liên quan navigation có thể giúp điều phối tải dữ liệu ở feature scope, nhưng vẫn cần **khóa request**, **chính sách cancel**, **trạng thái lỗi** và **ngăn response key cũ ghi đè**. Điều kiện `NavigationStart`/`NavigationEnd` và route reuse phải được hiểu đúng; không coi mọi action navigation đều là route đã active.

Khi dùng Store làm nguồn sự thật, tránh thêm một writable Signal độc lập chứa cùng list products rồi tự đồng bộ hai chiều. Có thể dùng `store.selectSignal(...)` để đọc Store và một Signal UI cục bộ cho lựa chọn chưa commit.

## 13. Kiểm thử đúng hợp đồng: HTTP request cũ phải bị hủy

Khi viết test, đừng chỉ assert **màn hình cuối cùng** có dữ liệu đúng: code subscribe lồng nhau vẫn có thể tình cờ đúng nếu GET cũ trả về trước GET mới. Hãy chủ động tạo thứ tự **request A chưa hoàn thành → đổi route → B xuất hiện → A bị hủy**.

Một bộ kiểm thử nên xác nhận:

1. Initial route hợp lệ tạo đúng GET với category/page/sort mong muốn.
2. Path parameter mới làm hủy subscription GET cũ và tạo GET mới.
3. Query parameter page/sort mới có cùng chính sách latest-only.
4. Route key tương đương không gửi HTTP trùng.
5. ID không hợp lệ không gọi GET và không tiếp tục hiển thị success cũ.
6. HTTP lỗi được đưa về `error`, nhưng lần điều hướng tiếp theo vẫn tải lại được.
7. Refresh cùng URL tạo GET mới, trong khi `distinctUntilChanged` vẫn chống trùng do param tương đương.
8. Khi component owner bị hủy, consumer subscription và GET đang chờ được dọn.

### 13.1. Unit test hàm parse không cần Router thật

```ts
import { convertToParamMap } from '@angular/router';
import {
  parseCatalogRoute, sameCatalogSelection
} from './catalog-route.model';

describe('parseCatalogRoute', () => {
  it('đọc category ID và chuẩn hóa page/sort', () => {
    const result = parseCatalogRoute(
      convertToParamMap({ categoryId: '10' }),
      convertToParamMap({ page: '3', sort: 'price' })
    );

    expect(result).toEqual({
      kind: 'valid',
      key: {
        categoryId: 10,
        page: 3,
        sort: 'price'
      }
    });
  });

  it('không gửi request cho path categoryId không hợp lệ', () => {
    const result = parseCatalogRoute(
      convertToParamMap({ categoryId: 'not-a-number' }),
      convertToParamMap({})
    );

    expect(result.kind).toBe('invalid');
  });

  it('query page lỗi dùng mặc định hợp lệ', () => {
    const result = parseCatalogRoute(
      convertToParamMap({ categoryId: '10' }),
      convertToParamMap({ page: '0', sort: 'unknown' })
    );

    expect(result).toEqual({
      kind: 'valid',
      key: {
        categoryId: 10,
        page: 1,
        sort: 'name'
      }
    });
  });

  it('hai key cùng nội dung là tương đương', () => {
    const first = parseCatalogRoute(
      convertToParamMap({ categoryId: '10' }),
      convertToParamMap({ page: '1', sort: 'name' })
    );
    const second = parseCatalogRoute(
      convertToParamMap({ categoryId: '10' }),
      convertToParamMap({ page: '1', sort: 'name' })
    );

    expect(first).not.toBe(second);
    expect(sameCatalogSelection(first, second)).toBeTrue();
  });
});
```

Ở tầng này không cần mock `HttpClient`. Việc parse/compare key là **phép tính thuần**, nên dễ xác định quy tắc đầu vào và tránh những request sai trước khi kiểm thử RxJS.

### 13.2. Unit test service bằng route Observable kiểm soát được

Ta không cần chạy Angular Router thật chỉ để mô phỏng thay đổi `paramMap`. `BehaviorSubject<ParamMap>` mô phỏng **các giá trị route đã được đưa vào ActivatedRoute**, còn `HttpTestingController` cho phép bắt và flush từng HTTP request.

```ts
// catalog-route.state.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRoute, ParamMap, Router, convertToParamMap
} from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, TestRequest, provideHttpClientTesting
} from '@angular/common/http/testing';
import { BehaviorSubject } from 'rxjs';
import {
  CatalogRouteState, CatalogResponse
} from './catalog-route.state';

describe('CatalogRouteState', () => {
  let pathParams: BehaviorSubject<ParamMap>;
  let queryParams: BehaviorSubject<ParamMap>;
  let state: CatalogRouteState;
  let http: HttpTestingController;

  const productResponse = (
    title: string,
    id: number
  ): CatalogResponse => ({
    items: [{ id, title, priceVnd: 100_000 }],
    total: 1
  });

  function expectCatalog(
    categoryId: number,
    page: number,
    sort: 'name' | 'price'
  ): TestRequest {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url ===
        '/api/categories/' + categoryId + '/products' &&
      req.params.get('page') === String(page) &&
      req.params.get('sort') === sort
    );
  }

  beforeEach(() => {
    pathParams = new BehaviorSubject<ParamMap>(
      convertToParamMap({ categoryId: '10' })
    );
    queryParams = new BehaviorSubject<ParamMap>(
      convertToParamMap({ page: '1', sort: 'name' })
    );

    TestBed.configureTestingModule({
      providers: [
        CatalogRouteState,
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: pathParams.asObservable(),
            queryParamMap: queryParams.asObservable()
          }
        },
        {
          provide: Router,
          useValue: {
            navigate: jasmine.createSpy('navigate').and
              .returnValue(Promise.resolve(true))
          }
        },
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    // toSignal() trong CatalogRouteState subscribe ngay khi inject service.
    state = TestBed.inject(CatalogRouteState);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
    pathParams.complete();
    queryParams.complete();
  });

  it('tải category và query params ban đầu', () => {
    expect(state.state().status).toBe('loading');

    const request = expectCatalog(10, 1, 'name');
    request.flush(productResponse('Bàn', 1));

    const view = state.state();
    expect(view.status).toBe('success');
    if (view.status === 'success') {
      expect(view.key.categoryId).toBe(10);
      expect(view.key.page).toBe(1);
      expect(view.items[0].title).toBe('Bàn');
    }
    expect(state.resultCount()).toBe(1);
  });

  it('param thay đổi sẽ hủy GET cũ và theo dõi GET mới', () => {
    const oldGet = expectCatalog(10, 1, 'name');

    pathParams.next(
      convertToParamMap({ categoryId: '20' })
    );

    expect(oldGet.cancelled).toBeTrue();
    expect(state.state().status).toBe('loading');

    const newGet = expectCatalog(20, 1, 'name');
    newGet.flush(productResponse('Ghế', 2));

    const view = state.state();
    expect(view.status).toBe('success');
    if (view.status === 'success') {
      expect(view.key.categoryId).toBe(20);
      expect(view.items[0].title).toBe('Ghế');
    }

    // KHÔNG flush oldGet: Angular test backend không cho flush
    // một request đã bị hủy; thuộc tính cancelled là bằng chứng.
  });

  it('đổi page trong queryParamMap cũng hủy GET cũ', () => {
    const oldGet = expectCatalog(10, 1, 'name');

    queryParams.next(
      convertToParamMap({ page: '2', sort: 'price' })
    );

    expect(oldGet.cancelled).toBeTrue();
    const newGet = expectCatalog(10, 2, 'price');
    newGet.flush(productResponse('Đèn', 3));

    const view = state.state();
    expect(view.status).toBe('success');
    if (view.status === 'success') {
      expect(view.key.page).toBe(2);
      expect(view.key.sort).toBe('price');
    }
  });

  it('route key tương đương không khởi tạo GET khác', () => {
    expectCatalog(10, 1, 'name')
      .flush(productResponse('Bàn', 1));

    // ParamMap là object mới, nhưng key dữ liệu không đổi.
    pathParams.next(
      convertToParamMap({ categoryId: '10' })
    );
    queryParams.next(
      convertToParamMap({
        page: '1',
        sort: 'name',
        utm_source: 'example'
      })
    );

    http.expectNone(req =>
      req.method === 'GET' &&
      req.url === '/api/categories/10/products'
    );
    expect(state.state().status).toBe('success');
  });

  it('route ID lỗi hủy request và phát state invalid', () => {
    const oldGet = expectCatalog(10, 1, 'name');

    pathParams.next(
      convertToParamMap({ categoryId: 'invalid' })
    );

    expect(oldGet.cancelled).toBeTrue();
    expect(state.state().status).toBe('invalid');
    http.expectNone(req => req.method === 'GET');
  });

  it('HTTP lỗi không kết thúc lắng nghe route mới', () => {
    expectCatalog(10, 1, 'name').flush('Lỗi máy chủ', {
      status: 500,
      statusText: 'Internal Server Error'
    });

    const failed = state.state();
    expect(failed.status).toBe('error');
    if (failed.status === 'error') {
      expect(failed.httpStatus).toBe(500);
    }

    pathParams.next(
      convertToParamMap({ categoryId: '20' })
    );
    expectCatalog(20, 1, 'name')
      .flush(productResponse('Ghế', 2));

    expect(state.state().status).toBe('success');
  });

  it('refresh cùng URL gọi GET mới có chủ đích', () => {
    expectCatalog(10, 1, 'name')
      .flush(productResponse('Tên cũ', 1));

    state.refresh();

    expect(state.state().status).toBe('loading');
    expectCatalog(10, 1, 'name')
      .flush(productResponse('Tên mới', 1));

    const view = state.state();
    expect(view.status).toBe('success');
    if (view.status === 'success') {
      expect(view.items[0].title).toBe('Tên mới');
    }
  });
});
```

Trong setup này, `BehaviorSubject` phát giá trị khởi tạo **đồng bộ** khi `toSignal` subscribe. Vì vậy GET đầu tiên được tạo trước lời gọi `expectCatalog`, không cần `tick()`. Nếu đổi nguồn sang Router thật, `toObservable(signal)` hoặc thêm `debounceTime`, test phải điều khiển đúng scheduling/Angular stabilization tương ứng; không lấy đặc tính của stub làm cam kết cho mọi ứng dụng.

### 13.3. Kiểm thử hủy khi owner bị destroy

Trong ứng dụng thật, `CatalogRouteState` được provide ở component; khi component bị Angular hủy, `toSignal` ngắt subscription đến route stream. Để kiểm chứng ở mức tích hợp, tạo `CatalogPageComponent` bằng TestBed với route stub, bắt GET đang chờ, gọi `fixture.destroy()` và kiểm tra `request.cancelled === true`. Test cấp service ở trên được provide vào injector của TestBed nên owner là injector test, **không phải** một component fixture; muốn test teardown của service đó phải hủy đúng injector.

Một kiểm thử tích hợp với Router thật có thể sử dụng `RouterTestingHarness`, `provideRouter` và `HttpTestingController` để điều hướng `/catalog/10` → `/catalog/20` trong một lượt test. Nó xác nhận thêm wiring của route config, reuse behavior và các bước activation — những điều một `BehaviorSubject` stub cố tình không mô phỏng.

**Phân biệt cấp test:** Unit test parse kiểm tra hợp đồng dữ liệu, test service với stub kiểm tra cancellation, còn test Router tích hợp kiểm tra route wiring/activation. Không cần lặp lại mọi assertion ở cả ba cấp.

## 14. Trường hợp khó: router và request có vòng đời khác nhau

### 14.1. Người dùng bấm Back rất nhanh

Chuỗi URL `/catalog/10?page=1` → `/catalog/10?page=2` → `/catalog/10?page=1` có thể tạo nhiều request. Đây không phải lỗi nếu API yêu cầu dữ liệu theo page; `switchMap` đảm bảo chỉ inner mới nhất được theo dõi. Nếu bạn muốn tránh tải lại dữ liệu page đã có, cân nhắc **cache theo khóa** với invalidation, nhưng phải bảo đảm cache key gồm category/page/sort và scope user/tenant khi cần.

Không thêm `shareReplay` vào từng `http.get` trong `switchMap` rồi tin rằng hai lượt page=1 tự dùng chung cache. Muốn cache theo key, phải giữ shared Observable hoặc data tại **owner cache** với chính sách TTL/invalidation.

### 14.2. Router navigation thất bại hoặc redirect

Nếu guard từ chối route 20 và người dùng vẫn ở route 10, luồng `paramMap` của route 10 có thể không phát key 20. HTTP A có thể hoàn tất trong lúc navigation chưa kết thúc; dữ liệu route 10 vẫn hợp lệ cho trang đang active. Nếu yêu cầu **hủy ngay mọi tác vụ khi bắt đầu rời trang**, phải thiết kế một trigger trên `Router.events` với semantics cancellation/rollback rõ, tránh làm màn hình trống khi navigation bị hủy rồi không khởi động lại dữ liệu.

### 14.3. Kết quả server cũ và cache ngoài component

Ngay cả khi `switchMap` đã unsubscribe GET A, một **root cache service hoặc NgRx Effect** có thể vẫn sở hữu subscription khác tới GET A và cập nhật store. Nếu Store dùng một slot `currentProducts` không có request key, response A có thể làm Store sai. Cách khắc phục là đặt **key/generation** lên load action/result hoặc thiết kế entity cache theo key, reducer chỉ nhận response hợp lệ đối với view hiện tại.

### 14.4. Khi backend không trả về đúng khóa yêu cầu

Ví dụ GET cho category 20 được server trả kết quả trộn category 10 do lỗi API. `switchMap` chỉ bảo vệ **thứ tự/cancellation**, không xác minh nội dung response. Những kiểm tra hợp đồng server như tenant/category ID, schema validation, revision và phân quyền vẫn thuộc trách nhiệm API và domain layer.

### 14.5. SSR và hydration

Với SSR, Router có thể resolve và tải dữ liệu trên server, sau đó trình duyệt hydrate. `toSignal` có thể subscribe khi service được tạo ở mỗi môi trường; nếu không cấu hình transfer cache/hydration thích hợp, ứng dụng có thể tải cùng dữ liệu lần nữa trên client. Đây là vấn đề **cache và bootstrap lifecycle**, không phải lý do để bỏ `switchMap`. Nếu có browser-only side effect, kiểm tra platform; HTTP GET/read state thông thường nên dựa trên API được thiết kế hỗ trợ môi trường phù hợp.

## 15. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Đổi `/catalog/10` → `/catalog/20` mà UI vẫn hiển thị 10. | Chỉ dùng `route.snapshot` trong `ngOnInit`, component được reuse. | Subscribe `paramMap`/dùng pipeline route phản ứng. |
| Response category 10 ghi đè kết quả category 20. | Subscribe lồng nhau, không cancel GET cũ. | `switchMap` trên khóa route, một owner subscription. |
| Đổi `?page=2` nhưng dữ liệu không đổi. | Chỉ nghe `paramMap`, bỏ `queryParamMap`. | Ghép path/query params theo khóa request. |
| Query `page=abc` gây GET với `NaN`. | Parse trực tiếp không kiểm tra. | Validate `Number.isSafeInteger` và fallback/invalid state. |
| Router phát lại param giống nhau vẫn gửi GET. | `distinctUntilChanged` so sánh object mới theo tham chiếu. | So sánh key theo giá trị nghiệp vụ. |
| Click Thử lại trên URL cũ không tải lại. | Chỉ dựa vào param đã distinct. | Có refresh event riêng. |
| Một lỗi HTTP làm mọi lần đổi URL sau không tải. | `catchError` đặt làm kết thúc outer stream. | Xử lý lỗi bên trong inner GET. |
| Chuyển route nhưng vẫn thấy success cũ như của route mới. | Không phát loading/clear state theo key mới. | `startWith(loading)` bên trong inner hoặc stale state rõ ràng. |
| GET bị gửi cho ID thuộc route cha nhưng service đọc route con. | Injection scope sai cấp `ActivatedRoute`. | Đọc `parent.paramMap` hoặc owner context đúng. |
| Chuyển cùng route với nhiều query params tạo request ngắn trung gian. | `combineLatest` thấy các phát riêng không atomic. | Chấp nhận cancel, hoặc lấy snapshot tại `NavigationEnd`. |
| Dữ liệu bị tải cho navigation đã bị guard hủy. | HTTP kích hoạt ngay từ `NavigationStart`. | Dùng active route param hoặc snapshot sau commit. |
| Đóng component nhưng request vẫn chạy. | Subscription thuộc service root/Effect khác. | Kiểm tra owner/teardown; `toSignal`/`AsyncPipe`/`takeUntilDestroyed` đúng scope. |
| Hai `toSignal` gửi hai GET độc lập. | Tạo hai subscriptions cold từ hai pipeline. | Tạo một state Signal hoặc chia sẻ đúng stream instance. |
| POST bị hủy khi route đổi nhưng server vẫn ghi. | Dùng `switchMap` cho command ghi rồi coi unsubscribe là rollback. | Chính sách command/ACK, idempotency, revision riêng. |
| Nút Back đổi URL nhưng local `page` không đổi. | Hai nguồn sự thật cho navigation state. | URL làm owner, template đọc `queryParamMap`. |

## 16. Bài tập thực hành

### Bài 1 — `snapshot` hay `paramMap`?

Route đang là `/catalog/10`. Angular giữ nguyên component instance khi người dùng chuyển sang `/catalog/20`. Một component chỉ có `const id = route.snapshot.paramMap.get('categoryId')` đọc lúc khởi tạo. Sau navigation, giá trị `id` có tự đổi thành `'20'` không? Hãy viết hướng xử lý đúng để tải dữ liệu theo category hiện hành.

### Bài 2 — Tạo khóa theo path và query

Cho URL `/catalog/12?page=3&sort=price&utm_source=email`. Hãy tạo khóa request gồm `categoryId`, `page`, `sort`. Nếu `utm_source` đổi nhưng ba trường chính không đổi, có nên GET lại không? Nếu API thực sự phụ thuộc một query param mới `currency`, cần thay đổi khóa thế nào?

### Bài 3 — Chuyển route khi HTTP còn chờ

GET A cho category 12 đang chờ. Người dùng chuyển sang category 15, GET B bắt đầu, rồi B trả về trước A. Hãy mô tả cách `switchMap` khiến UI không bị response A ghi đè. Hãy xác định thời điểm A thực sự bị unsubscribe.

### Bài 4 — Lỗi trong HTTP inner

Một pipeline dùng:

```ts
route.paramMap.pipe(
  switchMap(params =>
    http.get('/api/categories/' + params.get('categoryId'))
  )
);
```

Nếu GET đầu tiên lỗi 500, điều gì có thể xảy ra với subscription outer? Hãy thêm `catchError` ở vị trí thích hợp và biểu diễn `loading/success/error` có kiểu để navigation sau vẫn thực hiện GET.

### Bài 5 — Ngày càng nhiều subscription

Một developer viết:

```ts
route.paramMap.subscribe(params => {
  http.get('/api/categories/' + params.get('categoryId'))
    .subscribe(data => products.set(data));
});
```

Hãy chỉ ra ít nhất ba rủi ro: GET chồng nhau, result lỗi thời, cleanup outer/inner và error handling. Viết lại ý tưởng bằng `switchMap` và một consumer `AsyncPipe` hoặc `toSignal`.

### Bài 6 — ID thuộc route cha

Route `/catalog/8/products` dùng cấu hình parent `path: 'catalog/:categoryId'` và child `path: 'products'`. Trong child, `route.paramMap.get('categoryId')` có chắc có giá trị không? Hãy xác định cách lấy đúng nguồn tham số và trường hợp cần guard `parent === null`.

### Bài 7 — Query param là nguồn sự thật

Người dùng ở trang `?page=4&sort=name`, nhấn Back làm URL về `?page=3&sort=name`. Nếu component vẫn giữ `page = signal(4)` và chỉ HTTP lấy query param, giao diện có thể sai ở đâu? Thiết kế lại để nút Next/Previous cập nhật URL, còn view và request đọc theo route.

### Bài 8 — Refresh cùng route

Một request category 10 lỗi, người dùng bấm “Thử lại” nhưng URL và query params không đổi. `distinctUntilChanged` có tự phát lại selection không? Hãy dùng `Subject<void>` và `combineLatest`/`startWith` để kích hoạt cùng một GET mới.

### Bài 9 — Navigation bị guard hủy

Ứng dụng bắt đầu chuyển từ catalog 10 sang catalog 20, nhưng guard từ chối và vẫn ở catalog 10. Tại sao gọi HTTP cho catalog 20 ngay từ `NavigationStart` có thể lãng phí? Có nên khẳng định GET 10 được `switchMap` hủy ngay khi navigation vừa bắt đầu không?

### Bài 10 — Điều hướng thay đổi hai nguồn param

Một navigation đổi **categoryId** và **page**. `combineLatest([route.paramMap, route.queryParamMap])` có bảo đảm chỉ phát một tuple cuối cùng không? Hãy nêu một chiến lược lấy snapshot nhất quán sau navigation thành công nếu ứng dụng không chấp nhận các GET trung gian.

### Bài 11 — Test hủy request

Hãy xây dựng test dùng hai `BehaviorSubject<ParamMap>` mô phỏng route, `HttpTestingController` giữ GET A chưa flush, phát category ID B và assert `oldGet.cancelled === true`. Sau đó flush B và xác nhận view là B. Vì sao không nên tiếp tục gọi `oldGet.flush(...)`?

### Bài 12 — GET vs PATCH

Một trang cho phép sửa tên danh mục bằng PATCH rồi chuyển route ngay lập tức. Nếu dùng cùng `switchMap` của GET cho PATCH, thao tác gì có thể bị ngắt ở client? Server có chắc chưa ghi dữ liệu không? Đề xuất owner và chính sách xử lý command ghi phù hợp hơn.

### Bài 13 — Cache theo khóa

Người dùng nhấn Back/Forward giữa trang 1 và 2 của cùng category, tạo nhiều GET lặp lại. Hãy thiết kế `Map<key, Observable<Response>>` hoặc data cache theo `categoryId/page/sort/userScope`. Sau khi sửa sản phẩm trên backend, cache nào cần invalidated để dữ liệu không bị cũ?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Không. `snapshot` chỉ đọc một lần; dùng `route.paramMap.pipe(map(...), distinctUntilChanged(), switchMap(...))` để theo dõi ID mới khi component được reuse.
2. Khóa ví dụ `{ categoryId: 12, page: 3, sort: 'price' }`. `utm_source` không làm thay đổi dữ liệu API trong giả định nên không refetch; nếu currency ảnh hưởng response, phải đưa currency vào parser/key và request.
3. Khi selection B **thực sự được outer Observable phát**, `switchMap` unsubscribe inner GET A rồi subscribe B. Response A không cập nhật view qua inner subscription đã hủy; GET B mới có quyền phát success.
4. Không xử lý lỗi có thể khiến toàn pipeline hoàn tất bằng error và không nghe route mới. Đặt `catchError` **trong `http.get(...).pipe(...)`**, chuyển sang `of({status:'error',...})` và dùng `startWith({status:'loading'})` cho từng request.
5. Subscribe lồng nhau tạo nhiều inner cùng sống, response cũ ghi state mới sai, khó hủy và lỗi inner phân tán. Một `route.paramMap.pipe(switchMap(...))` với `toSignal`/`AsyncPipe` có owner rõ và cancel inner khi route đổi.
6. Không chắc: `categoryId` thuộc parent route. Với config biết trước, đọc `route.parent!.paramMap`; nếu reuse child ở nhiều cấu hình, xử lý `route.parent` có thể null hoặc truyền context từ owner đúng.
7. Có hai nguồn sự thật `page Signal` và URL. Đưa page vào `queryParamMap`/view state, dùng `router.navigate([], {relativeTo: route, queryParams:{page:next},queryParamsHandling:'merge'})` khi click; Back/Forward phát query mới và tự refetch.
8. Không. `distinctUntilChanged` lọc cùng selection. Tạo `refresh$ = new Subject<void>()`; kết hợp `selection$` với `refresh$.pipe(startWith(void 0))` rồi `switchMap` GET. Một `refresh$.next()` phát lại request cho key đang active.
9. `NavigationStart` chỉ là **bắt đầu ý định điều hướng**, có thể bị guard cancel hoặc redirect; chưa phải active route. `switchMap` trên `paramMap` chỉ hủy khi param stream phát selection mới, không nhất thiết ngay `NavigationStart`.
10. Không bảo đảm tuple cập nhật atomic trong mọi tình huống. Có thể lắng nghe `NavigationEnd`, lấy `route.snapshot.paramMap` và `route.snapshot.queryParamMap` trong cùng một callback rồi parse/compare key; nhớ emit snapshot ban đầu.
11. Bắt `oldGet = http.expectOne(...)`, phát `pathParams.next(...)`, kiểm tra `oldGet.cancelled`; bắt GET B, flush B, assert view chứa key B. `HttpTestingController` không cho flush một `TestRequest` đã bị cancel; kiểm tra cờ canceled thay vì cố flush.
12. Unsubscribe PATCH có thể abort ở client nhưng server vẫn có thể đã commit. Không dùng latest-only một cách vô điều kiện cho command ghi; đặt save ở service/NgRx Effect có scope phù hợp, hiển thị accepted/saving/success/error và dùng ACK/idempotency/revision.
13. Cache key tối thiểu gồm category/page/sort và scope ảnh hưởng quyền/response. Khi mutation thành công, invalidate detail và các danh sách có thể bị ảnh hưởng (sort, filter, count), kích hoạt refetch cho watcher đang mở; cache không tự đúng chỉ vì `shareReplay`.

</details>

## 17. Checklist thiết kế route-driven HTTP

Trước khi đưa một HTTP request vào Angular Router flow, hãy xác minh:

1. **Nguồn URL:** Tham số cần đọc nằm ở `route.paramMap` hiện tại hay `route.parent.paramMap`? Query params và fragment có ảnh hưởng response không?
2. **Dữ liệu hợp lệ:** `string | null` đã được parse/validate, có fallback hoặc invalid state cho ID/page sai chưa?
3. **Khóa yêu cầu:** Mọi chiều ảnh hưởng kết quả (path, query, user/tenant, sort/filter) đã nằm trong key? Có `distinctUntilChanged` theo giá trị chưa?
4. **Chính sách hủy:** GET chỉ cần kết quả latest-only đã nằm dưới `switchMap` chưa? Có nested `subscribe` gây request chồng nhau không?
5. **Trạng thái:** Mỗi key mới có loading/success/error rõ và có chặn hiển thị response key cũ như của key mới không?
6. **Lỗi:** `catchError` có nằm trong inner để navigation tiếp theo vẫn chạy không?
7. **Refresh:** Khi URL không đổi nhưng cần retry/invalidate, có trigger riêng không?
8. **Ownership:** `toSignal`/`AsyncPipe` hoặc subscription thủ công có owner và teardown phù hợp không? Service root có cần giữ request sau khi view đóng không?
9. **Router lifecycle:** Guard cancel, redirect, reuse component và cập nhật cả path/query đã được cân nhắc chưa? Có cần sample ở `NavigationEnd` không?
10. **Command riêng:** GET cancellation và POST/PATCH ACK/idempotency có được thiết kế theo **hai hợp đồng khác nhau** không?
11. **Test:** Đã kiểm tra request A canceled khi sang B, lỗi không chết outer stream, key tương đương không refetch và refresh same URL có phát GET chưa?

## 18. Tổng kết

**Chuyển thay đổi tham số thành tải dữ liệu có hủy yêu cầu cũ** nghĩa là biến URL thành **một nguồn trạng thái phản ứng**, parse thành **khóa dữ liệu có kiểu**, và giao quyền sở hữu HTTP cho **một pipeline RxJS với `switchMap`**. `ActivatedRoute.paramMap`/`queryParamMap` cung cấp thay đổi qua các navigation; `distinctUntilChanged` tránh tải trùng; `catchError` trong inner giữ luồng sống; `startWith` mô tả loading cho đúng key; `toSignal`/`AsyncPipe` đưa kết quả vào Angular với vòng đời rõ ràng.

Kết quả quan trọng nhất không phải “mọi GET cũ tuyệt đối chưa từng chạy ở server”, mà là **GET lỗi thời không được phép cập nhật view hiện hành** qua pipeline latest-only. Khi cần refresh, cache, route reuse, resolver hoặc command ghi dữ liệu, hãy xác định owner và chính sách riêng. Cách tiếp cận này kết nối **Signals, RxJS và NgRx** mà không tạo những subscription vô chủ, không nhầm dữ liệu đồng bộ với response bất đồng bộ và có thể kiểm thử chính xác các chuyển đổi trạng thái theo Router.
