# Quản lý tham số, tải lại và hủy yêu cầu cũ

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu lỗi thời và kiểm thử các chuyển đổi trạng thái. Với **NgRx ComponentStore**, một màn hình thường sở hữu một state cục bộ: tham số lọc, từ khóa, trang, sort, dữ liệu đang hiển thị, trạng thái tải và lỗi. Các tham số này có thể thay đổi khi người dùng nhập từ khóa, chuyển route, bấm phân trang hoặc yêu cầu **Tải lại**.

Vấn đề khó không phải chỉ là gọi `http.get()`. Giả sử người dùng tìm “ghế”, rồi đổi sang “bàn” trước khi GET đầu kết thúc. Nếu hai response trở về đảo thứ tự, dữ liệu của “ghế” có thể ghi đè dữ liệu của “bàn”. Nếu người dùng bấm **Tải lại** với *cùng tham số*, việc chặn query trùng để giảm request có thể vô tình chặn luôn hành động refresh. Nếu màn hình đóng mà request cũ vẫn active, response của nó có thể tiếp tục đụng tới state không còn owner.

Bài thuộc chương **NgRx ComponentStore**, tập trung vào một thiết kế xuyên suốt: **tham số là state có hợp đồng, thay tham số và tải lại là hai ý định khác nhau, mọi yêu cầu GET của cùng owner đi qua một luồng latest-only duy nhất và reset/destroy phải có chính sách hủy rõ ràng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tham số truy vấn**, **lần tải**, **dữ liệu đã nhận**, **lần refresh bắt buộc** và **sự kiện hủy**.
2. Thiết kế state typed của `ComponentStore` gồm `params`, `items`, `lastLoadedParams`, `status`, `error` và `activeRequestId`.
3. Chuẩn hóa và so sánh tham số có ý nghĩa (semantic equality), tránh request trùng do object reference thay đổi nhưng không chặn refresh thủ công.
4. Dùng `this.effect` với `switchMap` để triển khai **GET latest-only**; phân biệt unsubscribe ở client với server đã hay chưa xử lý request.
5. Đặt `catchError` **trong inner request**, cho phép tìm kiếm tiếp theo hoạt động sau lỗi.
6. Hủy yêu cầu cũ khi đổi tham số, bấm refresh, reset và khi injector sở hữu store bị destroy.
7. Dùng `requestId` hoặc generation guard khi có nhiều nguồn kết quả hoặc pipeline có thể nhận dữ liệu lỗi thời.
8. Kết nối `ActivatedRoute`/query params và component theo scope phù hợp, tránh subscription trùng và feedback loop với router.
9. Kiểm thử cụ thể bằng Jasmine, `TestBed`, `HttpTestingController`, `TestScheduler` và các chuỗi action đến sai thứ tự.
10. Chọn policy cho cache/stale-while-revalidate, phân trang, lỗi, retry và command ghi dữ liệu mà không lạm dụng `switchMap`.

## 2. NgRx ComponentStore trong bức tranh reactive Angular

**ComponentStore** là công cụ quản lý state cục bộ có cấu trúc của NgRx. Nó khác NgRx Store toàn ứng dụng và khác SignalStore:

| Công cụ | Thao tác ghi/thay đổi | Cách đọc phổ biến | Vòng đời thường gặp |
| --- | --- | --- | --- |
| NgRx Store | Action → reducer → state | `store.select`, `selectSignal` | Root/feature-scoped. |
| **NgRx ComponentStore** | `setState`/`patchState`/`updater`, `effect` | `select` (Observable), có thể `selectSignal` ở phiên bản hỗ trợ | Component/feature injector. |
| NgRx SignalStore | `patchState` qua `withMethods`, `rxMethod` | Signals/`withComputed` | Root hoặc component/feature. |
| Component local Signals | `signal.set/update`, `computed` | `signal()`, template | Component/dịch vụ sở hữu. |

Bài này dùng **`@ngrx/component-store`**, với `ComponentStore<State>`, `this.select`, `this.updater` và `this.effect`. Không dùng cú pháp `signalStore/withMethods/rxMethod` của SignalStore để thay thế ngầm cho ComponentStore.

### 2.1. Ba nhóm luồng trên một màn hình

```text
Route + form + pagination
         │
         ▼
    CatalogParams
         │ setParams
         ▼
    ComponentStore state  ◄───── GET success/failure
         │                          ▲
         │                          │
         └── LoadCommand ── switchMap ── CatalogApi
                      ▲
                      │
               refresh / clear
                      │
                 component UI
```

Trong đó:

- **Params** mô tả người dùng *muốn xem dữ liệu nào*.
- **Load command** biểu thị *một lần yêu cầu lấy dữ liệu*, kể cả khi params không đổi.
- **API response** mang dữ liệu để update state khi vẫn đúng owner/request hiện hành.
- **Observable selectors** đưa state ra template; nếu cần Signals, có thể dùng adapter/`selectSignal` đúng phiên bản.

### 2.2. Không phải action nào cũng cần HTTP

Đổi filter UI cục bộ có thể là một `updater` thuần. Đổi từ khóa query server thì thường cần GET. Bấm Refresh với cùng filter cần **một GET mới**, không phải một patch thay đổi params giả tạo. Đóng trang có thể chỉ cần **destroy store injector**, hoặc nếu một root service vẫn giữ state thì cần một cancel event tường minh.

Chọn **ai sở hữu request** trước khi chọn toán tử RxJS.

## 3. Kịch bản xuyên suốt: catalog có query, page và sort

Giả định màn hình danh mục theo catalog:

```text
GET /api/catalogs/:catalogId/products
    ?q=<query>
    &page=<page>
    &pageSize=<pageSize>
    &sort=<sort>
```

API này là **hợp đồng ví dụ**, không phải API có sẵn trong Angular hay NgRx. Dữ liệu mẫu:

```json
[
  {
    "id": "p-7",
    "catalogId": "c-furniture",
    "name": "Ghế gỗ",
    "priceVnd": 850000,
    "version": 4
  },
  {
    "id": "p-8",
    "catalogId": "c-furniture",
    "name": "Ghế nhựa",
    "priceVnd": 350000,
    "version": 2
  }
]
```

Người dùng có thể:

1. Mở catalog `c-furniture`, query rỗng, trang 1, sort theo tên.
2. Gõ “ghế” rồi sửa thành “bàn”.
3. Chuyển từ trang 1 sang trang 2.
4. Bấm Tải lại **trang 2 cùng params**.
5. Bấm Clear để loại dữ liệu và hủy GET đang chờ.
6. Rời route, khiến ComponentStore theo trang được hủy.

### 3.1. Những bất biến cần giữ

| Mã | Invariant/contract | Trường hợp dễ sai |
| --- | --- | --- |
| **I1** | `params` được chuẩn hóa, page ≥ 1, pageSize thuộc tập cho phép, sort hợp lệ. | Route đưa `page=-3`, query chứa khoảng trắng. |
| **I2** | Nếu status là `loading`, có `activeRequestId` khác `null`. | Gọi GET nhưng quên cập nhật trạng thái. |
| **I3** | Một success/failure chỉ được áp dụng nếu request ID và params khớp lượt active. | HTTP cũ từ query A về sau query B. |
| **I4** | `refresh()` với params đã có phải tạo yêu cầu mới dù params không đổi. | Dùng `distinctUntilChanged` để chặn mọi event lặp. |
| **I5** | `setParams` với giá trị tương đương không tự tải lại. | Angular Router emit object mới nhưng cùng nội dung. |
| **I6** | `clear()` làm state rỗng và loại kết quả GET cũ. | Chỉ patch state idle mà không hủy request. |
| **I7** | Store bị destroy không còn subscription HTTP do nó sở hữu. | Component bị hủy nhưng effect sống theo root. |
| **I8** | Dữ liệu response chỉ đến từ đúng catalog scope và DTO hợp lệ. | User chuyển catalog, response A ghi vào catalog B. |

**I3** có hai lớp: `switchMap` unsubscribe request trước trong pipeline, và **request key guard** kiểm tra state trước khi nhận response. Với một pipeline được kiểm soát hoàn toàn, `switchMap` thường đủ chặn inner cũ; key guard hữu ích khi refactor, thêm cache/push hoặc đưa kết quả qua nguồn khác.

### 3.2. Luồng các trạng thái

```text
       setParams(params A)
idle ───────────────────────► loading(A, r1)
                                 │
                              success
                                 ▼
                           success(A, items)
                                 │
                          refresh() cùng A
                                 ▼
                           loading(A, r2)
                                 │
                                 ├─ success → success(A, newItems)
                                 └─ error   → error(A, cachedItems)

loading(A, r1) ─ setParams(B) ─► loading(B, r2)
                    │
                    └─ GET A bị unsubscribe; không chấp nhận r1 muộn.

loading(*) / success(*) / error(*) ─ clear ─► idle
```

Ở đây `items` có thể **được giữ khi chuyển sang loading/error** để phục vụ stale-while-revalidate. Nhưng khi `params` đã đổi sang query B, `items` trước đó vẫn có thể thuộc query A. Template phải **biểu thị đây là dữ liệu cũ**, không được trình bày như kết quả mới của B (mục 11).

## 4. Typed model: tách params hiện hành khỏi params đã tải

```ts
// catalog.models.ts
export type CatalogSort = 'name' | 'priceAsc';

export interface CatalogParams {
  readonly catalogId: string;
  readonly query: string;
  readonly page: number;
  readonly pageSize: number;
  readonly sort: CatalogSort;
}

export interface ProductDto {
  readonly id: string;
  readonly catalogId: string;
  readonly name: string;
  readonly priceVnd: number;
  readonly version: number;
}

export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';

export interface CatalogState {
  readonly params: CatalogParams | null;
  readonly lastLoadedParams: CatalogParams | null;
  readonly items: readonly ProductDto[];
  readonly status: LoadStatus;
  readonly error: string | null;
  readonly activeRequestId: number | null;
}

export const initialCatalogState: CatalogState = {
  params: null,
  lastLoadedParams: null,
  items: [],
  status: 'idle',
  error: null,
  activeRequestId: null
};
```

**Vì sao lưu cả `params` và `lastLoadedParams`?**

- `params`: truy vấn **mong muốn hiện tại**, do router/form/pagination chọn.
- `lastLoadedParams`: mô tả chính xác **`items` đang giữ là kết quả cho truy vấn nào**.
- Khi query B bắt đầu nhưng GET B chưa trả **trong cùng catalog**, `items` có thể vẫn là cache từ A. Selector hoặc template biết điều đó để hiển thị “Đang tải dữ liệu cho B; dưới đây là kết quả cũ của A”. Khi đổi `catalogId`, ví dụ sẽ **xóa cache ngay** để không hiển thị dữ liệu của scope cũ.

Nếu policy của dự án là **xóa kết quả cũ ngay khi params thay đổi**, có thể bỏ `lastLoadedParams` và set `items=[]` trong `startLoad`; đổi lại màn hình nhấp nháy hơn và không có stale-while-revalidate.

## 5. Chuẩn hóa params và so sánh theo ý nghĩa

Params từ Router/URL không đáng tin hoàn toàn: query có thể có khoảng trắng, `page` là text, hoặc người dùng sửa URL bằng tay. Phải xác định **giá trị hợp lệ**, **default** và **semantic equality** ở một ranh giới rõ.

### 5.1. Hàm chuẩn hóa thuần

```ts
// catalog.params.ts
import {
  CatalogParams, CatalogSort
} from './catalog.models';

export function normalizeCatalogParams(
  input: CatalogParams
): CatalogParams | null {
  const catalogId = input.catalogId.trim();
  const query = input.query.trim();

  if (!/^[A-Za-z0-9_-]{1,64}$/.test(catalogId)) {
    return null;
  }
  if (query.length > 200) return null;
  if (!Number.isSafeInteger(input.page) || input.page < 1) {
    return null;
  }
  if (![10, 20, 50].includes(input.pageSize)) {
    return null;
  }
  if (input.sort !== 'name' && input.sort !== 'priceAsc') {
    return null;
  }

  return {
    catalogId,
    query,
    page: input.page,
    pageSize: input.pageSize,
    sort: input.sort as CatalogSort
  };
}

export function sameCatalogParams(
  a: CatalogParams | null,
  b: CatalogParams | null
): boolean {
  if (a === null || b === null) return a === b;
  return a.catalogId === b.catalogId &&
    a.query === b.query &&
    a.page === b.page &&
    a.pageSize === b.pageSize &&
    a.sort === b.sort;
}
```

`normalizeCatalogParams` chỉ nhận `CatalogParams` đã được parse thành số hợp lệ ở biên router; nếu input là raw JSON bất kỳ, cần schema validation trước khi gọi hàm. Return `null` biểu diễn **không được phép gửi request**, không tự diễn giải thành page 1 hoặc catalog ngầm nếu nghiệp vụ không cho phép.

