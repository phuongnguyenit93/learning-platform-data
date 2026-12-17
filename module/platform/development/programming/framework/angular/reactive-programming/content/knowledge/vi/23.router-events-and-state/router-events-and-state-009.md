# Khôi phục trạng thái khi quay lại và phân biệt với dữ liệu cache

Một người dùng truy cập trang **Danh sách sản phẩm**, lọc nhóm `books`, sắp xếp giá tăng dần, xem **trang 3**, cuộn đến sản phẩm thứ 45 rồi mở chi tiết sản phẩm. Khi nhấn **Back** của trình duyệt, họ mong quay về đúng danh sách và vị trí đang xem, chứ không phải về trang đầu với mọi bộ lọc mặc định.

Câu hỏi tưởng đơn giản ấy bao gồm ít nhất **năm loại trạng thái khác nhau**:

1. **Trạng thái điều hướng**: người dùng đang ở URL nào; `category`, `sort`, `page`, `fragment` là gì?
2. **Trạng thái tương tác của view**: đang mở accordion nào, bản nháp ô tìm kiếm chưa submit, item nào được focus?
3. **Trạng thái lịch sử trình duyệt**: một history entry trước đó lưu thêm thông tin nào qua `NavigationExtras.state`/`history.state`?
4. **Trạng thái vị trí cuộn**: tọa độ cuộn của một entry có được ghi nhớ và khôi phục sau khi DOM đủ nội dung không?
5. **Dữ liệu từ backend được cache**: response GET nào còn hợp lệ theo key, thời hạn, user/tenant và thay đổi trên server?

**Quay lại đúng màn hình không đồng nghĩa dùng lại đúng response cũ.** URL có thể khôi phục bộ lọc và số trang, nhưng dữ liệu của trang đó phải được tải mới hoặc đọc từ cache có chính sách freshness hợp lệ. Ngược lại, cache có thể trả dữ liệu thật nhanh nhưng không tự nhớ người dùng đã chọn trang 3 hay cuộn đến đâu.

Bài thuộc chương **Router và sự kiện** của module **ANGULAR_REACTIVE_PROGRAMMING**. Theo phạm vi module, ta tổ chức trạng thái và luồng sự kiện với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, hủy yêu cầu cũ, quản lý subscription và kiểm thử các chuyển đổi trạng thái. Trọng tâm bài này là **khôi phục trạng thái khi quay lại và phân biệt với dữ liệu cache**: chọn nơi lưu thích hợp cho từng loại state, hiểu các sự kiện Router, xử lý Back/Forward, data invalidation, quyền truy cập và kiểm thử.

> **Phạm vi phiên bản:** ví dụ dùng Angular Router standalone, Signals, `@angular/core/rxjs-interop`, RxJS và `RouterTestingHarness`. Một số API Router liên quan cleanup hoặc scroll phụ thuộc phiên bản; ví dụ `withAutoCleanupInjectors()` chỉ stable từ Angular v22.2. Đề bài không cung cấp version cài trong dự án, nên cần đối chiếu `@angular/router` và `@angular/core` thực tế. Các ID, sản phẩm và thời điểm dưới đây chỉ là dữ liệu minh họa.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích rõ **khôi phục URL/view state**, **khôi phục history entry**, **reuse component** và **cache dữ liệu backend** là những cơ chế khác nhau.
2. Chọn đúng vị trí lưu `filter`, `sort`, `page`, tab, focus, scroll, form draft và kết quả HTTP theo mức độ chia sẻ, tuổi thọ và độ nhạy cảm.
3. Đọc `ActivatedRoute.queryParamMap` như một nguồn phản ứng; chuẩn hóa query string thành dữ liệu có kiểu và cập nhật URL qua `Router.navigate` mà không tạo vòng lặp.
4. Phân biệt `NavigationStart`, `NavigationEnd`, `NavigationCancel`, `NavigationError`, `NavigationSkipped` và `Scroll` trong quá trình điều hướng.
5. Giải thích `navigationTrigger='popstate'` và `NavigationStart.restoredState`; không đồng nhất `popstate` với nút Back đơn thuần hoặc một navigation ID cũ.
6. Dùng `NavigationExtras.state`/`history.state` cho metadata điều hướng nhỏ, nhưng không dùng chúng thay URL hoặc cache server.
7. Thiết kế luồng `URL criteria → RxJS switchMap → HTTP → toSignal → template`, ngăn response A đến muộn ghi đè state của B.
8. Quy định TTL/cache key/invalidation cho GET theo query và auth scope; bảo vệ dữ liệu user trước khi dùng lại cache.
9. Phân biệt lifecycle của component, route injector và detached route handle trong `RouteReuseStrategy`.
10. Kiểm thử deep link, Back/Forward, restoration, race HTTP, cache hit/miss, refresh sau mutation, logout và teardown.

## 2. Bốn cơ chế “quay lại thấy như cũ” nhưng không giống nhau

| Cơ chế | Giữ cái gì? | Nơi lưu | Qua reload/direct link? | Điều gì **không** được bảo đảm? |
| --- | --- | --- | --- | --- |
| **URL state** | Filter, sort, page, search đã áp dụng, item ID | Path/query/fragment | Có, nếu URL và dữ liệu hợp lệ | Không giữ response HTTP, vị trí focus hay bản nháp không xuất hiện trong URL |
| **History entry state** | Metadata nhỏ gắn với một lần điều hướng | `NavigationExtras.state` → `history.state` | Phụ thuộc browser/history entry; không phải lưu trữ bền vững | Không tự có khi mở URL ở tab khác; không đại diện dữ liệu server hiện hành |
| **Component state/reuse** | Signal, form, subscription, DOM instance của view | Memory trong component hoặc detached route handle | Thường không qua full reload | Không tự cập nhật dữ liệu stale; có thể giữ tài nguyên quá lâu |
| **Data cache** | Response GET đã lấy từ server | Service/store/cache adapter | Tùy memory/persistent cache | Không nhớ filter/view position nếu key đó không được lưu riêng |
| **Scroll restoration** | Tọa độ cuộn/anchor của lịch sử điều hướng | Router/viewport strategy | Tùy cấu hình và lifecycle | Không khôi phục dữ liệu bị thiếu, chiều cao trang thay đổi hay focus một cách tuyệt đối |

**Quy tắc cốt lõi:** phục hồi **ý định xem của người dùng** trước (URL, form/view metadata), sau đó quyết định **lấy dữ liệu nào và dữ liệu đó còn mới không**. Cache chỉ là một lựa chọn cho bước lấy dữ liệu, không phải “nơi nhớ” toàn bộ UI.

### 2.1. Vì sao cache có thể đúng nhưng trải nghiệm Back vẫn sai?

```text
/products?category=books&sort=price_asc&page=3
      ↓ click sản phẩm P-045
/products/P-045
      ↓ nhấn Back
/products?category=books&sort=price_asc&page=3
```

Nếu component danh sách lúc quay lại luôn khởi tạo `page = signal(1)`, nó có thể tải trang 1 dù history đã quay về URL chứa `page=3`. Một cache có cả page 3 cũng không sửa sai việc **đọc state**.

Ngược lại, nếu component đọc đúng page 3 nhưng cache key chỉ chứa `category`, cache có thể trả response **page 1** cho key có filter giống nhau. Cần phục hồi đúng criteria và **tra cache bằng đầy đủ criteria**.

### 2.2. Một state có nhiều bản sao phải có chủ sở hữu

Ví dụ có `page` ở URL, một Signal trong component, một FormControl và một field trong NgRx Store; nếu cả bốn đều writable rồi đồng bộ qua các `effect`, rất dễ tạo vòng:

```mermaid
flowchart LR
  URL["URL page"] --> SIGNAL["Signal page"]
  SIGNAL --> STORE["NgRx page"]
  STORE --> URL
  URL --> HTTP["GET page data"]
```

Chọn **một source of truth cho trạng thái điều hướng có thể bookmark**: **URL**. Nếu dùng Signals hoặc NgRx để đọc, xem chúng là **representation dẫn xuất** từ URL. Một event handler có thể yêu cầu điều hướng mới; không tạo effect ghi URL lại sau mỗi lần đọc URL.

## 3. Chọn chỗ lưu từng loại state

| Thông tin | Nơi ưu tiên | Lý do | Cần chú ý |
| --- | --- | --- | --- |
| `productId` | Route path `/products/:id` | Deep link, chia sẻ, refresh | Kiểm tra ID, quyền và 404 ở server |
| `category`, `sort`, `page` | URL query params | Back/Forward, bookmark, link | Parse/normalize; tránh thông tin nhạy cảm |
| Tab có ý nghĩa riêng với nội dung | Query/fragment nếu cần share | Có thể mở lại cùng tab bằng URL | Không dùng fragment tùy tiện cho secret |
| Tab purely visual không cần share | Component Signal hoặc state owner | Không làm URL dài không cần thiết | Mất khi component destroy trừ khi chủ động restore |
| Con trỏ focus, accordion, vị trí card | View state hoặc history metadata nhỏ | Có thể phục hồi trong cùng flow | Không phải dữ liệu cache; phải kiểm tra phần tử còn tồn tại |
| Scroll | `withInMemoryScrolling` hoặc scroll coordinator | Tích hợp Router/viewport | Nội dung async có thể đổi chiều cao |
| Form draft chưa submit | Component/feature store, có thể persistence có kiểm soát | Quyết định theo thời gian sống nghiệp vụ | Không gửi PII vào URL/history/cache tùy tiện |
| Danh sách sản phẩm từ GET | Cache keyed theo query + scope, TTL | Tăng tốc; giảm request | Có thể stale, cần revalidate/invalidate |
| Chi tiết sản phẩm GET | Cache theo ID + scope | Có thể dùng lại giữa list/detail | Giá, tồn kho, quyền có thể đổi |
| Token/đơn hàng private | Auth/security-aware owner | Chỉ hiển thị đúng user/tenant | Không đặt secret trong URL/history |
| Nút Back đã bấm | Router navigation events | Quan sát luồng điều hướng | Không dùng sự kiện như nguồn canonical cho filter |
| State phục vụ toàn app | Root service/NgRx có boundary rõ | Chia sẻ theo nhu cầu | Logout không tự destroy root |

