# Quản lý cache, loading và lỗi trong cùng một mô hình nhất quán

Một màn hình danh mục sản phẩm có thể vừa **đang tải dữ liệu mới**, vừa **đang giữ một bản cache cũ**. Nếu HTTP thất bại, giao diện có nên xóa dữ liệu đang hiển thị hay cho phép người dùng xem bản cache kèm cảnh báo? Nếu người dùng đổi workspace hoặc bộ lọc khi request còn chạy, kết quả của request cũ có được ghi vào trạng thái màn hình mới? Và nếu hai component cùng quan sát danh mục, làm sao tránh gửi hai HTTP request giống nhau?

Các câu hỏi này liên quan cùng một bài toán: **state phải diễn tả trung thực nguồn dữ liệu, trạng thái request và tuổi của cache**. Chỉ thêm ba biến `products`, `isLoading` và `error` thường không đủ vì chúng dễ tạo những tổ hợp mâu thuẫn. Một mô hình nhất quán phải quy định rõ **khóa truy vấn, dữ liệu đã xác nhận, tác vụ đang chạy, thông báo lỗi và quy tắc chuyển trạng thái**.

Bài thuộc chương **Dịch vụ trạng thái** của module **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu là tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu lỗi thời và kiểm thử các lần chuyển trạng thái.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **cache snapshot**, **trạng thái request**, **trạng thái UI** và **lỗi nghiệp vụ**.
2. Thiết kế state kiểu *discriminated union* để không có trạng thái loading/error mâu thuẫn.
3. Giữ bản cache cũ có chủ đích khi đang refresh và khi HTTP thất bại (*stale-while-revalidate*).
4. Dùng **query key** bao gồm các tham số quyết định dữ liệu và phạm vi tài khoản/workspace.
5. Giải thích khi nào cache còn tươi, hết TTL, bị invalidated hoặc cần xóa theo phiên.
6. Tạo service/facade Angular phối hợp `signal`, `computed`, `toObservable`, `Subject`, `switchMap`, `catchError` và `shareReplay`.
7. Tách hai vấn đề: **hủy request của truy vấn không còn hiện hành** và **tránh request đồng thời trùng khóa**.
8. Biết giới hạn của `shareReplay` trong các tình huống complete, error và không còn subscriber.
9. Tổ chức tải lại có chủ đích thay vì dùng `effect` hoặc setter Signal để gây request ngoài ý muốn.
10. Kiểm thử cache hit/miss, loading, lỗi có/không có cache, refresh, cancellation, chia sẻ consumer và cleanup.

## 2. Bốn thứ thường bị gọi chung là “state dữ liệu”

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Query key** | Ta đang hỏi dữ liệu nào, thuộc ngữ cảnh nào? | `workspace=W1, category=hardware, term=ban` |
| **Cache snapshot** | Kết quả thành công cuối cùng được giữ lại là gì, lấy lúc nào? | `products=[P01,P02], fetchedAt=10:00` |
| **Request lifecycle** | Hiện có tác vụ lấy dữ liệu mới không; tác vụ đó thuộc khóa nào? | HTTP W1/hardware/ban đang chạy |
| **View state** | Người dùng nên thấy loading, dữ liệu, lỗi hay bản cache đã cũ? | `loading` với `previous`, hoặc `error` với `previous` |

Một cache snapshot có thể tồn tại **sau khi HTTP complete**. Ngược lại, một HTTP có thể đang chạy mà **chưa có snapshot**. Hai sự thật này không mâu thuẫn; chúng chỉ cần được mô hình hóa riêng.

```mermaid
flowchart TD
    U[Người dùng: filter / refresh] --> Q[Query key hiện hành]
    Q --> M[Facade: quyết định dùng cache hay fetch]
    C[Cache keyed: snapshot + fetchedAt] --> M
    M -->|fresh cache| R[ready từ cache]
    M -->|miss / stale / force| H[loading, có thể giữ previous]
    H --> HTTP[HTTP theo key]
    HTTP -->|success| W[Ghi cache của đúng key]
    W --> N[ready từ network]
    HTTP -->|error| E[error, có thể giữ previous]
    Q -->|đổi key| X[switchMap hủy inner cũ]
    R --> UI[Angular template]
    N --> UI
    E --> UI
```

Để giữ mô hình đơn giản, **cache chỉ ghi kết quả đã tải thành công**; trạng thái loading và thông báo lỗi thuộc **phiên truy vấn đang xem**, không được ghi đè snapshot cuối cùng hợp lệ của tất cả khóa.

## 3. Vì sao ba biến độc lập dễ tạo trạng thái sai?

Mẫu triển khai thường gặp:

```ts
readonly products = signal<readonly Product[]>([]);
readonly isLoading = signal(false);
readonly error = signal<string | null>(null);
```

Nó không tự sai, nhưng cho phép nhiều tổ hợp khó giải thích:

| `products` | `isLoading` | `error` | Có ý nghĩa rõ không? |
| --- | --- | --- | --- |
| Rỗng | `true` | `null` | Có thể là tải đầu tiên. |
| Có dữ liệu | `true` | `null` | Có thể là refresh giữ dữ liệu cũ. |
| Có dữ liệu | `false` | “Mạng lỗi” | Lỗi lần fetch mới hay dữ liệu đang hiển thị không hợp lệ? |
| Rỗng | `false` | `null` | Chưa từng tải, hay tải thành công danh sách rỗng? |
| Có dữ liệu khóa A | `true` cho khóa B | `null` | Nguy cơ hiển thị dữ liệu A như kết quả của B. |
| Có dữ liệu | `true` | “Mạng lỗi” | Request trước lỗi hay request hiện tại vẫn đang chạy? |

Khi nhiều callback cập nhật từng biến, UI có thể quan sát một tổ hợp trung gian không phản ánh chính xác tình huống nghiệp vụ. Tình trạng này càng dễ xảy ra nếu hai request đồng thời cùng có quyền cập nhật `isLoading`.

Giải pháp là một mô hình **phân biệt trạng thái bằng `kind`**, mang theo đúng dữ liệu hợp lệ cho từng trường hợp, và có **khóa** bảo vệ tính nhất quán.

## 4. Một mô hình hiển thị dữ liệu rõ nghĩa

### 4.1. Cache snapshot là dữ liệu đã xác nhận

```ts
export type Product = Readonly<{
  id: string;
  name: string;
  category: 'hardware' | 'service';
}>;

export type Snapshot<T> = Readonly<{
  data: T;
  fetchedAt: number; // Unix epoch milliseconds của lần lấy thành công.
}>;
```

Snapshot được tạo **chỉ khi request hoàn thành thành công và dữ liệu được chấp nhận**. `fetchedAt` dùng để quyết định cache còn tươi theo chính sách ứng dụng, không phải thời điểm người dùng đang đọc.

Đối với API có ETag hoặc server timestamp, có thể mở rộng snapshot với `etag`, `version`, `lastModified`. Không tự dùng timestamp client làm bằng chứng dữ liệu chắc chắn mới hơn server.

### 4.2. UI state là union có ngữ nghĩa riêng từng nhánh

```ts
export type CatalogViewState =
  | Readonly<{ kind: 'idle' }>
  | Readonly<{
      kind: 'loading';
      key: string;
      previous?: Snapshot<readonly Product[]>;
    }>
  | Readonly<{
      kind: 'ready';
      key: string;
      snapshot: Snapshot<readonly Product[]>;
      source: 'cache' | 'network';
    }>
  | Readonly<{
      kind: 'error';
      key: string;
      message: string;
      previous?: Snapshot<readonly Product[]>;
    }>;
```

Ý nghĩa từng nhánh:

- `idle`: chưa có truy vấn hợp lệ để tải. Không suy rằng một kết quả rỗng là idle.
- `loading`: đang chờ một request của `key`. `previous` chỉ có khi cache **cùng key** tồn tại.
- `ready`: có dữ liệu được chấp nhận, có thể là danh sách rỗng hợp lệ. `source` cho biết lần phát state này đến trực tiếp từ cache hay từ request mới.
- `error`: lần fetch hiện tại thất bại; có thể có cache cũ trong `previous` để tiếp tục hiển thị kèm cảnh báo.

Không có nhánh `kind: 'ready'` nhưng lại `isLoading: true` độc lập. Nếu nghiệp vụ cần hiển thị “đã có dữ liệu nhưng đang background refresh”, nhánh `loading` với `previous` đã diễn tả điều đó một cách trực tiếp.

### 4.3. Invariant cần bảo vệ