### 5.2. Reference equality dễ làm tải thừa

```ts
const a = {
  catalogId: 'c-furniture',
  query: 'ghế',
  page: 1,
  pageSize: 20,
  sort: 'name' as const
};
const b = { ...a };

console.log(a === b); // false: object mới.
console.log(sameCatalogParams(a, b)); // true: cùng ý nghĩa.
```

Nếu mỗi lần Router emit bạn chỉ so `a === b`, app có thể gửi GET trùng dù query không đổi. Nếu dùng `distinctUntilChanged` với comparator mặc định trên object, kết quả vẫn dựa vào **tham chiếu**.

### 5.3. Không chặn refresh thủ công bằng equality

`setParams(a)` rồi `setParams(b)` (cùng giá trị) nên **chỉ gửi một GET**, còn `refresh()` phải gửi GET mới dù params giống hệt. Đừng đưa refresh vào một stream param có `distinctUntilChanged(sameCatalogParams)` rồi kỳ vọng nó phát lại; comparator sẽ cố tình chặn nó.

Đây là khác biệt quan trọng giữa **“tham số đã thay đổi”** và **“người dùng yêu cầu tải lại”**.

## 6. API service: ranh giới HTTP và DTO runtime

ComponentStore nên sở hữu **chính sách load**, còn service sở hữu cách gọi endpoint và kiểm tra dữ liệu từ HTTP. Việc tách này giúp mock API dễ dàng trong unit tests và dùng `HttpTestingController` trong integration tests.

### 6.1. Parser cho dữ liệu thực tế

```ts
// catalog.parser.ts
import { ProductDto } from './catalog.models';

export function parseCatalogProducts(
  raw: unknown,
  expectedCatalogId: string
): readonly ProductDto[] {
  if (!Array.isArray(raw)) {
    throw new Error('Product response phải là một array');
  }

  const seen = new Set<string>();
  return raw.map((value: unknown): ProductDto => {
    if (
      value === null ||
      typeof value !== 'object' ||
      Array.isArray(value)
    ) {
      throw new Error('Product không phải object');
    }
    const item = value as Record<string, unknown>;
    if (
      typeof item['id'] !== 'string' ||
      item['id'].trim() === '' ||
      seen.has(item['id']) ||
      item['catalogId'] !== expectedCatalogId ||
      typeof item['name'] !== 'string' ||
      item['name'].trim() === '' ||
      typeof item['priceVnd'] !== 'number' ||
      !Number.isSafeInteger(item['priceVnd']) ||
      item['priceVnd'] < 0 ||
      typeof item['version'] !== 'number' ||
      !Number.isSafeInteger(item['version']) ||
      item['version'] < 0
    ) {
      throw new Error('Product DTO không hợp lệ hoặc sai catalog');
    }

    seen.add(item['id']);
    return {
      id: item['id'],
      catalogId: expectedCatalogId,
      name: item['name'],
      priceVnd: item['priceVnd'],
      version: item['version']
    };
  });
}
```

Parser giả định mỗi response thuộc **một catalog đã chỉ định**; không trộn entity cross-catalog và loại ID trùng. Trong hệ thống có pagination/multi-catalog cache, cần hợp đồng riêng cho scope và entity versions. TypeScript generic `http.get<ProductDto[]>()` **không** tự kiểm tra JSON runtime.

### 6.2. Catalog API

```ts
// catalog-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { map, Observable } from 'rxjs';
import {
  CatalogParams, ProductDto
} from './catalog.models';
import { parseCatalogProducts } from './catalog.parser';

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(
    params: CatalogParams
  ): Observable<readonly ProductDto[]> {
    return this.http.get<unknown>(
      '/api/catalogs/' +
        encodeURIComponent(params.catalogId) +
        '/products',
      {
        params: {
          q: params.query,
          page: String(params.page),
          pageSize: String(params.pageSize),
          sort: params.sort
        }
      }
    ).pipe(
      map(raw => parseCatalogProducts(raw, params.catalogId))
    );
  }
}
```

`CatalogApi.search` trả một **cold Observable**: GET bắt đầu khi consumer subscribe. Store `effect` sẽ subscribe tùy theo chính sách `switchMap`. Parser chạy trong HTTP inner, nên lỗi schema có thể được xử lý qua cùng nhánh error của load.

**Không dùng `shareReplay` tùy tiện trên một nguồn GET đã complete** rồi hiểu rằng gọi `refresh()` tự động lấy dữ liệu mới. Nếu API layer có cache, refresh cần chính sách **bypass/invalidate/revalidate** riêng; ComponentStore không thể buộc một cached Observable phát request mạng mới chỉ bằng cách subscribe thêm.

## 7. Một ComponentStore quản lý cả đổi tham số, refresh và cancel

Thiết kế sau có **một luồng duy nhất** điều phối request của màn hình. Thay vì component tự gọi `api.search(...).subscribe(...)` ở nhiều nơi, component chỉ gọi ba method:

- `setParams(params)`: chuẩn hóa, so sánh và **chỉ load nếu tham số thay đổi**.
- `refresh()`: **luôn load lại** với params hiện hành, kể cả khi không thay đổi.
- `clear()`: **hủy GET hiện tại** và reset state về idle.

### 7.1. Một command stream cho cả load và cancel

```ts
// catalog.commands.ts
import { CatalogParams } from './catalog.models';

export type LoadCommand =
  | {
      readonly kind: 'load';
      readonly requestId: number;
      readonly params: CatalogParams;
    }
  | { readonly kind: 'cancel' };
```

Lệnh `cancel` không cần params hay requestId; nó chỉ tồn tại để **đi vào cùng `switchMap`** với các lệnh load. Nếu clear chỉ patch state mà không đẩy một event qua pipeline, inner HTTP cũ không tự bị unsubscribe.

### 7.2. Code ComponentStore đầy đủ

```ts
// catalog.store.ts
import { Injectable, inject } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import { EMPTY, Observable, catchError, switchMap, tap } from 'rxjs';
import { CatalogApi } from './catalog-api.service';
import { LoadCommand } from './catalog.commands';
import {
  CatalogParams, CatalogState,
  ProductDto, initialCatalogState
} from './catalog.models';
import {
  normalizeCatalogParams, sameCatalogParams
} from './catalog.params';

type LoadSuccess = {
  readonly requestId: number;
  readonly params: CatalogParams;
  readonly items: readonly ProductDto[];
};

type LoadFailure = {
  readonly requestId: number;
  readonly params: CatalogParams;
};

@Injectable()
export class CatalogStore extends ComponentStore<CatalogState> {
  private readonly api = inject(CatalogApi);
  private requestSequence = 0;

  constructor() {
    super(initialCatalogState);
  }

  // 1. READ MODEL: source selectors.
  readonly params$ = this.select(state => state.params);
  readonly lastLoadedParams$ =
    this.select(state => state.lastLoadedParams);
  readonly items$ = this.select(state => state.items);
  readonly status$ = this.select(state => state.status);
  readonly error$ = this.select(state => state.error);

  readonly isBusy$ = this.select(
    this.status$,
    status => status === 'loading'
  );

  readonly isShowingPrevious$ = this.select(
    this.params$,
    this.lastLoadedParams$,
    (params, lastLoaded) =>
      lastLoaded !== null &&
      !sameCatalogParams(params, lastLoaded)
  );

  readonly vm$ = this.select({
    params: this.params$,
    lastLoadedParams: this.lastLoadedParams$,
    items: this.items$,
    status: this.status$,
    error: this.error$,
    isBusy: this.isBusy$,
    isShowingPrevious: this.isShowingPrevious$
  });

  // Đọc snapshot tường minh: tiện cho test và tác vụ đọc đơn lẻ.
  // Không mutate object/array nhận từ snapshot.
  snapshot(): CatalogState {
    return this.get();
  }

  currentParams(): CatalogParams | null {
    return this.get().params;
  }

  // 2. ACCEPT: chỉ commit response của request hiện hành.
  private readonly acceptSuccess = this.updater(
    (state: CatalogState, result: LoadSuccess): CatalogState => {
      if (
        state.activeRequestId !== result.requestId ||
        !sameCatalogParams(state.params, result.params)
      ) {
        return state;
      }

      return {
        ...state,
        items: result.items.map(item => ({ ...item })),
        lastLoadedParams: result.params,
        status: 'success',
        error: null,
        activeRequestId: null
      };
    }
  );

  private readonly acceptFailure = this.updater(
    (state: CatalogState, result: LoadFailure): CatalogState => {
      if (
        state.activeRequestId !== result.requestId ||
        !sameCatalogParams(state.params, result.params)
      ) {
        return state;
      }

      return {
        ...state,
        // Chủ động giữ items cache khi GET lỗi.
        status: 'error',
        error: 'Không thể tải danh sách sản phẩm',
        activeRequestId: null
      };
    }
  );

  // 3. EFFECT: mọi load/cancel cùng đi qua switchMap.
  private readonly execute = this.effect<LoadCommand>(
    (commands$: Observable<LoadCommand>) => commands$.pipe(
      switchMap(command => {
        if (command.kind === 'cancel') {
          return EMPTY;
        }

        return this.api.search(command.params).pipe(
          tap(items => {
            this.acceptSuccess({
              requestId: command.requestId,
              params: command.params,
              items
            });
          }),
          catchError(() => {
            this.acceptFailure({
              requestId: command.requestId,
              params: command.params
            });
            // Complete inner, không làm chết Effect.
            return EMPTY;
          })
        );
      })
    )
  );

  // 4. COMMAND API cho component/route.
  setParams(input: CatalogParams): void {
    const normalized = normalizeCatalogParams(input);
    if (normalized === null) return;

    if (sameCatalogParams(this.get().params, normalized)) {
      return; // Router emit object mới nhưng nội dung không đổi.
    }
    this.startLoad(normalized);
  }

  refresh(): void {
    const params = this.get().params;
    if (params === null) return;

    // Không so sánh params: refresh có nghĩa tạo lượt GET mới.
    this.startLoad(params);
  }

  changeQuery(query: string): void {
    const current = this.get().params;
    if (current === null) return;
    this.setParams({
      ...current,
      query,
      page: 1 // Đổi search thường bắt đầu lại từ trang đầu.
    });
  }

  changePage(page: number): void {
    const current = this.get().params;
    if (current === null) return;
    this.setParams({ ...current, page });
  }

  clear(): void {
    // Cancel trước, reset sau: tránh response cũ cập nhật state.
    this.execute({ kind: 'cancel' });
    this.setState({
      ...initialCatalogState,
      items: []
    });
  }

  private startLoad(params: CatalogParams): void {
    const requestId = ++this.requestSequence;
    const oldCatalogId = this.get().params?.catalogId;
    const crossedCatalog =
      oldCatalogId !== undefined &&
      oldCatalogId !== params.catalogId;

    // Giữ cache cho query khác trong cùng catalog.
    // Khi đổi scope catalog, xóa data cũ trước GET mới.
    this.patchState({
      params,
      status: 'loading',
      error: null,
      activeRequestId: requestId,
      ...(crossedCatalog
        ? { items: [], lastLoadedParams: null }
        : {})
    });

    this.execute({
      kind: 'load',
      params,
      requestId
    });
  }
}
```

Code dùng `@Injectable()` và `inject(CatalogApi)` trong instance do Angular DI tạo. `CatalogStore` là **class injectable** chứ không phải singleton mặc định: việc instance được share hay không phụ thuộc nơi khai báo provider (xem mục 12).

### 7.3. Vì sao thứ tự patch state rồi mới chạy Effect?

Ở `startLoad`, thứ tự là:

```text
1. requestId = ++sequence
2. patchState(status=loading, activeRequestId=requestId, params)
3. execute({ kind:'load', params, requestId })
4. HTTP Observable được subscribe
5. response → acceptSuccess/acceptFailure kiểm tra ID
```

Nếu API giả trong test trả `of(items)` **đồng bộ ngay khi subscribe**, `acceptSuccess` vẫn nhìn thấy `activeRequestId` đã được set. Ngược lại, nếu gọi HTTP trước rồi mới patch loading, response đồng bộ có thể xảy ra trước khi store đánh dấu request active; guard sẽ bỏ kết quả hợp lệ.

### 7.4. Điều gì chính xác xảy ra khi refresh?

Giả sử state đang có:

```ts
{
  params: {
    catalogId: 'c-furniture',
    query: 'ghế',
    page: 1,
    pageSize: 20,
    sort: 'name'
  },
  lastLoadedParams: {
    catalogId: 'c-furniture',
    query: 'ghế',
    page: 1,
    pageSize: 20,
    sort: 'name'
  },
  items: [/* Kết quả lần GET trước */],
  status: 'success',
  error: null,
  activeRequestId: null
}
```

Khi gọi `refresh()`:

