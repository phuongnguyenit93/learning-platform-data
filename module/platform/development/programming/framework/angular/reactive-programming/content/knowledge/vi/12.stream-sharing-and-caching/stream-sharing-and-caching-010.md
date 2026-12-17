# Tránh `shareReplay` che giấu lỗi thiết kế đăng ký

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, một Observable có thể được nhiều nơi trong Angular quan sát cùng lúc: component, `AsyncPipe`, Signal được tạo bằng `toSignal`, service hoặc NgRx Effect. Khi thấy nhiều request giống nhau, một cách sửa thường gặp là thêm `shareReplay(1)`. Cách này đôi khi đúng, nhưng có thể **che giấu nguyên nhân thực sự**: có quá nhiều consumer không cần thiết, pipeline được khởi tạo sai scope, subscription không được dọn, hoặc ứng dụng chưa có chính sách làm mới dữ liệu.

Bài học thuộc chương **Chia sẻ và cache**, tập trung vào một nguyên tắc: **`shareReplay` là công cụ xác định cách nhiều subscriber dùng chung một nguồn và nhận giá trị đã phát, không phải công cụ sửa mọi lỗi vòng đời hoặc thiết kế luồng.** Chúng ta sẽ phân tích triệu chứng, đặt đúng câu hỏi, kiểm thử subscription upstream và áp dụng với Angular Signals, RxJS và NgRx.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác khác biệt giữa **subscribe**, **share** và **replay**, bao gồm sự khác nhau giữa số consumer subscription và số lần producer thực thi.
2. Dự đoán cách `shareReplay({ bufferSize: 1, refCount: true })` và `refCount: false` hoạt động khi subscriber đến muộn, rời đi, nguồn hoàn thành hoặc lỗi.
3. Nhận diện ít nhất năm lỗi thiết kế thường bị việc thêm `shareReplay` làm mờ: subscribe trùng, sai scope, cache cũ, nguồn vô hạn không teardown và trạng thái của nhiều người dùng bị trộn.
4. Chọn đúng nơi dùng `AsyncPipe`, `takeUntilDestroyed`, `toSignal`, `switchMap` và NgRx Store/Effects.
5. Thiết kế chính sách làm mới dữ liệu, lỗi và hủy request có thể quan sát/kiểm thử được.
6. Viết test xác nhận số lần subscription upstream, thời điểm cleanup, yêu cầu HTTP trùng và request bị hủy.

## 2. `shareReplay` giải quyết vấn đề gì?

Giả sử một dịch vụ trả dữ liệu qua `HttpClient.get()`. Đây thường là **cold Observable**: mỗi lần subscribe độc lập sẽ thực hiện một request mới. Nếu hai widget subscribe vào một pipeline cold, cả hai có thể cùng gửi request.

```ts
import { HttpClient } from '@angular/common/http';

interface UserDto {
  id: number;
  displayName: string;
}

function createUserSource(http: HttpClient) {
  const user$ = http.get<UserDto>('/api/current-user');

  // Hai subscriber vào HTTP cold => thường hai request độc lập.
  const a = user$.subscribe(user => console.log('A:', user.displayName));
  const b = user$.subscribe(user => console.log('B:', user.displayName));

  return { a, b };
}
```

Nếu cả hai consumer **thực sự cần cùng một kết quả**, một shared Observable có thể dùng chung request:

```ts
import { shareReplay } from 'rxjs';

const sharedUser$ = http.get<UserDto>('/api/current-user').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Trong ví dụ thứ hai, `http` và `UserDto` được định nghĩa ở phạm vi sử dụng. Hai subscriber đồng thời vào **cùng instance `sharedUser$`** sẽ chia sẻ một subscription upstream. Consumer đến muộn có thể nhận lại response được cache sau khi HTTP đã thành công.

Có ba khái niệm riêng cần phân biệt:

| Khái niệm | Ý nghĩa | Điều gì **không** được bảo đảm? |
| --- | --- | --- |
| **Subscribe** | Tạo một kênh nhận thông báo cho consumer. | Không tự có cơ chế dùng chung producer. |
| **Share / multicast** | Nhiều consumer cùng theo dõi một upstream subscription trong phạm vi pipeline được share. | Không mặc định lưu dữ liệu cũ cho người đến muộn. |
| **Replay** | Phát lại một số thông báo giá trị đã được lưu cho subscriber đến muộn. | Không tự kiểm tra dữ liệu còn mới, không tự refresh API. |

Sơ đồ:

```text
Không share:
  Component A ── subscribe ── HTTP request #1
  Component B ── subscribe ── HTTP request #2

Cùng một shared$ instance:
  Component A ── subscription A ──┐
                                 ├── shareReplay ── HTTP request #1
  Component B ── subscription B ──┘
                                         │
                                         └── cache kết quả gần nhất
  Component C (đến muộn) ── replay từ cache nếu còn giá trị
```

**Điểm then chốt:** Hai subscriber vẫn tồn tại. `shareReplay` chỉ khiến chúng cùng dùng producer; nó không tự hỏi liệu có nên tạo cả hai consumer, liệu consumer có bị leak hay liệu cache có phù hợp với nghiệp vụ hay không.

## 3. Đọc đúng cấu hình và vòng đời `shareReplay`

Đối với RxJS thông dụng, có thể cấu hình:

```ts
import { shareReplay } from 'rxjs';