**Heuristic:** nếu gửi URL cho người khác mà họ có thể hiểu/truy cập cùng **lựa chọn hiển thị** (nếu được quyền), thông tin đó là ứng viên tốt cho URL. Nếu dữ liệu được tải từ server và có thể đổi bất kỳ lúc nào, đó là ứng viên cho cache **với freshness policy**, không phải query param chứa toàn bộ response.

## 4. Back/Forward tạo navigation mới, không “quay ngược đồng hồ Angular”

Angular Router cung cấp `Router.events` với các loại event cho vòng đời navigation. Đường đi thông thường:

```mermaid
sequenceDiagram
  participant U as Người dùng
  participant B as Browser history
  participant R as Angular Router
  participant C as Route component
  U->>B: Nhấn Back/Forward
  B->>R: popstate + history entry
  R->>R: NavigationStart (id mới, restoredState?)
  R->>R: Guards/Resolvers
  alt Navigation thành công
    R->>C: Activate/reuse route
    R->>R: NavigationEnd
    R-->>C: Scroll event / restoration
  else Bị từ chối hoặc lỗi
    R->>R: NavigationCancel hoặc NavigationError
    R->>B: Có thể hiệu chỉnh history theo cấu hình
  end
```

### 4.1. Các sự kiện cần phân biệt

| Event | Ý nghĩa | Sử dụng thực tế |
| --- | --- | --- |
| `NavigationStart` | Bắt đầu một navigation, có URL đích và trigger | Telemetry, đọc `restoredState` khi `popstate` |
| `RoutesRecognized` | Router đã nhận diện route | Quan sát route snapshot được nhận diện |
| `GuardsCheckStart/End` | Bắt đầu/kết thúc kiểm tra guard | Debug quyền truy cập |
| `ResolveStart/End` | Đang giải resolver | Debug data blocking trước activation |
| `NavigationEnd` | Navigation thành công | Analytics page view, breadcrumb cập nhật theo URL hoàn tất |
| `NavigationCancel` | Navigation bị hủy/chặn/redirect | Không coi URL đích đã được chấp nhận |
| `NavigationError` | Navigation lỗi | Chuyển lỗi thành feedback phù hợp |
| `NavigationSkipped` | Router bỏ qua navigation, ví dụ same URL theo config | Không phát lại page view vì không thực sự điều hướng |
| `Scroll` | Hỗ trợ đồng bộ cuộn | Đọc `position`/`anchor`, xử lý khi nội dung đã render |

**Không dùng `NavigationStart` để cập nhật ngay UI như thể route chắc chắn đã thành công.** Guard có thể chặn, resolver có thể lỗi, hoặc navigation bị thay thế bằng navigation khác. URL/query active hoặc `NavigationEnd` là tín hiệu phù hợp hơn tùy việc cần làm.

### 4.2. `navigationTrigger` không chỉ có Back

`NavigationStart.navigationTrigger` có thể là:

- `imperative`: code gọi `router.navigate(...)`/`navigateByUrl(...)`.
- `popstate`: browser history traversal, gồm **Back hoặc Forward**; cũng có thể do code tương tác history.
- `hashchange`: trường hợp phù hợp với thay đổi fragment/hash theo cấu hình.

`popstate` **không cho biết chắc người dùng nhấn Back hay Forward**. Muốn biết hướng chính xác trong một workflow, cần dựa thêm vào history entry/đánh dấu state riêng có hợp đồng rõ ràng; không suy từ trigger.

### 4.3. Navigation ID luôn có thể thay đổi khi quay lại

Ví dụ minh họa:

```text
Navigation 10: /products?page=3
Navigation 11: /products/P-045
Navigation 12: Back → /products?page=3 (navigation mới)
               event.id = 12
               event.restoredState.navigationId có thể là 10
```

Router **không “chạy lại navigation 10”**; nó tạo navigation mới với ID mới. `restoredState.navigationId` là ID gắn với entry đã được lưu trước đó, không phải ID của navigation hiện tại. Dùng nó để liên hệ một entry lịch sử với metadata đã lưu, không làm cache key cho sản phẩm hoặc nhận diện user.

## 5. `NavigationExtras.state` và `history.state`: metadata của entry, không phải cache

Một lần điều hướng có thể gắn dữ liệu nhỏ vào history entry:

```ts
import { Component, inject } from '@angular/core';
import { Router } from '@angular/router';

@Component({
  selector: 'app-product-card',
  standalone: true,
  template: `
    <button (click)="openDetail()">Xem chi tiết</button>
  `
})
export class ProductCardComponent {
  private readonly router = inject(Router);

  openDetail(): void {
    void this.router.navigate(
      ['/products', 'P-045'],
      {
        state: {
          from: 'catalog',
          returnFocusId: 'product-P-045'
        }
      }
    );
  }
}
```

Theo hợp đồng Router, `state` từ navigation extras được ghi cùng `navigationId` vào `history.state` khi điều hướng. Trong navigation đang thực hiện, phiên bản Angular hiện đại cung cấp `Router.currentNavigation()` để xem thông tin của navigation hiện hành; sau navigation, dữ liệu đã ghi vào entry nằm trong history state.

### 5.1. Đọc `history.state` có guard và validate schema

Nếu cần đọc từ component đang active:

```ts
import { isPlatformBrowser } from '@angular/common';
import {
  Component,
  PLATFORM_ID,
  inject
} from '@angular/core';

interface EntryHint {
  from?: unknown;
  returnFocusId?: unknown;
  navigationId?: unknown;
}

@Component({
  selector: 'app-product-detail',
  standalone: true,
  template: '<p>Chi tiết sản phẩm.</p>'
})
export class ProductDetailComponent {
  private readonly platformId = inject(PLATFORM_ID);

  readonly hint = this.readHint();

  private readHint(): string | null {
    if (!isPlatformBrowser(this.platformId)) return null;

    const state: unknown = window.history.state;

    if (typeof state !== 'object' || state === null) {
      return null;
    }

    const hint = state as EntryHint;

    return typeof hint.returnFocusId === 'string' &&
      /^product-[A-Za-z0-9-]+$/.test(hint.returnFocusId)
        ? hint.returnFocusId
        : null;
  }
}
```

Đây là **metadata gợi ý**, không phải dữ liệu bắt buộc để render chi tiết. Khi mở trực tiếp URL `/products/P-045`, history entry có thể **không** chứa `returnFocusId`; component phải hoạt động bình thường.

**Không đặt access token, email, thông tin thanh toán, dữ liệu đơn hàng private hay nguyên response server vào history state.** History state không phải kho dữ liệu bí mật, không có TTL/cache invalidation chuẩn của domain và có thể bị ghi lại bởi một navigation sau.

### 5.2. Đọc `restoredState` khi popstate

```ts
import {
  DestroyRef,
  Injectable,
  inject
} from '@angular/core';
import {
  NavigationEnd,
  NavigationStart,
  Router
} from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Injectable({ providedIn: 'root' })
export class NavigationTrace {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.router.events.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(event => {
      if (event instanceof NavigationStart) {
        if (event.navigationTrigger === 'popstate') {
          const previousEntryId =
            event.restoredState?.navigationId ?? null;

          console.debug('History traversal', {
            newNavigationId: event.id,
            previousEntryId,
            targetUrl: event.url
          });
        }

        return;
      }

      if (event instanceof NavigationEnd) {
        console.debug('Navigation completed', event.urlAfterRedirects);
      }
    });
  }
}
```

Đây là trace minh họa, không phải hệ thống analytics production. Root service có thể ghi lâu dài: cần chính sách consent và không log query chứa dữ liệu nhạy cảm. **Lưu ý:** `restoredState` chỉ là hint gắn với entry của `popstate`. Không dùng nó để tự phục hồi toàn bộ product list response, và không tuyên bố `event.id === restoredState.navigationId`.

### 5.3. `state` khác `info`

Trong những Angular versions hỗ trợ, `NavigationExtras.info` là dữ liệu **tạm của navigation hiện hành**, hữu ích cho animation/nguồn mở view; nó không được ghi lại vào `history.state` như `state`. Một giá trị “được click từ grid” dùng để chọn animation có thể thuộc `info`; một return-focus hint cho history entry có thể thuộc `state`.

Hai trường đều không thay URL khi cần bookmark. Không dùng `info` để khôi phục filter sau Back.

## 6. URL là nguồn chuẩn cho filter, sort và pagination

Ví dụ URL:

```text
/products?category=books&sort=price_asc&page=3
```

Nó thể hiện **ý định hiển thị** của người dùng. Khi mở lại URL trong tab khác, ứng dụng có đủ thông tin để yêu cầu danh sách tương ứng từ API; response thực tế phụ thuộc dữ liệu và quyền tại thời điểm mở.

### 6.1. Parse query params bằng hàm thuần

Đừng tin giá trị URL luôn hợp lệ: `page=-2`, `page=abc`, `sort=unknown` hoặc key lặp có thể xuất hiện từ link ngoài. Chuẩn hóa ở ranh giới Router:

```ts
import { ParamMap } from '@angular/router';

export type CatalogCategory = 'all' | 'books' | 'electronics';
export type CatalogSort = 'newest' | 'price_asc';

export interface CatalogCriteria {
  category: CatalogCategory;
  sort: CatalogSort;
  page: number;
}

export const DEFAULT_CRITERIA: CatalogCriteria = {
  category: 'all',
  sort: 'newest',
  page: 1
};

export function parseCatalogCriteria(
  params: ParamMap
): CatalogCriteria {
  const rawCategory = params.get('category');
  const category: CatalogCategory =
    rawCategory === 'books' || rawCategory === 'electronics'
      ? rawCategory
      : 'all';

  const sort: CatalogSort =
    params.get('sort') === 'price_asc' ? 'price_asc' : 'newest';

  const rawPage = params.get('page');
  const pageNumber = rawPage === null ? NaN : Number(rawPage);

  const page = rawPage !== null &&
    /^[1-9]\d*$/.test(rawPage) &&
    Number.isSafeInteger(pageNumber) &&
    pageNumber <= 100
      ? pageNumber
      : 1;

  return { category, sort, page };
}

export function equalCatalogCriteria(
  a: CatalogCriteria,
  b: CatalogCriteria
): boolean {
  return a.category === b.category &&
    a.sort === b.sort &&
    a.page === b.page;
}

export function criteriaKey(c: CatalogCriteria): string {
  return JSON.stringify([c.category, c.sort, c.page]);
}
```

Đặt giới hạn page=100 chỉ để minh họa policy của demo. Với API thật phải dùng giới hạn server cung cấp, validate ký tự/độ dài search, normalize sort, và phân quyền. Hàm `parseCatalogCriteria` **không gọi Router.navigate**, không request HTTP; do đó unit test cực kỳ rõ ràng.

### 6.2. Đọc query param như dòng thay đổi, không chỉ snapshot constructor

`ActivatedRoute.snapshot.queryParamMap` là **ảnh chụp ở một thời điểm**. Component có thể được tái sử dụng khi chỉ query params thay đổi, nên một field chỉ đọc snapshot lúc tạo có thể không phản ứng với `?page=4` sau đó.

```ts
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

@Component({
  selector: 'app-catalog-criteria',
  standalone: true,
  template: `
    <p>Trang hiện tại: {{ criteria().page }}</p>
  `
})
export class CatalogCriteriaComponent {
  private readonly route = inject(ActivatedRoute);

  readonly criteria = toSignal(
    this.route.queryParamMap.pipe(
      map(parseCatalogCriteria),
      distinctUntilChanged(equalCatalogCriteria)
    ),
    {
      initialValue: parseCatalogCriteria(
        this.route.snapshot.queryParamMap
      )
    }
  );
}
```

Ở đây URL vẫn là **source of truth**; Signal chỉ là representation giúp template/`computed` đọc. Không có Signal writable `currentPage` thứ hai phải đồng bộ về URL.

### 6.3. Cập nhật URL từ ý định người dùng

```ts
import { ActivatedRoute, Router } from '@angular/router';

// Trong component đã inject router và route:
setCategory(next: CatalogCategory): void {
  void this.router.navigate([], {
    relativeTo: this.route,
    queryParams: {
      category: next === 'all' ? null : next,
      page: null
    },
    queryParamsHandling: 'merge'
  });
}

setSort(next: CatalogSort): void {
  void this.router.navigate([], {
    relativeTo: this.route,
    queryParams: {
      sort: next === 'newest' ? null : next,
      page: null
    },
    queryParamsHandling: 'merge'
  });
}

goToPage(next: number): void {
  if (!Number.isInteger(next) || next < 1 || next > 100) return;

  void this.router.navigate([], {
    relativeTo: this.route,
    queryParams: { page: next === 1 ? null : next },
    queryParamsHandling: 'merge'
  });
}
```

`queryParamsHandling:'merge'` giữ những query params không được thay đổi; giá trị `null` loại bỏ param theo xử lý của Router. Chọn **`replaceUrl:true`** khi chỉ muốn cập nhật một lựa chọn liên tục (ví dụ ô search từng ký tự) mà không tạo quá nhiều history entries. Với hành động điều hướng có ý nghĩa “chọn trang”, để mặc định push entry thường tốt hơn cho Back/Forward.

**Quan trọng:** không đặt thêm một effect kiểu `effect(() => router.navigate(... criteria()))` trong khi `criteria()` lại đọc URL. Mô hình nên là: **handler → navigate → route.queryParamMap → derived state**.

## 7. Ví dụ Angular: danh sách sản phẩm khôi phục theo URL và tải dữ liệu mới nhất

Đây là cấu trúc tự chứa cho một trang list. Các type `CatalogCriteria` và hàm parse/equality/key ở mục 6 dùng lại. API GET tạo Observable lạnh; mỗi query khác sẽ cancel subscription đang chạy của request cũ.

### 7.1. HTTP API và các trạng thái

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface Product {
  id: string;
  title: string;
  priceVnd: number;
}

export type CatalogLoadState =
  | { kind: 'loading'; criteria: CatalogCriteria }
  | {
      kind: 'success';
      criteria: CatalogCriteria;
      items: readonly Product[];
    }
  | { kind: 'error'; criteria: CatalogCriteria };

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  list(c: CatalogCriteria): Observable<readonly Product[]> {
    return this.http.get<Product[]>('/api/products', {
      params: {
        category: c.category,
        sort: c.sort,
        page: c.page
      }
    });
  }
}
```

`success([])` là một response rỗng thành công, không phải `loading` hoặc `error`. Dữ liệu `priceVnd` là thông tin hiển thị; backend vẫn phải xác minh giá khi người dùng đặt hàng.

### 7.2. Component URL → RxJS → Signal

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import {
  ActivatedRoute,
  Router
} from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <h1>Danh sách sản phẩm</h1>
      <p>Danh mục: {{ criteria().category }}</p>
      <p>Sắp xếp: {{ criteria().sort }}</p>
      <p>Trang: {{ criteria().page }}</p>

      <button (click)="setCategory('books')">Sách</button>
      <button (click)="setCategory('electronics')">Điện tử</button>
      <button (click)="goToPage(criteria().page + 1)">
        Trang tiếp
      </button>

      @if (state(); as vm) {
        @if (vm.kind === 'loading') {
          <p>Đang tải trang {{ vm.criteria.page }}...</p>
        } @else if (vm.kind === 'error') {
          <p role="alert">Không tải được danh sách.</p>
        } @else {
          <p>Có {{ vm.items.length }} sản phẩm.</p>
          <ul>
            @for (item of vm.items; track item.id) {
              <li>{{ item.title }}</li>
            }
          </ul>
        }
      }
    </section>
  `
})
export class CatalogPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(CatalogApi);

  private readonly criteria$ = this.route.queryParamMap.pipe(
    map(parseCatalogCriteria),
    distinctUntilChanged(equalCatalogCriteria)
  );

  readonly criteria = toSignal(this.criteria$, {
    initialValue: parseCatalogCriteria(
      this.route.snapshot.queryParamMap
    )
  });

  readonly state = toSignal(
    this.criteria$.pipe(
      switchMap(criteria =>
        this.api.list(criteria).pipe(
          map(items => ({
            kind: 'success' as const,
            criteria,
            items
          })),
          catchError(() =>
            of<CatalogLoadState>({
              kind: 'error',
              criteria
            })
          ),
          startWith({
            kind: 'loading',
            criteria
          } as const)
        )
      )
    ),
    {
      initialValue: {
        kind: 'loading',
        criteria: parseCatalogCriteria(
          this.route.snapshot.queryParamMap
        )
      } as CatalogLoadState
    }
  );

  setCategory(next: CatalogCategory): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        category: next === 'all' ? null : next,
        page: null
      },
      queryParamsHandling: 'merge'
    });
  }

  goToPage(page: number): void {
    if (!Number.isInteger(page) || page < 1 || page > 100) return;

    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: page === 1 ? null : page },
      queryParamsHandling: 'merge'
    });
  }
}
```

### 7.3. Diễn giải ranh giới

1. Router cung cấp `queryParamMap` mỗi khi URL active thay đổi theo navigation phù hợp.
2. `parseCatalogCriteria` và `distinctUntilChanged` bỏ các biến thể query không làm thay đổi criteria có ý nghĩa.
3. `toSignal(criteria$)` cung cấp criteria đồng bộ cho template. Nó tạo subscription riêng tới **query param stream**, không tự tạo HTTP.
4. `toSignal(state$)` subscribe pipeline HTTP **một lần** trong scope component. Mỗi criteria mới được `switchMap` dùng để hủy inner GET cũ và bắt đầu GET mới.
5. `catchError` nằm trong inner, nên lỗi trang 3 không làm component mất khả năng tải trang 4.
6. `startWith` biểu diễn loading mới ngay khi request bắt đầu; response cũ không được giữ dưới nhãn trang mới.
7. Khi component bị destroy, subscription do `toSignal` tạo được dọn theo injection context; ở client HTTP request đang active có thể được abort.
8. Khi Back về URL trang 3, pipeline parse lại criteria trang 3 và tải dữ liệu phù hợp. **Không có lời hứa dùng lại đúng body HTTP trước đó** nếu chưa thêm cache.

Cũng cần nhớ: nếu route config cho phép reuse **cùng component khi query param đổi**, `queryParamMap` vẫn cần là nguồn phản ứng; không dùng only-in-constructor `snapshot`. Nếu route được destroy rồi tái tạo, URL vẫn cho ra criteria đúng ngay từ đầu.

### 7.4. Test nào sẽ thất bại nếu dùng `mergeMap` thay `switchMap`?

Giả sử query trang 2 phát trước, request A chậm; người dùng đổi trang 3, request B trả nhanh; A trả muộn. Với `mergeMap`, emission A có thể tới sau B và đổi `state` về trang 2. Với `switchMap`, khi B được phát thì A bị unsubscribe và không thể cập nhật `state` nữa. Nếu cả hai request đi qua cache chia sẻ, phần **cache write** cũng cần guard riêng theo epoch/scope để kết quả A cũ không tạo entry sai.

## 8. Back/Forward, mở link trực tiếp và `replaceUrl`

Một flow thực tế:

```text
T0  /products?category=books&sort=price_asc&page=3
T1  /products/P-045
T2  Back → /products?category=books&sort=price_asc&page=3
T3  Forward → /products/P-045
T4  Reload trang chi tiết
T5  Copy URL list vào tab mới
```

| Hành động | URL được khôi phục? | Data được lấy từ đâu? | View local có còn không? |
| --- | --- | --- | --- |
| Back từ detail | Có, nếu history entry còn | Fresh GET hoặc cache hợp lệ | Không mặc định; component thường được tạo lại |
| Forward về detail | URL detail | Fresh GET hoặc cache theo ID | Tùy reuse/component lifetime |
| Reload | Browser giữ URL hiện tại | Tải lại app; cache memory thường mất | Form/Signal local thường mất |
| Direct link tab mới | URL được copy | Nguồn dữ liệu của tab mới | Không có history metadata từ tab gốc |
| Navigate query khác trong cùng route | URL được cập nhật | GET theo key mới | Component có thể được reuse |
| Hủy navigation bởi guard | URL/route có thể được Router rollback | Không coi route đích active | Phụ thuộc cơ chế cancel |

### 8.1. Khi nào dùng `replaceUrl:true`?

```ts
// Khi người dùng gõ vào bộ lọc q theo từng ký tự,
// mỗi ký tự không nhất thiết là một history entry đáng giữ.
void router.navigate([], {
  relativeTo: route,
  queryParams: { q: normalizedSearch },
  queryParamsHandling: 'merge',
  replaceUrl: true
});
```

`replaceUrl` thay **entry hiện hành**, nên Back có thể quay về trang trước đó, không quay lại mỗi ký tự đã gõ. Ngược lại, nếu user chọn từ trang 2 sang trang 3 bằng pager, tạo history entry mới thường giúp Back về trang 2. Đây là quyết định UX, không phải mẹo tối ưu request.

### 8.2. Một nút “Quay lại danh sách” khác nút Back của browser

`Location.back()` hoặc browser Back đi đến **entry trước trong history**, có thể là một website/trang hoàn toàn khác. Nếu yêu cầu sản phẩm là “trở về đúng danh sách sản phẩm”, có thể điều hướng **đích xác URL list** với criteria đã được giữ một cách hợp lệ, không phụ thuộc browser đã từng vào list hay chưa.

```ts
import { Router } from '@angular/router';