- `params` vẫn là cùng query, page và sort.
- `requestSequence` tăng, tạo `requestId` mới.
- `status` chuyển thành `loading`; `items` có thể được giữ.
- `execute` phát lệnh load mới; nếu GET trước còn active, `switchMap` unsubscribe nó.
- Khi GET mới thành công, `items` được thay và `lastLoadedParams` xác nhận cùng query đó.

Không cần sửa giả `query` thành chuỗi khác hoặc thêm khoảng trắng để “đánh thức” stream. **Refresh là một ý định riêng**, không phải một phép so sánh params.

### 7.5. Guard requestId có thực sự cần khi đã dùng switchMap?

Trong cùng một `execute` effect, `switchMap` đã unsubscribe inner cũ khi load mới đến. Vì vậy một response từ HTTP cũ **không được phát** vào `tap` của pipeline đã hủy.

Guard `activeRequestId` vẫn có giá trị ở ranh giới update state:

1. Ghi rõ invariant **chỉ kết quả lượt active được áp dụng**.
2. Giúp bảo vệ khi refactor sang một repository chia sẻ hoặc nhiều nguồn success.
3. Bảo vệ khỏi code ngoài pipeline cố commit vào cùng store (khi API được mở rộng).

Tuy nhiên guard **không thay thế** cancellation. Nếu mỗi lần `setParams` tự subscribe HTTP mà không unsubscribe, guard có thể ngăn state cũ bị ghi đè nhưng **nhiều GET vẫn tiếp tục tiêu tốn tài nguyên**.

### 7.6. Failure là một kết quả thuộc đúng request

`catchError` được đặt **trong inner**:

```ts
return this.api.search(command.params).pipe(
  tap(items => this.acceptSuccess({
    params: command.params,
    requestId: command.requestId,
    items
  })),
  catchError(() => {
    this.acceptFailure({
      params: command.params,
      requestId: command.requestId
    });
    return EMPTY;
  })
);
```

Đây là **fragment** bên trong `CatalogStore.execute`; imports và types đã có ở mục 7.2. Khi GET lỗi, `acceptFailure` giữ cache cũ và set `status='error'`; inner complete với `EMPTY` để **Effect còn nhận những lệnh load sau**. Nếu xử lý lỗi ở outer pipeline bằng một `catchError(() => of(...))` rồi complete, bạn có thể vô tình kết thúc subscription dài hạn của Effect.

## 8. Phân biệt đổi tham số, refresh, clear và destroy

| Sự kiện | Thay `params`? | Có GET mới? | GET trước được hủy? | Dữ liệu đã tải |
| --- | --- | --- | --- | --- |
| `setParams` lần đầu hợp lệ | Có | Có | Không có hoặc hủy nếu đang active. | Giữ data cũ nếu có. |
| `setParams` tương đương | Không | Không | Không. | Không đổi. |
| `setParams` khác query/page/sort | Có | Có | Có, do `switchMap`. | Tạm giữ và đánh dấu stale. |
| `refresh()` có params | Không | **Có** | Có nếu request trước active. | Giữ cho tới khi nhận kết quả mới. |
| `refresh()` khi params null | Không | Không | Không. | Không đổi. |
| `clear()` | Về null | Không | **Có**, qua cancel command. | Xóa, status idle. |
| Destroy owner injector | Không có ý nghĩa ghi state mới | Không | Cleanup subscription do ComponentStore sở hữu. | Instance không còn owner. |

### 8.1. `clear()` không phải một `refresh()` rỗng

`refresh()` có nghĩa **yêu cầu lấy lại dữ liệu của query hiện tại**. `clear()` có nghĩa **không còn query active trong instance này**. Nếu component gọi `setState(initialCatalogState)` mà không phát cancel, request cũ vẫn có thể về sau và bị guard bỏ, nhưng không được tiết kiệm subscription/network như đã chủ đích.

### 8.2. Rời route không đồng nghĩa gọi `clear()` thủ công

Nếu store được cung cấp tại `providers` của component, khi component bị phá hủy, ComponentStore teardown các effect subscriptions theo vòng đời owner. Không nhất thiết phải thêm `ngOnDestroy(){ this.store.clear(); }` chỉ để cancel GET; đôi khi clear trong destroy làm phát state thừa trước khi injector thực sự chết.

Nếu store được provide ở **root**, component bị destroy không hủy root store. Khi đó phải chủ động thiết kế **owner lâu dài** hoặc phát sự kiện cancel/route leave; không được giả định subscription tự động theo component chỉ vì component từng inject store.

## 9. Kết nối params từ Angular Router

Router là một nguồn phổ biến của tham số: path chứa `catalogId`, còn query string chứa `q`, `page`, `pageSize`, `sort`. Một thiết kế dễ kiểm soát là **URL làm nguồn sự thật cho filter đang áp dụng**, ComponentStore nhận object đã parse và quyết định có cần GET hay không.

### 9.1. Chuyển `ParamMap` thành params typed

```ts
// catalog-route-params.ts
import { ParamMap } from '@angular/router';
import { CatalogParams, CatalogSort } from './catalog.models';

function readPositiveInt(
  value: string | null,
  fallback: number
): number {
  if (value === null) return fallback;
  // Không nhận chuỗi thập phân, NaN hoặc số âm.
  if (!/^[1-9][0-9]*$/.test(value)) return fallback;
  const parsed = Number(value);
  return Number.isSafeInteger(parsed) ? parsed : fallback;
}

function readPageSize(value: string | null): number {
  const pageSize = readPositiveInt(value, 20);
  return [10, 20, 50].includes(pageSize) ? pageSize : 20;
}

function readSort(value: string | null): CatalogSort {
  return value === 'priceAsc' ? 'priceAsc' : 'name';
}

export function paramsFromRoute(
  pathParams: ParamMap,
  queryParams: ParamMap
): CatalogParams {
  return {
    catalogId: pathParams.get('catalogId') ?? '',
    query: queryParams.get('q') ?? '',
    page: readPositiveInt(queryParams.get('page'), 1),
    pageSize: readPageSize(queryParams.get('pageSize')),
    sort: readSort(queryParams.get('sort'))
  };
}
```

Đoạn này chủ động **dùng default** cho page/pageSize/sort không hợp lệ; `catalogId` không hợp lệ vẫn để `CatalogStore.setParams` từ chối. Đó là một chính sách UX minh bạch. Ứng dụng khác có thể điều hướng về URL canonical hoặc hiển thị lỗi truy vấn thay vì âm thầm dùng default.

### 9.2. Component đăng ký route đúng một lần

```ts
// catalog-page.component.ts
import {
  Component, DestroyRef, OnInit, inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import {
  ActivatedRoute, Router
} from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  combineLatest, distinctUntilChanged, map
} from 'rxjs';
import { CatalogStore } from './catalog.store';
import { paramsFromRoute } from './catalog-route-params';
import { sameCatalogParams } from './catalog.params';

@Component({
  standalone: true,
  selector: 'app-catalog-page',
  imports: [AsyncPipe],
  providers: [CatalogStore],
  template: `
    @if (store.vm$ | async; as vm) {
      <section>
        <label for="catalog-query">Tìm kiếm</label>
        <input
          id="catalog-query"
          type="search"
          [value]="vm.params?.query ?? ''"
          (change)="onSearchChanged($event)"
        />

        <button
          type="button"
          [disabled]="vm.params === null"
          (click)="refresh()"
        >
          Tải lại
        </button>

        <p>Trang: {{ vm.params?.page ?? 1 }}</p>
        <button type="button" (click)="nextPage()">
          Trang tiếp theo
        </button>

        @if (vm.status === 'loading') {
          <p role="status">Đang tải...</p>
        }
        @if (vm.status === 'error') {
          <p role="alert">{{ vm.error }}</p>
        }
        @if (vm.isShowingPrevious) {
          <p>Kết quả bên dưới là dữ liệu của truy vấn trước.</p>
        }

        @for (product of vm.items; track product.id) {
          <article>
            {{ product.name }} — {{ product.priceVnd }} VND
          </article>
        } @empty {
          <p>Chưa có sản phẩm trong dữ liệu đang giữ.</p>
        }
      </section>
    }
  `
})
export class CatalogPageComponent implements OnInit {
  readonly store = inject(CatalogStore);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  ngOnInit(): void {
    combineLatest([
      this.route.paramMap,
      this.route.queryParamMap
    ]).pipe(
      map(([path, query]) => paramsFromRoute(path, query)),
      distinctUntilChanged(sameCatalogParams),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(params => this.store.setParams(params));
  }

  onSearchChanged(event: Event): void {
    const query = (event.target as HTMLInputElement).value;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { q: query, page: 1 },
      queryParamsHandling: 'merge'
    });
  }

  nextPage(): void {
    // Điều khiển pagination bằng URL, không tạo state nguồn thứ hai.
    // Đọc page hiện hành từ snapshot ComponentStore.
    const page = this.store.currentParams()?.page ?? 1;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: page + 1 },
      queryParamsHandling: 'merge'
    });
  }

  refresh(): void {
    this.store.refresh(); // Không thay URL/params.
  }
}
```

Component có `providers:[CatalogStore]`, do đó mỗi instance component là owner riêng của request/params. `takeUntilDestroyed(this.destroyRef)` dọn **subscription từ route vào store** khi component bị hủy; đồng thời `ComponentStore.effect` có vòng đời theo store injector của instance đó.

**Chú ý về mẫu sự kiện:** Ví dụ dùng `(change)` để chỉ cập nhật URL khi người dùng xác nhận input, tránh một navigation cho mỗi phím. Nếu muốn live search bằng `(input)`, nên thiết kế debounce ở nguồn input **và** chính sách không để kết quả query cũ bị nhận nhầm trong khoảng debounce. Không đặt hai subscription riêng cùng gọi `store.setParams` mà không rõ owner.

### 9.3. Vì sao nên để Router làm nguồn sự thật cho applied filters?

Nếu component đồng thời giữ:

```text
route.queryParams.q
component.querySignal()
formControl.value
store.params.query
```

và mỗi nơi tự update nơi khác qua side effect, bạn có thể tạo vòng phản hồi: route đổi → form setValue → valueChanges → navigate → route đổi tiếp. Một lựa chọn rõ là:

1. **Draft input** thuộc form local khi người dùng đang gõ.
2. **Applied params** thuộc URL khi người dùng áp dụng filter.
3. Component parse URL thành `CatalogParams` và gọi `store.setParams`.
4. Store là owner của `loading/items/error` trong vòng đời màn hình.
5. `refresh` kích hoạt request mới **mà không làm thay applied params**.

Trong ứng dụng có filter chỉ tồn tại trong dialog chưa Apply, có thể đặt draft riêng; nhưng **không đẩy nó vào HTTP** cho tới khi user xác nhận.

### 9.4. Tham số thuộc path có thể thay đổi khi component vẫn sống

Angular Router có thể **tái sử dụng component** khi điều hướng sang một `catalogId` khác qua cùng route config. Vì vậy, chỉ đọc `route.snapshot.paramMap` trong `ngOnInit` rồi không theo dõi `paramMap` sẽ làm UI giữ catalog cũ. `combineLatest([paramMap, queryParamMap])` giúp xử lý cả path và query thay đổi mà không cần tự destroy/recreate component.

Khi đổi catalog, `startLoad` của ví dụ **xóa items/lastLoadedParams ngay** trước khi tạo GET. Vì thế không có khoảng hiển thị dữ liệu catalog cũ dưới catalog mới. Đây là lựa chọn bảo thủ cho ranh giới scope; nếu `catalogId` chưa biểu diễn đầy đủ tenant/user permissions, vẫn cần reset/partition theo **auth scope** và yêu cầu backend kiểm tra quyền.

## 10. Chuỗi thời gian: cancel thật khác việc bỏ response

Xét hai lần tải của cùng ComponentStore:

```text
t0  setParams(query="ghế") → status=loading, requestId=1, GET A
t1  setParams(query="bàn") → status=loading, requestId=2, GET B
                             switchMap unsubscribe GET A
t2  GET B trả 200         → acceptSuccess(r2), status=success
t3  Nguồn khác phát kết quả cũ của A → requestId guard từ chối
```

Với một `HttpClient.get` thông thường, unsubscribe có thể hủy phần truyền tải ở browser nếu request chưa xong. Nhưng **server vẫn có thể đã nhận request** và ghi access log; không suy từ `cancelled=true` rằng server chưa xử lý.

### 10.1. `switchMap` chỉ áp dụng trong cùng một outer stream

Ví dụ **sai**:

```ts
// Anti-pattern bên trong một component:
onQueryChanged(query: string): void {
  this.api.search({ ...this.currentParams, query })
    .subscribe(items => this.store.patchState({ items }));
}

onRefreshClicked(): void {
  this.api.search(this.currentParams)
    .subscribe(items => this.store.patchState({ items }));
}
```

Hai subscription được tạo **ở hai method khác nhau**. Không có `switchMap` nào quản lý quan hệ giữa chúng, nên refresh và query-change có thể trả sai thứ tự và overwrite lẫn nhau.

