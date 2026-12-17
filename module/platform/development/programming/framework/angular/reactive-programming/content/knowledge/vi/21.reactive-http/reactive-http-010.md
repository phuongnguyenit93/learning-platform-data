# Cache theo khóa cùng cơ chế invalidation sau cập nhật

Trong **ANGULAR_REACTIVE_PROGRAMMING**, ứng dụng Angular tổ chức **trạng thái hiện tại** bằng Signals, điều phối **luồng sự kiện và tác vụ bất đồng bộ** bằng RxJS, và có thể dùng NgRx để quản lý state tập trung. Một bài toán HTTP thường gặp là nhiều component cùng yêu cầu một sản phẩm: nếu mỗi consumer tự gọi `HttpClient.get()`, ứng dụng có thể tải trùng; nếu cache một kết quả mãi mãi, màn hình lại hiển thị dữ liệu cũ sau khi người dùng cập nhật sản phẩm.

Giải pháp không chỉ là thêm `shareReplay(1)`. Cần thiết kế **cache theo khóa (keyed cache)** để xác định hai yêu cầu nào được dùng chung, và một **cơ chế invalidation** để đánh dấu dữ liệu đã lưu là không còn đáng tin sau một mutation thành công. Với các consumer **đang mở**, invalidation còn phải dẫn đến **một lần đọc lại** theo chính sách rõ ràng; xóa một entry trong `Map` không tự làm Observable đã subscribe phát dữ liệu mới.

Bài thuộc chương **HTTP phản ứng**, tập trung vào luồng:

```text
Component A ───┐
               ├─> cache[scope + productId] ──> HTTP GET ──> kết quả chung
Component B ───┘                 │
                               ▼
                          shareReplay(1)

Người dùng lưu thay đổi ──> HTTP PATCH
                               │
                    Server xác nhận thành công
                               │
                               ▼
                     invalidate(cache key)
                          │              │
                          ▼              ▼
                request về sau     watcher đang mở
                 không dùng cũ     refetch/revalidate
```

Mục tiêu là đọc dữ liệu **đúng scope, đúng phiên bản, đúng thời điểm**, đồng thời kiểm soát đăng ký/hủy request cũ, xử lý lỗi và kiểm thử chuyển đổi trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tại sao `HttpClient` Observable thường là **cold**, tại sao nhiều subscription gây nhiều request và `shareReplay` giải quyết được phần nào.
2. Thiết kế **cache key** gồm đủ thông tin làm thay đổi kết quả, đặc biệt là `tenantId`, danh tính người dùng, ID, bộ lọc, phân trang và ngôn ngữ khi cần.
3. Tạo cache dùng `Map<key, Observable<T>>` với `shareReplay({ bufferSize: 1, refCount: true })`, dọn entry lỗi và tránh lỗi xóa nhầm entry mới.
4. Tách `getProduct$` (đọc có cache), `watchProduct$` (tự cập nhật khi invalidation), `updateProduct$` (ghi server) và `invalidateProduct` (vô hiệu hóa kết quả cũ).
5. Giải thích tại sao **chỉ xóa Map** không làm consumer đang subscribe nhận dữ liệu mới, và tại sao invalidation trong `tap` của PATCH cần xảy ra **sau thành công**.
6. Nhận diện race giữa GET cũ, mutation và GET mới; chọn `switchMap` cho dữ liệu **latest-only**, nhưng không dùng nó để vô tình hủy mọi lệnh ghi.
7. Kiểm thử chia sẻ request, cache hit, phân tách scope, lỗi HTTP, invalidation/refetch và hủy request cũ bằng `HttpTestingController`.

## 2. Ba thao tác khác nhau: cache, invalidate, revalidate

**Cache** nghĩa là lưu một kết quả hoặc một stream có thể phát lại kết quả để tránh làm công việc giống nhau lần nữa.

**Invalidate** nghĩa là đánh dấu kết quả đã cache là **không nên dùng tiếp** khi có lý do nghi ngờ dữ liệu đã thay đổi.

**Revalidate/refetch** nghĩa là thực hiện việc **lấy lại dữ liệu đáng tin hơn**, thường là HTTP GET mới sau khi cache bị invalidated.

| Hành động | Điều thay đổi | Điều **không** tự xảy ra |
| --- | --- | --- |
| `cache.set(key, request$)` | Các consumer dùng cùng key có thể lấy cùng Observable. | Không tự giới hạn tuổi dữ liệu hoặc xác minh server. |
| `cache.delete(key)` | Lần tra cứu key tiếp theo không lấy entry cũ. | Subscriber của Observable cũ không tự chuyển sang Observable mới. |
| Phát `invalidated$.next(key)` | Các watcher chủ động lắng nghe key ấy có thể khởi động lại. | Không bắt buộc server đã hoàn thành mutation; không tự hủy mọi consumer ngoài watcher. |
| `switchMap(() => getFresh$())` | Hủy inner đang theo dõi và nhận dữ liệu mới nhất. | Không bảo đảm backend chưa xử lý request bị hủy. |
| Server trả PATCH 200/204 | Client có cơ sở xem mutation thành công theo hợp đồng API. | GET tiếp theo không chắc thấy thay đổi ngay nếu backend eventual-consistency. |

Hai tình huống cần phân biệt:

**Một lần GET hoàn thành rồi người dùng chỉnh dữ liệu:** cache đã có kết quả cũ. Xóa cache và phát invalidation giúp watcher có cơ hội refetch.

**GET cũ còn đang chạy khi người dùng chỉnh dữ liệu:** chỉ xóa cache không chấm dứt subscription GET cũ. Nếu watcher có `switchMap` theo thông báo invalidation, nó có thể hủy inner GET cũ và chuyển sang request mới; consumer chỉ gọi `getProduct$` một lần thì không có hành vi này.

## 3. Vì sao cache HTTP cần chú ý subscription?

`HttpClient.get<T>()` thường trả về **cold Observable**: mô tả một HTTP request; việc **subscribe** kích hoạt request. Tạo hai Observable hoặc subscribe hai lần vào một cold Observable chưa chia sẻ có thể làm hai HTTP request:

```ts
// Trong service có http: HttpClient được inject.
const product$ = http.get<ProductDto>('/api/products/7');

const first = product$.subscribe(product => console.log('A:', product));
const second = product$.subscribe(product => console.log('B:', product));

// Thông thường: hai subscription cold => hai GET độc lập.
```

Trong ví dụ này, `ProductDto` là kiểu DTO sản phẩm đã được khai báo ở phần triển khai tiếp theo. Các subscription phải được dọn theo scope phù hợp; đoạn trên chỉ dùng để minh họa tính cold.

### 3.1. `shareReplay` chia sẻ một Observable instance

```ts
import { shareReplay } from 'rxjs';

const sharedProduct$ = http.get<ProductDto>('/api/products/7').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

sharedProduct$.subscribe(product => console.log('A:', product));
sharedProduct$.subscribe(product => console.log('B:', product));
// Hai subscriber cùng lúc có thể dùng chung một HTTP GET.
```

`bufferSize: 1` giữ lại một kết quả gần nhất để phát cho subscriber đến sau. `refCount: true` cho phép ngắt subscription đến upstream khi số consumer về 0 **trước lúc nguồn hoàn thành**. Nhưng với HTTP GET **đã hoàn thành**, kết quả được cache trong cùng shared Observable thường vẫn được replay cho consumer đến sau. Vì vậy:

- `refCount: true` **không phải TTL** và **không có nghĩa cache tự được xóa sau khi HTTP hoàn thành**.
- `shareReplay` **không chia sẻ hai lần gọi factory khác nhau** nếu mỗi lần factory tạo một Observable mới.
- Nếu caller không giữ lại cùng `sharedProduct$`, việc thêm `shareReplay` trong method vẫn có thể tạo nhiều request cho cùng một ID.

### 3.2. Anti-pattern: cache “nằm trong” method nhưng mất identity

```ts
// KHÔNG ĐẠT mục tiêu cache theo ID:
getProduct(id: number) {
  return this.http.get<ProductDto>('/api/products/' + id).pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}

// getProduct(7) gọi hai lần => hai Observable instance khác nhau.
```

Code trên không sai nếu **mỗi lần gọi phải là một request mới**. Nhưng nếu mục tiêu là các consumer cùng ID dùng **một cache entry**, phải giữ được định danh Observable qua một khóa, ví dụ bằng `Map`.

## 4. Thiết kế khóa cache từ danh tính thực của dữ liệu

Một cache key chỉ chứa `productId` có thể sai khi ứng dụng đa tenant hoặc user khác nhau được phép xem nội dung khác nhau.

Giả sử cả hai người dùng cùng yêu cầu `productId=7`:

```text
User A / Tenant X / product 7 ──> Tên, giá hoặc quyền xem theo A/X
User B / Tenant X / product 7 ──> Kết quả có thể khác theo B
User A / Tenant Y / product 7 ──> Đây có thể là sản phẩm khác

key = "7"                         SAI: dễ dùng nhầm dữ liệu
key = [user, tenant, productId]    RÕ ranh giới trong ví dụ
```

