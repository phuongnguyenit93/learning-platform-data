# Phân biệt Subject với Observable được chia sẻ qua operator

Trong Angular, hai component cùng đọc danh sách tin cho thuê có thể vô tình tạo hai HTTP request nếu mỗi component đăng ký vào cùng một **Observable lạnh**. Để dùng chung kết quả, ta có thể dùng `Subject`, hoặc biến luồng gốc thành một **Observable được chia sẻ** bằng `share()`/`shareReplay()`. Hai cách đều có thể phát cùng giá trị cho nhiều người đăng ký, nhưng khác nhau về **ai tạo dữ liệu, thời điểm kết nối nguồn, cách hủy kết nối và việc phát lại giá trị cũ**.

Bài học nằm trong chương **Subject và multicast** của module **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu của module là tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp luồng đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Riêng bài này tập trung trả lời một câu hỏi thiết kế: **khi nào cần chủ động phát sự kiện bằng `Subject`, và khi nào chỉ cần chia sẻ một nguồn Observable đã có bằng operator?**

Các ví dụ dùng TypeScript bật `strict`, RxJS 7 và API Angular phổ biến. Khi ghép mã vào ứng dụng, cần cung cấp `HttpClient` và các thành phần Angular được sử dụng theo cấu hình thực tế của dự án.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vì sao subscribe nhiều lần vào Observable lạnh thường tạo nhiều lần thực thi nguồn.
2. Phân biệt `Subject` như một nguồn sự kiện có thể gọi `next()` với `source$.pipe(share())` như một luồng chỉ đọc chia sẻ một kết nối tới nguồn.
3. Dự đoán giá trị subscriber đến muộn nhận được ở `Subject`, `BehaviorSubject`, `ReplaySubject`, `share()` và `shareReplay()`.
4. Chọn cấu hình `refCount` và chính sách phát lại phù hợp với HTTP, sự kiện UI và luồng dài hạn.
5. Thiết kế facade Angular trong đó `Subject` chỉ nhận lệnh tải lại, còn `switchMap` và `shareReplay` điều phối một luồng HTTP dùng chung.
6. Kiểm thử số lần subscribe vào nguồn, khả năng phát lại và hành vi khi người đăng ký rời đi.

## 2. Trước hết: nguồn Observable lạnh và nhiều subscription

**Subscription** là hành động kết nối người quan sát với một Observable. Với nhiều Observable lạnh (*cold*), mỗi lần `subscribe()` sẽ chạy lại logic tạo dữ liệu. `HttpClient.get()` của Angular là ví dụ điển hình: không gửi request chỉ vì tạo Observable; request bắt đầu khi có subscription, và mỗi subscription độc lập thường khởi tạo một request riêng.

```ts
import { defer, of } from 'rxjs';

let executions = 0;

const cold$ = defer(() => {
  executions++;
  console.log('Thực thi nguồn:', executions);
  return of('Xin chào');
});

cold$.subscribe(value => console.log('A:', value));
cold$.subscribe(value => console.log('B:', value));

console.log(executions); // 2.
```

Mỗi subscriber nhận giá trị nhưng không chia sẻ cùng lần thực thi `defer`. Với nguồn HTTP:

```ts
const listings$ = http.get<readonly Listing[]>('/api/listings');

listings$.subscribe(items => console.log('Component A', items.length));
listings$.subscribe(items => console.log('Component B', items.length));
```

Trong tình huống thông thường, ví dụ trên tạo hai subscription HTTP độc lập. Điều đó có thể tốn băng thông, làm tăng số lần gọi máy chủ và khiến hai component nhận snapshot khác nhau tại hai thời điểm.

**Lưu ý:** không phải mọi Observable đều lạnh. `fromEvent()` theo dõi một nguồn sự kiện tồn tại bên ngoài, còn Observable từ `Subject` chia sẻ sự kiện đang được đẩy tới. Quan trọng hơn, không nên đồng nhất *Observable* với *cold*, hoặc đồng nhất mọi thứ *hot* với `Subject`: **hot/cold mô tả quan hệ giữa nguồn phát và subscription; `Subject`/`share` mô tả các cách tổ chức nguồn và fan-out**.

## 3. `Subject` là Observable đồng thời là Observer

`Subject<T>` vừa cho phép `subscribe()` để nhận giá trị, vừa cho phép `next(value)`, `error(error)` và `complete()` để **phát thông báo chủ động**. Một lần gọi `next()` được phát tới các subscriber đang đăng ký tại thời điểm đó. Một `Subject` thông thường **không lưu giá trị gần nhất** để phát lại cho subscriber đến sau.