Trong giải pháp bài học, cả hai intent đều gọi `execute({kind:'load',...})` của **cùng một ComponentStore effect**. Chính outer `commands$` tạo ranh giới cancellation thống nhất.

### 10.2. Không đặt `catchError` ở ngoài rồi kết thúc effect

```ts
// Phác thảo dễ sai:
this.effect((commands$) => commands$.pipe(
  switchMap(command => this.api.search(command.params)),
  catchError(() => EMPTY)
));
```

Nếu error đi ra tới `catchError` của **outer**, nó có thể khiến stream ngoài complete, nên các lần tải sau không còn được xử lý như mong muốn. `ComponentStore.effect` có cơ chế subscription theo lifetime của store, nhưng **không có nghĩa tự hồi sinh một pipeline nghiệp vụ đã complete**.

Cách đúng là `catchError` trong **inner HTTP** để mỗi request tự phát failure (hoặc cập nhật state error) và complete, trong khi `commands$` vẫn sống.

### 10.3. `finalize` không biểu thị API success

`finalize` chạy khi inner complete, error **hoặc bị unsubscribe**:

```ts
import { finalize } from 'rxjs';

// Fragment nằm trong inner HTTP Observable.
return this.api.search(command.params).pipe(
  finalize(() => {
    // Dọn resource/telemetry, KHÔNG đánh dấu đã tải thành công.
  })
);
```

Trong `switchMap`, GET A bị hủy khi B đến thì `finalize` của A cũng chạy. Nếu tại đó bạn patch `status:'success'`, bạn đang **báo thành công cho request bị hủy**. Chỉ chốt success từ một response hợp lệ của request hiện hành.

## 11. Cơ chế stale-while-revalidate và dữ liệu đang hiển thị

Giả sử GET A thành công, người dùng đổi sang params B và GET B đang chờ:

| Field | Sau A success | Khi B loading | Sau B success |
| --- | --- | --- | --- |
| `params` | A | **B** | B |
| `lastLoadedParams` | A | **A** | B |
| `items` | items(A) | items(A) cũ | items(B) |
| `status` | success | loading | success |
| `isShowingPrevious` | false | **true** | false |

Nếu B lỗi, trạng thái là **error(B)** nhưng `items` có thể vẫn là **items(A)**. Đây là **cache cũ có nhãn**, không phải “kết quả đúng cho B”.

### 11.1. Hai chính sách hợp lệ

**A. Xóa dữ liệu ngay khi params thay đổi**

```ts
// Fragment trong startLoad:
this.patchState({
  params,
  items: [],
  lastLoadedParams: null,
  status: 'loading',
  activeRequestId: requestId,
  error: null
});
```

Ưu điểm: không thể hiển thị nhầm item cũ dưới filter mới. Nhược điểm: có thể nhấp nháy empty state khi user gõ nhanh, mất dữ liệu để tham chiếu khi mạng yếu.

**B. Giữ dữ liệu cũ và gắn nhãn (mẫu xuyên suốt)**

```ts
// Fragment trong startLoad:
this.patchState({
  params,
  status: 'loading',
  activeRequestId: requestId,
  error: null
  // items và lastLoadedParams chỉ giữ nguyên khi cùng catalog.
});
```

Ưu điểm: UI không nhấp nháy, có thể tiếp tục hiển thị dữ liệu cũ. Nhược điểm: phải **phân biệt dữ liệu trước và kết quả mới**; khi đổi tenant/quyền xem, không được giữ dữ liệu không còn được phép hiển thị.

### 11.2. `lastLoadedParams` không phải cache nhiều query

State của ví dụ chỉ lưu **một danh sách gần nhất được tải**. Nó không tự tạo dictionary kết quả theo `queryKey`. Nếu cần cache nhiều truy vấn:

```text
resultsByKey:
  "c-furniture|q=ghế|page=1|sort=name" → result A
  "c-furniture|q=bàn|page=1|sort=name" → result B
```

phải quyết định rõ key gồm `catalogId/query/page/pageSize/sort`, TTL, invalidation, quyền user và quản lý số entry. `refresh()` có thể cần **bypass cache**, `setParams` có thể dùng kết quả cached trước khi revalidate; đó là một policy rộng hơn mẫu store một-slot.

### 11.3. Không nhầm request ID với server version

`requestId` chỉ có ý nghĩa **trong một instance client**. Một response GET có `requestId=10` không chắc chứa dữ liệu server mới hơn response `requestId=9`, vì backend có thể đọc từ replica/cache. Nếu cập nhật entity cache dài hạn cho nhiều query, cần **version/ETag** của entity hoặc response theo hợp đồng backend để chặn stale data ghi lùi.

Trong mẫu một-slot latest-only, requestId + `switchMap` bảo vệ **result của truy vấn hiện hành**; nó không tự giải quyết tính nhất quán đa thiết bị và mutation trên server.

## 12. TestBed và HttpTestingController: thiết lập bộ kiểm thử

Với `ComponentStore`, một reducer thuần riêng có thể không tồn tại; nghiệp vụ được biểu diễn qua `updater` và `effect`. Vì vậy test thực tế nhất là **inject store thật**, dùng **API thật nhưng HttpClient testing backend**, phát command rồi bắt request:

```text
Jasmine test
   │ store.setParams / refresh / clear
   ▼
CatalogStore.updater/effect
   │
   ▼
CatalogApi.search
   │
   ▼
HttpTestingController.expectOne(...)
   │
   ├─ flush(data) ──► success
   ├─ flush(error) ─► error
   └─ cancellation ─► request.cancelled
```

### 12.1. Setup dùng chung cho các test

```ts
// catalog.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  CatalogParams, ProductDto
} from './catalog.models';
import { CatalogStore } from './catalog.store';

describe('CatalogStore: params/refresh/cancellation', () => {
  let store: CatalogStore;
  let http: HttpTestingController;

  const params: CatalogParams = {
    catalogId: 'c-furniture',
    query: 'ghế',
    page: 1,
    pageSize: 20,
    sort: 'name'
  };

  const chairs: readonly ProductDto[] = [
    {
      id: 'p-7',
      catalogId: 'c-furniture',
      name: 'Ghế gỗ',
      priceVnd: 850_000,
      version: 4
    }
  ];

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CatalogStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(CatalogStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  function expectCatalogGet(
    query: string,
    page = 1
  ) {
    return http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/catalogs/c-furniture/products' &&
      request.params.get('q') === query &&
      request.params.get('page') === String(page) &&
      request.params.get('pageSize') === '20' &&
      request.params.get('sort') === 'name'
    );
  }

  it('khởi tạo ở idle và không tự gửi GET', () => {
    const state = store.snapshot();
    expect(state.params).toBeNull();
    expect(state.lastLoadedParams).toBeNull();
    expect(state.items).toEqual([]);
    expect(state.status).toBe('idle');
    expect(state.activeRequestId).toBeNull();

    http.expectNone(request =>
      request.url.includes('/api/catalogs/')
    );
  });

  it('setParams hợp lệ tạo GET và chốt success đúng params', () => {
    store.setParams(params);

    expect(store.snapshot().params).toEqual(params);
    expect(store.snapshot().status).toBe('loading');
    expect(store.snapshot().activeRequestId).not.toBeNull();

    const request = expectCatalogGet('ghế');
    request.flush(chairs);

    const state = store.snapshot();
    expect(state.status).toBe('success');
    expect(state.error).toBeNull();
    expect(state.activeRequestId).toBeNull();
    expect(state.items).toEqual(chairs);
    expect(state.lastLoadedParams).toEqual(params);
  });

  it('params tương đương không tạo GET thứ hai', () => {
    store.setParams(params);
    const first = expectCatalogGet('ghế');
    first.flush(chairs);

    // Cùng giá trị, nhưng là object khác.
    store.setParams({ ...params });
    store.setParams({ ...params, query: '  ghế  ' });

    http.expectNone(request =>
      request.url === '/api/catalogs/c-furniture/products'
    );
    expect(store.snapshot().status).toBe('success');
    expect(store.snapshot().items).toEqual(chairs);
  });

  it('refresh cùng params tạo GET mới', () => {
    store.setParams(params);
    expectCatalogGet('ghế').flush(chairs);

    store.refresh();
    expect(store.snapshot().status).toBe('loading');
    expect(store.snapshot().items).toEqual(chairs);

    const second = expectCatalogGet('ghế');
    second.flush([
      { ...chairs[0], name: 'Ghế gỗ (giá cập nhật)', version: 5 }
    ]);

    expect(store.snapshot().items[0].version).toBe(5);
    expect(store.snapshot().lastLoadedParams).toEqual(params);
    expect(store.snapshot().status).toBe('success');
  });

  it('refresh khi GET trước chưa xong hủy request cũ', () => {
    store.setParams(params);
    const first = expectCatalogGet('ghế');

    store.refresh();

    expect(first.cancelled).toBeTrue();
    expectCatalogGet('ghế').flush(chairs);

    expect(store.snapshot().status).toBe('success');
    expect(store.snapshot().items[0].id).toBe('p-7');
  });

  it('query B hủy GET của query A', () => {
    store.setParams(params);
    const oldGet = expectCatalogGet('ghế');

    store.setParams({ ...params, query: 'bàn' });
    expect(oldGet.cancelled).toBeTrue();

    expectCatalogGet('bàn').flush([
      {
        id: 'p-9',
        catalogId: 'c-furniture',
        name: 'Bàn ăn',
        priceVnd: 1_500_000,
        version: 3
      }
    ]);

    expect(store.snapshot().params?.query).toBe('bàn');
    expect(store.snapshot().items.map(item => item.id))
      .toEqual(['p-9']);
    expect(store.snapshot().status).toBe('success');
  });

  it('đổi trang cũng hủy GET của trang trước', () => {
    store.setParams(params);
    const oldGet = expectCatalogGet('ghế', 1);

    store.changePage(2);

    expect(oldGet.cancelled).toBeTrue();
    expect(store.snapshot().params?.page).toBe(2);
    expectCatalogGet('ghế', 2).flush([]);
    expect(store.snapshot().items).toEqual([]);
  });

  it('clear hủy GET active và reset state', () => {
    store.setParams(params);
    const active = expectCatalogGet('ghế');

    store.clear();

    expect(active.cancelled).toBeTrue();
    expect(store.snapshot().params).toBeNull();
    expect(store.snapshot().status).toBe('idle');
    expect(store.snapshot().items).toEqual([]);
    expect(store.snapshot().activeRequestId).toBeNull();
    // Không flush active vì request đã cancelled.
  });

  it('đầu vào invalid không phát HTTP', () => {
    store.setParams({ ...params, page: -1 });
    store.setParams({ ...params, pageSize: 1000 });
    store.setParams({ ...params, catalogId: '' });

    expect(store.snapshot().params).toBeNull();
    http.expectNone(request =>
      request.url.includes('/api/catalogs/')
    );
  });

  it('HTTP 503 chuyển error; lần refresh sau vẫn chạy', () => {
    store.setParams(params);
    expectCatalogGet('ghế').flush('Server đang lỗi', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    expect(store.snapshot().status).toBe('error');
    expect(store.snapshot().error)
      .toBe('Không thể tải danh sách sản phẩm');

    store.refresh();
    expect(store.snapshot().status).toBe('loading');
    expect(store.snapshot().error).toBeNull();

    expectCatalogGet('ghế').flush(chairs);
    expect(store.snapshot().status).toBe('success');
    expect(store.snapshot().error).toBeNull();
    expect(store.snapshot().items).toEqual(chairs);
  });

  it('refresh thất bại giữ cache trước đó theo policy', () => {
    store.setParams(params);
    expectCatalogGet('ghế').flush(chairs);

    const oldItems = store.snapshot().items;
    store.refresh();
    expectCatalogGet('ghế').flush('Lỗi HTTP', {
      status: 500,
      statusText: 'Internal Server Error'
    });

    expect(store.snapshot().status).toBe('error');
    expect(store.snapshot().items).toBe(oldItems);
    expect(store.snapshot().lastLoadedParams).toEqual(params);
  });
});
```

### 12.2. Tại sao `expectNone` sau khi `expectOne` vẫn có nghĩa?

`HttpTestingController.expectOne(...)` **match và lấy** request đang pending khỏi tập request chưa match. Khi một request A đã được bắt bằng `expectOne`, `expectNone` kiểm tra **không có request B chưa match mới**. Đó là cách kiểm tra refresh/changing params không vô tình tạo GET dư.

`http.verify({ignoreCancelled:true})` kiểm tra những request chưa xử lý còn lại và bỏ qua canceled requests. Không gọi `flush` trên một `TestRequest` đã canceled: việc đó không mô phỏng “response đến muộn” theo đúng cơ chế HttpTestingController.

### 12.3. Dữ liệu cũ có thể được giữ nhưng phải có nhãn