function returnToCatalog(
  router: Router,
  criteria: CatalogCriteria
): void {
  void router.navigate(['/products'], {
    queryParams: {
      category: criteria.category,
      sort: criteria.sort,
      page: criteria.page
    }
  });
}
```

Không đọc một `returnTo` URL từ query string rồi `window.location.href = returnTo` mà không validate origin/path. Tránh open redirect, thông tin riêng tư trong URL và điều hướng không được phép. Khi direct link vào detail, xác định fallback list mặc định.

## 9. Scroll restoration: cùng URL chưa bảo đảm đúng vị trí cuộn

Một danh sách vô hạn cần phân biệt **khôi phục tiêu chí** với **khôi phục scroll**.

### 9.1. Cấu hình Router scrolling

```ts
import { ApplicationConfig } from '@angular/core';
import {
  provideRouter,
  withInMemoryScrolling
} from '@angular/router';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(
      routes,
      withInMemoryScrolling({
        scrollPositionRestoration: 'enabled',
        anchorScrolling: 'enabled'
      })
    )
  ]
};
```

Theo tài liệu Router, `scrollPositionRestoration:'enabled'` hỗ trợ khôi phục vị trí trên history traversal; ở navigation thông thường sẽ chuyển về đầu trang hoặc theo anchor. `anchorScrolling:'enabled'` áp dụng với fragment trong điều kiện hỗ trợ; với `popstate`, Router ưu tiên restoration của vị trí đã lưu thay vì tự cuộn đến anchor.

### 9.2. Dữ liệu đến sau làm tọa độ cuộn không còn phù hợp

```text
T0: page 3 đã render 50 item; scrollY = 1600
T1: mở detail → danh sách bị destroy
T2: Back → page 3, DOM mới chỉ có spinner cao 80 px
T3: Router cố khôi phục scrollY = 1600
T4: HTTP mới trả, 50 item được render
```

Nếu restoration chạy khi DOM còn ít nội dung, việc cuộn có thể bị giới hạn hoặc không đúng vị trí mong muốn. Với SSR/hydration/infinite-scroll, cần phối hợp **khi dữ liệu và container đã sẵn sàng**, ví dụ lưu anchor theo **product ID** và cuộn đến phần tử đã render, hoặc tự xử lý `Scroll` sau khi view model thành công.

### 9.3. Quan sát `Scroll` đúng nghĩa

```ts
import { DestroyRef, Injectable, inject } from '@angular/core';
import {
  Router,
  Scroll as RouterScroll
} from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Injectable({ providedIn: 'root' })
export class ScrollTrace {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.router.events.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(event => {
      if (event instanceof RouterScroll) {
        console.debug({
          position: event.position, // [x,y] khi khôi phục history
          anchor: event.anchor       // fragment nếu có
        });
      }
    });
  }
}
```

Ví dụ chỉ quan sát metadata. Nếu viết coordinator tự gọi `ViewportScroller.scrollToPosition(...)` hoặc `scrollToAnchor(...)`, phải biết thời điểm data render/viewport ổn định, tránh vừa bật auto scrolling vừa gọi restore lần hai gây nhảy màn hình. Không truy cập `window/document` trực tiếp ở SSR mà thiếu guard.

## 10. `RouteReuseStrategy`: giữ component khác hoàn toàn cache response

Mặc định, Angular Router thường **hủy component khi điều hướng ra ngoài route** và tạo component mới khi quay lại, trừ khi reuse phù hợp. Tuy nhiên **cùng route config với params/query khác** có thể reuse component đang active. Nếu dự án đăng ký `RouteReuseStrategy` tùy chỉnh để **detach và reattach**, cả component instance, child view, Signals, form và một số subscription có thể được giữ trong memory.

| Câu hỏi | Dùng data cache | Dùng detached component reuse |
| --- | --- | --- |
| Giữ response GET? | Có, theo key và TTL | Có thể đang nằm trong state của component được giữ |
| Giữ input text/form chưa submit? | Không tự nhiên | Có, nếu component instance còn |
| Giữ DOM và focus local? | Không | Có thể, tùy reattach/render |
| Giữ subscription đang mở? | Tùy owner của cache | Có thể tiếp tục vì component chưa destroy |
| Có tự cập nhật dữ liệu mới nhất? | Không, nếu chưa revalidate | Không, nếu không chủ động refresh |
| Tốn memory? | Theo số entry/value | Theo toàn bộ detached view/component tree |
| Qua reload? | Chỉ nếu cache persistent | Không; detached handle là memory |
| An toàn khi logout? | Phải invalidate theo auth scope | Phải hủy/loại bỏ handles nhạy cảm |

### 10.1. Chỉ dùng reuse khi có nhu cầu chính đáng

Giữ nguyên một form lớn hay tab workspace phức tạp có thể cải thiện UX, nhưng chi phí cao:

- Detached view có thể giữ subscription, timer hoặc effect và tiếp tục hoạt động.
- Service/component provider của view chưa bị destroy cho đến lúc handle thật sự được dọn.
- Có thể giữ dữ liệu user A khi user B đăng nhập trên cùng runtime.
- Cache key của handle phải phân biệt route params, query, user/tenant và policy tương ứng.
- Nếu giữ quá nhiều handles, memory tăng và state có thể cũ.

Không viết custom `RouteReuseStrategy` chỉ vì muốn quay về `page=3`. **URL state** đã giải quyết trường hợp đó. Nếu chỉ muốn tránh fetch lại dữ liệu GET, **response cache** thường đơn giản hơn detached component reuse.

### 10.2. Route provider không tự mất khi rời URL

`Route.providers` tạo route `EnvironmentInjector` có vòng đời không đồng nghĩa với việc component route bị destroy. Trong những cấu hình Router hiện hành, injector route có thể được giữ/cached sau khi rời URL.

Từ Angular **v22.2**, `withAutoCleanupInjectors()` (opt-in) cho phép Router tự dọn những route injector không còn active hoặc được giữ bởi reuse strategy, tùy các hook của strategy. Với custom strategy, cần xem `shouldDestroyInjector` và `retrieveStoredRouteHandles`. Trên bản cũ, không import API chưa có mà giả định nó tồn tại.

### 10.3. Khi discard detached handle phải destroy đúng cách

Tài liệu Router hiện hành cung cấp `destroyDetachedRouteHandle(...)` khi custom strategy chủ động loại bỏ một handle. Đừng chỉ `Map.delete(key)` rồi coi Angular đã dọn mọi resource trong view. Chi tiết API phụ thuộc phiên bản và strategy, nên implement/test theo source version thực cài.

**Không đồng nhất:** route component bị destroy ≠ route EnvironmentInjector bị destroy ≠ cache backend bị invalidated. Chúng thuộc ba owner và ba chính sách lifecycle.

## 11. Cache dữ liệu backend: key, TTL, freshness và invalidation

`HttpClient.get(...)` tự nó **không cung cấp cache ứng dụng tự động** cho mọi query. Một Observable HTTP thường là **cold**: subscriber mới có thể tạo request mới. Nếu user quay lại URL trang 3, component mới subscribe API → có thể gửi GET mới, trừ khi có layer cache HTTP/NgRx/service/interceptor/browser cache thích hợp.

### 11.1. Một cache đúng cần tối thiểu các trường

| Thành phần | Ý nghĩa | Lỗi nếu thiếu |
| --- | --- | --- |
| **Key** | Endpoint + filter + sort + page + locale + auth scope/tenant tùy dữ liệu | Trả dữ liệu trang/tenant khác |
| **Value** | Response đã validate schema | Cache object lỗi contract |
| **Timestamp/TTL** | Dữ liệu được coi là fresh tới khi nào | Giữ dữ liệu cũ vô hạn |
| **Invalidation** | Khi mutation liên quan, logout, đổi tenant/quyền | Dữ liệu stale hoặc lộ giữa user |
| **In-flight policy** | Có chia sẻ GET đang chạy không | Hai component mở cùng query gửi trùng request |
| **Error policy** | Có giữ lỗi hay chỉ cache success | Một lỗi tạm thời thành lỗi “vĩnh viễn” |
| **Teardown** | Ai giữ producer/subscription | Cache root giữ connection không mong muốn |
| **Revalidation** | Khi nào phải fetch mới dù đã cache | UI hiển thị dữ liệu stale sau khi quay lại |

### 11.2. Cache memory đơn giản với TTL và generation

Ví dụ này chủ động **không** khẳng định đã chia sẻ các GET đang chạy. Nó cache **response thành công**, có TTL và epoch để response từ trước khi reset/logout không ghi ngược vào cache sau reset:

```ts
import { Injectable, inject } from '@angular/core';
import { Observable, of, tap } from 'rxjs';
import { CatalogApi, Product } from './catalog-api';