```ts
import { Subject } from 'rxjs';

const selection$ = new Subject<string>();
const seenByA: string[] = [];
const seenByB: string[] = [];

selection$.next('L-0');               // Chưa có subscriber: giá trị bị lỡ.

const subA = selection$.subscribe(id => seenByA.push(id));
selection$.next('L-1');               // Chỉ A nhận.

const subB = selection$.subscribe(id => seenByB.push(id));
selection$.next('L-2');               // A và B cùng nhận.

console.log(seenByA); // ['L-1', 'L-2'].
console.log(seenByB); // ['L-2'].

subA.unsubscribe();
subB.unsubscribe();
selection$.complete();
```

Đối tượng `selection$` là **điểm phát sự kiện**: nơi gọi `next()` quyết định khi nào có dữ liệu. Nó không cần upstream Observable để hoạt động, cũng không tự gọi API. Đây là đặc trưng thích hợp cho hành động từ giao diện, sự kiện liên kết giữa các phần của một chức năng, hoặc tín hiệu yêu cầu tải lại.

Để giới hạn nơi có quyền phát sự kiện, hãy giữ `Subject` ở chế độ `private` và chỉ công khai một Observable hoặc phương thức có ý nghĩa nghiệp vụ:

```ts
class SelectionService {
  private readonly selectedIdSubject = new Subject<string>();
  readonly selectedId$ = this.selectedIdSubject.asObservable();

  select(id: string): void {
    this.selectedIdSubject.next(id);
  }
}
```

`asObservable()` giấu phương thức `next()` khỏi mã tiêu thụ; **nó không tạo bộ đệm, không biến Subject thành nguồn lạnh và không tự thêm logic chia sẻ**. Người đăng ký sau vẫn không nhận sự kiện trước đó.

## 4. `share()`: biến một nguồn có sẵn thành luồng multicast

Khác với Subject được gọi `next()` thủ công, `share()` nằm trong một pipeline để **cho nhiều subscriber dùng chung một subscription tới upstream trong cùng khoảng thời gian hoạt động**. Trong RxJS 7, `share()` mặc định dùng một Subject làm cầu nối nội bộ, tự subscribe vào nguồn khi có người đăng ký đầu tiên và tự ngắt kết nối khi không còn người đăng ký.

```ts
import { interval, share, take } from 'rxjs';

const sharedTicks$ = interval(1000).pipe(
  take(3),
  share(),
);

const a = sharedTicks$.subscribe(value => console.log('A', value));

// Nếu B đăng ký trong lúc A vẫn đang theo dõi nguồn,
// B nhận những tick từ thời điểm B bắt đầu, không nhận tick cũ.
const b = sharedTicks$.subscribe(value => console.log('B', value));

// Khi ví dụ hoàn tất, các subscription tự kết thúc.
// Có thể gọi a.unsubscribe() / b.unsubscribe() để ngừng sớm.
```

Không gọi `sharedTicks$.next(...)` vì luồng do `share()` trả ra là một `Observable`, không phải cổng phát sự kiện. Nguồn `interval` mới là nơi tạo dữ liệu.

Điểm dễ nhầm: `share()` **không bảo đảm chỉ thực thi nguồn đúng một lần trong suốt vòng đời ứng dụng**. Mặc định nó khởi động lại kết nối sau khi nguồn hoàn tất, gặp lỗi hoặc số subscriber giảm về 0; subscriber mới sau một lần hoàn tất có thể làm nguồn chạy lại.

Ví dụ nguồn hoàn tất đồng bộ cho thấy sự khác biệt:

```ts
import { defer, of, share } from 'rxjs';

let calls = 0;
const shared$ = defer(() => {
  calls++;
  return of('ready');
}).pipe(share());

shared$.subscribe(); // Nguồn hoàn tất ngay.
shared$.subscribe(); // Lần sau kích hoạt nguồn mới.

console.log(calls); // 2.
```

Ví dụ này không phủ nhận multicasting: `share()` chia sẻ **những subscription chồng lấn**, còn hai lần subscribe trên diễn ra tuần tự sau khi upstream đã hoàn tất.

Trong thuật ngữ RxJS, `share` tạo kết nối có tham chiếu người dùng (*reference-counted*). Các tùy chọn `connector`, `resetOnError`, `resetOnComplete`, `resetOnRefCountZero` cho phép điều chỉnh cách kết nối/đặt lại; ví dụ:

```ts
import { interval, Subject, share } from 'rxjs';

const source$ = interval(1000);

const explicitlyShared$ = source$.pipe(
  share({
    connector: () => new Subject<number>(),
    resetOnError: true,
    resetOnComplete: true,
    resetOnRefCountZero: true,
  }),
);
```

Trong ví dụ này, `source$` có kiểu `Observable<number>`. Những tùy chọn trên tương đương các mặc định thông dụng của `share()` trong RxJS 7. Chỉ chỉnh chính sách reset khi đã xác định rõ yêu cầu kết nối và hành vi với subscriber đến muộn.

## 5. `shareReplay()`: chia sẻ nguồn và phát lại giá trị gần nhất