const shared$ = source$.pipe(
  shareReplay({
    bufferSize: 1,
    windowTime: 60_000,
    refCount: true
  })
);
```

Ở đoạn mô tả, `source$` là một Observable đã có sẵn.

- `bufferSize`: **số giá trị `next` tối đa được lưu để replay**; không phải giới hạn số subscriber hoặc số request.
- `windowTime`: giới hạn **độ tuổi của giá trị replay** tính bằng mili giây; không phải TTL tự chạy lại API.
- `refCount`: điều khiển việc **ngắt upstream khi không còn subscriber**, khi upstream vẫn còn hoạt động. Với dạng cấu hình này, giá trị mặc định của `refCount` là `false`.

### 3.1. Những tình huống phải dự đoán được

| Tình huống | `shareReplay({ bufferSize: 1, refCount: true })` | `shareReplay({ bufferSize: 1, refCount: false })` |
| --- | --- | --- |
| A và B đồng thời subscribe cùng instance | Một upstream subscription được chia sẻ. | Một upstream subscription được chia sẻ. |
| A unsubscribe, B vẫn còn | Upstream tiếp tục. | Upstream tiếp tục. |
| Tất cả unsubscribe **trước khi nguồn hoàn thành** | Ngắt upstream; lần đến sau có thể khởi chạy nguồn mới. | Upstream thường tiếp tục chạy dù không có consumer. |
| Nguồn HTTP đã `complete` thành công | Giá trị đã cache có thể được replay cho C đến muộn cùng instance. | Giá trị đã cache có thể được replay cho C. |
| Nguồn phát `error` | Mặc định reset trạng thái lỗi để subscriber về sau có thể tạo một lần kết nối mới. | Cũng mặc định reset trạng thái lỗi. |
| Nguồn `interval`/polling vô hạn, người nghe cuối rời đi | Ngắt nguồn đang hoạt động. | Nguồn có thể tiếp tục chạy vô hạn. |

**Hai ngoại lệ dễ bị bỏ sót:**

1. Với nguồn **đã hoàn thành**, `shareReplay` mặc định tiếp tục giữ cache trong vòng đời của **cùng Observable instance**, kể cả khi dùng `refCount: true`. Không thể dựa vào việc mọi consumer rời đi để mặc định xóa cache HTTP đã hoàn thành.
2. Với nguồn **bị lỗi**, `shareReplay` trong RxJS thông dụng **reset sau lỗi**; không nên khẳng định rằng nó luôn lưu vĩnh viễn một `error` cho mọi subscriber sau. Cách xử lý `catchError` và vị trí của nó trong pipeline vẫn thay đổi thông điệp được cache.

Khi yêu cầu hành vi reset đặc biệt (`resetOnError`, `resetOnComplete`, `resetOnRefCountZero`), có thể xem xét `share({ connector: () => new ReplaySubject(...), ... })` thay vì giả định `shareReplay` có mọi tùy chọn reset.

### 3.2. Một nguồn đã hoàn thành không đồng nghĩa dữ liệu còn đúng

```ts
import { defer, of, shareReplay } from 'rxjs';

let requests = 0;

const cache$ = defer(() => {
  requests++;
  return of({ version: requests });
}).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

cache$.subscribe(value => console.log('A:', value.version)); // A: 1
cache$.subscribe(value => console.log('B:', value.version)); // B: 1

console.log(requests); // 1
```

Ở đây `of` hoàn thành ngay, nhưng `shareReplay` vẫn có thể phát lại `version: 1` cho B. Đây là tính năng cache, không phải dấu hiệu server vẫn có dữ liệu `version: 1`. Muốn lấy phiên bản mới, phải định nghĩa **khi nào và bằng cách nào tạo lần fetch mới**.

## 4. Triệu chứng thứ nhất: “Thêm `shareReplay` thì hết gọi API hai lần”

Đây có thể là cách tối ưu đúng, nhưng trước khi thêm toán tử phải điều tra:

- Hai consumer có chủ đích cùng dùng một response, hay cùng component vô tình subscribe hai lần?
- Một template có hai `AsyncPipe` trên một Observable cold, dù chỉ cần một giá trị chung?
- Component vừa dùng `toSignal` vừa gọi `subscribe()` để lấy đúng cùng dữ liệu?
- Trong `ngOnInit`, một subscription mới được tạo mỗi lần điều hướng trở lại nhưng subscription cũ không teardown?
- Dịch vụ được tạo ở scope component thay vì scope dùng chung, làm mỗi widget có một cache khác nhau?

Ví dụ:

```html
<!-- Hai AsyncPipe có thể tạo hai consumer subscription. -->
<p>Tên: {{ (user$ | async)?.displayName }}</p>
<p>ID: {{ (user$ | async)?.id }}</p>
```

Với một template cần dùng nhiều field của cùng response, cách đơn giản hơn là chỉ subscribe **một lần tại view**:

```html
@if (user$ | async; as user) {
  <p>Tên: {{ user.displayName }}</p>
  <p>ID: {{ user.id }}</p>
}
```

Nếu hai widget **độc lập** phải dùng cùng response, share ở service là hợp lý. Nhưng nếu cả hai `AsyncPipe` chỉ xuất hiện do tổ chức template chưa tốt, thay bằng một alias làm rõ ownership; `shareReplay` lúc này không cần dùng chỉ để bù cho hai subscription thừa.

**Quy tắc chẩn đoán:** trước khi hỏi “có bao nhiêu request?”, hãy hỏi “có bao nhiêu consumer, consumer thuộc scope nào, và bao nhiêu producer thật sự được bắt đầu?”.

## 5. Đo subscription upstream thay vì đo log ở subscriber

`tap` đặt ở đâu thay đổi số lần log. Để kiểm tra chia sẻ, hãy đặt bộ đếm **trước** `shareReplay` và so sánh với bộ đếm **sau** nó.

```ts
import { defer, of, shareReplay, tap } from 'rxjs';

let producerStarts = 0;
let upstreamNexts = 0;
let consumerNexts = 0;

const shared$ = defer(() => {
  producerStarts++;
  return of('DONE');
}).pipe(
  tap(() => upstreamNexts++),
  shareReplay({ bufferSize: 1, refCount: true }),
  tap(() => consumerNexts++)
);

shared$.subscribe();
shared$.subscribe();