interface CacheEntry {
  items: readonly Product[];
  storedAt: number;
}

@Injectable({ providedIn: 'root' })
export class CatalogResponseCache {
  private readonly api = inject(CatalogApi);
  private readonly entries = new Map<string, CacheEntry>();
  private epoch = 0;

  readonly ttlMs = 60_000;

  get(
    criteria: CatalogCriteria,
    scopeKey: string
  ): Observable<readonly Product[]> {
    const key = JSON.stringify([scopeKey, criteriaKey(criteria)]);
    const now = Date.now();

    const cached = this.entries.get(key);

    if (
      cached &&
      now - cached.storedAt >= 0 &&
      now - cached.storedAt < this.ttlMs
    ) {
      return of(cached.items);
    }

    const issuedEpoch = this.epoch;

    return this.api.list(criteria).pipe(
      tap(items => {
        // Nếu logout/invalidate xảy ra khi request còn chạy,
        // response cũ không được ghi vào cache hiện tại.
        if (issuedEpoch !== this.epoch) return;

        this.entries.set(key, {
          items,
          storedAt: Date.now()
        });
      })
    );
  }

  invalidateAll(): void {
    this.epoch++;
    this.entries.clear();
  }
}
```

**Những giới hạn cố ý:**

- `scopeKey` **phải đến từ auth context đáng tin**, gồm user/tenant/permission generation cần thiết; không lấy bừa từ query param do người dùng tự sửa.
- `epoch` chặn cache write sau `invalidateAll`, nhưng **không hủy request đang chạy** và không tự ngăn observer cũ hiển thị dữ liệu. UI/state layer cần `switchMap` hoặc request ID/scope guard riêng.
- Nếu hai consumer yêu cầu cùng key trước khi response về, ví dụ này có thể tạo **hai GET**. Muốn deduplicate, cần in-flight cache hoặc shared Observable có teardown, loại bỏ lỗi và chính sách key đúng.
- `Date.now` là đồng hồ hệ thống; production nên inject clock/time provider để test TTL ổn định, giải quyết thời gian nhảy và hệ thống đo freshness.
- Cache theo TTL không tự biết server vừa đổi giá; mutation phải gọi invalidate đúng key hoặc revalidate.
- Memory cache không tồn tại qua reload; nếu persist storage, cần schema/version/TTL/privacy và xử lý SSR.

### 11.3. Cache hit không có nghĩa UI nên khỏi revalidate

Hai cách hiển thị:

1. **Cache-first:** nếu entry còn fresh thì trả ngay, không fetch mới. Tốt cho dữ liệu ít thay đổi nhưng có thể stale trong TTL.
2. **Stale-while-revalidate:** hiển thị cached items tức thì và đồng thời fetch bản mới, sau đó cập nhật UI khi bản mới về; cần state rõ `cached/fresh/loading/error`, guard key/scope và policy khi revalidation lỗi.

Một sơ đồ:

```mermaid
flowchart TD
  URL["URL criteria"] --> KEY["Key = scope + criteria"]
  KEY --> HIT{"Có cache hit?"}
  HIT -->|Có| CACHED["Hiển thị cached (stale/fresh status)"]
  HIT -->|Không| LOAD["Loading"]
  CACHED --> REFRESH{"Có cần revalidate?"}
  REFRESH -->|Không| DONE["Giữ cache trong TTL"]
  REFRESH -->|Có| GET["GET server"]
  LOAD --> GET
  GET --> SUCCESS["Validate + cập nhật cache/state"]
  GET --> ERROR["Giữ stale? Báo lỗi? theo policy"]
```

Nếu cache và HTTP đều phát trong một pipeline, cần test trình tự **cached → fresh**; nếu logout xảy ra giữa hai bước, response scope cũ không được ghi vào UI hoặc cache. Một entry `success([])` có thể là cache hợp lệ; không đồng nhất mảng rỗng với cache miss.

### 11.4. `shareReplay` không thay thế cache policy

```ts
import { shareReplay } from 'rxjs';

const sharedGet$ = api.list(criteria).pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true
  })
);
```

Chỉ những consumer subscribe vào **cùng `sharedGet$` instance** mới chia sẻ execution. Nếu mỗi lần gọi lại tạo `api.list(...).pipe(shareReplay(...))` mới, chúng vẫn có thể tạo các HTTP request khác nhau.

`refCount:false` có thể giữ nguồn dài hạn sau khi không còn consumer. Ngay cả khi HTTP hữu hạn, caching Observable cần quản lý key, error, thời hạn, invalidation và quyền user; `shareReplay(1)` không tự xử lý các điều đó.

## 12. URL restoration và data cache có thể cho kết quả khác nhau

Hãy phân biệt hai “chiều”:

- **Tiêu chí truy vấn được phục hồi:** URL `/products?category=books&sort=price_asc&page=3`.
- **Dữ liệu đã lưu trong cache:** một danh sách sản phẩm ứng với key `(scope, category=books, sort=price_asc, page=3)` tại thời điểm trước.

Ví dụ dữ liệu thời gian:

| Mốc | Sự kiện | Kỳ vọng |
| --- | --- | --- |
| T0 | User A mở list page 3, GET trả dữ liệu phiên bản V1 | Hiển thị V1; cache có key A/books/price_asc/3 |
| T1 | A mở detail P-045 | URL đổi; list component có thể destroy |
| T2 | Admin sửa giá P-045 trên server | Cache V1 có thể đã stale |
| T3 | A bấm Back trong TTL cache | URL/criteria page 3 khôi phục đúng; có thể thấy V1 nếu cache-first |
| T4 | TTL hết hoặc invalidate/revalidate | API trả V2; UI cập nhật V2 |
| T5 | A logout, user B login cùng runtime | Cache user A phải bị xóa/cô lập; không hiển thị V1/V2 của A |
| T6 | B mở cùng URL page 3 | GET/entry hợp lệ theo scope B, không lấy từ cache A |

URL restoration ở T3 có thể **đúng** ngay cả khi data tại T3 là **cũ**; đây là hai trục correctness độc lập. Nếu sản phẩm yêu cầu giá/tồn kho cực mới, TTL phải ngắn hoặc revalidate theo mutation/event, còn quyết định nghiệp vụ cuối luôn thuộc backend.

### 12.1. Cache key thiếu scope là lỗi nguy hiểm

```ts
// PHẢN VÍ DỤ nếu dữ liệu khác nhau theo user/tenant.
const key = criteriaKey(criteria);

// TỐT HƠN: scope tin cậy đã xác thực + filter.
const keyWithScope = JSON.stringify([
  session.userId,
  session.tenantId,
  session.generation,
  criteriaKey(criteria)
]);
```

`session` là auth state **được xác thực**, không phải giá trị tin từ browser query. Với sản phẩm công khai hoàn toàn giống nhau cho mọi user, có thể dùng key không có userId nếu backend và cache policy thật sự cho phép. Nhưng vẫn cần đánh giá locale, currency, permission, price tier, và response chứa dữ liệu private hay không.

### 12.2. Invalidate theo mutation, không chỉ theo thời gian

```text
POST /api/cart/items thành công
      ↓
Order/cart reducer cập nhật source state
      ↓
Invalidate cart summary cache key
      ↓
Trang giỏ hàng khi Back:
  - restore route/selection từ URL
  - re-fetch/recompute cart data theo phiên hiện tại
```

Đừng giữ response GET giỏ hàng cũ chỉ vì vẫn trong TTL sau khi mutation đã làm thay đổi số lượng. Với optimistic update, phải có rollback/reconcile khi server từ chối, không xem cached snapshot như state giao dịch cuối.

## 13. Auth boundary: restore đúng màn hình nhưng không phục hồi dữ liệu sai người

Trường hợp rủi ro:

```text
User A: /orders?status=paid&page=2
       → /orders/O-123
       → logout
User B: login cùng SPA runtime
       → Back về /orders?status=paid&page=2
```

**Về URL**, Back có thể hợp lệ: status và page vẫn mô tả một cách lọc danh sách. **Về quyền**, dữ liệu A phải biến mất ngay khi session chuyển. Một root cache, NgRx Store hay detached route handle giữ orders A có thể làm B thấy dữ liệu nhạy cảm nếu không có boundary.

### 13.1. Bốn hành động khi đổi session/tenant

1. **Reset/private state:** xóa orders/notifications/draft có dữ liệu private ở root/feature stores.
2. **Invalidate cache:** xóa entry scope A và tăng generation/token để in-flight response cũ không ghi lại.
3. **Ngừng nguồn đang chạy:** đóng WebSocket, unsubscribe HTTP/watch theo scope; không lọc mất sự kiện logout trước `switchMap`.
4. **Guard mọi result:** reducer/Signal chỉ nhận response khi `requestId` và auth generation phù hợp với scope hiện hành.

### 13.2. `switchMap` với trạng thái signed-out

```ts
import { of, switchMap, catchError, map } from 'rxjs';

type OrdersState =
  | { kind: 'signedOut' }
  | { kind: 'loading'; generation: number }
  | { kind: 'success'; generation: number; ids: readonly string[] }
  | { kind: 'error'; generation: number };