`shareReplay` cũng chia sẻ một subscription tới upstream trong khi có kết nối, nhưng dùng bộ đệm để **phát lại các giá trị đã lưu cho subscriber đến muộn**. Với `bufferSize: 1`, subscriber mới có thể nhận giá trị gần nhất ngay khi đăng ký.

```ts
import { defer, of, shareReplay } from 'rxjs';

let requests = 0;
const cached$ = defer(() => {
  requests++;
  return of({ total: 7 });
}).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

cached$.subscribe(value => console.log('A', value.total));
cached$.subscribe(value => console.log('B', value.total));

console.log(requests); // 1, vì thành công đã được phát lại sau complete.
```

**Lưu ý quan trọng về hoàn tất:** khi upstream hoàn tất thành công, `shareReplay` mặc định **giữ giá trị đã cache và thông báo hoàn tất** cho các subscriber đến sau; `refCount: true` không tự làm hết hạn bản cache đã hoàn tất. Ngược lại, lỗi từ upstream theo cơ chế mặc định sẽ khiến kết nối có thể được tạo lại ở lần subscribe sau; nếu trước đó đã biến lỗi thành một giá trị `failure` bằng `catchError`, **giá trị `failure` ấy có thể bị cache như mọi giá trị thành công về mặt Observable**.

`refCount` xử lý việc ngắt kết nối khi **upstream còn sống**:

- `refCount: true`: khi số subscriber về 0 trước lúc nguồn hoàn tất, hủy subscription upstream; với `HttpClient`, việc hủy có thể hủy request chưa xong ở phía client. Lần đăng ký mới có thể chạy lại nguồn.
- `refCount: false` (mặc định nếu không cấu hình): khi tất cả subscriber rời đi, nguồn đang chạy vẫn có thể tiếp tục. Với HTTP hữu hạn, nó có thể hoàn tất và giữ cache; với `interval`/WebSocket hoặc nguồn dài hạn, nó có thể giữ hoạt động không mong muốn.

Một cấu hình thường hữu ích cho dữ liệu HTTP được đọc từ nhiều component là:

```ts
const sharedListings$ = http.get<readonly Listing[]>('/api/listings').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Chỉ một Observable được tạo từ biểu thức trên. Nhiều nơi phải subscribe **vào chính instance `sharedListings$` đó** mới cùng chia sẻ kết nối/cache. Nếu mỗi lần gọi một phương thức lại dựng một `http.get(...).pipe(shareReplay(...))` mới, mỗi lần gọi vẫn có thể tạo một request riêng.

## 6. So sánh trực tiếp: Subject, `share` và `shareReplay`

| Câu hỏi | `Subject<T>` | `source$.pipe(share())` | `source$.pipe(shareReplay({ bufferSize: 1, refCount: true }))` |
|---|---|---|---|
| Ai tạo dữ liệu? | Bên giữ Subject gọi `next()` hoặc chủ động đẩy nguồn vào Subject | Upstream Observable | Upstream Observable |
| Có thể gọi `next()` ở đầu ra? | Có, nếu cầm trực tiếp Subject | Không | Không |
| Khi nào bắt đầu kết nối upstream? | Không có upstream mặc định; nếu tự nối thì phải tự quản lý | Khi có subscriber đầu tiên | Khi có subscriber đầu tiên |
| Subscriber đang cùng theo dõi có chia sẻ một lần chạy nguồn? | Nhận cùng sự kiện đã đẩy vào Subject | Có | Có |
| Subscriber đến muộn có nhận giá trị cũ? | Không | Không | Có, tối đa số lượng/thời gian được cấu hình |
| Khi không còn subscriber? | Subject vẫn tồn tại, nơi phát vẫn có thể gọi `next()` | Mặc định hủy kết nối và đặt lại | Với `refCount: true`, hủy kết nối nếu upstream chưa hoàn tất |
| Sau khi nguồn hoàn tất? | Subject hoàn tất; subscriber muộn không được phát lại dữ liệu cũ | Mặc định lần subscribe mới có thể chạy lại nguồn | Cache thành công và complete có thể được phát lại |
| Vai trò phổ biến | Cổng nhận sự kiện/lệnh | Chia sẻ một luồng sống, không cần replay | Chia sẻ và giữ kết quả/trạng thái gần nhất |

Đây là **phân biệt về cơ chế**, không phải đánh giá cách nào luôn tốt hơn. Nếu nghiệp vụ cần ghi nhận một ý định như “người dùng bấm Tải lại”, Subject là một đầu vào tự nhiên. Nếu đã có luồng HTTP, luồng selector hoặc nguồn sự kiện cần nhiều nơi tiêu thụ, hãy cân nhắc operator chia sẻ thay vì tạo Subject rồi tự nối nguồn vào nó.

```mermaid
flowchart TB
  A[Người dùng bấm Tải lại] --> B[Subject phát lệnh]
  B --> C[switchMap đến HTTP Observable]
  C --> D[shareReplay: một nguồn, nhiều người đọc]
  D --> E[Component A]
  D --> F[Component B]
  D --> G[Signals / AsyncPipe]