Test riêng cho stale-while-revalidate:

```ts
it('đổi params giữ cache cũ và báo đang hiển thị dữ liệu trước', () => {
  store.setParams(params);
  expectCatalogGet('ghế').flush(chairs);

  const staleValues: boolean[] = [];
  const sub = store.isShowingPrevious$.subscribe(value => {
    staleValues.push(value);
  });

  store.setParams({ ...params, query: 'bàn' });
  expect(store.snapshot().items).toEqual(chairs);
  expect(store.snapshot().lastLoadedParams?.query).toBe('ghế');
  expect(store.snapshot().params?.query).toBe('bàn');
  expect(staleValues[staleValues.length - 1]).toBeTrue();

  expectCatalogGet('bàn').flush([]);
  expect(staleValues[staleValues.length - 1]).toBeFalse();

  sub.unsubscribe();
});
```

Test trên đặt trong cùng `describe` của mục 12.1. Nó bảo vệ **hợp đồng UX**: dữ liệu cũ được phép tồn tại, nhưng hệ thống biết đó không phải kết quả của query mới. Nếu sản phẩm không được phép cross-scope, bổ sung test đổi `catalogId` làm **clear cache ngay**, thay vì chỉ hiển thị nhãn stale.

## 13. Kiểm thử params, trang và scope theo chuỗi action

Test từng method giúp biết method có hoạt động; test chuỗi kiểm tra **các transition phối hợp**. Một timeline tiêu biểu:

| Bước | Lệnh | Query/page hiện hành | HTTP | State cần giữ |
| --- | --- | --- | --- | --- |
| S0 | Initial | `null` | Không có | `idle`, items rỗng. |
| 1 | `setParams(q='ghế',page=1)` | ghế/1 | GET r1 | `loading`. |
| 2 | `setParams(q='ghế',page=1)` lần nữa | ghế/1 | Không có r2 | Vẫn r1. |
| 3 | `changeQuery('bàn')` | bàn/1 | Hủy r1, GET r2 | `loading` cho bàn. |
| 4 | GET r2 success | bàn/1 | Complete | `success`, items bàn. |
| 5 | `changePage(2)` | bàn/2 | GET r3 | Có thể giữ items trang 1 có nhãn stale. |
| 6 | `refresh()` trước khi r3 xong | bàn/2 | Hủy r3, GET r4 | Một request active. |
| 7 | GET r4 503 | bàn/2 | Failure | `error`, giữ data cũ. |
| 8 | `refresh()` | bàn/2 | GET r5 | `loading`, xóa error. |
| 9 | GET r5 success | bàn/2 | Complete | `success`, items trang 2. |
| 10 | `clear()` | `null` | Không còn | `idle`, items rỗng. |

Nếu chỉ assert S10, một pipeline sai có thể xóa toàn bộ data cuối chuỗi và làm test pass dù ở S3 đã có hai GET cạnh tranh hoặc S6 không hủy GET cũ. Vì vậy cần **assert sau mỗi bước**, gồm cả request count và `cancelled`.

### 13.1. Test timeline tích hợp

```ts
it('giữ đúng hợp đồng qua đổi query, page, refresh và clear', () => {
  expect(store.snapshot().status).toBe('idle');

  store.setParams(params);
  const r1 = expectCatalogGet('ghế', 1);
  expect(store.snapshot().status).toBe('loading');

  store.setParams({ ...params });
  http.expectNone(request =>
    request.url === '/api/catalogs/c-furniture/products'
  );

  store.changeQuery('bàn');
  expect(r1.cancelled).toBeTrue();
  const r2 = expectCatalogGet('bàn', 1);
  r2.flush([
    {
      id: 'p-9',
      catalogId: 'c-furniture',
      name: 'Bàn ăn',
      priceVnd: 1_500_000,
      version: 3
    }
  ]);
  expect(store.snapshot().status).toBe('success');
  expect(store.snapshot().items[0].id).toBe('p-9');

  store.changePage(2);
  const r3 = expectCatalogGet('bàn', 2);
  expect(store.snapshot().params?.page).toBe(2);
  expect(store.snapshot().items[0].id).toBe('p-9');

  store.refresh();
  expect(r3.cancelled).toBeTrue();
  expectCatalogGet('bàn', 2).flush('Service unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });
  expect(store.snapshot().status).toBe('error');
  expect(store.snapshot().items[0].id).toBe('p-9');

  store.refresh();
  expect(store.snapshot().status).toBe('loading');
  expect(store.snapshot().error).toBeNull();
  expectCatalogGet('bàn', 2).flush([]);
  expect(store.snapshot().status).toBe('success');
  expect(store.snapshot().items).toEqual([]);

  store.clear();
  expect(store.snapshot().status).toBe('idle');
  expect(store.snapshot().params).toBeNull();
  expect(store.snapshot().activeRequestId).toBeNull();
});
```

Đoạn `it` này cũng nằm trong `describe` của mục 12.1 để dùng chung `params`, `store`, `http` và `expectCatalogGet`. Test kiểm tra **kết quả sau mỗi transition** và hành vi của operator trong lúc request khác còn pending, thay vì chỉ thử một happy path.

## 14. Test vòng đời: rời component phải dọn request

`ComponentStore` thường được cung cấp trong `providers` của component/feature. Khi Angular hủy injector của owner, lifecycle của store kết thúc, các subscription do `this.effect` quản lý được dọn. Đây là một hợp đồng **khác** với `clear()`:

- `clear()` reset một store **vẫn còn sống** để có thể tải query mới sau đó.
- **Destroy** khiến instance **không còn owner**; không nên phát lệnh mới cho một store đã bị hủy.

### 14.1. Test destroy khi GET còn đang chờ

```ts
// catalog-destroy.spec.ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { CatalogStore } from './catalog.store';
import { CatalogParams } from './catalog.models';

@Component({
  standalone: true,
  template: '',
  providers: [CatalogStore]
})
class CatalogHostComponent {}

describe('CatalogStore component-scoped lifecycle', () => {
  const params: CatalogParams = {
    catalogId: 'c-furniture',
    query: 'ghế',
    page: 1,
    pageSize: 20,
    sort: 'name'
  };

  it('destroy fixture hủy GET do store sở hữu', () => {
    TestBed.configureTestingModule({
      imports: [CatalogHostComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    const fixture = TestBed.createComponent(CatalogHostComponent);
    const store = fixture.debugElement.injector.get(CatalogStore);
    const http = TestBed.inject(HttpTestingController);

    store.setParams(params);
    const request = http.expectOne(req =>
      req.url === '/api/catalogs/c-furniture/products' &&
      req.params.get('q') === 'ghế'
    );
    expect(request.cancelled).toBeFalse();

    fixture.destroy();

    expect(request.cancelled).toBeTrue();
    http.verify({ ignoreCancelled: true });
    // Không dispatch refresh vào instance đã destroy.
  });
});
```

Đây là test end-of-owner: **không cần `setTimeout` hoặc chờ request tự hết hạn**. `fixture.destroy()` là thao tác chủ động hủy Angular injector đang sở hữu `CatalogStore`.

Nếu bạn dùng `CatalogStore` như singleton root, destroy một component dùng nó **không** destroy root injector. Trong trường hợp root store vẫn giữ command, request có thể tiếp tục; điều đó không nhất thiết là bug, nhưng phải **đúng hợp đồng owner**.

### 14.2. Hai component phải có state độc lập khi component-scoped

```ts
it('hai host có hai store và hai GET độc lập', () => {
  TestBed.configureTestingModule({
    imports: [CatalogHostComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const aHost = TestBed.createComponent(CatalogHostComponent);
  const bHost = TestBed.createComponent(CatalogHostComponent);
  const a = aHost.debugElement.injector.get(CatalogStore);
  const b = bHost.debugElement.injector.get(CatalogStore);
  const http = TestBed.inject(HttpTestingController);

  expect(a).not.toBe(b);
  a.setParams(params);
  b.setParams({ ...params, query: 'bàn' });

  const reqA = http.expectOne(req =>
    req.url === '/api/catalogs/c-furniture/products' &&
    req.params.get('q') === 'ghế'
  );
  const reqB = http.expectOne(req =>
    req.url === '/api/catalogs/c-furniture/products' &&
    req.params.get('q') === 'bàn'
  );

  reqB.flush([
    {
      id: 'p-b',
      catalogId: 'c-furniture',
      name: 'Bàn ăn',
      priceVnd: 1_200_000,
      version: 1
    }
  ]);
  reqA.flush([
    {
      id: 'p-a',
      catalogId: 'c-furniture',
      name: 'Ghế',
      priceVnd: 450_000,
      version: 1
    }
  ]);

  expect(a.snapshot().items.map(item => item.id)).toEqual(['p-a']);
  expect(b.snapshot().items.map(item => item.id)).toEqual(['p-b']);

  aHost.destroy();
  bHost.destroy();
  http.verify();
});
```

Hai HTTP requests có thể hoàn thành đảo thứ tự mà không cạnh tranh vì mỗi component có **ComponentStore instance riêng**. Nếu code dùng chung một `CatalogStore` root cho cả hai host mà không partition state theo view ID, một host đổi params có thể làm host kia bị cancel GET ngoài ý muốn.

### 14.3. Hủy một subscription selector khác hủy store

Giả sử component dùng `vm$ | async`. Khi component destroy, Angular `AsyncPipe` unsubscribe khỏi `vm$`. Nếu store còn sống ở root, thao tác unsubscribe của **consumer selector** **không tự động hủy** `this.effect` đã đăng ký và sở hữu HTTP. Đây là hai subscription khác nhau.

Muốn request sống tới khi nào, phải xét **owner effect/store**, không chỉ xem template có bao nhiêu subscriber.

## 15. Test unit bằng mock API và Subject

`HttpTestingController` kiểm tra tầng HTTP, nhưng một vài hợp đồng có thể kiểm thử nhanh hơn bằng fake `CatalogApi` và RxJS `Subject`, đặc biệt khi không cần xác nhận URL/headers.

### 15.1. Không dùng `of(items)` để khẳng định trạng thái loading

```ts
// catalog.mock-api.spec.ts
import { TestBed } from '@angular/core/testing';
import { Subject, of, finalize } from 'rxjs';
import { CatalogApi } from './catalog-api.service';
import { CatalogStore } from './catalog.store';
import { CatalogParams, ProductDto } from './catalog.models';

describe('CatalogStore: controlled async source', () => {
  let store: CatalogStore;
  let api: jasmine.SpyObj<CatalogApi>;

  const params: CatalogParams = {
    catalogId: 'c-furniture',
    query: 'ghế',
    page: 1,
    pageSize: 20,
    sort: 'name'
  };

  beforeEach(() => {
    api = jasmine.createSpyObj<CatalogApi>('CatalogApi', ['search']);
    TestBed.configureTestingModule({
      providers: [
        CatalogStore,
        { provide: CatalogApi, useValue: api }
      ]
    });
    store = TestBed.inject(CatalogStore);
  });

  it('giữ loading cho tới khi source phát response', () => {
    const result$ = new Subject<readonly ProductDto[]>();
    api.search.and.returnValue(result$.asObservable());

    store.setParams(params);
    expect(store.snapshot().status).toBe('loading');
    expect(store.snapshot().items).toEqual([]);

    result$.next([
      {
        id: 'p-7',
        catalogId: 'c-furniture',
        name: 'Ghế gỗ',
        priceVnd: 850_000,
        version: 4
      }
    ]);
    result$.complete();

    expect(store.snapshot().status).toBe('success');
    expect(store.snapshot().items[0].id).toBe('p-7');
  });

  it('unsubscribe source cũ khi params mới đến', () => {
    const a$ = new Subject<readonly ProductDto[]>();
    const b$ = new Subject<readonly ProductDto[]>();
    let aTeardown = 0;

    api.search.and.callFake(p =>
      p.query === 'ghế'
        ? a$.pipe(finalize(() => { aTeardown += 1; }))
        : b$.asObservable()
    );

    store.setParams(params);
    store.setParams({ ...params, query: 'bàn' });

    expect(aTeardown).toBe(1);
    a$.next([
      {
        id: 'p-old',
        catalogId: 'c-furniture',
        name: 'Ghế cũ',
        priceVnd: 100_000,
        version: 1
      }
    ]);
    b$.next([
      {
        id: 'p-new',
        catalogId: 'c-furniture',
        name: 'Bàn mới',
        priceVnd: 900_000,
        version: 2
      }
    ]);
    b$.complete();

    expect(store.snapshot().items.map(item => item.id))
      .toEqual(['p-new']);
  });

  it('response đồng bộ không bị bỏ vì requestId set quá muộn', () => {
    api.search.and.returnValue(of([
      {
        id: 'p-1',
        catalogId: 'c-furniture',
        name: 'Ghế',
        priceVnd: 200_000,
        version: 1
      }
    ]));

    store.setParams(params);
    expect(store.snapshot().status).toBe('success');
    expect(store.snapshot().activeRequestId).toBeNull();
  });
});
```

