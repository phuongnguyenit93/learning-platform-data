# Thiết kế cache theo tham số truy vấn và danh tính người dùng

Một trang Angular hiển thị danh sách sản phẩm. Người dùng A tìm “angular” ở trang 1; người dùng B đăng nhập sau đó và tìm đúng từ khóa ấy. Nếu cache chỉ dùng khóa `/api/products?q=angular`, B có thể nhận dữ liệu của A dù API server đã có phân quyền đúng. Ngược lại, nếu cache tạo mới cho mọi lần subscribe, hai component cùng hỏi một truy vấn có thể gửi hai request HTTP không cần thiết.

Bài thuộc chương **Chia sẻ và cache** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung vào tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ, bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Chủ đề của bài là **thiết kế khóa và vòng đời cache theo toàn bộ tham số truy vấn cùng danh tính/phạm vi quyền của người dùng**, không chỉ thêm `shareReplay(1)` vào bất kỳ Observable nào.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **chia sẻ subscription đang chạy** với **lưu kết quả để dùng lại trong tương lai**.
2. Thiết kế khóa cache từ endpoint, tham số truy vấn có ý nghĩa, người dùng, tenant, phiên, phạm vi quyền và những chiều dữ liệu như locale khi cần.
3. Tránh lỗi **cross-user/cross-tenant cache leakage** và việc dùng lại dữ liệu sau logout, đổi quyền hoặc đổi tài khoản.
4. Tạo cache bộ nhớ trong service Angular bằng `Map`, `defer`, `shareReplay`, TTL tính từ lúc nhận kết quả, giới hạn số entry và invalidation.
5. Giải thích đường đi của request khi có nhiều subscriber, khi subscriber cuối rời màn hình, khi source complete, error và khi cache hết hạn.
6. Kết hợp cache với `switchMap`, `AsyncPipe`/`toSignal` và NgRx mà không để response cũ gắn nhầm vào query/người dùng mới.
7. Kiểm thử in-flight deduplication, phân vùng khóa, lỗi không bị cache, hủy request và làm mới dữ liệu.

## 2. Trước hết: cache điều gì và cho ai?

Giả định hệ thống cung cấp endpoint:

```text
GET /api/products?q=angular&category=book&page=1&pageSize=20&sort=relevance
Authorization: <thông tin xác thực do client gửi theo cấu hình bảo mật>
```

Dữ liệu trả về **có thể phụ thuộc vào**:

- Từ khóa `q`: “angular” khác “rxjs”.
- Danh mục `category`: `book` khác `tool`.
- Phân trang `page`, `pageSize`: trang 1 và trang 2 không dùng chung kết quả.
- Sắp xếp `sort`: `relevance` khác `priceAsc`.
- Danh tính người dùng `accountId`: cùng URL nhưng quyền xem, giá, sở hữu hoặc thông tin cá nhân có thể khác nhau.
- Tenant/organization `tenantId` trong ứng dụng đa khách hàng.
- Phạm vi phân quyền `permissionsVersion` hoặc dấu mốc quyền tương ứng: quyền đã thay đổi thì snapshot cũ có thể không còn hợp lệ.
- Phiên đăng nhập `sessionGeneration`: giúp không dùng lại snapshot của phiên đã thoát, kể cả đăng nhập lại cùng tài khoản.
- Ngôn ngữ `locale`, tiền tệ, feature flags hoặc khu vực nếu **chúng thật sự làm thay đổi response**.

Không phải endpoint nào cũng cần mọi chiều trên. Nguyên tắc thiết kế là: **hai yêu cầu chỉ được trỏ vào cùng cache entry khi ứng dụng có cơ sở bảo đảm chúng có cùng ngữ nghĩa dữ liệu và cùng phạm vi truy cập**.

### 2.1. Một bảng khóa đúng/sai

| Cặp yêu cầu | Có nên dùng chung entry? | Lý do |
| --- | --- | --- |
| Cùng user, tenant, phiên, quyền và cùng query đã chuẩn hóa | Có thể | Cùng danh tính và cùng kết quả dự kiến trong TTL |
| Cùng user, cùng query nhưng khác `page` | Không | Hai trang kết quả khác nhau |
| Cùng user, cùng query nhưng khác `sort` | Không | Thứ tự kết quả khác |
| Cùng URL nhưng khác `accountId` | Không | Nguy cơ lộ dữ liệu giữa tài khoản |
| Cùng account nhưng khác tenant | Không | Phân tách dữ liệu tổ chức |
| Cùng account/tenant, quyền vừa đổi | Không | Snapshot trước đó có thể chứa dữ liệu không còn được phép xem |
| Cùng account đăng nhập lại sau logout | Không nên dùng snapshot phiên trước | Phiên mới và chính sách làm sạch dữ liệu |
| Query chữ hoa và chữ thường | Chỉ khi backend coi tương đương | Chuẩn hóa quá mức có thể ghép hai truy vấn khác nhau |
| Query có khoảng trắng đầu/cuối | Chỉ khi server cũng bỏ qua khoảng trắng đó | Chuẩn hóa phải khớp hợp đồng API |
| Cùng dữ liệu nhưng khác `locale` và response được dịch | Không | Nội dung hiển thị theo ngôn ngữ khác |

**Không dùng tên người hiển thị, email hoặc chuỗi token đăng nhập làm khóa cache.** Email có thể thay đổi và là dữ liệu cá nhân; token là bí mật không được đưa vào URL, key log hoặc telemetry. Hãy dùng một định danh nội bộ ổn định cho người dùng và một **generation/epoch không nhạy cảm** để phân biệt phiên, kết hợp thông tin tenant/quyền đã được hệ thống xác thực.

## 3. Phân biệt sharing và caching trong RxJS

Trong Angular, `HttpClient.get` thường là **Observable lạnh**: tạo Observable chưa gửi request; mỗi subscription có thể kích hoạt một request mới.

```ts
const products$ = http.get<ProductPage>('/api/products');

products$.subscribe(); // Request #1.
products$.subscribe(); // Request #2, nếu không có chia sẻ.
```

Có ít nhất ba chiến lược khác nhau:

| Chiến lược | Khi hai subscriber cùng đến | Khi subscriber mới đến sau HTTP thành công | Vòng đời |
| --- | --- | --- | --- |
| Không chia sẻ | Có thể gửi hai HTTP | Gửi HTTP mới | Mỗi subscription tự quản lý |
| `share()` | Có thể chia sẻ một upstream khi cùng đang hoạt động | Thường subscribe nguồn mới sau completion/reset | Phù hợp chia sẻ live execution, không mặc định lưu snapshot cho người đến sau |
| `shareReplay({bufferSize:1,refCount:true})` | Chia sẻ upstream và replay giá trị mới nhất | Với nguồn HTTP complete thành công, có thể replay response đã giữ | Cache một giá trị của **một instance Observable**, không tự tạo khóa theo user/query |

`shareReplay` chia sẻ **một nguồn cụ thể**. Nó không tự biết rằng `/api/products?page=1` và `/api/products?page=2` phải khác nhau, cũng không biết người dùng đã logout.

### 3.1. Ví dụ chia sẻ một HTTP snapshot