```

Sơ đồ minh họa **vai trò khác nhau**: `Subject` nhận lệnh chủ động, còn `shareReplay` đặt ở đầu ra để mọi người tiêu thụ cùng luồng kết quả.

## 7. Các biến thể Subject có lưu giá trị thì sao?

Ngoài `Subject<T>` thông thường, RxJS cung cấp nhiều biến thể với hành vi cụ thể:

| Loại | Cách phát cho subscriber mới | Dùng khi nào |
|---|---|---|
| `Subject<T>` | Chỉ nhận các giá trị `next` sau thời điểm subscribe | Lệnh, thông báo tức thời không cần giữ lịch sử |
| `BehaviorSubject<T>` | Yêu cầu giá trị ban đầu và phát giá trị hiện tại cho subscriber mới **khi Subject còn hoạt động** | Lưu trạng thái đồng bộ hiện tại; cần một giá trị khởi tạo |
| `ReplaySubject<T>(n)` | Phát lại tối đa `n` giá trị gần nhất (có thể giới hạn thời gian) | Cần người đến muộn biết một phần lịch sử phát |
| `AsyncSubject<T>` | Khi hoàn tất, phát giá trị cuối cùng rồi hoàn tất; nếu không có giá trị thì chỉ hoàn tất | Chờ kết quả cuối cùng của một quá trình hữu hạn |

```ts
import { BehaviorSubject, ReplaySubject } from 'rxjs';

const statusSubject = new BehaviorSubject<'idle' | 'loading'>('idle');
statusSubject.next('loading');
statusSubject.subscribe(status => console.log(status)); // Nhận 'loading' ngay.

const recentErrors = new ReplaySubject<string>(2);
recentErrors.next('E1');
recentErrors.next('E2');
recentErrors.next('E3');
recentErrors.subscribe(code => console.log(code)); // Nhận 'E2', 'E3'.
```

Các biến thể này vẫn là **nơi có thể gọi `next()`**. `shareReplay(1)` thì **không** là `ReplaySubject(1)` công khai: nó là operator tạo Observable chỉ đọc, tự quản lý subscription tới nguồn và việc cache theo cấu hình. Nếu đã có nguồn HTTP cần chia sẻ, lựa chọn `shareReplay` thường gọn hơn việc tạo `ReplaySubject` rồi viết `source$.subscribe(subject)`.

Đừng giả định `BehaviorSubject` sẽ phát lại giá trị cuối cùng cho người đến **sau `complete()`**: subscription muộn sau khi nó hoàn tất chỉ nhận thông báo complete. `ReplaySubject` vẫn có thể phát lại bộ đệm rồi complete. Sự khác biệt này quan trọng khi viết kiểm thử thời điểm đăng ký.

## 8. Ví dụ Angular: hai component cùng đọc một HTTP Observable

Giả sử API trả danh sách tin cho thuê:

```ts
export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
}
```

Một service tạo `Observable` **một lần ở cấp thuộc tính** và chia sẻ instance đó:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay, Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ListingCatalogService {
  private readonly http = inject(HttpClient);

  readonly listings$: Observable<readonly Listing[]> = this.http
    .get<readonly Listing[]>('/api/listings')
    .pipe(shareReplay({ bufferSize: 1, refCount: true }));
}
```

Hai component inject cùng instance `ListingCatalogService` có thể cùng dùng:

```ts
readonly listings$ = inject(ListingCatalogService).listings$;
```

Trong template, `{{ (listings$ | async)?.length ?? 0 }}` là một cách đơn giản để hiển thị số phần tử. `AsyncPipe` tạo subscription khi view được sử dụng và tự hủy theo vòng đời view. Hai view đăng ký chồng lấn sẽ dùng chung HTTP request; subscriber đến sau khi HTTP đã hoàn tất có thể nhận lại danh sách đã cache, không cần gửi request mới.

**Bẫy tạo Observable trong method:**