const ordersState$ = session$.pipe(
  switchMap(session => {
    if (session === null) {
      return of<OrdersState>({ kind: 'signedOut' });
    }

    return ordersApi.loadIds(session).pipe(
      map(ids => ({
        kind: 'success' as const,
        generation: session.generation,
        ids
      })),
      catchError(() =>
        of<OrdersState>({
          kind: 'error',
          generation: session.generation
        })
      ),
      startWith({
        kind: 'loading',
        generation: session.generation
      } as const)
    );
  })
);
```

Đây là đoạn minh họa trong service có `session$`, `ordersApi`, các type và import `startWith` tương ứng. **Không dùng `filter(session => session !== null)` trước `switchMap`** nếu mục tiêu là hủy inner cũ khi logout, vì sự kiện `null` bị chặn, khiến inner của A không nhận tín hiệu thay nguồn.

Đặc biệt với NgRx, response cũ từ một Effect hoặc browser cache có thể đã tới Store trước khi component hủy. Reducer phải kiểm tra generation/request ID, không chỉ tin subscription cleanup.

### 13.3. SSR và browser APIs

Trên server không có `window.history` hoặc `sessionStorage` giống browser. Với URL/query, dùng `ActivatedRoute`/Router theo DI; với history.state/browser storage, kiểm tra `isPlatformBrowser` hoặc bọc trong adapter. Không tạo module-level singleton chứa response của người dùng A và tái sử dụng nó cho request SSR của user B. Cần cách ly request data/cache theo hợp đồng server.

## 14. Bản nháp form và focus: cần một chiến lược khác GET cache

Giả sử user sửa trường ghi chú của một đơn nhưng chưa bấm Lưu, rồi mở detail sản phẩm và quay lại. URL không nên chứa toàn bộ nội dung ghi chú riêng tư; response GET cache cũng không có dữ liệu mới user đang nhập.

Các phương án:

| Phương án | Khi phù hợp | Vấn đề phải giải quyết |
| --- | --- | --- |
| Giữ component qua RouteReuseStrategy | Form phức tạp, quay lại rất thường xuyên | Memory, subscription, stale auth, destroy handle |
| Feature-scoped draft store | Nhiều view cùng cần bản nháp trong một workflow | Reset khi kết thúc/logout, chọn đúng provider scope |
| Memory draft registry keyed theo workflow ID | Cần tồn tại qua component destroy trong cùng SPA runtime | TTL, invalidation và phân biệt phiên |
| `sessionStorage` browser | Muốn thử phục hồi qua reload trong cùng tab | SSR guard, schema/version, PII/security, quota |
| Persist server-side draft | Quan trọng và cần trên nhiều thiết bị | Auth, conflict resolution, optimistic concurrency |

**Đừng đánh tráo form draft với cache GET.** Một bản nháp chưa submit là **ý định chưa cam kết**, có owner và policy lưu/hủy khác với một response backend đã được xác nhận.

### 14.1. Focus restoration theo item ID

Nếu danh sách bị dựng lại, tọa độ cuộn không bảo đảm focus đúng product. Có thể giữ `returnFocusId='product-P-045'` trong history metadata của luồng, hoặc derive từ navigation context đang tồn tại; khi danh sách render xong và element có mặt, focus vào item nếu vẫn còn trong kết quả và user không tự focus sang chỗ khác.

Đừng gọi `document.querySelector(...).focus()` trước khi Angular render hoặc trong SSR. Với DOM-dependent logic, dùng render hook sau render theo version, kiểm tra element tồn tại, và **không tự cướp focus** trên mọi navigation.

## 15. NgRx: tách router criteria khỏi entity cache và transient UI

Với ứng dụng NgRx, có thể dùng `@ngrx/router-store` để đưa trạng thái Router vào Store, hoặc đọc `ActivatedRoute` trực tiếp ở component. Chọn **một owner rõ ràng** cho URL criteria:

```mermaid
flowchart LR
  URL["Angular Router URL"] --> ROUTER["ActivatedRoute / Router Store"]
  ROUTER --> CRITERIA["parse criteria"]
  CRITERIA --> EFFECT["Query Effect (GET)"]
  EFFECT --> ENTITY["Entity/response cache keyed"]
  ENTITY --> VM["Selector / computed view model"]
  CRITERIA --> VM
  VM --> UI["Component template"]
  USER["User action"] --> NAV["router.navigate"]
  NAV --> URL
```

### 15.1. Router Store không thay thế HTTP cache

Router Store theo dõi Router state/route params; nó không tự cache response `/api/products`. NgRx Entity/Store có thể cache entities, nhưng vẫn cần key của query (filter/sort/page), freshness, invalidation và auth scope. Một collection entity global không tự biết “trang 3 có ID nào theo sort nào”.

### 15.2. Một route-driven Effect phải kiểm tra scope và race

Giả sử Effect lắng nghe action route/query được chuẩn hóa rồi tải dữ liệu:

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogActions.criteriaChanged),
      switchMap(({ criteria, scopeKey, requestId }) =>
        this.api.list(criteria).pipe(
          map(items =>
            CatalogActions.loadSucceeded({
              criteria,
              scopeKey,
              requestId,
              items
            })
          ),
          catchError(() =>
            of(CatalogActions.loadFailed({
              criteria,
              scopeKey,
              requestId
            }))
          )
        )
      )
    )
  );
}
```

`CatalogActions` là API ứng dụng giả định đã được định nghĩa. Một `criteriaChanged` có thể do RouterStore selector/bridge phát; không đồng thời để component gọi API GET **và** Effect này gọi GET lần hai mà không có policy sharing.

Reducer chỉ chấp nhận `loadSucceeded` khi `requestId`, criteria key và `scopeKey` còn là active request/scope hiện hành. `switchMap` xử lý latest-only **ở subscription của Effect**, nhưng không tự bảo vệ một response đã được lưu trong cache ở layer khác hoặc một request thuộc một effect khác.

### 15.3. Back có phải action “khôi phục data cũ” không?

Không nhất thiết. Back thay URL; router criteria mới kích hoạt pipeline chọn dữ liệu. Có thể:

- Tái dùng cache còn fresh cho key đó.
- Hiển thị cache stale rồi refresh.
- Fetch fresh ngay nếu dữ liệu cần cập nhật.
- Bỏ cache nếu auth scope khác hoặc mutation đã invalidated.

Không nên tạo action `restorePreviousHttpBody` chỉ vì `navigationTrigger==='popstate'` mà không kiểm tra scope, version và freshness. `restoredState.navigationId` là metadata history, **không phải request ID dữ liệu**.

## 16. Kiểm thử: đúng URL, đúng data và đúng lifecycle

Bài toán restoration không thể được chứng minh bằng **một test screenshot sau Back**. Hãy chia thành các tầng:

1. **Pure unit tests:** parse/default/sanitize criteria, tạo key, equality.
2. **Router integration tests:** deep link, query param change, list → detail, browser Back/Forward, canceled navigation.
3. **RxJS/HTTP tests:** request A/B race, unsubscribe cũ, state loading/success/error.
4. **Cache tests:** hit/miss, TTL, invalidation, scope, lỗi và response in-flight đến sau logout.
5. **Reuse/scroll tests:** view có destroy hay detach, restorer chờ render, focus/scroll phù hợp.

### 16.1. Test parser và equality

```ts
import { convertToParamMap } from '@angular/router';

describe('parseCatalogCriteria', () => {
  it('đọc criteria từ deep link', () => {
    const params = convertToParamMap({
      category: 'books',
      sort: 'price_asc',
      page: '3'
    });

    expect(parseCatalogCriteria(params)).toEqual({
      category: 'books',
      sort: 'price_asc',
      page: 3
    });
  });

  it('fallback khi page/sort/category sai', () => {
    const params = convertToParamMap({
      category: 'private-value',
      sort: 'broken',
      page: '-5'
    });

    expect(parseCatalogCriteria(params)).toEqual({
      category: 'all',
      sort: 'newest',
      page: 1
    });
  });

  it('hai URL khác nhau nhưng cùng criteria thì equal', () => {
    const a = parseCatalogCriteria(
      convertToParamMap({ page: '1' })
    );

    const b = parseCatalogCriteria(
      convertToParamMap({})
    );

    expect(equalCatalogCriteria(a, b)).toBeTrue();
    expect(criteriaKey(a)).toBe(criteriaKey(b));
  });

  it('không chấp nhận page quá giới hạn', () => {
    expect(parseCatalogCriteria(
      convertToParamMap({ page: '101' })
    ).page).toBe(1);
  });
});
```

### 16.2. RouterTestingHarness: deep link và đổi query

Sử dụng Router thật và một fake API đồng bộ; **không mock toàn bộ Router** khi mục tiêu là kiểm thử URL/activation.

```ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of } from 'rxjs';

@Component({
  standalone: true,
  template: '<p>Chi tiết.</p>'
})
class FakeDetailComponent {}

class FakeCatalogApi {
  readonly calls: CatalogCriteria[] = [];

  list(criteria: CatalogCriteria) {
    this.calls.push({ ...criteria });

    return of<readonly Product[]>([
      {
        id: 'P-045',
        title: 'Sản phẩm mẫu',
        priceVnd: 120_000
      }
    ]);
  }
}

it('deep link và thay query cùng route đều cho criteria đúng', async () => {
  const fake = new FakeCatalogApi();

  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        { path: 'products', component: CatalogPageComponent },
        { path: 'products/:id', component: FakeDetailComponent }
      ]),
      { provide: CatalogApi, useValue: fake }
    ]
  });

  const harness = await RouterTestingHarness.create();

  const page = await harness.navigateByUrl(
    '/products?category=books&sort=price_asc&page=3',
    CatalogPageComponent
  );

  expect(page.criteria()).toEqual({
    category: 'books',
    sort: 'price_asc',
    page: 3
  });
  expect(page.state().kind).toBe('success');

  await harness.navigateByUrl(
    '/products?category=books&sort=price_asc&page=4',
    CatalogPageComponent
  );

  expect(TestBed.inject(Router).url).toContain('page=4');
  expect(page.criteria().page).toBe(4);
  expect(fake.calls.at(-1)?.page).toBe(4);
  expect(harness.routeNativeElement?.textContent)
    .toContain('Trang: 4');
});
```