```ts
import { shareReplay } from 'rxjs';

const profile$ = http.get<Profile>('/api/profile').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

profile$.subscribe(profile => console.log('A:', profile.id));
profile$.subscribe(profile => console.log('B:', profile.id));
```

Nếu hai subscriber dùng đúng **cùng `profile$` instance** khi request đang chạy, họ chia sẻ một HTTP upstream. Khi request hoàn tất, giá trị thành công có thể được replay cho người đến sau mà không gửi request mới.

**Vấn đề:** nguồn `profile$` trên vẫn mang phạm vi người dùng tại thời điểm request. Nếu giữ nó trong root service và dùng lại sau khi tài khoản đổi, nó có thể trả về hồ sơ cũ. `shareReplay` xử lý cơ chế chia sẻ, **không xử lý phân quyền hoặc invalidation**.

### 3.2. `refCount` không phải TTL

Với `refCount: true`, khi **tất cả subscribers rời đi trước khi nguồn hoàn tất**, subscription upstream thường bị hủy. Đối với HTTP Angular, điều đó thường ngắt request ở phía client.

Nhưng đối với một HTTP đã complete thành công, replay buffer có thể tiếp tục giữ response trong instance Observable, kể cả khi không còn subscriber. `refCount: true` không đồng nghĩa “xóa cache ngay khi subscriber cuối unsubscribe”.

Do đó cần phân biệt:

- **Subscription lifetime:** ai đang nghe, khi nào upstream bị unsubscribe?
- **Cache entry lifetime:** entry còn có thể được lookup bao lâu, khi nào bị xóa?
- **Data freshness:** response từ lúc nào, có còn đúng không?
- **Authorization lifetime:** có còn được phép đưa response đó tới người dùng hiện hành không?

Một thiết kế an toàn giải quyết từng vấn đề bằng cơ chế riêng.

## 4. Khóa cache phải tái lập được và đúng ngữ nghĩa

Một lỗi thường gặp là dùng `JSON.stringify(queryObject)` mà không chuẩn hóa cấu trúc, hoặc ghép chuỗi thô không có dấu phân cách:

```ts
// PHẢN VÍ DỤ: thiếu tenant, phiên, quyền và có thể trùng tên.
const key = userId + search + page;

// PHẢN VÍ DỤ: object được tạo theo thứ tự thuộc tính khác nhau.
const a = JSON.stringify({ page: 1, search: 'angular' });
const b = JSON.stringify({ search: 'angular', page: 1 });
// Hai chuỗi có thể khác nhau dù query cùng ý nghĩa.
```

Dùng tuple có **thứ tự cố định**, kiểu rõ ràng và đầy đủ chiều có ảnh hưởng tới response:

```ts
interface AccessScope {
  accountId: string;
  tenantId: string;
  permissionsVersion: string;
  sessionGeneration: number;
  locale: string;
}

type SortOrder = 'relevance' | 'priceAsc';

interface ProductQuery {
  search: string;
  category: string | null;
  page: number;
  pageSize: number;
  sort: SortOrder;
}

function scopeKey(scope: AccessScope): string {
  return JSON.stringify([
    scope.accountId,
    scope.tenantId,
    scope.permissionsVersion,
    scope.sessionGeneration,
    scope.locale
  ]);
}

function productCacheKey(
  scope: AccessScope,
  query: ProductQuery
): string {
  return JSON.stringify([
    'GET /api/products', // Namespace endpoint/kiểu tài nguyên.
    scopeKey(scope),
    query.search,
    query.category,
    query.page,
    query.pageSize,
    query.sort
  ]);
}
```

`JSON.stringify` trên mảng với thứ tự trường cố định giúp tránh lệ thuộc thứ tự tạo thuộc tính của object. Kiểu `'GET /api/products'` là một namespace; nếu có biến thể API v2 hoặc endpoint trả dữ liệu khác, cần khóa/version khác.

**Cảnh báo về danh tính:** `AccessScope` chỉ phục vụ **phân vùng cache ở client**, không phải chứng cứ phân quyền. Backend vẫn phải xác thực thông tin phiên/token và áp dụng kiểm soát truy cập. Không cho user tự nhập `accountId` rồi coi đó là quyền xem dữ liệu của tài khoản ấy.

### 4.1. Chuẩn hóa đúng, không chuẩn hóa bừa

Ví dụ server quy định từ khóa tìm kiếm được trim, `page` bắt đầu từ 1 và `pageSize` tối đa 100. Hãy áp dụng **cùng quy tắc** trước khi gửi request và tạo key:

```ts
function normalizeQuery(raw: ProductQuery): ProductQuery {
  const page = Number.isFinite(raw.page)
    ? Math.max(1, Math.trunc(raw.page))
    : 1;

  const pageSize = Number.isFinite(raw.pageSize)
    ? Math.min(100, Math.max(1, Math.trunc(raw.pageSize)))
    : 20;

  return {
    search: raw.search.trim(),
    category: raw.category,
    page,
    pageSize,
    sort: raw.sort
  };
}
```

Không tự `toLowerCase()` nếu server xử lý phân biệt hoa/thường, vì khi ấy `Angular` và `angular` có thể khác nghĩa. Tương tự, đừng biến `null` và `''` thành một giá trị trong key nếu API phân biệt “không lọc danh mục” với “lọc danh mục rỗng”.

Mọi tham số có ảnh hưởng tới kết quả phải xuất hiện trong key. Nếu API thêm `currency` hay `warehouseId` mà key không cập nhật, cache sẽ âm thầm trả nhầm dữ liệu dù code TypeScript vẫn chạy.

### 4.2. Phân biệt thay đổi dữ liệu với thay đổi trình bày

Không phải giá trị UI nào cũng thuộc key. Nếu chỉ đổi màu nền hoặc trạng thái mở/đóng panel mà không đổi response, không cần tách entry. Nếu đổi locale **chỉ** để format số tiền từ dữ liệu gốc, có thể giữ raw data trong cache và format bằng `computed`/`map` ở tầng view; nhưng nếu server trả **giá đã quy đổi**, locale/currency là yếu tố thuộc dữ liệu và phải có trong key.

## 5. Danh tính và quyền là ranh giới bảo mật của cache

Một ứng dụng có thể đổi người dùng mà **không tải lại toàn bộ JavaScript runtime**, nhất là khi đăng xuất rồi đăng nhập tài khoản khác. Root service và `Map` vẫn có thể còn sống.

Ví dụ chuỗi sự kiện:

```text
t0  User A, tenant X đăng nhập.
t1  A tìm q="orders", cache lưu danh sách có dữ liệu riêng.
t2  A logout. Root service vẫn tồn tại.
t3  User B, tenant Y đăng nhập.
t4  B tìm q="orders" với cùng URL.
t5  Nếu khóa chỉ theo q/URL -> B có nguy cơ thấy response của A.
```

Cần **phân vùng theo scope** và **xóa hoặc vô hiệu hóa dữ liệu phiên cũ**. Một quy tắc hữu ích:

```text
effectiveKey = (
  resource,
  normalizedQuery,
  authenticatedAccount,
  tenant,
  permissionsVersion,
  sessionGeneration,
  responseLocale
)
```