Test này chứng minh trình tự quan trọng: `patchState(activeRequestId)` phải chạy trước khi effect subscribe vào một source có thể phát **đồng bộ**. Nếu đảo thứ tự, `acceptSuccess` có thể coi ACK hợp lệ là response lỗi thời.

### 15.2. Fake Observable chứng minh subscription, không chứng minh HTTP thật

Trong test mock API, `finalize` ghi lại teardown của source A. Nó cho thấy `switchMap` unsubscribe inner cũ nhưng không kiểm tra endpoint hay browser cancellation. Test `HttpTestingController` ở mục 12 là cấp xác nhận tích hợp HTTP.

### 15.3. Test Router mapper độc lập

```ts
// catalog-route-params.spec.ts
import { convertToParamMap } from '@angular/router';
import { paramsFromRoute } from './catalog-route-params';
import {
  normalizeCatalogParams, sameCatalogParams
} from './catalog.params';

describe('Catalog params normalization', () => {
  it('parse route/query thành params typed', () => {
    const parsed = paramsFromRoute(
      convertToParamMap({ catalogId: 'c-furniture' }),
      convertToParamMap({
        q: '  ghế  ',
        page: '3',
        pageSize: '20',
        sort: 'priceAsc'
      })
    );
    const normalized = normalizeCatalogParams(parsed);

    expect(normalized).toEqual({
      catalogId: 'c-furniture',
      query: 'ghế',
      page: 3,
      pageSize: 20,
      sort: 'priceAsc'
    });
  });

  it('page, sort và pageSize invalid dùng fallback của Router', () => {
    const parsed = paramsFromRoute(
      convertToParamMap({ catalogId: 'c-furniture' }),
      convertToParamMap({
        page: '-9',
        pageSize: '999',
        sort: 'not-a-sort'
      })
    );
    expect(parsed.page).toBe(1);
    expect(parsed.pageSize).toBe(20);
    expect(parsed.sort).toBe('name');
  });

  it('comparator so giá trị, không so object identity', () => {
    const a = normalizeCatalogParams({
      catalogId: 'c-furniture',
      query: '  ghế ',
      page: 1,
      pageSize: 20,
      sort: 'name'
    });
    const b = normalizeCatalogParams({
      catalogId: 'c-furniture',
      query: 'ghế',
      page: 1,
      pageSize: 20,
      sort: 'name'
    });
    expect(sameCatalogParams(a, b)).toBeTrue();
    expect(a).not.toBe(b);
  });
});
```

Unit test của mapper không cần Angular Router chạy thật. Khi muốn kiểm tra URL navigation/reuse route hoặc truy vấn path/query thay đổi trong component thật, mới sử dụng `RouterTestingHarness` hoặc router testing providers trong integration tests.

## 16. Boundary tests: đổi catalog, DTO sai và quyền truy cập

Một màn hình có thể giữ dữ liệu cũ **trong cùng catalog** khi đổi query/page, nhưng không nên mặc định hiển thị dữ liệu của catalog khác. Nếu catalog là một ranh giới scope liên quan quyền xem, test phải kiểm tra **xóa dữ liệu cũ trước khi GET mới hoàn thành**.

### 16.1. Đổi catalog không hiển thị dữ liệu scope cũ

```ts
// Đặt trong describe catalog.store.spec.ts của mục 12.1.
it('đổi catalogId xóa items cũ trước khi tải catalog mới', () => {
  store.setParams(params);
  expectCatalogGet('ghế').flush(chairs);
  expect(store.snapshot().items[0].catalogId).toBe('c-furniture');

  store.setParams({
    ...params,
    catalogId: 'c-electronics'
  });

  expect(store.snapshot().status).toBe('loading');
  expect(store.snapshot().items).toEqual([]);
  expect(store.snapshot().lastLoadedParams).toBeNull();

  http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalogs/c-electronics/products'
  ).flush([
    {
      id: 'e-1',
      catalogId: 'c-electronics',
      name: 'Đèn',
      priceVnd: 400_000,
      version: 1
    }
  ]);

  expect(store.snapshot().items.map(item => item.id))
    .toEqual(['e-1']);
  expect(store.snapshot().status).toBe('success');
});
```

Trong triển khai thật, ranh giới bảo mật có thể là **user/tenant/session**, rộng hơn `catalogId`. Khi logout hoặc đổi tài khoản mà vẫn truy cập cùng catalog, cần hành động clear/reset theo **auth scope** và bảo vệ mọi cache API; chỉ so `catalogId` không thể thay thế authorization ở backend.

### 16.2. Parser không được cho DTO lỗi đi vào state

```ts
it('response sai catalog/kiểu dữ liệu được chuyển thành error', () => {
  store.setParams(params);
  expectCatalogGet('ghế').flush([
    {
      id: 'p-7',
      catalogId: 'c-someone-else',
      name: 'Không cùng catalog',
      priceVnd: 100,
      version: 1
    }
  ]);

  expect(store.snapshot().status).toBe('error');
  expect(store.snapshot().items).toEqual([]);
  expect(store.snapshot().activeRequestId).toBeNull();
});
```

`CatalogApi.search` dùng `get<unknown>` và `parseCatalogProducts`, nên DTO sai scope bị parser từ chối; Observable phát error, store map thành trạng thái `error`. Nếu không validate runtime và chỉ khai báo `get<ProductDto[]>`, TypeScript vẫn có thể cho code build thành công trong khi state chứa dữ liệu không hợp lệ.

### 16.3. Điều gì xảy ra khi API trả 401/403?

Không nên biến mọi 401/403 thành “không có sản phẩm” hoặc tiếp tục hiển thị cache của user trước. Một ứng dụng thực cần:

1. Phân loại lỗi auth/session ở API/interceptor hoặc domain boundary.
2. Ngăn hiển thị dữ liệu từ phiên không còn hợp lệ.
3. Clear/partition ComponentStore và API cache khi logout/đổi danh tính.
4. Chuyển UI tới bước xác thực lại hoặc hiển thị lỗi quyền truy cập.
5. Không retry 403 vô hạn.

Ví dụ `acceptFailure` cố tình dùng một message chung cho GET để dễ tập trung vào **lifecycle của ComponentStore**. Khi sản xuất, có thể chuyển sang lỗi có `code` plain (ví dụ `'network'|'forbidden'|'server'`) và test từng nhánh.

## 17. Dùng `TestScheduler` để hiểu switchMap, không trộn với test HTTP

Tại sao chỉ bấm refresh/chuyển query mà kết quả B có thể thắng A? `switchMap` nhận một outer stream của các lệnh load:

```text
Command:  -a-b------|
Inner A:    ---A|      (dự định phát, nhưng bị hủy)
Inner B:      ---B|
Output:   ------B---|
```

Một **test thời gian ảo** có thể xác minh riêng logic RxJS; khi đã dùng `HttpTestingController`, không nhất thiết lặp lại tất cả marble test trong integration suite.

### 17.1. Marble test đơn giản

```ts
// catalog.operator.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs';

describe('Latest-only policy', () => {
  it('chỉ phát response B khi B đến trước khi A complete', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      const commands$ = hot('-a-b------|', {
        a: 'a',
        b: 'b'
      });

      const request = (key: string) =>
        cold('---x|', { x: key.toUpperCase() });

      expectObservable(commands$.pipe(
        switchMap(request)
      )).toBe(
        '------b---|',
        { b: 'B' }
      );
    });
  });
});
```

`TestScheduler` kiểm tra **semantics RxJS**; test không chứng minh URL, `HttpClient` cancellation hoặc state cập nhật. `HttpTestingController` kiểm tra tầng request; test ComponentStore kiểm tra state. Hãy chia test theo ranh giới thay vì cố nhồi mọi assertion vào một test E2E.

### 17.2. Khi thêm debounce, cancellation có thể bị trì hoãn

Một live-search thường có `debounceTime(250)`:

```ts
// Minh họa: chỉ emit query mới sau 250ms im lặng.
routeQuery$.pipe(
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(query => api.search({
    ...params, query
  }))
);
```

Trong **250ms chờ debounce** sau khi user đổi từ khóa A sang B, `switchMap` có thể **chưa nhận B**, nên GET A vẫn active và có thể trả. Nếu UX cần **hủy A ngay khi người dùng bắt đầu gõ B**, có thể:

- Dùng một stream cancel theo input raw để hủy A **trước debounce**, rồi chỉ bắt đầu GET B sau debounce.
- Hoặc giữ `draftQuery` riêng; chỉ render items khi `lastLoadedParams.query` khớp draft query đang nhập.
- Hoặc chấp nhận stale-while-revalidate có nhãn rõ.

Khi `debounceTime` xuất hiện trong pipeline, bổ sung test `TestScheduler` hoặc `fakeAsync/tick` kiểm tra đúng thứ tự input/cancel/request. Chỉ thấy `switchMap` trong code không tự động chứng minh A đã bị hủy **ngay lúc người dùng gõ**.

### 17.3. Một chiến lược được phép khác: debounce input, không debounce refresh

Nếu cả query-change và refresh bị gộp chung vào một `debounceTime`, nhấn Refresh có thể bị trì hoãn không cần thiết hoặc bị gộp vào query input kế tiếp. Thiết kế có thể:

1. Debounce **giá trị draft của input** trước khi chuyển thành applied params.
2. Dùng `setParams` khi applied params thật sự thay đổi.
3. Để `refresh()` phát **load command trực tiếp** qua `execute`.

Như vậy filter không gửi GET mỗi phím, còn yêu cầu refresh vẫn có nghĩa **tải lại ngay với params đang áp dụng**.

## 18. Phân biệt GET latest-only và command ghi dữ liệu

Chọn `switchMap` phù hợp cho GET catalog vì request A không còn cần hiển thị khi B đến. Nhưng một `PATCH` hoặc `POST` có thể là **command không được phép mất**:

```text
User click Save A → PATCH A (server có thể đã nhận)
User click Save B → switchMap unsubscribe PATCH A
                           │
                           └─ Client dừng theo dõi A;
                              KHÔNG chứng minh server rollback A.
```

| Nhu cầu nghiệp vụ | Cách điều phối thường phù hợp |
| --- | --- |
| Chỉ cần kết quả query/tab mới nhất | `switchMap` GET. |
| Mọi lệnh Save đều phải được thử theo thứ tự | `concatMap` cùng ACK và revision policy. |
| Nhiều request độc lập theo product ID | `mergeMap`, giới hạn concurrency, keyed result. |
| Chỉ chấp nhận một lần submit khi đang bận | `exhaustMap` nếu được phép bỏ click dư. |

Đừng chọn toán tử chỉ từ HTTP verb, cũng đừng lấy `this.effect` làm bằng chứng lệnh đã server commit. **Effect chỉ quản lý subscription và state transitions ở client**. Backend vẫn cần authorization, revision/ETag, idempotency và protocol xử lý conflict.

### 18.1. Refresh không phải optimistic mutation

`refresh()` chỉ đọc danh sách: nếu GET thất bại, có thể giữ cache cũ và báo lỗi. Nếu người dùng vừa **sửa giá** một sản phẩm, không nên coi refresh là thao tác “đã lưu”; phải có một API mutation flow riêng và invalidate/revalidate cache sau ACK.

### 18.2. Cache cũ và server response mới hơn

Trong hệ thống có entity cache normalized, một GET có thể trả snapshot từ replica cũ dù request mới. Nếu update một entity shared cache lâu dài, guard theo **entity version** riêng với `requestId`. Ví dụ `ProductDto.version` được backend đảm bảo tăng đơn điệu cho cùng product; chỉ upsert nếu incoming version mới hơn. Mẫu một-slot `CatalogStore` đã trình bày request lifecycle, nhưng **không phải một thuật toán đồng bộ entity cache toàn ứng dụng**.

### 18.3. Refresh sau write ACK

Một pipeline thực tế:

```text
PATCH /product/p-7
      │
    ACK success
      │
      ├─ update đúng entity từ response đã xác nhận
      └─ invalidate cache / trigger catalogStore.refresh()
                              │
                              ▼
                     GET query hiện hành
```

Nếu component/store đã bị destroy khi PATCH ACK đến, một owner dài hạn hơn cần quyết định **có invalidate cache ở đâu**. Không gọi method trên store instance đã destroy từ một callback rời rạc; tổ chức mutation owner và read model owner rõ ràng.

