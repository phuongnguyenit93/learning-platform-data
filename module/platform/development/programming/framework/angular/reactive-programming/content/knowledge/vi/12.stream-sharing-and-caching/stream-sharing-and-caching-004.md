# Phân biệt replay giá trị với cache dữ liệu theo khóa

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ với HTTP bất đồng bộ, kiểm soát vòng đời đăng ký, hủy request cũ và kiểm thử chuyển đổi trạng thái. Khi nhiều component cùng cần một dữ liệu, nhu cầu **chia sẻ kết quả** thường xuất hiện. Nhưng chia sẻ một lần thực thi Observable, phát lại một giá trị cũ và lưu kết quả theo **khóa truy vấn** là ba bài toán khác nhau.

Bài học thuộc chương **Chia sẻ và cache**, tập trung vào nguyên tắc:

> **`shareReplay(1)` phát lại kết quả của một luồng đã được tạo; nó không tự biết dữ liệu đó thuộc từ khóa, người dùng, trang hay bộ lọc nào. Cache theo khóa cần quản lý danh tính truy vấn và chính sách dữ liệu riêng.**

Sau bài này, bạn có thể:

1. Giải thích nguồn Observable **cold/hot**, multicast, `share`, `shareReplay` và replay một giá trị.
2. Phân biệt **chia sẻ subscription**, **replay giá trị cuối** và **cache có khóa** dựa trên ví dụ HTTP.
3. Thiết kế cache `Map<Key, Observable<Data>>` để gộp các yêu cầu cùng khóa, không trộn kết quả giữa các khóa khác nhau.
4. Quyết định TTL, giới hạn bộ nhớ, vô hiệu hóa cache, làm mới dữ liệu và quyền sở hữu theo người dùng.
5. Kết hợp cache với `switchMap`, `toSignal` hoặc NgRx mà không để dữ liệu lỗi thời ghi đè giao diện.
6. Kiểm thử số lần gửi HTTP, khả năng replay, phân tách khóa và hủy subscription.

## 1. Ba câu hỏi khác nhau: chia sẻ, replay và cache

Xét màn hình sản phẩm với hai thành phần cần cùng danh sách `GET /api/products?q=angular`.

- **Chia sẻ subscription**: nếu hai thành phần cùng quan sát **một Observable**, có thể dùng một request thay vì hai request trùng.
- **Replay**: thành phần đến muộn có thể nhận giá trị gần nhất mà Observable chia sẻ đã phát, không phải chờ một emission mới.
- **Cache theo khóa**: khi gọi lại phương thức tải với cùng từ khóa `angular`, ứng dụng nhận được kết quả gắn với **khóa `angular`**; với `rxjs` thì phải có một mục riêng hoặc một request khác.

```mermaid
flowchart TD
    A["Người dùng tìm: angular"] --> K1["key = angular"]
    B["Người dùng tìm: rxjs"] --> K2["key = rxjs"]
    K1 --> M["Map: cache theo khóa"]
    K2 --> M
    M --> E1["Entry angular: shared HTTP Observable"]
    M --> E2["Entry rxjs: shared HTTP Observable"]
    E1 --> C1["Subscriber 1: component A"]
    E1 --> C2["Subscriber 2: component B"]
    E2 --> C3["Subscriber 3: component C"]
```

Ba cơ chế cùng có thể dùng RxJS, nhưng không tương đương:

| Khái niệm | Đơn vị được quản lý | Câu hỏi nó trả lời |
| --- | --- | --- |
| Multicast bằng `share()` | Subscription đến **một nguồn cụ thể** | Nhiều subscriber đồng thời có dùng chung nguồn được không? |
| Replay bằng `shareReplay(...)` | Các emission đã phát từ **một Observable chia sẻ** | Subscriber đến sau có nhận giá trị trước đó không? |
| Cache theo khóa | `key → entry` gồm dữ liệu/Observable và metadata | Lần gọi cùng tham số có tái sử dụng mục tương ứng không? |
| Cache HTTP của trình duyệt/server | Response theo cơ chế HTTP và các tiêu đề cache | Browser hoặc trung gian có thể tái sử dụng response không? |

**Một cache theo khóa thường dùng `shareReplay` bên trong mỗi entry**, nhưng bản thân `shareReplay` không cung cấp hệ thống tra cứu key, TTL, giới hạn dung lượng hoặc quy tắc invalidation.

## 2. Vì sao nhiều subscription có thể tạo nhiều HTTP request?

`HttpClient.get()` thường trả **cold Observable**: mỗi subscription tạo một lần thực thi request tương ứng.

```ts
import { HttpClient } from '@angular/common/http';

// Giả định http đã được inject.
const products$ = http.get<Product[]>('/api/products', {
  params: { q: 'angular' }
});

const first = products$.subscribe(items => console.log('A', items));
const second = products$.subscribe(items => console.log('B', items));

// Thông thường có hai subscription HTTP độc lập.
```

Ngay cả khi `first` và `second` subscribe **cùng một biến `products$`**, cold Observable vẫn có thể chạy hai lần. Nếu subscriber đến từ hai `AsyncPipe` hoặc hai lời gọi `toSignal` riêng, cùng vấn đề có thể xảy ra.

```text
Không share:

subscriber A ── subscribe ── HTTP #1 ── Product[]
subscriber B ── subscribe ── HTTP #2 ── Product[]

Có share:

subscriber A ──┐
               ├── một subscription HTTP ── Product[]
subscriber B ──┘
```

**Không phải Observable nào cũng cold.** DOM event, `Subject`, router/store stream có đặc điểm riêng. Khả năng phát lại, multicast và số lần thực hiện side effect cần được xét theo loại nguồn, không chỉ nhìn vào kiểu `Observable<T>`.

### 2.1. `share()`: chia sẻ lúc đang hoạt động

```ts
import { share } from 'rxjs';

const sharedProducts$ = http.get<Product[]>('/api/products').pipe(
  share()
);
```