Khi quyền thay đổi giữa phiên, phải tăng `permissionsVersion` hoặc thay scope và invalidation tương ứng. Khi logout, phải cập nhật auth state để mọi consumer ngừng nhận dữ liệu cũ, đồng thời xóa cache chứa dữ liệu riêng tư. Đăng nhập lại cùng user cũng nên có `sessionGeneration` mới hoặc cơ chế tương đương. Nếu dùng `invalidateScope` sau khi đổi quyền, phải truyền **scope cũ** để xóa entry cũ; truyền chỉ scope mới sẽ không tìm thấy entry cũ. Khi không theo dõi được đầy đủ scope cũ, dùng `invalidateAll` trong cache riêng tư.

### 5.1. Điều gì xảy ra khi chỉ gọi `cache.clear()`?

Xóa một `Map` chỉ làm **lookup tương lai** không còn tìm thấy entry. Nó **không tự unsubscribe** các subscriber đang nắm một Observable đã trả về, không xóa dữ liệu mà một component đã lưu trong Signal, không hủy request nếu subscription còn sống và không bảo đảm server dừng xử lý.

Vì vậy quy trình logout hoặc đổi tenant cần phối hợp:

1. Phát auth scope mới hoặc `null` vào luồng trạng thái.
2. Đảm bảo các consumer gắn với auth scope bằng `switchMap` hoặc cơ chế tương đương để **hủy subscription cũ và đổi state UI**.
3. Gọi phương thức invalidation đối với cache riêng tư; đồng thời xóa hoặc reset NgRx/Signal state chứa dữ liệu của scope cũ.
4. Hủy kết nối/tác vụ riêng của phiên khi cần. Không để WebSocket dùng chung tiếp tục đẩy dữ liệu phiên cũ vào UI mới.
5. Đảm bảo backend tiếp tục kiểm tra quyền cho mỗi request; việc phân vùng cache client không thay thế xác thực.

**Bẫy với `filter(scope => scope !== null)`:** nếu lọc `null` **trước `switchMap`**, sự kiện logout bị chặn và inner của user A có thể **không bị hủy**. Luôn xử lý nhánh `null` trong toán tử điều phối hoặc có một tín hiệu hủy độc lập.

### 5.2. SSR, nhiều tab và cache bền vững

Cache bộ nhớ trong một service chỉ là phạm vi runtime chứa service đó. Trong ứng dụng SSR, một singleton cache nằm ngoài phạm vi request có thể vô tình được chia sẻ giữa người dùng khác nhau trên server — đó là lỗi phân vùng rất nghiêm trọng. Đảm bảo cache dữ liệu riêng tư được cấp phát theo request/user và không nằm ở singleton toàn cục dùng chung các request SSR.

Với `localStorage`, IndexedDB, service worker hoặc cache HTTP khác, vòng đời còn dài hơn service trong bộ nhớ. Không đưa response nhạy cảm vào persistent cache nếu chính sách bảo mật không cho phép. Cần thiết kế xóa cache theo logout/thu hồi quyền, phân vùng đúng scope và xem xét chính sách `Cache-Control`, đặc biệt với dữ liệu cá nhân. **Không lưu token hoặc nội dung riêng tư vào cache key có thể bị log**.

## 6. Thiết kế cache trong service: chia sẻ in-flight, lưu success, xóa lỗi

Ta xây dựng một cache **in-memory**, chỉ dành cho request **GET trả một `ProductPage` rồi complete**. Mục tiêu:

- Hai subscriber đến gần nhau với **cùng key** dùng chung một HTTP in-flight.
- Response thành công được replay cho subscriber đến sau trong thời hạn TTL.
- TTL tính **sau khi HTTP complete thành công**, không phải ngay lúc bắt đầu request chậm.
- HTTP lỗi **không bị cache** để lượt sau có cơ hội thử lại.
- Nếu không còn subscriber khi HTTP đang chạy, `refCount: true` cho phép unsubscribe upstream; entry chưa thành công được xóa.
- Cache chỉ giữ số entry hữu hạn, có phương thức xóa scope/toàn bộ.
- Mọi dữ liệu được phân vùng theo `AccessScope` và `ProductQuery`.

### 6.1. Implementation TypeScript

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  defer,
  finalize,
  Observable,
  shareReplay,
  tap,
  timeout
} from 'rxjs';

interface AccessScope {
  accountId: string;
  tenantId: string;
  permissionsVersion: string;
  sessionGeneration: number;
  locale: string;
}

type SortOrder = 'relevance' | 'priceAsc';

interface ProductQuery {
  search: string;
  category: string | null;
  page: number;
  pageSize: number;
  sort: SortOrder;
}

interface Product {
  id: string;
  name: string;
}

interface ProductPage {
  items: readonly Product[];
  total: number;
}

interface CacheEntry {
  scopeId: string;
  expiresAt: number | null; // null = chưa có success complete.
  value$: Observable<ProductPage>;
}

function normalizeQuery(raw: ProductQuery): ProductQuery {
  return {
    search: raw.search.trim(),
    category: raw.category,
    page: Number.isFinite(raw.page)
      ? Math.max(1, Math.trunc(raw.page))
      : 1,
    pageSize: Number.isFinite(raw.pageSize)
      ? Math.min(100, Math.max(1, Math.trunc(raw.pageSize)))
      : 20,
    sort: raw.sort
  };
}

function scopeKey(scope: AccessScope): string {
  return JSON.stringify([
    scope.accountId,
    scope.tenantId,
    scope.permissionsVersion,
    scope.sessionGeneration,
    scope.locale
  ]);
}

function productCacheKey(
  scopeId: string,
  query: ProductQuery
): string {
  return JSON.stringify([
    'GET /api/products',
    scopeId,
    query.search,
    query.category,
    query.page,
    query.pageSize,
    query.sort
  ]);
}

@Injectable({ providedIn: 'root' })
export class ProductSearchCache {
  private readonly http = inject(HttpClient);
  private readonly entries = new Map<string, CacheEntry>();

  private readonly ttlMs = 30_000;
  private readonly maxEntries = 100;

  search(
    scope: AccessScope,
    rawQuery: ProductQuery
  ): Observable<ProductPage> {
    const query = normalizeQuery(rawQuery);

    // Defer việc lookup/tạo entry tới lúc có subscription thật.
    // Không giữ entry pending chỉ vì có người gọi search() mà không subscribe.
    return defer(() => this.getOrCreate(scope, query));
  }

  invalidateScope(scope: AccessScope): void {
    const id = scopeKey(scope);
    for (const [key, entry] of this.entries) {
      if (entry.scopeId === id) {
        this.entries.delete(key);
      }
    }
  }

  invalidateAll(): void {
    this.entries.clear();
  }