Khóa phải chứa **mọi chiều dữ liệu ảnh hưởng kết quả**. Những chiều thường gặp:

| Dữ liệu GET | Thông tin nên nằm trong key |
| --- | --- |
| Chi tiết sản phẩm đa tenant | Principal/session scope, tenant và product ID. |
| Danh sách sản phẩm | Scope, filter đã chuẩn hóa, sort, page, pageSize. |
| Thông tin bản địa hóa | Locale/ngôn ngữ hoặc đơn vị tiền tệ nếu response khác. |
| Các phiên bản API | API version hoặc shape/read model tương ứng. |
| Dữ liệu theo quyền | Scope phân quyền và policy cache; clear khi quyền/phiên đổi. |

Trong một service chỉ sống **bên trong một phiên đăng nhập đã xác định** và bị hủy sạch khi đổi phiên, đôi khi không cần lặp principal ID trong mọi key. Tuy nhiên với **root service có thể tồn tại qua logout/login**, cần phân vùng cache theo danh tính hoặc reset/cắt subscription khi chuyển phiên. **Backend vẫn phải xác thực và phân quyền từng HTTP request**; key của client không phải biện pháp bảo mật.

### 4.1. Tránh nối chuỗi thiếu delimiter

```ts
// Hai tổ hợp (ab, c) và (a, bc) có thể tạo cùng chuỗi.
const badKey = tenantId + userId + String(productId);

// Mã hóa tuple có loại key, giữ rõ thứ tự và các thành phần.
const goodKey = JSON.stringify([
  'detail', userId, tenantId, productId
]);
```

Với list key, chuẩn hóa input hợp lý: phân biệt giá trị filter rỗng, normalize khoảng trắng hoặc case *chỉ khi server cũng xem chúng tương đương*, sắp xếp object query trước khi serialize nếu thứ tự thuộc tính không mang ý nghĩa. Không gộp hai tham số có ý nghĩa khác nhau chỉ để tăng cache hit.

### 4.2. Khóa cần gắn với *hợp đồng response*

Một GET `/products/7?locale=vi` có thể khác `locale=en`. Nếu key thiếu locale, cả hai consumer có thể nhận response sai ngôn ngữ. Nếu key chứa ngôn ngữ nhưng một mutation chỉ invalidates bản `vi`, bản `en` có thể vẫn cũ. Thiết kế key và **phạm vi invalidation** luôn phải đi cùng nhau.

## 5. Mô hình dữ liệu và trách nhiệm của repository

Ví dụ tiếp theo giả định backend có các API:

```text
GET   /api/tenants/:tenantId/products/:productId
PATCH /api/tenants/:tenantId/products/:productId

GET  => ProductDto { id, name, priceVnd, revision }
PATCH body => ProductPatch { name?, priceVnd? }
PATCH response => ProductDto đã được server xác nhận
```

Ví dụ dùng `principalId` trong **key cache client**, nhưng không coi `principalId` do client truyền là cơ sở phân quyền. Server phải lấy danh tính thực từ cơ chế xác thực (cookie/token) và kiểm tra quyền trên `tenantId` và `productId`.

```ts
// models.ts
export interface ReadScope {
  readonly principalId: string;
  readonly tenantId: string;
}

export interface ProductDto {
  readonly id: number;
  readonly name: string;
  readonly priceVnd: number;
  readonly revision: string;
}

export interface ProductPatch {
  readonly name?: string;
  readonly priceVnd?: number;
}

export type ProductLoadState =
  | { readonly status: 'loading' }
  | { readonly status: 'success'; readonly data: ProductDto }
  | { readonly status: 'error'; readonly message: string };
```

`revision` là phiên bản do backend cung cấp trong ví dụ; nó có thể được dùng cho kiểm soát optimistic concurrency nếu hợp đồng API hỗ trợ. Nó **khác** version cục bộ của một Signal hoặc timestamp dùng để đo TTL.

Repository sẽ có bốn thao tác rõ:

- `getProduct$(scope, id)`: trả **Observable dùng chung theo key**; có thể là cache hit, không bắt buộc tạo GET mới.
- `watchProduct$(scope, id)`: trả stream **loading/success/error** và refetch mỗi khi đúng key bị invalidated.
- `updateProduct$(scope, id, patch)`: mô tả một **PATCH cold Observable**; chỉ invalidates khi HTTP phát response thành công.
- `invalidateProduct(scope, id)`: xóa entry và thông báo watcher đang mở.

## 6. Triển khai cache theo khóa và invalidation

### 6.1. Service đầy đủ

```ts
// products-cache.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Observable, Subject, catchError, filter, map, of,
  shareReplay, startWith, switchMap, tap, throwError
} from 'rxjs';

export interface ReadScope {
  readonly principalId: string;
  readonly tenantId: string;
}

export interface ProductDto {
  readonly id: number;
  readonly name: string;
  readonly priceVnd: number;
  readonly revision: string;
}

export interface ProductPatch {
  readonly name?: string;
  readonly priceVnd?: number;
}

export type ProductLoadState =
  | { readonly status: 'loading' }
  | { readonly status: 'success'; readonly data: ProductDto }
  | { readonly status: 'error'; readonly message: string };

@Injectable({ providedIn: 'root' })
export class ProductsCache {
  private readonly http = inject(HttpClient);

  // Mỗi key giữ một Observable dùng chung, KHÔNG chỉ giữ ProductDto.
  private readonly entries = new Map<string, Observable<ProductDto>>();
  private readonly invalidations = new Subject<string>();
  private readonly invalidated$ = this.invalidations.asObservable();

  private cacheKey(scope: ReadScope, productId: number): string {
    const principalId = scope.principalId.trim();
    const tenantId = scope.tenantId.trim();

    if (
      !principalId || !tenantId ||
      !Number.isInteger(productId) || productId <= 0
    ) {
      throw new Error('Scope hoặc product ID không hợp lệ');
    }
    return JSON.stringify(['detail', principalId, tenantId, productId]);
  }

  private productUrl(scope: ReadScope, productId: number): string {
    const tenant = encodeURIComponent(scope.tenantId.trim());
    return '/api/tenants/' + tenant + '/products/' + productId;
  }

  // QUERY: cache hit trả cùng Observable, không tạo request mới.
  getProduct$(scope: ReadScope, productId: number): Observable<ProductDto> {
    const key = this.cacheKey(scope, productId);
    const existing = this.entries.get(key);
    if (existing) return existing;

    let shared$!: Observable<ProductDto>;
    shared$ = this.http.get<ProductDto>(
      this.productUrl(scope, productId)
    ).pipe(
      catchError(error => {
        // Không giữ lỗi như một kết quả cache vĩnh viễn.
        // Nếu entry đã bị thay bằng stream mới, không xóa nhầm.
        if (this.entries.get(key) === shared$) {
          this.entries.delete(key);
        }
        return throwError(() => error);
      }),
      shareReplay({ bufferSize: 1, refCount: true })
    );

    this.entries.set(key, shared$);
    return shared$;
  }

  // QUERY REACTIVE: đang xem key nào thì nhận invalidation của key đó.
  watchProduct$(
    scope: ReadScope,
    productId: number
  ): Observable<ProductLoadState> {
    const key = this.cacheKey(scope, productId);

    return this.invalidated$.pipe(
      filter(changedKey => changedKey === key),
      startWith(key), // Lấy lần đầu, kể cả chưa có invalidation.
      switchMap(() =>
        this.getProduct$(scope, productId).pipe(
          map((data): ProductLoadState => ({
            status: 'success',
            data
          })),
          catchError(() => of<ProductLoadState>({
            status: 'error',
            message: 'Không thể tải chi tiết sản phẩm'
          })),
          startWith({ status: 'loading' } as ProductLoadState)
        )
      )
    );
  }

  // COMMAND: PATCH chỉ chạy khi có subscribe; invalidate sau success.
  updateProduct$(
    scope: ReadScope,
    productId: number,
    patch: ProductPatch
  ): Observable<ProductDto> {
    this.cacheKey(scope, productId); // Kiểm tra tham số.

    return this.http.patch<ProductDto>(
      this.productUrl(scope, productId),
      patch
    ).pipe(
      tap(() => this.invalidateProduct(scope, productId))
    );
  }

  invalidateProduct(scope: ReadScope, productId: number): void {
    const key = this.cacheKey(scope, productId);
    this.entries.delete(key);
    this.invalidations.next(key);
  }

  // Chỉ xóa Map; owner phiên phải NGẮT watcher cũ khi logout.
  clearEntries(): void {
    this.entries.clear();
  }
}
```

**Hợp đồng chú ý khi dùng:**

