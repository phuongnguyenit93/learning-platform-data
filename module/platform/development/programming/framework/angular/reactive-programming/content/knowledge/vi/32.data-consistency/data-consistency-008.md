# Đồng bộ state với URL hoặc storage mà không tạo nhiều nguồn sự thật

Một người dùng mở đường dẫn `/catalog?q=angular&page=2&sort=price`. Giao diện hiển thị bộ lọc **angular**, trang **2**, sắp xếp theo **giá**. Họ sửa từ khóa trong ô nhập thành **rxjs** nhưng chưa nhấn **Tìm**. Sau khi nhấn Tìm, URL đổi thành `/catalog?q=rxjs`, danh sách mới được tải. Khi người dùng nhấn **Back**, URL trở về truy vấn angular và màn hình phải quay lại đúng bộ lọc/trang/sắp xếp trước đó.

Đồng thời, người dùng chọn giao diện **dark** và mật độ hiển thị **compact**. Hai tùy chọn này không cần xuất hiện trong URL chia sẻ; chúng cần được nhớ sau khi reload trang. Nếu một tab khác đổi theme, tab hiện tại có thể cập nhật tùy chọn mà không tạo vòng “đọc storage → ghi storage → đọc lại storage” liên tục.

Sai lầm phổ biến là để **cả URL, Signal/NgRx Store và localStorage** đều là nơi có thể ghi cùng một dữ kiện. Khi chúng không thống nhất, hệ thống phải đoán “giá trị nào mới nhất?”, đặc biệt sau Back/Forward, refresh, login/logout, SSR hydration hoặc khi hai tab cùng sửa. Bài học này thiết kế **mỗi dữ kiện có đúng một chủ sở hữu canonical (nguồn sự thật)**; những nơi khác chỉ là **projection, draft chưa commit hoặc bản sao lưu bền** với chiều đồng bộ rõ ràng.

Bài thuộc chương **Nhất quán dữ liệu** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm là **đồng bộ state với URL hoặc storage mà không tạo nhiều nguồn sự thật**, có ví dụ Angular Router, reactive forms, RxJS, Signals, ý tưởng áp dụng cho SignalStore/NgRx Store và kiểm thử.

> **Giả định:** ví dụ dùng Angular standalone, Angular Router, Reactive Forms, RxJS và Signals hiện đại. Hệ thống catalog, tài khoản, giá VND, timestamps và phiên đăng nhập trong bài là **dữ liệu mô phỏng**, không phải dịch vụ thực. Không cần đọc source code khác để thực hành. Các import/feature có thể cần điều chỉnh theo Angular/NgRx version thực cài. `SPECIAL_NOTE` của bài không có yêu cầu bổ sung.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại dữ kiện nào nên có **URL là nguồn chuẩn**, dữ kiện nào thuộc **state tại component/route/root**, dữ kiện nào chỉ cần **storage bền vững**.
2. Giải thích vì sao `ActivatedRoute.snapshot` không đủ để đồng bộ với Back/Forward khi component được tái sử dụng.
3. Viết codec thuần `decodeQuery/encodeQuery` có default, normalize, validation, round-trip và giới hạn dữ liệu từ URL.
4. Tách **draft trong FormControl** khỏi **truy vấn đã commit trong URL**; việc người dùng gõ chữ không mặc nhiên sửa lịch sử điều hướng.
5. Viết `router.navigate` chỉ khi có intent, phân biệt `replaceUrl` và tạo entry lịch sử mới, hiểu tác động của `queryParamsHandling`.
6. Xây luồng `route.queryParamMap → decode → distinctUntilChanged → switchMap(HTTP) → template`, tránh stale response và biết nguồn nào bị hủy.
7. Kết hợp auth/session để logout/đổi tenant cắt GET cũ, không dùng URL để xác thực quyền.
8. Biết khi cần **requestId/queryKey/scope/generation guard** bên cạnh `switchMap`.
9. Lưu preference bằng **one-way persistence**: thao tác cập nhật state trước, ghi localStorage sau; đọc storage lúc hydrate không làm write-back.
10. Hiểu SSR, browser-only APIs, `afterNextRender`, lỗi quota/security, schema version và storage event giữa tab.
11. Giải thích giới hạn nhất quán giữa nhiều tab: `storage` không phải cơ sở dữ liệu transaction, clock timestamp không tự bảo đảm ordering.
12. Áp dụng nguyên tắc này vào NgRx Store, SignalStore và service Signals mà không nhân bản writable source.
13. Kiểm thử URL codec, Back/Forward, cancellation, hydration, storage ngoại lai, logout và chống vòng feedback.
14. Đọc timeline tình huống và dự đoán state/UI ở mỗi mốc.

## 2. Định nghĩa canonical owner, projection, draft và persisted copy

Trong bài, **nguồn sự thật** là nơi quyết định **giá trị được xem là đã commit** khi nhiều nguồn cùng thay đổi. Ta phân biệt bốn vai trò.

| Vai trò | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Canonical owner** | Nơi giá trị hiện hành được quyết định | Router URL cho `q/page/sort`; PreferenceService cho theme/density |
| **Projection** | Giá trị dẫn xuất chỉ đọc, tính từ owner | `toSignal(route.queryParamMap)`, `computed(isDark)`, selector screen VM |
| **Draft** | Giá trị người dùng đang soạn, chưa cam kết | `FormControl('rxjs')` khi URL vẫn là `q=angular` |
| **Persisted copy** | Bản chụp phục hồi sau reload; có thể cũ | `localStorage['app:preferences:v2']` |

Một FormControl dùng để sửa một truy vấn **không** tự trở thành nguồn thứ hai nếu hợp đồng là: “giá trị form chỉ là **draft**; khi nhấn Tìm mới điều hướng để commit”. Một Signal bắt nguồn từ Router cũng **không** phải nguồn thứ hai nếu component **không sửa trực tiếp Signal đó** mà chỉ đọc projection.

### 2.1. Ma trận phân quyền ghi

| Dữ liệu | Canonical owner | Ai được phát intent? | Projection/bản sao | Quy tắc |
| --- | --- | --- | --- | --- |
| `q`, `page`, `sort` có thể bookmark | **URL / Angular Router** | Form submit, click sort, pagination, browser Back/Forward, deep link | `queryParamMap`, readonly Signal/selector | Không cập nhật độc lập một writable `filters` khác |
| Text đang nhập trước submit | **FormControl local** | Input người dùng | Giá trị field trên template | Khi submit → điều hướng; khi URL đổi → reset draft theo URL |
| Kết quả API catalog | Request/view owner hoặc query cache có scope | URL/query + session làm input cho HTTP | View model; tùy cache chia sẻ | Bỏ response của query/session cũ |
| Theme/density | **PreferenceService/SignalStore/NgRx Store** | Nút chọn preference, command từ tab khác đã validate | CSS classes, DOM, localStorage | Storage là bản sao bền, không phải một writable source cạnh tranh |
| Auth/session/tenant | **Auth coordinator đáng tin** | Login/logout/tenant switch đã xác thực | Readonly session Signal, selector, API context | URL/storage không cấp quyền |
| Giá/tồn kho chính thức | **Backend** | Server transaction/query | HTTP response/cache ở client | Client không xác nhận giá/stock cuối |

**Đừng nhầm owner frontend với backend authority.** URL có thể là canonical cho **lựa chọn tìm kiếm**, nhưng không phải nguồn sự thật cho **quyền truy cập dữ liệu**. User có thể sửa `?tenant=abc` bằng tay; backend vẫn phải kiểm tra authz ở mỗi request.

### 2.2. Đồ thị đồng bộ một chiều

```mermaid
flowchart LR
  INPUT["Ô nhập (draft)"] -->|Submit / Sort / Page intent| NAV["Router.navigate"]
  BACK["Back / Forward / Deep link"] --> URL["URL: q, page, sort"]
  NAV --> URL
  URL --> PARSE["decodeQuery (thuần)"]
  PARSE --> FILTER["Readonly filters Signal"]
  PARSE --> HTTP["switchMap GET + Session"]
  HTTP --> VM["Readonly view model"]
  VM --> VIEW["Angular template"]
  FILTER --> VIEW

  CLICK["Chọn theme / density"] --> COMMAND["Preference method"]
  EXT["storage event tab khác"] -->|Validate, accept| COMMAND
  COMMAND --> PREF["Preference owner Signal"]
  PREF --> CSS["CSS / UI"]
  COMMAND -->|Persist, không tự read-back| LS["localStorage"]
  LS -. "Hydrate một lần (read-only)" .-> PREF
```

Trong sơ đồ, URL **không** phải “được đồng bộ hai chiều với writable Signal”. Signal ở phía URL là **đầu ra chỉ đọc**; user intent điều hướng qua Router. Storage **không** phải nguồn phát event liên tục trong cùng tab: sự kiện `storage` chủ yếu báo thay đổi của document khác có cùng storage area, và cần policy nhận dữ liệu ngoài.

## 3. Tình huống xuyên suốt và bộ dữ kiện

Một trang `/catalog` có trường tìm kiếm `q`, số trang `page` và kiểu sắp xếp `sort`. Tài khoản hiện tại ban đầu là **ACCOUNT-A/TENANT-1**, phiên `generation=3`. Backend trong demo trả dữ liệu:

| ID | Tên sản phẩm | Giá (VND) | Tồn kho | Query |
| --- | --- | ---: | ---: | --- |
| P-102 | Angular Performance | 240.000 | 4 | `angular`, trang 2, sort price |
| P-201 | RxJS Operators | 190.000 | 6 | `rxjs`, trang 1, sort name |
| P-202 | RxJS Streams | 230.000 | 2 | `rxjs`, trang 1, sort name |

Giá và tồn kho chỉ là **snapshot cho UI**, không phải báo giá thanh toán. Có hai tập dữ liệu độc lập:

- **URL** ban đầu: `/catalog?q=angular&page=2&sort=price`.
- **Storage** ban đầu: `{"schemaVersion":2,"value":{"theme":"dark","density":"compact"}}`.

Tại một thời điểm sau, user chuyển query sang `rxjs`; GET B trả P-201/P-202 trước GET A. Khi nhấn Back, URL quay lại angular, không được giữ view rxjs dưới URL angular. Khi logout, trạng thái auth chuyển sang `signedOut` và không được cho một response thuộc session A ghi vào vùng dữ liệu của session mới.

### 3.1. Hai câu hỏi nhất quán khác nhau

**Nhất quán UI với URL:** Khi URL đã commit là `?q=rxjs`, input draft nên hiển thị `rxjs` (trừ khi người dùng đang sửa bản nháp mới), trạng thái tải phải thuộc query rxjs và kết quả không được là angular cũ.

**Nhất quán UI với preference:** Khi người dùng đổi theme từ dark sang light, CSS phải đọc từ preference owner. Ghi localStorage có thể thất bại (ví dụ storage bị chặn), nhưng điều đó không tự làm UI “quay lại dark” nếu hợp đồng ưu tiên state đang chạy. Có thể báo “chưa lưu được” để user biết lần reload sau có thể mất lựa chọn.

## 4. Mã hóa URL bằng codec thuần và có giới hạn

Coi query params như **input từ bên ngoài**, không tin rằng dữ liệu luôn đúng vì do Router tạo. User có thể gõ trực tiếp `?page=-4&sort=drop-table&q=...`; deep links cũ có thể chứa trường sai.

### 4.1. Model canonical

```ts
// catalog-url.model.ts
import { ParamMap, Params } from '@angular/router';

export type CatalogSort = 'name' | 'price';

export interface CatalogQuery {
  readonly q: string;
  readonly page: number;
  readonly sort: CatalogSort;
}

export const DEFAULT_QUERY: CatalogQuery = {
  q: '',
  page: 1,
  sort: 'name'
};

const MAX_PAGE = 100;
const MAX_QUERY_LENGTH = 80;

export function normalizeSearchText(raw: string): string {
  return raw
    .trim()
    .replace(/\s+/g, ' ')
    .slice(0, MAX_QUERY_LENGTH)
    .toLocaleLowerCase('vi');
}

export function normalizeCatalogQuery(
  query: CatalogQuery
): CatalogQuery {
  const q = normalizeSearchText(query.q);
  const validPage =
    Number.isSafeInteger(query.page) && query.page >= 1
      ? Math.min(query.page, MAX_PAGE)
      : 1;

  return {
    q,
    page: validPage,
    sort: query.sort === 'price' ? 'price' : 'name'
  };
}

export function decodeCatalogQuery(
  params: ParamMap
): CatalogQuery {
  const rawPage = params.get('page') ?? '';

  // Chấp nhận số dương tối đa ba chữ số, không nhận NaN,
  // 0, dấu âm, 1e3 hay khoảng trắng.
  const page = /^[1-9]\d{0,2}$/.test(rawPage)
    ? Math.min(Number(rawPage), MAX_PAGE)
    : DEFAULT_QUERY.page;

  return normalizeCatalogQuery({
    q: params.get('q') ?? '',
    page,
    sort: params.get('sort') === 'price'
      ? 'price'
      : 'name'
  });
}

export function encodeCatalogQuery(
  query: CatalogQuery
): Params {
  const safe = normalizeCatalogQuery(query);

  // Giá trị null sẽ không được thêm vào URL mới.
  // Không chứa state runtime như loading/error/rows.
  return {
    q: safe.q || null,
    page: safe.page === 1 ? null : safe.page,
    sort: safe.sort === 'name' ? null : safe.sort
  };
}

export function sameCatalogQuery(
  a: CatalogQuery,
  b: CatalogQuery
): boolean {
  return a.q === b.q &&
    a.page === b.page &&
    a.sort === b.sort;
}

export function catalogQueryKey(query: CatalogQuery): string {
  const safe = normalizeCatalogQuery(query);
  // Key phục vụ so sánh client, KHÔNG làm auth token.
  return JSON.stringify([safe.q, safe.page, safe.sort]);
}
```