Nếu hai subscriber cùng hoạt động trong lúc HTTP chưa kết thúc, `share()` giúp dùng chung một subscription nguồn. Nhưng `share()` **không mặc định phát lại dữ liệu cũ**: một subscriber tham gia sau khi nguồn đã phát có thể bỏ lỡ giá trị trước đó. Với nguồn HTTP đã complete, `share()` mặc định reset theo hoàn tất; subscriber đến sau có thể làm nguồn cold được subscribe lại, tạo request khác.

Vì thế `share()` phù hợp khi mục tiêu là **gộp thực thi cho nhóm subscriber đang đồng thời** và không cần giữ giá trị cho subscriber tương lai.

### 2.2. `shareReplay`: chia sẻ và phát lại emission

```ts
import { shareReplay } from 'rxjs';

const replayedProducts$ = http.get<Product[]>('/api/products').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

`bufferSize: 1` giữ tối đa **một emission gần nhất** cho subscriber đến sau. Với HTTP GET thông thường phát một mảng rồi hoàn tất, subscriber đến muộn có thể nhận chính mảng đó ngay, thay vì bắt đầu thêm request, miễn là đang dùng lại **cùng Observable chia sẻ** và buffer còn giá trị.

`refCount: true` có ý nghĩa với nguồn còn hoạt động: khi số subscriber giảm xuống 0 trước lúc nguồn hoàn tất, RxJS có thể unsubscribe nguồn. Với nguồn HTTP, điều này thường hủy request ở phía client. Sau khi nguồn đã hoàn tất thành công, `shareReplay` vẫn có thể giữ giá trị hoàn tất để phát cho subscriber mới; `refCount: true` **không tự đặt TTL hoặc xóa cache khi complete**.

`shareReplay(1)` dạng ngắn cũng được sử dụng, nhưng không nên mặc định nó có cùng chính sách vòng đời với cấu hình `refCount: true`. Viết rõ cấu hình giúp người đọc biết ý định.

## 3. Replay một kết quả không có nghĩa cache theo khóa

Xét service đơn giản:

```ts
class ProductService {
  constructor(private readonly http: HttpClient) {}

  getProducts(query: string) {
    return this.http.get<Product[]>('/api/products', {
      params: { q: query }
    }).pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );
  }
}
```

Mỗi lần gọi `getProducts('angular')`, phương thức **tạo một Observable mới**, kèm cơ chế `shareReplay` mới:

```ts
const one$ = service.getProducts('angular');
const two$ = service.getProducts('angular');

console.log(one$ === two$); // false
```

Nếu `one$` và `two$` được subscribe, chúng có thể tạo **hai HTTP request**. `shareReplay` chỉ chia sẻ giữa các subscriber của **one$ riêng** hoặc **two$ riêng**. Không có bảng tra cứu nào bảo đảm hai lời gọi được đưa tới cùng một entry.

### 3.1. Một luồng chứa kết quả của nhiều khóa vẫn chỉ có một buffer replay

Một biến thể khác:

```ts
import { switchMap, shareReplay } from 'rxjs';