1. `getProduct$` chưa gửi GET nếu chưa có subscriber. Nó giữ cùng **Observable instance** theo key, nên hai component subscribe đồng thời thường chia sẻ một HTTP GET.
2. `shareReplay({ bufferSize: 1, refCount: true })` làm consumer đến sau nhận lại kết quả GET đã hoàn thành; nếu mọi consumer hủy **trước khi GET hoàn tất**, upstream có thể bị hủy và lần subscribe sau khởi tạo lại GET.
3. Nếu HTTP GET lỗi, `catchError` xóa entry lỗi trước khi phát error ra ngoài. Kiểm tra `this.entries.get(key) === shared$` ngăn GET cũ đã bị invalidated xóa nhầm cache của request mới.
4. `watchProduct$` lắng nghe đúng key. Khi invalidation đến, `switchMap` hủy inner GET cũ của **watcher đó** và subscribe lại `getProduct$`, giúp active view tải dữ liệu mới.
5. `updateProduct$` **không tự subscribe**. Component hoặc một command owner phải subscribe **một lần có chủ đích**. Gọi method hoặc subscribe nhiều lần vào cold PATCH có thể gửi nhiều mutation.
6. `invalidateProduct` xóa entry **và** phát event cho watcher. Nếu chỉ `delete`, các watcher đang giữ kết quả đã cache có thể tiếp tục hiển thị dữ liệu cũ mãi.
7. `clearEntries` chỉ xóa nơi tra cứu cache, **không tự hủy các subscription đang hoạt động và không tự xóa state đã lấy trước đó trong component**. Khi logout/đổi tài khoản, owner phiên phải chặn subscriber cũ, hủy các view phù hợp và dọn dữ liệu nhạy cảm.

### 6.2. Vì sao bắt lỗi ở vị trí này?

Ví dụ đặt `catchError` **trước** `shareReplay` để xóa entry nếu GET thất bại, đồng thời giữ lỗi truyền tới subscriber. Các subscriber của `watchProduct$` chuyển lỗi thành một `ProductLoadState` có thể hiển thị.

Đây là hai trách nhiệm khác nhau:

- **Repository:** không cache một Observable lỗi như kết quả hợp lệ, cho phép lần đọc tiếp theo retry.
- **View:** lỗi tải là một trạng thái UI, không làm chết luồng invalidation để sau đó vẫn refetch được.

Nếu đặt một `catchError(() => of(emptyProduct))` trước cache rồi coi response rỗng như thành công, bạn có thể **cache một kết quả giả** không phân biệt được lỗi mạng với dữ liệu có thật.

### 6.3. Vì sao dùng `refCount: true` dù cache cần replay?

Với HTTP GET hữu hạn, `refCount: true` giúp dừng upstream khi không còn consumer **trước khi response tới**. Khi nguồn đã complete, bản ghi replay vẫn có thể tồn tại trong cùng Observable instance và được giữ bởi `Map`. Đây là chính sách phù hợp với nhiều cache GET, nhưng nó không giải quyết:

- **Tuổi dữ liệu:** cache vẫn cũ sau vài phút nếu không invalidated/evicted.
- **Kích thước bộ nhớ:** `Map` có thể giữ nhiều key, mỗi key giữ một replay buffer.
- **Tính đúng sau mutation:** phải xóa key và thông báo watcher.
- **Cache phân quyền:** phải dọn đúng scope khi phiên hoặc quyền thay đổi.

Không áp dụng vô điều kiện cùng cấu hình cho **polling vô hạn/WebSocket**. Một nguồn không bao giờ complete với `refCount: false` có thể tiếp tục chạy dù không còn consumer.

## 7. Mutation thành công mới nên invalidates dữ liệu đã xác nhận

Theo ví dụ, một component sửa tên sản phẩm bằng PATCH:

```text
Cache lúc đầu: product 7 → { name: "Bàn A", revision: "r1" }

Người dùng yêu cầu: đổi tên thành "Bàn B"
  │
  ├─ PATCH đang chạy ──> cache cũ vẫn là dữ liệu đã xác nhận gần nhất.
  │
  ├─ PATCH thất bại ────> KHÔNG tự xóa cache chỉ vì command lỗi.
  │
  └─ PATCH thành công ──> invalidate key product 7
                              └─> watchProduct$ GET lại → r2
```

`tap(() => invalidateProduct(...))` được đặt trên **success path** của Observable PATCH. Khi HTTP trả error, callback `tap` dạng `next` không chạy, cache không bị invalidated chỉ vì một lần gửi thất bại.

Tuy nhiên, nếu request timeout hoặc client unsubscribe sau khi server **đã commit** nhưng trước khi client nhận ACK, client **không thể biết chắc** mutation có thành công hay chưa. Khi đó cần chính sách **revalidate** lại hoặc đối chiếu trạng thái server; không được suy luận “error phía client” chắc chắn đồng nghĩa “server không đổi”.

### 7.1. Đừng invalidate *trước* ACK một cách vô tình

```ts
// KHÔNG NÊN nếu đang muốn cache phản ánh trạng thái server xác nhận:
invalidateProduct(scope, id);
return http.patch('/api/products/' + id, patch);
```

Nếu PATCH thất bại, bạn vừa xóa một cache còn hợp lệ; một GET chạy cùng lúc có thể tải dữ liệu cũ, tạo UI loading/flicker và tốn băng thông. **Optimistic update** là kỹ thuật khác: cập nhật UI trước, theo dõi phiên bản và rollback/đối chiếu khi thất bại; không được nhầm nó với invalidation sau success.

### 7.2. Cập nhật từ response hay invalidate để refetch?

| Chính sách | Lợi ích | Điểm phải giải quyết |
| --- | --- | --- |
| **Invalidate rồi refetch** | Dễ hiểu, backend là nguồn sự thật cuối; lấy được field server tính. | Tốn một GET thêm; có độ trễ và có thể thấy stale nếu backend eventual-consistency. |
| **Patch cache bằng response server** | UI cập nhật nhanh, tránh GET khi response đủ dữ liệu. | Phải cập nhật đúng mọi read model liên quan và kiểm soát revision. |
| **Optimistic update trước ACK** | UI phản hồi ngay. | Cần rollback/reconcile, chống race với response khác và xử lý trùng. |
| **Stale-while-revalidate** | Giữ giá trị cũ khi đang tải bản mới. | Phải hiển thị nhãn stale/refreshing, tránh coi dữ liệu cũ là mới. |

Ví dụ đầy đủ chọn **invalidate rồi refetch** để tập trung vào việc cache key và vòng đời. Nếu PATCH trả đủ `ProductDto` đã xác nhận, một hệ thống khác có thể cập nhật cache bằng dữ liệu response và vẫn invalidate các danh sách liên quan.

## 8. Chỉ xóa Map không làm view đang mở tự cập nhật

Xét component đã subscribe:

```ts
// Ví dụ trong một consumer có scope và id.
const subscription = cache.getProduct$(scope, id).subscribe(product => {
  console.log('GET hoàn tất:', product.name);
});

cache.invalidateProduct(scope, id);
// subscription vẫn thuộc Observable cũ; nó không tự subscribe lại.
```

Một shared Observable HTTP đã complete thường **không phát thêm lần nữa**. Xóa entry khỏi `Map` chỉ thay đổi **lookup dành cho caller tương lai**.

Trong `watchProduct$`, **invalidation event** chính là “hãy lấy lại key này”. Khi hai watcher cùng xem product 7:

```text
watcher A ──┐
            ├── GET product 7 ──> cached response r1
watcher B ──┘

PATCH product 7 thành công
  └─ delete cache[7], invalidated$.next(key7)
          │
          ├─ watcher A switchMap → getProduct$(7)
          └─ watcher B switchMap → getProduct$(7)
                    │
                    ▼
           Cùng shared Observable mới → thường 1 HTTP GET r2
```

Trong code ví dụ, `watchProduct$` phát `loading` ngay khi được subscribe hoặc invalidated, **kể cả khi `getProduct$` trả một cache hit đã complete**. UI có thể thấy một chuyển trạng thái `loading → success` rất nhanh. Đây là lựa chọn đơn giản để dễ hiểu; nếu yêu cầu UX không flicker, hãy thiết kế state riêng như `refreshing` giữ `lastGoodData`, thay vì tuyên bố dữ liệu cũ là dữ liệu mới nhất.

### 8.1. Điều kiện quan trọng của watcher

Watcher phải subscribe **trước hoặc trong thời điểm cần theo dõi invalidation**. `Subject` invalidation không replay sự kiện đã xảy ra trước khi watch bắt đầu; điều đó không sao trong ví dụ, vì `startWith(key)` của watcher **luôn đọc cache hiện tại khi subscribe**, và cache đã bị xóa khi invalidation cũ xảy ra.

Nếu invalidation xảy ra ngay giữa lúc một watcher đang đổi key, trách nhiệm của `switchMap` bên ngoài là ngắt watcher cũ và tạo watcher mới cho key đang được chọn.

## 9. Tích hợp với Angular Signals: thay sản phẩm đang xem và hủy yêu cầu cũ