console.log({ producerStarts, upstreamNexts, consumerNexts });
// { producerStarts: 1, upstreamNexts: 1, consumerNexts: 2 }
```

Nhìn từ consumer, có **hai lần phát `DONE`**; nhìn từ producer, chỉ có **một lần thực thi**. Nếu chỉ log phía sau `shareReplay`, bạn có thể tưởng source đã gửi hai response. Nếu chỉ log phía trước, bạn có thể không biết có bao nhiêu consumer đang tồn tại.

Để quan sát teardown, dùng `finalize` ở cả hai phía:

```ts
import { defer, finalize, interval, share } from 'rxjs';

let connections = 0;
let disconnects = 0;

const sharedTicks$ = defer(() => {
  connections++;
  return interval(1_000).pipe(
    finalize(() => disconnects++)
  );
}).pipe(share());

const a = sharedTicks$.pipe(
  finalize(() => console.log('Consumer A đã dừng'))
).subscribe();

const b = sharedTicks$.pipe(
  finalize(() => console.log('Consumer B đã dừng'))
).subscribe();

// connections === 1
a.unsubscribe();
// disconnects === 0 (B vẫn đang nghe)
b.unsubscribe();
// disconnects === 1 (upstream teardown)
```

`finalize` chạy khi subscription hoàn thành, lỗi hoặc bị hủy; một dòng `finalize` không cho biết riêng nguyên nhân. Với nhu cầu điều tra, ghi rõ **ID consumer**, thời điểm subscribe/unsubscribe, scope và ID của upstream connection.

## 6. Triệu chứng thứ hai: “Đã bỏ component nhưng timer vẫn chạy”

Một lỗi phổ biến là đặt `shareReplay(1)` trên nguồn không bao giờ hoàn thành:

```ts
import { interval, shareReplay } from 'rxjs';

// Dạng ngắn shareReplay(1) dùng refCount: false theo mặc định.
const risky$ = interval(1_000).pipe(
  shareReplay(1)
);

const subscription = risky$.subscribe(console.log);
subscription.unsubscribe();

// Với upstream chưa hoàn thành, shared connection có thể tiếp tục chạy
// và giữ giá trị mới dù consumer đã rời đi.
```

Điều đáng ngại là ứng dụng **có vẻ đã dọn** vì subscription của component đã đóng, nhưng upstream không dừng. Với `interval`, polling HTTP hoặc WebSocket, việc giữ một producer vô hạn có thể tiêu tốn CPU, băng thông và bộ nhớ.

Nếu mục tiêu là *chỉ chạy khi còn người nghe*:

```ts
const liveOnlyWhenObserved$ = interval(1_000).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Khi consumer cuối hủy **trong lúc upstream còn chạy**, shared connection được ngắt. Nếu một consumer mới subscribe sau đó, vòng `interval` có thể bắt đầu lại từ `0`. Muốn đồng hồ thể hiện **thời gian thực liên tục**, cần lưu timestamp xuất phát hoặc trạng thái bền vững, không giả định số tick của nguồn khởi động lại là đồng hồ lịch.

### 6.1. `refCount: true` vẫn không cứu được một consumer “bất tử”

Giả sử service root gọi `toSignal(polling$)` ngay khi khởi tạo. `toSignal` **subscribe ngay**, nên dù tất cả component trực quan đã rời màn hình, root Signal vẫn là một consumer. Số người nghe không về 0 và `refCount: true` không ngắt upstream.

Một thiết kế cần làm rõ:

| Ý định nghiệp vụ | Nơi đặt consumer | Chính sách vòng đời |
| --- | --- | --- |
| Polling chỉ khi màn hình đang mở | Component/widget hoặc service có scope màn hình. | `AsyncPipe`, `toSignal` trong component, `takeUntilDestroyed`. |
| Polling phục vụ toàn ứng dụng dù không có màn hình | Service cấp ứng dụng, Effect hoặc tác vụ có chủ sở hữu rõ. | Dừng/tiếp tục theo action, quyền truy cập, kết nối hoặc chính sách ứng dụng. |
| Một HTTP GET hữu hạn cần cache sau khi rời trang | Service cache có TTL/invalidation. | Cache dữ liệu và định nghĩa rõ chính sách làm mới. |

Không sửa leak bằng cách thay `refCount` bừa bãi. Hãy chỉ ra **consumer nào thực sự đang giữ nguồn sống**.

## 7. Triệu chứng thứ ba: “Service đã có `shareReplay` mà vẫn gọi API nhiều lần”

`shareReplay` chỉ chia sẻ **những subscriber vào cùng Observable instance**. Đặt nó trong một phương thức tạo Observable mới mỗi lần gọi **không** bảo đảm hai lời gọi dùng chung cache:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

interface ProductDto {
  id: number;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  getProduct(id: number) {
    return this.http.get<ProductDto>('/api/products/' + id).pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );
  }
}

function demonstrateTwoCalls(api: ProductsApi) {
  // Mỗi lời gọi tạo một Observable khác nhau.
  const first$ = api.getProduct(7);
  const second$ = api.getProduct(7);
  return { first$, second$ }; // Có thể tạo hai request khi subscribe.
}
```

Ở ví dụ, `api` là một instance `ProductsApi` được truyền vào hàm minh họa. Code trên không sai nếu mỗi lần gọi **phải là một request mới**; nhưng nếu mục tiêu là cache theo ID, phải giữ stream cho mỗi khóa:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';

interface ProductDto {
  id: number;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductCache {
  private readonly http = inject(HttpClient);
  private readonly byId = new Map<number, Observable<ProductDto>>();

  get(id: number): Observable<ProductDto> {
    let stream$ = this.byId.get(id);
    if (!stream$) {
      stream$ = this.http.get<ProductDto>('/api/products/' + id).pipe(
        shareReplay({ bufferSize: 1, refCount: true })
      );
      this.byId.set(id, stream$);
    }
    return stream$;
  }

  invalidate(id: number): void {
    this.byId.delete(id);
  }

  clear(): void {
    this.byId.clear();
  }
}
```