Test này dành cho **same-route query change** và parser. Nó **không** mô phỏng browser Back: `harness.navigateByUrl(...)` kích hoạt **imperative navigation**. Muốn test `popstate`, cần gọi Location history traversal bằng provider test phù hợp như mục tiếp.

### 16.3. Browser Back thực sự: dùng Location mock, không chỉ điều hướng imperative

```ts
import { Location } from '@angular/common';
import { provideLocationMocks } from '@angular/common/testing';
import {
  NavigationEnd,
  NavigationStart,
  provideRouter,
  Router
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { TestBed } from '@angular/core/testing';
import { filter, firstValueFrom } from 'rxjs';

it('back tạo navigation mới và khôi phục URL list', async () => {
  const starts: NavigationStart[] = [];

  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        { path: 'products', component: CatalogPageComponent },
        { path: 'products/:id', component: FakeDetailComponent }
      ]),
      provideLocationMocks(),
      { provide: CatalogApi, useValue: new FakeCatalogApi() }
    ]
  });

  const router = TestBed.inject(Router);
  const location = TestBed.inject(Location);
  const sub = router.events.subscribe(event => {
    if (event instanceof NavigationStart) starts.push(event);
  });

  const harness = await RouterTestingHarness.create();

  await harness.navigateByUrl(
    '/products?category=books&sort=price_asc&page=3',
    CatalogPageComponent
  );
  await harness.navigateByUrl('/products/P-045', FakeDetailComponent);

  const completed = firstValueFrom(
    router.events.pipe(filter(event => event instanceof NavigationEnd))
  );

  location.back();
  await completed;
  await harness.fixture.whenStable();

  expect(router.url).toContain('page=3');
  expect(harness.routeNativeElement?.textContent).toContain('Trang: 3');

  const backStart = starts.find(
    event => event.navigationTrigger === 'popstate'
  );

  expect(backStart).toBeDefined();
  expect(backStart?.restoredState).toBeDefined();

  sub.unsubscribe();
});
```

**Lưu ý khi đưa vào test runner:** history test phụ thuộc `LocationStrategy` và thứ tự khởi tạo Router. `provideLocationMocks()` tạo mocks để phát giả location events; dùng cùng RouterTestingHarness, setup mới cho mỗi test và chờ navigation thành công theo scheduler thực tế. Nếu bản Angular/test runner có khác biệt, giữ assertion ngữ nghĩa và điều chỉnh cách đồng bộ. Không dùng `harness.navigateByUrl('/products?...')` rồi tự tuyên bố đã test nút Back.

### 16.4. Test `history.state` không phải cache

```ts
import { Location } from '@angular/common';
import { Router } from '@angular/router';

it('navigation state chứa hint và navigationId của entry', async () => {
  const router = TestBed.inject(Router);
  const location = TestBed.inject(Location);

  await router.navigateByUrl('/products/P-045', {
    state: {
      from: 'catalog',
      returnFocusId: 'product-P-045'
    }
  });

  const state = location.getState() as Record<string, unknown>;

  expect(state['from']).toBe('catalog');
  expect(state['returnFocusId']).toBe('product-P-045');
  expect(typeof state['navigationId']).toBe('number');
});
```

Đoạn này giả định đã cấu hình `provideRouter` và một route detail hợp lệ trong TestBed. `navigationId` do Router thêm, nên **không** dùng object equality của toàn bộ `history.state` để so sánh với object state mình truyền. Tên và giá trị metadata ứng dụng phải được validate khi đọc.

### 16.5. Test race: A đến muộn không được thắng B

Dùng fake cold Observable đo teardown:

```ts
import { Observable, Subject } from 'rxjs';

class ControlledCatalogApi {
  readonly started: string[] = [];
  readonly teardowns: string[] = [];

  private readonly sources =
    new Map<string, Subject<readonly Product[]>>();

  list(criteria: CatalogCriteria): Observable<readonly Product[]> {
    const key = criteriaKey(criteria);

    return new Observable<readonly Product[]>(subscriber => {
      this.started.push(key);

      const source = this.subject(key);
      const sub = source.subscribe(subscriber);

      return () => {
        this.teardowns.push(key);
        sub.unsubscribe();
      };
    });
  }

  emit(criteria: CatalogCriteria, items: readonly Product[]): void {
    this.subject(criteriaKey(criteria)).next(items);
  }

  private subject(key: string) {
    let source = this.sources.get(key);

    if (!source) {
      source = new Subject<readonly Product[]>();
      this.sources.set(key, source);
    }

    return source;
  }
}
```

Trong RouterTestingHarness, mở URL A, phát query URL B khi A chưa hoàn tất, chờ Angular ổn định, assert `teardowns` có key A; sau đó fake cố emit A và emit B. `CatalogPageComponent.state()` và DOM chỉ được chứa data B. Khi chuyển khỏi list và component thực sự destroy, inner B được teardown. Nếu chỉ assert DOM có B trong thứ tự response A rồi B thuận lợi, `mergeMap` sai vẫn có thể qua.

### 16.6. Test cache: freshness độc lập với URL restoration

Một test cần các mốc giả định:

```text
T=0       load page 3 → GET V1, cache miss
T=20s     quay lại page 3 → cache hit V1 (TTL=60s)
T=65s     quay lại page 3 → cache expired → GET V2
T=70s     invalidate cache sau mutation → lần tới GET fresh
T=75s     logout A, login B → không được reuse entry A
```

Dùng fake clock do DI cung cấp để tránh `setTimeout` thật. Test state URL/criteria **riêng** với test cache hit/TTL; không gộp chúng thành “Back luôn phải không gọi lại API”. Policy **cache-first** có thể cho hit, còn **revalidate-always** sẽ gọi API dù URL giống.

## 17. Các phản ví dụ dễ gặp

### 17.1. “Có cache rồi, Back chắc đúng trang”

Cache có page 1 và page 3, nhưng component khởi tạo page 1 vì không đọc query URL. **Sửa:** URL là nguồn canonical cho page/filter; cache keyed đúng criteria.

### 17.2. “Đã quay lại URL cũ, body HTTP phải giống hệt”

Server có thể cập nhật giá/tồn kho giữa hai lần. **Sửa:** quy định TTL/revalidation và thể hiện cached/stale/fresh rõ ràng.

### 17.3. “`NavigationStart.id` giảm khi Back”

Router tạo **navigation ID mới** cho history traversal. `restoredState.navigationId` có thể chỉ entry trước đây. **Sửa:** phân biệt new navigation và previous history entry metadata.

### 17.4. “`popstate` nghĩa là user đã nhấn nút Back”

Có thể là Forward hoặc code đi qua history. **Sửa:** chỉ coi đó là history traversal; nếu cần hướng thì có state/index riêng.

### 17.5. “`history.state` là nơi giữ toàn bộ data list”

Nó không phải data cache có TTL, không có policy auth scope/invalidation, và direct-link trong tab mới không mang cùng entry state. **Sửa:** để dữ liệu backend ở response cache/store.

### 17.6. “Dùng `RouteReuseStrategy` là không cần revalidate”

Detached component giữ state cũ, có thể còn cả subscription. **Sửa:** policy freshness và hủy detached handles, đặc biệt ở logout.

### 17.7. “Rời route sẽ destroy mọi route provider”

Route `EnvironmentInjector` có thể sống lâu hơn component route. **Sửa:** phân biệt lifecycle; phiên bản hỗ trợ thì xem `withAutoCleanupInjectors()`, hoặc reset rõ.

### 17.8. “Đọc `route.snapshot` một lần là đủ”

Component có thể reuse khi query/param đổi. **Sửa:** subscribe `queryParamMap/paramMap`, `toSignal`/`AsyncPipe` để phản ứng với URL thay đổi.

### 17.9. “Cache key chỉ cần productId”

Nếu response khác theo locale, currency, tenant, permission hoặc revision, key thiếu chiều dẫn đến dữ liệu sai. **Sửa:** key có scope cần thiết và invalidate theo mutation.

### 17.10. “`shareReplay(1)` là một cache hoàn chỉnh”

Không có TTL, chính sách invalidation và auth; nếu tạo instance mới mỗi call thì cũng không deduplicate. **Sửa:** thiết kế cache entry/key/owner rõ ràng.

### 17.11. “Đổi user vẫn có thể giữ cached response vì URL giống”

URL giống không đồng nghĩa có cùng quyền xem dữ liệu. **Sửa:** reset store, invalidate cache, hủy request và guard auth generation.

### 17.12. “`replaceUrl:true` tiết kiệm request”

`replaceUrl` thay history entry, **không** tự debounce hoặc cache HTTP. **Sửa:** chọn `replaceUrl` theo UX Back; tối ưu request qua query pipeline riêng.

### 17.13. “Scroll restoration luôn chạy sau khi HTTP render xong”

List async/infinite scroll có thể chưa đủ chiều cao. **Sửa:** phối hợp restoration với readiness và render; có thể dùng anchor ID khi cần.

### 17.14. “Chỉ test `navigateByUrl` là đã test Back”

`navigateByUrl` là imperative navigation. **Sửa:** test Back với `Location.back`/location mocks và xác minh `NavigationStart.navigationTrigger`.

### 17.15. “Dùng URL chứa email/token cho tiện khôi phục”

URL có thể xuất hiện trong history, logs, analytics, referrer và link chia sẻ. **Sửa:** chỉ đưa criteria không nhạy cảm vào URL; giữ secret ngoài history/query.

## 18. Bài thực hành: phục hồi trang 3 nhưng tránh dữ liệu stale

Một catalog demo có hai route:

- `/products?category=books&sort=price_asc&page=3`: list đang lọc Sách, giá tăng dần, trang 3.
- `/products/P-045`: chi tiết P-045.