Ở component, mã sản phẩm đang chọn có thể thay đổi do người dùng chọn trong danh sách hoặc điều hướng. Đây là **state đồng bộ** phù hợp với Signal. Việc tải chi tiết là **tác vụ bất đồng bộ** phù hợp với RxJS.

Kiến trúc:

```text
select(scope, productId)  ──> selected Signal
                                    │
                                toObservable
                                    │
                                switchMap
                                    │
                         cache.watchProduct$(key)
                                    │
                          HTTP / invalidation
                                    │
                                 toSignal
                                    │
                         view() / Angular template
```

`switchMap` ngoài cùng đảm bảo khi người dùng chọn sản phẩm B, subscription xem A bị hủy. `switchMap` bên trong `watchProduct$` đảm bảo khi **cùng sản phẩm** A bị invalidated, một lượt GET mới được dùng thay lượt cũ. Cả hai cấp phục vụ **đọc dữ liệu latest-only**; không nên suy ra rằng chúng cũng là chính sách đúng cho **lệnh ghi**.

### 9.1. State service của một màn hình chi tiết

```ts
// product-panel.state.ts
import {
  DestroyRef, Injectable, computed, inject, signal
} from '@angular/core';
import {
  takeUntilDestroyed, toObservable, toSignal
} from '@angular/core/rxjs-interop';
import { finalize, of, switchMap } from 'rxjs';
import {
  ProductsCache, ProductDto, ProductLoadState,
  ProductPatch, ReadScope
} from './products-cache.service';

interface Selection {
  readonly scope: ReadScope;
  readonly productId: number;
}

type ProductPanelViewState =
  | { readonly status: 'idle' }
  | ProductLoadState;

type SavePhase =
  | { readonly status: 'idle' }
  | { readonly status: 'saving' }
  | { readonly status: 'saved'; readonly revision: string }
  | { readonly status: 'error'; readonly message: string };

@Injectable()
export class ProductPanelState {
  private readonly products = inject(ProductsCache);
  private readonly destroyRef = inject(DestroyRef);

  private readonly _selection = signal<Selection | null>(null);
  private readonly _inFlight = signal(false);
  private readonly _savePhase = signal<SavePhase>({ status: 'idle' });

  readonly selection = this._selection.asReadonly();
  readonly saving = this._inFlight.asReadonly();
  readonly savePhase = this._savePhase.asReadonly();

  readonly view = toSignal(
    toObservable(this._selection).pipe(
      switchMap(selection =>
        selection
          ? this.products.watchProduct$(
              selection.scope, selection.productId
            )
          : of<ProductPanelViewState>({ status: 'idle' })
      )
    ),
    { initialValue: { status: 'idle' } as ProductPanelViewState }
  );

  readonly visibleName = computed(() => {
    const current = this.view();
    return current.status === 'success'
      ? current.data.name
      : '';
  });

  open(scope: ReadScope, productId: number): void {
    this._selection.set({ scope, productId });
    this._savePhase.set({ status: 'idle' });
  }

  // COMMAND: một PATCH tại một thời điểm cho panel này.
  savePatch(patch: ProductPatch): boolean {
    const selection = this._selection();
    if (!selection || this._inFlight()) return false;

    this._inFlight.set(true);
    this._savePhase.set({ status: 'saving' });

    this.products.updateProduct$(
      selection.scope, selection.productId, patch
    ).pipe(
      finalize(() => this._inFlight.set(false)),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: updated => {
        // Người dùng có thể đã chuyển sang product khác.
        if (this._selection() === selection) {
          this._savePhase.set({
            status: 'saved',
            revision: updated.revision
          });
        }
      },
      error: () => {
        if (this._selection() === selection) {
          this._savePhase.set({
            status: 'error',
            message: 'Không lưu được sản phẩm'
          });
        }
      }
    });
    return true; // Đã NHẬN lệnh, không phải server đã lưu.
  }
}
```

Các quyết định chính:

- `ProductPanelState` nên được provide **theo component/route**, còn `ProductsCache` trong ví dụ là root service để các màn hình cùng dùng một kho đọc. Khi đổi phiên đăng nhập phải cắt watcher và reset cache theo scope.
- `toObservable(this._selection)` giữ **selection hiện hành**; nếu chọn nhiều sản phẩm rất nhanh trong cùng đợt đồng bộ, các selection trung gian có thể không khởi tạo GET. Đây là hành vi hợp lý của giao diện latest-only.
- `watchProduct$` báo `loading/success/error`, có thể refetch đúng key khi bị invalidated. `toSignal` giữ trạng thái mới nhất để template đọc bằng `view()`; subscription do nó tạo được dọn theo injection context.
- `savePatch()` nhận command, không dùng `switchMap` để bỏ PATCH cũ. Nó có guard `_inFlight`, chủ động subscribe **một lần** và dùng `takeUntilDestroyed` để dừng khi owner bị hủy.
- Khi PATCH trả về, repository invalidates key trước khi observer nhận `next`. `view()` có thể đang `loading` cho GET mới trong khi `savePhase` đã báo PATCH thành công; **hai trạng thái mô tả hai công việc khác nhau**.
- Việc so sánh object `this._selection() === selection` tránh ghi thông báo của thao tác cũ vào panel đã chọn sản phẩm khác. Nó không xử lý đồng thời giữa **hai tab** hoặc nhiều người dùng: cần revision/ETag phía server khi có rủi ro ghi đè.

Mẫu này cố ý hủy subscription PATCH khi component bị hủy. Nó phù hợp với một thao tác chỉnh sửa mà chính sách chấp nhận **ngừng theo dõi khi rời màn hình**; hủy ở client không chắc server rollback. Với command **bắt buộc hoàn tất** như đặt hàng/thanh toán, cần owner dài hơn, ACK, retry/idempotency hoặc một hàng đợi bền vững.

### 9.2. Component đọc state, không tự quản lý cache Map

```ts
// product-panel.component.ts
import { Component, inject } from '@angular/core';
import { ProductPanelState } from './product-panel.state';

@Component({
  selector: 'app-product-panel',
  standalone: true,
  providers: [ProductPanelState],
  template: `
    <button type="button" (click)="openDemoProduct()">
      Xem sản phẩm mẫu
    </button>

    @if (panel.view(); as view) {
      @switch (view.status) {
        @case ('idle') {
          <p>Chưa chọn sản phẩm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải sản phẩm...</p>
        }
        @case ('error') {
          <p role="alert">{{ view.message }}</p>
        }
        @case ('success') {
          <h2>{{ view.data.name }}</h2>
          <p>Giá (VND): {{ view.data.priceVnd }}</p>
          <p>Revision: {{ view.data.revision }}</p>
        }
      }
    }

    <input #newName type="text" placeholder="Tên mới" />
    <button
      type="button"
      [disabled]="panel.saving()"
      (click)="saveName(newName.value)"
    >
      Lưu tên
    </button>
    <p>Trạng thái ghi: {{ panel.savePhase().status }}</p>
  `
})
export class ProductPanelComponent {
  readonly panel = inject(ProductPanelState);

  openDemoProduct(): void {
    // Scope sau đây chỉ là dữ liệu DEMO, không dùng để phân quyền.
    this.panel.open({
      principalId: 'demo-user',
      tenantId: 'demo-tenant'
    }, 7);
  }

  saveName(name: string): void {
    if (name.trim()) this.panel.savePatch({ name: name.trim() });
  }
}
```

Trong ứng dụng thật, `principalId`/`tenantId` phải xuất phát từ **ngữ cảnh đăng nhập và tenant đã được kiểm tra**, không lấy tùy ý từ input rồi dùng như bằng chứng phân quyền. Ví dụ giao diện có nút mở một sản phẩm mẫu để bài tự chạy theo thao tác, thay vì giả định một dependency auth chưa được khai báo.

## 10. Invalidation không chỉ áp dụng cho trang chi tiết

Cập nhật một sản phẩm có thể ảnh hưởng **nhiều read model**:

- Chi tiết sản phẩm `detail(productId=7)`.
- Danh sách sản phẩm phân trang có chứa sản phẩm 7.
- Danh sách đã lọc theo giá hoặc tên: sản phẩm có thể *vào* hoặc *ra khỏi* kết quả.
- Bộ đếm/tổng tiền/tổng số mặt hàng hiển thị ở dashboard.
- Các widget khác đã lấy một phiên bản sản phẩm cũ.

Nếu PATCH đổi `name` từ “Bàn” sang “Ghế”, một trang danh sách lọc theo từ khóa “Ghế” **có thể chưa chứa sản phẩm này trước mutation**. Vì vậy chỉ invalidates danh sách “đang có chứa ID 7” sẽ bỏ sót các list mà sản phẩm **mới đủ điều kiện xuất hiện**.

### 10.1. Mô hình khóa theo loại dữ liệu