Ví dụ này nêu rõ **cache key là ID sản phẩm**. Tuy nhiên nó chưa có TTL hay giới hạn số lượng entry, và xóa khỏi `Map` **không tự hủy** subscriber đã cầm stream cũ. Đây là code mẫu để phân biệt *tạo stream* với *lưu stream*, không phải một hệ thống cache hoàn thiện.

### 7.1. Scope Angular có thể tạo nhiều cache

Ngay cả khi service có trường `readonly data$ = ...pipe(shareReplay(...))`, nếu service được đăng ký trong `providers` của nhiều component, mỗi component nhận một **instance service riêng**, nên cũng có **một cache riêng**. `providedIn: 'root'` giúp dùng chung trong một Angular injector ứng dụng, nhưng cũng có rủi ro giữ cache lâu. Ngược lại, service scope màn hình tự dọn khi màn hình bị hủy nhưng không dùng chung xuyên màn hình.

Quyết định đúng dựa trên phạm vi dữ liệu: theo **component**, theo **route**, theo **feature**, theo **user/session** hay toàn **ứng dụng**. Không tự động chọn root chỉ vì muốn ít HTTP hơn.

## 8. Triệu chứng thứ tư: “Không gọi API thừa nữa, nhưng dữ liệu luôn cũ”

`shareReplay` **không tự biết một bản ghi đã thay đổi trên server**. Với nguồn HTTP GET phát một lần rồi hoàn thành, cache có thể tồn tại lâu trong cùng Observable instance, kể cả khi `refCount: true`.

```ts
const profile$ = http.get<Profile>('/api/profile').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

// Lần 1: request chạy và hoàn thành.
// Lần 2: subscriber mới có thể nhận response đã cache, không refetch.
```

Đó có thể là hành vi mong muốn hoặc lỗi nghiệp vụ, tùy yêu cầu **freshness**. Cần phân biệt các lựa chọn:

- **Cache cho đến khi chủ động refresh:** thích hợp dữ liệu ít thay đổi; cung cấp API hoặc action `refresh` rõ ràng.
- **Cache theo thời gian (TTL):** sau hạn, **chủ động tạo request mới** khi cần; không chỉ đặt `windowTime` rồi mặc định có refetch.
- **Cache theo khóa và phiên:** ít nhất phân biệt resource ID, tổ chức, user/session, tham số tìm kiếm và quyền truy cập nếu chúng thay đổi kết quả.
- **Không cache:** với dữ liệu cần realtime hoặc request phụ thuộc tương tác mới nhất, mỗi thao tác có thể cần stream cold mới đi qua `switchMap`.

### 8.1. `windowTime` không tự refresh HTTP

```ts
const staleProne$ = http.get<Profile>('/api/profile').pipe(
  shareReplay({
    bufferSize: 1,
    windowTime: 60_000,
    refCount: true
  })
);
```

`windowTime: 60_000` giới hạn thời gian một **giá trị nằm trong replay buffer**; nó không tạo một lần gọi `http.get()` mới sau 60 giây. Nếu HTTP đã hoàn thành và giá trị hết hạn replay, subscriber tới muộn có thể nhận **không có giá trị nào rồi hoàn thành**, thay vì nhận dữ liệu mới. Vì vậy “có `windowTime` = TTL” là cách hiểu sai.

## 9. Thiết kế refresh rõ ràng thay vì hy vọng cache tự đổi

Một cách tự chứa cho dữ liệu được nhiều widget cùng dùng là đặt **tín hiệu refresh** làm nguồn khởi chạy HTTP, biểu diễn riêng `loading`, `success` và `error`. Sau đó mới chia sẻ **toàn bộ pipeline**, không cache một HTTP đã hoàn thành vô hạn mà không có đường làm mới.

```ts
// profile-resource.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Subject, catchError, map, of, shareReplay,
  startWith, switchMap
} from 'rxjs';

interface ProfileDto {
  id: number;
  displayName: string;
}

type ProfileState =
  | { status: 'loading' }
  | { status: 'success'; profile: ProfileDto }
  | { status: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class ProfileResource {
  private readonly http = inject(HttpClient);
  private readonly refreshTrigger$ = new Subject<void>();

  readonly state$ = this.refreshTrigger$.pipe(
    startWith(void 0), // Mỗi lần kết nối mới được thiết lập sẽ tải lần đầu.
    switchMap(() =>
      this.http.get<ProfileDto>('/api/profile').pipe(
        map((profile): ProfileState => ({
          status: 'success',
          profile
        })),
        catchError(() => of<ProfileState>({
          status: 'error',
          message: 'Không tải được hồ sơ'
        })),
        startWith({ status: 'loading' } as ProfileState)
      )
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  refresh(): void {
    this.refreshTrigger$.next();
  }
}
```

Điểm thiết kế đáng chú ý:

1. `state$` là **một instance duy nhất** được giữ trong service, nên những widget subscribe đồng thời không nhân đôi luồng refresh/HTTP.
2. `startWith(void 0)` ở ngoài kích hoạt request ban đầu khi upstream được subscribe. `refresh()` phát tín hiệu mới để `switchMap` dừng quan sát request cũ và tải phiên bản mới.
3. `startWith({ status: 'loading' })` ở **trong inner** phát trạng thái loading khi mỗi lần fetch bắt đầu; màn hình không phải hiểu một giá trị cũ đang được replay là kết quả mới.
4. `catchError` ở **trong inner** để một lỗi HTTP không chấm dứt nguồn refresh; các lần refresh sau vẫn làm việc.
5. `shareReplay` ở **cuối pipeline** để nhiều consumer dùng cùng một request và trạng thái hiện tại.
6. Khi mọi consumer rời đi trước khi HTTP kết thúc, `refCount: true` hủy upstream; consumer tới sau tạo kết nối và request mới. Vì `refreshTrigger$` không hoàn thành thông thường, luồng ngoài tồn tại khi có consumer, nên refCount reset có hiệu lực cho vòng đời màn hình.