// keyword$ phát "angular", sau đó "rxjs".
const latestResults$ = keyword$.pipe(
  switchMap(query =>
    http.get<Product[]>('/api/products', {
      params: { q: query }
    })
  ),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

`latestResults$` biểu diễn **kết quả gần nhất của luồng tìm kiếm**, không phải một cache có các ô lưu riêng cho `angular` và `rxjs`. Sau khi đã trả `rxjs`, buffer replay chứa kết quả gần nhất của luồng đó. Nếu sau này quay về `angular`, `switchMap` có thể gửi request mới, không tự tìm lại kết quả `angular` trong một Map.

Thậm chí khi truy vấn vừa đổi nhưng HTTP mới chưa trả, một subscriber đến muộn có thể tạm nhận **kết quả cũ đang nằm trong buffer replay**. Nếu muốn ngăn sự lẫn lộn này, cần thiết kế trạng thái có khóa như `{ query, status, data }` hoặc xử lý phiên bản truy vấn, không chỉ replay một mảng không gắn metadata.

### 3.2. Cùng một giá trị không có nghĩa cùng một mục cache

Hai từ khóa `Angular` và ` angular ` có thể được chuẩn hóa thành cùng một khóa nếu nghiệp vụ coi chúng tương đương. Ngược lại, cùng tên sản phẩm nhưng ở hai tài khoản hoặc ngôn ngữ khác nhau có thể là **hai khóa khác nhau**.

Khóa cache không được chọn chỉ vì dữ liệu nhìn có vẻ giống nhau; nó phải bao gồm **những tham số làm thay đổi ý nghĩa của response**.

```text
Khóa đầy đủ có thể dựa trên:

(tenantId, userId, language, category, keyword, page, sortOrder, featureFlags)
```

Chỉ đưa tham số thực sự ảnh hưởng response vào khóa và xác định rõ phạm vi quyền truy cập. Với dữ liệu riêng tư, **không được chia sẻ cache qua ranh giới người dùng/tenant** chỉ vì hai request có cùng từ khóa.

## 4. Thiết kế cache theo khóa bằng `Map` và Observable dùng chung

Ví dụ dưới đây quản lý cache cho một API **danh sách sản phẩm công khai** với tham số duy nhất là `q`. Mỗi từ khóa chuẩn hóa tạo một entry. Entry giữ **Observable chia sẻ**, cho phép cả những subscriber đồng thời lẫn subscriber đến sau dùng lại dữ liệu trong khoảng thời gian hợp lệ.

Để bài toán có ranh giới rõ ràng, ví dụ áp dụng các quy tắc:

- **TTL 60 giây** tính từ lúc entry được tạo; đây là thời điểm gần đúng, không phải hạn từ khi HTTP phản hồi.
- **Tối đa 100 khóa** trong Map; khi vượt giới hạn, xóa mục ít được sử dụng gần đây theo thứ tự cập nhật Map.
- Có `invalidate(key)` và `clear()`; không tự động làm mới các subscription đã nhận dữ liệu.
- `shareReplay({ bufferSize: 1, refCount: true })` để nhiều subscriber của cùng entry dùng chung request và để request chưa hoàn tất có thể bị hủy khi không còn subscriber.
- Không lưu vĩnh viễn kết quả trên đĩa hoặc chia sẻ qua nhiều phiên người dùng.

### 4.1. Service Angular minh họa

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';

export interface Product {
  id: string;
  name: string;
  category: string;
}

interface CacheEntry {
  expiresAt: number;
  result$: Observable<readonly Product[]>;
}

const TTL_MS = 60_000;
const MAX_KEYS = 100;

@Injectable({ providedIn: 'root' })
export class ProductQueryCache {
  private readonly http = inject(HttpClient);

  private readonly cache = new Map<string, CacheEntry>();

  private normalize(query: string): string {
    return query.trim().toLocaleLowerCase('vi');
  }

  get(query: string): Observable<readonly Product[]> {
    const key = this.normalize(query);
    const now = Date.now();
    const existing = this.cache.get(key);

    if (existing && now < existing.expiresAt) {
      // Chuyển entry về cuối Map để theo dõi "dùng gần đây".
      this.cache.delete(key);
      this.cache.set(key, existing);
      return existing.result$;
    }

    // Không có entry hoặc đã hết TTL: tạo nguồn riêng cho key.
    this.cache.delete(key);

    const result$ = this.http.get<readonly Product[]>('/api/products', {
      params: { q: key }
    }).pipe(
      shareReplay({
        bufferSize: 1,
        refCount: true
      })
    );

    this.cache.set(key, {
      expiresAt: now + TTL_MS,
      result$
    });

    // Giới hạn số khóa; xóa entry được dùng ít gần đây nhất.
    while (this.cache.size > MAX_KEYS) {
      const oldest = this.cache.keys().next().value as string | undefined;
      if (oldest === undefined) break;
      this.cache.delete(oldest);
    }

    return result$;
  }

  invalidate(query: string): void {
    this.cache.delete(this.normalize(query));
  }

  clear(): void {
    this.cache.clear();
  }
}
```

### 4.2. Service hoạt động như thế nào?

Giả sử ba nơi gọi:

```ts
const angularA$ = cache.get(' Angular ');
const angularB$ = cache.get('angular');
const rxjs$ = cache.get('rxjs');

console.log(angularA$ === angularB$); // true nếu entry còn hợp lệ
console.log(angularA$ === rxjs$);     // false: hai key khác nhau
```

Ở đây, `cache` là một instance `ProductQueryCache` được inject. Hai lời gọi có cùng khóa chuẩn hóa lấy về **chính cùng một Observable**. Nếu subscribe chồng lấn, `shareReplay` bên trong giúp hợp nhất request đồng thời. Nếu HTTP hoàn tất, subscriber đến sau của entry đó nhận lại response đã phát.

`rxjs$` không bị lẫn vào dữ liệu của `angular`. Nó có entry và HTTP riêng. Đây là phần mà một `shareReplay(1)` đơn lẻ sau toàn luồng tìm kiếm không thể tự cung cấp.

### 4.3. TTL, giới hạn số khóa và việc thu hồi bộ nhớ

`expiresAt` kiểm soát việc **tái sử dụng entry khi có lời gọi `get` tiếp theo**. Nó không có timer xóa ngay đúng thời điểm 60 giây: một entry cũ có thể vẫn chiếm bộ nhớ đến khi được kiểm tra hoặc bị giới hạn số khóa đẩy ra. Với hệ thống nhiều khóa, có thể thêm cơ chế dọn định kỳ theo vòng đời phù hợp, nhưng không dùng timer vô hạn nếu không quản lý teardown.

Vì TTL ở đây tính từ **thời điểm tạo entry**, một HTTP mất 10 giây chỉ còn khoảng 50 giây tái sử dụng. Nếu nghiệp vụ đòi “60 giây kể từ khi tải thành công”, cần ghi thời điểm hoàn tất thành công vào entry hoặc tách `pending` và `fulfilled`. Đừng gọi cách minh họa trên là TTL tuyệt đối từ lúc dữ liệu được nhận.

Việc xóa khỏi Map **không tự unsubscribe những consumer còn giữ `result$`**. Một request cũ vẫn có thể chạy cho subscriber cũ; các lần `get(key)` sau khi invalidate/expire sẽ dùng entry mới. Nếu cần ép hủy công việc cũ, phải có thêm cơ chế quản lý vòng đời yêu cầu và các consumer liên quan.

### 4.4. Chính sách đối với lỗi

Ví dụ service không gọi `catchError(() => of([]))` **trước `shareReplay`**. Điều này có chủ đích:

- Một HTTP thành công trả `[]` là kết quả rỗng **hợp lệ** và có thể được cache.
- Một HTTP thất bại cần phát **lỗi** để UI thể hiện đúng; không giả vờ response thành công là `[]`.
- Với hành vi chuẩn của `shareReplay` trong RxJS hiện đại, lỗi nguồn không bị giữ vĩnh viễn trong buffer replay theo cách một giá trị thành công được giữ; subscriber mới có thể tạo một lần đăng ký nguồn mới. Tuy vậy entry Map vẫn có thể tồn tại đến TTL, nên cần xác định chính sách xóa entry lỗi nếu muốn rõ ràng hơn.

Một phiên bản production có thể loại entry khỏi Map khi source lỗi; khi làm vậy hãy kiểm tra **identity của entry** trước khi xóa để một request cũ không vô tình xóa entry mới được tạo sau `invalidate`. Đừng lưu mãi một `Observable` chứa `catchError(() => of([]))` rồi để mọi người xem lỗi mạng như “không có sản phẩm”.

## 5. `shareReplay` và chính sách vòng đời cần được hiểu chính xác

### 5.1. `refCount: true` và `refCount: false`

| Cấu hình | Khi tất cả subscriber rời đi trong lúc nguồn còn chạy | Dùng khi nào |
| --- | --- | --- |
| `shareReplay({ bufferSize: 1, refCount: true })` | Có thể unsubscribe upstream; lần subscribe sau có thể kích hoạt nguồn mới | UI có thể hủy HTTP khi không còn consumer |
| `shareReplay({ bufferSize: 1, refCount: false })` | Không tự unsubscribe upstream chỉ vì subscriber bằng 0 | Một công việc ngắn, hữu hạn mà bạn chủ ý muốn hoàn thành để cache/prefetch |
| `shareReplay(1)` dạng ngắn | Không nên mặc định coi như cấu hình `refCount: true` | Cần kiểm tra chính sách; ưu tiên cấu hình tường minh |

Với **HTTP GET hữu hạn**, `refCount: false` đôi khi phù hợp khi muốn request vẫn hoàn tất dù component tạm rời màn hình, để subscriber sau hưởng cache. Với **`interval`, WebSocket hoặc nguồn dài hạn**, `refCount: false` có thể giữ nguồn đang chạy dù không còn consumer, gây chi phí hoặc rò rỉ tài nguyên.

`refCount: true` cũng không phải lệnh “mất subscriber là xóa mọi giá trị đã cache”: sau nguồn đã **complete thành công**, buffer của `shareReplay` có thể tiếp tục phát lại cho subscriber mới. Xóa entry khi hết TTL là trách nhiệm của cache, không phải của `refCount`.

### 5.2. `windowTime` không phải TTL HTTP

RxJS cho phép cấu hình:

```ts
import { shareReplay } from 'rxjs';

const result$ = http.get<Product[]>('/api/products').pipe(
  shareReplay({
    bufferSize: 1,
    windowTime: 30_000,
    refCount: true
  })
);
```

`windowTime` giới hạn **thời gian emission được giữ trong replay buffer**. Nó không bảo đảm cứ sau 30 giây sẽ gửi một HTTP mới. Đặc biệt, nếu nguồn HTTP đã complete và emission bị loại khỏi replay buffer theo tuổi, subscriber đến sau có thể chỉ thấy `complete` mà **không nhận dữ liệu mới**; không nên xem `windowTime` là một cơ chế “cache hết hạn thì tự refetch”.

TTL theo khóa phải quyết định liệu lần gọi `get(key)` có **trả entry cũ hay tạo Observable mới**. `windowTime` chỉ quyết định emission nào của **entry hiện có** còn được replay.

### 5.3. `share()` có thể tùy chỉnh reset nhưng vẫn không thay Map

Khi cần kiểm soát sâu hơn quy tắc reset của một luồng dùng chung, có thể dùng `share` với `ReplaySubject` làm connector:

```ts
import { ReplaySubject, share } from 'rxjs';

const shared$ = http.get<Product[]>('/api/products').pipe(
  share({
    connector: () => new ReplaySubject<Product[]>(1),
    resetOnError: true,
    resetOnComplete: true,
    resetOnRefCountZero: true
  })
);
```

Trong ví dụ này, sau khi HTTP hoàn tất, một subscription mới có thể làm nguồn được thực thi lại thay vì giữ kết quả hoàn tất vĩnh viễn. Điều đó có thể phù hợp với chính sách “chỉ gộp người dùng cùng lúc”, nhưng **vẫn không tạo cache theo khóa**. Map hoặc một hệ thống cache khác phải chịu trách nhiệm nhận diện các tham số request.

### 5.4. Các nhầm lẫn thường gặp

```text
"Đã có shareReplay"             ≠ "Đã cache theo từng q"
"refCount: true"                ≠ "Tự dọn mọi entry sau complete"
"windowTime: 60 giây"           ≠ "Tự refetch sau 60 giây"
"cache.delete(key)"             ≠ "Hủy mọi subscription cũ"
"HTTP trả []"                   ≠ "Lỗi HTTP"
"Đọc lại dữ liệu từ Map"        ≠ "Dữ liệu chắc chắn còn mới"
```

## 6. Angular: kết hợp cache theo khóa với thay đổi từ khóa và Signals

Khi người dùng gõ tìm kiếm, có **hai quyết định độc lập**:

1. **Từ khóa nào còn hiệu lực để hiển thị?** `switchMap` điều phối vòng đời request theo từ khóa mới nhất.
2. **Response cho từ khóa đó có thể tái sử dụng không?** `ProductQueryCache.get(key)` tra cache, tạo hoặc trả entry tương ứng.

Ví dụ Angular 17+ dùng standalone component, Reactive Forms, `HttpClient` và `toSignal`. Ứng dụng cần cấu hình `provideHttpClient()` khi bootstrap. Đường dẫn API giả định chỉ dùng một tham số `q`.

### 6.1. Component minh họa

```ts
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

type SearchState =
  | { kind: 'loading'; products: readonly Product[]; message: null }
  | { kind: 'loaded'; products: readonly Product[]; message: null }
  | { kind: 'error'; products: readonly Product[]; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Tìm sản phẩm
      <input [formControl]="keyword" placeholder="Nhập tên sản phẩm" />
    </label>

    @if (state().kind === 'loading') {
      <p>Đang tìm sản phẩm...</p>
    }
    @if (state().kind === 'error') {
      <p role="alert">{{ state().message }}</p>
    }
    @if (state().kind === 'loaded') {
      <ul>
        @for (product of state().products; track product.id) {
          <li>{{ product.name }}</li>
        } @empty {
          <li>Không có sản phẩm phù hợp.</li>
        }
      </ul>
    }
  `
})
export class ProductSearchComponent {
  private readonly cache = inject(ProductQueryCache);

  readonly keyword = new FormControl('', { nonNullable: true });

  private readonly searchState$ = this.keyword.valueChanges.pipe(
    startWith(this.keyword.value),
    map(value => value.trim()),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(query =>
      this.cache.get(query).pipe(
        map((products): SearchState => ({
          kind: 'loaded',
          products,
          message: null
        })),
        startWith({
          kind: 'loading',
          products: [],
          message: null
        } as SearchState),
        catchError(() => of<SearchState>({
          kind: 'error',
          products: [],
          message: 'Không tải được sản phẩm.'
        }))
      )
    )
  );

  readonly state = toSignal(this.searchState$, {
    initialValue: {
      kind: 'loading',
      products: [],
      message: null
    } as SearchState
  });
}
```

### 6.2. Luồng hoạt động

| Tình huống | `switchMap` | Cache theo khóa | Trạng thái hiển thị |
| --- | --- | --- | --- |
| Nhập `angular` lần đầu | Chọn request theo `angular` | Tạo entry mới | `loading → loaded` |
| Hai component cùng hỏi `angular` | Mỗi component có subscriber | Trả **cùng Observable entry** | Cùng nhận một response khi đồng thời |
| Nhập `rxjs` | Hủy subscription truy vấn cũ | Tạo hoặc tìm entry `rxjs` | Chuyển sang kết quả `rxjs` |
| Quay lại `angular` trong TTL | Đổi sang truy vấn mới nhất | Tái sử dụng entry `angular` | Có thể nhận replay ngay |
| HTTP trả `[]` | Request thành công | Cache mảng rỗng hợp lệ | `loaded` với trạng thái rỗng |
| HTTP lỗi | Inner phát lỗi | Không đánh tráo thành `[]` trong cache | `error`; lần thao tác sau vẫn hoạt động |
| Component bị hủy | Subscription ngoài dừng | Cache entry có thể còn trong service | Không cập nhật màn hình cũ |

**Điểm cần lưu ý về debounce:** `switchMap` chỉ hủy request của truy vấn cũ **khi từ khóa mới đi qua `debounceTime(300)`**. Trong 300 ms chờ, một response cũ vẫn có thể đến. Cache không tự giải quyết tình huống đó; nếu sản phẩm yêu cầu dữ liệu cũ mất hiệu lực ngay khi người dùng gõ, phải thêm trạng thái/luồng hủy tại ranh giới input thô.

### 6.3. `toSignal` có phải cache theo khóa không?

Không. `toSignal` biến emission từ **một Observable** thành giá trị Signal hiện tại và quản lý subscription theo injection context. Nó không tự tạo `Map<query, response>`.

`computed` cũng chỉ dẫn xuất giá trị từ Signals đã có; nó không biến các tham số HTTP thành các entry cache tự động. Nếu danh sách sản phẩm đã được tải một lần và lọc hoàn toàn ở client, `computed` có thể đủ cho phần lọc mà không cần cache nhiều request:

```ts
import { computed, signal } from '@angular/core';

const products = signal<readonly Product[]>([]);
const term = signal('');

const visibleProducts = computed(() => {
  const normalized = term().trim().toLowerCase();
  return products().filter(item =>
    item.name.toLowerCase().includes(normalized)
  );
});
```

Nếu mỗi query phải gọi server, hãy tách **nguồn tham số** (Signal/FormControl) khỏi **cache của phản hồi** (service) và **trạng thái hiển thị** (Signal/NgRx selector).

## 7. Làm mới, vô hiệu hóa và dữ liệu lỗi thời

### 7.1. Invalidate chỉ thay đổi tra cứu tương lai

```ts
cache.invalidate('angular');

const refreshed$ = cache.get('angular');
// Nếu có subscriber, sẽ tạo HTTP mới vì entry cũ đã bị bỏ khỏi Map.
```

`invalidate` **không tự đẩy dữ liệu mới đến những subscriber đã nhận giá trị từ Observable cũ**. Nếu component đang hiển thị một kết quả thành công và không có sự kiện mới trong luồng tìm kiếm, UI sẽ giữ kết quả đó cho đến khi có một emission mới.

Để nút **Tải lại** làm việc đầy đủ, cần kết hợp hai hành động:

1. Vô hiệu hóa đúng entry hoặc nhóm entry liên quan.
2. Kích hoạt một **subscription/query mới** cho khóa đang hiển thị.

Chẳng hạn một facade có thể phát sự kiện làm mới bằng `Subject<void>` hoặc một action NgRx và dùng `switchMap` để gọi `cache.get(currentQuery)` lại. `Subject` phù hợp cho **sự kiện tải lại**, không phải cho một bản sao dữ liệu đã có thể dẫn xuất.

### 7.2. Sau mutation phải invalidate những khóa bị ảnh hưởng

Giả sử một thao tác `POST /api/products` thêm sản phẩm mới thành công. Những cache danh sách sản phẩm có thể trở nên lỗi thời. Nếu không biết chính xác khóa nào bị ảnh hưởng, cách đơn giản nhưng tốn kém là gọi `cache.clear()`. Nếu biết tập khóa, có thể invalidate có chọn lọc.

Lưu ý một bản ghi mới có thể xuất hiện trong **nhiều trang, danh mục hoặc bộ lọc**; chỉ xóa entry theo ID sản phẩm không đủ nếu API cache danh sách theo truy vấn. Đây là lý do cache của các hệ thống phức tạp cần mô hình dependency/tag hoặc chiến lược invalidation riêng.

### 7.3. TTL là chính sách về độ mới, không phải độ đúng tuyệt đối

Khi TTL là 60 giây, dữ liệu có thể thay đổi ở backend ngay sau khi entry được tạo. Người dùng vẫn có thể xem dữ liệu cũ **trong khi entry chưa hết TTL**.

Các cách xử lý:

- **TTL ngắn hơn** nếu dữ liệu thay đổi thường xuyên nhưng chi phí refetch chấp nhận được.
- **Invalidate theo sự kiện nghiệp vụ** sau khi có mutation thành công.
- **Manual refresh** khi người dùng cần cập nhật rõ ràng.
- **Stale-while-revalidate** nếu UI được phép hiển thị bản cũ trong khi tải bản mới, đồng thời phải có thông tin `stale/loading` minh bạch.
- **HTTP conditional request** với `ETag`/`If-None-Match` hoặc các header cache do server cung cấp khi muốn phối hợp trình duyệt và backend.

`shareReplay` chỉ trả lại thứ đã từng được phát; nó không biết dữ liệu backend đã đổi. Một cache hữu ích phải có **quy tắc chấp nhận độ cũ** gắn với nghiệp vụ.

### 7.4. Race khi invalidation trùng với request đang chạy

Nếu `cache.invalidate(key)` xảy ra trong lúc request cũ vẫn đang chờ, việc xóa entry khỏi Map **không xóa subscription cũ**. Một subscriber cũ có thể vẫn nhận phản hồi, trong khi subscriber mới nhận kết quả từ request mới.

Nếu UI chỉ được hiển thị dữ liệu mới nhất, cần chính sách phiên bản hóa, `switchMap` hoặc kiểm tra request ID để phản hồi cũ không ghi đè trạng thái mới. Bản cache `Map` minh họa tránh việc **request cũ tự ghi lại entry vào Map**, nhưng không bảo đảm mọi consumer đang giữ Observable cũ đều tự dừng.

## 8. Phạm vi cache: quyền truy cập, bộ nhớ và SSR

Một cache có thể hoạt động hoàn hảo về mặt kỹ thuật nhưng sai về mặt phân quyền nếu dùng chung entry cho những yêu cầu có danh tính khác nhau.

### 8.1. Khóa phải bao gồm phạm vi người dùng khi dữ liệu riêng tư

Đối với dữ liệu đơn hàng hoặc hồ sơ, ví dụ khóa chỉ `'angular'` là không đủ nếu kết quả phụ thuộc vào người dùng. Khóa cần dựa trên một tập tham số chính xác hơn, chẳng hạn:

```ts
interface ProductCacheKey {
  tenantId: string;
  userId: string;
  locale: string;
  query: string;
  page: number;
}

function keyOf(k: ProductCacheKey): string {
  return JSON.stringify([
    k.tenantId,
    k.userId,
    k.locale,
    k.query.trim().toLowerCase(),
    k.page
  ]);
}
```

Chuỗi khóa này chỉ là một ví dụ; dữ liệu nhạy cảm không nên được logging không cần thiết. Thông tin phân quyền phải do backend xác thực, không được tin vào việc client tạo đúng key. Ngoài key, nên **xóa cache khi đăng xuất/đổi tài khoản** và cân nhắc scope service theo phiên đăng nhập.

### 8.2. `providedIn: 'root'` là quyết định về phạm vi sống

Một service `providedIn: 'root'` thường sống theo injector gốc của ứng dụng, lâu hơn một component. Điều này giúp các component cùng tái sử dụng cache, nhưng cũng khiến Map tồn tại khi người dùng điều hướng qua nhiều trang.

Nếu cache chỉ phục vụ một màn hình, cung cấp service ở phạm vi component hoặc route có thể phù hợp hơn. Với SSR/prerender, cần đặc biệt tránh lưu dữ liệu riêng tư vào **biến module/global** hay singleton có thể được dùng chung giữa các request người dùng; phạm vi injector và cấu hình chạy server phải được xác định rõ.

### 8.3. Giới hạn memory và đối tượng được giữ

`ReplaySubject` hoặc `shareReplay` có thể giữ tham chiếu tới một mảng lớn. Nếu có hàng nghìn khóa, ngay cả `bufferSize: 1` vẫn có nghĩa **một mảng lớn cho mỗi entry**, không phải toàn cache chỉ giữ một mảng.

Vì vậy một cache production nên cân nhắc:

- Giới hạn số entry và tổng kích thước dữ liệu ước tính.
- TTL và eviction theo truy cập, tránh giữ dữ liệu không còn sử dụng.
- Tránh cache những response chứa token/secrets hoặc dữ liệu rất nhạy cảm nếu không có nhu cầu rõ ràng.
- Đo hit/miss, lượng HTTP thực gửi, thời gian response và mức sử dụng bộ nhớ.
- Không dùng `shareReplay({ refCount: false })` vô điều kiện trên luồng vô hạn.

## 9. NgRx và các tầng cache khác

Nếu ứng dụng đã dùng **NgRx Store**, trạng thái sản phẩm có thể được lưu theo ID bằng entity state, còn các bộ lọc/danh sách kết quả được dẫn xuất qua selector. Nhưng **selector không mặc định là cache HTTP theo khóa**: memoization của selector chỉ ghi nhớ đầu vào/đầu ra của phép tính thuần; nó không tự có chính sách tải, TTL, stale hay invalidation dữ liệu backend.

Một thiết kế NgRx có thể dùng:

- **Action** `productsRequested({ query })`: sự kiện yêu cầu theo key.
- **Effect**: tra cache theo key hoặc điều phối HTTP với `switchMap`/`mergeMap` theo chính sách.
- **Reducer**: cập nhật state theo key/ID và trạng thái `loading/loaded/error`.
- **Selector**: lấy đúng dữ liệu theo key đang được chọn, dẫn xuất thông tin hiển thị.

Nếu một effect load nhiều query song song, cần tránh mọi response cũ bị gán nhầm vào danh sách hiện tại: gắn **query key** vào action thành công hoặc state. `switchMap` chỉ theo query mới nhất phù hợp với một màn hình tìm kiếm; nhiều tác vụ tải dữ liệu độc lập có thể cần `mergeMap` với chính sách concurrency phù hợp.

Đừng tạo `Subject` chỉ để sao chép kết quả selector sang một service khác. Và đừng nhân bản `ProductQueryCache` bên cạnh một store đã có chính sách cache tương đương nếu hai tầng không có trách nhiệm rõ ràng; hai cache độc lập dễ không nhất quán khi invalidation.

### 9.1. HTTP cache không phải RxJS cache

Trình duyệt và server có thể áp dụng `Cache-Control`, `ETag`, `Last-Modified` hoặc `Vary`. HTTP caching có những quy tắc riêng về URL, method, header, xác thực và khả năng tái sử dụng response. Một RxJS service `Map` chỉ hoạt động trong bộ nhớ JavaScript và không tự tuân thủ tất cả các quy tắc HTTP.

Khi cần độ mới, hiệu năng và kiểm soát quyền truy cập ở cấp hệ thống, phối hợp với **caching headers/backend** thường quan trọng hơn việc đặt `shareReplay` lên mọi HTTP Observable.

## 10. Kiểm thử chia sẻ nguồn và cache theo khóa

### 10.1. Phát lại một giá trị từ cùng Observable

Kiểm thử dưới đây dùng `defer` để đếm số lần nguồn cold được subscribe:

```ts
import { defer, of, shareReplay } from 'rxjs';

describe('shareReplay', () => {
  it('phát lại giá trị của cùng Observable đã complete', () => {
    let subscriptions = 0;

    const shared$ = defer(() => {
      subscriptions++;
      return of({ count: 42 });
    }).pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );

    const valuesA: number[] = [];
    const valuesB: number[] = [];

    shared$.subscribe(result => valuesA.push(result.count));
    shared$.subscribe(result => valuesB.push(result.count));

    expect(valuesA).toEqual([42]);
    expect(valuesB).toEqual([42]);
    expect(subscriptions).toBe(1);
  });
});
```

Test khẳng định **replay của cùng Observable**, chưa chứng minh tồn tại cache có khóa.

### 10.2. Angular HTTP testing: cùng key chỉ một request

Ví dụ kiểm thử service `ProductQueryCache` ở mục 4:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

describe('ProductQueryCache', () => {
  let cache: ProductQueryCache;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ProductQueryCache,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    cache = TestBed.inject(ProductQueryCache);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    cache.clear();
    httpMock.verify({ ignoreCancelled: true });
  });

  it('gộp request đồng thời và replay dữ liệu cho cùng key', () => {
    const first$ = cache.get(' Angular ');
    const second$ = cache.get('angular');

    expect(first$).toBe(second$);

    const a: (readonly Product[])[] = [];
    const b: (readonly Product[])[] = [];

    const subA = first$.subscribe(items => a.push(items));
    const subB = second$.subscribe(items => b.push(items));

    const req = httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'angular'
    );

    req.flush([
      { id: 'p1', name: 'Angular', category: 'course' }
    ]);

    expect(a[0].map(item => item.id)).toEqual(['p1']);
    expect(b[0].map(item => item.id)).toEqual(['p1']);

    const late: (readonly Product[])[] = [];
    const subLate = cache.get('angular').subscribe(items => late.push(items));

    expect(late[0].map(item => item.id)).toEqual(['p1']);
    httpMock.expectNone('/api/products'); // Không gửi thêm HTTP.

    subA.unsubscribe();
    subB.unsubscribe();
    subLate.unsubscribe();
  });
});
```

### 10.3. Test hai key phải có hai entry

```ts
it('không trộn kết quả của hai truy vấn', () => {
  const angular: string[] = [];
  const rxjs: string[] = [];

  const a = cache.get('angular').subscribe(items =>
    angular.push(items.map(item => item.name).join(','))
  );
  const b = cache.get('rxjs').subscribe(items =>
    rxjs.push(items.map(item => item.name).join(','))
  );

  httpMock.expectOne(req => req.params.get('q') === 'rxjs').flush([
    { id: 'r', name: 'RxJS', category: 'course' }
  ]);
  httpMock.expectOne(req => req.params.get('q') === 'angular').flush([
    { id: 'a', name: 'Angular', category: 'course' }
  ]);

  expect(angular).toEqual(['Angular']);
  expect(rxjs).toEqual(['RxJS']);

  a.unsubscribe();
  b.unsubscribe();
});
```

Thứ tự `flush` được đảo lại có chủ ý: test bảo đảm **response nào thuộc key nào**, không phụ thuộc vào request nào xong trước.

### 10.4. Test invalidation làm request sau dùng nguồn mới

```ts
it('không tái sử dụng entry sau khi invalidate', () => {
  const first: string[] = [];
  const subA = cache.get('angular').subscribe(items =>
    first.push(items[0]?.name ?? '')
  );

  httpMock.expectOne('/api/products?q=angular').flush([
    { id: 'a', name: 'Bản cũ', category: 'course' }
  ]);

  cache.invalidate('angular');

  const second: string[] = [];
  const subB = cache.get('angular').subscribe(items =>
    second.push(items[0]?.name ?? '')
  );

  httpMock.expectOne('/api/products?q=angular').flush([
    { id: 'a', name: 'Bản mới', category: 'course' }
  ]);

  expect(first).toEqual(['Bản cũ']);
  expect(second).toEqual(['Bản mới']);

  subA.unsubscribe();
  subB.unsubscribe();
});
```

Test mô tả đúng phạm vi của invalidation: consumer cũ đã nhận dữ liệu cũ **không được tự động cập nhật**, còn lần `get` mới sau invalidate khởi tạo HTTP mới.

### 10.5. Test `refCount` và hủy request chưa hoàn tất

```ts
it('hủy HTTP còn chờ khi không còn subscriber', () => {
  const shared$ = cache.get('angular');

  const subA = shared$.subscribe();
  const subB = shared$.subscribe();

  const req = httpMock.expectOne('/api/products?q=angular');

  subA.unsubscribe();
  expect(req.cancelled).toBeFalse(); // B vẫn còn nghe.

  subB.unsubscribe();
  expect(req.cancelled).toBeTrue();  // refCount giảm về 0.
});
```

Test chứng minh request phía **client/testing backend** được hủy. Server ngoài đời có thể đã xử lý công việc; unsubscribe không bảo đảm rollback.

### 10.6. Ma trận kiểm thử thiết kế cache

| Tình huống | Điều cần khẳng định |
| --- | --- |
| Hai subscriber đồng thời cùng entry | Một HTTP request |
| Subscriber tới sau khi HTTP đã complete | Nhận replay từ entry còn hợp lệ |
| Hai khóa khác nhau | Response thuộc đúng key, có thể có hai HTTP |
| Cùng key khác chữ hoa/khoảng trắng | Nếu normalization cho phép, tái sử dụng cùng entry |
| HTTP trả `[]` | Có thể cache mảng rỗng thành công |
| HTTP lỗi | UI nhận lỗi đúng; không cache nhầm thành `[]` |
| `invalidate(key)` | Lần `get(key)` mới tạo entry mới |
| Cache hết TTL | Lần `get(key)` sau hạn không dùng entry cũ |
| Cache vượt giới hạn | Entry bị eviction theo chính sách |
| Tất cả subscriber rời trước HTTP complete | Với `refCount: true`, request có thể bị hủy |
| Đổi từ khóa nhanh | `switchMap` không cho response lỗi thời ghi đè trạng thái còn hiệu lực |
| Đăng xuất/đổi tài khoản | Cache dữ liệu riêng tư được loại bỏ hoặc scope theo danh tính |

**Lưu ý kỹ thuật:** trong các test trên, những `it(...)` sau test đầu tiên được hiểu nằm trong cùng `describe('ProductQueryCache', ...)` và dùng chung `beforeEach`. Khi tách thành file test riêng, nhập đầy đủ những kiểu và service được sử dụng.

Để test TTL ổn định, thay đồng hồ thật bằng một nguồn thời gian kiểm soát được hoặc mock `Date.now()`. Không dùng `setTimeout` thật để đợi 60 giây trong unit test.

## 11. Những sai lầm thường gặp

1. **Đặt `shareReplay(1)` ngay trong một method tạo HTTP Observable mới ở mỗi lần gọi.** Nó chia sẻ subscriber của từng lần gọi, không tự chia sẻ giữa các lần gọi độc lập.
2. **Xem replay một giá trị của luồng tìm kiếm là cache cho mọi từ khóa.** Một buffer cuối không có bảng key → entry.
3. **Cho rằng `windowTime` tự refetch.** Đây là thời gian lưu emission trong replay buffer, không phải TTL tra cứu HTTP.
4. **Quên chính sách `refCount`.** Với nguồn sống dài, `refCount: false` có thể giữ subscription hoạt động ngoài ý muốn.
5. **Dùng `catchError(() => of([]))` trước `shareReplay` và gọi đó là cache hợp lệ.** Điều này có thể lưu lỗi mạng như một kết quả rỗng thành công.
6. **Không tách key theo tham số/người dùng/tenant.** Dữ liệu cũ hoặc dữ liệu riêng tư có thể bị trả cho đối tượng không phù hợp.
7. **Không có TTL, invalidation hoặc giới hạn bộ nhớ.** Map và các replay buffer có thể giữ dữ liệu lỗi thời và ngày càng phình to.
8. **Nghĩ `cache.delete(key)` sẽ hủy request cũ hoặc cập nhật mọi view.** Nó chỉ xóa entry khỏi tra cứu cache, không tự can thiệp subscription mà consumer đang giữ.
9. **Tạo nhiều subscription HTTP để phục vụ hai template binding.** Dùng một nguồn chia sẻ hoặc một Signal chung theo phạm vi sở hữu.
10. **Dùng cache RxJS thay cho quy tắc server.** Cache client không thay thế `Cache-Control`, xác thực backend và hợp đồng nhất quán dữ liệu.

## 12. Bài tập thực hành

Xây dựng một trang **tra cứu khóa học** trong Angular. API giả định:

```text
GET /api/courses?q=<keyword>&level=<level>&page=<page>
→ Course[]
```

Có ba màn hình có thể đồng thời cần một truy vấn. Người dùng có thể đổi từ khóa, level hoặc page; dữ liệu công khai được phép xem lại trong **90 giây**. Cache chỉ được giữ tối đa **50 khóa**, có nút **Làm mới**, và khi tạo khóa học mới thành công phải vô hiệu hóa những danh sách liên quan.

### Đề bài

1. Phân biệt ba vấn đề: **multicast một request**, **replay cho subscriber đến sau**, **cache theo khóa `(q, level, page)`**.
2. Thiết kế hàm tạo key có chuẩn hóa từ khóa; chỉ ra rủi ro khi bỏ qua `level` hoặc `page` khỏi key.
3. Viết `CourseQueryCache` với `Map<string, CacheEntry>`, `shareReplay({ bufferSize: 1, refCount: true })`, TTL 90 giây và giới hạn 50 entry.
4. Dùng `FormControl.valueChanges` hoặc Signals cho bộ lọc, `switchMap` khi truy vấn mới có hiệu lực, rồi `toSignal` đưa trạng thái `loading/loaded/error` lên template.
5. Thêm nút **Làm mới** sao cho nó vừa invalidate entry theo khóa hiện tại vừa kích hoạt lần tải mới; giải thích vì sao `invalidate` một mình không cập nhật mọi subscriber cũ.
6. Kiểm thử hai component cùng subscribe vào một key chỉ tạo một HTTP, subscriber đến muộn nhận replay, hai key khác nhau không bị trộn, cùng key sau invalidate tạo HTTP mới.
7. Giải thích cách quản lý cache khi người dùng đổi tài khoản hoặc dữ liệu trở thành riêng tư; so sánh service cache với NgRx entity state và selector.

### Gợi ý tự đối chiếu

Một phương thức `get(q, level, page)` có thể tạo key chuẩn hóa bằng tuple hoặc một chuỗi mã hóa ổn định. `Map` trả cùng Observable cho những lời gọi có cùng key trong TTL; `shareReplay` gộp các subscription và phát lại thành công từ **entry đó**. `switchMap` điều phối request theo truy vấn hiện tại; cache không tự hủy response lỗi thời ở những component đang giữ Observable cũ. `invalidate` chỉ thay tra cứu tương lai, nên nút refresh còn phải phát tín hiệu tạo lại subscription. TTL và giới hạn bộ nhớ không được giao phó cho `shareReplay` một mình.

## Ghi nhớ

- **`share`** giúp multicast một nguồn; **`shareReplay`** bổ sung khả năng phát lại các emission từ **cùng Observable**.
- **Replay không đồng nghĩa cache theo khóa.** Muốn cache nhiều query phải có định danh key, entry, TTL, invalidation và giới hạn lưu trữ.
- **`refCount` và `windowTime` không tự tạo một cache hoàn chỉnh.** Phân biệt vòng đời subscription, tuổi emission và tuổi entry.
- **`switchMap` kiểm soát yêu cầu còn hiệu lực**, còn cache theo khóa quyết định tái sử dụng response; hai trách nhiệm cần phối hợp nhưng không thay thế nhau.
- **Signals và NgRx** biểu diễn trạng thái và giá trị dẫn xuất; chúng không tự cấp chính sách cache HTTP theo khóa chỉ vì giữ được giá trị cuối.
- **Kiểm thử cả dữ liệu lẫn số request:** cùng key phải được chia sẻ khi hợp lệ, key khác phải tách biệt, invalidate/TTL phải làm mới đúng, và không được rò rỉ dữ liệu giữa các phạm vi người dùng.