## 19. Các lỗi thường gặp khi quản lý params và cancellation

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa/kiểm thử |
| --- | --- | --- |
| Đổi từ “ghế” sang “bàn” rồi UI hiện kết quả “ghế”. | Hai GET subscribe độc lập, response A đến sau. | Một effect `switchMap` cho latest-only; kiểm tra request B hủy A. |
| Cùng URL bị GET hai lần khi mở trang. | `ngOnInit` vừa gọi load, vừa có subscription Router gọi load. | Một owner applied params, `setParams` semantic equality. |
| Router emit object mới nhưng cùng filter vẫn GET. | Dùng `===` với params object. | `sameCatalogParams` và `distinctUntilChanged(comparator)`. |
| Bấm Refresh không tạo request. | Chặn event reload bằng comparator params. | Tách `refresh()` khỏi `setParams`, tăng request ID mới. |
| Refresh trước kết thúc nhưng GET thứ nhất vẫn active. | Gọi API trực tiếp ở method refresh, ngoài effect chung. | Cả refresh và param change đi qua một `execute`/`switchMap`. |
| Bấm Clear nhưng data cũ xuất hiện lại. | Chỉ `patchState` idle; GET active chưa hủy. | Cancel command vào cùng pipeline; test `cancelled`. |
| Sau GET 503, bấm Tải lại không chạy. | `catchError` đặt ngoài khiến effect stream complete. | Catch error trong inner, trả `EMPTY`, test error → retry. |
| API trả DTO sai kiểu nhưng Store vẫn success. | Chỉ dùng TypeScript generic, không parse runtime. | Parser `unknown → ProductDto[]`, test invalid data. |
| Loading quá nhanh không bắt được trong test. | Mock `of(items)` phát đồng bộ. | Dùng `Subject` hoặc HTTP chưa `flush`. |
| Test chỉ assert dữ liệu cuối cùng, không bắt được race. | Không giữ request A active khi phát B. | Test A pending → B → assert A cancelled → flush B. |
| Loading B nhưng UI vẫn hiện kết quả A như của B. | Giữ cache mà không gắn `lastLoadedParams`/stale label. | Tách desired params và source params của items. |
| Đổi catalog hiển thị dữ liệu catalog cũ. | Stale-while-revalidate áp dụng xuyên ranh giới scope. | Clear items/lastLoadedParams khi đổi catalog/tenant. |
| Error 401/403 vẫn hiện dữ liệu user trước. | Không reset/partition cache theo auth scope. | Auth error handling, reset, server authorization. |
| Chuyển route nhưng request vẫn không hủy. | ComponentStore root-scoped, còn sống sau khi component destroy. | Kiểm tra nơi provide store; thử fixture destroy. |
| Template unsubscribe nhưng HTTP vẫn chạy. | Selector subscription khác Effect subscription. | Hủy đúng owner store/effect hoặc gửi cancel command. |
| Đổi trang không reset query như mong đợi. | Route và store có hai nguồn state khác nhau. | Applied params từ URL, thay page theo user action có nghĩa. |
| Query mới không hủy GET cũ trong lúc debounce. | `switchMap` chưa nhận giá trị đã debounce. | Kiểm tra raw-input cancellation/UX guard. |
| Hai component cancel GET của nhau. | Cùng inject một ComponentStore root nhưng cần state riêng. | Component-level providers hoặc partition theo owner key. |
| `finalize` báo success cả khi cancel. | Nhầm completion/teardown với HTTP ACK. | Chỉ commit success từ response hợp lệ. |
| Một GET trong cache trả dữ liệu cũ sau Refresh. | Repository replay Observable đã complete, không invalidate/bypass. | Refresh cache policy/TTL/invalidation. |
| Source state bị mutate làm selector không cập nhật. | `sort/splice` trên array trong state. | Copy trước khi sort, update immutable qua updater. |
| Test leak sau nhiều lần navigate. | Subscription router/thủ công không teardown. | `takeUntilDestroyed`, component-scoped store, destroy test. |

### 19.1. Anti-pattern: một `subscribe` trong mỗi click

```ts
// KHÔNG NÊN dùng làm cơ chế tải chính:
refresh(): void {
  this.api.search(this.params).subscribe(items => {
    this.items = items;
  });
}
```

Mỗi click tạo một subscription độc lập, không có một bộ điều phối chung, không clear error đúng owner và dễ bỏ sót teardown. Với ComponentStore, đưa event vào `this.effect` có một chính sách flattening cụ thể; nguồn state được cập nhật bằng `updater`/`patchState`.

### 19.2. Anti-pattern: chặn refresh do `distinctUntilChanged`

```ts
// KHÔNG NÊN coi mọi lần phát params tương đương là vô nghĩa:
reloadClicks$.pipe(
  map(() => currentParams),
  distinctUntilChanged(sameCatalogParams),
  switchMap(params => api.search(params))
);
```

Nếu `currentParams` không đổi, click refresh thứ hai **bị bỏ** vì comparator. `distinctUntilChanged` phù hợp với **stream thay đổi applied params**, nhưng không phù hợp nếu stream còn diễn tả **ý định phải tải lại**.

### 19.3. Anti-pattern: chỉ bảo vệ response, quên cancel

```ts
// Phác thảo chưa đủ:
api.search(params).subscribe(items => {
  if (requestId === activeRequestId) {
    updateItems(items);
  }
});
```

Guard ID có thể giữ state đúng, nhưng mọi request cũ vẫn **được subscribe và tiêu tốn tài nguyên** nếu không có teardown. Với GET latest-only, dùng cả một pipeline `switchMap` và key guard khi cần; không chọn một trong hai chỉ vì test happy path pass.

## 20. Ma trận kiểm thử tối thiểu

| Nhóm | Kịch bản | Assertion quan trọng |
| --- | --- | --- |
| Init | ComponentStore mới | `idle`, params null, không GET. |
| Param validation | Page 0, pageSize 1000, catalogId rỗng | Không tạo GET, state không bị thay sai. |
| Normalize | Query có khoảng trắng đầu/cuối | GET dùng query đã trim. |
| Equality | Cùng semantic params khác object | Không thêm request. |
| First load | Params hợp lệ mới | `loading` rồi `success`, đúng URL. |
| Refresh | Params không đổi | **GET mới vẫn được gửi**. |
| Refresh pending | GET A đang chạy, bấm refresh | A cancelled, B active. |
| Query change | GET A pending, đổi query B | A cancelled, B quyết định items. |
| Page change | GET page1 pending, đổi page2 | Page1 cancelled, page2 dùng đúng query params. |
| Clear | GET pending, clear | Request cancelled; state idle/rỗng. |
| Error | HTTP 503 | `error`, error message, activeRequestId null. |
| Recovery | Refresh sau 503 | Outer effect vẫn nhận request mới. |
| Stale view | Query B loading, còn items A | `isShowingPrevious` true. |
| Scope change | Đổi catalog | Cache cũ được xóa trước GET. |
| DTO invalid | Sai catalog, id trùng, giá sai kiểu | Không commit dữ liệu sai. |
| Router mapper | Page/sort invalid | Default policy rõ; params typed. |
| Teardown | Component destroy khi GET active | `TestRequest.cancelled===true`. |
| Isolation | Hai components có stores riêng | A đổi query không cancel GET của B. |
| Async timing | Debounce và input nhanh | TestScheduler/fake clock xác minh cancel policy. |
| Backend safety | Mutation + refresh | Server ACK/revision/authorization riêng. |

### 20.1. Các cấp kiểm thử nên bổ sung cho dự án thật

**Pure helpers:** `normalizeCatalogParams`, `sameCatalogParams`, `parseCatalogProducts` không cần Angular DI. Chúng là nơi thích hợp để bao phủ dữ liệu biên.

**ComponentStore + mock API:** kiểm tra updater/effect logic với `Subject` và error, khi không cần biết URL.

**ComponentStore + HttpTestingController:** kiểm tra request count, query params, cancellation, status và retry trong cùng pipeline.

**Component fixture + DI:** kiểm tra ComponentStore có owner nào, destroy request và hai instance có state độc lập.

**Router integration:** kiểm tra query param, navigation, reuse component khi `catalogId` thay đổi. Không cần dựng router thật cho phép kiểm tra đơn giản `sameCatalogParams`.

**Backend/API contract:** kiểm tra authorization, TTL/cache, version, POST/PATCH và dữ liệu stale đa thiết bị; `HttpTestingController` không phải server thật.

## 21. Bài tập thực hành

Hãy tự giải trước khi mở phần đáp án ở mục 22. Các bài tập dựa trên `CatalogParams`, `CatalogStore` và API mẫu đã định nghĩa trong các mục 3–7.

### Bài 1 — Nhận diện nguồn sự thật

Một component lưu `querySignal`, Router lưu `q`, form có `valueChanges`, còn ComponentStore có `params.query`. Mỗi nguồn đều tự điều khiển HTTP. Hãy đề xuất một mô hình **draft params → applied params → load command → response state** không sinh vòng phản hồi.

### Bài 2 — Equality của object

Cho:

```ts
const a = {
  catalogId: 'c-furniture',
  query: 'ghế',
  page: 1,
  pageSize: 20,
  sort: 'name' as const
};
const b = { ...a };
```

Vì sao `a===b` là false nhưng `setParams(b)` không nên tạo GET nếu trước đó đã `setParams(a)`? Viết comparator phù hợp.

### Bài 3 — Normalize ở ranh giới Router

URL chứa `?q=%20ghế%20&page=-2&pageSize=999&sort=unknown`. Hãy xác định kết quả của `paramsFromRoute` và `normalizeCatalogParams` khi `catalogId='c-furniture'`. Giải thích vì sao code chấp nhận default với page/sort nhưng từ chối catalog ID rỗng.

### Bài 4 — Refresh không đổi params

Sau GET query `'ghế'` thành công, người dùng bấm Refresh hai lần nhanh, lần thứ hai đến khi lần đầu chưa hoàn thành. Có bao nhiêu GET mới được tạo? GET nào bị hủy? Vì sao `distinctUntilChanged(sameCatalogParams)` không được phép chặn cả hai?

### Bài 5 — Đổi query trong lúc GET đang chờ

GET A cho query `'ghế'` đang chờ. User chuyển sang query `'bàn'`; GET B trả trước A. Vẽ trace status, requestId, cancellation và items sau B success. Nếu một nguồn khác dispatch kết quả A sau đó, guard nào cần kiểm tra?

### Bài 6 — Đổi trang đúng nguồn

State đang có query `'bàn'`, page 3, pageSize 20. User đổi query thành `'ghế'`. Method `changeQuery` của bài tạo page mấy? Khi user bấm Trang tiếp theo sau đó, params page mấy? Nếu Router làm applied source, nên cập nhật page ở đâu?

### Bài 7 — Clear không phải patchState idle

Vì sao code chỉ gọi `this.setState(initialCatalogState)` khi GET active chưa bảo đảm request được hủy? Thiết kế một cancel command qua **cùng pipeline `switchMap`** rồi reset state.

### Bài 8 — Error isolation

Một Effect bắt lỗi ngoài `switchMap` và trả `EMPTY`. GET đầu trả 503. Điều gì có thể xảy ra với lệnh Refresh tiếp theo? Viết vị trí `catchError` đúng để lần sau vẫn tạo GET.

### Bài 9 — Loading được test như thế nào?

Nếu API spy trả `of(items)`, vì sao ngay sau `setParams` có thể đã là `success`? Hãy viết test dùng `Subject` hoặc `HttpTestingController` để quan sát riêng `loading` rồi `success`.

### Bài 10 — Stale-while-revalidate

`items` hiện thuộc query A, `lastLoadedParams=A`. User chọn B rồi B vẫn loading. Trong state mẫu, `params`, `items`, `lastLoadedParams` và `isShowingPrevious` là gì? Nếu B trả 503, UI cần nói gì để người dùng không lầm cache A là kết quả B?

### Bài 11 — Đổi scope catalog

User đang thấy sản phẩm catalog A. Chuyển sang catalog B khi component vẫn được reuse. Trong code mẫu, `items` và `lastLoadedParams` phải được xử lý thế nào trước GET B? Nếu catalog chỉ là một phần của tenant scope thì còn phải làm gì?

### Bài 12 — Test HTTP bị hủy

Viết test dùng `HttpTestingController`: giữ GET A chưa flush, gọi `setParams(B)`, assert `oldGet.cancelled`, flush B và kiểm tra items B. Vì sao không flush A sau cancel? Việc request cancelled chứng minh điều gì, không chứng minh điều gì?

### Bài 13 — Test lifecycle injector

Một component có `providers:[CatalogStore]`, GET đang active. Gọi `fixture.destroy()`. Expected `TestRequest.cancelled` là gì? Nếu thay bằng root-scoped store và chỉ hủy component, có thể tiếp tục yêu cầu GET không?

### Bài 14 — Hai host độc lập

Tạo hai component instances, mỗi instance có `CatalogStore` riêng. A tìm “ghế”, B tìm “bàn”, B trả trước A. Làm sao test chứng minh dữ liệu của A/B không trộn và request của A không bị hủy khi B thay query?

### Bài 15 — DTO không hợp lệ

API trả `priceVnd=-10` hoặc `catalogId` khác params. `http.get<ProductDto[]>` có tự reject không? Test `parseCatalogProducts` và integration test cần assert điều gì về status/items?