| Invariant | Hệ quả thiết kế |
| --- | --- |
| Một state có đúng một `kind` | Template không đoán từ nhiều boolean. |
| Mọi state không phải idle có `key` | UI có thể từ chối dữ liệu thuộc query cũ. |
| `previous` luôn được lấy từ cache của **cùng key** | Không trưng W1 như cache của W2. |
| `ready.snapshot` chỉ chứa dữ liệu thành công | Lỗi HTTP không xóa hoặc thay bằng dữ liệu giả “rỗng”. |
| Dữ liệu rỗng thành công khác chưa tải | `ready(data: [])` khác `idle`. |
| Refresh có thể nhận lại `loading` dù query không đổi | Refresh là **command**, không phải đổi state key. |
| Chỉ request còn hợp lệ mới có quyền ghi state hiện hành | `switchMap`/request identity bảo vệ khỏi race. |
| Không còn consumer thì không để HTTP vô chủ chạy ngoài policy | `AsyncPipe`/`refCount`/cleanup đúng scope. |

## 5. Key của cache phải đại diện đúng ngữ nghĩa dữ liệu

Một cache keyed theo `term` nhưng **bỏ qua workspace hoặc danh mục** có thể trả dữ liệu sai dù tên sản phẩm giống nhau.

```ts
export type Category = 'all' | 'hardware' | 'service';

export type CatalogQuery = Readonly<{
  scopeId: string; // Ngữ cảnh user/tenant/workspace được ứng dụng xác định.
  category: Category;
  term: string;
}>;

export function normalizeQuery(query: CatalogQuery): CatalogQuery {
  return {
    ...query,
    term: query.term.trim().toLocaleLowerCase('vi'),
  };
}

export function makeCacheKey(query: CatalogQuery): string {
  const value = normalizeQuery(query);
  return JSON.stringify([
    value.scopeId,
    value.category,
    value.term,
  ]);
}
```

`JSON.stringify` trên một **mảng có thứ tự trường cố định** tạo key không mơ hồ như việc nối chuỗi bằng dấu `'|'` mà dữ liệu đầu vào có thể chứa dấu đó. Trong ứng dụng thực, cần thêm vào key mọi tham số ảnh hưởng response: sort, page, locale, phiên bản API, scope quyền truy cập hay bộ lọc server.

**Không tin tưởng `scopeId` từ client để phân quyền.** Backend vẫn phải xác thực người gọi được phép truy cập workspace đó. Đưa scope vào cache key là để tránh trả nhầm dữ liệu ở client, không phải cơ chế authorization.

### 5.1. Key của query mới khác key của snapshot cũ

```text
Query hiện hành:      ["W2","hardware","ban"]
Cache đang có:        ["W1","hardware","ban"] => [P01,P02]

Dù term giống nhau:
  W1 và W2 là hai không gian dữ liệu khác.
  Không dùng snapshot W1 làm previous cho W2.
```

Nếu template đang hiển thị state `ready` từ W1 khi người dùng vừa đổi sang W2 nhưng luồng RxJS chưa kịp phát state mới, hãy kiểm tra `state.key === currentKey()` trước khi render dữ liệu. Khi logout/đổi tài khoản, ứng dụng còn phải xóa hoặc vô hiệu hóa cache của scope cũ theo chính sách bảo mật.

## 6. TTL: cache “còn tươi” khác cache “còn tồn tại”

Một cache thường có hai câu hỏi độc lập:

1. **Có bản ghi trước đó không?** Nếu có, ta có thể giữ làm `previous` nếu chính sách cho phép.
2. **Bản ghi đó có đủ mới để bỏ qua HTTP không?** Đây là `TTL` hoặc quy tắc xác thực tính tươi.

```ts
export const CATALOG_TTL_MS = 60_000;

export function isFresh<T>(
  snapshot: Snapshot<T>,
  nowMs: number,
): boolean {
  const age = nowMs - snapshot.fetchedAt;

  return age >= 0 && age < CATALOG_TTL_MS;
}
```

Ở ví dụ này, TTL là **60 giây**. `age = 60_000` thì cache đã hết hạn. Nếu đồng hồ client bị lùi khiến `age < 0`, ta không mặc nhiên tuyên bố dữ liệu còn tươi.

| Tuổi snapshot | Có thể dùng để bỏ qua HTTP? | Có thể dùng làm `previous`? |
| --- | --- | --- |
| 10 giây | Có, nếu không bị invalidate. | Có. |
| 59,9 giây | Có, nếu không bị invalidate. | Có. |
| 60 giây | Không theo quy tắc này. | Có nếu stale data được phép hiển thị. |
| 120 giây | Không. | Có nếu contract cho phép; nên báo dữ liệu cũ. |
| Dữ liệu đã bị revoke quyền | Không. | **Không**: phải xóa/ẩn, không dùng stale. |

TTL **không tự gọi HTTP** khi hết hạn. Nó chỉ quyết định hành vi khi có một lệnh đọc/tải tiếp theo. Nếu cần polling hoặc background refresh sau mỗi khoảng thời gian, phải khai báo scheduler riêng và xác định ai sở hữu nó.

### 6.1. Stale-while-revalidate không có nghĩa mọi dữ liệu cũ luôn được dùng

Với dữ liệu catalog thông thường, giữ snapshot cũ trong lúc tải lại có thể giúp giao diện ít nhấp nháy. Với dữ liệu nhạy cảm như quyền truy cập, số dư hoặc giá giao dịch cần xác nhận mới, hiển thị stale có thể không phù hợp. Khi đó, contract có thể yêu cầu **ẩn cache ngay khi quá hạn** thay vì lưu trong `previous`.

Mô hình union cho phép thay chính sách: chỉ đưa `previous` vào `loading/error` nếu feature chấp nhận dữ liệu cũ, còn việc đánh dấu cache fresh vẫn độc lập.

## 7. Flow chuẩn: cache hit, cache miss, refresh và lỗi

### 7.1. Cache hit còn tươi

```text
Query K -> cache[K] có snapshot tuổi 8 giây
        -> ready(K, snapshot, source='cache')
        -> không HTTP, không loading giả tạo
```

Nếu muốn có analytics “người dùng đã đọc từ cache”, ghi telemetry ở tầng phù hợp; không coi source cache là “HTTP đã hoàn tất lần nữa”.

### 7.2. Cache miss

```text
Query K -> cache[K] không tồn tại
        -> loading(K)
        -> HTTP
           ├─ success -> cache[K] = snapshot mới -> ready(K, network)
           └─ error   -> error(K), không có previous
```

### 7.3. Cache đã cũ, nhưng được phép hiển thị

```text
Query K -> cache[K] đã quá TTL
        -> loading(K, previous=cache[K])
        -> HTTP
           ├─ success -> thay cache[K] -> ready(K, network)
           └─ error   -> error(K, previous=cache[K])
```

Không gán cache thành mảng rỗng chỉ vì HTTP lỗi: mảng rỗng có thể là **một kết quả thành công thật**.

### 7.4. Người dùng bấm Refresh dù cache còn tươi

Refresh là một **command** buộc lấy dữ liệu mới, không phải thay đổi key. Vì hai lần refresh có thể có cùng key, ta không thể dựa vào `distinctUntilChanged(key)` để kích hoạt lại HTTP.

```text
Refresh(K) -> bỏ qua TTL để bắt đầu fetch K
           -> loading(K, previous=cache[K])
           -> HTTP -> ready/error
```

Một Subject dùng để kích hoạt refresh sẽ phát từng lần `next` cho subscriber hiện hành; nếu ứng dụng chỉ muốn một refresh đang chạy tại một thời điểm, dùng `exhaustMap` hoặc chính sách chia sẻ in-flight rõ ràng. Ví dụ chính bên dưới chọn **latest refresh wins** qua `switchMap`: mỗi lệnh refresh mới hủy subscription request trước, rồi mở request mới.

## 8. Thiết kế service nhất quán: một state stream, cache private

Ví dụ sau dùng một facade theo vòng đời component. Nó sở hữu:

- Signal bộ lọc hiện hành.
- Cache `Map<key, Snapshot>` private trong cùng phiên facade.
- Một `Subject` chỉ để phát lệnh refresh.
- Một Observable `state$` chứa **toàn bộ các trạng thái render**.
- Một pipeline duy nhất quyết định cache hit/miss, HTTP success/error và cancellation.

### 8.1. HTTP API service

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(query: CatalogQuery): Observable<readonly Product[]> {
    const normalized = normalizeQuery(query);

    return this.http.get<readonly Product[]>(
      '/api/workspaces/' +
        encodeURIComponent(normalized.scopeId) +
        '/catalog',
      {
        params: {
          q: normalized.term,
          category: normalized.category,
        },
      },
    );
  }
}
```

Ứng dụng phải cấu hình `provideHttpClient()` và backend phải có endpoint với schema phù hợp. URL có workspace chỉ mang ngữ cảnh truy vấn; backend **tự kiểm tra quyền** đối với workspace. Trong production, dữ liệu nhận về từ mạng cần kiểm tra ranh giới tin cậy, không chỉ dựa vào generic TypeScript.

### 8.2. Đồng hồ có thể thay thế khi test

Khi TTL phụ thuộc `Date.now()`, một test có thể chập chờn nếu dùng thời gian thật. Tạo một injection token nhỏ để kiểm soát đồng hồ:

```ts
import { InjectionToken } from '@angular/core';