**Vì sao `decode` và `encode` là hàm thuần?** Cùng `ParamMap` luôn tạo cùng `CatalogQuery`; cùng query tạo cùng object param logic. Không gọi HTTP/Router bên trong codec. Dễ viết unit test cho các URL không hợp lệ, default và round-trip.

### 4.2. Luật chuẩn hóa và giới hạn

- `?q=%20Angular%20%20Signals%20` trở thành `q='angular signals'` khi decode.
- Thiếu `page`, `page=0`, `page=-1`, `page=1e3` → trang 1.
- `page=999` được giới hạn thành trang 100; giới hạn phải khớp backend và UX.
- `sort=price` → price, giá trị khác → name.
- `encode` bỏ các default để URL gọn: `{q:'rxjs',page:1,sort:'name'}` → `?q=rxjs`.
- `q` bị giới hạn 80 ký tự để giảm input vô lý; backend vẫn phải validate/paginate/rate-limit.

**Lưu ý Unicode:** `String.slice(0,80)` giới hạn theo UTF-16 code units, không phải số grapheme. Với yêu cầu xử lý emoji/tên đa ngôn ngữ chính xác, chọn codec giới hạn theo code point/grapheme hoặc giới hạn byte theo contract backend. Bài dùng giới hạn đơn giản cho query.

### 4.3. Không nói “round-trip” một cách mơ hồ

Định luật cần test là **giữ nguyên giá trị canonical**, không phải giữ nguyên chuỗi URL thô:

```text
decode(encode(query)) = normalize(query)
encode(decode(noncanonicalParams)) = canonicalParams
```

Ví dụ `?sort=name&page=1&q=RxJS%20` có thể normalize thành `?q=rxjs`. Hai chuỗi khác nhau nhưng **cùng một ý định tìm kiếm**; chính sách canonicalize URL có thể dùng `replaceUrl:true` để bỏ default, nhưng không cần tự động điều hướng trong mọi lần render.

## 5. Phân biệt “URL đã commit” và “form đang soạn”

Khi người dùng mới gõ “rxjs” mà chưa nhấn Tìm, không nên tự động sửa URL nếu UX định nghĩa **submit để commit**. Một form draft là nguồn chủ sở hữu **nội dung chưa submit**, còn Router là nguồn chủ sở hữu **nội dung đã submit**.

```text
URL = ?q=angular&page=2&sort=price
draft FormControl = "rxjs"
GET đang hiện hành = angular/page2/price
       ↓ user nhấn Tìm
router.navigate({q:'rxjs',page:1,sort:'name'})
       ↓ navigation thành công
URL = ?q=rxjs
route.queryParamMap phát → GET rxjs, input phản chiếu rxjs
```

Không tạo hai writable values `filterSignal` và `routerQuery` rồi đặt hai Angular `effect` đồng bộ qua lại. Chúng có thể phản hồi nhau, cùng tạo HTTP/cập nhật lịch sử, hoặc một pending debounce ghi đè điều hướng Back.

### 5.1. Cách đọc URL khi Angular tái sử dụng component

```ts
// KHÔNG đủ khi component được reuse và URL query thay đổi.
const once = route.snapshot.queryParamMap.get('q');

// ĐÚNG khi muốn theo các navigation trong cùng component.
const query$ = route.queryParamMap.pipe(
  map(decodeCatalogQuery),
  distinctUntilChanged(sameCatalogQuery)
);
```

`ActivatedRoute.snapshot` hữu ích để lấy **giá trị ban đầu** cho `toSignal(...,{initialValue})`, nhưng không thay thế `queryParamMap` Observable khi user nhấn Back/Forward hoặc programmatic navigation.

### 5.2. Vì sao `distinctUntilChanged` phải so **giá trị**?

`decodeCatalogQuery` tạo object mới ở mỗi emission; `distinctUntilChanged()` mặc định so **reference**, nên hai URL tương đương vẫn có thể khởi động GET lại. `sameCatalogQuery` so ba field canonical để chặn request trùng do biểu diễn param khác nhau.

Nếu backend search phân biệt thêm `category`, `locale` hoặc cursor, **bắt buộc đưa chúng vào key và equality**; nếu bỏ một chiều ảnh hưởng dữ liệu, pipeline có thể không tải lại khi đáng ra phải tải.

## 6. API và auth context: HTTP không phải projection thuần

Để ví dụ có thể kiểm thử, adapter API chịu trách nhiệm gọi HTTP, parse runtime JSON, còn component chịu trách nhiệm **ghép query URL với session** và quyết định cancellation.

### 6.1. Models và validate response

```ts
// catalog.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse
} from '@angular/common/http';
import { Observable, map } from 'rxjs';
import { CatalogQuery } from './catalog-url.model';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
  readonly stock: number;
}

export type CatalogErrorCode =
  | 'network'
  | 'forbidden'
  | 'invalid_response';

function parseProducts(raw: unknown): readonly Product[] {
  if (!Array.isArray(raw)) {
    throw new Error('invalid_response');
  }

  return raw.map((entry: unknown): Product => {
    if (!entry || typeof entry !== 'object') {
      throw new Error('invalid_response');
    }

    const r = entry as Record<string, unknown>;

    if (
      typeof r['id'] !== 'string' ||
      r['id'].length === 0 ||
      typeof r['name'] !== 'string' ||
      r['name'].length === 0 ||
      typeof r['priceVnd'] !== 'number' ||
      !Number.isSafeInteger(r['priceVnd']) ||
      r['priceVnd'] < 0 ||
      typeof r['stock'] !== 'number' ||
      !Number.isSafeInteger(r['stock']) ||
      r['stock'] < 0
    ) {
      throw new Error('invalid_response');
    }

    return {
      id: r['id'],
      name: r['name'],
      priceVnd: r['priceVnd'],
      stock: r['stock']
    };
  });
}

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(query: CatalogQuery): Observable<readonly Product[]> {
    return this.http.get<unknown>('/api/catalog/search', {
      params: {
        q: query.q,
        page: query.page,
        sort: query.sort
      }
    }).pipe(map(parseProducts));
  }
}

export function classifyCatalogError(
  error: unknown
): CatalogErrorCode {
  if (
    error instanceof Error &&
    error.message === 'invalid_response'
  ) {
    return 'invalid_response';
  }

  if (
    error instanceof HttpErrorResponse &&
    error.status === 403
  ) {
    return 'forbidden';
  }

  return 'network';
}
```

`HttpClient.get<unknown>` chủ ý không giả định generic TypeScript tự validate JSON. Trong production, có thể dùng schema validator chung và pagination DTO có `totalPages`. Không dùng giá/tồn kho của cache client làm bằng chứng đặt hàng; backend xác minh lại.

### 6.2. Auth/session có chủ sở hữu riêng

```ts
// session-context.ts
import { Injectable, signal } from '@angular/core';

export interface AuthenticatedSession {
  readonly scopeKey: string;
  readonly generation: number;
}

export type AuthState =
  | { readonly kind: 'initializing' }
  | { readonly kind: 'signedOut'; readonly generation: number }
  | ({ readonly kind: 'authenticated' } & AuthenticatedSession);

@Injectable({ providedIn: 'root' })
export class SessionContext {
  private readonly writable =
    signal<AuthState>({ kind: 'initializing' });

  readonly current = this.writable.asReadonly();

  // Chỉ auth coordinator đáng tin gọi sau khi xác thực.
  acceptAuthenticated(
    scopeKey: string,
    generation: number
  ): void {
    this.writable.set({
      kind: 'authenticated',
      scopeKey,
      generation
    });
  }

  acceptSignedOut(generation: number): void {
    this.writable.set({ kind: 'signedOut', generation });
  }
}
```

Ở ứng dụng thật, xác thực, token, tenant permission và `generation` do auth layer kiểm soát; các method trên chỉ minh họa **cổng cập nhật session state**, không phải bảo vệ quyền trước JavaScript do user kiểm soát. Không đọc `scopeKey` từ URL để cấp quyền. `generation` tăng khi identity/session thay đổi để phân biệt cả hai lần login vào cùng account.

## 7. Angular component: Router là nguồn chuẩn cho committed query

Ví dụ đầy đủ dưới đây dùng `route.queryParamMap` làm nguồn URL, `FormControl` làm **draft**, `toSignal` làm projection cho template và `switchMap` điều phối HTTP theo **cả query lẫn session**.

### 7.1. View model phân biệt khởi tạo, đăng xuất, tải và lỗi

```ts
// catalog-view.model.ts
import { CatalogQuery } from './catalog-url.model';
import {
  Product,
  CatalogErrorCode
} from './catalog.api';

export type CatalogView =
  | {
      readonly kind: 'initializing' | 'signedOut' | 'loading';
      readonly query: CatalogQuery;
    }
  | {
      readonly kind: 'success';
      readonly query: CatalogQuery;
      readonly rows: readonly Product[];
    }
  | {
      readonly kind: 'error';
      readonly query: CatalogQuery;
      readonly code: CatalogErrorCode;
    };
```

Không đặt `loading`, `error` hoặc `rows` vào URL. URL chỉ mô tả **lựa chọn tìm kiếm**; View là projection bất đồng bộ của URL + session + backend, có lifecycle riêng.

### 7.2. Component standalone đầy đủ