### Bài 16 — Debounce trì hoãn cancel

Người dùng đổi draft query A thành B, nhưng pipeline có `debounceTime(250)` trước `switchMap`. Sau 100ms, GET A có chắc đã bị hủy? Đề xuất một chính sách nếu UX cần hủy A ngay khi input B thay đổi.

### Bài 17 — Cùng params nhưng cache trả dữ liệu cũ

Một repository lưu GET bằng `shareReplay(1)` và không có TTL/invalidation. Khi gọi `refresh()`, nó có chắc gửi HTTP mới không? Thiết kế thêm cơ chế nào để Refresh thực sự revalidate với server?

### Bài 18 — Đừng dùng switchMap vô điều kiện cho PATCH

Một developer copy `switchMap` của search effect sang lưu hồ sơ. User bấm Save hai lần; cả hai lệnh đều bắt buộc xử lý. Điều gì có thể sai khi request thứ hai đến? Hãy chọn policy khác và giải thích vai trò backend ACK/revision.

### Bài 19 — Test theo chuỗi

Từ initial state, thực hiện `setParams('ghế')` → `setParams('ghế')` lặp → `changeQuery('bàn')` → GET B success → `changePage(2)` → `refresh()` → GET error → `refresh()` → success → `clear()`. Ghi ít nhất tám assertion **ngay sau từng bước**.

### Bài 20 — Review chính sách và owner

Một màn hình có ComponentStore root-scoped, một subscription `route.queryParamMap` ở component không dùng `takeUntilDestroyed`, GET qua `switchMap` và một POST phải tiếp tục sau route leave. Hãy chỉ ra ít nhất ba vấn đề owner/lifecycle và đề xuất cách tách trách nhiệm read và write.

## 22. Đáp án và hướng dẫn tự đối chiếu

<details>
<summary>Mở gợi ý đáp án cho 20 bài thực hành</summary>

**Bài 1.** Dùng **form/local Signal** giữ draft đang gõ; khi Apply, cập nhật **URL** thành applied params. Component đọc `route.paramMap/queryParamMap`, parse thành `CatalogParams` rồi `store.setParams`. `CatalogStore` sở hữu `status/items/error` và một effect GET. Nút Refresh gọi `store.refresh()`, không sửa URL. Khi đồng bộ form từ route, tránh phát ngược `valueChanges` không kiểm soát (có thể dùng `emitEvent:false` tùy framework form API).

**Bài 2.** `a===b` là false vì hai object khác reference. `sameCatalogParams(a,b)` so riêng `catalogId/query/page/pageSize/sort` trả true, nên `setParams(b)` không load lại. Đây là **dedup của thay đổi tham số**, khác refresh.

**Bài 3.** `paramsFromRoute` trả query `' ghế '` (khoảng trắng theo URL), page=1, pageSize=20, sort='name', catalogId='c-furniture'. `normalizeCatalogParams` trim query thành `'ghế'`. Code đặt default cho các query params sai để URL vẫn dùng được, nhưng catalogId rỗng không xác định được resource cần tải nên `setParams` từ chối.

**Bài 4.** Nếu bắt đầu từ success, mỗi lần `refresh()` tạo một requestId/GET mới. Khi Refresh thứ hai đến lúc GET của Refresh thứ nhất chưa complete, `switchMap` unsubscribe GET thứ nhất; **GET của Refresh thứ hai** còn active. `distinctUntilChanged` trên params không được chặn Refresh vì event diễn tả **load lại**, không phải **giá trị mới**.

**Bài 5.** A: `loading(r1,ghế)`. B: `loading(r2,bàn)`, r1 bị unsubscribe. B success: `items=itemsB`, `status=success`, active ID null. Nếu có event kết quả A từ một nguồn khác, reducer/updater phải kiểm tra `requestId=r1` không còn active và `params` hiện không khớp A, nên bỏ.

**Bài 6.** `changeQuery('ghế')` gọi `setParams({...current,query:'ghế',page:1})`, nên page=1. Sau một lần Trang tiếp theo, page=2. Với URL làm applied source, component điều hướng sửa `queryParams.page`; subscription Router chuyển thành `setParams`. Không nên vừa chỉnh URL vừa gọi `store.changePage` trùng cho cùng một thao tác.

**Bài 7.** `setState` chỉ thay source state; nó **không tự động unsubscribe inner** do effect khác vẫn đang giữ. Gọi `execute({kind:'cancel'})` vào **cùng outer `switchMap`** trước khi reset state. Test GET chưa flush → clear → `request.cancelled===true` và state idle.

**Bài 8.** `catchError` ngoài thay luồng outer bằng `EMPTY` và có thể complete Effect, làm lệnh sau không được nhận. Đặt `catchError` **trong `api.search(...).pipe(...)`**, cập nhật lỗi qua updater và trả `EMPTY` chỉ cho inner; test Refresh sau 503 vẫn tạo GET mới.

**Bài 9.** `of(items)` phát đồng bộ nên store có thể chuyển loading→success trong một call stack. Giữ response bằng `Subject` hoặc không `flush` request trong `HttpTestingController`; assert loading trước `next/flush`, success sau đó.

**Bài 10.** Khi B loading: `params=B`, `items=items(A)`, `lastLoadedParams=A`, `isShowingPrevious=true` nếu cùng catalog. Nếu GET B 503, `status=error`, `items` vẫn là cache A và UI phải nói “Không tải được kết quả B; dữ liệu bên dưới thuộc truy vấn trước” hoặc ẩn items A theo policy. Không gắn nhãn items A là kết quả B.

**Bài 11.** Với `catalogId` đổi, `startLoad` xóa `items=[]`, `lastLoadedParams=null` trước khi gửi GET, dù trong cùng component instance. Nếu khác user/tenant nhưng catalogId trùng, vẫn cần clear/partition cache theo auth scope và backend authorization; chỉ dựa vào catalogId là chưa đủ.

**Bài 12.** `oldGet=http.expectOne(GET A)`; `setParams(B)`; `expect(oldGet.cancelled).toBeTrue()`; bắt GET B rồi `flush(itemsB)`; assert state B. Không flush request đã canceled trong HTTP testing backend. `cancelled` xác nhận client unsubscribe, **không** chứng minh server chưa nhận request.

**Bài 13.** Với component-scoped store, `fixture.destroy()` kích hoạt owner cleanup nên GET chưa xong bị cancel. Root-scoped store không chết chỉ vì component destroy; GET có thể tiếp tục. Kiểm tra **injector sở hữu store** trong test, không chỉ reference/component UI.

**Bài 14.** Hai host có `providers:[CatalogStore]`, lấy store bằng `fixture.debugElement.injector.get(CatalogStore)`, assert `a!==b`. Dispatch query khác nhau và bắt hai GET; flush B trước A; assert state A chỉ có itemsA và state B chỉ có itemsB. Một store không nhận cancel command chỉ vì store khác đổi query.

**Bài 15.** `HttpClient.get<ProductDto[]>` không runtime validate. Parser từ `unknown` phải từ chối `priceVnd<0` và catalogId sai; test pure `expect(()=>parseCatalogProducts(raw,id)).toThrow()`. Integration test phải thấy `status='error'` và không commit items sai.

**Bài 16.** Chưa chắc. `debounceTime(250)` chưa phát B sau 100ms, nên inner GET A có thể vẫn active. Nếu cần cancel ngay, dùng raw-input cancellation trigger riêng để hủy A trước debounce hoặc tạm ẩn dữ liệu A theo draft query; test scheduler kiểm soát mốc 100/250ms.

**Bài 17.** Không chắc. Repository dùng `shareReplay(1)` có thể phát lại kết quả HTTP đã complete thay vì gửi network. Cần cơ chế `invalidate(queryKey)`, `bypassCache` hoặc revalidation/TTL, rồi test request mới được tạo khi user bấm Refresh.

**Bài 18.** `switchMap` unsubscribe PATCH A khi B đến, nhưng server có thể đã commit A; client có thể bỏ ACK hoặc không biết kết quả. Nếu cả hai Save phải xử lý, cân nhắc `concatMap`/queue theo entity; backend cần revision/If-Match, ACK và idempotency nếu retry.

**Bài 19.** Assertions nên gồm: initial idle/không GET; first setParams tạo GET; repeated setParams không tạo GET; changeQuery hủy request A; GET B success set items B; changePage tạo GET mới đúng page; Refresh hủy page GET đang active; 503 chuyển error và giữ cache theo policy; Refresh tiếp tục hoạt động/clear error; success mới thay items; clear hủy active và reset idle. Kiểm tra **ngay từng transition**, không chỉ state sau clear.

**Bài 20.** Vấn đề: root ComponentStore có lifecycle dài hơn màn hình nên GET có thể tiếp tục ngoài ý muốn; route subscription không dùng `takeUntilDestroyed` có thể leak/dispatch sau destroy; POST là command phải xử lý đủ nên không được tùy tiện hủy khi route leave; một owner trộn GET và POST dễ nhầm concurrency policy. Cách tách: component-scoped read ComponentStore cho query + GET; route subscription cleanup theo DestroyRef; mutation service/facade có scope dài hơn, ACK/idempotency/version và refresh/invalidate read cache sau success.

</details>

## 23. Checklist review ComponentStore quản lý params và refresh

1. **Scope:** Store được provide ở component, route hay root? Request có cần tiếp tục khi view đóng không?
2. **Input:** Params đã có kiểu và normalize trước khi gửi HTTP? Catalog ID, page, pageSize, sort, query có hợp lệ?
3. **Equality:** `setParams` so nội dung, tránh request trùng khi Router emit object mới?
4. **Refresh:** Có command riêng tạo GET mới khi params không đổi? Không bị `distinctUntilChanged` chặn?
5. **Một owner:** Các event đổi params, đổi trang, refresh, clear có cùng đi qua pipeline GET thống nhất không?
6. **Cancellation:** GET trước được `switchMap` unsubscribe khi request mới đến? Test đã giữ request cũ pending chưa?
7. **Reset:** `clear` có phát cancel trước khi reset? HTTP chưa complete có còn ghi data cũ sau clear không?
8. **Response guard:** Success/failure có khớp request ID và params hiện hành? Có xử lý nguồn kết quả muộn ngoài pipeline không?
9. **Error isolation:** `catchError` nằm trong inner, GET sau lỗi vẫn chạy? Error message có được xóa khi bắt đầu tải mới?
10. **Load state:** `loading/success/error/idle` có nhất quán với `activeRequestId` không?
11. **Cache UX:** Khi giữ items cũ, có `lastLoadedParams`/stale label? Khi đổi catalog/tenant có xóa dữ liệu không còn thuộc scope?
12. **Data validation:** HTTP response đã parse DTO runtime trước khi cập nhật state? Có kiểm tra catalog scope?
13. **Router:** URL là applied source hay form là source? Có tránh điều hướng lặp và subscription trùng? Có theo dõi path param khi component reuse?
14. **Destroy:** Test `fixture.destroy()` có hủy subscription do store sở hữu; selector unsubscribe có bị nhầm với Effect teardown?
15. **Test HTTP:** Có assertions request count, query params, `cancelled`, 503/retry và `verify` không?
16. **Time:** Nếu debounce input, có test mốc thời gian trước/sau debounce để bảo vệ cancel policy?
17. **Writes:** POST/PATCH có được tách khỏi GET latest-only, có ACK, revision và idempotency khi cần?
18. **Backend:** Test client không được dùng làm bằng chứng server rollback/authorization/cache coherence.

## 24. Tổng kết

**Quản lý tham số, tải lại và hủy yêu cầu cũ** trong NgRx ComponentStore là bài toán về **ngữ nghĩa sự kiện và ownership**, không chỉ là chọn một HTTP method. `setParams` thể hiện **tham số đã đổi** và có thể dedupe theo semantic equality; `refresh` thể hiện **yêu cầu tải lại dù tham số giống hệt**; `clear` thể hiện **hủy active request và reset state**; destroy kết thúc **vòng đời instance** khi injector owner được hủy.

Một `ComponentStore` có `updater` kiểm tra `activeRequestId` và `this.effect` dùng `switchMap` cho toàn bộ GET sẽ tránh việc response cũ ghi đè query mới, đồng thời hủy subscription không còn cần thiết. `catchError` trong inner giữ pipeline sống qua lỗi; `lastLoadedParams` giúp UI phân biệt cache cũ với kết quả query hiện hành; Router có một applied-params source rõ và cleanup theo `DestroyRef`. Kết hợp Jasmine/`TestBed`, `HttpTestingController`, `TestScheduler` và test chuỗi chuyển đổi giúp ứng dụng Angular vừa phản ứng nhanh vừa xử lý đúng refresh, cancellation, scope và lifecycle — mà không nhầm unsubscribe ở client với việc server đã hay chưa thực hiện một tác vụ.