```ts
// Không chia sẻ giữa hai lần gọi getListings():
getListings(): Observable<readonly Listing[]> {
  return this.http.get<readonly Listing[]>('/api/listings').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Nếu A gọi `getListings()` và B gọi `getListings()` riêng, mỗi lần dựng một chuỗi riêng với bộ cache riêng. Muốn dùng chung, công khai một thuộc tính Observable hoặc quản lý cache theo khóa một cách tường minh trong service.

Một điểm khác cần lưu ý: `HttpClient.get<T>()` khai báo kiểu TypeScript, **không tự xác thực cấu trúc JSON lúc chạy**. Khi dữ liệu API không đáng tin cậy, có thể lấy `unknown` và kiểm tra/parse trước khi đưa vào luồng chia sẻ.

## 9. Ví dụ thực tế: Subject nhận lệnh, switchMap hủy request cũ, shareReplay chia sẻ trạng thái

Màn hình danh sách tin cho thuê có nút “Tải lại”. Khi người dùng bấm liên tiếp, chỉ kết quả của yêu cầu mới nhất còn phù hợp. Đồng thời, cả bộ lọc và danh sách đều cần đọc chung trạng thái tải.

Ta định nghĩa **một nguồn phát lệnh** bằng `Subject<void>` và **một luồng kết quả duy nhất** kiểu union. Không cần gọi `subscribe()` thủ công để nối HTTP sang Subject.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Subject, Observable, catchError, concat, map,
  of, shareReplay, startWith, switchMap,
} from 'rxjs';

type CatalogState =
  | { readonly kind: 'loading' }
  | { readonly kind: 'success'; readonly items: readonly Listing[] }
  | { readonly kind: 'failure'; readonly message: string };

@Injectable({ providedIn: 'root' })
export class CatalogFacade {
  private readonly http = inject(HttpClient);
  private readonly reloadCommands$ = new Subject<void>();

  readonly state$: Observable<CatalogState> = this.reloadCommands$.pipe(
    startWith(void 0), // Khi có subscriber đầu tiên: tải ban đầu.
    switchMap(() => {
      const response$: Observable<CatalogState> = this.http
        .get<readonly Listing[]>('/api/listings')
        .pipe(
          map((items): CatalogState => ({ kind: 'success', items })),
          catchError(() => of<CatalogState>({
            kind: 'failure',
            message: 'Không thể tải danh sách. Hãy thử lại.',
          })),
        );

      return concat(
        of<CatalogState>({ kind: 'loading' }),
        response$,
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  reload(): void {
    this.reloadCommands$.next();
  }
}
```

Luồng hoạt động theo trình tự:

1. **Người đầu tiên đăng ký `state$`:** `shareReplay` kết nối vào upstream; `startWith` kích hoạt tải ban đầu, rồi phát `loading` và chờ HTTP.
2. **Component thứ hai đăng ký lúc đang tải:** nhận ngay `loading` từ bộ đệm và dùng chung HTTP đang hoạt động; không có thêm request chỉ vì component này xuất hiện.
3. **HTTP thành công:** phát `success` có mảng kết quả. Component đăng ký muộn trong khi luồng còn kết nối nhận lại trạng thái mới nhất.
4. **Người dùng gọi `reload()`:** `Subject` phát một lệnh; `switchMap` ngừng theo dõi HTTP cũ nếu còn chờ, phát `loading`, rồi phát `success`/`failure` của request mới.
5. **HTTP lỗi:** `catchError` ở bên trong `switchMap` chuyển lỗi của request thành `failure`; luồng `reloadCommands$` vẫn có thể nhận lệnh mới.
6. **Không còn subscriber:** với `refCount: true`, upstream bị hủy đăng ký; sau đó, một subscriber mới kết nối lại và `startWith` khởi động một lần tải mới.

Ở ví dụ này `reload()` là **lệnh tức thời**. Nếu gọi `reload()` khi không có bất kỳ subscriber nào vào `state$`, lệnh không được giữ lại để phát về sau; khi có subscriber mới, `startWith` vẫn chủ động thực hiện lần tải ban đầu. Đây là một hành vi thiết kế cần hiểu, không phải lỗi của `shareReplay`.

Sơ đồ luồng sự kiện:

```mermaid
sequenceDiagram
  participant A as Component A
  participant B as Component B
  participant S as CatalogFacade
  participant H as HTTP
  A->>S: subscribe(state$)
  S->>H: GET /api/listings (request 1)
  S-->>A: loading
  B->>S: subscribe(state$)
  S-->>B: loading (replay)
  H-->>S: danh sách tin
  S-->>A: success(items)
  S-->>B: success(items)
  A->>S: reload()
  S->>H: GET /api/listings (request 2)
  S-->>A: loading
  S-->>B: loading
```

Nếu muốn phân biệt **đã tải thành công nhưng mảng rỗng** với lỗi HTTP, `CatalogState` đã giải quyết đúng: `success` chứa `items: []`, còn `failure` có `message`. Không thay lỗi bằng `of([])` một cách mặc định vì cách đó dễ che giấu nguyên nhân lỗi khỏi người dùng.

## 10. Khi cache là kết quả mong muốn và khi cache gây dữ liệu cũ

`shareReplay({ bufferSize: 1, refCount: true })` thường rất hữu ích cho HTTP trả về một kết quả rồi hoàn tất. Tuy nhiên, **nó không có TTL hoặc cơ chế tự làm mới theo nghiệp vụ**. Nếu Observable HTTP đã hoàn tất và đang giữ kết quả, người đến muộn có thể tiếp tục nhận snapshot cũ, dù dữ liệu trên máy chủ đã thay đổi.