```ts
// catalog-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Observable,
  catchError,
  combineLatest,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  startWith,
  switchMap
} from 'rxjs';
import {
  CatalogQuery,
  CatalogSort,
  decodeCatalogQuery,
  encodeCatalogQuery,
  normalizeCatalogQuery,
  sameCatalogQuery
} from './catalog-url.model';
import {
  CatalogApi,
  classifyCatalogError
} from './catalog.api';
import { CatalogView } from './catalog-view.model';
import { SessionContext } from './session-context';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Danh mục</h1>

    <form (submit)="commitSearch(); $event.preventDefault()">
      <label for="query">Từ khóa</label>
      <input id="query" [formControl]="draftQuery" />
      <button type="submit">Tìm</button>
    </form>

    <label for="sort">Sắp xếp</label>
    <select
      id="sort"
      #sortSelect
      [value]="filters().sort"
      (change)="changeSort(sortSelect.value)"
    >
      <option value="name">Tên</option>
      <option value="price">Giá</option>
    </select>

    <p>Trang theo URL: {{ filters().page }}</p>
    <button
      type="button"
      [disabled]="filters().page <= 1"
      (click)="goToPage(filters().page - 1)"
    >Trang trước</button>
    <button
      type="button"
      [disabled]="filters().page >= 100"
      (click)="goToPage(filters().page + 1)"
    >Trang sau</button>

    @if (view(); as vm) {
      @if (vm.kind === 'initializing') {
        <p>Đang khởi tạo phiên...</p>
      } @else if (vm.kind === 'signedOut') {
        <p>Đăng nhập để xem dữ liệu.</p>
      } @else if (vm.kind === 'loading') {
        <p>Đang tải danh mục...</p>
      } @else if (vm.kind === 'error') {
        <p role="alert">Không tải được dữ liệu.</p>
      } @else if (vm.kind === 'success') {
        @if (vm.rows.length === 0) {
          <p>Không có sản phẩm phù hợp.</p>
        } @else {
          @for (item of vm.rows; track item.id) {
            <p>
              {{ item.name }} —
              {{ item.priceVnd }} VND,
              tồn kho {{ item.stock }}
            </p>
          }
        }
      }
    }
  `
})
export class CatalogPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(CatalogApi);
  private readonly session = inject(SessionContext);

  // Chỉ một nguồn canonical: ActivatedRoute.queryParamMap.
  private readonly query$ = this.route.queryParamMap.pipe(
    map(decodeCatalogQuery),
    distinctUntilChanged(sameCatalogQuery),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  readonly filters = toSignal(this.query$, {
    initialValue: decodeCatalogQuery(
      this.route.snapshot.queryParamMap
    )
  });

  // Đây là draft chưa submit, không phải nguồn URL thứ hai.
  readonly draftQuery = new FormControl(
    this.filters().q,
    { nonNullable: true }
  );

  readonly view = toSignal(
    combineLatest([
      this.query$,
      toObservable(this.session.current)
    ]).pipe(
      switchMap(([query, auth]): Observable<CatalogView> => {
        if (auth.kind === 'initializing') {
          return of({ kind: 'initializing', query });
        }

        if (auth.kind === 'signedOut') {
          // switchMap unsubscribe GET thuộc session trước.
          return of({ kind: 'signedOut', query });
        }

        // Chỉ dùng auth context đã xác thực.
        return this.api.search(query).pipe(
          map(rows => {
            // toObservable(signal) có thể phát sau stabilization.
            // Kiểm tra lại phiên ngay lúc nhận response để
            // không công bố dữ liệu của session đã thay.
            const currentAuth = this.session.current();
            if (
              currentAuth.kind !== 'authenticated' ||
              currentAuth.scopeKey !== auth.scopeKey ||
              currentAuth.generation !== auth.generation
            ) {
              return { kind: 'signedOut' as const, query };
            }

            return { kind: 'success' as const, query, rows };
          }),
          startWith({
            kind: 'loading' as const,
            query
          }),
          catchError(error => {
            const currentAuth = this.session.current();
            if (
              currentAuth.kind !== 'authenticated' ||
              currentAuth.scopeKey !== auth.scopeKey ||
              currentAuth.generation !== auth.generation
            ) {
              return of({ kind: 'signedOut' as const, query });
            }

            return of({
              kind: 'error' as const,
              query,
              code: classifyCatalogError(error)
            });
          })
        );
      })
    ),
    {
      initialValue: {
        kind: 'initializing',
        query: this.filters()
      } satisfies CatalogView
    }
  );

  constructor() {
    // URL → draft: một chiều, không phát lại valueChanges.
    // Back/Forward sẽ cập nhật input theo URL thực.
    this.query$
      .pipe(takeUntilDestroyed())
      .subscribe(query => {
        if (this.draftQuery.value !== query.q) {
          this.draftQuery.setValue(
            query.q,
            { emitEvent: false }
          );
        }
      });
  }

  commitSearch(): void {
    this.navigateQuery({
      q: this.draftQuery.value,
      page: 1,
      // Policy của demo: tìm từ khóa mới reset sort về name.
      sort: 'name'
    });
  }

  changeSort(raw: string): void {
    const sort: CatalogSort =
      raw === 'price' ? 'price' : 'name';

    this.navigateQuery({
      ...this.filters(),
      sort,
      page: 1
    });
  }

  goToPage(nextPage: number): void {
    this.navigateQuery({
      ...this.filters(),
      page: nextPage
    });
  }

  private navigateQuery(next: CatalogQuery): void {
    const canonical = normalizeCatalogQuery(next);
    if (sameCatalogQuery(canonical, this.filters())) {
      return;
    }

    // Mỗi thao tác submit/sort/page tạo history entry.
    // Không mutate filters() hay view() bằng tay.
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: encodeCatalogQuery(canonical),
      replaceUrl: false
    });
  }
}
```

### 7.3. Phân tích vòng đời đọc và ghi

**Ghi committed query:** `commitSearch`, `changeSort` và `goToPage` chỉ gọi `router.navigate`. Không `filters.set`, không dispatch một action lưu cùng `query` sang Store nữa. Nếu Router guard chặn navigation, URL không đổi; projection `filters` cũng không giả vờ đã commit.

**Đọc committed query:** `route.queryParamMap` phát khi điều hướng xong, `decodeCatalogQuery` chuẩn hóa input và `distinctUntilChanged(sameCatalogQuery)` loại sự kiện không đổi nghĩa. `toSignal` tạo một Signal chỉ đọc dùng trong template.

**Đọc HTTP:** `combineLatest([query$,session$])` chỉ yêu cầu GET khi auth đã hợp lệ. Khi URL hoặc emission auth thay đổi, outer `switchMap` unsubscribe inner HTTP cũ rồi mở request mới hoặc trả trạng thái signedOut/initializing. `toObservable(signal)` có thể phát sau khi Signal ổn định, không nhất thiết đồng bộ cùng lời gọi logout; vì thế nhánh nhận HTTP **kiểm tra lại `this.session.current()` trước khi công bố kết quả**. Với dữ liệu private nhạy cảm, auth coordinator còn phải xóa state/cache shared và backend phải enforce authz, thay vì chỉ dựa vào thời điểm cập nhật template.

**Đọc draft:** subscription `query$` cập nhật `FormControl` từ URL, dùng `emitEvent:false` để không kích hoạt `valueChanges` của form. Ở ví dụ này **không** có subscription form→URL khi gõ; chỉ có intent submit. Khi Back, query source đổi và draft được reset để hiển thị URL được khôi phục.

**Teardown:** `toSignal` tự quản lý subscription theo injection context của component. `takeUntilDestroyed` hủy subscription đồng bộ URL→FormControl khi component destroy. `shareReplay({refCount:true})` chỉ chia sẻ projection trong lifetime có subscribers, không trở thành source-of-truth mới.

### 7.4. Có gì phải cân nhắc trong production?

- Input có thể cần giữ **draft chưa submit** khi một navigation khác chỉ thay tham số không liên quan. Trong ví dụ, mọi thay đổi canonical query sẽ đồng bộ draft; đây là UX đã chọn.
- Một request mới có thể về từ **cache** hoặc hủy không được ở tầng server; `switchMap` chặn emission từ inner unsubscribed nhưng không thể rollback server mutation.
- Nếu kết quả được ghi vào **root NgRx Store** bởi một Effect khác, phải có thêm guard request/query/scope/generation ở reducer (mục 15).
- Nếu muốn nhiều người dùng cùng share URL, **không ghi access token, session ID bí mật, email hay thông tin riêng** vào query params.
- Lỗi HTTP chỉ là lỗi view, không được cập nhật lại URL thành `?error=...` trừ khi URL thật sự là owner của một state điều hướng đã được định nghĩa.

## 8. `pushState`/`replaceUrl`, query merging và Back/Forward

Angular Router không đơn giản là “ghi một chuỗi URL”. Navigation có ý nghĩa lịch sử trình duyệt.

| Ý định | Lựa chọn thường đúng | Vì sao |
| --- | --- | --- |
| Người dùng submit tìm kiếm mới | `replaceUrl:false` | Back quay về query đã commit trước |
| Người dùng chuyển trang danh sách | `replaceUrl:false` | Back có thể trở về trang trước |
| Người dùng chọn sort theo UX có history | `replaceUrl:false` | Có một trạng thái điều hướng có chủ ý |
| Canonicalize URL cũ/default/param sai | `replaceUrl:true` | Không tạo history entry vô ích |
| Search-as-you-type liên tục với debounce | Thường `replaceUrl:true` khi commit liên tục | Tránh mỗi ký tự thành một bước Back |
| Hydrate default từ storage vào URL một lần | Nếu policy cho phép, `replaceUrl:true` | Tránh thêm “URL mặc định” trước khi user thao tác |

### 8.1. `queryParamsHandling:'merge'` không luôn là lựa chọn đúng

Trong component mục 7, `router.navigate` truyền **toàn bộ các param thuộc trang catalog** và mặc định **thay query params của URL hiện tại**. Nó cố ý loại các param không nằm trong contract trang này.

Nếu các tham số khác thật sự do cùng route sở hữu, `queryParamsHandling:'merge'` có thể giữ chúng:

```ts
void router.navigate([], {
  relativeTo: route,
  queryParams: {
    page: 1,
    q: 'rxjs',
    // Dùng null khi muốn xóa một param mặc định.
    sort: null
  },
  queryParamsHandling: 'merge',
  replaceUrl: false
});
```

**Nhưng merge cũng giữ mọi param không bị chỉ định xóa**, có thể bao gồm tracker cũ, query không còn tương thích hoặc giá trị nhạy cảm do hệ thống khác thêm vào. Nếu dùng merge, phải có **ownership whitelist** và quy tắc xóa param cũ. Không coi “giữ tất cả query params” luôn tốt.

### 8.2. Canonicalization phải idempotent

Một số dự án muốn đổi `?page=1&sort=name&q=RxJS` thành `?q=rxjs`. Nếu tự navigate sau khi decode, phải kiểm tra URL hiện tại có **khác chuỗi canonical** hay không trước khi gọi, và dùng `replaceUrl:true`.

Không đặt một Angular `effect` vô điều kiện cứ đọc `filters()` rồi `router.navigate`: dù Angular Router có thể bỏ navigation URL giống nhau, code vẫn có thể tạo vòng, tiêu tốn tài nguyên, xóa query params không chủ ý hoặc gây race với Back.

### 8.3. Navigation có thể thất bại

`router.navigate` trả một Promise cho kết quả navigation. Guard, redirect hoặc error có thể khiến URL sau cùng **không phải URL được đề nghị**. Không cập nhật `filters` bằng tay trước khi Promise resolved. Với trải nghiệm cần báo lỗi điều hướng, xử lý kết quả Promise/Router events có kiểm soát; **Router URL thực** vẫn là owner của committed query.

### 8.4. Các param không nên ở URL

Bất kỳ token xác thực, mật khẩu, dữ liệu thẻ, chi tiết giỏ hàng riêng tư, draft bí mật hoặc thông tin nhận dạng nhạy cảm không nên đưa vào query chỉ để tiện share. URL có thể bị lưu vào history, log, analytics, referrer hoặc screenshot. Chỉ dùng URL cho các tùy chọn **an toàn để bookmark/chia sẻ** đã được product/privacy review.

## 9. Vì sao không đồng bộ hai writable nguồn theo hai chiều?

Phản ví dụ nhiều team từng gặp:

```ts
// PHẢN VÍ DỤ: cố giữ URL và writable Signal giống nhau.
const filters = signal({ q: '', page: 1 });

route.queryParamMap.subscribe(params => {
  filters.set({
    q: params.get('q') ?? '',
    page: Number(params.get('page') ?? 1)
  });
});

effect(() => {
  const current = filters();
  void router.navigate([], {
    relativeTo: route,
    queryParams: current
  });
});
```

**Vấn đề:**

1. Router phát → `filters.set` → Angular effect phát navigation → Router lại phát.
2. Hai bên không có normalize/equality thống nhất, tạo vòng với `page='01'`/`1` và default.
3. Người dùng nhấn Back → effect có thể lập tức ghi URL trở lại trạng thái cũ, làm Back “không hoạt động”.
4. Một event form pending/debounced có thể ghi đè URL vừa đổi.
5. Nếu effect gọi HTTP theo `filters` còn một effect khác gọi theo URL, có **hai producers cùng truy vấn**.
6. Khó biết state nào thắng khi navigation bị guard từ chối.

**Cách đúng trong ví dụ:** `Router URL → decode → readonly filters + HTTP`, và **`user intent → Router.navigate`**. FormControl chỉ là draft; không có cổng ghi `filters.set` độc lập.

### 9.1. Khi nào có thể dùng URL là *projection* thay vì owner?

Một ứng dụng chỉnh sửa tài liệu có thể chọn **NgRx Store/SignalStore là owner của draft**, còn URL chỉ phản ánh **documentId**. Đó cũng là thiết kế tốt, nếu nhất quán:

```text
URL documentId → chọn tài liệu
Editor Store draft → nguồn duy nhất của nội dung đang chỉnh
Autosave → server (có version/conflict handling)
URL KHÔNG lưu bản sao toàn bộ draft để đồng bộ hai chiều
```

Không có quy tắc “mọi state đều phải ở URL”. Chỉ những state đã được định nghĩa là **shareable/navigation state** mới nên do URL sở hữu.

### 9.2. “State chuẩn” khác “giá trị đang hiển thị trong input”

Khi user gõ `rxjs` nhưng chưa submit, input **đang hiển thị** rxjs, còn URL canonical vẫn angular. Đây **không phải lỗi nhất quán** vì hai giá trị có **ngữ nghĩa khác nhau**: draft và committed query. Lỗi là khi hai nơi **cùng tuyên bố** sở hữu `committedQuery` mà không có protocol giải quyết xung đột.

## 10. Storage là bản sao lưu bền, không phải writable owner thứ hai

Chuyển sang trường hợp độc lập với bộ lọc URL: người dùng muốn giữ **theme** và **density** sau khi reload. Ở phiên bản đơn giản, một `PreferencesService` bằng Angular Signals là owner của preference khi app đang chạy, còn `localStorage` chỉ giúp **phục hồi snapshot** sau khi đóng tab/reload.

### 10.1. Mô hình một chiều

```text
User chọn theme
     │
     ▼
PreferenceService.setTheme('light')
     │
     ├── state Signal = light       ← UI/DOM đọc từ đây
     │
     └── port.write(snapshot v2)    ← lưu best-effort
                                      KHÔNG đọc ngược ngay sau ghi

Lúc khởi tạo trên browser
     │
     ▼
port.read() → parse/validate/migrate → hydrate state MỘT lần
                                      KHÔNG ghi storage lại vô điều kiện
```

Nếu ghi localStorage lỗi vì quota, chế độ private hoặc policy trình duyệt, UI vẫn có thể giữ theme trong RAM. **Lúc reload kế tiếp** tùy chọn có thể mất; cần status/toast nếu yêu cầu UX phải báo rõ. Không rollback tuỳ tiện preference vừa chọn chỉ vì storage không ghi được, trừ khi hợp đồng sản phẩm định nghĩa lưu thành công là điều kiện commit.

### 10.2. Giá trị nào lưu được?

| Dữ liệu | Có nên localStorage? | Lý do |
| --- | --- | --- |
| Theme light/dark | Có thể | Preference không nhạy cảm, giữ qua reload |
| Density compact/comfortable | Có thể | Không cần có trong URL chia sẻ |
| Query `q/page/sort` đã bookmark | **Không cần lưu trùng** trong ví dụ | URL là canonical; localStorage sẽ cạnh tranh nếu tự khôi phục |
| Access token, refresh token, password | Tránh theo security architecture | Storage có thể bị JS cùng origin/XSS đọc |
| Thông tin cá nhân/giỏ hàng private | Không tự ý | Cần privacy, account scope, retention, server authority |
| Cache GET theo user/tenant | Chỉ khi có policy chặt | Cache key, expiry, invalidation, auth scope và clear khi logout |
| Unsaved form draft | Tùy hợp đồng | Nếu autosave, cần owner riêng, version, conflict và xóa đúng lúc |

**Lưu ý:** `localStorage` là dữ liệu **theo origin trên browser**, không phải kho an toàn per-account. Nếu dùng cho preference cá nhân ở máy chia sẻ, cần key scope/clear khi logout hoặc ưu tiên backend user profile có authz. Bài chọn hai preference **không chứa bí mật/PII** và không gắn với user.

## 11. Schema version và parser runtime cho persisted preference

`JSON.parse` trả dữ liệu không đáng tin; key có thể bị sửa bằng DevTools, extension, tab khác hoặc schema cũ. Không dùng `JSON.parse(raw) as Preferences` rồi tin giá trị.

### 11.1. Type và encode/decode

```ts
// preferences.model.ts
export type Theme = 'light' | 'dark';
export type Density = 'comfortable' | 'compact';

export interface Preferences {
  readonly theme: Theme;
  readonly density: Density;
}

export const DEFAULT_PREFERENCES: Preferences = {
  theme: 'light',
  density: 'comfortable'
};

export const PREFERENCES_KEY = 'app:preferences:v2';

export interface StoredPreferencesV2 {
  readonly schemaVersion: 2;
  readonly value: Preferences;
}

export function encodeStoredPreferences(
  value: Preferences
): string {
  return JSON.stringify({
    schemaVersion: 2,
    value
  } satisfies StoredPreferencesV2);
}