Đây là cơ chế refresh theo yêu cầu, **không phải cache bền vững xuyên khi không còn consumer**. Nếu muốn giữ snapshot dài hạn, cần xác định ownership/TTL riêng. Ngoài ra, `refresh()` khi chưa có consumer không tự gửi HTTP vì `Subject` không lưu sự kiện; đó là lựa chọn phù hợp với cơ chế “load khi quan sát”, nhưng một hệ thống tác vụ chạy nền sẽ cần thiết kế khác.

### 9.1. Template chỉ tạo một consumer trong widget

```ts
// profile-card.component.ts
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ProfileResource } from './profile-resource.service';

@Component({
  selector: 'app-profile-card',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <button type="button" (click)="reload()">Tải lại</button>
    @if (resource.state$ | async; as state) {
      @switch (state.status) {
        @case ('loading') { <p>Đang tải...</p> }
        @case ('error')   { <p>{{ state.message }}</p> }
        @case ('success') { <p>{{ state.profile.displayName }}</p> }
      }
    }
  `
})
export class ProfileCardComponent {
  readonly resource = inject(ProfileResource);

  reload(): void {
    this.resource.refresh();
  }
}
```

`AsyncPipe` dọn subscription khi view bị hủy. Nếu một widget khác cùng dùng `resource.state$`, widget còn lại giữ shared connection tiếp tục hoạt động; nút refresh điều khiển **dữ liệu dùng chung**, không chỉ widget bấm.

## 10. `shareReplay` có thể che giấu lỗi đặt operator

Vị trí của `tap`, `catchError`, `switchMap`, `shareReplay` thay đổi trách nhiệm của các bước:

### 10.1. Side effect đặt trước và sau share

```ts
import { of, shareReplay, tap } from 'rxjs';

const shared$ = of({ amount: 100 }).pipe(
  tap(() => console.log('Một lần từ upstream')),
  shareReplay({ bufferSize: 1, refCount: true }),
  tap(() => console.log('Mỗi consumer nhận'))
);

shared$.subscribe();
shared$.subscribe();

// Một lần từ upstream
// Mỗi consumer nhận
// Mỗi consumer nhận
```

`tap` **trước** share thuộc pipeline upstream, chỉ chạy theo các lần phát của upstream đang được dùng chung. `tap` **sau** share chạy cho **mỗi consumer** nhận thông báo, kể cả replay. Nếu `tap` chứa thao tác ghi dữ liệu hoặc analytics, có thể gửi sự kiện trùng; đừng dùng `tap` làm thao tác ghi quan trọng mà không kiểm soát chính sách thực thi.

### 10.2. Bắt lỗi trước share có thể biến failure thành cache thành công

```ts
import { catchError, of, shareReplay } from 'rxjs';