  private getOrCreate(
    scope: AccessScope,
    query: ProductQuery
  ): Observable<ProductPage> {
    const id = scopeKey(scope);
    const key = productCacheKey(id, query);
    const existing = this.entries.get(key);

    if (
      existing &&
      (existing.expiresAt === null || Date.now() < existing.expiresAt)
    ) {
      // Entry đang pending hoặc success vẫn trong TTL.
      // Đưa lên cuối Map để gần với chính sách LRU.
      this.entries.delete(key);
      this.entries.set(key, existing);
      return existing.value$;
    }

    if (existing) this.entries.delete(key);

    let entry!: CacheEntry;
    let completedSuccessfully = false;

    const value$ = defer(() =>
      this.http.get<ProductPage>('/api/products', {
        params: {
          q: query.search,
          category: query.category ?? '',
          page: String(query.page),
          pageSize: String(query.pageSize),
          sort: query.sort
        }
      })
    ).pipe(
      // HttpClient body thường phát một response rồi complete.
      timeout({ first: 8_000 }),
      tap({
        complete: () => {
          completedSuccessfully = true;

          // TTL bắt đầu sau thành công, không tính từ lúc cache miss.
          if (this.entries.get(key) === entry) {
            entry.expiresAt = Date.now() + this.ttlMs;
          }
        },
        error: () => this.removeIfCurrent(key, entry)
      }),
      finalize(() => {
        // Bao phủ unsubscribe khi HTTP còn đang chạy.
        // Không xóa entry đã hoàn tất thành công.
        if (!completedSuccessfully) {
          this.removeIfCurrent(key, entry);
        }
      }),
      shareReplay({ bufferSize: 1, refCount: true })
    );

    entry = {
      scopeId: id,
      expiresAt: null,
      value$
    };

    this.entries.set(key, entry);
    this.evictOldEntries();

    return value$;
  }

  private removeIfCurrent(
    key: string,
    entry: CacheEntry
  ): void {
    // Không cho teardown của request cũ xóa entry thay thế.
    if (this.entries.get(key) === entry) {
      this.entries.delete(key);
    }
  }

  private evictOldEntries(): void {
    while (this.entries.size > this.maxEntries) {
      const oldestKey = this.entries.keys().next().value;
      if (oldestKey === undefined) return;
      this.entries.delete(oldestKey);
    }
  }
}
```

**Giả định của mẫu:** backend xác thực người dùng qua cookie/header do tầng auth cung cấp; truyền `AccessScope` vào `search` **không** trao quyền truy cập cho người gọi. `category: null` và tham số HTTP `category: ''` được coi là cùng trường hợp “không lọc” **chỉ nếu API quy định như vậy**. Nếu `null` và chuỗi rỗng khác nghĩa, cần gửi tham số tương ứng đúng hợp đồng và giữ khóa phân biệt. `scope.locale` được đưa vào key vì giả định nội dung API phụ thuộc locale; request thực tế phải gửi locale theo cấu hình hiện hành nếu server cần.

### 6.2. Đọc code theo vòng đời của một entry

| Sự kiện | Map | RxJS/HTTP |
| --- | --- | --- |
| Caller gọi `search(...)` nhưng chưa subscribe | Chưa tạo entry | Chưa gửi HTTP |
| Subscriber đầu tiên subscribe | Tạo entry `expiresAt: null` | Bắt đầu HTTP |
| Subscriber thứ hai cùng key, HTTP đang chạy | Reuse entry | Nhận cùng upstream qua `shareReplay` |
| HTTP phát body rồi complete thành công | Giữ entry và đặt `expiresAt = now + TTL` | Các subscriber nhận cùng response; buffer replay giá trị |
| Mọi subscriber rời đi **trước** completion | Xóa entry chưa thành công | `refCount` đóng upstream, có thể hủy HTTP client |
| HTTP lỗi hoặc timeout | Xóa entry | Lỗi truyền cho subscriber, không cache thất bại |
| Subscriber mới trong TTL | Reuse entry | Replay body đã cache; không gửi HTTP mới |
| Subscriber mới sau TTL | Tạo entry mới | HTTP mới |
| Invalidate một scope hoặc all | Xóa lookup entries | Không tự hủy subscriber đang giữ stream cũ |

`shareReplay` đứng **sau** `tap` và `finalize`, nên các callback xử lý trạng thái entry chạy theo một upstream execution, không bị lặp theo số subscriber đang chia sẻ lượt đó. Khi source HTTP đã complete, replay cache vẫn có thể dùng cho subscriber sau trong phạm vi entry còn được Map giữ.

### 6.3. Giới hạn ví dụ và những chỗ cần nâng cấp

Mẫu trên có giới hạn chủ ý để dễ hiểu:

- **Bộ nhớ:** tối đa 100 entry đang được Map tham chiếu, với chính sách gần LRU theo lần lookup. Xóa entry khỏi Map không tự ngắt các subscriber cũ; số Observable/response còn được tham chiếu ngoài Map là trách nhiệm vòng đời khác.
- **Eviction khi in-flight:** nếu entry đang chạy bị loại do giới hạn bộ nhớ, subscriber hiện tại vẫn có thể nhận kết quả. Lookup lại cùng key có thể tạo request khác; nếu cần deduplication tuyệt đối cả khi áp lực bộ nhớ, hãy tách kho in-flight và kho completed, hoặc không evict in-flight.
- **Timeout:** `timeout({first:8000})` bảo vệ thời gian tới response đầu tiên. Với `HttpClient.get` body thông thường, response rồi complete; nếu source bị interceptor biến thành stream có emission sớm nhưng không complete, cần một deadline hoàn tất phù hợp.
- **TTL tuyệt đối:** entry có thể bị dùng khi gần hết hạn; subscriber đã nhận Observable cached có thể tiếp tục hiển thị giá trị sau khi TTL hết. TTL chỉ quyết định **lookup mới**, không tự phát dữ liệu mới vào mọi component đã render.
- **Không cache lỗi:** có lợi cho khả năng phục hồi, nhưng cần retry/backoff/rate-limit ở tầng thích hợp để tránh nhiều client cùng đánh lại server đang lỗi.
- **Không persistent:** Map trong root service không thay thế cache backend, service worker hay chính sách offline.

## 7. Hủy dữ liệu cũ khi auth hoặc query đổi

Cache có khóa đúng vẫn có thể bị dùng sai nếu UI giữ subscription cũ sau khi phiên đổi. Hãy để **auth scope là một đầu vào của pipeline**, không đọc `auth.currentUser` một lần rồi giữ mãi.

Giả định `SessionContext` cung cấp `scope$: Observable<AccessScope | null>` và cập nhật `null` ngay khi logout; service cache ở mục 6 được cung cấp qua DI.

```ts
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  combineLatest,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

type SearchState =
  | { kind: 'signedOut' }
  | { kind: 'loading' }
  | { kind: 'success'; page: ProductPage }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-secure-products',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="searchControl" aria-label="Tìm sản phẩm" />
    @if (state().kind === 'signedOut') {
      <p>Vui lòng đăng nhập.</p>
    } @else if (state().kind === 'loading') {
      <p>Đang tải...</p>
    } @else if (state().kind === 'error') {
      <p>Không thể tải sản phẩm.</p>
    } @else if (state().kind === 'success') {
      <p>Đã nhận danh sách sản phẩm.</p>
    }
  `
})
export class SecureProductsComponent {
  private readonly session = inject(SessionContext);
  private readonly cache = inject(ProductSearchCache);

  readonly searchControl = new FormControl('', {
    nonNullable: true
  });

  private readonly query$ = this.searchControl.valueChanges.pipe(
    startWith(this.searchControl.value),
    map(search => search.trim()),
    debounceTime(250),
    distinctUntilChanged()
  );

  readonly state = toSignal(
    combineLatest({
      scope: this.session.scope$,
      search: this.query$
    }).pipe(
      switchMap(({ scope, search }) => {
        // Không được filter null trước switchMap!
        // Khi logout, nhánh này thay request cũ bằng trạng thái signedOut.
        if (scope === null) {
          return of<SearchState>({ kind: 'signedOut' });
        }

        return this.cache.search(scope, {
          search,
          category: null,
          page: 1,
          pageSize: 20,
          sort: 'relevance'
        }).pipe(
          map(page => ({
            kind: 'success' as const,
            page
          })),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              message: 'Không thể lấy dữ liệu'
            })
          ),
          startWith({ kind: 'loading' } as const)
        );
      })
    ),
    { initialValue: { kind: 'signedOut' } as SearchState }
  );
}
```