```ts
type ReadScope = {
  readonly principalId: string;
  readonly tenantId: string;
};

function detailKey(scope: ReadScope, productId: number): string {
  return JSON.stringify([
    'detail', scope.principalId, scope.tenantId, productId
  ]);
}

function listKey(
  scope: ReadScope,
  query: string,
  sort: 'name' | 'price',
  page: number
): string {
  return JSON.stringify([
    'list',
    scope.principalId,
    scope.tenantId,
    query.trim().toLocaleLowerCase('vi-VN'),
    sort,
    page
  ]);
}
```

Ví dụ dùng `toLocaleLowerCase('vi-VN')` chỉ phù hợp **nếu API cũng xem cách viết hoa/thường tương đương như vậy**. Nếu backend có search case-sensitive, diacritics-sensitive hoặc collation khác, không được normalize key theo một quy tắc khiến hai request khác nhau bị gộp.

### 10.2. Invalidate các danh sách có thể bị ảnh hưởng

Một cấu trúc lưu metadata scope có thể đơn giản hơn dò prefix chuỗi đã serialize:

```ts
interface ListEntry {
  readonly principalId: string;
  readonly tenantId: string;
  readonly stream$: Observable<readonly ProductDto[]>;
}

// Trong một repository quản lý list cache:
private readonly lists = new Map<string, ListEntry>();

invalidateListsForScope(scope: ReadScope): void {
  for (const [key, entry] of this.lists) {
    if (
      entry.principalId === scope.principalId &&
      entry.tenantId === scope.tenantId
    ) {
      this.lists.delete(key);
      this.listInvalidations.next(key);
    }
  }
}
```

Khối này là **trích đoạn thiết kế**: `Observable`, `ProductDto`, `ReadScope` và `listInvalidations: Subject<string>` phải là thành phần đã định nghĩa trong repository danh sách; không dán các field `private` ở top-level. Điểm chính là **lưu metadata rõ ràng** để invalidates mọi danh sách trong cùng scope, thay vì chỉ xóa cache chi tiết của ID vừa sửa.

Với list watcher, áp dụng ý tưởng tương tự `watchProduct$`: nghe event invalidation đúng `listKey`, `switchMap` sang một stream GET mới. Nếu có hàng nghìn list keys, invalidates tất cả có thể tốn tài nguyên; cân nhắc **tag-based invalidation**, generation version theo scope, hoặc chủ động chỉ refetch những watcher đang mở. Đừng tối ưu quá sớm khi chưa xác định read model nào thực sự bị ảnh hưởng.

### 10.3. Khi nào cần invalidate rộng?

| Mutation | Cache có thể bị ảnh hưởng |
| --- | --- |
| Sửa mô tả một sản phẩm | Chi tiết ID, các list có trường mô tả/tìm kiếm. |
| Sửa giá sản phẩm | Chi tiết ID, list sort theo giá, filter theo giá, tổng giá. |
| Thêm sản phẩm mới | Các list phù hợp filter, trang cuối/trang đầu, bộ đếm. |
| Xóa sản phẩm | Chi tiết ID, list chứa/không còn chứa sản phẩm, tổng số lượng. |
| Đổi tenant/quyền | **Tất cả dữ liệu thuộc phiên/quyền cũ** không còn được sử dụng; dừng consumer cũ. |

Một mutation trả response mới chỉ đủ để **patch một số read model**; nó thường **không đủ** để biết mọi kết quả phân trang sau khi có thêm/xóa phần tử. Khi không thể xác định chính xác, invalidation rộng nhưng đúng scope là chính sách an toàn hơn stale data âm thầm.

## 11. TTL, giới hạn bộ nhớ và eviction

Ví dụ `ProductsCache` giữ `Map` cho đến khi chủ động invalidates hoặc gọi `clearEntries()`. Trong ứng dụng thực tế, một root cache có thể tồn tại lâu và giữ hàng nghìn entry. Cần thêm **chính sách tuổi dữ liệu và dung lượng**, tùy mục đích.

| Chính sách | Cơ chế | Không giải quyết |
| --- | --- | --- |
| Invalidate theo mutation | Xóa những key liên quan sau server ACK. | Thay đổi từ client khác/ngoài ứng dụng nếu không có thông báo. |
| TTL (time-to-live) | Sau khoảng thời gian, lần đọc mới không dùng entry cũ. | Mutation xảy ra **trước** TTL vẫn có thể làm UI stale. |
| LRU / giới hạn số key | Evict entry ít dùng gần đây để giới hạn RAM. | Không biết giá trị nào đã thay đổi ở backend. |
| Revalidate khi focus/online | Tải lại khi người dùng quay về tab/kết nối trở lại. | Không thay thế kiểm tra quyền truy cập. |
| ETag / conditional GET | Nhờ server xác nhận bản đã có còn hợp lệ hay trả phiên bản mới. | Vẫn cần quyết định khi nào gửi revalidation request. |
| Push invalidation | WebSocket/SSE/push event báo dữ liệu đổi. | Không bảo đảm mọi client luôn kết nối; cần phục hồi khi reconnect. |

### 11.1. TTL cho cache entry, không cho sự kiện mutation

Ví dụ mô hình một entry có thời hạn:

```ts
interface TimedEntry<T> {
  readonly stream$: Observable<T>;
  readonly createdAt: number;
}

function isExpired<T>(
  entry: TimedEntry<T>,
  nowMs: number,
  ttlMs: number
): boolean {
  return nowMs - entry.createdAt >= ttlMs;
}
```

Đây chỉ là **hàm kiểm tra TTL**, chưa phải cache hoàn chỉnh. Nếu tính `createdAt` lúc bắt đầu HTTP, một request rất chậm có thể hết hạn trước khi nó trả response; nếu TTL tính từ response, phải cập nhật metadata ở thời điểm nhận kết quả. Cần quyết định rõ chính sách cho request **đang in-flight**, cho lỗi và cho subscriber dùng Observable cũ sau eviction.

**Eviction không phải cancellation.** Nếu `Map.delete(key)` khi TTL hết hạn, subscriber đang giữ Observable cũ vẫn có thể tiếp tục nhận response của nó. Muốn một view luôn lấy bản mới khi TTL đến hạn, phải kích hoạt revalidation trong watcher (timer/focus/event) và dùng `switchMap` để chuyển nguồn. Nhưng **không** tạo timer cho từng key vô điều kiện, vì cache root có thể sinh ra lượng timer lớn không cần thiết.

### 11.2. Cache RAM, browser HTTP cache và CDN khác nhau

`Map<string, Observable<T>>` của ví dụ là **cache trong bộ nhớ Angular app**. Trình duyệt và CDN có thể có cache HTTP riêng theo `Cache-Control`, `ETag`, `Vary` và các header khác. Việc xóa `Map` **không đảm bảo** request mạng sẽ đi tới origin nếu tầng HTTP bên dưới còn phục vụ bản cache hợp lệ.

Với dữ liệu cá nhân/nhạy cảm, cấu hình HTTP cache phải tuân theo backend policy, header và phân quyền; không tùy tiện dùng public cache hoặc cache một response riêng tư chỉ theo ID.

## 12. Race condition: invalidation phải đi cùng cách quản lý request cũ

Có nhiều thứ tự sự kiện mà mã đơn giản dễ bỏ sót.

### 12.1. GET A đang chờ, PATCH thành công, GET B bắt đầu

```text
t0: watcher đang xem product 7, GET A được gửi
t1: người dùng PATCH product 7
t2: PATCH thành công => xóa cache[7], phát invalidation
t3: watcher switchMap hủy GET A, bắt đầu GET B
t4: GET B trả revision r2 => UI hiển thị r2

Nếu GET A trả về ở t4/t5, subscriber của watcher đã bị hủy
và không được ghi đè r2 trong pipeline latest-only.
```

`switchMap` **trong watcher** quyết định response nào còn hợp lệ đối với view đó. Một subscriber khác đang giữ `getProduct$(scope,7)` trực tiếp **không tự được bảo vệ** khỏi response cũ khi invalidation phát ra; nếu cần dữ liệu luôn theo key hiện hành, nó phải dùng watcher hoặc cơ chế version guard tương đương.

### 12.2. GET A lỗi sau khi cache đã thay bằng GET B

Repository có điều kiện:

```ts
if (this.entries.get(key) === shared$) {
  this.entries.delete(key);
}
```

Khi GET A đã bị invalidated và GET B được đưa vào Map, một error đến muộn từ A không được phép xóa entry B. **So sánh identity** trước khi xóa là một kỹ thuật đơn giản chống race giữa request cũ và cache entry mới.

### 12.3. Hai PATCH cùng một sản phẩm

Nếu cho phép hai command PATCH cùng chạy, các response có thể đến **khác thứ tự gửi**. Invalidation sau mỗi success có thể gây nhiều lần GET; backend có thể có thứ tự commit khác với ý định người dùng.

Với một form chỉnh sửa, có thể chọn chính sách **chỉ một PATCH tại một thời điểm**, disable nút khi saving (như `ProductPanelState`). Với hàng loạt command phải thực hiện đủ, `concatMap` giúp tuần tự hóa trong **một pipeline**, nhưng không bảo đảm nhiều tab/client cũng tuần tự. Khi có nhiều editor đồng thời, cần **revision/ETag/If-Match** hoặc một cơ chế optimistic concurrency phía server.