export function decodeStoredPreferences(
  raw: string | null
): Preferences | null {
  if (raw === null) return null;

  try {
    const json: unknown = JSON.parse(raw);
    if (typeof json !== 'object' || json === null) {
      return null;
    }

    const envelope = json as Record<string, unknown>;
    if (envelope['schemaVersion'] !== 2) {
      return null;
    }

    const value = envelope['value'];
    if (typeof value !== 'object' || value === null) {
      return null;
    }

    const obj = value as Record<string, unknown>;
    if (
      obj['theme'] !== 'light' &&
      obj['theme'] !== 'dark'
    ) {
      return null;
    }

    if (
      obj['density'] !== 'comfortable' &&
      obj['density'] !== 'compact'
    ) {
      return null;
    }

    return {
      theme: obj['theme'],
      density: obj['density']
    };
  } catch {
    return null; // Invalid JSON, không cho app crash.
  }
}

export function samePreferences(
  a: Preferences,
  b: Preferences
): boolean {
  return a.theme === b.theme &&
    a.density === b.density;
}
```

`schemaVersion=2` cho phép từ chối các bản không hiểu hoặc **migrate có chủ đích** từ version cũ. Nếu thật sự có v1, viết `migrateV1ToV2` thuần, test tương ứng, rồi hydrate v2. Không ép trường thiếu thành `undefined` trong state và không tự tin rằng localStorage luôn là JSON đúng schema.

### 11.2. Vì sao preference không có `lastUpdatedAt` trong demo?

Timestamp từ nhiều tab có thể bị **clock skew**. Nếu code so `Date.now()` giữa hai máy/thiết bị và gọi đó là “last-write-wins nhất quán”, suy luận sẽ sai. Với preference local của một browser, demo chấp nhận **last validated change observed**; nếu cần cạnh tranh multi-tab/cross-device có bảo đảm, dùng backend revision/ETag hoặc cơ chế coordinator/transaction rõ.

### 11.3. Dọn dữ liệu cũ

Nếu upgrade schema từ v1 sang v2 và không migrate, parser v2 trả null → dùng default. Có thể dọn key v1 theo migration policy, nhưng **đừng gọi removeItem mọi lần render**. Các state quan trọng cần có backup/rollback path; với theme/density, fallback default là chấp nhận được.

## 12. Chặn truy cập `window.localStorage` trên SSR và xử lý lỗi storage

Angular SSR chạy trong môi trường không có `window.localStorage` như browser. Truy cập storage ở module top-level hoặc trong reducer/constructor mà không guard có thể gây crash hoặc hydration mismatch.

### 12.1. Một port có thể inject và fake trong test

```ts
// preferences.port.ts
import {
  InjectionToken,
  PLATFORM_ID,
  inject
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { PREFERENCES_KEY } from './preferences.model';

export interface PreferencesStoragePort {
  read(): string | null;
  write(raw: string): boolean;
}

export const PREFERENCES_PORT =
  new InjectionToken<PreferencesStoragePort>(
    'Preferences Storage Port',
    {
      providedIn: 'root',
      factory: () => {
        const platformId = inject(PLATFORM_ID);

        return {
          read(): string | null {
            if (!isPlatformBrowser(platformId)) return null;

            try {
              return window.localStorage.getItem(
                PREFERENCES_KEY
              );
            } catch {
              // SecurityError/cookie policy/private storage.
              return null;
            }
          },

          write(raw: string): boolean {
            if (!isPlatformBrowser(platformId)) return false;

            try {
              window.localStorage.setItem(
                PREFERENCES_KEY,
                raw
              );
              return true;
            } catch {
              // QuotaExceededError/SecurityError/etc.
              return false;
            }
          }
        };
      }
    }
  );
```

**Ý nghĩa:** trên server, port không động tới browser global; trên browser, mọi lần read/write đều có `try/catch`. Test cung cấp fake port qua DI để ghi nhận số lần `write` mà không cần localStorage thật. Port đơn giản này không có atomic multi-key transaction và không hứa dữ liệu luôn ghi thành công.

### 12.2. Vì sao không chỉ kiểm tra `typeof window`?

`typeof window !== 'undefined'` giúp tránh lỗi không có object, nhưng **truy cập property `window.localStorage` vẫn có thể throw** khi origin/storage bị chặn. Hơn nữa, server/client HTML hydration cần chiến lược nhất quán. Injectable port sử dụng `PLATFORM_ID` + catch giúp test và thay backend sau này dễ hơn.

### 12.3. Dùng `afterNextRender` để tránh SSR hydration mismatch

Server có thể render theme mặc định **light**, trong khi browser localStorage đang là **dark**. Nếu đọc storage đồng bộ trước hydration, HTML server khác DOM client có thể gây mismatch hoặc flicker. Với ví dụ này, khởi tạo preference mặc định ở cả server/client, rồi **hydrate browser sau render đầu** qua `afterNextRender`. Đổi lại có thể có flash light→dark; nếu product yêu cầu không flicker, cần một chiến lược SSR/server cookie/theme bootstrap được thiết kế riêng.

## 13. Service preference: một writable state, one-way persistence

### 13.1. Code Angular Signals hoàn chỉnh

```ts
// preferences.service.ts
import {
  Injectable,
  afterNextRender,
  inject,
  signal
} from '@angular/core';
import {
  DEFAULT_PREFERENCES,
  Density,
  Preferences,
  Theme,
  decodeStoredPreferences,
  encodeStoredPreferences,
  samePreferences
} from './preferences.model';
import { PREFERENCES_PORT } from './preferences.port';

@Injectable({ providedIn: 'root' })
export class PreferencesService {
  private readonly port = inject(PREFERENCES_PORT);

  private readonly writable =
    signal<Preferences>(DEFAULT_PREFERENCES);

  private readonly failedWrite = signal(false);

  readonly preferences = this.writable.asReadonly();
  readonly persistenceFailed = this.failedWrite.asReadonly();

  constructor() {
    // Chỉ chạy sau lần render browser; SSR bỏ qua callback.
    afterNextRender(() => {
      const restored = decodeStoredPreferences(
        this.port.read()
      );

      if (
        restored &&
        !samePreferences(restored, this.writable())
      ) {
        // HYDRATE chỉ thay state. Không write-back ở đây.
        this.writable.set(restored);
      }
    });
  }

  setTheme(theme: Theme): void {
    this.update({ theme });
  }

  setDensity(density: Density): void {
    this.update({ density });
  }

  private update(patch: Partial<Preferences>): void {
    const previous = this.writable();
    const next: Preferences = {
      theme: patch.theme ?? previous.theme,
      density: patch.density ?? previous.density
    };

    if (samePreferences(previous, next)) return;

    // State trong runtime là canonical cho user intent.
    this.writable.set(next);

    // Storage là persisted copy. Việc ghi thất bại
    // không tự ghi ngược state thành bản cũ.
    const saved = this.port.write(
      encodeStoredPreferences(next)
    );
    this.failedWrite.set(!saved);
  }

  // Chỉ gọi từ storage event adapter sau khi validate.
  acceptExternal(raw: string | null): void {
    // Key bị remove trong tab khác: policy demo reset default.
    const candidate = raw === null
      ? DEFAULT_PREFERENCES
      : decodeStoredPreferences(raw);

    // JSON/schema sai: bỏ event, không cập nhật state.
    if (candidate === null) return;

    if (!samePreferences(candidate, this.writable())) {
      this.writable.set(candidate);
    }

    // KHÔNG ghi localStorage lần nữa: tránh echo/feedback.
  }
}
```

### 13.2. Vì sao `afterNextRender` không gọi persist?

Nếu lúc load trang service đọc `{"theme":"dark"}` rồi lại `setItem` dữ liệu y hệt, không có lợi ích correctness; có thể tạo churn giữa tabs, thay timestamp khác và phức tạp hóa kiểm thử. Hydration là **read → validate → set**. User change là **set → write**. External change là **accept → set**, **không write**.

### 13.3. Đổi preference trong DOM

```ts
// preferences-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject
} from '@angular/core';
import { PreferencesService } from './preferences.service';