Chính sách:

- URL là nguồn canonical cho `category/sort/page`.
- App có response cache `TTL = 60 giây`, cache key gồm `userScope + category + sort + page`.
- Request GET mới được thực hiện theo `switchMap` khi criteria URL thay đổi; nếu response có cache hit còn fresh, app có thể trả cached response.
- Khi mutation sửa giá thành công, invalidation phải làm dữ liệu liên quan không còn bị coi là fresh.
- Khi logout/đổi user, xóa cache private/increment generation và không hiển thị response user trước.
- Scroll restoration đã bật, nhưng danh sách có thể tải async nên phải có readiness strategy.
- Đề bài không giả định có custom `RouteReuseStrategy`; Router dùng behavior mặc định.

### 18.1. Timeline tình huống

| Mốc | Thời điểm | Sự kiện |
| --- | --- | --- |
| T0 | 10:00:00 | User A mở list page 3. GET trả V1, cache lưu V1. Scroll tới card P-045. |
| T1 | 10:00:10 | A mở detail P-045. |
| T2 | 10:00:20 | A nhấn browser Back. |
| T3 | 10:00:30 | A mở lại detail. Một mutation server làm thay đổi giá P-045 và client nhận thông báo invalidate. |
| T4 | 10:00:35 | A nhấn Back lần nữa. |
| T5 | 10:01:05 | A mở detail rồi Back trở lại list; giả sử không có mutation khác. |
| T6 | 10:01:10 | A logout, B login cùng SPA runtime, B mở cùng URL list. |
| T7 | 10:01:15 | HTTP của A đã bắt đầu trước logout cố trả response muộn. |

### 18.2. Yêu cầu

1. Ở T2, URL, criteria, cache và scroll sẽ được quyết định bởi **các cơ chế nào**? URL/criteria đúng có buộc GET mới không?
2. Từ T0 đến T2 là 20 giây, cache TTL=60 giây. Với **cache-first**, A có thể thấy V1 không? Với **always-revalidate** thì sao?
3. T3 server sửa giá, client đã invalidate. Ở T4, còn được coi cache V1 là fresh không? Vì sao?
4. T5 xảy ra sau 65 giây kể từ T0. Nếu entry V1 chưa bị invalidate, TTL có còn fresh không? Nếu V2 được cache lúc T4 thì tính TTL thế nào?
5. Nếu dùng `NavigationStart.restoredState`, phân biệt `event.id` với `restoredState.navigationId`.
6. Viết hàm parse `category/sort/page` với fallback và test hai URL `?page=1` so với không có param.
7. Vẽ đường `URL → criteria → GET/cache → view model` và chỉ rõ nơi `switchMap` cần hủy request A cũ.
8. Đặt cache key cho dữ liệu private khác nhau theo user A/B; nêu phản ví dụ key chỉ gồm page.
9. Khi user B login ở T6, phải reset/cancel/guard những gì để response A ở T7 không lộ dữ liệu?
10. Viết ít nhất năm test: deep link, same-route query change, Back với Location, cache TTL/invalidate, stale response A/B, logout scope và scroll readiness.
11. Nếu cần giữ draft textarea chưa submit, chọn URL, history.state, RouteReuseStrategy hay draft store? Nêu điểm đánh đổi.
12. Giải thích vì sao `replaceUrl:true` không thay thế `debounceTime` hoặc response cache.

### 18.3. Tự đối chiếu

| Mốc | Khôi phục navigation/view | Quyết định data cache |
| --- | --- | --- |
| T0 | URL xác định `books/price_asc/page3`; scroll theo view ban đầu | GET V1, lưu cache A+criteria tại 10:00:00 |
| T1 | URL chuyển detail; list component có thể destroy | Cache V1 vẫn tồn tại nếu owner cache còn sống |
| T2 | Back trở về đúng URL list; parse cho criteria trang 3; khôi phục scroll theo cấu hình/readiness | Cache-first có thể dùng V1 vì mới 20s; revalidate policy có thể GET |
| T3 | Navigation sang detail rồi mutation thành công | Phải invalidate entry bị ảnh hưởng, V1 không còn đủ tin cậy |
| T4 | Back về list cùng URL/criteria | Không coi V1 đã invalidated là fresh; GET V2 hoặc revalidation |
| T5 | Back về list sau 65s từ T0 | V1 ban đầu đã quá 60s; **nếu** V2 được cache tại T4 thì TTL tính từ lần lưu V2, có thể còn fresh |
| T6 | B mở cùng URL | Không reuse entry private của A; key theo session/scope B, tải theo quyền B |
| T7 | Response A về muộn | Không ghi cache/Store/UI của B; scope generation/request guard loại bỏ |

**Điểm cần nhớ về T5:** không so TTL của **V2** với T0 nếu V2 được cache lại ở T4. TTL tính từ **thời điểm lưu entry cụ thể**. Cũng không dùng URL history entry timestamp như TTL của HTTP response.

**Kiến trúc chính:** URL là nguồn canonical cho criteria, component/Store dẫn xuất representation, cache GET có key/scope/TTL/invalidation, scroll restore là vấn đề DOM riêng. Với Back, `NavigationStart` có thể mang `restoredState` của history entry nhưng bản thân event có **ID navigation mới**.

**Test tối thiểu:** parser pure tests; `RouterTestingHarness` deep link và đổi query cùng route; `Location.back` + location mock để tạo `popstate`; fake HTTP để phản hồi A muộn; cache fake clock cho TTL; mutation invalidate; logout user A → B và response cũ không được hiển thị; asynchronous list/scroll readiness.

## 19. Checklist code review và nguồn tham khảo

Khi thiết kế một trang cần khôi phục khi Back, hãy hỏi:

- Trạng thái nào là **ý định xem được bookmark** và đã được đặt trong URL chưa?
- Có phân biệt URL/`history.state`, component reuse, scroll state và **cache GET** không?
- Query params có parse/validate/default rõ, tránh `page=NaN`/giá trị không hợp lệ?
- Component có dùng `ActivatedRoute.queryParamMap` khi cùng route có thể đổi query không, hay chỉ đọc snapshot một lần?
- Handler có gọi Router.navigate rồi để URL cập nhật state, không có effect ghi ngược URL tạo vòng?
- `replaceUrl` dùng theo UX history, không nhầm là debounce/caching?
- Có phân biệt `NavigationStart` với navigation hoàn tất, và có xử lý cancel/error/skipped không?
- Có hiểu `popstate` có thể là Back/Forward và `restoredState.navigationId` không phải `event.id`?
- `NavigationExtras.state` chỉ chứa metadata nhỏ, không chứa token, PII hay response server?
- Direct link/tab mới không có navigation metadata có vẫn render đúng không?
- `withInMemoryScrolling`/scroll restoration có xét đến data async/infinite scroll và SSR?
- Có đang dùng custom RouteReuseStrategy khi URL state hoặc data cache đã đủ giải quyết bài toán?
- Nếu có detached route handle, đã có giới hạn memory, policy cleanup và clear sau logout chưa?
- Route provider có lifetime dài hơn component không? Có kiểm tra version API auto cleanup?
- Cache key có đủ query, page, sort, tenant/user/permission/locale/currency khi cần?
- Cache có TTL/freshness, invalidation sau mutation và không lưu lỗi/network failure vô hạn?
- Cache hit và việc có revalidate được quyết định rõ trong UX chưa?
- HTTP GET criteria mới có `switchMap`/request scope guard, không để response cũ ghi đè?
- `toSignal`/`AsyncPipe` hoặc subscription thủ công có owner và teardown đúng lifecycle?
- Auth/logout/tenant change có clear cache, close streams và guard response theo generation không?
- NgRx Router state và entity cache có được tách riêng, không nhân đôi source of truth?
- Test có bao gồm **deep link, query đổi, browser Back, cache stale, race HTTP, logout, scroll** không?
- SSR có bảo vệ `window/history` và không chia sẻ private cache toàn tiến trình không?

### Tài liệu Angular chính thức

- [Angular — Read route state](https://angular.dev/guide/routing/read-route-state).
- [Angular — Router lifecycle and events](https://angular.dev/guide/routing/lifecycle-and-events).
- [Angular — NavigationStart, navigationTrigger và restoredState](https://angular.dev/api/router/NavigationStart).
- [Angular — NavigationExtras.state và info](https://angular.dev/api/router/NavigationExtras).
- [Angular — Navigation to routes và query params](https://angular.dev/guide/routing/navigate-to-routes).
- [Angular — InMemoryScrollingOptions](https://angular.dev/api/router/InMemoryScrollingOptions).
- [Angular — withInMemoryScrolling](https://angular.dev/api/router/withInMemoryScrolling).
- [Angular — RouteReuseStrategy và cache handles](https://angular.dev/guide/routing/customizing-route-behavior).
- [Angular — withAutoCleanupInjectors (v22.2+)](https://angular.dev/api/router/withAutoCleanupInjectors).
- [Angular — RouterTestingHarness và routing tests](https://angular.dev/guide/routing/testing).
- [Angular — provideLocationMocks](https://angular.dev/api/common/testing/provideLocationMocks).
- [Angular — HttpClient requests](https://angular.dev/guide/http/making-requests).

**Ghi nhớ:** quay lại một URL cũ là **khôi phục ý định xem**, không có nghĩa phải dùng lại một response HTTP cũ. Hãy giữ `filter/sort/page` trong URL, đọc chúng bằng route stream, dùng `switchMap` cho GET theo tiêu chí hiện hành, và chọn cache theo key/scope/TTL/invalidation. `history.state` mang metadata của một entry; `RouteReuseStrategy` có thể giữ nguyên component; `withInMemoryScrolling` xử lý vị trí cuộn nhưng vẫn cần cân nhắc dữ liệu async. Kiểm thử từng ranh giới — Back/Forward, response đến muộn, cache stale, đổi user và teardown — để trải nghiệm quay lại vừa đúng vị trí vừa đúng dữ liệu và quyền truy cập.