### 12.4. Event invalidation bắn trong khi UI chưa subscribe

Với `Subject`, consumer đến muộn không nhận event đã qua. Trong ví dụ `watchProduct$`, điều đó **không làm consumer mới dùng cache cũ**, vì invalidation đã xóa cache entry và watcher dùng `startWith(key)` để đọc ngay khi subscribe.

Ngược lại, nếu một hệ thống chỉ phát `Subject.next(key)` mà **không xóa Map**, consumer mới không nghe được event trước đó và có thể dùng lại cache stale. Hai bước **xóa entry + phát invalidation** phục vụ hai lớp consumer khác nhau.

## 13. Điều phối ghi và hủy tác vụ với RxJS

| Tác vụ | Chính sách hợp lý | Vì sao |
| --- | --- | --- |
| Người dùng đổi product đang xem | `switchMap` | Chỉ cần chi tiết của lựa chọn hiện tại. |
| Cùng product bị invalidated nhiều lần | `switchMap` trong watcher | Hủy GET cũ chưa xong, chỉ theo dõi revalidation mới. |
| Người dùng bấm Lưu lần hai khi PATCH đang chạy | Guard/`exhaustMap` theo chủ ý | Không chạy trùng một thao tác save nếu nghiệp vụ cho phép bỏ lần nhấn thêm. |
| Phải áp dụng mọi command theo thứ tự | `concatMap` + policy lỗi/retry | Không tự bỏ event; vẫn chỉ là queue trong RAM. |
| Cập nhật độc lập nhiều sản phẩm | `mergeMap(project, concurrency)` | Giới hạn số request đồng thời; kết quả có thể đảo thứ tự. |
| Một mutation quan trọng phải được server xử lý một lần | Command ID, ACK, idempotency, persistence khi cần | Không thể suy ra bảo đảm này từ toán tử RxJS đơn lẻ. |

**Không đặt `switchMap` bừa bãi quanh POST/PATCH.** Việc unsub phía client có thể ngắt truyền tải, nhưng server vẫn có thể đã commit. Vì vậy quy tắc “lấy cái mới nhất” phù hợp với **GET read model**, không tự động phù hợp với **mọi lệnh ghi**.

### 13.1. Khi PATCH thất bại và client muốn retry

Có hai trường hợp khác nhau:

- **Lỗi chắc chắn được server từ chối** (ví dụ 400/409/422 theo hợp đồng): hiển thị lỗi hoặc conflict, không tự gửi lại vô hạn.
- **Timeout/đứt mạng không rõ kết quả**: request có thể đã được server thực thi. Retry an toàn cần idempotency key hoặc tra cứu trạng thái server, không chỉ `retry(3)` vô điều kiện trên PATCH.

Nếu API dùng ETag để tránh lost update, response `409 Conflict` hoặc `412 Precondition Failed` yêu cầu tải lại phiên bản server và cho người dùng giải quyết xung đột. **Invalidation** chỉ là phần *làm mới read model*, không phải cơ chế xử lý xung đột ghi.

## 14. Signals và NgRx: chọn ai sở hữu cache

Với ứng dụng nhỏ hoặc một feature, `ProductsCache` có thể là một service thuần Angular. Với ứng dụng dùng NgRx, không nhất thiết tạo **một Map cache độc lập và một Store cache thứ hai** cho cùng product entities.

Một mô hình NgRx thường có:

```text
Component chọn ID ──> dispatch loadProduct({ id, scope })
                              │
                              ▼
                    NgRx Effect → HTTP GET
                              │
                              ▼
              loadSuccess({ id, product, revision })
                              │
                              ▼
                  entity reducer / Store
                              │
                    selectProduct(id)
                              │
                              ▼
                    Angular component

updateProductSuccess ──> reducer cập nhật entity đã xác nhận
                     └─> hoặc dispatch invalidate/refetch query liên quan
```

Ở đây **selector** là read model, **action** mô tả ý định/sự kiện, **Effect** thực hiện I/O, **reducer** cập nhật state thuần. Nếu repository Map riêng là owner của cache, Store chỉ nên giữ những state cần thiết khác (ví dụ selection/UI) hoặc dùng một chiến lược đồng bộ minh bạch, không giả vờ hai nguồn dữ liệu độc lập luôn đúng.

### 14.1. NgRx không tự giải quyết cache invalidation

NgRx cung cấp khả năng quản lý state theo action, nhưng ứng dụng vẫn phải trả lời:

- Key tải dữ liệu là gì? ID, tenant, user, filter, trang?
- Khi update success, entity nào và **list queries nào** trở nên stale?
- Nếu load A còn chạy mà update success đến, kết quả load A có được phép ghi lại entity cũ không?
- Khi logout, cache Store được clear/reset ra sao?
- Những request nào bị hủy khi feature không còn cần chúng?

Ví dụ effect dùng `switchMap` cho tìm kiếm latest-only có thể đúng, nhưng nếu action `UpdateProduct` cần xử lý tất cả, `switchMap` có thể bỏ một command. Quy tắc concurrency phụ thuộc nghiệp vụ, không phụ thuộc việc có dùng Store hay không.

## 15. Những sai lầm phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Hướng khắc phục |
| --- | --- | --- |
| Hai widget cùng ID vẫn gửi hai GET. | Mỗi lời gọi tạo một Observable mới với `shareReplay` riêng. | Giữ `Map<key, shared Observable>` tại owner chung. |
| User khác thấy dữ liệu user cũ. | Cache key thiếu principal/tenant hoặc không clear khi logout. | Phân vùng theo scope, ngắt watcher cũ, reset cache. |
| Cập nhật thành công nhưng màn hình vẫn giữ tên cũ. | Chỉ `Map.delete`, không refetch watcher đang mở. | Phát invalidation và `switchMap` watcher theo key. |
| GET lỗi một lần, từ đó retry mãi vẫn nhận lỗi. | Cache giữ Observable lỗi/negative result không TTL. | Evict on error hoặc định nghĩa negative-cache TTL rõ. |
| GET A lỗi rồi xóa nhầm entry mới B. | Error handler của request cũ xóa key vô điều kiện. | Chỉ delete khi entry hiện tại đúng identity stream cũ. |
| Refetch vẫn trả cache cũ. | Invalidation không xóa entry, hoặc HTTP/CDN cache còn hợp lệ. | Kiểm tra Map và header/server policy. |
| `refCount: true` nhưng kết quả không biến mất. | HTTP đã complete; replay buffer còn trong cùng instance. | TTL/invalidation/eviction tường minh. |
| GET cũ ghi đè GET mới. | Subscribe riêng rồi ghi state, không cancel/kiểm tra generation. | Dùng `switchMap` cho watcher hoặc version guard. |
| Một PATCH bị gửi hai lần. | Hai subscription vào cold mutation Observable. | Một owner subscribe một lần; command ID/idempotency khi cần. |
| POST/PATCH bị bỏ giữa chừng. | Dùng `switchMap` cho command phải hoàn tất. | Chính sách command riêng; đừng nhầm read với write. |
| Sửa giá xong list sort theo giá vẫn sai. | Chỉ invalidates detail, không invalidates list query. | Invalidate các read model bị ảnh hưởng. |
| Cache lớn dần theo thời gian. | Map không có TTL/LRU/capacity hoặc clear session. | Định nghĩa eviction và giới hạn bộ nhớ. |
| Hủy route mà service root vẫn giữ dữ liệu. | Ownership scope không đúng. | Đặt provider phù hợp, reset theo auth/flow. |
| Thấy loading nhấp nháy khi cache hit. | Watcher phát loading rồi nhận replay success tức thì. | Có state refreshing/stale-while-revalidate nếu UX yêu cầu. |
| PATCH thành công mà GET sau đó vẫn là revision cũ. | Server đọc eventual consistency hoặc cache tầng HTTP. | Revision-aware revalidate, ETag, API consistency policy. |

## 16. Kiểm thử cache và invalidation bằng `HttpTestingController`

Không nên chỉ nhìn giao diện xem “dường như đã cập nhật”. Bộ test cần tách **số request HTTP thực sự**, **cache hit**, **event invalidation**, **điều kiện lỗi** và **teardown request đang chờ**.

Các ví dụ bên dưới sử dụng service `ProductsCache` ở mục 6 cùng Angular `provideHttpClient()` và `provideHttpClientTesting()`. Nếu ứng dụng có interceptor xác thực, hãy đăng ký/cấu hình interceptor tương ứng trong test để kiểm tra header và scope đúng hợp đồng.

### 16.1. Setup fixture cho repository