**Phân tích:**

1. `combineLatest` phải có cả scope và search đầu tiên. Nếu `scope$` không phát giá trị ban đầu, trạng thái `signedOut` từ `initialValue` chỉ là UI khởi tạo; request chưa chạy đến khi scope phát. `SessionContext` nên phát `null` hoặc scope đã xác thực một cách tường minh.
2. Khi user A đăng nhập, pipeline gọi cache với scope của A. Khi user B đăng nhập hoặc tenant/permission đổi, scope mới làm `switchMap` đóng subscription của scope cũ trước khi theo dõi scope mới.
3. Khi logout phát `null`, `switchMap` chuyển ngay sang `signedOut` và hủy inner hiện hành. Không đặt `filter(scope !== null)` trước `switchMap`, vì sẽ làm mất sự kiện hủy.
4. `toSignal` gắn subscription outer theo vòng đời component. Các giá trị từ HTTP cũ sau khi bị unsubscribe không được đưa vào Signal qua pipeline này.
5. **Vẫn phải invalidation riêng khi logout/đổi quyền.** Ngay cả khi component đã cancel inner, dữ liệu cache thành công của user A có thể còn trong Map, và component khác có thể giữ dữ liệu riêng tư. Tầng quản lý phiên phải gọi `invalidateAll()`/`invalidateScope(...)` và reset các store/signal liên quan.

Nếu muốn chỉ gọi API khi `search` không rỗng, hãy chuyển nhánh rỗng thành state `idle` bên trong `switchMap`. Đừng xóa key tìm kiếm rỗng bằng cách dùng cache kết quả của query khác.

### 7.1. Session scope phải phản ánh quyền thực tế

Giả sử user A vẫn đăng nhập nhưng bị thu hồi quyền nhìn đơn hàng. Một key chỉ có `accountId` vẫn trỏ vào response trước khi thu hồi quyền. Khi có sự kiện thay đổi quyền, app cần đổi `permissionsVersion`/session generation và invalidation; server cũng phải từ chối request không còn quyền. Với dữ liệu đặc biệt nhạy cảm, không nên tiếp tục hiển thị snapshot đã lưu chỉ vì chưa có HTTP request mới.

## 8. Invalidation sau mutation: xóa key chưa đủ để UI tự refresh

Có hai hoạt động khác nhau:

- **Invalidate:** đánh dấu hoặc xóa dữ liệu cache không còn tin cậy cho lookup tiếp theo.
- **Refresh:** chủ động thực hiện một lookup/subscription mới để UI nhận dữ liệu mới.

Ví dụ người dùng cập nhật giá sản phẩm thành công. Cache tìm kiếm sản phẩm có thể không còn chính xác ở **nhiều key**: trang 1, trang 2, bộ lọc theo giá hoặc thứ tự sắp xếp khác nhau. Xóa chỉ entry trang hiện tại có thể chưa đủ.

Một cách đơn giản là xóa toàn bộ cache tìm kiếm trong scope đó:

```ts
saveProduct(
  scope: AccessScope,
  command: UpdateProductCommand
): Observable<Product> {
  return this.http.put<Product>(
    '/api/products/' + command.id,
    command
  ).pipe(
    tap(() => this.productSearchCache.invalidateScope(scope))
  );
}
```

Ví dụ giả định `UpdateProductCommand` và `ProductSearchCache` được inject trong service thao tác ghi. `tap` ở đây chỉ invalidation **sau response thành công**. Nếu `put` lỗi, không giả vờ mutation đã thành công. Với lệnh ghi có thể thành công ở server nhưng client mất response, cần cơ chế đối soát thay vì chắc chắn cache vẫn đúng.

**Tuy nhiên:** nếu component đang dùng Observable success cũ đã complete, `invalidateScope` chỉ xóa entry khỏi Map. `AsyncPipe`/`toSignal` hiện tại sẽ **không tự gọi lại search**. Cần một tín hiệu refresh:

```ts
import { Subject, combineLatest, startWith, switchMap } from 'rxjs';

private readonly refreshClick$ = new Subject<void>();

readonly data$ = combineLatest({
  scope: this.session.scope$,
  search: this.query$,
  refresh: this.refreshClick$.pipe(startWith(undefined))
}).pipe(
  switchMap(({ scope, search }) =>
    scope === null
      ? of({ kind: 'signedOut' } as const)
      : this.cache.search(scope, {
          search,
          category: null,
          page: 1,
          pageSize: 20,
          sort: 'relevance'
        }).pipe(
          map(page => ({ kind: 'success' as const, page }))
        )
  )
);

reload(): void {
  this.refreshClick$.next();
}
```

Muốn **ép fetch mới** khi bấm “Làm mới”, phải invalidate key/scope **trước** khi phát refresh, hoặc có tham số `forceRefresh` được thiết kế riêng. Nếu không, tín hiệu refresh chỉ tạo một subscriber mới rồi vẫn nhận lại entry chưa hết TTL — đây là hành vi cache hợp lệ nhưng không phải yêu cầu “refresh bắt buộc”.

### 8.1. Chính sách làm mới thường gặp

| Chính sách | Cách thực hiện | Lưu ý |
| --- | --- | --- |
| TTL | Lookup mới sau thời hạn tạo request mới | TTL không tự đẩy dữ liệu tới view |
| Invalidate khi mutation thành công | Xóa các query liên quan rồi kích hoạt refresh | Cần biết mutation ảnh hưởng key nào |
| Invalidate khi logout/đổi account/tenant/quyền | Xóa dữ liệu scope cũ và reset UI state | Ưu tiên an toàn phân quyền hơn tốc độ |
| Manual refresh | Bỏ qua/xóa cache trước khi subscribe lại | Không để thao tác refresh chỉ replay dữ liệu cũ |
| Stale-while-revalidate | Phát snapshot cũ, đồng thời tải bản mới và báo trạng thái stale | Chỉ dùng nếu dữ liệu cũ còn được phép hiển thị |
| ETag/conditional request | Server xác nhận dữ liệu không đổi hoặc trả bản mới | Phải bảo đảm key và phân quyền vẫn đúng |

Stale-while-revalidate có thể hữu ích cho danh mục công khai. Với dữ liệu quyền truy cập, sức khỏe, tài khoản hoặc thông tin khách hàng, **không dùng snapshot thuộc phiên/quyền cũ để “trang hiện nhanh hơn”**.

## 9. Những sai lầm phổ biến với `shareReplay`

### 9.1. Cache theo URL nhưng bỏ quên user

```ts
// PHẢN VÍ DỤ:
private readonly byUrl = new Map<string, Observable<PrivateProfile>>();

getProfile(): Observable<PrivateProfile> {
  const key = '/api/me';
  // Mọi người dùng đều chung key.
}
```