Hãy chọn chính sách theo tuổi thọ dữ liệu:

| Nhu cầu | Cách tiếp cận | Điểm kiểm soát |
|---|---|---|
| Hai component cùng cần một request đang diễn ra, không cần cache sau đó | `share()` | Chia sẻ khi kết nối cùng lúc; sau complete có thể gọi nguồn lại |
| Hai component cần dùng chung kết quả HTTP đã hoàn tất | `shareReplay({ bufferSize: 1, refCount: true })` | Cache giá trị thành công đã hoàn tất; cần kế hoạch làm mới |
| Dữ liệu được làm mới khi người dùng bấm nút | `Subject` lệnh + `switchMap` + `shareReplay` đầu ra | Tải lại qua luồng có chủ đích; hủy kết quả cũ |
| Dòng sự kiện dài hạn không cần phát lại | `share()` | Tự ngắt khi không còn người nghe; không giữ lịch sử |
| Nguồn dài hạn cần trạng thái hiện tại | Signal/selector/BehaviorSubject hoặc `shareReplay` có vòng đời rõ | Chọn cách lưu trạng thái, giới hạn cache và dọn subscription |

Nếu dùng `shareReplay(1)` hoặc `shareReplay({ bufferSize: 1 })` trên một nguồn phát vô hạn, `refCount` mặc định là `false`: nguồn có thể tiếp tục chạy sau khi tất cả component đã biến mất. Với luồng WebSocket, polling hay `interval`, hãy xem xét `refCount: true`, hoàn tất chủ động hoặc vòng đời kết nối phù hợp. `refCount: true` tự nó cũng không giải quyết việc dữ liệu cache bị cũ sau khi một HTTP đã hoàn tất.

Đối với cache cần hết hạn theo thời gian hoặc theo khóa truy vấn, nên biểu diễn rõ **chính sách làm mới** ở service/store; `windowTime` trong `shareReplay` giới hạn tuổi giá trị **được phát lại**, nhưng không tự động gọi lại upstream chỉ vì giá trị đã hết hạn. Nếu cần làm mới, phải có trigger hoặc cơ chế tái tạo nguồn/cache theo điều kiện đã chọn.

## 11. Vì sao nối Observable vào Subject thủ công dễ gặp lỗi?

Đôi khi thấy mã như sau:

```ts
const relay = new Subject<readonly Listing[]>();
const sourceSubscription = http
  .get<readonly Listing[]>('/api/listings')
  .subscribe(relay);

const visible$ = relay.asObservable();
```

Mã này có thể chuyển giá trị HTTP cho nhiều subscriber, nhưng cũng tạo thêm trách nhiệm:

- HTTP bắt đầu **ngay tại `subscribe(relay)`**, dù chưa có người đăng ký `visible$`; nếu HTTP trả về trước lúc view subscribe, `Subject` thông thường làm người đến muộn bỏ lỡ kết quả.
- Cần quản lý `sourceSubscription` phù hợp với vòng đời; nếu upstream kéo dài, subscription có thể sống lâu hơn những component đang nghe.
- Mọi lỗi/complete từ HTTP đi vào Subject; Subject hoàn tất thì không thể dùng lại chính instance đó cho lần tải tiếp theo.
- Nếu mỗi lần refresh lại tự `source$.subscribe(relay)`, dễ có nhiều nguồn cùng phát vào Subject, gây phản hồi cũ ghi đè phản hồi mới.

Sử dụng `source$.pipe(share())` hoặc `source$.pipe(shareReplay(...))` giải quyết bài toán chia sẻ nguồn mà không cần tự tổ chức cầu nối, trong khi toán tử flatten như `switchMap` thể hiện rõ chính sách hủy request cũ. **Subject vẫn có ích ở vai trò nhận lệnh**; không cần biến mọi kết quả dữ liệu thành một Subject có thể sửa từ nhiều nơi.

## 12. Liên hệ Angular Signals và NgRx

Trong Angular, không phải mọi state dùng chung đều cần `BehaviorSubject`:

- **Signal** thích hợp cho trạng thái đồng bộ hiện tại và dữ liệu dẫn xuất bằng `computed`. Một Signal có thể được nhiều template đọc mà không tạo thêm subscription tới HTTP trên mỗi lần đọc. Nếu chuyển Observable bằng `toSignal`, hãy nhớ `toSignal` subscribe ngay khi được tạo và mặc định gắn với vòng đời injection context.
- **`AsyncPipe`** đăng ký/hủy Observable theo view. Nhiều `AsyncPipe` đọc một Observable lạnh chưa chia sẻ vẫn có thể tạo nhiều thực thi nguồn; operator chia sẻ phải được đặt trên **cùng instance Observable** mà các pipe đang đọc.
- **NgRx Store** là nơi quản lý trạng thái ứng dụng và các chuyển đổi qua action/reducer/selector; những selector từ cùng Store được thiết kế để đọc trạng thái hiện tại. Không cần bọc mọi selector bằng `shareReplay` một cách máy móc. Nếu Effect gọi HTTP và cần hủy truy vấn cũ, `switchMap` ở Effect có thể phù hợp; lựa chọn `concatMap`, `mergeMap`, `exhaustMap` phụ thuộc nghiệp vụ.