```ts
// products-cache.service.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  ProductsCache, ProductDto, ProductLoadState, ReadScope
} from './products-cache.service';

describe('ProductsCache', () => {
  let cache: ProductsCache;
  let http: HttpTestingController;

  const scope: ReadScope = {
    principalId: 'user-A',
    tenantId: 'tenant-X'
  };
  const url = '/api/tenants/tenant-X/products/7';

  const product = (name: string, revision: string): ProductDto => ({
    id: 7,
    name,
    priceVnd: 200_000,
    revision
  });

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ProductsCache,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    cache = TestBed.inject(ProductsCache);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('hai consumer cùng key chia sẻ một GET và cache replay', () => {
    const receivedA: ProductDto[] = [];
    const receivedB: ProductDto[] = [];

    cache.getProduct$(scope, 7).subscribe(p => receivedA.push(p));
    cache.getProduct$(scope, 7).subscribe(p => receivedB.push(p));

    // Nếu không chia sẻ upstream, expectOne sẽ thấy nhiều request.
    const request = http.expectOne(url);
    expect(request.request.method).toBe('GET');
    request.flush(product('Bàn A', 'r1'));

    expect(receivedA[0].revision).toBe('r1');
    expect(receivedB[0].revision).toBe('r1');

    const receivedLate: ProductDto[] = [];
    cache.getProduct$(scope, 7)
      .subscribe(p => receivedLate.push(p));

    expect(receivedLate[0].name).toBe('Bàn A');
    http.expectNone(url); // HTTP đã complete, replay cache hit.
  });

  it('cùng ID nhưng scope khác phải có cache entry khác', () => {
    const otherScope: ReadScope = {
      principalId: 'user-B',
      tenantId: 'tenant-X'
    };

    cache.getProduct$(scope, 7).subscribe();
    cache.getProduct$(otherScope, 7).subscribe();

    // URL có thể giống, nhưng hai principal không dùng chung cache entry.
    const requests = http.match(url);
    expect(requests.length).toBe(2);

    requests[0].flush(product('Sản phẩm A', 'r1'));
    requests[1].flush(product('Sản phẩm B', 'r2'));
  });

  it('GET lỗi bị evict và lần đọc sau có thể retry', () => {
    let failed = false;
    cache.getProduct$(scope, 7).subscribe({
      error: () => { failed = true; }
    });

    http.expectOne(url).flush('Lỗi tạm thời', {
      status: 500,
      statusText: 'Server Error'
    });
    expect(failed).toBeTrue();

    let recovered: ProductDto | undefined;
    cache.getProduct$(scope, 7).subscribe(p => recovered = p);
    http.expectOne(url).flush(product('Bàn A', 'r2'));

    expect(recovered?.revision).toBe('r2');
  });

  it('PATCH thành công invalidates và watcher đọc lại GET', () => {
    const states: ProductLoadState[] = [];
    const subscription = cache.watchProduct$(scope, 7)
      .subscribe(state => states.push(state));

    http.expectOne(url).flush(product('Bàn A', 'r1'));

    let saved: ProductDto | undefined;
    cache.updateProduct$(scope, 7, { name: 'Bàn B' })
      .subscribe(p => saved = p);

    const patch = http.expectOne(req =>
      req.url === url && req.method === 'PATCH'
    );
    expect(patch.request.body).toEqual({ name: 'Bàn B' });
    patch.flush(product('Bàn B', 'r2'));

    // tap() invalidates sau ACK; watcher tạo GET mới ngay.
    const reload = http.expectOne(req =>
      req.url === url && req.method === 'GET'
    );
    reload.flush(product('Bàn B', 'r2'));

    expect(saved?.revision).toBe('r2');
    expect(states.map(state => state.status)).toEqual([
      'loading', 'success', 'loading', 'success'
    ]);

    const last = states[states.length - 1];
    expect(last.status).toBe('success');
    if (last.status === 'success') {
      expect(last.data.name).toBe('Bàn B');
      expect(last.data.revision).toBe('r2');
    }

    subscription.unsubscribe();
  });

  it('PATCH thất bại không phát invalidation thành công', () => {
    const states: ProductLoadState[] = [];
    const subscription = cache.watchProduct$(scope, 7)
      .subscribe(state => states.push(state));

    http.expectOne(url).flush(product('Bàn A', 'r1'));
    let writeFailed = false;

    cache.updateProduct$(scope, 7, { name: 'Tên bị từ chối' })
      .subscribe({ error: () => { writeFailed = true; } });

    http.expectOne(req =>
      req.url === url && req.method === 'PATCH'
    ).flush('Không hợp lệ', {
      status: 422,
      statusText: 'Unprocessable Entity'
    });

    expect(writeFailed).toBeTrue();
    expect(states.map(state => state.status)).toEqual([
      'loading', 'success'
    ]);
    http.expectNone(req => req.url === url && req.method === 'GET');
    subscription.unsubscribe();
  });

  it('invalidation hủy GET cũ của watcher khi còn chờ', () => {
    const states: ProductLoadState[] = [];
    const subscription = cache.watchProduct$(scope, 7)
      .subscribe(state => states.push(state));

    const oldGet = http.expectOne(url);

    cache.invalidateProduct(scope, 7);
    expect(oldGet.cancelled).toBeTrue();

    const freshGet = http.expectOne(url);
    freshGet.flush(product('Bàn mới', 'r3'));

    expect(states.map(state => state.status)).toEqual([
      'loading', 'loading', 'success'
    ]);
    subscription.unsubscribe();
  });
});
```

**Những gì bộ test chứng minh:**

- Hai subscriber cùng key dùng chung request; subscriber đến muộn nhận lại giá trị HTTP đã complete mà không tải lại.
- Hai principal khác nhau không dùng chung một cache entry ngay cả khi URL trùng.
- Lỗi GET làm entry bị xóa nên lần đọc tiếp theo có cơ hội retry.
- PATCH thành công mới phát invalidation và watcher refetch; PATCH bị server từ chối không tự làm lại GET.
- Khi invalidation xảy ra trong lúc GET còn chờ, `switchMap` hủy request cũ của watcher và tạo request mới.

**Những gì bộ test chưa chứng minh:** nhiều tab có cùng phiên, backend concurrency, tính nhất quán của replica, cache CDN, bộ nhớ khi có hàng nghìn key, hay event được lưu bền vững sau reload. Các thuộc tính này cần thêm kiểm thử tích hợp/contract hoặc tải thực tế.

### 16.2. Test một product không ảnh hưởng key khác

Nếu ứng dụng cho sửa sản phẩm 7 nhưng vẫn giữ cache sản phẩm 8, thêm test:

```ts
it('invalidate key 7 không xóa cache của key 8', () => {
  const scope = { principalId: 'u1', tenantId: 't1' };

  const cache = TestBed.inject(ProductsCache);
  const http = TestBed.inject(HttpTestingController);

  cache.getProduct$(scope, 7).subscribe();
  cache.getProduct$(scope, 8).subscribe();

  http.expectOne('/api/tenants/t1/products/7').flush({
    id: 7, name: 'Bàn', priceVnd: 200, revision: 'r1'
  });
  http.expectOne('/api/tenants/t1/products/8').flush({
    id: 8, name: 'Ghế', priceVnd: 100, revision: 'r1'
  });

  cache.invalidateProduct(scope, 7);
  cache.getProduct$(scope, 8).subscribe();
  http.expectNone('/api/tenants/t1/products/8');

  cache.getProduct$(scope, 7).subscribe();
  http.expectOne('/api/tenants/t1/products/7').flush({
    id: 7, name: 'Bàn mới', priceVnd: 250, revision: 'r2'
  });

  http.verify();
});
```

Ví dụ này giả định cấu hình `TestBed` ở test setup trước đó đã cung cấp `ProductsCache` và `HttpTestingController`. Nếu đưa đoạn test vào cùng `describe` mục 16.1, hãy dùng chung `cache`/`http` đã khai báo thay vì khai báo shadow variables; kết quả kiểm tra vẫn là **key 8 không bị reload khi key 7 invalidated**.

### 16.3. Test theo tình huống người dùng đổi selection

Với `ProductPanelState`:

1. Mở sản phẩm 7, cho `toObservable` ổn định và bắt GET 7 bằng `HttpTestingController`.
2. Trước khi GET 7 hoàn thành, mở sản phẩm 8; xác nhận GET 7 bị hủy ở client khi `switchMap` thay watcher.
3. Trả response cho GET 8; xác nhận `view().status === 'success'` và ID hiển thị là 8.
4. PATCH sản phẩm 8 thành công; xác nhận watcher key 8 nhận invalidation và refetch.
5. Đóng component khi GET/PATCH còn chờ; xác nhận consumer thuộc scope component đã teardown, không còn ghi state UI lỗi thời.

Khi test interop Signals/RxJS, cần điều khiển **Angular stabilization/change detection** và `debounceTime` nếu có; không giả định `toObservable` phát đồng bộ cho từng `set`. Với `takeUntilDestroyed`, dọn subscription của đúng owner, không giả định hủy tất cả request do root service hoặc NgRx Effect khác sở hữu.

## 17. Bài tập thực hành

### Bài 1 — Vì sao `shareReplay` trong method chưa đủ?