`/api/me` có cùng URL cho mọi người dùng nhưng trả body khác theo danh tính. Cache toàn cục theo URL là nguy cơ lộ dữ liệu. Cần key theo auth scope và xóa/không dùng state cũ khi logout.

### 9.2. Tạo `shareReplay` mới trên mỗi lời gọi

```ts
// PHẢN VÍ DỤ: mỗi lời gọi trả một Observable mới.
loadProducts(): Observable<ProductPage> {
  return this.http.get<ProductPage>('/api/products').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Hai component gọi `loadProducts()` hai lần nhận **hai instance shared khác nhau**. `shareReplay` chỉ chia sẻ các subscriber của **cùng một instance**; nó không tự biến method này thành cache service.

### 9.3. Bỏ `refCount` trên luồng không bao giờ hoàn tất

```ts
// PHẢN VÍ DỤ nếu muốn timer dừng khi view không còn:
readonly ticks$ = interval(1000).pipe(
  shareReplay({ bufferSize: 1, refCount: false })
);
```

Khi source là `interval`/WebSocket dài hạn, `refCount:false` có thể giữ subscription upstream ngay cả khi không còn người nghe, miễn Observable được subscribe và nguồn chưa kết thúc. Đây có thể là thiết kế có chủ đích của một service chia sẻ toàn ứng dụng, nhưng phải có quyền sở hữu và cách đóng rõ ràng.

Đối với HTTP hữu hạn, `refCount:false` có thể cho request tiếp tục chạy khi view rời đi, hữu ích với một số cache “request hoàn tất dù không còn view”. Nhưng nó làm yêu cầu khó hủy và có thể giữ công việc của phiên cũ. Trong mẫu này, `refCount:true` được chọn để **hủy request in-flight khi không còn subscriber**, trong khi giá trị success đã complete vẫn có thể được replay.

### 9.4. Bắt lỗi thành fallback rồi cache như thành công

```ts
// PHẢN VÍ DỤ: response lỗi bị giữ thành [] cho các lần sau.
const products$ = http.get<Product[]>('/api/products').pipe(
  catchError(() => of([])),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Nếu server tạm thời báo 503, pipeline biến lỗi thành danh sách rỗng **thành công**, rồi replay `[]` cho subscriber sau. Điều này làm “không có sản phẩm” bị trộn với “request thất bại”. Trong cache service, nên **để lỗi làm mất entry**; caller có thể chuyển lỗi thành state UI mà không ghi fallback lỗi vào kho dữ liệu.

### 9.5. Sai vị trí teardown làm mất hit cache

```ts
const shared$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
  finalize(() => cache.delete(key))
);
```

`finalize` **sau `shareReplay`** chạy theo từng subscriber downstream. Một người dùng rời view có thể xóa entry dù người khác vẫn đang nghe hoặc response success vẫn hợp lệ. Trong cache service, đặt logic quản lý entry **trước `shareReplay`** và kiểm tra identity của entry hiện tại khi dọn.

### 9.6. Không phân biệt scope với query key

```ts
// PHẢN VÍ DỤ: chỉ có accountId và search.
const key = JSON.stringify([scope.accountId, query.search]);
```

Key này bỏ tenant, phiên, quyền, page và sort. Cùng user cũng có thể nhận nhầm trang hoặc dữ liệu tenant khác. Khi thêm tính năng mới, review khóa cache như một phần của **hợp đồng truy vấn**, không phải chi tiết tối ưu hiệu năng.

## 10. NgRx và Signals: cache ở đâu, state ở đâu?

Cache kết quả HTTP và state UI là hai khái niệm khác nhau:

- **Cache service:** trả Observable theo key, chia sẻ request đang chạy, giữ response hợp lệ có TTL, invalidation.
- **NgRx Store:** giữ trạng thái ứng dụng đã biết, action và reducer chuyển trạng thái, selector dẫn xuất dữ liệu cho view.
- **Angular Signal:** cung cấp trạng thái đồng bộ gần nhất cho template và `computed`; có thể nhận từ Observable bằng `toSignal`.
- **`switchMap`:** điều phối quan hệ giữa auth/query hiện hành và request, hủy lượt cũ.
- **`AsyncPipe` / `toSignal`:** quản lý subscription ở phạm vi view/component, **không mặc định thiết kế khóa cache**.

### 10.1. NgRx: không chỉ cache theo product ID nếu dữ liệu theo user

Một reducer có thể giữ entity theo `productId` khi tất cả product thuộc một danh mục công khai, không chứa dữ liệu theo người dùng. Nhưng nếu giá, khuyến mãi, tồn kho riêng hoặc quyền xem phụ thuộc user/tenant, việc đặt entity chung theo `productId` **không đủ phân vùng**.

Các lựa chọn an toàn hơn:

1. Store lưu state theo `scopeId + queryKey`, và reducer chỉ nhận response nếu `requestId/scopeId` còn hiệu lực.
2. Khi auth scope đổi, dispatch action **clear private state** rồi tải lại từ cache service có key đúng.
3. Không cache dữ liệu theo người dùng trong entity store công khai của toàn ứng dụng.
4. Khi quyền thay đổi, invalidate cache và xóa slice dữ liệu không còn được phép hiển thị, chứ không chờ TTL.

Ví dụ effect theo action tìm kiếm; giả định `Actions`, `SearchActions`, `ProductSearchCache` và `AccessScope` đã được cung cấp:

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';

@Injectable()
export class ProductEffects {
  private readonly actions$ = inject(Actions);
  private readonly cache = inject(ProductSearchCache);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(SearchActions.searchRequested),
      switchMap(({ scope, query, requestId }) =>
        this.cache.search(scope, query).pipe(
          map(page =>
            SearchActions.searchSucceeded({
              scope,
              requestId,
              page
            })
          ),
          catchError(() =>
            of(SearchActions.searchFailed({
              scope,
              requestId,
              message: 'Không thể tải sản phẩm'
            }))
          )
        )
      )
    )
  );
}
```

`switchMap` giúp yêu cầu mới hủy subscription của lượt cũ. Tuy nhiên, **hành động logout không tự có trong `ofType(searchRequested)`**, nên riêng effect này chưa đủ ngăn request hiện hành sau khi logout. Cần cho luồng auth change/logout tham gia điều phối, hoặc hiệu ứng hủy riêng cùng reducer kiểm tra scope/current request. Dữ liệu `scope` trong action chỉ là context đã phát từ tầng auth; server vẫn xác thực quyền thật.

### 10.2. Signals: đừng dùng `computed` như Map cache HTTP

`computed` tốt cho phép biến đổi **đồng bộ và thuần** dựa trên Signals:

```ts
readonly products = signal<readonly Product[]>([]);
readonly visibleCount = computed(() => this.products().length);
```

Một HTTP lookup là công việc bất đồng bộ, cần vòng đời và xử lý lỗi. Nếu tạo `http.get(...).subscribe(...)` trong `computed`, bạn biến phép tính dẫn xuất thành side effect có thể chạy lại khó đoán và thiếu cleanup. Dùng Observable pipeline + `toSignal` hoặc một store/resource có giao thức tải rõ ràng. Khi scope thay đổi, reset state riêng tư ngay cả khi cache vẫn còn entry cũ chưa hết TTL.

## 11. Kiểm thử cache bằng HttpTestingController

Kiểm thử cache phải chứng minh **số request thực tế**, key phân vùng, teardown và hành vi sau lỗi. Không chỉ kiểm tra subscriber nhận đúng dữ liệu trong tình huống thuận lợi.

Các ví dụ giả định đã cấu hình `TestBed` với `provideHttpClient()`, `provideHttpClientTesting()`, inject `ProductSearchCache` và `HttpTestingController`. Khung setup cho Jasmine:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

let cache: ProductSearchCache;
let httpMock: HttpTestingController;

beforeEach(() => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });
  cache = TestBed.inject(ProductSearchCache);
  httpMock = TestBed.inject(HttpTestingController);
});

afterEach(() => httpMock.verify());
```