@Component({
  selector: 'app-preferences-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div [class.dark-theme]="isDark()"
         [class.compact]="isCompact()">
      <button (click)="prefs.setTheme('light')">Light</button>
      <button (click)="prefs.setTheme('dark')">Dark</button>
      <button (click)="prefs.setDensity('compact')">Compact</button>
      <button (click)="prefs.setDensity('comfortable')">Comfortable</button>

      @if (prefs.persistenceFailed()) {
        <p role="status">
          Tùy chọn đã đổi, nhưng chưa lưu được để dùng sau reload.
        </p>
      }
    </div>
  `
})
export class PreferencesPanelComponent {
  readonly prefs = inject(PreferencesService);
  readonly isDark = computed(
    () => this.prefs.preferences().theme === 'dark'
  );
  readonly isCompact = computed(
    () => this.prefs.preferences().density === 'compact'
  );
}
```

Nếu theme cần áp lên toàn `document.documentElement`, dùng một DOM adapter/browser-only render hook có cleanup và SSR guard, **không** đưa `document.classList` vào reducer/`computed`. Bài dùng CSS class trong component để tách rõ data owner khỏi DOM side effect.

### 13.4. Góc cạnh: user đổi theme trước khi hydrate

`afterNextRender` được dùng để tránh SSR mismatch, nhưng nếu app cho tương tác **trước** khi restore snapshot hoàn tất, persisted state cũ có thể đè một lựa chọn mới. Hệ thống production nên có `hydrated` gate hoặc version/dirty flag:

```ts
// Phác thảo invariant thêm, không phải phần của code trên:
if (!userChangedBeforeHydration) {
  applyRestoredPreferences();
}
```

Với UI nhạy cảm, có thể hoãn hiển thị preference controls tới sau hydration, hoặc chọn chiến lược server cookie/TransferState để client nhận cùng giá trị ngay từ đầu. **Không** xem việc trì hoãn khởi tạo là phép màu tránh mọi race.

## 14. Multi-tab storage event: tín hiệu đầu vào, không phải sync hai chiều

Khi Tab B gọi `localStorage.setItem(PREFERENCES_KEY,...)`, Tab A cùng origin có thể nhận sự kiện `storage`. Chính tab B **không nhận** event `storage` cho việc ghi của mình; Tab B đã cập nhật state qua `setTheme`.

### 14.1. Adapter nghe event với cleanup

```ts
// preferences-tab-sync.ts
import {
  DestroyRef,
  Injectable,
  PLATFORM_ID,
  afterNextRender,
  inject
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import {
  PREFERENCES_KEY
} from './preferences.model';
import { PreferencesService } from './preferences.service';

@Injectable({ providedIn: 'root' })
export class PreferencesTabSync {
  private readonly destroyRef = inject(DestroyRef);
  private readonly platformId = inject(PLATFORM_ID);
  private readonly preferences = inject(PreferencesService);

  constructor() {
    afterNextRender(() => {
      if (!isPlatformBrowser(this.platformId)) return;

      let area: Storage;
      try {
        area = window.localStorage;
      } catch {
        return;
      }

      const onStorage = (event: StorageEvent): void => {
        if (
          event.key !== PREFERENCES_KEY ||
          event.storageArea !== area
        ) {
          return;
        }

        // Chỉ cập nhật owner trong RAM, KHÔNG setItem ngược.
        this.preferences.acceptExternal(event.newValue);
      };

      window.addEventListener('storage', onStorage);
      this.destroyRef.onDestroy(() =>
        window.removeEventListener('storage', onStorage)
      );
    });
  }
}
```

**Chú ý DI:** `providedIn:'root'` chỉ làm lớp có thể được inject; nó **không tự chạy constructor khi chưa ai inject**. Root app/coordinator cần inject `PreferencesTabSync` một lần nếu muốn kích hoạt cross-tab listener, hoặc gộp listener có cleanup trực tiếp vào `PreferencesService`.

### 14.2. Các kiểu event cần cân nhắc

| Event | Hành vi khuyến nghị |
| --- | --- |
| Key v2 thay đổi và JSON hợp lệ | `acceptExternal` cập nhật owner state, không write-back |
| Key v2 bị remove (`newValue=null`) | Tùy policy: reset default (demo) hoặc chờ server preference |
| Key khác bị thay | Bỏ qua |
| Schema không hợp lệ | Bỏ qua, có thể log warning không chứa dữ liệu private |
| `localStorage.clear()` từ tab khác | Event có thể có `key=null`; adapter demo **bỏ qua**, cần xử lý rõ nếu app muốn reset toàn bộ |
| Tab cùng origin đóng/mở lại | Hydrate snapshot hiện có, không nhận event lịch sử |
| Hai tab ghi gần như đồng thời | Không hứa global total order; cần policy conflict nếu quan trọng |

**Không dùng sự kiện `storage` như message bus đáng tin** cho thao tác tài chính hoặc những action yêu cầu xử lý đủ, đúng thứ tự. Browser tabs có thể tạm dừng hoặc đóng; message đến trễ; storage chỉ là cơ chế lưu key/value đồng bộ và event thông báo tương đối.

### 14.3. Last-write-wins không có nghĩa “đồng bộ mạnh”

Nếu Tab A chọn dark và Tab B chọn light gần cùng lúc, physical `localStorage` sẽ lưu một giá trị cuối, nhưng UI ở các tab có thể trải qua những event không tương đương với thứ tự logic của user intent. `Date.now()` giữa tab/máy cũng không phải revision authoritative. Khi preference cần **cross-device consistency**, chuyển owner sang backend profile có revision/ETag hoặc cơ chế conflict resolution chính thức; localStorage là cache.

### 14.4. Preference dùng chung browser khác user-specific preference

Theme/density ví dụ là **preference của browser origin**, nên hai tài khoản dùng chung profile có thể thấy cùng theme. Nếu sản phẩm yêu cầu preference theo từng account/tenant, phải phân vùng key theo một **scope identifier an toàn** hoặc đồng bộ backend và xóa dữ liệu private đúng phiên. Không lưu access token trong key/value và không coi một giá trị `scopeKey` do client tự gán là phân quyền.

## 15. Khi URL và storage cùng có “last query”: chọn precedence một lần

Giả sử bản cũ của ứng dụng từng lưu `lastCatalogQuery='rxjs'`, nhưng user mở link chia sẻ `/catalog?q=angular&page=2&sort=price`. Cái nào thắng?

**Trong hợp đồng bài này, URL luôn thắng đối với `q/page/sort`.** `lastCatalogQuery` không được hydrate đè lên query đã ghi rõ trên URL. Cách an toàn nhất là **không lưu query trùng vào storage nữa** khi chuyển sang URL canonical.

### 15.1. Nếu product thực sự muốn “nhớ lần tìm gần nhất”

Có thể định nghĩa một chính sách **bootstrap chỉ một lần**:

1. Xác định URL có param catalog nào đã được cung cấp rõ hay không (không nhầm thiếu param với query cố ý rỗng).
2. Nếu đã có, **giữ nguyên URL**, bỏ last query trong storage.
3. Nếu URL thiếu hoàn toàn và product yêu cầu restore, đọc một bản last query **đã validate**.
4. Điều hướng tới URL canonical bằng `replaceUrl:true` **một lần** để Router trở thành owner.
5. Sau đó, thay đổi query đi qua Router; không tiếp tục watcher storage→URL mỗi khi storage đổi.
6. Khi người dùng làm hành động xoá tìm kiếm, không cho một watcher lastQuery bất ngờ phục hồi từ storage.

**Đây là policy sản phẩm bổ sung**, không phải cơ chế của Angular. Trong demo chính, theme/density được lưu storage và catalog filters **không** được lưu storage.

### 15.2. Ma trận ưu tiên nguồn

| Dữ kiện | Link URL rõ ràng | Stored snapshot | Quyết định |
| --- | --- | --- | --- |
| Query `q=angular` | Có | lastQuery=rxjs | **URL angular** |
| Trang `page=2` | Có | savedPage=3 | **URL page2** |
| Sort mặc định không xuất hiện | Không | savedSort=price | Theo hợp đồng: demo dùng **default name**; không đọc savedSort |
| Theme | Không có trong URL | dark | **Preference owner hydrate dark** |
| Density | Không có trong URL | compact | **Preference owner hydrate compact** |
| Session/permission | Không tin URL/storage | Có thể có snapshot cũ | **Auth coordinator + backend**, không storage quyết định |

Không để “URL là canonical nhưng storage lại overwrite sau 500 ms” — đây là kiểu race thường khó tái hiện khi test chỉ dùng một lần render.

## 16. Áp dụng nguyên tắc vào NgRx Store: mirror là projection, không phải owner thứ hai

Nếu dự án dùng NgRx Store, có hai phương án về committed query:

- **URL là canonical:** RouterStore hoặc một facade đọc `ActivatedRoute.queryParamMap` làm nguồn. NgRx selector có thể **dẫn xuất query từ router state**. Component dispatch navigation intent hoặc gọi Router; **không giữ một `catalogQuery` writable riêng** mà cập nhật ngược URL mỗi lần selector đổi.
- **Store là canonical cho một draft không share:** Store giữ draft (ví dụ bộ lọc form chưa submit), còn URL chứa `documentId`/committed navigation key. Lúc commit, Router nhận intent một lần. Không ép cả hai cùng làm chủ `committedQuery`.

`@ngrx/router-store` có thể đưa Router state vào NgRx Store cho selectors, nhưng đó là **mirror của Router được tích hợp**, không phải lời mời cho reducer tùy ý ghi đè query params. API selectors như `getRouterSelectors` và shape route state tùy NgRx version; kiểm tra dự án thực cài trước khi áp dụng.

### 16.1. Persist preference từ NgRx Store qua Effect một chiều

Nếu preference owner là NgRx Store, reducer vẫn là hàm thuần, không đọc/ghi `localStorage`:

```ts
// preferences.actions.ts
import {
  createActionGroup,
  props
} from '@ngrx/store';
import {
  Preferences
} from './preferences.model';

export const PreferencesActions = createActionGroup({
  source: 'Preferences',
  events: {
    'Hydrated': props<{ value: Preferences }>(),
    'User Changed': props<{
      patch: Partial<Preferences>;
    }>(),
    'External Storage Changed': props<{
      value: Preferences;
    }>()
  }
});
```

```ts
// preferences.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { DEFAULT_PREFERENCES } from './preferences.model';
import { PreferencesActions } from './preferences.actions';

export const preferencesReducer = createReducer(
  DEFAULT_PREFERENCES,
  on(
    PreferencesActions.hydrated,
    PreferencesActions.externalStorageChanged,
    (_state, { value }) => value
  ),
  on(
    PreferencesActions.userChanged,
    (state, { patch }) => ({
      ...state,
      ...patch
    })
  )
);
```

Ở reducer trên, `Hydrated` và `External Storage Changed` đổi state nhưng **không yêu cầu persist lại**. Chỉ user intent tạo ghi storage.

```ts
// preferences.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store, createFeature } from '@ngrx/store';
import { tap } from 'rxjs';
import { PreferencesActions } from './preferences.actions';
import { preferencesReducer } from './preferences.reducer';
import { PREFERENCES_PORT } from './preferences.port';
import { encodeStoredPreferences } from './preferences.model';

export const preferencesFeature = createFeature({
  name: 'preferences',
  reducer: preferencesReducer
});

@Injectable()
export class PreferencesEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly port = inject(PREFERENCES_PORT);

  readonly persistUserChange$ = createEffect(
    () => this.actions$.pipe(
      ofType(PreferencesActions.userChanged),

      // Action đã qua reducer; snapshot là mới nhất.
      concatLatestFrom(() =>
        this.store.select(preferencesFeature.selectPreferencesState)
      ),

      tap(([, prefs]) => {
        // Port bắt lỗi và trả boolean; Effect không chết
        // chỉ vì browser storage không khả dụng.
        this.port.write(encodeStoredPreferences(prefs));
      })
    ),
    { dispatch: false }
  );
}
```

**Chú ý type:** code reducer ví dụ dùng `Partial<Preferences>` do action tạo trong code của app. Nếu event đến từ boundary không tin cậy, validate enum theme/density **trước khi dispatch** hoặc guard trong reducer. Với một browser port có thể throw ngoài contract, Effect cũng cần `try/catch` để stream không chết; port mục 12 đã catch cả read/write.

### 16.2. Không viết storage trong selector/`computed`

Sai mẫu:

```ts
// PHẢN VÍ DỤ: projector có side effect.
const selectTheme = createSelector(
  selectPreferences,
  prefs => {
    localStorage.setItem('theme', prefs.theme);
    return prefs.theme;
  }
);
```

Selector phải thuần và có thể chạy nhiều lần hoặc không chạy do memoization. Persistence là side effect, nên đi từ **action/method update đã commit** tới port, không từ derived getter tới storage.

### 16.3. Mất action khi load trang?

NgRx Effect persist chỉ nghe `User Changed`; vậy lúc load, hydrate phải được phát bằng một **bootstrap/auth-aware coordinator** sau khi đọc và validate storage (trên browser). Đừng mong reducer tự đọc localStorage, và đừng phát `User Changed` để hydrate vì sẽ ghi dữ liệu cũ ngược lại. Nếu dùng NgRx Effects để hydrate, đặt rõ sự kiện `App Started/Preferences Hydrate Requested` và xử lý SSR/browser-only bằng port, không tạo vòng.

## 17. SignalStore cũng cần một owner và persistence một chiều

Với NgRx SignalStore, thay service Signals bằng `withState`/`withMethods` là lựa chọn hợp lý cho preference nhiều tính năng, nhưng nguyên tắc **chỉ một cổng ghi** không đổi.

```ts
// preference-signal-store.ts
import { inject } from '@angular/core';
import {
  getState,
  patchState,
  signalStore,
  withMethods,
  withState
} from '@ngrx/signals';
import {
  Preferences,
  DEFAULT_PREFERENCES,
  Theme,
  encodeStoredPreferences
} from './preferences.model';
import { PREFERENCES_PORT } from './preferences.port';

export const PreferenceSignalStore = signalStore(
  { providedIn: 'root' },
  withState<Preferences>(DEFAULT_PREFERENCES),
  withMethods((store, port = inject(PREFERENCES_PORT)) => ({
    chooseTheme(theme: Theme): void {
      const next: Preferences = {
        ...getState(store),
        theme
      };

      patchState(store, next);
      port.write(encodeStoredPreferences(next));
    },

    applyHydration(value: Preferences): void {
      // Không write-back trong hydration.
      patchState(store, value);
    },

    acceptExternal(value: Preferences): void {
      // Không write-back một event tới từ tab khác.
      patchState(store, value);
    }
  }))
);
```

Trong ứng dụng thật, phải có bootstrap đọc storage sau hydration rồi gọi `applyHydration`, adapter `storage` parse event và gọi `acceptExternal`, và policy chống thao tác user trước hydrate. `chooseTheme` nên có equality guard để tránh write trùng; có thể thêm density. Đoạn code này minh họa **cổng ghi và chiều side effect**, không thay toàn bộ policy triển khai ở service mục 13.

**Không để đồng thời** service Signals, SignalStore và NgRx Store **cùng writable preferences** rồi đồng bộ bằng effects hai chiều. Chọn một owner ứng với kiến trúc đang dùng; những nơi khác đọc qua projection.

## 18. Response HTTP cũ và state nhất quán sau navigation

`switchMap` trên `queryParamMap` trong component mục 7 bảo đảm **inner Observable đã unsubscribe** không còn emit vào cùng subscription UI. Nhưng nếu có **root NgRx Effect, cache, WebSocket, callback hoặc nguồn push khác** dispatch kết quả, một view-only `switchMap` không bảo vệ được mọi đường ghi state.

### 18.1. Bảo vệ state bằng correlation metadata

Nếu kết quả search được lưu trong root Store, cần model như:

```ts
// catalog-request-guard.ts
import { Product } from './catalog.api';

export interface SearchRequestStamp {
  readonly queryKey: string;
  readonly requestId: string;
  readonly scopeKey: string;
  readonly generation: number;
}

export interface CachedSearchResultState {
  readonly active: SearchRequestStamp | null;
  readonly rows: readonly Product[];
  readonly status: 'idle' | 'loading' | 'success' | 'error';
}

export function sameActiveStamp(
  a: SearchRequestStamp | null,
  b: SearchRequestStamp
): boolean {
  return a !== null &&
    a.queryKey === b.queryKey &&
    a.requestId === b.requestId &&
    a.scopeKey === b.scopeKey &&
    a.generation === b.generation;
}

export function acceptResult(
  state: CachedSearchResultState,
  meta: SearchRequestStamp,
  rows: readonly Product[]
): CachedSearchResultState {
  if (
    state.status !== 'loading' ||
    !sameActiveStamp(state.active, meta)
  ) {
    return state; // Response muộn không ghi đè.
  }

  return {
    ...state,
    status: 'success',
    rows,
    active: null
  };
}
```

`queryKey` được dựng từ `catalogQueryKey(query)` và có thể cần thêm locale/filter/version; `scopeKey`/`generation` đến từ auth context đã xác thực. Khi URL hoặc session đổi, coordinator phải phát hành request stamp mới/clear kết quả. Một response mang stamp của query cũ bị từ chối.

### 18.2. Không gắn metadata hiện tại vào payload cũ

```ts
// PHẢN VÍ DỤ:
api.search(queryA).pipe(
  map(rows => ({
    rows,
    queryKey: catalogQueryKey(currentQueryFromStore),
    scopeKey: currentScopeKey
  }))
);
```

Nếu GET A bắt đầu với angular nhưng trong khi chờ user đổi sang rxjs, code trên có thể gắn `queryKey(rxjs)` cho **rows của angular**. Reducer sẽ tưởng dữ liệu đúng query hiện tại. **Luôn capture queryKey/scope/generation/requestId trước HTTP**, rồi mang nguyên metadata đó tới outcome.

### 18.3. Ba lớp bảo vệ độc lập

| Lớp | Bảo vệ điều gì? | Không tự bảo vệ điều gì? |
| --- | --- | --- |
| Router URL + codec | Committed query đúng nghĩa, Back/Forward nhất quán | Auth/session và server data freshness |
| `switchMap`/cancellation | Unsubscribe GET không còn liên quan, tránh callback vào subscriber cũ | Outcome từ nguồn khác, server mutation rollback |
| Reducer/owner guard | Không chấp nhận response sai request/query/scope/generation | Backend authorization và giá/stock authoritative |

Không thể dùng một câu “đã có latest-only nên không cần request ID” cho mọi kiến trúc. Với view-only stream không có shared mutable cache, `switchMap` thường đủ để giữ subscriber đúng. Với global Store nhiều producers, guard correlation là cần thiết.

## 19. Caching, concurrency và ngữ nghĩa lưu bền

### 19.1. Query key phải chứa đủ tham số

Một key chỉ gồm `q` sẽ sai khi `page`/`sort` thay đổi. Key phục vụ cache có thể gồm:

```text
cacheKey = (
  authScope, sessionGeneration,
  API version,
  locale,
  q, page, sort,
  optionalFilters
)
```

Đây là **khóa logic**, không phải secret. Private HTTP cache còn cần eviction/invalidation khi logout và chính sách phân vùng per-request nếu SSR. Không lưu credentials trong key. Những tham số do server quyết định (permissions, pricing region) có thể cần key hoặc đơn giản không cache chung giữa scopes.

### 19.2. Route state khác cache result

URL `q=rxjs&page=1` nói người dùng **muốn xem** dữ liệu nào. Cache `['rxjs',1,'name']` nói client **từng nhận** dữ liệu gì. Kết quả cached chỉ được dùng nếu đúng scope/query/freshness policy; cache không thể tự ghi URL theo mỗi update.

### 19.3. Đừng biến localStorage thành message queue

Storage không bảo đảm exactly-once event delivery, không có transaction nhiều tab cho complex commands, không làm server mutation idempotent. Nếu cần đồng bộ tiến độ giỏ hàng/checkout qua tab, cân nhắc backend authoritative + push/revalidation; `BroadcastChannel` chỉ giúp giao tiếp cùng origin chứ cũng không thay server transaction.

### 19.4. `sessionStorage` không phải phiên auth đáng tin

`sessionStorage` gắn với tab/top-level browsing context; nó vẫn bị JavaScript cùng origin đọc, không phải vùng lưu token an toàn tuyệt đối. Không nhầm tên “session” với xác thực server. Dùng nó cho ephemeral UX preference khi chính sách phù hợp, không dùng làm nguồn quyền truy cập.

### 19.5. Chọn operator theo loại operation

- Search GET theo committed URL: `switchMap` phù hợp latest-only.
- Autosave một draft: tùy contract chọn `concatMap` hoặc `switchMap` với optimistic revision, debounce, idempotency; client cancel không rollback server write.
- Các lệnh ghi phải xử lý đủ: không tự bỏ lệnh vì URL đổi.
- Storage preference save synchronous: `localStorage.setItem` không có Observable request để cancel như HTTP; thay bằng port method có error handling, tránh dùng RxJS chỉ để giả async.
- HTTP cache refresh: có thể dùng `shareReplay({bufferSize:1,refCount:true})`, nhưng phải định nghĩa owner, TTL và refCount; `shareReplay` không tự hủy cache hay auth scope.

**Ghi nhớ phần này:** một bộ lọc URL, một preference lưu storage và một API result có **ba lifecycle khác nhau**. Không cố dùng một writable Store field hoặc hai-way effect để “đồng bộ tất cả” nếu chưa chỉ ra đúng owner và rule chuyển đổi.

## 20. Ma trận kiểm thử để chứng minh đúng nguồn sự thật

Không đủ nếu chỉ test một trang có query `rxjs` rồi thấy kết quả hiển thị. Cần kiểm tra cả **phép ánh xạ URL, thời điểm commit, hủy yêu cầu và ưu tiên dữ liệu khi có nguồn ngoài**.

| Tầng | Cần chứng minh | Công cụ hợp lý |
| --- | --- | --- |
| URL codec | Default, normalize, invalid input, round-trip | Unit test `convertToParamMap` |
| Router + form draft | Draft khác committed query; submit đổi URL; Back/điều hướng ngược cập nhật input | `provideRouter`, `RouterTestingHarness`, E2E browser history |
| RxJS HTTP | Query B hủy A, lỗi B không làm chết stream, logout ngăn kết quả A | `Subject/BehaviorSubject`, `HttpTestingController`, `TestScheduler` |
| State guard | Outcome A/query A/scope A bị từ chối khi B hoặc session khác active | Pure reducer/helper test |
| Storage codec | JSON/schema cũ sai bị bỏ, giá trị đúng hydrate | Unit tests parser/encoder |
| Persistence | User change → 1 write; hydration/external event → 0 write | Fake `PreferencesStoragePort` + TestBed |
| Storage lỗi | Port throw/fail không làm crash, thông báo lưu thất bại | Fake port trả false |
| Cross-tab | Event key không liên quan bị bỏ, valid event không echo write | Adapter/event test có fake browser hoặc pure accept method |
| SSR/hydration | Không đọc `window` trên server; tránh markup mismatch | SSR integration test/hydration E2E |
| NgRx/SignalStore | Một owner writable; mutation đúng source, không tạo vòng | Reducer/effect tests, integration |
| Cache/security | Đổi auth scope không reuse result cũ | Test session generation, backend authz riêng |

Bài trình bày code test theo từng tầng, không giả định một test `expect(req.cancelled)` đã chứng minh mọi aspect của consistency.

## 21. Unit test codec: default, canonical equality và round-trip

### 21.1. Decode query thô từ Router

```ts
// catalog-url.model.spec.ts
import {
  Params,
  convertToParamMap
} from '@angular/router';
import {
  CatalogQuery,
  decodeCatalogQuery,
  encodeCatalogQuery,
  normalizeCatalogQuery,
  sameCatalogQuery
} from './catalog-url.model';

it('decode đầy đủ query hợp lệ', () => {
  const params = convertToParamMap({
    q: '  Angular   Signals  ',
    page: '2',
    sort: 'price'
  });

  expect(decodeCatalogQuery(params)).toEqual({
    q: 'angular signals',
    page: 2,
    sort: 'price'
  });
});

it('input page/sort không hợp lệ trở về default', () => {
  const decoded = decodeCatalogQuery(
    convertToParamMap({
      q: ' RxJS ',
      page: '-4',
      sort: 'unknown'
    })
  );

  expect(decoded).toEqual({
    q: 'rxjs',
    page: 1,
    sort: 'name'
  });
});

it('page lớn hơn giới hạn được clamp', () => {
  expect(
    decodeCatalogQuery(
      convertToParamMap({ page: '999' })
    ).page
  ).toBe(100);
});

it('query params mặc định không phải lưu trên URL', () => {
  expect(encodeCatalogQuery({
    q: 'rxjs',
    page: 1,
    sort: 'name'
  })).toEqual({
    q: 'rxjs',
    page: null,
    sort: null
  });
});
```

### 21.2. Round-trip giữ giá trị canonical, không giữ chuỗi thô

```ts
it('decode(encode(q)) = normalize(q)', () => {
  const original: CatalogQuery = {
    q: '  Angular   Signals  ',
    page: 2,
    sort: 'price'
  };

  const encoded = encodeCatalogQuery(original);

  // Router loại những query params mang null.
  const presentOnly = Object.fromEntries(
    Object.entries(encoded).filter(
      ([, value]) => value != null
    )
  ) as Params;

  const roundTrip = decodeCatalogQuery(
    convertToParamMap(presentOnly)
  );

  expect(roundTrip).toEqual(
    normalizeCatalogQuery(original)
  );
});

it('hai biểu diễn URL tương đương cho cùng canonical query', () => {
  const a = decodeCatalogQuery(convertToParamMap({
    q: 'RxJS ',
    page: '1',
    sort: 'name'
  }));

  const b = decodeCatalogQuery(convertToParamMap({
    q: 'rxjs'
  }));

  expect(sameCatalogQuery(a, b)).toBeTrue();
});
```

Ở test này, `convertToParamMap` nhận **giá trị đã decode** như Router API cung cấp; không phải tự truyền chuỗi percent-encoded rồi kỳ vọng hàm giải mã percent. Nếu cần test `%20`/`+` thực tế, dùng Router navigation với URL string trong integration test.

### 21.3. Thử thêm các edge cases

- `page='0'`, `'-3'`, `'001'`, `'1e3'`, `'2.5'`, `'NaN'`.
- `sort='PRICE'` so với `'price'` — contract của ví dụ phân biệt chữ hoa, sẽ fallback name.
- `q` toàn khoảng trắng → `q=''`.
- `q` nhiều dấu cách → normalize một dấu cách.
- Query unicode/emoji vượt giới hạn: đảm bảo giới hạn theo contract đã chọn.
- Duplicate query param keys `?q=a&q=b`: `ParamMap.get('q')` lấy giá trị đầu theo Angular; nếu backend cần multi-value thì dùng `getAll` và một codec khác.

## 22. Router test: draft không tự sửa URL, navigation là commit

Đây là **test cấp component** không cần HTTP: auth giữ trạng thái `signedOut`/`initializing` nên view không mở GET. Ta kiểm tra **wiring giữa Router và FormControl**.

### 22.1. RouterTestingHarness

```ts
// catalog-page.routing.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  provideRouter,
  Router
} from '@angular/router';
import {
  RouterTestingHarness
} from '@angular/router/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  CatalogPageComponent
} from './catalog-page.component';

describe('URL owns committed catalog query', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'catalog',
            component: CatalogPageComponent
          }
        ]),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('gõ draft không đổi URL; submit mới đổi URL', async () => {
    const harness = await RouterTestingHarness.create();

    const page = await harness.navigateByUrl(
      '/catalog?q=angular&page=2&sort=price',
      CatalogPageComponent
    );

    const router = TestBed.inject(Router);

    expect(page.filters()).toEqual({
      q: 'angular',
      page: 2,
      sort: 'price'
    });

    page.draftQuery.setValue('rxjs');

    expect(router.url).toBe(
      '/catalog?q=angular&page=2&sort=price'
    );
    expect(page.filters().q).toBe('angular');

    page.commitSearch();
    await harness.fixture.whenStable();

    expect(router.url).toBe('/catalog?q=rxjs');
    expect(page.filters()).toEqual({
      q: 'rxjs',
      page: 1,
      sort: 'name'
    });
  });

  it('điều hướng sang query trước cập nhật lại FormControl', async () => {
    const harness = await RouterTestingHarness.create();
    const page = await harness.navigateByUrl(
      '/catalog?q=rxjs',
      CatalogPageComponent
    );

    await TestBed.inject(Router).navigateByUrl(
      '/catalog?q=angular&page=2&sort=price'
    );
    await harness.fixture.whenStable();

    expect(page.filters()).toEqual({
      q: 'angular',
      page: 2,
      sort: 'price'
    });
    expect(page.draftQuery.value).toBe('angular');
  });
});
```

Test thứ hai **mô phỏng navigation tới một URL cũ**, chứng minh subscription Router trong component cập nhật query và draft. Nó **không thực sự bấm nút Back** của browser; cần một E2E/Router Location test riêng để kiểm chứng history stack, popstate và scroll restoration theo browser thực.

### 22.2. E2E Back/Forward nên kiểm tra gì?

Một kịch bản Playwright/Cypress có thể:

1. Đi trực tiếp `/catalog?q=angular&page=2&sort=price`.
2. Gõ rxjs (chưa submit): URL chưa đổi.
3. Submit: URL trở thành `/catalog?q=rxjs`.
4. Browser Back: URL và input đều trở về angular/page2/price.
5. Browser Forward: URL và input trở về rxjs/page1/name.
6. Mỗi navigation chỉ có **một request hiệu lực** cho query/session tương ứng; request trước bị hủy hoặc bị guard.
7. Nếu navigation bị guard từ chối, input committed/state không được giả là đã đổi URL.

**Không** test Back bằng `router.navigate` mà kết luận đã kiểm thử đầy đủ `history.back()`. Hai lớp có ý nghĩa khác nhau.

## 23. Test RxJS: hủy GET A, dùng B và logout

### 23.1. Kiểm tra policy latest-only độc lập với Router wiring

Để test operator mà không phụ thuộc lịch Angular Router, dùng `Subject<CatalogQuery>` mô phỏng decoded URL và `BehaviorSubject<AuthState>` mô phỏng phiên. Đây là unit test **semantics của pipeline**, không phải full integration component.

```ts
// catalog-query-stream.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  BehaviorSubject,
  Subject,
  combineLatest,
  map,
  of,
  switchMap,
  catchError
} from 'rxjs';
import {
  CatalogApi
} from './catalog.api';
import {
  CatalogQuery
} from './catalog-url.model';
import {
  AuthState
} from './session-context';

describe('Query + session → HTTP latest-only', () => {
  let api: CatalogApi;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    api = TestBed.inject(CatalogApi);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));

  it('query B hủy HTTP A; logout hủy HTTP đang chạy', () => {
    const query$ = new Subject<CatalogQuery>();
    const auth$ = new BehaviorSubject<AuthState>({
      kind: 'authenticated',
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 3
    });
    const seen: string[] = [];

    const subscription = combineLatest([
      query$,
      auth$
    ]).pipe(
      switchMap(([query, auth]) => {
        if (auth.kind !== 'authenticated') {
          return of('signedOut');
        }

        return api.search(query).pipe(
          map(rows => rows.map(row => row.id).join(',')),
          catchError(() => of('error'))
        );
      })
    ).subscribe(value => seen.push(value));

    query$.next({
      q: 'angular',
      page: 2,
      sort: 'price'
    });

    const reqA = http.expectOne(req =>
      req.url === '/api/catalog/search' &&
      req.params.get('q') === 'angular' &&
      req.params.get('page') === '2' &&
      req.params.get('sort') === 'price'
    );

    query$.next({
      q: 'rxjs',
      page: 1,
      sort: 'name'
    });

    expect(reqA.cancelled).toBeTrue();

    const reqB = http.expectOne(req =>
      req.url === '/api/catalog/search' &&
      req.params.get('q') === 'rxjs'
    );

    reqB.flush([
      {
        id: 'P-201',
        name: 'RxJS Operators',
        priceVnd: 190_000,
        stock: 6
      },
      {
        id: 'P-202',
        name: 'RxJS Streams',
        priceVnd: 230_000,
        stock: 2
      }
    ]);

    expect(seen).toEqual(['P-201,P-202']);

    query$.next({
      q: 'angular',
      page: 2,
      sort: 'price'
    });

    const reqC = http.expectOne(req =>
      req.url === '/api/catalog/search' &&
      req.params.get('q') === 'angular'
    );

    auth$.next({
      kind: 'signedOut',
      generation: 4
    });

    expect(reqC.cancelled).toBeTrue();
    expect(seen).toEqual(['P-201,P-202', 'signedOut']);

    subscription.unsubscribe();
  });
});
```

`reqA.cancelled===true` xác nhận **client unsubscribed HTTP** trong test. Không gọi `reqA.flush` sau cancellation để giả mô phỏng server A “vẫn trả”: `HttpTestingController` thường không cho flush cancelled test request như request active. Muốn test **outcome muộn từ nguồn khác**, dispatch trực tiếp vào reducer/guard (mục 24).

### 23.2. Kiểm tra một API lỗi không phá luồng query

Test phát query angular, trả HTTP 503 → view/error tương ứng; sau đó phát query rxjs, trả 200 → có rows P-201/P-202. `catchError` phải nằm **bên trong inner** của `switchMap` như code trên để stream query vẫn sống. Một lỗi không được biến thành “success empty”.

### 23.3. Marble diagram cho switchMap A/B

```ts
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs';

it('marble: A bị hủy trước khi emit, B mới được quan sát', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const url$ = hot('a---b------|', {
      a: 'angular',
      b: 'rxjs'
    });

    const getA$ = cold('------x|', { x: 'A' });
    const getB$ = cold('--y|', { y: 'B' });

    const result$ = url$.pipe(
      switchMap(q => q === 'angular' ? getA$ : getB$)
    );

    expectObservable(result$).toBe('------y----|', {
      y: 'B'
    });

    expectSubscriptions(getA$.subscriptions)
      .toBe('^---!');
    expectSubscriptions(getB$.subscriptions)
      .toBe('----^--!');
  });
});
```

A bị unsubscribe ở frame 4 khi URL B tới, trước emission A ở frame 6. B phát Y ở frame 6; outer URL hoàn tất ở frame 11. Marble chỉ minh họa **ordering/teardown của RxJS**, không kiểm chứng Router hay backend real.

### 23.4. Lưu ý về `toObservable(signal)`

Trong ứng dụng, `toObservable(session.current)` dựa trên Angular effect và có thể **coalesce/thông báo sau stabilization**, không phải một notification đồng bộ tuyệt đối trong cùng dòng lệnh logout. Vì vậy ở mục 7, callback HTTP còn đọc trực tiếp `this.session.current()` để không công bố thành công thuộc phiên đã thay; backend authz, reset cache shared và response metadata guard vẫn cần được thiết kế ở owner.

Nếu dự án yêu cầu hủy request **ngay đồng bộ** khi auth coordinator phát logout, có thể thiết kế notifier RxJS/command trực tiếp từ coordinator thay vì chỉ dựa vào lịch `toObservable`. Dù cách nào cũng không được coi client cancel là security boundary của server.

## 24. Test storage: hydrate, user write và external update không echo

### 24.1. Fake port và parser tests

```ts
// preferences.service.spec.ts
import {
  Component,
  inject
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  PreferencesService
} from './preferences.service';
import {
  PreferencesStoragePort,
  PREFERENCES_PORT
} from './preferences.port';
import {
  DEFAULT_PREFERENCES,
  decodeStoredPreferences,
  encodeStoredPreferences
} from './preferences.model';

class FakePreferencesPort implements PreferencesStoragePort {
  stored: string | null = null;
  writes: string[] = [];
  failWrite = false;

  read(): string | null {
    return this.stored;
  }

  write(raw: string): boolean {
    this.writes.push(raw);

    if (this.failWrite) return false;
    this.stored = raw;
    return true;
  }
}

@Component({
  standalone: true,
  template: `
    <p>{{ prefs.preferences().theme }}</p>
  `
})
class PreferencesHost {
  readonly prefs = inject(PreferencesService);
}

it('parser từ chối JSON sai schema và giá trị không hợp lệ', () => {
  expect(decodeStoredPreferences('{')).toBeNull();
  expect(decodeStoredPreferences('null')).toBeNull();
  expect(decodeStoredPreferences(JSON.stringify({
    schemaVersion: 1,
    value: { theme: 'dark', density: 'compact' }
  }))).toBeNull();
  expect(decodeStoredPreferences(JSON.stringify({
    schemaVersion: 2,
    value: { theme: 'neon', density: 'compact' }
  }))).toBeNull();

  expect(decodeStoredPreferences(encodeStoredPreferences({
    theme: 'dark',
    density: 'compact'
  }))).toEqual({
    theme: 'dark',
    density: 'compact'
  });
});
```

### 24.2. Hydration không viết ngược storage

```ts
describe('PreferencesService persistence directions', () => {
  let port: FakePreferencesPort;

  beforeEach(() => {
    port = new FakePreferencesPort();
    port.stored = encodeStoredPreferences({
      theme: 'dark',
      density: 'compact'
    });

    TestBed.configureTestingModule({
      providers: [
        PreferencesService,
        {
          provide: PREFERENCES_PORT,
          useValue: port
        }
      ]
    });
  });

  it('hydrate read-only rồi user change mới ghi', async () => {
    const fixture = TestBed.createComponent(PreferencesHost);
    const service = fixture.componentInstance.prefs;

    fixture.detectChanges();
    await fixture.whenStable();

    // afterNextRender được chạy trong browser test environment.
    expect(service.preferences()).toEqual({
      theme: 'dark',
      density: 'compact'
    });
    expect(port.writes).toEqual([]);

    service.setTheme('light');

    expect(service.preferences().theme).toBe('light');
    expect(port.writes.length).toBe(1);
    expect(decodeStoredPreferences(port.writes[0])).toEqual({
      theme: 'light',
      density: 'compact'
    });
  });

  it('external change chỉ đổi RAM, không echo setItem', async () => {
    const fixture = TestBed.createComponent(PreferencesHost);
    const service = fixture.componentInstance.prefs;
    fixture.detectChanges();
    await fixture.whenStable();

    const before = port.writes.length;

    service.acceptExternal(encodeStoredPreferences({
      theme: 'light',
      density: 'comfortable'
    }));

    expect(service.preferences()).toEqual({
      theme: 'light',
      density: 'comfortable'
    });
    expect(port.writes.length).toBe(before);
  });

  it('storage write thất bại không rollback preference UI', async () => {
    const fixture = TestBed.createComponent(PreferencesHost);
    const service = fixture.componentInstance.prefs;
    fixture.detectChanges();
    await fixture.whenStable();

    port.failWrite = true;
    service.setTheme('light');

    expect(service.preferences().theme).toBe('light');
    expect(service.persistenceFailed()).toBeTrue();
  });
});
```

**Phạm vi test:** Đây là test browser để `afterNextRender` chạy. Với SSR test, callback không chạy trên server; port trả null/false và không được truy cập `window`. Nếu project dùng chế độ test/hydration đặc biệt, cần flush render hooks theo harness của Angular version tương ứng; không biến timing của test runner thành một giả định về production.

### 24.3. Test một event key khác bị bỏ qua

Adapter `PreferencesTabSync` ở mục 14 lọc theo cả `event.key` và `event.storageArea`. Có thể tạo `StorageEvent` trong browser test và dispatch qua `window.dispatchEvent`; tuy nhiên test đơn vị `PreferencesService.acceptExternal` quan trọng hơn vì chứng minh **không echo write**. Trong E2E hai tab, nên kiểm tra Tab B chọn light thì Tab A cập nhật theme, không tạo vòng ghi, và invalid JSON bị bỏ.

### 24.4. Test thứ tự khi người dùng thao tác trước hydrate

Với yêu cầu tương tác sớm, thêm một test: trước `afterNextRender`, user gọi `setTheme('dark')`; khi hydrated snapshot cũ “light” được đọc sau đó, state **không được quay về light**. Code minh họa mục 13 **chưa thêm dirty flag**, nên đây là **test cần bổ sung khi product yêu cầu tương tác trước hydrate**. Không tuyên bố ví dụ hiện tại đã qua case ấy.

## 25. Pure guard test: kết quả query/phiên cũ bị từ chối

Một luồng chỉ dùng `switchMap` ở component có thể không có shared reducer. Nhưng với NgRx Store/cache có nhiều producers, kiểm tra guard một cách độc lập.

```ts
// catalog-request-guard.spec.ts
import {
  acceptResult,
  CachedSearchResultState,
  SearchRequestStamp
} from './catalog-request-guard';

const stampA: SearchRequestStamp = {
  queryKey: JSON.stringify(['angular', 2, 'price']),
  requestId: 'A',
  scopeKey: 'ACCOUNT-A/TENANT-1',
  generation: 3
};

const stampB: SearchRequestStamp = {
  queryKey: JSON.stringify(['rxjs', 1, 'name']),
  requestId: 'B',
  scopeKey: 'ACCOUNT-A/TENANT-1',
  generation: 3
};

it('response A không thể ghi đè request B đang active', () => {
  const pendingB: CachedSearchResultState = {
    active: stampB,
    rows: [],
    status: 'loading'
  };

  const ignored = acceptResult(
    pendingB,
    stampA,
    [
      { id: 'P-102',
        name: 'Angular Performance',
        priceVnd: 240_000,
        stock: 4 }
    ]
  );

  expect(ignored).toBe(pendingB);
  expect(ignored.active).toEqual(stampB);
  expect(ignored.rows).toEqual([]);
});

it('outcome đúng B được nhận, outcome A-gen3 không qua phiên mới', () => {
  const pendingB: CachedSearchResultState = {
    active: stampB,
    rows: [],
    status: 'loading'
  };

  const successB = acceptResult(
    pendingB,
    stampB,
    [
      { id: 'P-201',
        name: 'RxJS Operators',
        priceVnd: 190_000,
        stock: 6 }
    ]
  );

  expect(successB.status).toBe('success');
  expect(successB.rows[0].id).toBe('P-201');

  const pendingNewSession: CachedSearchResultState = {
    active: {
      ...stampA,
      requestId: 'D',
      scopeKey: 'ACCOUNT-B/TENANT-1',
      generation: 5
    },
    rows: [],
    status: 'loading'
  };

  expect(
    acceptResult(
      pendingNewSession,
      stampA,
      successB.rows
    )
  ).toBe(pendingNewSession);
});
```

Đây là phép test thuần **correlation**, không cần TestBed/Router/HTTP. Khi triển khai reducer thật, outcome phải mang đúng metadata **capture trước request**, và reducer phải biết session hiện hành hoặc đã clear active ID khi session đổi.

## 26. Bài thực hành: URL, Back, storage tab khác và logout

### 26.1. Đề bài — một màn hình với hai chủ sở hữu độc lập

Ứng dụng có:

- URL là owner của `q/page/sort`; default `q=''`, `page=1`, `sort='name'`.
- Draft query ở FormControl, chỉ commit khi nhấn Tìm. Khi submit từ khóa mới, page reset 1 và sort reset name.
- Auth coordinator bắt đầu với user A/T1 `generation=3`.
- HTTP search GET latest-only theo URL + session; request khác phải cancel; callback cũ không được ghi vào shared Store.
- Preference owner Signal: `theme/density`. LocalStorage chỉ là persisted copy, schemaVersion 2.
- LocalStorage ban đầu có `theme='dark'` và `density='compact'`.
- Một tab khác có thể phát storage event, được validate và cập nhật preference **không write-back**.
- Logout chuyển `scopeKey=null`/generation4; login B/T1 generation5.
- Hai giá VND trong kết quả rxjs là **giá hiển thị minh họa**: P-201=190.000, P-202=230.000.

### 26.2. Timeline sự kiện

| Mốc | Sự kiện |
| --- | --- |
| T0 | Browser mở `/catalog?q=angular&page=2&sort=price`; auth A/gen3; storage theme dark/compact |
| T1 | GET A cho angular/page2/price bắt đầu nhưng chưa hoàn tất |
| T2 | User gõ `rxjs` trong FormControl, **chưa** submit |
| T3 | User submit, URL đổi `/catalog?q=rxjs`; GET B bắt đầu; GET A bị unsubscribe |
| T4 | GET B trả P-201=190.000 VND, P-202=230.000 VND |
| T5 | Một nguồn khác dispatch outcome GET A cho P-102 muộn |
| T6 | User nhấn browser Back → URL quay lại angular/page2/price, GET C bắt đầu |
| T7 | User logout; auth signedOut/gen4 khi GET C còn pending |
| T8 | User B/T1 login gen5; URL vẫn angular/page2/price |
| T9 | Tab khác đổi storage theme light/density comfortable |
| T10 | Tab khác gửi JSON storage sai schema version |
| T11 | User bấm Forward → URL `/catalog?q=rxjs` trong session B/gen5 |
| T12 | Một outcome C từ session A/gen3 bị phát tới root Store muộn |

### 26.3. Câu hỏi

1. T0, xác định canonical owner của `q/page/sort` và của `theme/density`. Những dữ kiện nào được lấy từ storage?
2. T1–T2, URL có được đổi khi user mới gõ rxjs chưa? HTTP A còn thuộc committed query nào?
3. T3, mã hóa canonical URL như thế nào? Vì sao `page` và `sort` không cần lưu default trong URL?
4. T4, màn hình cần hiển thị bao nhiêu dòng, với ID nào? Tổng **đơn giá minh họa** của hai sản phẩm là bao nhiêu?
5. T5, tại sao outcome A không được thay rows hiện hành? Chọn guard nào nếu cache nằm trong root NgRx Store?
6. T6, Back phải cập nhật những thứ gì? FormControl đang là draft hay committed query?
7. T7, vì sao chỉ reset UI state mà không cancel GET là chưa đủ? `toObservable(sessionSignal)` có hoàn toàn synchronous không?
8. T8, user B có được reuse GET C của A nếu URL và ID sản phẩm giống nhau không?
9. T9, Tab A xử lý event storage như thế nào để đổi theme mà không setItem ngược?
10. T10, parser và preference owner phải xử lý JSON sai schema thế nào?
11. T11, Forward đổi URL ra sao, request mới dùng session nào?
12. T12, outcome GET C cũ phải bị từ chối theo những metadata nào?
13. Nếu Query A có `page=2` và Query B có `page=1` nhưng cùng `q`, dùng cache key chỉ chứa `q` có đúng không?
14. Nếu có `lastQuery=ngrx` trong storage nhưng URL là `?q=angular`, giá trị nào thắng?
15. Viết test `decode(encode(query)) = normalize(query)` và `sameCatalogQuery`.
16. Viết test user gõ draft chưa submit rồi nhấn Back, bảo đảm không có writable Signal độc lập ghi URL ngược.
17. Viết test `HttpTestingController` cho GET A bị hủy sau B, và reducer guard cho outcome A tới muộn.
18. Viết test localStorage hydration không gọi `write` và external event không echo.
19. Nếu chuyển sang SignalStore, field nào là `withState`, field nào là `withComputed`, side effect nào thuộc `withMethods/rxMethod`?
20. Nếu chuyển sang NgRx Store, RouterStore nên giữ vai trò gì? Persistence nên nằm trong reducer, selector hay Effect?
21. Có thể đưa auth token vào URL hoặc localStorage để “đồng bộ tất cả” không?
22. Nếu trang dùng SSR và storage dark nhưng server render light, cần chính sách hydration như thế nào?

## 27. Đáp án thực hành và phân tích timeline

| Mốc | URL canonical / form | HTTP / shared result | Preference / auth |
| --- | --- | --- | --- |
| T0 | URL angular/page2/price; form angular | Chưa có result | Auth A/gen3; hydrate dark/compact từ storage |
| T1 | URL không đổi | GET A angular/page2/price đang loading | A/gen3 |
| T2 | URL vẫn angular; **draft rxjs** | A vẫn đang chạy | Không thay preference |
| T3 | URL `?q=rxjs`; form rxjs | Cancel A, GET B cho rxjs/page1/name | A/gen3 |
| T4 | URL rxjs | B success: P-201/P-202, hai rows | A/gen3 |
| T5 | URL rxjs | Outcome A bị bỏ vì `requestId/queryKey` không khớp | A/gen3 |
| T6 | URL angular/page2/price; form angular | GET C bắt đầu cho URL khôi phục | A/gen3 |
| T7 | URL vẫn angular; form angular | C bị cancel khi auth emission tới; không cho công bố data private | SignedOut/gen4 |
| T8 | URL vẫn angular | GET D mới theo quyền B; không reuse GET C của A | B/T1 gen5 |
| T9 | URL không đổi | Không đổi query/result | Preference chuyển light/comfortable, **0 echo write** |
| T10 | URL không đổi | Không đổi | JSON sai schema bị bỏ, giữ light/comfortable |
| T11 | URL `?q=rxjs`; form rxjs | Cancel D, GET E cho B/gen5/query rxjs | B/gen5 |
| T12 | URL rxjs | Outcome C thuộc A/gen3 bị guard bỏ | B/gen5 |

### 27.1. Vì sao T2 không phải lỗi nhất quán?

T2 có **hai giá trị khác nhau theo chủ ý**: form draft rxjs chưa submit và URL committed query angular. Không có hai writable owners của cùng một dữ kiện. Người dùng đang soạn ý định mới nhưng chưa commit; HTTP A vẫn đúng cho URL hiện hành.

### 27.2. Vì sao T6–T7 cần cả cancel và guard?

T6 Back khiến Router phát lại angular/page2/price và HTTP C bắt đầu. T7 logout phải dừng producer HTTP; đồng thời nếu có root Cache/Store và một outcome khác vẫn dispatch, guard `requestId, queryKey, scopeKey, generation` sẽ loại bỏ response A cũ. `toObservable(sessionSignal)` có lịch phát sau stabilization; không được suy nó cắt request đồng bộ ngay trong mọi hoàn cảnh. Backend authz và clear private cache là bắt buộc.

### 27.3. Vì sao preference T9 không gây navigation?

Theme/density không thuộc hợp đồng `q/page/sort` của URL. `PreferencesService.acceptExternal` nhận storage event đã validate rồi cập nhật Signal, không gọi `router.navigate`, không gọi lại `localStorage.setItem`. Một thay đổi preference không nên tạo history entry hoặc GET catalog.

### 27.4. Kết quả phép tính minh họa

Ở T4, B trả **2 sản phẩm**: P-201 giá **190.000 VND**, P-202 giá **230.000 VND**. Tổng đơn giá nếu lấy mỗi món một đơn vị là **420.000 VND**; đây chỉ là phép cộng số giá hiển thị, **không phải tổng đơn hàng** vì chưa có phí, thuế, giảm giá, ràng buộc tồn kho và xác nhận backend.

### 27.5. Phân loại state khi dùng NgRx/SignalStore

- **Query shareable:** Router URL canonical; NgRx RouterStore là mirror/projection, SignalStore có thể đọc URL qua coordinator nhưng không là writable owner thứ hai.
- **Form draft:** FormControl hoặc local Signal/SignalStore chỉ cho trạng thái **chưa commit**, có hành động submit rõ.
- **Preferences:** SignalStore `withState` hoặc NgRx feature reducer là một owner. `isDark`/`isCompact` thuộc `withComputed`/selector.
- **Persistence:** SignalStore method hoặc NgRx Effect nghe **user intent đã commit**, không nằm trong `computed`/reducer.
- **HTTP result:** queryKey/requestId/scope/generation từ lúc bắt đầu; stale guard ở điểm ghi Store nếu có shared mutable result.
- **Auth:** coordinator đáng tin và backend, không do URL/storage quyết định.

### 27.6. Tự chấm: các điều kiện tối thiểu

Bài làm đạt khi: URL thực quyết định committed query; Back và Forward khôi phục form/HTTP đúng URL; user draft chưa submit không ghi URL; GET A không làm bẩn kết quả B; logout/đổi scope clear private state; hydration không tạo write-back; event tab khác không echo; sai schema không crash; không persist token/PII; có test codec, cancellation, reducer guard và storage fake port.

## 28. Các anti-pattern gây split-brain state

### 28.1. Một writable `filters` và một URL cùng được phép ghi

Hai bên cạnh tranh, Back có thể bị effect write-back phủ mất. **Giải pháp:** Router canonical, filter Signal là projection; form chưa submit là draft khác nghĩa.

### 28.2. `route.snapshot.queryParamMap` là nguồn duy nhất trong component reuse

Snapshot chỉ chụp một thời điểm. **Giải pháp:** subscribe `queryParamMap`/Router state reactive, kiểm thử Back/Forward.

### 28.3. `distinctUntilChanged()` mặc định trên object mới decode

So reference nên query không đổi nghĩa vẫn có thể phát lại. **Giải pháp:** so canonical fields hoặc stable key.

### 28.4. Đẩy mọi key từ storage vào URL lúc hydrate

Stored lastQuery có thể phủ deep link người dùng mở. **Giải pháp:** URL thắng, optional restore chỉ khi URL thiếu hoàn toàn và chỉ một lần bằng replaceUrl.

### 28.5. Form valueChanges → Router và Router → Form mà không có contract

Dễ gây feedback, history spam và pending debounce ghi đè Back. **Giải pháp:** submit commit; nếu live search, thiết kế debounce/cancel và `replaceUrl` rõ.

### 28.6. Lạm dụng `queryParamsHandling:'merge'`

Giữ tham số lạ/nhạy cảm/tracking. **Giải pháp:** whitelist owner, replace mặc định hoặc xóa có chủ ý.

### 28.7. Lưu loading/error/results vào URL

Các field này là lifecycle bất đồng bộ, không phải navigation state. **Giải pháp:** URL chỉ chứa intent shareable; view model phản ánh request owner.

### 28.8. HTTP A trả sau B nhưng ghi vào root Store không guard

`switchMap` ở view khác không bảo vệ outcome từ nguồn thứ hai. **Giải pháp:** requestId/queryKey/session generation guard tại reducer/owner.

### 28.9. Đọc session qua `toObservable(signal)` rồi giả nó đồng bộ tuyệt đối

NgRx/Angular interop có scheduling/coalescing; callback HTTP có thể xen giữa signal set và observable emission. **Giải pháp:** guard current auth khi công bố, đồng thời notifier/cancel chủ động theo policy, clear cache và backend authz.

### 28.10. Ghi localStorage trong reducer hoặc selector

Reducer/selector không còn thuần, SSR có thể lỗi, DevTools replay gây side effect. **Giải pháp:** persistence port qua method/Effect.

### 28.11. Hydrate storage rồi write lại mỗi lần start

Gây side-effect thừa và khó kiểm soát cross-tab. **Giải pháp:** hydrate read-only, user change mới write.

### 28.12. Đọc `JSON.parse` không validate schema

Giá trị cũ/hỏng có thể khiến template crash hoặc cập nhật sai state. **Giải pháp:** versioned codec và fallback có kiểm thử.

### 28.13. Truy cập `window.localStorage` ở module top-level

SSR và sandbox browser policy có thể fail. **Giải pháp:** browser port + `PLATFORM_ID`, `try/catch`, hydration policy.

### 28.14. Coi `storage` event là một event bus đáng tin

Không có transaction, exactly-once hay global ordering giữa tabs. **Giải pháp:** chỉ dùng cho preference best-effort; dữ liệu nhạy cảm/cross-device dùng backend revision.

### 28.15. Event external được nhận rồi ghi lại storage

Có thể tạo echo, churn hoặc xung đột tab. **Giải pháp:** `acceptExternal` chỉ cập nhật owner RAM, không write.

### 28.16. Coi timestamp browser là version authoritative

Clock có thể lệch; event reorder. **Giải pháp:** backend revision/ETag hoặc protocol conflict chính thức khi cần bảo đảm.

### 28.17. Lưu token/PII trong URL hoặc localStorage vì “tiện đồng bộ”

URL có lịch sử/log/referrer; localStorage có thể bị JavaScript cùng origin đọc. **Giải pháp:** privacy/auth security architecture, server access checks.

### 28.18. Cache key chỉ có query text

Bỏ page/sort/scope/locale làm reuse sai. **Giải pháp:** key gồm mọi chiều ảnh hưởng response và auth partition.

### 28.19. Hai writable copies bằng Angular effect hai chiều

`Store → SignalStore → Store` hoặc `Router → Signal → Router` tạo vòng và thứ tự cập nhật khó dự đoán. **Giải pháp:** chọn owner; projection chỉ đọc và intent một chiều.

### 28.20. Cho rằng đổi URL đã rollback HTTP POST

Navigation/cancel client không undo server mutation. **Giải pháp:** idempotency, backend transaction, optimistic concurrency và retry đúng nghiệp vụ.

## 29. Checklist thiết kế và nguồn tham khảo

Trước khi merge tính năng đồng bộ URL/storage, hãy hỏi:

- **Canonical owner:** mỗi field có đúng một chủ sở hữu chưa? Đã phân biệt committed state và draft?
- **URL contract:** field nào thật sự bookmark/share được, field nào không nên hiện trong URL?
- **Codec:** decode/encode thuần, default rõ, limit, validation, round-trip và equality?
- **Navigation:** submit/sort/page tạo history entry hay replace? Canonicalize có idempotent?
- **Merge:** có vô tình giữ query param ngoài whitelist hoặc làm rơi param route khác?
- **Back/Forward:** component reuse có đọc `queryParamMap` reactive và cập nhật form?
- **Async:** request có được điều khiển bởi **decoded URL + auth**, không phải hai filter owners?
- **Cancellation:** URL/phiên mới có dừng GET cũ? Đã chọn flattening operator đúng semantics?
- **Guard:** có cần requestId/queryKey/scopeKey/generation tại shared Store reducer?
- **Auth:** session từ coordinator, không tin URL/storage; backend tiếp tục authz?
- **Error:** HTTP lỗi không bị coi là success empty; outer request stream có còn sống?
- **Storage:** có phân biệt persisted copy với canonical state trong RAM?
- **Hydration:** schema/version valid, không ghi ngược vô điều kiện, không đè user input mới?
- **SSR:** browser-only API có port/guard, after-render/cookie strategy rõ?
- **Failures:** Quota/SecurityError không crash, UI báo trạng thái chưa persist nếu cần?
- **Tabs:** storage event key/area được lọc, handler cleanup, accept external không echo?
- **Conflicts:** đã nói rõ consistency guarantee, tránh gọi Date.now là version server?
- **Privacy:** không lưu secret/PII nhạy cảm vào URL/storage; cache private xóa đúng scope?
- **NgRx:** RouterStore là mirror, reducer thuần, persist bằng Effect chỉ trên user update?
- **SignalStore:** method làm cổng ghi, persistence không nằm trong computed?
- **Tests:** codec invalid/default, Back/Forward, cancellation, stale guard, hydration, storage event, logout và SSR?
- **Lifecycle:** component/route/root ownership và refCount/cancellation có được xác định?
- **Data freshness:** URL/query đúng không đồng nghĩa backend data chưa hết hạn; cache TTL/ETag/invalidation riêng?

### Tài liệu chính thức

- [Angular Router — Read route state](https://angular.dev/guide/routing/read-route-state).
- [Angular Router — Navigate to routes](https://angular.dev/guide/routing/navigate-to-routes).
- [Angular Router — ActivatedRoute](https://angular.dev/api/router/ActivatedRoute).
- [Angular Router — NavigationExtras](https://angular.dev/api/router/NavigationExtras).
- [Angular Router — RouterTestingHarness](https://angular.dev/api/router/testing/RouterTestingHarness).
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms).
- [Angular — Signals](https://angular.dev/guide/signals).
- [Angular — RxJS interop (toSignal/toObservable/takeUntilDestroyed)](https://angular.dev/ecosystem/rxjs-interop).
- [Angular — SSR and hydration](https://angular.dev/guide/ssr).
- [Angular — afterNextRender](https://angular.dev/api/core/afterNextRender).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged).
- [NgRx — Router Store](https://ngrx.io/guide/router-store).
- [NgRx — Store selectors](https://ngrx.io/guide/store/selectors).
- [NgRx — Effects](https://ngrx.io/guide/effects).
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store).
- [MDN — Window: storage event](https://developer.mozilla.org/en-US/docs/Web/API/Window/storage_event).
- [MDN — Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API).

**Ghi nhớ:** Không cần đồng bộ tất cả mọi thứ theo hai chiều để có UI nhất quán. **URL là owner của query đã commit; FormControl chỉ giữ draft; readonly Signal/selector phản chiếu URL; HTTP kết quả phụ thuộc URL và session.** **Preference owner** giữ theme/density đang dùng; **storage chỉ lưu bản sao** và hydrate/nhận event có kiểm soát. `switchMap` dừng request không còn liên quan, correlation guard ngăn outcome cũ ghi shared state, backend vẫn kiểm tra quyền và dữ liệu authoritative. Mọi đường ghi đều nên đi từ **user intent hoặc external event đã validate → một owner → projections/persistence**, không đi vòng `URL ↔ writable Signal ↔ Store ↔ storage`.