Một service có:

```ts
getProduct(id: number) {
  return this.http.get('/api/products/' + id).pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Hai component gọi `getProduct(7)` riêng rồi subscribe. Có được bảo đảm chỉ gửi một GET không? Hãy sửa bằng `Map` theo key và nêu điều kiện để hai consumer thực sự cùng dùng stream.

### Bài 2 — Thiết kế key theo scope

API `GET /products` phụ thuộc user, tenant, filter `category`, `query`, sort `price/name`, `page` và `pageSize`. Hãy xác định một khóa cache ổn định và các trường có thể cần normalize. Một key chỉ chứa `page=1` có rủi ro gì?

### Bài 3 — Chỉ xóa cache thì active view làm gì?

Một watcher của sản phẩm 7 đã nhận `revision='r1'` và HTTP đã complete. Command PATCH thành công và code gọi `cache.delete('7')` nhưng không phát tín hiệu nào. Watcher cũ có tự nhận `r2` không? Thiết kế lại với `invalidated$`, `startWith` và `switchMap`.

### Bài 4 — Lỗi GET và lỗi PATCH

GET 7 lỗi 500; lần sau người dùng nhấn Retry. Có nên giữ Observable lỗi mãi trong Map không? PATCH 7 lỗi 422; có nên luôn invalidate detail và tất cả danh sách không? Phân biệt hành vi đề xuất cho hai loại lỗi.

### Bài 5 — Hai GET chồng nhau

GET A cho product 7 đang chờ, PATCH thành công dẫn đến invalidation và GET B. Nếu A trả response cũ muộn hơn B, UI cần bảo đảm gì? Hãy chỉ ra vai trò của `switchMap` trong watcher và vì sao một subscription trực tiếp vào `getProduct$` không được bảo vệ tự động.

### Bài 6 — Invalidate chi tiết và danh sách

Người dùng sửa giá product 7 từ 200.000 thành 400.000 VND. Ứng dụng có các list sắp xếp theo giá và filter theo khoảng giá. Nếu chỉ invalidate `detail(7)`, những màn hình nào có thể sai? Đề xuất quy tắc invalidation theo scope hoặc theo tag.

### Bài 7 — TTL hay invalidation?

Cache giữ GET sản phẩm 10 phút. Một PATCH đổi tên sau 20 giây. Có nên chờ hết TTL để UI có dữ liệu mới không? Khi nào TTL vẫn hữu ích, và cách chọn chính sách cho consumer đang mở?

### Bài 8 — Auth và multi-tenant

Root service giữ Map cache. Người dùng A logout rồi B login trong cùng tab, đều xem `productId=7` ở cùng tenant. Điều gì có thể sai nếu key chỉ gồm ID? Nếu key đã gồm userId thì có cần cắt các subscription/watchers của user A không? Vì sao key không được xem là backend authorization?

### Bài 9 — Chọn toán tử cho command

Người dùng gửi ba lệnh cập nhật giá theo thứ tự. Yêu cầu nghiệp vụ là **không được tự ý bỏ lệnh** và server phải xác nhận từng lệnh. So sánh `switchMap`, `exhaustMap`, `concatMap`; bổ sung điều kiện để retry không gây cập nhật trùng ở backend.

### Bài 10 — Viết test

Với `ProductsCache`, viết ba unit test: (a) hai subscriber cùng key chỉ có một GET; (b) PATCH thành công invalidates đúng key và watcher refetch; (c) error GET không xóa nhầm entry mới nếu đã có invalidation. Thêm một test có hai principal khác nhau dùng chung URL nhưng **không** dùng chung cache entry.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. **Không bảo đảm.** Mỗi lần method chạy tạo một Observable mới. Đặt `Map<key, Observable<ProductDto>>` trong service owner; nếu key đã có thì trả lại **cùng stream instance**, nếu chưa có thì tạo và lưu `shareReplay`.
2. Key có thể là `JSON.stringify(['list', principal, tenant, normalizedCategory, normalizedQuery, sort, page, pageSize])`. Chỉ normalize khi phù hợp semantics API. Key chỉ chứa page sẽ trộn hai người dùng, tenant hoặc hai bộ lọc khác nhau.
3. **Không.** Xóa Map chỉ ảnh hưởng lần tra cứu mới. Xóa entry rồi phát `invalidated$.next(key)`; watcher `filter` key, `startWith` lấy lần đầu, `switchMap` sang `getProduct$(key)` mới.
4. GET lỗi nên evict hoặc negative-cache có TTL chủ đích để retry được. PATCH 422 là command bị từ chối, **không phải ACK update success**; thường giữ cache hiện có và thông báo validation error. Timeout không rõ server commit cần revalidate nếu nghiệp vụ yêu cầu.
5. View latest-only không cho response A ghi đè B. `switchMap` dọn subscription inner A khi có invalidation rồi theo B. Caller chỉ subscribe một lần vào shared Observable A vẫn giữ subscription A trừ khi tự hủy hoặc chuyển sang watcher.
6. List sort theo giá có thể sai thứ tự; list filter có thể còn chứa sản phẩm đáng ra ra khỏi khoảng hoặc bỏ sót sản phẩm mới vào khoảng. Invalidate detail và các list liên quan trong đúng scope, hoặc dùng tag/generation để active list watcher refetch.
7. Không nên chờ TTL nếu đã biết mutation thành công; invalidate ngay. TTL hỗ trợ dữ liệu đổi từ bên ngoài hoặc giới hạn tuổi cache. Consumer đang mở cần trigger refetch/stale-while-revalidate nếu UX yêu cầu thấy bản mới.
8. Key chỉ ID có thể làm B nhận dữ liệu cache của A. Key theo user/tenant giảm trộn scope nhưng **không tự ngắt active watchers của A** và không xóa dữ liệu cũ khỏi bộ nhớ. Logout phải teardown consumer, clear cache, reset state; backend phải xác thực/phân quyền mọi request.
9. `switchMap` bỏ theo dõi inner trước; `exhaustMap` bỏ command mới khi bận; `concatMap` xếp request tuần tự trong một pipeline. “Không mất” còn cần durable queue/ACK khi rời app, idempotency key và kiểm soát revision/optimistic concurrency phía backend.
10. Dùng `HttpTestingController.expectOne` hoặc `match` để đếm GET; giữ watcher, flush PATCH rồi kỳ vọng GET mới; gửi GET lỗi sau khi entry đã thay và xác nhận entry mới còn; tạo hai scope có principal khác và xác nhận hai request riêng. Không coi việc cùng URL là lý do dùng chung kết quả giữa hai principal.

</details>

## 18. Checklist cache theo khóa và invalidation

1. **Nguồn sự thật:** Backend là owner của dữ liệu gì? Client đang giữ cache hay một bản nháp được phép sửa trước?
2. **Khóa:** Đã gồm đầy đủ ID, tenant, principal/session, filter, sort, page, locale hoặc phiên bản API khi ảnh hưởng response chưa?
3. **Chia sẻ:** Các consumer có thực sự dùng **cùng Observable instance** không? Có tránh subscribe trùng lên cold HTTP không?
4. **Error:** Lỗi GET có bị cache nhầm như thành công không? Entry lỗi được evict hoặc retry theo chính sách nào?
5. **Mutation:** Invalidation diễn ra **sau ACK thành công** hay có optimistic policy/rollback rõ ràng? Có trường hợp kết quả không chắc khi timeout không?
6. **Phạm vi:** PATCH detail có ảnh hưởng list/filter/count/dashboard không? Invalidation đúng scope nhưng không thiếu read model quan trọng chứ?
7. **Active viewers:** Xóa Map có đi kèm trigger refetch cho watcher đang mở không? Response cũ có bị `switchMap`/generation guard loại khỏi view không?
8. **Thời gian sống:** TTL/LRU/capacity và dọn cache khi logout/đổi tenant đã được thiết kế chưa? Có active subscription cũ cần ngắt không?
9. **Concurrency:** GET latest-only và PATCH command có chính sách toán tử khác nhau chưa? Có revision/ETag/idempotency khi nhiều client ghi không?
10. **Quan sát và kiểm thử:** Có test số GET, cache hit, invalidation, lỗi, hủy request, tenant isolation và các trạng thái `loading/success/error` chưa?

**Kết luận:** Cache HTTP đúng không chỉ là `shareReplay(1)`. **Key** quyết định yêu cầu nào được dùng chung; **invalidation** quyết định khi nào kết quả cũ không còn hợp lệ; **watcher/refetch** quyết định consumer đang mở có thực sự nhận bản mới; **lifecycle và concurrency** quyết định request cũ có bị hủy hay có thể ghi đè dữ liệu. Khi Angular Signals giữ trạng thái UI hiện tại, RxJS quản lý GET/cancellation và command mutation được xác nhận trước khi invalidates, ta có một luồng dữ liệu phản ứng rõ trách nhiệm, đúng phạm vi và có thể kiểm thử từng chuyển đổi trạng thái.