Các test riêng bên dưới sử dụng cùng bộ scope/query sau (đặt ở phạm vi `describe` tương ứng):

```ts
const scopeA: AccessScope = {
  accountId: 'A',
  tenantId: 'T1',
  permissionsVersion: 'v1',
  sessionGeneration: 1,
  locale: 'vi'
};

const scopeB: AccessScope = {
  accountId: 'B',
  tenantId: 'T1',
  permissionsVersion: 'v1',
  sessionGeneration: 2,
  locale: 'vi'
};

const query: ProductQuery = {
  search: 'angular',
  category: null,
  page: 1,
  pageSize: 20,
  sort: 'relevance'
};

const pageA: ProductPage = {
  items: [{ id: 'p1', name: 'Angular' }],
  total: 1
};
```

### 11.1. Hai subscriber cùng key khi HTTP đang chạy

```ts
it('chia sẻ một HTTP in-flight cho cùng scope và query', () => {
  const a: ProductPage[] = [];
  const b: ProductPage[] = [];

  const subA = cache.search(scopeA, query).subscribe(
    value => a.push(value)
  );
  const subB = cache.search(scopeA, query).subscribe(
    value => b.push(value)
  );

  const req = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('q') === 'angular'
  );
  expect(req.request.method).toBe('GET');

  req.flush(pageA);
  httpMock.expectNone(r => r.url === '/api/products');

  expect(a).toEqual([pageA]);
  expect(b).toEqual([pageA]);

  subA.unsubscribe();
  subB.unsubscribe();
});
```

`expectOne` chứng minh cả hai subscriber có **một request chưa được xử lý** tương ứng, không phải hai. Sau completion, gọi lại cùng key trong TTL sẽ replay response:

```ts
it('replay success trong TTL thay vì gọi HTTP mới', () => {
  cache.search(scopeA, query).subscribe();
  const req = httpMock.expectOne(r => r.url === '/api/products');
  req.flush(pageA);

  const results: ProductPage[] = [];
  cache.search(scopeA, query).subscribe(v => results.push(v));

  expect(results).toEqual([pageA]);
  httpMock.expectNone(r => r.url === '/api/products');
});
```

Mỗi test nên có instance cache và `HttpTestingController` mới theo `beforeEach` để không phụ thuộc thứ tự chạy. `httpMock.verify()` trong `afterEach` giúp phát hiện request chưa được xử lý.

### 11.2. Cùng query nhưng khác user phải gửi request khác

```ts
it('không chia sẻ response giữa hai tài khoản', () => {
  const a: ProductPage[] = [];
  const b: ProductPage[] = [];

  cache.search(scopeA, query).subscribe(v => a.push(v));
  const reqA = httpMock.expectOne(r => r.url === '/api/products');
  reqA.flush(pageA);

  cache.search(scopeB, query).subscribe(v => b.push(v));
  const reqB = httpMock.expectOne(r => r.url === '/api/products');
  const pageB: ProductPage = {
    items: [{ id: 'p2', name: 'Private B' }],
    total: 1
  };
  reqB.flush(pageB);

  expect(a).toEqual([pageA]);
  expect(b).toEqual([pageB]);
});
```

Dù URL của hai request giống nhau, cache key có `accountId` nên request B không lấy lại response A. Thử tương tự khi chỉ `tenantId` hoặc `permissionsVersion` hay `sessionGeneration` thay đổi.

### 11.3. Khác page hoặc sort phải là miss

```ts
it('khác trang kết quả không dùng chung entry', () => {
  cache.search(scopeA, query).subscribe();
  const req1 = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('page') === '1'
  );
  req1.flush(pageA);

  cache.search(scopeA, { ...query, page: 2 }).subscribe();
  const req2 = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('page') === '2'
  );
  req2.flush({ items: [], total: 0 });
});
```

Nếu thay `sort` hoặc `category`, cũng cần test miss; nếu chỉ thêm khoảng trắng và backend được quy định trim như phần 4, hai query nên hit cùng entry.

### 11.4. Lỗi không bị lưu trong cache

```ts
it('không cache HTTP 503', () => {
  const failures: unknown[] = [];

  cache.search(scopeA, query).subscribe({
    error: error => failures.push(error)
  });

  const req1 = httpMock.expectOne(r => r.url === '/api/products');
  req1.flush('Service unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  expect(failures.length).toBe(1);

  cache.search(scopeA, query).subscribe({
    error: error => failures.push(error)
  });

  const req2 = httpMock.expectOne(r => r.url === '/api/products');
  req2.flush(pageA);

  expect(failures.length).toBe(1);
});
```

Trong test này, lỗi làm entry bị xóa, lần subscribe tiếp theo gửi request mới. Không bắt lỗi thành `of([])` **bên trong cache** nếu `[]` chỉ là fallback UI cho thất bại mạng.

### 11.5. Subscriber cuối rời đi trước khi response tới

```ts
it('hủy in-flight HTTP và xóa entry chưa thành công', () => {
  const sub = cache.search(scopeA, query).subscribe();

  const req = httpMock.expectOne(r => r.url === '/api/products');

  sub.unsubscribe();
  expect(req.cancelled).toBe(true);

  // Lookup mới phải tạo request mới, không giữ pending entry cũ.
  const next = cache.search(scopeA, query).subscribe();
  const req2 = httpMock.expectOne(r => r.url === '/api/products');
  req2.flush(pageA);
  next.unsubscribe();
});
```

Với một request đã complete và được replay, unsubscribe subscriber cuối **không nhất thiết xóa response thành công**. Phân biệt hai thời điểm này khi viết test vòng đời.

### 11.6. Kiểm thử TTL và logout/invalidation

Vì mẫu sử dụng `Date.now()`, có thể giả lập thời gian trong test bằng một clock có kiểm soát hoặc trừu tượng hóa `Clock.now()` trong ứng dụng thật. Quy tắc kỳ vọng:

1. Response success tại `t=1000ms`, TTL 30 giây → lookup tại `t=20_000ms` là hit.
2. Lookup tại `t=31_001ms` là miss và tạo HTTP mới.
3. Gọi `invalidateScope(scopeA)` sau thành công → lookup cùng key là miss ngay, dù TTL chưa hết.
4. `invalidateAll()` ở logout → các lookup tương lai không còn thấy cache cũ.
5. Auth scope đổi A→B→null trong pipeline `switchMap` → sau logout UI chuyển `signedOut`; không hiển thị response A, kể cả khi response A đến muộn.
6. Thay `permissionsVersion`/tenant/session trong scope → phải tạo key khác.
7. Evict entry do giới hạn `maxEntries` → subscriber cũ vẫn có thể nhận response của Observable đang giữ, nhưng lookup mới không được dùng entry đã evict.