const data$ = http.get<readonly ItemDto[]>('/api/items').pipe(
  catchError(() => of([] as readonly ItemDto[])),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Đoạn trên giả định `http` và `ItemDto` đã được khai báo. Nếu HTTP lỗi, `catchError` biến lỗi thành **một mảng rỗng hợp lệ** rồi Observable hoàn thành. `shareReplay` có thể cache mảng rỗng đó như kết quả thành công mãi cho cùng instance; lần subscribe sau không biết dữ liệu rỗng do lỗi mạng, không phải do server không có bản ghi.

Giải pháp không nhất thiết là đưa `catchError` ra ngoài: giải pháp bền vững hơn là biểu diễn **trạng thái lỗi tường minh**, và xác định khi nào retry/refetch xảy ra. `catchError` **sau** share có thể xử lý lỗi riêng cho từng consumer, nhưng cũng làm mỗi consumer có hành vi lỗi riêng và không tự tạo cơ chế refresh. Vị trí phải phản ánh yêu cầu nghiệp vụ.

### 10.3. Cache phía trong `switchMap` không chia sẻ toàn bộ vòng đời

```ts
// Giả định query$ là Observable<string>, http là HttpClient.
const results$ = query$.pipe(
  switchMap(q => http.get('/api/search', { params: { q } }).pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  ))
);
```

Đặt `shareReplay` **bên trong** callback `switchMap` tạo một cache **mới cho mỗi outer value**. Nếu hai consumer subscribe độc lập vào `results$` chưa được share ở ngoài, chúng tạo hai lần subscribe vào `query$` và thường vẫn tạo **hai HTTP riêng** khi query phát. Điều đó không giống với giữ một shared Observable instance cho toàn bộ chuỗi:

```ts
const sharedResults$ = query$.pipe(
  switchMap(q => http.get('/api/search', { params: { q } })),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Với code thứ hai, người nghe cùng instance chia sẻ subscription vào `query$` và request mới nhất. Tuy nhiên còn phải xét **hệ quả cache giá trị tìm kiếm cũ**: khi query đổi nhưng response mới chưa đến, replay có thể tạm đưa kết quả query trước cho subscriber mới. Cần ghép kết quả với query, phát trạng thái loading hoặc kiểm tra khóa dữ liệu nếu UI không được phép hiển thị kết quả của từ khóa cũ.

## 11. Những nơi `shareReplay` không thay thế được hủy theo vòng đời

### 11.1. `AsyncPipe`, `takeUntilDestroyed` và `toSignal` sở hữu consumer

Trong Angular:

- `AsyncPipe` tạo subscription cho view và tự hủy khi view bị hủy hoặc đầu vào Observable thay đổi.
- `takeUntilDestroyed(destroyRef)` giới hạn một subscription thủ công theo vòng đời component/directive/service có `DestroyRef` phù hợp.
- `toSignal(stream$)` tạo **một subscription ngay khi khởi tạo Signal** và mặc định dọn theo injection context của Signal.

Nếu đã có một nguồn shared đúng, từng consumer vẫn cần vòng đời rõ ràng. `shareReplay` **không làm biến mất trách nhiệm của consumer**.

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ProfileResource } from './profile-resource.service';

@Component({
  selector: 'app-profile-status',
  standalone: true,
  template: `<p>{{ status() }}</p>`
})
export class ProfileStatusComponent {
  private readonly resource = inject(ProfileResource);
  private readonly destroyRef = inject(DestroyRef);
  readonly status = signal('Chưa có dữ liệu');

  constructor() {
    this.resource.state$.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(state => this.status.set(state.status));
  }
}
```

Component này chủ động subscribe để cập nhật một Signal; khi bị hủy, **chỉ consumer của nó** bị ngắt. Trong trường hợp chỉ cần đọc dữ liệu trong template, có thể bỏ subscribe thủ công và dùng `AsyncPipe` hoặc dùng `toSignal` một lần ở scope component.

### 11.2. Hủy downstream không đồng nghĩa ngắt mọi producer

Với `shareReplay({ bufferSize: 1, refCount: true })`, hủy consumer A chỉ giảm refCount. Nếu B còn nghe, upstream tiếp tục. Nếu upstream đã hoàn thành và cache có dữ liệu, việc hủy consumer không “xóa” snapshot. Với `refCount: false`, nguồn chưa hoàn thành cũng có thể tiếp tục chạy sau khi mọi consumer đã hủy.

Ngoài ra, `switchMap` hủy inner HTTP cũ khi có query mới **trong pipeline của nó**. Nếu inner đó được share và consumer khác vẫn cần request cũ, request upstream không nhất thiết dừng. Unsubscribe HTTP ở client không bảo đảm server chưa nhận/xử lý yêu cầu; đặc biệt với API ghi dữ liệu, cần idempotency/ack theo nghiệp vụ.

## 12. Quyền truy cập và khóa cache: tránh trộn dữ liệu nhiều phiên

Một cache đặt trong service root có thể sống lâu hơn trang hoặc phiên đăng nhập. Nếu khóa cache chỉ là `productId`, nhưng response còn phụ thuộc `tenantId`, vai trò hoặc locale, cache có thể trả **nhầm dữ liệu hoặc quyền truy cập**. Đây là lỗi kiến trúc nghiêm trọng; `shareReplay` không biết người dùng hiện tại là ai.

Ví dụ khóa đầy đủ hơn:

```ts
interface ResourceKey {
  tenantId: string;
  userId: string;
  productId: number;
}

function cacheKey(key: ResourceKey): string {
  return JSON.stringify([key.tenantId, key.userId, key.productId]);
}
```

Việc gắn user/tenant vào cache key chỉ là một bước: **vẫn phải xác thực và phân quyền ở backend**, và phải invalidate toàn bộ dữ liệu nhạy cảm khi logout, chuyển tenant hoặc đổi quyền. Đừng dựa vào cache client như cơ chế bảo mật. Với dữ liệu riêng tư, cân nhắc tránh caching dài hạn trong service root hoặc làm scope cache theo phiên.

## 13. NgRx Store/Effects: đừng dùng replay để bù cho state ownership

NgRx Store đã là một nơi quản lý trạng thái dùng chung. Nhiều component cùng `store.select(selector)` đang đọc **một Store**; hủy subscription của một component không xóa state của component khác. Vì vậy, thường không cần gắn `shareReplay` vào mọi selector chỉ để giảm số subscriber; cần phân biệt hiệu năng của selector và vòng đời dữ liệu.

NgRx Effect sống theo scope đăng ký Effect và có thể tiếp tục xử lý HTTP sau khi màn hình rời đi. `shareReplay` trong một component **không tự hủy HTTP do Effect sở hữu**. Nếu request gắn với một màn hình, nên có action dừng, khóa session hoặc một owner phù hợp; nếu request cần duy trì toàn ứng dụng, Effect có thể là nơi đúng để quản lý nó.

Trong cả hai trường hợp, xác định rõ **nguồn sự thật (source of truth)**:

- Nếu trạng thái đã nằm trong Store, selector hoặc Signal `computed` nên suy ra dữ liệu trình bày, tránh giữ một cache replay thứ hai không cần thiết.
- Nếu một HTTP GET phục vụ nhiều component, một resource service có state rõ ràng và cơ chế refresh có thể là ranh giới thích hợp.
- Nếu công việc là ghi dữ liệu quan trọng, không dùng cache/replay để “đảm bảo gửi đúng một lần”; cần quy tắc idempotency và xác nhận từ server.

## 14. Kiểm thử: xác minh nguồn được chia sẻ và được dọn

Một bộ test tốt không chỉ kiểm tra “màn hình hiện đúng giá trị” mà còn kiểm tra **subscription lifecycle**, **request count**, **cache sau complete** và **điều kiện hủy**.

### 14.1. Hai consumer, một producer; hủy một người không hủy nguồn

```ts
import { Subject, defer, finalize, shareReplay } from 'rxjs';

it('ngắt upstream khi consumer cuối cùng rời đi', () => {
  const producer = new Subject<number>();
  let started = 0;
  let stopped = 0;

  const shared$ = defer(() => {
    started++;
    return producer.pipe(finalize(() => stopped++));
  }).pipe(shareReplay({ bufferSize: 1, refCount: true }));

  const aValues: number[] = [];
  const bValues: number[] = [];
  const a = shared$.subscribe(value => aValues.push(value));
  const b = shared$.subscribe(value => bValues.push(value));

  expect(started).toBe(1);
  producer.next(1);

  a.unsubscribe();
  expect(stopped).toBe(0); // B vẫn cần producer.
  producer.next(2);

  expect(aValues).toEqual([1]);
  expect(bValues).toEqual([1, 2]);

  b.unsubscribe();
  expect(stopped).toBe(1);

  const cValues: number[] = [];
  const c = shared$.subscribe(value => cValues.push(value));
  expect(started).toBe(2);   // Lần kết nối mới sau refCount = 0.
  expect(cValues).toEqual([]); // Cache cũ bị reset vì nguồn chưa complete.
  c.unsubscribe();
  expect(stopped).toBe(2);
});
```

`producer` là `Subject` dùng để chủ động phát dữ liệu trong test. Bộ đếm `started` ở `defer` đo **lần kết nối upstream**, không phải số lần `next`. Khi mọi consumer đã rời một nguồn **chưa hoàn thành**, `refCount: true` làm reset kết nối; subscriber C không được replay `2` từ cache cũ mà kết nối nguồn lại.

### 14.2. Cache HTTP hoàn thành không tự reset theo refCount

```ts
import { defer, of, shareReplay } from 'rxjs';

it('giữ kết quả đã hoàn thành cho subscriber đến muộn', () => {
  let subscriptions = 0;

  const cached$ = defer(() => {
    subscriptions++;
    return of('loaded');
  }).pipe(shareReplay({ bufferSize: 1, refCount: true }));

  const first: string[] = [];
  const second: string[] = [];
  cached$.subscribe(value => first.push(value));
  cached$.subscribe(value => second.push(value));

  expect(first).toEqual(['loaded']);
  expect(second).toEqual(['loaded']);
  expect(subscriptions).toBe(1);
});
```

Nguồn `of` phát và hoàn thành đồng bộ, nên cache đã hoàn thành tồn tại trong cùng Observable instance. Test này giúp phát hiện kỳ vọng sai “`refCount: true` luôn fetch lại khi tất cả rời đi”.

### 14.3. Angular HTTP: một request với hai consumer

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { shareReplay } from 'rxjs';
import { HttpClient } from '@angular/common/http';

it('một consumer hủy không hủy shared request đang được người khác dùng', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);
  const shared$ = http.get<{ id: number }>('/api/item/7').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  const results: number[] = [];
  const a = shared$.subscribe();
  const b = shared$.subscribe(value => results.push(value.id));

  const request = controller.expectOne('/api/item/7');
  a.unsubscribe();
  expect(request.cancelled).toBeFalse();

  request.flush({ id: 7 });
  expect(results).toEqual([7]);
  b.unsubscribe();
  controller.verify();
});
```

Nếu muốn kiểm tra hủy HTTP: trong một test **khác**, subscribe hai consumer, gọi `expectOne` lấy request nhưng **chưa `flush`**, hủy cả hai, xác nhận `request.cancelled === true`. Sau đó dùng `controller.verify({ ignoreCancelled: true })` khi các request đã được hủy có chủ đích. Cũng nên có test xác nhận service tạo **cùng Observable instance** cho cùng cache key và tạo instance mới khi invalidate.

### 14.4. Đếm consumer và cleanup của polling

Với `interval`, `Subject` hoặc một Observable tự tạo, hãy dùng `defer` đếm `upstream subscribe` và `finalize` đếm `upstream teardown`. Test tối thiểu phải bao gồm: A+B cùng nghe; A rời trước; B vẫn nhận; B rời; upstream đã ngắt; C đăng ký mới; upstream khởi chạy lại nếu refCount reset. Test `refCount: false` riêng để phát hiện producer vẫn chạy sau khi cả hai consumer rời đi.

## 15. Ma trận chẩn đoán trước khi thêm `shareReplay`

| Triệu chứng | Câu hỏi kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Một template gọi API hai lần. | Có hai `AsyncPipe` hoặc subscribe thủ công trùng không? | Gom thành một subscription/view alias; share nếu thực sự có nhiều consumer độc lập. |
| Hai widget gọi API hai lần. | Hai widget có dùng **cùng stream instance** và service scope không? | Chia sẻ stream ở scope phù hợp; kiểm tra `providers`. |
| Timer tiếp tục sau khi view biến mất. | `refCount` bằng gì, còn consumer ở root không? | Dừng owner thực sự; `refCount: true` khi phù hợp. |
| Dữ liệu vẫn cũ sau khi cập nhật. | Cache có refresh/invalidation không? | Tạo tín hiệu refresh, TTL hoặc invalidate rõ ràng. |
| HTTP lỗi rồi UI luôn hiện danh sách rỗng. | `catchError` biến lỗi thành `[]` trước cache không? | Biểu diễn lỗi tường minh và cơ chế retry. |
| Consumer đến muộn thấy dữ liệu của query cũ. | Cache có gắn key/query hoặc loading state không? | Ghép kết quả với key và trạng thái; làm mới đúng lúc. |
| User B thấy dữ liệu User A. | Cache key/scope có bao gồm session, tenant và quyền không? | Phân vùng và xóa cache theo phiên; kiểm tra phân quyền server. |
| Hủy một component làm component khác mất dữ liệu. | `takeUntilDestroyed` có đặt **trước share** trong nguồn dùng chung không? | Đặt teardown trên nhánh consumer, không gắn source chung vào vòng đời một view. |
| NgRx Effect vẫn gọi API sau khi view rời. | Effect có owner/action dừng chưa? | Quản lý vòng đời Effect theo nghiệp vụ, không dựa vào `shareReplay` của component. |
| Một request ghi được thực hiện nhiều lần. | Retry, nhiều subscriber hay action lặp gây gọi trùng? | Idempotency, serialization, trạng thái xác nhận; không xem replay là cơ chế exactly-once. |

Trình tự điều tra hữu ích là: **(1) xác định mọi consumer → (2) đếm lần upstream subscribe → (3) xác định service scope → (4) kiểm tra refCount/teardown → (5) xác định cache key/freshness/error → (6) kiểm thử request count và hủy**. Nếu không làm những bước này, thêm `shareReplay` có thể khiến triệu chứng tạm biến mất nhưng nguyên nhân kiến trúc vẫn tồn tại.

## 16. Bài tập thực hành

### Bài 1 — Hai `AsyncPipe` hay hai HTTP?

Một component dùng `{{ (data$ | async)?.name }}` và `{{ (data$ | async)?.id }}`. `data$` là HTTP cold. Hãy cho biết có thể có bao nhiêu subscription/request; sửa template để chỉ còn một consumer. Khi nào bạn vẫn chủ động dùng `shareReplay` trong service?

### Bài 2 — Dự đoán `refCount`

Cho `const ticks$ = interval(1_000).pipe(shareReplay(1))`. A subscribe lúc `t = 0` rồi hủy ở `t = 2_500 ms`; B subscribe ở `t = 8_000 ms`. Nguồn `interval` có tự dừng khi A hủy không? B có thể nhận gì ngay khi subscribe? Thay bằng `shareReplay({ bufferSize: 1, refCount: true })` thì thay đổi gì?

### Bài 3 — Tại sao `shareReplay` ở method không đủ?

Hai component cùng gọi `api.getProduct(7)`, nhưng method mỗi lần tạo `http.get(...).pipe(shareReplay({ ... }))` mới. Tại sao vẫn có thể có hai request? Viết cấu trúc `Map<id, Observable<ProductDto>>` và nêu cách xử lý logout/invalidation.

### Bài 4 — Lỗi mạng biến thành dữ liệu rỗng

Một pipeline là `http.get<ItemDto[]>('/api/items').pipe(catchError(() => of([])), shareReplay(1))`. Request đầu thất bại. Hãy mô tả subscriber B đến sau sẽ thấy gì và vì sao ứng dụng có thể hiểu nhầm thành “không có dữ liệu”. Hãy đề xuất một kiểu `LoadState` có ba nhánh và đường retry/refresh.

### Bài 5 — Đo upstream và hủy

Viết test RxJS với `Subject`, `defer`, `finalize` và `shareReplay({ bufferSize: 1, refCount: true })`. A+B subscribe, A hủy nhưng B nhận thêm một giá trị, rồi B hủy. Kỳ vọng bộ đếm upstream subscribe/teardown như thế nào? Consumer C vào sau có được replay giá trị cũ từ nguồn chưa hoàn thành hay không?

### Bài 6 — Ranh giới cache nhiều người dùng

Ứng dụng nhiều tenant cache `/api/report` bằng một trường `readonly report$` trên service root. User thuộc tenant X logout, user thuộc tenant Y login mà không reload trang. Nếu dùng chung cache cũ, có rủi ro gì? Nêu tối thiểu hai thay đổi để bảo đảm dữ liệu theo đúng phiên/tenant; `shareReplay` có tự giải quyết chuyện này không?

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Hai `AsyncPipe` có thể tạo hai subscription và với HTTP cold có thể kích hoạt hai request. Dùng `@if (data$ | async; as data) { ...data.name... data.id... }`. Share tại service khi nhiều widget/component độc lập thật sự cần cùng producer và cùng chính sách cache.
2. `shareReplay(1)` mặc định `refCount: false`: `interval` có thể tiếp tục chạy sau A rời; B được replay tick gần nhất khi vào rồi tiếp tục nhận tick mới. Với `refCount: true`, nguồn bị ngắt lúc A là consumer cuối; B vào sau sẽ khởi chạy `interval` mới, không nhận lại cache cũ từ nguồn chưa hoàn thành đã bị reset.
3. `shareReplay` bên trong method chỉ chia sẻ giữa subscriber của **một kết quả method**, không giữa hai lần gọi method. Dùng `Map` lưu một Observable cho mỗi ID, có `invalidate(id)` và `clear()` khi logout; cân nhắc user/tenant trong key, TTL và giới hạn số entry.
4. `catchError(() => of([]))` biến lỗi thành dữ liệu rỗng rồi hoàn thành; `shareReplay` có thể cache `[]` đó và B nhận như một kết quả hợp lệ. Thay bằng `{status:'loading'} | {status:'success',data:ItemDto[]} | {status:'error',message:string}`, cùng một trigger refresh rõ ràng.
5. Hai consumer cùng nghe chỉ tạo **một upstream subscription**. A hủy nhưng B còn sống nên chưa teardown. Sau khi B hủy, bộ đếm teardown bằng 1. C kết nối vào nguồn chưa hoàn thành đã bị reset do refCount về 0 nên khởi chạy upstream mới và **không** nhận cache cũ; lúc này bộ đếm subscribe bằng 2.
6. Cache root có thể phát lại báo cáo của X cho Y, dẫn đến rò rỉ dữ liệu chéo tenant. Cần phân chia cache theo session/tenant và xóa khi logout/đổi tenant; trong trường hợp phù hợp, tạo service scope theo phiên, thêm xác minh quyền ở backend. `shareReplay` không tự biết danh tính hay phân quyền.

</details>

## 17. Checklist thiết kế trước khi quyết định share/cache

Hãy trả lời rõ: **Có bao nhiêu consumer hợp lệ? Ai sở hữu producer? Hai subscriber có thực sự cần cùng dữ liệu và cùng vòng đời không? Service được tạo ở scope nào? Nguồn hoàn thành hay vô hạn? Khi consumer cuối rời, upstream có phải dừng không? Giá trị replay có giới hạn tuổi và cache key đầy đủ không? Lỗi có được biểu diễn tường minh không? Khi đổi phiên hoặc cập nhật dữ liệu, ai phát tín hiệu refresh/invalidate?**

`shareReplay` hữu ích khi nhiều consumer phải dùng chung một kết nối và cần nhận giá trị gần nhất. Nhưng việc request ít đi **không chứng minh** thiết kế đăng ký đã đúng. Một pipeline Angular có thể vẫn giữ consumer không cần thiết, chạy ngầm ngoài ý muốn hoặc trả dữ liệu cũ dù mọi test hiển thị đơn giản đều pass. Thiết kế tốt phải xác định **ownership của subscription**, **vòng đời upstream**, **chính sách làm mới**, **phân vùng cache** và kiểm thử các quyết định đó. Khi ấy RxJS, Signals và NgRx phối hợp được dữ liệu đồng bộ và bất đồng bộ mà không dùng replay để che lấp lỗi kiến trúc.