export const CATALOG_CLOCK =
  new InjectionToken<() => number>('CATALOG_CLOCK', {
    providedIn: 'root',
    factory: () => () => Date.now(),
  });
```

Trong ứng dụng thật, hàm mặc định trả thời gian hiện tại. Trong test, ta có thể override token bằng `() => now` rồi tăng `now` theo dữ kiện bài toán.

### 8.3. Facade kết hợp cache, loading và lỗi

```ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import {
  Observable,
  Subject,
  catchError,
  distinctUntilChanged,
  map,
  merge,
  of,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';

// Product, Snapshot, CatalogQuery, Category, CatalogViewState,
// CATALOG_TTL_MS, CATALOG_CLOCK, normalizeQuery, makeCacheKey,
// isFresh và CatalogApi đã được định nghĩa trong bài.

@Injectable()
export class CatalogFacade {
  private readonly api = inject(CatalogApi);
  private readonly now = inject(CATALOG_CLOCK);

  // Mỗi instance facade sở hữu một cache của chính nó.
  private readonly cache =
    new Map<string, Snapshot<readonly Product[]>>();

  private readonly queryState = signal<CatalogQuery>({
    scopeId: 'demo',
    category: 'all',
    term: '',
  });

  readonly query = this.queryState.asReadonly();

  readonly normalizedQuery = computed(() =>
    normalizeQuery(this.query()),
  );

  readonly currentKey = computed(() =>
    makeCacheKey(this.normalizedQuery()),
  );

  // Subject giữ sự khác nhau giữa command refresh và state query.
  private readonly refreshCommands = new Subject<void>();

  private readonly query$ = toObservable(this.normalizedQuery);

  readonly state$: Observable<CatalogViewState> = merge(
    this.query$.pipe(
      distinctUntilChanged((a, b) =>
        makeCacheKey(a) === makeCacheKey(b),
      ),
      map(query => ({ query, force: false })),
    ),
    this.refreshCommands.pipe(
      map(() => ({
        query: this.normalizedQuery(),
        force: true,
      })),
    ),
  ).pipe(
    switchMap(command =>
      this.resolve(command.query, command.force),
    ),
    startWith({ kind: 'idle' } as CatalogViewState),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  setTerm(term: string): void {
    this.queryState.update(query => ({ ...query, term }));
  }

  setCategory(category: Category): void {
    this.queryState.update(query => ({ ...query, category }));
  }

  refresh(): void {
    this.refreshCommands.next();
  }

  invalidateAndRefresh(): void {
    this.cache.delete(this.currentKey());
    this.refresh();
  }

  // Gọi khi thay đổi phiên người dùng hoặc ngữ cảnh quyền.
  resetForScope(scopeId: string): void {
    this.cache.clear();

    this.queryState.set({
      scopeId,
      category: 'all',
      term: '',
    });
  }

  private resolve(
    input: CatalogQuery,
    force: boolean,
  ): Observable<CatalogViewState> {
    const query = normalizeQuery(input);

    // Quy ước feature: chỉ tìm khi có >= 2 ký tự.
    if (query.term.length < 2) {
      return of({ kind: 'idle' });
    }

    const key = makeCacheKey(query);
    const previous = this.cache.get(key);

    if (!force && previous && isFresh(previous, this.now())) {
      return of({
        kind: 'ready',
        key,
        snapshot: previous,
        source: 'cache',
      });
    }

    return this.api.search(query).pipe(
      map((products): CatalogViewState => {
        const snapshot: Snapshot<readonly Product[]> = {
          data: [...products],
          fetchedAt: this.now(),
        };

        this.cache.set(key, snapshot);

        return {
          kind: 'ready',
          key,
          snapshot,
          source: 'network',
        };
      }),
      catchError(() => of<CatalogViewState>({
        kind: 'error',
        key,
        message: 'Không thể tải danh mục.',
        previous,
      })),
      startWith({
        kind: 'loading',
        key,
        previous,
      } as CatalogViewState),
    );
  }
}
```

**Điểm cần nhớ:** `CatalogFacade` không có `providedIn: 'root'`. Nó sẽ được provide ở host component ở mục 9, nên cache và state điều hướng của mỗi host tách nhau. `CatalogApi` chỉ thực hiện HTTP, không tự giữ trạng thái loading của giao diện.

### 8.4. Vì sao cấu trúc này giữ một mô hình nhất quán?

1. **Query có một owner:** `queryState` private; component gọi `setTerm`/`setCategory`.
2. **Cache chỉ giữ success snapshot:** `cache.set(...)` nằm trong nhánh HTTP thành công.
3. **State có một nơi phát:** `state$`, không có ba biến writable loading/data/error cần đồng bộ thủ công.
4. **Lỗi được bắt trong inner:** `catchError` không kết thúc toàn bộ luồng query, nên người dùng có thể tìm tiếp hoặc refresh.
5. **Refresh không cần đổi query:** mỗi `refreshCommands.next()` tạo lệnh mới dù query giữ nguyên.
6. **Request cũ bị unsubscribe:** outer `switchMap` thay thế inner khi có query hoặc refresh command mới.
7. **Cache hit không gọi HTTP:** `resolve` trả `ready(source:'cache')` cho snapshot còn tươi.
8. **Cache stale có thể hiển thị minh bạch:** `loading/error` mang `previous` của đúng key.
9. **Nhiều consumer cùng một facade chia sẻ pipeline:** `shareReplay` ở cuối.
10. **Vòng đời được giới hạn:** view có thể subscribe bằng `AsyncPipe` và ngắt khi host bị destroy.

### 8.5. Một giới hạn có chủ đích về refresh

`refreshCommands` là Subject cho **consumer đang hoạt động**. Nếu không có subscriber nào của `state$`, `refresh()` không tự khởi động HTTP, cũng không lưu lệnh refresh để replay về sau. Đây là hợp đồng hợp lý cho một **facade chỉ phục vụ view**.

Nếu nghiệp vụ yêu cầu “nhấn refresh từ hệ thống khác, dù không có view vẫn phải tải và lưu”, hãy đặt owner trong service/store sống lâu hơn, hoặc lưu pending command. **Không** chỉ đổi `refCount` thành `false` rồi mặc nhiên coi mọi tác vụ đã được quản lý đúng.

Một tình huống sát nhau cần xét: nếu code gọi `setTerm('ban')` rồi `refresh()` **trong cùng một lượt JavaScript trước khi bridge ổn định**, command refresh có thể dùng query mới ngay, còn emission của `toObservable` đến sau lại tạo một lượt tải khác. `switchMap` giúp hủy request lỗi thời nhưng không bảo đảm số HTTP bằng một. Nếu ứng dụng có workflow cập nhật query rồi refresh tự động, hãy chuẩn hóa thành **một command cập nhật có chủ đích** hoặc điều phối/coalesce hai trigger trước khi gửi HTTP; kiểm thử số lần request trong tình huống đó.

## 9. Component Angular tiêu thụ state bằng `AsyncPipe`

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-catalog-panel',
  standalone: true,
  imports: [AsyncPipe],
  providers: [CatalogFacade],
  template: `
    <section aria-label="Danh mục sản phẩm">
      <label for="catalog-query">Tìm sản phẩm</label>
      <input
        id="catalog-query"
        #queryInput
        [value]="facade.query().term"
        (input)="facade.setTerm(queryInput.value)"
      />

      <label for="catalog-category">Danh mục</label>
      <select
        id="catalog-category"
        #categoryInput
        (change)="changeCategory(categoryInput.value)"
      >
        <option value="all">Tất cả</option>
        <option value="hardware">Thiết bị</option>
        <option value="service">Dịch vụ</option>
      </select>

      <button type="button" (click)="facade.refresh()">
        Làm mới
      </button>

      @if (facade.state$ | async; as state) {
        @if (state.kind !== 'idle' &&
             state.key !== facade.currentKey()) {
          <p>Đang chuyển bộ lọc...</p>
        } @else {
          @switch (state.kind) {
            @case ('idle') {
              <p>Nhập ít nhất hai ký tự để tìm kiếm.</p>
            }
            @case ('loading') {
              <p>Đang tải dữ liệu...</p>
              @if (state.previous; as old) {
                <p>Đang hiển thị dữ liệu cũ:
                   {{ old.data.length }} sản phẩm.</p>
              }
            }
            @case ('ready') {
              <p>Nguồn: {{ state.source }}</p>
              <p>Đã có {{ state.snapshot.data.length }} sản phẩm.</p>
              @for (product of state.snapshot.data; track product.id) {
                <p>{{ product.name }}</p>
              } @empty {
                <p>Kết quả hợp lệ nhưng không có sản phẩm.</p>
              }
            }
            @case ('error') {
              <p role="alert">{{ state.message }}</p>
              @if (state.previous; as old) {
                <p>Cache trước đó:
                   {{ old.data.length }} sản phẩm.</p>
              }
              <button type="button" (click)="facade.refresh()">
                Thử lại
              </button>
            }
          }
        }
      }
    </section>
  `,
})
export class CatalogPanelComponent {
  readonly facade = inject(CatalogFacade);

  changeCategory(raw: string): void {
    const category: Category =
      raw === 'hardware' || raw === 'service'
        ? raw
        : 'all';

    this.facade.setCategory(category);
  }
}
```

**Ghi chú:** Đoạn mẫu dùng `@if`/`@switch` và `@for` theo cú pháp control flow của Angular hiện đại. Các kiểu `Category`, `CatalogFacade` phải được import từ feature tương ứng. Component không trực tiếp gọi `http.get`; nó gửi thao tác thay filter/refresh tới facade.

Với nhánh `loading`/`error`, template đang minh họa **thông tin cache cũ** bằng số lượng. Nếu thật sự render sản phẩm cũ, phải gắn nhãn “dữ liệu có thể đã cũ”, kiểm soát UX và vẫn kiểm tra `state.key === currentKey()`. Không hiển thị cache cũ như kết quả đã xác nhận mới nhất.

### 9.1. Tại sao phải kiểm tra `state.key`?

`toObservable(this.normalizedQuery)` phát theo lịch effect của Angular. Ngay sau khi người dùng gõ, `query()` đã thay đổi đồng bộ nhưng state Observable có thể chưa chuyển sang `loading` của key mới. `state.key` bảo vệ khoảng chuyển tiếp đó.

Nếu cache hoặc API phụ thuộc vào locale, quyền, trang, thứ tự sắp xếp, tất cả yếu tố đó phải được biểu diễn trong key. Khi user logout, giao diện cũng nên lập tức ẩn nội dung phụ thuộc phiên, không chỉ đợi một request hoặc effect mới.

## 10. Timeline minh họa một phiên tải và refresh

Giả sử:

- TTL = **60 giây**.
- Cùng workspace `W1`, category `hardware`.
- Key A có term `ban`, key B có term `chuot`.
- API cho phép trả kết quả thành công hoặc lỗi theo request.
- Mỗi lần thay term đã được Angular ổn định và phát thành một giá trị Observable riêng.

| Mốc | Hành động | Cache | View state / HTTP |
| --- | --- | --- | --- |
| `t=0s` | Chọn A, chưa có cache | Rỗng | `loading(A)`; bắt đầu HTTP A1. |
| `t=2s` | A1 thành công, trả [P01,P02] | `A=[P01,P02], fetchedAt=2s` | `ready(A, network)`. |
| `t=10s` | Đổi B | Chỉ có A | `loading(B)`; bắt đầu HTTP B1. |
| `t=11s` | B1 lỗi | Chỉ có A | `error(B)`, không có previous của B. |
| `t=12s` | Quay lại A | A còn tươi (10s tuổi) | `ready(A, cache)`, không HTTP. |
| `t=20s` | Bấm Refresh trên A | A vẫn được giữ | `loading(A, previous=A)`; HTTP A2. |
| `t=21s` | A2 lỗi | A vẫn là snapshot ở 2s | `error(A, previous=A)`. |
| `t=65s` | Quay lại A qua B hoặc yêu cầu tải hợp lệ mới | A quá TTL | `loading(A, previous=A)`; HTTP A3. |
| `t=66s` | A3 thành công với [P01] | A được cập nhật ở 66s | `ready(A, network)`. |

**Lưu ý mốc `t=65s`:** TTL không tự tạo request khi đồng hồ chạm 60 giây. Phải có một **trigger mới** như chuyển query khỏi A rồi quay lại A, nút Refresh, polling hoặc hành động invalidation. Nếu chỉ ngồi yên trên màn hình A, facade không tự gửi HTTP vì cache hết tuổi.

### 10.1. Lỗi không được làm mất snapshot hợp lệ

Sau A2 lỗi ở `t=21s`:

```text
cache[A] = { data: [P01, P02], fetchedAt: 2s }
state = { kind: 'error', key: A,
          previous: cache[A], message: 'Không thể tải...' }
```

Không làm:

```ts
// Anti-pattern: nhầm kết quả rỗng với thất bại.
catchError(() => of([]));
```

khi ứng dụng cần phân biệt “backend trả danh sách rỗng hợp lệ” với “backend không trả được dữ liệu”. Nếu chủ động map lỗi thành fallback rỗng để tiếp tục vận hành, contract UI/telemetry phải ghi rõ đó **không phải snapshot thành công**.

## 11. Cancellation: hai lý do hủy khác nhau

### 11.1. Đổi query: bỏ request không còn liên quan

```ts
this.query$.pipe(
  switchMap(query => this.api.search(query)),
);
```

`switchMap` unsubscribe inner của query cũ khi query mới **được outer phát ra**. Với Angular `HttpClient`, unsubscribe thường hủy request phía client nếu còn pending. Nhưng backend đã nhận request có thể vẫn hoàn tất xử lý; không suy ra rollback nghiệp vụ.

Nếu dùng `mergeMap` hoặc `concatMap` cho một màn hình chỉ hiển thị kết quả của query hiện tại, response cũ có thể về sau response mới và gây ghi đè nếu không có guard.

### 11.2. Hủy view: đóng consumer cuối

`AsyncPipe` unsubscribe khi view bị hủy. Trong facade, `shareReplay({ bufferSize: 1, refCount: true })` quản lý subscription chung của `state$`:

- Nếu A và B cùng subscribe `state$`, một người rời đi không ngắt nguồn khi người còn lại vẫn đang nghe.
- Nếu **người cuối** unsubscribe trong lúc HTTP pending, pipeline upstream bị ngắt, inner HTTP hiện hành bị unsubscribe.
- `toObservable` bridge được tạo trong injection context của facade. Nó có vòng đời theo injector facade, **không nhất thiết bị destroy chỉ vì số subscriber của `state$` về 0**.

Nếu component giữ subscription thủ công, đặt `takeUntilDestroyed` **sau higher-order operator tạo inner** để ngắt toàn cây. Đặt trước `switchMap` có thể chỉ hoàn tất outer, còn inner chưa xong vẫn sống.

### 11.3. Cùng key nhưng refresh lặp

Trong ví dụ chính, hai lần bấm Refresh gần nhau tạo hai command. Outer `switchMap` chọn **lệnh mới nhất**, vì vậy request của lần refresh đầu bị unsubscribe khi lệnh thứ hai đến.

Có thể chọn chính sách khác:

| Nghiệp vụ | Operator/chiến lược | Hệ quả |
| --- | --- | --- |
| Chỉ quan tâm kết quả mới nhất | `switchMap` | Hủy inner cũ khi command mới tới. |
| Không cho refresh chồng | `exhaustMap` | Bỏ command mới trong lúc request còn chạy. |
| Mọi command phải thực hiện đủ, theo thứ tự | `concatMap` | Xếp hàng; cần quản lý lỗi và độ dài hàng đợi. |
| Nhiều request độc lập song song | `mergeMap` có giới hạn concurrency | Có thể không đúng thứ tự kết quả; cần key/ID. |
| Nhiều consumer cùng cần **một fetch theo key** | In-flight dedupe có refCount | Share request, ngắt khi không còn consumer. |

Nếu refresh là một thao tác ghi quan trọng (ví dụ “xác nhận thanh toán”), đừng dùng `switchMap` mà không xét semantics backend; unsubscribe client không bảo đảm hủy giao dịch.

## 12. `shareReplay` không thay thế cache có chính sách

Trong facade:

```ts
readonly state$ = commands$.pipe(
  switchMap(command => this.resolve(command.query, command.force)),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`shareReplay` giúp **nhiều consumer của cùng Observable instance** dùng chung một pipeline upstream và nhận trạng thái gần nhất. Nhưng đây **không phải** cache keyed có TTL, invalidation hay phân quyền.

| Trường hợp | Điều `shareReplay` có thể làm | Điều nó không tự làm |
| --- | --- | --- |
| Hai consumer subscribe cùng `state$` | Chia sẻ một upstream active. | Không tự chia sẻ hai Observable tạo độc lập. |
| HTTP trực tiếp đã complete thành công | Có thể replay snapshot cuối cho người đến sau. | Không tự kiểm tra TTL rồi refetch. |
| Upstream dài hạn (query/refresh) còn chạy, refCount về 0 | Với `refCount: true`, unsubscribe/reset upstream. | Không tự xóa cache `Map` private trong facade. |
| Request lỗi chưa được bắt | Mặc định có thể reset connector sau error. | Không quyết định UX nên giữ cache cũ hay hiển thị lỗi gì. |
| Lỗi được `catchError` thành state | `shareReplay` có thể replay **giá trị error state**. | Không hiểu error state là dữ liệu quá hạn. |
| Đổi scope user/tenant | Không tự invalidate dữ liệu cũ theo quyền. | Không thay thế quản lý identity và backend auth. |

### 12.1. Vì sao bắt lỗi ở inner?

```ts
const stable$ = query$.pipe(
  switchMap(query => api.search(query).pipe(
    map(items => ({ kind: 'ready', items })),
    catchError(() => of({ kind: 'error' })),
  )),
);
```

Nếu lỗi HTTP được biến thành **một giá trị state trong inner**, outer `query$` vẫn tiếp tục lắng nghe query mới. Nếu `catchError` đặt sau cả outer pipeline và trả `of(errorState)` hữu hạn, output có thể hoàn tất, khiến thay query sau không còn được xử lý bởi subscription cũ.

### 12.2. Error notification khác error state

Hai cách sau không tương đương:

```ts
// A: lỗi terminal chưa được xử lý đi vào shareReplay.
const raw$ = http.get('/api/data').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

// B: lỗi được chuyển thành giá trị rồi hoàn tất trước shareReplay.
const state$ = http.get('/api/data').pipe(
  catchError(() => of({ kind: 'error' } as const)),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Theo ngữ nghĩa RxJS 7 thông dụng, `shareReplay` mặc định reset sau **error terminal** của nguồn, nhưng có thể giữ **giá trị error state** khi Observable đã hoàn tất bình thường. Nếu phải retry sau lỗi, cần trigger mới hoặc cơ chế invalidation; không mặc định “shareReplay tự retry”.

## 13. Khi nhiều facade khác nhau cùng cần một request: in-flight dedupe

`shareReplay` ở cuối `CatalogFacade.state$` chỉ chia sẻ các subscription **vào cùng instance facade**. Hai host component được provide hai facade khác nhau vẫn có cache riêng và có thể gửi hai HTTP request giống nhau.

Khi nghiệp vụ muốn **share HTTP theo key giữa nhiều component**, nên có một cache/query service owner rộng hơn, hỗ trợ:

- Map snapshot thành công theo key.
- Map request **đang chạy** theo key.
- Một Observable instance duy nhất cho cùng request đang chạy.
- Chính sách `refCount` để không giữ request vô chủ.
- Invalidation chính xác và bảo vệ khỏi request cũ ghi lại cache sau khi đã xóa.

### 13.1. Mẫu in-flight dedupe tối giản

```ts
import { Injectable, inject } from '@angular/core';
import {
  Observable,
  defer,
  finalize,
  map,
  shareReplay,
  tap,
} from 'rxjs';

@Injectable({ providedIn: 'root' })
export class CatalogRequestCache {
  private readonly api = inject(CatalogApi);
  private readonly now = inject(CATALOG_CLOCK);

  private readonly snapshots =
    new Map<string, Snapshot<readonly Product[]>>();

  private readonly inFlight =
    new Map<string, Observable<Snapshot<readonly Product[]>>>();

  private epoch = 0;

  getCached(query: CatalogQuery): Snapshot<readonly Product[]> | undefined {
    return this.snapshots.get(makeCacheKey(query));
  }

  load(query: CatalogQuery): Observable<Snapshot<readonly Product[]>> {
    const id = makeCacheKey(query);
    const active = this.inFlight.get(id);

    if (active) return active;

    const generation = this.epoch;

    const shared$ = defer(() => this.api.search(query)).pipe(
      map(products => ({
        data: [...products],
        fetchedAt: this.now(),
      } as Snapshot<readonly Product[]>)),
      tap(snapshot => {
        // Không cho request cũ repopulate cache sau clearAll().
        if (generation === this.epoch) {
          this.snapshots.set(id, snapshot);
        }
      }),
      finalize(() => {
        // Không xóa request mới nếu một request cũ kết thúc muộn.
        if (this.inFlight.get(id) === shared$) {
          this.inFlight.delete(id);
        }
      }),
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    this.inFlight.set(id, shared$);
    return shared$;
  }

  invalidate(query: CatalogQuery): void {
    this.snapshots.delete(makeCacheKey(query));
  }

  clearAll(): void {
    this.epoch++;
    this.snapshots.clear();
    this.inFlight.clear();
  }
}
```

Đây là mẫu **giải thích dedupe request**, chưa phải cache hoàn chỉnh có TTL, refresh và hủy theo phiên. Khi consumer cuối unsubscribe, `shareReplay({ refCount: true })` ngắt upstream đang hoạt động; `finalize` xóa entry in-flight. Nếu request thành công, snapshot được ghi vào Map trước khi hoàn tất upstream.

**Quan trọng:** `clearAll()` trong mẫu này **không chủ động hủy mọi request đã được subscribe**; nó chỉ bỏ tham chiếu Map và tăng epoch, ngăn request cũ ghi lại snapshot. Nếu yêu cầu logout phải ngắt ngay mọi request, cần thêm cơ chế `cancel$`/subscription owner theo phiên và ngừng hiển thị dữ liệu ngay, không chỉ tăng epoch. Các subscriber cũ có thể vẫn nhận response nếu không bị dừng riêng.

### 13.2. Vì sao `finalize` đặt trước `shareReplay`?

```ts
const shared$ = source$.pipe(
  finalize(() => console.log('Một upstream subscription kết thúc')),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`finalize` trước `shareReplay` quan sát vòng đời **upstream chung**, nên phù hợp để xóa một bản ghi `inFlight` khi request chung hoàn tất, lỗi hoặc bị ngắt vì consumer cuối rời đi. Nếu đặt `finalize` sau `shareReplay`, callback chạy theo **mỗi consumer** unsubscribe, có thể xóa in-flight quá sớm trong khi consumer khác vẫn đang sử dụng HTTP.

### 13.3. Cache snapshot và in-flight Map phục vụ hai mục tiêu khác nhau

| Map | Giữ gì? | Khi nào xóa? |
| --- | --- | --- |
| `snapshots` | Kết quả thành công gần nhất, timestamp | TTL eviction, invalidation, logout, giới hạn dung lượng |
| `inFlight` | Observable của request chưa kết thúc | Khi complete/error/unsubscribe upstream; hoặc hủy rõ theo scope |
| `CatalogFacade.state$` | View state của **truy vấn hiện hành** | Khi vòng đời consumer/facade thay đổi |
| `queryState` | Bộ lọc hiện hành | Khi user đổi điều kiện hoặc reset form |

Không thêm cả `loading` lẫn `error` vào `snapshots` trừ khi contract cache thực sự cần lưu chúng như một phần dữ liệu có version và expiry riêng.

## 14. Invalidation: xóa cache khác với refresh dữ liệu đang hiển thị

Giả sử thao tác cập nhật tên sản phẩm P01 thành công. Có thể cần:

1. Cập nhật hoặc invalidate snapshot sản phẩm P01.
2. Invalidate những danh sách catalog chứa P01 hoặc phụ thuộc bộ lọc của nó.
3. Nếu màn hình đang mở, kích hoạt refresh để lấy dữ liệu đúng.
4. Đảm bảo request đang chạy trước mutation **không được ghi đè cache mới** nếu nó trả về muộn.
5. Nếu có optimistic update, nêu rõ rollback/confirmation.

`invalidate(key)` tự nó chỉ xóa cache entry, **không tự khiến `state$` đang `ready` thay đổi**. Mô hình chính cung cấp `invalidateAndRefresh()` để xóa và phát một lệnh refresh cho view có subscriber.

Với một root cache có nhiều consumer, invalidation cần phát tín hiệu theo key cho những query liên quan hoặc dùng Store/actions làm nguồn điều phối; không nên mong `Map.delete` tự khiến Angular template phản ứng, vì `Map` private không phải Signal.

### 14.1. Quy tắc tránh “stale request repopulates cache”

Timeline nguy hiểm:

```text
t0: HTTP A1 bắt đầu dựa trên dữ liệu version 1.
t1: Mutation cập nhật dữ liệu lên version 2; cache[A] bị invalidate.
t2: HTTP A1 trả về version 1, ghi lại cache[A].
t3: UI xem cache tưởng là dữ liệu mới.
```

Biện pháp thường dùng:

- Hủy/loại kết quả request cũ khi invalidation hoặc key/version thay đổi.
- Gắn `requestId`, `generation` hoặc `epoch` vào request và chỉ ghi khi còn hợp lệ.
- Dùng version/ETag của backend khi dữ liệu cạnh tranh, thay vì chỉ dựa vào thứ tự response.
- Xác định ownership của request để một HTTP lâu đời không âm thầm ghi state toàn cục sau khi ngữ cảnh đã đổi.

Trong facade đơn có `switchMap`, request cũ bị unsubscribe khi có command mới **được phát**; với cache chung nhiều consumer cần kiểm soát generation rõ hơn.

## 15. Lỗi mạng, retry và thông báo có ý nghĩa

Không nên phát trực tiếp toàn bộ thông tin lỗi HTTP lên UI hoặc lưu vô hạn trong cache. Một hợp đồng tối giản:

```ts
type PublicError =
  | Readonly<{ code: 'NETWORK'; message: string }>
  | Readonly<{ code: 'UNAUTHORIZED'; message: string }>
  | Readonly<{ code: 'NOT_FOUND'; message: string }>
  | Readonly<{ code: 'UNKNOWN'; message: string }>;
```

Ứng dụng thực tế nên phân loại lỗi dựa trên status, domain error code và quyền user. Không đoán “mọi `HttpErrorResponse.status === 0` đều chắc chắn mất internet”; nó còn có thể liên quan CORS hoặc lỗi phía client.

### 15.1. Retry phải phân biệt lỗi tạm thời với lỗi cố định

| Lỗi | Chính sách thường hợp lý |
| --- | --- |
| Mất kết nối nhất thời hoặc HTTP 503 | Có thể retry giới hạn với backoff; tránh retry dồn dập |
| HTTP 401 | Thường cần xử lý session/auth, không retry vô hạn |
| HTTP 403 | Không hiển thị cache nhạy cảm đã bị revoke |
| HTTP 404 cho ID hiện hành | State not-found rõ nghĩa hoặc error tùy nghiệp vụ |
| Validation 400 | Hiện thông tin dữ liệu sai; không retry cùng payload mù quáng |
| Mutation không idempotent | Cần idempotency key/confirmation trước khi retry |

Với GET tìm kiếm, `retry({ count: 2, delay: 500 })` có thể hợp lý trong một số hệ thống, nhưng không bắt buộc. Khi đổi key, `switchMap` phải hủy cả chuỗi retry/timer của key trước. Đặt retry **bên trong** inner request, không cho một lệnh retry của query A tiếp tục cập nhật query B.

### 15.2. Khi refresh lỗi mà có cache cũ

Hiển thị:

> Không thể cập nhật dữ liệu. Đang hiển thị bản cuối được tải thành công lúc 10:00.

Không hiển thị:

> Đã tải thành công 2 sản phẩm.

nếu dữ liệu chỉ là snapshot cũ và refresh hiện tại thất bại. `ready` và `error(previous)` có ý nghĩa khác nhau dù cả hai có thể có cùng mảng sản phẩm.

## 16. Vòng đời cache service: root, component và feature

| Owner | Ưu điểm | Điều phải lưu ý |
| --- | --- | --- |
| Component-scoped facade | State/refresh/selection độc lập giữa các panel | Mỗi panel có cache riêng, có thể gọi trùng HTTP |
| Feature-scoped facade | Nhiều view cùng feature dùng một state hiện hành | Injector feature/route không phải lúc nào hủy ngay khi navigate |
| Root keyed cache | Dedupe và reuse qua các route | TTL, eviction, phân vùng user/tenant, logout/reset |
| NgRx Store | State và action có cấu trúc, nhiều màn hình cùng đọc | Không tự bảo đảm TTL, request dedupe hay reset đúng phạm vi |
| Backend/cache server | Dữ liệu dùng chung nhiều client và có ETag/version | Cần authorization, cache-control và consistency thực tế |

Một service `providedIn: 'root'` chỉ nghĩa là **instance được cung cấp từ root injector**; nó không tự biến mỗi lần gọi `http.get(...).pipe(shareReplay(...))` thành cache chung. Nếu mỗi lần gọi tạo Observable mới, mỗi Observable có bộ đệm riêng và có thể gửi request riêng.

Ngược lại, một service component-scoped có thể **dùng root cache theo key** rồi chỉ giữ state loading/error của chính view. Đây thường là ranh giới hữu ích: dữ liệu sản phẩm được cache dùng chung, trạng thái tương tác của panel vẫn local.

## 17. NgRx: một mô hình trạng thái nhất quán ở phạm vi rộng

Trong feature NgRx, cùng tư duy key và union state có thể được tổ chức bằng actions, reducer, selector và Effect.

### 17.1. State đề xuất

```ts
type CatalogFeatureState = Readonly<{
  currentKey: string | null;
  viewsByKey: Readonly<Record<string, CatalogViewState>>;
  snapshotsByKey: Readonly<Record<
    string,
    Snapshot<readonly Product[]>
  >>;
}>;

// Đây là skeleton minh họa.
// Production Store có thể dùng entity/query adapter và cache manager
// thay cho các object Record lớn không giới hạn.
```

Một Store không nên lưu cùng một `loading/error` riêng lẻ không có khóa khi nhiều query có thể chạy đồng thời. Có thể có `viewsByKey` hoặc một state cho query hiện hành kèm cache keyed riêng; điều quan trọng là **tính nhất quán của phạm vi mỗi field**.

### 17.2. Hướng chuyển trạng thái qua action

```text
loadRequested(key, requestId)
  -> reducer: loading(key, previous=snapshotsByKey[key])
  -> Effect: gọi HTTP
      -> loadSucceeded(key, requestId, data, fetchedAt)
      -> loadFailed(key, requestId, error)

reducer khi nhận outcome:
  - đối chiếu requestId/key còn hợp lệ,
  - chỉ update snapshot khi success,
  - lỗi giữ snapshot cũ nếu contract cho phép.
```

Nếu dùng `switchMap` trong Effect, request cũ được unsubscribe theo action mới; nếu dùng `mergeMap` vì cần nhiều query cùng lúc, reducer phải bảo vệ `requestId` **riêng cho từng key**. Đừng chỉ dựa vào thứ tự action tới để suy ra response nào còn hợp lệ.

### 17.3. Selector là derived state, không tự tạo request

```ts
// Giả định selectCatalogFeature đã khai báo trong feature.
export const selectCurrentView = createSelector(
  selectCatalogFeature,
  feature => feature.currentKey
    ? feature.viewsByKey[feature.currentKey] ?? { kind: 'idle' }
    : { kind: 'idle' },
);
```

`createSelector` từ `@ngrx/store` được import trong feature thật. Selector thuần có thể lấy view state theo key; nó không nên tự gọi HTTP hoặc mutate cache. HTTP thuộc Effect/service có hợp đồng vòng đời. Nếu app dùng NgRx SignalStore/ComponentStore, nguyên tắc key, cache, loading và error vẫn tương tự dù API khác.

### 17.4. Không bắt buộc dùng NgRx

Với một form/panel đơn lẻ, component-scoped facade bằng Signals và RxJS thường đủ. NgRx hữu ích khi nhiều màn hình chia sẻ một tập entity, có workflow actions lớn, cần selector và khả năng kiểm soát state rõ. Thêm Store không thay thế quyết định về TTL, invalidation, caching và request cancellation.

## 18. Kiểm thử mô hình: không chỉ kiểm tra một kết quả thành công

Test nên kiểm chứng **chuỗi trạng thái**, **số lần HTTP**, **cache theo key**, **teardown** và **khả năng thử lại sau lỗi**. Không chỉ so sánh mảng sản phẩm cuối.

### 18.1. Host test dùng đúng facade component-scoped

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { TestBed, ComponentFixture } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

@Component({
  standalone: true,
  imports: [AsyncPipe],
  providers: [CatalogFacade],
  template: `
    @if (facade.state$ | async; as state) {
      <p>{{ state.kind }}</p>
    }
  `,
})
class CatalogTestHost {
  readonly facade = inject(CatalogFacade);
}
```

Để kiểm soát TTL, test override `CATALOG_CLOCK`. Ví dụ chung:

```ts
describe('CatalogFacade state/cache', () => {
  let fixture: ComponentFixture<CatalogTestHost>;
  let http: HttpTestingController;
  let now: number;

  beforeEach(() => {
    now = 1_000;

    TestBed.configureTestingModule({
      imports: [CatalogTestHost],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: CATALOG_CLOCK, useValue: () => now },
      ],
    });

    fixture = TestBed.createComponent(CatalogTestHost);
    http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
  });

  afterEach(() => {
    fixture.destroy();
    http.verify();
  });

  function expectSearch(term: string) {
    return http.expectOne(request =>
      request.url === '/api/workspaces/demo/catalog' &&
      request.params.get('q') === term &&
      request.params.get('category') === 'all',
    );
  }

  it('cache hit khi quay lại key còn tươi', () => {
    const facade = fixture.componentInstance.facade;
    const states: CatalogViewState[] = [];
    const sub = facade.state$.subscribe(state => states.push(state));

    facade.setTerm('ban');
    fixture.detectChanges();

    expectSearch('ban').flush([
      { id: 'P01', name: 'Bàn', category: 'hardware' },
    ]);

    facade.setTerm('chuot');
    fixture.detectChanges();
    expectSearch('chuot').flush([]);

    now = 20_000;
    facade.setTerm('ban');
    fixture.detectChanges();

    http.expectNone(request =>
      request.url === '/api/workspaces/demo/catalog' &&
      request.params.get('q') === 'ban',
    );

    const last = states.at(-1);
    expect(last?.kind).toBe('ready');
    if (last?.kind === 'ready') {
      expect(last.source).toBe('cache');
      expect(last.snapshot.data.map(p => p.id)).toEqual(['P01']);
    }

    sub.unsubscribe();
  });
});
```

Test này kiểm tra **cùng key** được trả từ cache mà không có request mới; nó không suy kết quả từ việc `shareReplay` có thể phát lại một state cũ không đúng key.

### 18.2. Test cache hết TTL nhưng giữ previous trong loading

```ts
it('refresh sau TTL giữ previous đúng key và tải lại', () => {
  const facade = fixture.componentInstance.facade;
  const states: CatalogViewState[] = [];
  const sub = facade.state$.subscribe(s => states.push(s));

  facade.setTerm('ban');
  fixture.detectChanges();

  expectSearch('ban').flush([
    { id: 'P01', name: 'Bàn', category: 'hardware' },
  ]);

  // Chuyển sang một key khác rồi quay lại để phát sinh command query.
  facade.setTerm('chuot');
  fixture.detectChanges();
  expectSearch('chuot').flush([]);

  now = 61_100; // Tuổi của snapshot ban = 60.100 ms, quá TTL 60 s.
  facade.setTerm('ban');
  fixture.detectChanges();

  const pending = states.at(-1);
  expect(pending?.kind).toBe('loading');

  if (pending?.kind === 'loading') {
    expect(pending.previous?.data.map(x => x.id)).toEqual(['P01']);
  }

  expectSearch('ban').flush([
    { id: 'P02', name: 'Bàn mới', category: 'hardware' },
  ]);

  const last = states.at(-1);
  expect(last?.kind).toBe('ready');
  if (last?.kind === 'ready') {
    expect(last.snapshot.data.map(p => p.id)).toEqual(['P02']);
    expect(last.source).toBe('network');
  }

  sub.unsubscribe();
});
```

Ở đây `fetchedAt` của A là 1000 ms; ở `now=61_100`, tuổi là 60.100 ms. Test không phụ thuộc đồng hồ ngoài. Quan trọng là **previous giữ P01 trong loading** nhưng khi HTTP thành công thì snapshot mới P02 thay thế.

### 18.3. Test lỗi không xóa cache và vẫn refresh tiếp được

```ts
it('lỗi khi refresh giữ previous và không làm chết stream', () => {
  const facade = fixture.componentInstance.facade;
  const states: CatalogViewState[] = [];
  const sub = facade.state$.subscribe(s => states.push(s));

  facade.setTerm('ban');
  fixture.detectChanges();

  expectSearch('ban').flush([
    { id: 'P01', name: 'Bàn', category: 'hardware' },
  ]);

  facade.refresh();
  expectSearch('ban').flush('offline', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  const failed = states.at(-1);
  expect(failed?.kind).toBe('error');

  if (failed?.kind === 'error') {
    expect(failed.previous?.data.map(p => p.id)).toEqual(['P01']);
  }

  facade.refresh(); // Vẫn có thể phát command sau lỗi.
  expectSearch('ban').flush([
    { id: 'P02', name: 'Bàn mới', category: 'hardware' },
  ]);

  const recovered = states.at(-1);
  expect(recovered?.kind).toBe('ready');
  if (recovered?.kind === 'ready') {
    expect(recovered.snapshot.data[0].id).toBe('P02');
  }

  sub.unsubscribe();
});
```

Đừng viết test chỉ assert `HTTP 503 => []`: nó có thể che mất sự khác biệt giữa lỗi và danh sách rỗng hợp lệ.

### 18.4. Test hủy request của key cũ

```ts
it('hủy HTTP A khi query B thay thế', () => {
  const facade = fixture.componentInstance.facade;

  facade.setTerm('ban');
  fixture.detectChanges();
  const requestA = expectSearch('ban');

  facade.setTerm('chuot');
  fixture.detectChanges();

  expect(requestA.cancelled).toBeTrue();

  const requestB = expectSearch('chuot');
  requestB.flush([
    { id: 'P03', name: 'Chuột', category: 'hardware' },
  ]);

  expect(fixture.nativeElement.textContent).toContain('ready');
});
```

`TestRequest.cancelled` xác nhận request bị ngắt phía client. Nó không chứng minh backend đã dừng mọi công việc nhận trước đó.

### 18.5. Test hai consumer chỉ tạo một request

```ts
it('chia sẻ pipeline HTTP của cùng facade', () => {
  const facade = fixture.componentInstance.facade;

  const a: CatalogViewState[] = [];
  const b: CatalogViewState[] = [];

  const subA = facade.state$.subscribe(s => a.push(s));
  const subB = facade.state$.subscribe(s => b.push(s));

  facade.setTerm('ban');
  fixture.detectChanges();

  const request = expectSearch('ban');
  http.expectNone(r =>
    r.url === '/api/workspaces/demo/catalog' &&
    r.params.get('q') === 'ban',
  );

  request.flush([
    { id: 'P01', name: 'Bàn', category: 'hardware' },
  ]);

  expect(a.at(-1)?.kind).toBe('ready');
  expect(b.at(-1)?.kind).toBe('ready');

  subA.unsubscribe();
  subB.unsubscribe();
});
```

`expectSearch` đã lấy request duy nhất đang mở trong `HttpTestingController`, và `expectNone` kiểm tra không có request cùng key khác. Nếu hai facade khác nhau có query giống nhau, test này không đảm bảo chúng chia sẻ: lúc đó cần root request cache/in-flight dedupe như mục 13.

### 18.6. Test consumer cuối rời khi HTTP pending

```ts
it('ngắt HTTP pending khi host bị destroy', () => {
  const facade = fixture.componentInstance.facade;

  facade.setTerm('ban');
  fixture.detectChanges();

  const request = expectSearch('ban');

  fixture.destroy(); // AsyncPipe là consumer cuối.
  expect(request.cancelled).toBeTrue();
});
```

Lời gọi `fixture.destroy()` cũng xuất hiện trong `afterEach`; việc destroy lặp fixture trong test harness thông thường không được dùng như một yêu cầu nghiệp vụ, nhưng có thể tránh lặp bằng cách kiểm tra trạng thái fixture hoặc để test tự chủ động cleanup. Điểm quan trọng là assert **request bị hủy**, không chỉ DOM đã biến mất.

### 18.7. Những tình huống cần test bổ sung

Trước khi lập ma trận mở rộng, có thể kiểm tra riêng ranh giới workspace:

```ts
it('không lấy previous của W1 để hiển thị dưới key W2', () => {
  const facade = fixture.componentInstance.facade;
  const states: CatalogViewState[] = [];
  const sub = facade.state$.subscribe(state => states.push(state));

  facade.resetForScope('W1');
  facade.setTerm('ban');
  fixture.detectChanges();

  http.expectOne(request =>
    request.url === '/api/workspaces/W1/catalog' &&
    request.params.get('q') === 'ban',
  ).flush([{ id: 'P01', name: 'Bàn W1', category: 'hardware' }]);

  facade.resetForScope('W2');
  facade.setTerm('ban');
  fixture.detectChanges();

  const current = states.at(-1);
  expect(current?.kind).toBe('loading');
  if (current?.kind === 'loading') {
    expect(current.previous).toBeUndefined();
    expect(current.key).toBe(makeCacheKey({
      scopeId: 'W2', category: 'all', term: 'ban',
    }));
  }

  http.expectOne(request =>
    request.url === '/api/workspaces/W2/catalog' &&
    request.params.get('q') === 'ban',
  ).flush([{ id: 'Q01', name: 'Bàn W2', category: 'hardware' }]);

  const ready = states.at(-1);
  expect(ready?.kind).toBe('ready');
  if (ready?.kind === 'ready') {
    expect(ready.snapshot.data.map(product => product.id)).toEqual(['Q01']);
  }

  sub.unsubscribe();
});
```

Ở đây `resetForScope` xóa cache trước đó. Giao diện thật cũng cần ngừng hiển thị nội dung thuộc phiên user cũ ngay khi logout/đổi quyền, không chỉ chờ `toObservable` phát state của W2.

| Tình huống | Invariant |
| --- | --- |
| Query ngắn hơn hai ký tự | `idle`, không tạo HTTP |
| HTTP trả danh sách rỗng thành công | `ready(data=[])`, không phải `idle` hoặc `error` |
| Cache fresh cùng key | `ready(cache)`, không tạo HTTP |
| Cache quá TTL | `loading(previous)` rồi HTTP mới |
| Refresh khi cache còn fresh | Vẫn buộc fetch, `loading(previous)` |
| Refresh lỗi | `error(previous)`, cache thành công cũ không bị xóa |
| Refresh thành công | Cache mới có `fetchedAt` mới, state `ready(network)` |
| Đổi key khi HTTP đang chạy | Request cũ được unsubscribe |
| Đổi scope W1 sang W2 | Không hiển thị previous W1 trong state W2 |
| Hai consumer cùng facade | Cùng một upstream HTTP |
| Consumer cuối rời | HTTP pending bị hủy |
| Hai facade dùng root cache | In-flight dedupe theo key nếu đó là yêu cầu |
| Invalidation lúc request cũ chưa xong | Request cũ không repopulate cache mới |
| Logout giữa request | Ẩn dữ liệu cũ, dừng/không chấp nhận response cũ |
| Dữ liệu phân trang | Không nhận lẫn page/cursor hoặc filter key khác |
| Có optimistic mutation | Có rollback/confirmation và invalidate query liên quan |

## 19. Bài thực hành: danh mục cho hai workspace

Một ứng dụng Angular quản lý danh mục sản phẩm tại hai workspace `W1` và `W2`. Giao diện có bộ lọc `category`, `term`, nút **Làm mới** và một vùng hiển thị kết quả. Cache có TTL **60 giây**. Backend trả sản phẩm theo workspace, nên **W1 và W2 không được dùng chung snapshot**.

### 19.1. Dữ kiện

| Mốc | Sự kiện | Kết quả API (nếu có) |
| --- | --- | --- |
| `t=0s` | Mở W1, term `ban`, category `hardware` | Cache chưa có; HTTP A1 bắt đầu |
| `t=2s` | HTTP A1 thành công | `[P01,P02]` |
| `t=10s` | Chuyển term `chuot` trong W1 | HTTP B1 bắt đầu |
| `t=11s` | HTTP B1 lỗi 503 | Không có response sản phẩm thành công |
| `t=12s` | Quay lại term `ban` của W1 | Snapshot A vẫn dưới TTL |
| `t=20s` | Bấm Refresh cho A | HTTP A2 bắt đầu, giữ snapshot A làm previous |
| `t=21s` | HTTP A2 lỗi | Snapshot A vẫn là `[P01,P02]` |
| `t=65s` | Chuyển khỏi A rồi trở lại A | Cache A quá TTL; HTTP A3 bắt đầu |
| `t=66s` | A3 thành công | `[P01]` |
| `t=70s` | Chuyển sang W2, cùng term `ban` | API W2 chưa có cache |
| `t=71s` | HTTP W2 thành công | `[Q01]` |

Mốc `t=65s` có **hành động tạo lại query A**, không phải TTL tự khởi động HTTP. Các ID P và Q minh họa dữ liệu thuộc workspace khác nhau. Không cộng số liệu W1/W2 như một cache duy nhất.

### 19.2. Yêu cầu thực hành

1. Định nghĩa `CatalogQuery`, hàm chuẩn hóa, `makeCacheKey` chứa workspace/category/term và `Snapshot` có timestamp.
2. Thiết kế union `idle/loading/ready/error`, cho phép `previous` ở loading/error nhưng bắt buộc cùng key.
3. Viết hàm `resolve(query, force)`: hit cache fresh trả ready(cache), miss/stale phát loading rồi HTTP, lỗi phát error(previous).
4. Vẽ các state chuyển từ `t=0` tới `t=71s` và nêu chính xác lúc nào cache được ghi hoặc giữ nguyên.
5. Giải thích vì sao `t=12s` không cần HTTP và vì sao `t=20s` vẫn cần HTTP dù cache còn tươi.
6. Khi chuyển W1 → W2 ở `t=70s`, nêu vì sao không thể dùng `[P01]` làm previous của W2.
7. Tạo refresh command không phụ thuộc việc query có thay đổi, rồi chọn `switchMap` hoặc `exhaustMap` theo chính sách UX cụ thể.
8. Viết ít nhất năm test: cache hit, TTL expired, refresh lỗi có previous, request A bị hủy khi chuyển key, hai consumer cùng facade chỉ có một HTTP.
9. Mở rộng nếu có hai component khác nhau cùng cần dữ liệu W1: thiết kế root in-flight dedupe để không gọi trùng request; chỉ rõ scope và cách cleanup.
10. Nêu cách chống request cũ repopulate cache khi logout/invalidation và vì sao backend vẫn phải kiểm tra quyền.

### 19.3. Gợi ý tự đối chiếu

- A1 thành công ở `t=2s` tạo snapshot W1/hardware/ban với `fetchedAt=2s`.
- B1 lỗi ở `t=11s` tạo `error(B)` không có previous B; **không làm mất cache A**.
- Tại `t=12s`, tuổi cache A là 10 giây, vì vậy `ready(A, cache)` và không HTTP.
- Tại `t=20s`, lệnh Refresh bỏ qua TTL: `loading(A, previous=[P01,P02])` rồi A2.
- A2 lỗi ở `t=21s`: `error(A, previous=[P01,P02])`; snapshot A vẫn có `fetchedAt=2s`.
- Tại `t=65s`, cache A 63 giây tuổi nên quá TTL; A3 bắt đầu và thành công ở `t=66s`, snapshot A đổi thành `[P01]`.
- Khi chuyển sang W2 ở `t=70s`, key khác nên không dùng dữ liệu W1 làm previous; W2 nhận `[Q01]` sau HTTP thành công.
- `shareReplay` chia sẻ subscription vào **cùng Observable instance**, còn cache theo key, TTL và authorization phải có quy tắc riêng.

## 20. Checklist review service trạng thái

- [ ] Đã phân biệt cache snapshot, request lifecycle, query key và view state.
- [ ] State có union `idle/loading/ready/error` hoặc mô hình tương đương không cho phép tổ hợp mâu thuẫn.
- [ ] Danh sách rỗng thành công khác lỗi HTTP và chưa từng tải.
- [ ] Cache chỉ ghi dữ liệu được chấp nhận từ lần tải thành công.
- [ ] Mọi cache/HTTP state có key đầy đủ: workspace/tenant, query, page/sort, quyền và phiên dữ liệu khi phù hợp.
- [ ] TTL rõ đơn vị và mốc so sánh; hết TTL không bị nhầm là tự refresh.
- [ ] Stale data chỉ hiển thị khi hợp đồng nghiệp vụ cho phép, có nhãn/cảnh báo rõ.
- [ ] Refresh là một command độc lập với thay đổi query và có chính sách concurrency.
- [ ] HTTP error được bắt ở scope inner, outer còn hoạt động cho lần tải mới.
- [ ] `switchMap`/requestId/generation bảo vệ kết quả lỗi thời khi key thay đổi.
- [ ] `shareReplay` chỉ đảm nhận sharing/replay theo hợp đồng, không bị dùng thay TTL hoặc invalidation.
- [ ] Có in-flight dedupe nếu nhiều owner phải dùng chung một HTTP cùng key.
- [ ] Không cho request cũ ghi lại cache sau invalidation/logout.
- [ ] Dữ liệu người dùng cũ được ẩn/xóa khi đổi phiên; backend xác thực quyền độc lập.
- [ ] Cache có giới hạn bộ nhớ, chính sách eviction và cập nhật sau mutation.
- [ ] `AsyncPipe`/`toSignal`/`takeUntilDestroyed` quản lý subscription theo owner.
- [ ] NgRx Store/Signals/RxJS chỉ có nguồn sự thật phù hợp, selector và `computed` là dẫn xuất thuần.
- [ ] Test kiểm tra chuỗi state, số HTTP, cache hit/miss, timeout/TTL, cancellation, sharing và cleanup.

**Ghi nhớ:** Quản lý cache, loading và lỗi nhất quán không phải là đặt thêm vài boolean bên cạnh dữ liệu. Hãy xác định **key của dữ liệu**, lưu riêng **snapshot thành công**, dùng một **state có ngữ nghĩa rõ** cho phiên truy vấn hiện tại, và chọn chính sách **cache freshness, refresh, error fallback, cancellation và chia sẻ request** một cách tường minh. Signals giúp biểu diễn state đồng bộ, RxJS điều phối HTTP và vòng đời, NgRx hỗ trợ state chia sẻ có cấu trúc; nhưng tính đúng đắn của cache và quyền truy cập vẫn phụ thuộc vào contract và kiểm thử của ứng dụng.