Nhớ: `invalidateAll()` **không hủy mọi subscriber tồn tại**; test logout cần xác minh cả việc cập nhật auth state và hủy/ẩn dữ liệu trong UI/store.

## 12. Bài thực hành: phát hiện lộ cache giữa user và sai query

Một ứng dụng Angular có ba nguồn:

- `authScope$` phát `{accountId:'A',tenantId:'T1',sessionGeneration:1}`; sau đó `null` khi logout, rồi `{accountId:'B',tenantId:'T1',sessionGeneration:2}` khi đăng nhập.
- `query$` phát tuần tự bộ lọc `{search:'angular',page:1,sort:'relevance'}`, sau đó `{search:'angular',page:2,sort:'relevance'}`.
- `api.search(query)` trả `Observable<ProductPage>` từ HTTP; response khác nhau theo tài khoản thực tế mà server xác thực. Request có thể đang chạy khi user logout.

Code ban đầu:

```ts
@Injectable({ providedIn: 'root' })
class BrokenCache {
  private readonly cache = new Map<string, Observable<ProductPage>>();

  get(query: ProductQuery): Observable<ProductPage> {
    const key = query.search;

    if (!this.cache.has(key)) {
      const result$ = api.search(query).pipe(
        shareReplay(1)
      );
      this.cache.set(key, result$);
    }

    return this.cache.get(key)!;
  }
}

const results$ = query$.pipe(
  switchMap(query => brokenCache.get(query))
);
```

**Câu hỏi thực hành:**

1. Liệt kê ít nhất **năm vấn đề** về cache key, auth scope, eviction, lỗi và hủy subscription.
2. Thiết kế key chính xác cho trường hợp user A/B và page 1/2. Nếu response còn phụ thuộc quyền/locale, cần bổ sung trường nào?
3. Vẽ timeline hai subscriber cùng key đến khi HTTP chưa trả. Chỉ ra lúc nào cần một request và lúc nào cần hai request.
4. Sửa pipeline để auth scope là một phần của đầu vào và `null` logout **không bị filter trước `switchMap`**.
5. Thiết kế invalidation khi user logout, quyền bị thu hồi hoặc mutation thay đổi dữ liệu nhiều trang.
6. Nếu bấm Refresh trong TTL, vì sao `refresh$.next()` đơn độc có thể không gửi HTTP mới?
7. Đề xuất test cho cùng key chia sẻ in-flight, page khác, user khác, lỗi 503, unsubscribe trước complete và logout khi response đến muộn.

### Tự đối chiếu

**Vấn đề ở `BrokenCache`:** key chỉ lấy search, bỏ page/sort và user/tenant/session; `shareReplay(1)` không tạo TTL/invalidation; giá trị success và khả năng retention của nguồn không được kiểm soát; lỗi có thể khiến hành vi khôi phục khó dự đoán nếu không xóa entry rõ ràng; `shareReplay(1)` mặc định tương đương chia sẻ không có refCount nên có thể giữ upstream đang chạy ngay cả khi view rời đi; `results$` chỉ phụ thuộc query, nên logout không tự phát sự kiện tới `switchMap` để hủy request hoặc chuyển state.

Một thiết kế sửa:

```ts
const secureResults$ = combineLatest({
  scope: authScope$,
  query: query$
}).pipe(
  switchMap(({ scope, query }) => {
    if (scope === null) {
      return of({ kind: 'signedOut' } as const);
    }

    return cache.search(scope, query).pipe(
      map(page => ({ kind: 'success' as const, page })),
      catchError(() =>
        of({ kind: 'error' as const })
      ),
      startWith({ kind: 'loading' } as const)
    );
  })
);
```

Cache được keyed bằng endpoint + scope + query; source `shareReplay({bufferSize:1,refCount:true})` phục vụ những subscriber cùng key. Chỉ lưu success trong TTL; invalidation xóa entry, còn `switchMap`/auth scope đảm bảo nguồn cũ không cập nhật UI mới. Logout cần clear cache riêng tư **và** reset state trong store/Signal. Thao tác Refresh bắt buộc phải bỏ qua entry cũ trước khi lookup. Với response 503, xóa entry để lần sau có cơ hội thử lại, đồng thời giữ state error riêng biệt, không biến lỗi thành `success([])`.

Ví dụ key của A/trang 1 khác A/trang 2, và khác B/trang 1; kiểm thử nên chứng minh **số lần request HTTP** chứ không chỉ xác nhận chuỗi JSON của key.

## 13. Checklist thiết kế và review cache theo danh tính

Trước khi duyệt một cache Angular/RxJS, kiểm tra:

- Cache có đang lưu **response riêng tư hoặc theo tenant** không? Nếu có, khóa đã chứa danh tính/phạm vi quyền/phiên tương ứng chưa?
- Toàn bộ tham số query làm thay đổi response (filter, sort, page, pageSize, locale/currency...) đã có trong key chưa?
- Quy tắc normalize key có **đúng với cách backend diễn giải query** không? Có vô tình gộp hai truy vấn khác nghĩa?
- `shareReplay` có áp dụng cho **cùng một Observable instance** qua Map lookup, hay mỗi lần method được gọi lại tạo một instance mới?
- Entry có phân biệt **pending**, **success trong TTL**, **expired**, **error**, **cancelled** không?
- TTL tính từ thời điểm nào? Nó chỉ kiểm soát lookup hay có cơ chế tự refresh view?
- Khi subscriber cuối rời đi trước completion, HTTP có được hủy client và entry pending được dọn không?
- Sau thành công, replay buffer có giữ dữ liệu quá lâu? Có giới hạn số entry và chiến lược eviction không?
- Khi lỗi 503/timeout, lỗi có bị cache thành mảng rỗng hoặc thành công giả không? Có retry/backoff ở lớp đúng không?
- Khi logout/đổi tenant/quyền, cả Map cache, state NgRx/Signal và các subscription đang dùng dữ liệu cũ có được xử lý không?
- Có ai gọi `filter(scope !== null)` trước `switchMap` làm sự kiện logout không hủy inner cũ không?
- Mutation có thể ảnh hưởng nhiều query key? Invalidation có bao phủ mọi kết quả liên quan và phát tín hiệu refresh khi cần không?
- Nếu SSR hoặc persistent cache hoạt động, dữ liệu riêng tư có bị chia sẻ giữa request/người dùng hoặc tồn tại sau logout không?
- Đã có test về dedup in-flight, cache hit, TTL miss, page/user/tenant/permission miss, error không cache, unsubscribe và logout race chưa?

**Ghi nhớ:** `shareReplay` chỉ cung cấp cơ chế chia sẻ/replay của **một Observable instance**. Cache an toàn cần thêm **khóa đúng ngữ nghĩa của query**, **phân vùng theo danh tính và quyền**, **TTL/invalidation**, cùng **vòng đời subscriber** rõ ràng. Cache được tối ưu tốt nhưng trả dữ liệu sai user là lỗi nghiêm trọng hơn nhiều so với việc gửi thêm một HTTP request.