Ví dụ một component muốn dùng Signal nhưng facade vẫn phát Observable:

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({ selector: 'app-catalog', template: `...` })
export class CatalogComponent {
  private readonly facade = inject(CatalogFacade);
  private readonly initialState: CatalogState = { kind: 'loading' };

  readonly state = toSignal(this.facade.state$, {
    initialValue: this.initialState,
  });

  reload(): void {
    this.facade.reload();
  }
}
```

Tại đây, `toSignal` tạo subscription tới `facade.state$` ở cấp component. Nếu component khác cũng đọc cùng luồng, `shareReplay` trong facade mới là phần đảm bảo chia sẻ upstream giữa các subscription chồng lấn. Nếu chỉ có một người đọc, thêm `shareReplay` có thể không cần thiết; hãy chọn theo sơ đồ luồng dữ liệu thực tế.

## 13. Kiểm thử hành vi multicast và replay

Không chỉ kiểm tra giá trị, cần kiểm tra **số lần upstream được subscribe**, vì đó chính là lợi ích của chia sẻ nguồn. `TestScheduler` của RxJS cho phép mô phỏng hai subscriber đến ở các thời điểm khác nhau mà không phụ thuộc timer thật.

```ts
import { Subject, share, shareReplay } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('Subject và multicasting', () => {
  it('Subject chỉ phát cho người đang đăng ký', () => {
    const subject = new Subject<number>();
    const a: number[] = [];
    const b: number[] = [];

    subject.next(0);
    const subA = subject.subscribe(value => a.push(value));
    subject.next(1);
    const subB = subject.subscribe(value => b.push(value));
    subject.next(2);

    expect(a).toEqual([1, 2]);
    expect(b).toEqual([2]);
    subA.unsubscribe();
    subB.unsubscribe();
    subject.complete();
  });

  it('share chỉ subscribe upstream một lần khi hai subscription chồng lấn', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
      const source = cold('----x|', { x: 1 });
      const shared = source.pipe(share());

      expectObservable(shared).toBe('----x|', { x: 1 });
      expectObservable(shared, '--^------!').toBe('----x|', { x: 1 });
      expectSubscriptions(source.subscriptions).toBe('^----!');
    });
  });

  it('shareReplay(1) phát cache cho người đến sau khi HTTP giả lập hoàn tất', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
      const source = cold('--x|', { x: 7 });
      const cached = source.pipe(
        shareReplay({ bufferSize: 1, refCount: true }),
      );

      expectObservable(cached).toBe('--x|', { x: 7 });
      expectObservable(cached, '----^---!').toBe('----(x|)', { x: 7 });
      expectSubscriptions(source.subscriptions).toBe('^--!');
    });
  });
});
```

Trong kiểm thử Angular với `HttpTestingController`, có thể đăng ký hai lần vào cùng thuộc tính `listings$`, dùng `expectOne('/api/listings')` để xác nhận chỉ một HTTP request đang diễn ra, phát `flush([...])`, rồi kiểm tra cả hai subscriber nhận cùng dữ liệu. Tiếp theo, đăng ký một subscriber muộn để xác minh cache, hoặc hủy tất cả subscriber trước khi `flush` để xem kết nối bị hủy theo `refCount`.

Với facade `CatalogFacade`, cần bổ sung ca kiểm thử **reload liên tiếp**: request A chưa hoàn tất thì gọi `reload()` tạo request B; A bị hủy đăng ký, chỉ kết quả B được hiển thị. Test một lần HTTP lỗi rồi reload thành công để xác minh `catchError` đặt đúng chỗ. Những kiểm thử này đánh giá cả luồng bất đồng bộ lẫn tính nhất quán của trạng thái UI.

## 14. Các sai lầm thường gặp

| Cách viết hoặc suy nghĩ | Vì sao có vấn đề | Hướng xử lý |
|---|---|---|
| “Observable nào cũng lạnh” | Observable có thể phụ thuộc sự kiện ngoại vi hoặc đã được multicast | Xem nơi dữ liệu bắt đầu được tạo và vai trò của subscription |
| “Đã gọi `share()` thì về sau không bao giờ gọi nguồn lại” | Mặc định có thể reset sau complete/error/refCount về 0 | Dự đoán chính sách reset và thời điểm subscriber xuất hiện |
| Dùng `Subject` để lưu kết quả HTTP nhưng không replay | Component đăng ký muộn có thể mất kết quả | Cân nhắc `shareReplay` hoặc state hiện tại có vòng đời rõ |
| `getData()` dựng `shareReplay` mới mỗi lần gọi | Các lần gọi không chung cache/nguồn | Giữ instance Observable chung hoặc cache theo khóa rõ ràng |
| `shareReplay(1)` trên nguồn phát vô hạn | Upstream có thể tiếp tục chạy khi hết người nghe | Cân nhắc `{ bufferSize: 1, refCount: true }` và quản lý vòng đời |
| Tưởng `refCount: true` xóa cache HTTP đã hoàn tất | Cache thành công vẫn có thể được phát lại | Tạo cơ chế invalidation/refresh phù hợp |
| Nhầm `Subject` với `shareReplay` | Một bên là nơi chủ động phát; bên kia là Observable chỉ đọc và tự kết nối upstream | Tách luồng **lệnh** và luồng **kết quả** |
| `catchError` ngoài cùng làm kết thúc luồng reload | Lỗi của một request có thể khiến không nhận lệnh sau | Bắt lỗi bên trong `switchMap` và phát trạng thái `failure` |
| Dùng một Subject chung cho mọi sự kiện toàn app | Không rõ người phát, payload và vòng đời; dễ tạo phụ thuộc khó kiểm thử | Dùng service/facade chuyên biệt, action NgRx hoặc state có kiểu rõ |

## 15. Bài tập vận dụng

Một màn hình quản lý đơn thuê có hai khu vực: **danh sách đơn** và **thống kê số đơn đang mở**. Hai khu vực cùng cần dữ liệu từ `GET /api/orders`. Người dùng có thể bấm “Làm mới”, và nếu nhấn liên tiếp thì chỉ kết quả lần mới nhất được hiển thị.

Giả định: response có kiểu `readonly Order[]`, trong đó `Order` gồm `id: string` và `status: 'open' | 'closed'`. Một lần HTTP có thể thành công, thất bại hoặc trả mảng rỗng. Hai khu vực hiển thị trong cùng trang và có thể được tạo/hủy độc lập.

**Yêu cầu:**

1. Giải thích vì sao để mỗi component tự gọi `http.get(...)` có thể gây hai request. Nếu hai component subscribe cùng một `Observable` đã áp dụng `share()`, chúng sẽ chia sẻ kết nối trong những điều kiện nào?
2. Viết một facade có `private readonly refresh$ = new Subject<void>()`, phương thức `refresh()`, và một `readonly state$` phát `loading | success | failure`.
3. Dùng `startWith` cho lần tải đầu tiên, `switchMap` hủy request đang chờ khi có lệnh mới, `catchError` trong request, và `shareReplay({ bufferSize: 1, refCount: true })` để hai khu vực đọc chung trạng thái.
4. Chỉ tính số đơn `open` khi `state.kind === 'success'`; phân biệt `success` có `orders: []` với `failure`.
5. Viết test chứng minh hai subscription cùng lúc chỉ có một request đang hoạt động; test một subscriber đến muộn nhận state gần nhất; test request cũ bị hủy khi refresh lần nữa.

**Gợi ý tự đối chiếu:** Subject chỉ cần phát **lệnh** tải lại; Observable `state$` giữ hợp đồng chỉ đọc cho UI. Đặt `shareReplay` sau các bước tải và chuyển trạng thái để cả hai khu vực dùng chung một lần chạy upstream. `switchMap` điều phối lần gọi HTTP mới nhất; `catchError` ở luồng HTTP biến lỗi thành `failure` mà không làm chết nguồn lệnh. Việc hủy đăng ký ở phía client không bảo đảm máy chủ chưa xử lý request cũ.

## 16. Ghi nhớ

**`Subject` chủ động phát sự kiện**; **`share()` chia sẻ một nguồn đang chạy**; **`shareReplay()` chia sẻ nguồn đồng thời phát lại dữ liệu đã lưu**. Ba cơ chế có thể cùng xuất hiện trong một ứng dụng Angular nhưng đảm nhiệm các vai trò khác nhau. Hãy quyết định dựa trên nguồn tạo dữ liệu, nhu cầu phát lại, thời điểm đăng ký, vòng đời subscription và chính sách làm mới.

Trong thiết kế luồng phản ứng, mô hình dễ kiểm soát là: **sự kiện đầu vào được phát có chủ đích → toán tử biến đổi/hủy yêu cầu cũ → Observable kết quả được chia sẻ → Signals, AsyncPipe hoặc NgRx hiển thị trạng thái có kiểu rõ**. Mỗi lần thêm multicast, hãy tự hỏi: “Ai sở hữu nguồn?”, “Khi nào có subscriber đầu tiên và cuối cùng?”, “Người đến muộn có cần dữ liệu cũ không?” và “Dữ liệu cache hết hạn theo quy tắc nào?”.
