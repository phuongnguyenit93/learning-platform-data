# shareReplay và lựa chọn bufferSize, refCount theo vòng đời mong muốn

Trong Angular, hai component có thể cần cùng một danh sách quyền truy cập, cùng thông tin hồ sơ hoặc cùng trạng thái một job đang được theo dõi. Nếu cả hai `subscribe` vào một `HttpClient.get(...)` **cold** mà không có cơ chế chia sẻ, ứng dụng có thể thực hiện **hai HTTP request**. Ngược lại, nếu chia sẻ sai vòng đời, một polling `interval` có thể tiếp tục chạy dù không còn màn hình nào quan tâm, hoặc dữ liệu cũ vẫn được trả về sau khi người dùng cập nhật thông tin.

Toán tử **`shareReplay`** của RxJS cho phép **nhiều subscriber dùng chung một subscription tới nguồn** và **nhận lại một số giá trị trước đó**. Hai lựa chọn quan trọng nhất là:

- **`bufferSize`**: giữ tối đa bao nhiêu giá trị `next` gần nhất để phát lại cho subscriber đến muộn?
- **`refCount`**: khi không còn subscriber nào, có ngắt subscription đang hoạt động tới upstream hay không?

Bài thuộc chương **Chia sẻ và cache** của module `ANGULAR_REACTIVE_PROGRAMMING`. Trong hệ thống tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, `shareReplay` cần được đặt đúng nơi, với vòng đời cache, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái rõ ràng. **Chia sẻ subscription không tự đồng nghĩa với cache nghiệp vụ hoàn chỉnh.**

## 1. Vấn đề xuất phát từ Observable cold

Một Observable `HttpClient.get<T>()` thông thường là nguồn **cold**: chỉ gửi request khi được subscribe, và mỗi subscription độc lập có thể kích hoạt một request mới.

```ts
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';

// Trong service/component thuộc Angular injection context.
const http = inject(HttpClient);

const profile$ = http.get<{ id: string; name: string }>(
  '/api/profiles/U01'
);

// Hai subscription độc lập thông thường kích hoạt hai request.
const subA = profile$.subscribe(profile => console.log('A', profile));
const subB = profile$.subscribe(profile => console.log('B', profile));
```

Nếu dữ liệu chung và không cần hai request độc lập, chia sẻ nguồn là một tối ưu hợp lý:

```ts
import { shareReplay } from 'rxjs';

const sharedProfile$ = http.get<{ id: string; name: string }>(
  '/api/profiles/U01'
).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

const subA = sharedProfile$.subscribe(profile => console.log('A', profile));
const subB = sharedProfile$.subscribe(profile => console.log('B', profile));
```

Khi A và B subscribe vào **cùng đối tượng `sharedProfile$`**, các subscription đồng thời dùng chung một subscription upstream, nên thông thường chỉ có **một HTTP request**. Sau khi response đã được phát, subscriber đến muộn có thể nhận lại giá trị từ buffer mà không gọi GET mới — miễn là vẫn dùng **đúng cùng đối tượng Observable đã chia sẻ**.

**Ba câu hỏi phải phân biệt:**

1. Có cần **tránh chạy nguồn nhiều lần khi nhiều subscriber cùng hoạt động** không? Đây là *sharing/multicasting*.
2. Subscriber đến muộn có cần **nhận lại giá trị trước đó** không? Đây là *replay*.
3. Giá trị đó được coi là hợp lệ **đến bao giờ**, đổi tài khoản/ID có cần loại bỏ không? Đây là *cache policy/invalidation* thuộc thiết kế ứng dụng, không được `shareReplay` giải quyết đầy đủ.

## 2. `shareReplay` vận hành như thế nào?

Có thể hình dung `shareReplay` dùng một cơ chế multicast với bộ đệm kiểu `ReplaySubject` để chuyển các giá trị từ một upstream subscription tới nhiều subscriber.

```text
                 Nguồn cold
           GET /api/profiles/U01
                      |
                một subscription
                      |
              shareReplay({ ... })
               /      |       \
              v       v        v
          Consumer A   B    Consumer C
          (đang xem) (đang xem) (đến muộn)
                                |
                       có thể nhận giá trị đệm
```

Ví dụ nguồn phát ba lần:

```ts
import { of, shareReplay } from 'rxjs';

const numbers$ = of(10, 20, 30).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

numbers$.subscribe(value => console.log('A:', value));
// A: 10
// A: 20
// A: 30

numbers$.subscribe(value => console.log('B:', value));
// B: 30
```

Lần đầu, A thấy cả ba emission. Nguồn `of` đã complete đồng bộ; khi B đến, bộ đệm chỉ giữ **`30`** nên B được replay `30` và nhận tín hiệu `complete`.

Điều quan trọng: **đây vẫn là stream**, không phải một biến có kiểu `number`. Nó có `next`/`error`/`complete` và subscription lifecycle. Một `Signal` sẽ phù hợp hơn khi component chỉ cần **đọc giá trị hiện tại** để hiển thị; `shareReplay` phù hợp khi cần **chia sẻ việc thực thi Observable và replay kết quả**.

### So sánh `share()` và `shareReplay()`

```ts
import { Subject, share, shareReplay } from 'rxjs';

const source$ = new Subject<number>();
const shared$ = source$.pipe(share());
const replayed$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

shared$.subscribe(value => console.log('share A:', value));
replayed$.subscribe(value => console.log('replay A:', value));

source$.next(7);

// Subscriber đến sau:
shared$.subscribe(value => console.log('share B:', value));
replayed$.subscribe(value => console.log('replay B:', value));

// Tại lúc đăng ký B:
// replay B: 7
// share B không nhận giá trị 7 đã phát trước đó.
```

- `share()` chia sẻ nguồn cho các subscriber hoạt động, **không lưu giá trị đã phát** để replay.
- `shareReplay(...)` vừa chia sẻ, vừa phát lại giá trị còn trong buffer.
- Cả hai đều khác với việc tạo **một Subject mới riêng cho từng consumer**, vì mỗi Subject riêng không chia sẻ cùng nguồn.
- `ReplaySubject` có thể được dùng trực tiếp, nhưng chủ sở hữu sẽ phải tự quản lý khi nào nối/ngắt với upstream nếu tự viết cơ chế chia sẻ.

## 3. `bufferSize`: số giá trị được lưu để phát lại

`bufferSize` giới hạn **số thông báo `next`** mà subscriber mới có thể được phát lại từ buffer của cùng nguồn chia sẻ. Nó không giới hạn số subscriber, số HTTP request hay tổng số giá trị nguồn có thể phát trong tương lai.

```ts
import { of, shareReplay } from 'rxjs';

const one$ = of('A', 'B', 'C', 'D').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

one$.subscribe(); // Nguồn phát toàn bộ rồi complete.
one$.subscribe(value => console.log('Một:', value));
// Một: D

const two$ = of('A', 'B', 'C', 'D').pipe(
  shareReplay({ bufferSize: 2, refCount: true })
);

two$.subscribe();
two$.subscribe(value => console.log('Hai:', value));
// Hai: C
// Hai: D
```

| Cấu hình | Subscriber mới có thể nhận lại | Gợi ý sử dụng |
|---|---|---|
| `bufferSize: 1` | Giá trị gần nhất | HTTP response một lần, snapshot hoặc trạng thái hiện tại |
| `bufferSize: 2` | Hai giá trị `next` gần nhất | Một số ít cập nhật cần xem lại |
| `bufferSize: 5` | Tối đa năm giá trị gần nhất | Cửa sổ lịch sử ngắn, có giới hạn |
| Không giới hạn rõ ràng | Có nguy cơ giữ lịch sử lớn nếu nguồn phát liên tục | Tránh mặc định với stream vô hạn |

**Không dùng `bufferSize` như lượng phần tử bên trong một HTTP response**. Nếu `HttpClient.get<Product[]>()` phát một **mảng 500 sản phẩm** rồi complete, `bufferSize: 1` vẫn giữ **một emission chứa cả mảng 500 phần tử**. Nó không tự chỉ giữ sản phẩm đầu tiên.

### 3.1. Replay không phải khôi phục đầy đủ lịch sử

Ví dụ nguồn phát 1.000 giá trị và `bufferSize: 2`:

- Subscriber đã đăng ký từ đầu nhận cả 1.000 giá trị khi nguồn phát.
- Subscriber đến sau chỉ có thể nhận lại tối đa hai giá trị gần nhất đang còn trong buffer.
- Không có bảo đảm lưu trữ bền vững, khôi phục sau refresh trang hay ghi sự kiện xuống server.

Nếu dữ liệu có ý nghĩa như command `chargePayment` hoặc `createOrder`, **replay lại emission cũ** có thể làm consumer mới thực hiện tác dụng phụ lần nữa. Không dùng cơ chế replay như một queue nghiệp vụ có bảo đảm giao dịch.

### 3.2. `windowTime` chỉ là giới hạn tuổi giá trị trong buffer

`shareReplay` còn hỗ trợ `windowTime`:

```ts
import { interval, shareReplay } from 'rxjs';

const source$ = interval(1_000);
const recentEvents$ = source$.pipe(
  shareReplay({
    bufferSize: 3,
    windowTime: 10_000,
    refCount: true
  })
);
```

Theo chính sách này, một subscriber đến muộn chỉ được replay **tối đa ba giá trị** còn nằm trong khoảng tuổi **10 giây** của buffer.

**Bẫy rất quan trọng:** `windowTime` **không tự động gọi lại HTTP khi TTL hết hạn**. Nó giới hạn việc **phát lại giá trị đệm**, không điều khiển việc tái tạo nguồn. Đặc biệt, với HTTP đã complete, khi toàn bộ giá trị cũ bị loại khỏi buffer, subscriber muộn có thể chỉ nhận **`complete` mà không nhận `next`**, thay vì được tự động gửi một request mới.

Muốn cache tự làm mới sau TTL, phải thiết kế cơ chế **kiểm tra tuổi cache và tạo Observable mới** hoặc trigger refetch; không chỉ thêm `windowTime` rồi coi đó là cache có TTL hoàn chỉnh.

## 4. `refCount`: subscriber cuối rời đi thì upstream ra sao?

`refCount` quản lý **subscription tới upstream** trong thời gian nguồn đang hoạt động.

- `refCount: true`: khi số subscriber giảm xuống **0 trước khi upstream complete**, upstream bị unsubscribe và trạng thái chia sẻ có thể được tạo lại ở lần đăng ký tiếp theo.
- `refCount: false`: upstream thường **tiếp tục được subscribe ngay cả khi không còn subscriber**, cho tới khi nguồn complete/error hoặc vòng đời riêng của nguồn kết thúc.

`shareReplay(1)` dạng rút gọn dùng hành vi `refCount: false`; vì thế khi cần thể hiện vòng đời rõ ràng, nên ưu tiên cú pháp object.

### 4.1. Nguồn vô hạn với `refCount: true`

```ts
import { interval, shareReplay, tap } from 'rxjs';

const ticks$ = interval(1_000).pipe(
  tap(value => console.log('Upstream tick:', value)),
  shareReplay({ bufferSize: 1, refCount: true })
);

const subA = ticks$.subscribe(value => console.log('A:', value));
const subB = ticks$.subscribe(value => console.log('B:', value));

// A và B cùng nghe một upstream interval.
// Một lần "Upstream tick" tương ứng một tick của nguồn.

subA.unsubscribe(); // B vẫn đang nghe, upstream tiếp tục.
subB.unsubscribe(); // refCount về 0: upstream interval được ngắt.
```

Nếu sau đó có subscriber C, nguồn `interval` sẽ được đăng ký lại và bắt đầu một chu kỳ mới. Vì upstream đã bị ngắt khi refCount về 0 **trước completion**, bộ đệm của vòng trước không được giữ lại như cache vĩnh viễn.

Ví dụ thời gian:

```text
Số subscriber       0        1        2        1         0        1
Đăng ký             |--------A--------B---A rời---B rời----C
Upstream interval   (nghỉ)   [------ đang chạy ------] (ngắt)  [chạy mới]
refCount            true     → tạo upstream          → reset   → tạo lại
```

Với polling, WebSocket hoặc DOM event sống lâu, `refCount: true` thường có ý nghĩa: không tiếp tục làm việc khi không ai quan sát. Tuy nhiên, upstream vẫn có thể thuộc service cần duy trì độc lập với UI; khi đó vòng đời phải được quyết định rõ thay vì tự động chọn `true` cho mọi trường hợp.

### 4.2. Nguồn vô hạn với `refCount: false`

```ts
import { interval, shareReplay } from 'rxjs';

const ticks$ = interval(1_000).pipe(
  shareReplay({ bufferSize: 1, refCount: false })
);

const subscription = ticks$.subscribe();
subscription.unsubscribe();

// Dù không còn consumer, upstream interval có thể vẫn đang chạy.
```

Nếu nguồn không bao giờ complete, upstream có thể tiếp tục dùng CPU, giữ timer, kết nối hoặc tài nguyên không cần thiết. `bufferSize: 1` chỉ giới hạn số giá trị được replay, **không** ngăn upstream chạy mãi.

Đây là một nguồn rò rỉ tài nguyên điển hình khi dùng `shareReplay(1)` mặc định cho các stream sống lâu:

```ts
// Dễ bỏ sót rủi ro: shareReplay(1) mặc định không refCount.
const longLived$ = interval(1_000).pipe(shareReplay(1));
```

Nên cân nhắc `shareReplay({ bufferSize: 1, refCount: true })` nếu vòng đời công việc thực sự cần gắn với số người quan sát.

## 5. Ngoại lệ cực kỳ quan trọng: upstream đã complete

Không nên suy luận rằng `refCount: true` có nghĩa **“người cuối unsubscribe thì cache luôn bị xóa”**.

Với hành vi `shareReplay` của RxJS 7, khi upstream **đã complete thành công**, replay buffer có thể được **giữ lại cho subscriber đến sau**. `refCount: true` chủ yếu quyết định có unsubscribe khỏi một **upstream chưa complete** khi không còn subscriber hay không.

Ví dụ:

```ts
import { defer, of, shareReplay } from 'rxjs';

let sourceStarts = 0;

const cachedOnce$ = defer(() => {
  sourceStarts++;
  return of('Hồ sơ U01');
}).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

cachedOnce$.subscribe(value => console.log('A:', value));
cachedOnce$.subscribe(value => console.log('B:', value));

console.log(sourceStarts); // 1

// A: Hồ sơ U01
// B: Hồ sơ U01
```

`of(...)` phát và complete đồng bộ trong subscription đầu tiên. Subscription B đến sau vẫn được replay giá trị thành công; nguồn **không** chạy lại.

Tương tự, sau khi một HTTP GET đã nhận response và complete, subscriber tiếp theo vào **cùng Observable đã được `shareReplay`** có thể nhận lại response mà không gửi GET mới, **dù cấu hình `refCount: true`**.

### 5.1. Ngắt trước completion và ngắt sau completion khác nhau

| Điều kiện | `refCount: true` | `refCount: false` |
|---|---|---|
| Mọi subscriber rời khi upstream **chưa complete** | Unsubscribe upstream; lần đăng ký mới có thể kích hoạt lại nguồn | Upstream tiếp tục; khi subscriber mới đến có thể dùng cùng vòng đang chạy |
| Upstream đã **complete thành công** | Có thể replay giá trị đệm cho subscriber sau; không tự refetch chỉ vì refCount về 0 | Tương tự: giữ buffer của nguồn đã complete |
| Upstream phát **error** | `shareReplay` thông thường reset để lần đăng ký sau có thể subscribe lại nguồn | Cũng reset sau error theo cơ chế mặc định |
| Upstream vô hạn, không có subscriber | Không tiếp tục giữ upstream subscription | Có thể tiếp tục chạy vô hạn |

**Hệ quả thiết kế:** chọn `refCount: true` cho HTTP không có nghĩa “mỗi lần component mở lại đều tự tải mới”. Nếu service vẫn giữ **cùng Observable đã hoàn tất**, nó vẫn có thể phát lại response cũ. Muốn làm mới cần **invalidation/refetch có chủ đích**.

## 6. `shareReplay` không phải bộ nhớ cache nghiệp vụ đầy đủ

Một cache ứng dụng thường cần nhiều chính sách hơn chỉ “nhớ giá trị mới nhất”.

| Câu hỏi cache | `shareReplay` tự trả lời? | Ai cần quyết định? |
|---|---|---|
| Nhiều subscriber dùng chung một upstream đang chạy? | Có, trong cùng Observable | Vị trí tạo/chia sẻ Observable |
| Subscriber đến muộn nhận lại giá trị đã phát? | Có, trong giới hạn buffer | `bufferSize`/`windowTime` |
| Khi không ai nghe, ngắt nguồn chưa complete? | Có thể | `refCount` |
| Dữ liệu có cũ sau 30 giây không? | **Không đủ** | TTL, invalidation, refetch |
| Sau POST sửa dữ liệu, GET cache có cần làm mới? | **Không** | Mutation/invalidation policy |
| Có tách cache theo `userId`/tenant/query/role không? | **Không** | Cache key và phạm vi quyền truy cập |
| Có nên dùng stale-while-revalidate? | **Không** | Data-access layer/Store/query layer |
| Có cần giữ cache qua reload trang hoặc nhiều tab? | **Không** | Storage/backend riêng, cân nhắc bảo mật |

Cache có thể chứa thông tin nhạy cảm của người dùng, vì vậy dữ liệu phải có **khóa phù hợp quyền truy cập** và chính sách xóa khi logout/đổi tenant. Một singleton service `providedIn: 'root'` có thể sống lâu hơn một trang; không nên dùng cache root không phân biệt user với thông tin riêng tư.

### Khi nào nên dùng `bufferSize: 1`?

- Một HTTP GET chỉ phát **một response body**.
- Một nguồn trạng thái cần giữ **snapshot mới nhất** cho subscriber đến muộn.
- Một polling nhiều emission mà UI chỉ cần kết quả gần nhất, **và đã quản lý vòng đời upstream**.

### Khi nào cân nhắc `bufferSize > 1`?

- UI thực sự cần vài lần thay đổi gần nhất để hiển thị lịch sử ngắn.
- Consumer đến muộn cần một chuỗi emission trước đó để dựng ngữ cảnh.
- Đã xác định rõ **giới hạn bộ nhớ** và việc replay không làm lặp tác dụng phụ.

Không tăng `bufferSize` chỉ để “cache tốt hơn”: buffer lớn hơn giữ nhiều object/array hơn, có thể tốn bộ nhớ đáng kể.

## 7. Angular: chia sẻ HTTP GET giữa nhiều component bằng một service

Ví dụ một trang có header, sidebar và tab chi tiết cùng cần hồ sơ `U01`. Nếu mỗi component tự gọi `http.get(...)`, rất dễ tạo nhiều HTTP request. Service có thể giữ **một Observable theo khóa** để mọi consumer cùng lấy lại một nguồn.

### 7.1. Service giữ cache theo `profileId`

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, shareReplay } from 'rxjs';

export interface Profile {
  id: string;
  displayName: string;
  role: string;
}

@Injectable({ providedIn: 'root' })
export class ProfileQueryService {
  private readonly http = inject(HttpClient);

  // Cache theo ID. Với dữ liệu phân quyền thực tế còn cần
  // khóa theo user/tenant hoặc clear cache khi phiên đổi.
  private readonly entries = new Map<string, Observable<Profile>>();

  getProfile$(profileId: string): Observable<Profile> {
    const existing = this.entries.get(profileId);
    if (existing) return existing;

    const request$ = this.http.get<Profile>(
      '/api/profiles/' + encodeURIComponent(profileId)
    ).pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );

    this.entries.set(profileId, request$);
    return request$;
  }

  invalidateProfile(profileId: string): void {
    this.entries.delete(profileId);
  }

  clear(): void {
    this.entries.clear();
  }
}
```

Giả định Angular đã cấu hình `provideHttpClient()` và API trả đúng kiểu `Profile`.

**Cách hoạt động:**

1. Component A gọi `getProfile$('U01')`: service chưa có entry nên tạo HTTP Observable đã được `shareReplay` và lưu vào `Map`.
2. Component B gọi cùng ID: nhận **đúng Observable object** đã lưu.
3. Nếu A và B subscribe khi request còn pending, họ dùng chung một subscription tới HTTP.
4. Nếu B subscribe sau khi HTTP đã complete thành công, B được replay response đang có trong buffer mà không tạo request mới.
5. Nếu cả A và B rời trang **trước khi request complete**, `refCount: true` ngắt subscription HTTP upstream. Entry vẫn giữ **Observable wrapper**, nhưng lần subscriber mới đến có thể tạo một upstream subscription/HTTP mới.
6. `invalidateProfile('U01')` **xóa tham chiếu trong Map** cho các lời gọi get tiếp theo. Nó không tự hủy các subscription cũ đang giữ Observable trước khi invalidate.

**Lưu ý về scope:** `providedIn: 'root'` cho một instance theo ứng dụng/injector root. Nếu service bị cấp riêng ở `providers` của từng component, A và B có thể nhận **hai Map** và hai Observable độc lập; cache không còn được chia sẻ như dự định. Ngược lại, lưu cache root cho dữ liệu riêng tư đòi hỏi invalidate khi logout/đổi tài khoản.

### 7.2. Component đọc state bằng `toSignal`

Một component có ID từ route; route có thể đổi mà component không bị destroy. Ta vừa cần **chuyển từ ID cũ sang ID mới**, vừa cần chia sẻ HTTP cho nhiều component cùng quan tâm tới ID mới.

```ts
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap
} from 'rxjs';
import { ProfileQueryService, Profile } from './profile-query.service';

type ProfileState =
  | { kind: 'missing-id' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; profile: Profile }
  | { kind: 'error'; id: string; message: string };

@Component({
  selector: 'app-profile-panel',
  standalone: true,
  template: `
    @switch (state().kind) {
      @case ('missing-id') { <p>Thiếu ID hồ sơ.</p> }
      @case ('loading') { <p>Đang tải...</p> }
      @case ('ready') { <p>{{ displayName() }}</p> }
      @case ('error') { <p>Không đọc được hồ sơ.</p> }
    }
  `
})
export class ProfilePanelComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly queries = inject(ProfileQueryService);

  readonly state = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('profileId')),
      distinctUntilChanged(),
      switchMap(id =>
        id === null
          ? of({ kind: 'missing-id' } as const)
          : this.queries.getProfile$(id).pipe(
              map(profile => ({
                kind: 'ready' as const,
                id,
                profile
              })),
              catchError(() =>
                of({
                  kind: 'error' as const,
                  id,
                  message: 'Tải hồ sơ thất bại'
                })
              ),
              startWith({ kind: 'loading' as const, id })
            )
      )
    ),
    { initialValue: { kind: 'missing-id' } as const }
  );

  readonly displayName = computed(() => {
    const current = this.state();
    return current.kind === 'ready'
      ? current.profile.displayName
      : '';
  });
}
```

Trong ví dụ:

- `route.paramMap` phát ID mới mỗi khi route param đổi.
- `switchMap` ngừng theo dõi hồ sơ cũ và subscribe nguồn hồ sơ mới.
- `ProfileQueryService` bảo đảm các consumer cùng ID dùng chung một Observable đã `shareReplay`.
- `toSignal` giữ **giá trị state hiện tại** cho template, tự dọn subscription theo vòng đời component trong injection context.
- `computed` suy ra tên hiển thị từ state; nó không tự kích hoạt thêm HTTP request.
- `catchError` xử lý lỗi ở **consumer**. Cache service không bị biến thành “dữ liệu hồ sơ rỗng” chỉ vì API lỗi.

Cần hiểu rõ: khi một consumer đổi ID, `switchMap` unsubscribe khỏi Observable chia sẻ của ID cũ **chỉ đối với consumer đó**. Nếu một consumer khác vẫn subscribe ID cũ, HTTP cũ không bị hủy vì `refCount` vẫn lớn hơn 0. Đây chính là ngữ nghĩa sharing.

## 8. Invalidation: làm mới dữ liệu sau mutation hoặc khi TTL hết hạn

`shareReplay` không biết một lần `PATCH /api/profiles/U01` đã cập nhật dữ liệu ở server. Sau một mutation thành công, nếu không invalidate, các subscriber mới vẫn có thể thấy giá trị cache cũ từ GET đã hoàn tất.

Ví dụ đơn giản theo chính sách “sửa thành công thì bỏ entry cache”:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, tap } from 'rxjs';
import { ProfileQueryService } from './profile-query.service';

interface Profile {
  id: string;
  displayName: string;
  role: string;
}

// Ví dụ logic thêm vào một facade/service có quyền gọi
// ProfileQueryService và HttpClient.
@Injectable({ providedIn: 'root' })
export class ProfileMutationService {
  private readonly http = inject(HttpClient);
  private readonly query = inject(ProfileQueryService);

  renameProfile$(id: string, displayName: string): Observable<Profile> {
    return this.http.patch<Profile>(
      '/api/profiles/' + encodeURIComponent(id),
      { displayName }
    ).pipe(
      tap(() => this.query.invalidateProfile(id))
    );
  }
}
```

`tap` chỉ chạy khi **mutation Observable được subscribe và phát response**. Việc xóa entry làm **những lần get mới** tạo Observable mới; nó không tự gửi dữ liệu mới tới component đang giữ subscription của request cũ đã complete.

Nếu UI hiện tại cần làm mới ngay, ứng dụng còn phải có **trigger refetch** hoặc cập nhật Store/Signal phù hợp sau mutation. Không nên coi `Map.delete` là sự kiện phát tới các subscriber đã đăng ký.

### 8.1. TTL phải được thiết kế ở lớp cache

Một chính sách TTL có thể lưu cả thời điểm hết hạn và Observable:

```ts
import { Observable, shareReplay } from 'rxjs';

interface CacheEntry<T> {
  expiresAt: number;
  value$: Observable<T>;
}

// Minh họa logic bên trong service:
// private cache = new Map<string, CacheEntry<Profile>>();

getFreshProfile$(id: string): Observable<Profile> {
  const now = Date.now();
  const hit = this.cache.get(id);

  if (hit && now < hit.expiresAt) {
    return hit.value$;
  }

  const value$ = this.http.get<Profile>(
    '/api/profiles/' + encodeURIComponent(id)
  ).pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  this.cache.set(id, {
    expiresAt: now + 30_000,
    value$
  });

  return value$;
}
```

Đây là **cấu trúc minh họa trong một service** đã có `this.http`, `this.cache`, không phải file TypeScript có thể dùng độc lập. Nó tạo Observable mới khi lời gọi `getFreshProfile$` xảy ra sau TTL, **không tự refetch khi đồng hồ đi qua 30 giây**. Ngoài ra, TTL ở đây tính từ **lúc tạo entry**, không phải lúc response được nhận; điều đó có thể hoặc không phù hợp với yêu cầu thực tế.

Với hệ thống sản xuất, phải xét thêm:

- Cache entry đang pending hết TTL có tạo request song song ngoài ý muốn không?
- Một response cũ đến sau khi entry đã bị thay có được phép ghi vào Store/UI mới không?
- Lỗi có khiến entry cần bị xóa sớm không?
- TTL theo thời điểm **khởi động request** hay theo thời điểm **đã nhận dữ liệu thành công**?
- Có yêu cầu stale-while-revalidate hoặc làm mới nền không?
- Cache có bị lẫn giữa tenant/tài khoản hoặc tham số phân trang/lọc không?

Không dùng `windowTime: 30_000` thay thế tất cả câu hỏi trên; `windowTime` chỉ nói về tuổi **giá trị replay**, không phải thời điểm tạo một HTTP mới.

## 9. Chia sẻ một polling stream có nhiều lần phát

Với HTTP GET, upstream thường complete. Nhưng với **polling** hoặc các nguồn thời gian, upstream có thể chạy liên tục. `refCount` trở nên quan trọng hơn.

```ts
import {
  catchError, exhaustMap, of, shareReplay, timer
} from 'rxjs';

// http: HttpClient đã inject.
const sharedPolling$ = timer(0, 5_000).pipe(
  exhaustMap(() =>
    http.get<{ status: string }>('/api/reports/R01/status').pipe(
      catchError(() => of({ status: 'UNKNOWN' }))
    )
  ),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Giả định đây là **một instance Observable được giữ ở service/facade**, không được tạo lại trong getter mỗi lần consumer gọi. Hai component cùng subscribe sẽ:

1. Dùng chung **một timer upstream** và các HTTP request do timer phát.
2. Subscriber đến sau nhận snapshot status gần nhất (nếu có), rồi tiếp tục nhận update mới.
3. Khi consumer đầu rời đi, consumer còn lại vẫn giữ polling hoạt động.
4. Khi consumer cuối rời đi trước khi nguồn complete, `refCount: true` ngắt timer và inner HTTP hiện tại.
5. Khi subscriber mới tới sau đó, nguồn được tạo lại và tải lại trạng thái từ server.

**Không nên dùng `shareReplay(1)` mặc định cho polling vô hạn** rồi kỳ vọng component cuối rời đi sẽ làm timer tự ngừng. Cần chọn `refCount: true`, hoặc sở hữu explicit subscription/teardown ở một service có vòng đời được kiểm soát.

### 9.1. `shareReplay` đặt sau HTTP hay sau timer?

Hai vị trí có ý nghĩa khác nhau.

```ts
// A: cache một HTTP Observable cụ thể:
const once$ = http.get('/api/status').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

// B: chia sẻ TOÀN BỘ vòng polling:
const poll$ = timer(0, 5_000).pipe(
  exhaustMap(() => http.get('/api/status')),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

A chia sẻ/có thể replay **một lần GET**, không biến GET thành polling.

B chia sẻ **timer và toàn bộ chuỗi GET lặp lại** nếu consumer dùng chung `poll$`. `shareReplay` ở cuối cho phép subscriber đến muộn thấy kết quả lần poll gần nhất.

### 9.2. Trạng thái terminal và vòng đời cache

Nếu backend trả trạng thái `DONE`, một polling thông thường nên dừng. Có thể dùng `takeWhile(predicate, true)` trước `shareReplay` để **vẫn phát status cuối** rồi complete:

```ts
import { takeWhile } from 'rxjs';

const pollUntilDone$ = timer(0, 5_000).pipe(
  exhaustMap(() => http.get<{ status: string }>('/api/status')),
  takeWhile(result => result.status !== 'DONE', true),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Sau khi nguồn complete, buffer `DONE` được giữ để subscriber muộn nhận lại; đây có thể là ý định chính xác nếu `DONE` là trạng thái cuối không thay đổi. Nếu trạng thái terminal cũng có thể bị cập nhật hoặc user bắt đầu một job mới với cùng khóa, cần một cache key mới/invalidation.

## 10. Lỗi, `catchError` và cơ chế reset của `shareReplay`

Với RxJS 7, `shareReplay` thông thường **reset sau lỗi upstream**, nên một subscription về sau có thể khiến nguồn được đăng ký lại. Tuy nhiên, một lỗi vẫn kết thúc những subscriber hiện có; không nên dựa vào “reset” để tự động retry trong cùng subscription.

```ts
import { defer, shareReplay, throwError } from 'rxjs';

let attempts = 0;

const request$ = defer(() => {
  attempts++;
  return throwError(() => new Error('Offline'));
}).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

request$.subscribe({
  error: error => console.log('A lỗi:', error.message)
});

request$.subscribe({
  error: error => console.log('B lỗi:', error.message)
});

console.log(attempts); // 2: nguồn được subscribe lại sau lỗi.
```

Hai subscribe lần lượt trong ví dụ; nguồn lỗi đồng bộ nên khi B subscribe, cơ chế chia sẻ đã reset. Với nhiều subscriber **đồng thời trước khi một request bất đồng bộ lỗi**, họ có thể dùng chung request rồi cùng nhận lỗi.

### 10.1. Đặt `catchError` ở đâu?

Nếu đặt `catchError` **trước** `shareReplay` và đổi lỗi thành dữ liệu dự phòng:

```ts
import { catchError, of, shareReplay } from 'rxjs';

const cachedProducts$ = http.get<string[]>('/api/products').pipe(
  catchError(() => of([] as string[])),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

thì `[]` trở thành **một kết quả thành công của Observable thay thế**, rồi complete và được cache. Subscriber đến sau có thể nhận `[]` mãi trong đời Observable đó, dù API đã phục hồi. Nếu mảng rỗng có thể là “không có sản phẩm” thực, cách này còn làm mất phân biệt **rỗng hợp lệ** với **lỗi tải**.

Nếu muốn mỗi consumer xử lý lỗi theo UI của mình, thường để `shareReplay` trong data-access source và `catchError` ở **phía consumer**:

```ts
import { catchError, map, of, shareReplay } from 'rxjs';

const sharedProducts$ = http.get<string[]>('/api/products').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

const viewState$ = sharedProducts$.pipe(
  map(products => ({ kind: 'ready' as const, products })),
  catchError(() =>
    of({ kind: 'error' as const, message: 'Không tải được' })
  )
);
```

Dù chia sẻ nguồn, mỗi consumer có thể chọn UI/error mapping phù hợp. Một lần upstream lỗi vẫn khiến subscription hiện tại kết thúc; **refetch** phải có subscription mới hoặc trigger phù hợp.

Nếu một polling cần tiếp tục sau lỗi từng GET, đặt `catchError` **bên trong inner HTTP của `exhaustMap`**, để một lỗi không kết thúc cả vòng timer và không làm mất cache/stream theo chính sách quan sát liên tục.

## 11. `shareReplay` và NgRx Store: chia sẻ request khác lưu state

NgRx thường đã có **Store** làm nguồn sự thật cho trạng thái client; selectors hoặc `selectSignal` là cách đọc state hiện tại. Không nên thêm `shareReplay(1)` vô điều kiện lên mọi selector chỉ vì nhiều component đọc cùng Store.

Ví dụ một luồng Effect:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import { catchError, exhaustMap, map, of } from 'rxjs';

interface Profile {
  id: string;
  name: string;
}

export const profileLoadRequested = createAction(
  '[Profile] Load Requested',
  props<{ id: string }>()
);

export const profileLoadSucceeded = createAction(
  '[Profile API] Load Succeeded',
  props<{ profile: Profile }>()
);

export const profileLoadFailed = createAction(
  '[Profile API] Load Failed',
  props<{ message: string }>()
);

@Injectable()
export class ProfileEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(profileLoadRequested),
      exhaustMap(({ id }) =>
        this.http.get<Profile>(
          '/api/profiles/' + encodeURIComponent(id)
        ).pipe(
          map(profile => profileLoadSucceeded({ profile })),
          catchError(() =>
            of(profileLoadFailed({ message: 'Tải hồ sơ thất bại' }))
          )
        )
      )
    )
  );
}
```

Đây là một **Effect minh họa**. `exhaustMap` sẽ bỏ mọi action tải hồ sơ mới khi request trước chưa xong, kể cả action có ID khác; sản phẩm có thể cần `switchMap` cho hồ sơ đang chọn hoặc cơ chế concurrency theo ID. `shareReplay` không giải quyết bài toán action nào được chấp nhận.

Khi reducers nhận `profileLoadSucceeded`, Store có thể giữ `Profile`; component đọc bằng selector/`selectSignal`. Khi Store là nguồn sự thật, có thể không cần cache response HTTP bằng `shareReplay` nữa, trừ khi data-access được nhiều luồng độc lập dùng trước khi dispatch hoặc có lý do rõ ràng để deduplicate in-flight requests.

### Khi nào phối hợp Store và `shareReplay` hợp lý?

- **Trước Store:** một data-access service cache theo ID, nhiều consumer/effect thật sự cùng dùng nguồn HTTP đó; cần cơ chế invalidation chung.
- **Trong Store:** lưu entities và trạng thái tải theo ID, điều khiển refresh/TTL qua action/reducer/effect; selector phục vụ UI. Tránh tạo hai cache không đồng bộ.
- **Ngoài Store:** component độc lập đọc một Observable shared rồi chuyển sang Signal; phù hợp với dữ liệu cục bộ, không cần giao thức actions phức tạp.

**Nguyên tắc:** quyết định **ai sở hữu dữ liệu hiện tại** và **ai sở hữu vòng đời network** trước khi thêm một lớp `shareReplay`. Tránh một cache service giữ “profile cũ” trong khi NgRx Store đã nhận “profile mới” mà hai lớp không có cơ chế đồng bộ.

## 12. Các bẫy cần nhận diện trước khi đưa vào production

| Bẫy | Vì sao nguy hiểm? | Cách tiếp cận |
|---|---|---|
| Tạo `http.get(...).pipe(shareReplay(...))` **mỗi lần gọi getter** | Mỗi lần tạo ra **một Observable khác**, không có sharing giữa các lời gọi | Lưu một Observable ở property/Map theo khóa |
| Dùng `shareReplay(1)` trên `interval` vô hạn | `refCount` mặc định là `false`; timer có thể tiếp tục khi không ai nghe | Cấu hình `refCount: true` hoặc lifecycle riêng |
| Tin `refCount: true` xóa cache HTTP đã complete | Buffer completed source có thể được replay về sau | Invalidate/tạo Observable mới có chủ đích |
| Dùng `windowTime` làm TTL tự refetch | Nó chỉ loại giá trị quá tuổi khỏi buffer | Quản lý thời hạn và trigger GET mới |
| Đặt `catchError(() => of([]))` trước `shareReplay` | Có thể cache kết quả rỗng giả và che lỗi thật | State lỗi có kiểu, xử lý đúng vị trí |
| Đặt `bufferSize` lớn với event stream vô hạn | Lưu nhiều object/array, tốn bộ nhớ | Chọn bộ đệm tối thiểu theo UX |
| Cache keyed chỉ bằng ID nhưng dữ liệu phụ thuộc tenant/user/filter | Rò dữ liệu hoặc trả sai quyền/nội dung | Key đủ bối cảnh, clear khi logout/đổi quyền |
| Invalidate Map rồi tưởng subscriber cũ tự có dữ liệu mới | Subscriber đang giữ Observable cũ không tự resubscribe | Trigger refresh, selector/Signal update |
| Thêm `shareReplay` vào mọi action/command | Subscriber muộn có thể xử lý lại tác dụng phụ | Không replay command quan trọng như queue |
| Kỳ vọng chia sẻ qua nhiều tab/process | `shareReplay` chỉ tồn tại trong memory của instance ứng dụng | Backend cache/rate limiting hoặc cơ chế cross-tab riêng |
| Dựa vào unsubscribe để kết luận backend dừng request POST | Server có thể đã xử lý thao tác | Idempotency, API hủy, kiểm tra trạng thái |
| Dùng hai tầng cache Store và service không có quy tắc đồng bộ | Data bị stale hoặc cập nhật lệch nhau | Chọn source of truth, chính sách refresh rõ |

### Shared Observable không phải global singleton tự động

Cú pháp:

```ts
function getSharedProfile$() {
  return http.get('/api/profile').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

**không tự chia sẻ giữa hai lần gọi hàm**:

```ts
const a$ = getSharedProfile$();
const b$ = getSharedProfile$();

// a$ và b$ là hai Observable được tạo riêng;
// subscriber của chúng có thể tạo hai GET khác nhau.
```

Vấn đề nằm ở **quyền sở hữu và danh tính Observable**. Đặt `shareReplay` đúng nhưng tạo Observable mới mỗi lần vẫn không đạt mục tiêu deduplicate.

## 13. Kiểm thử cấu hình sharing và replay

Một bài kiểm thử tốt không chỉ khẳng định consumer nhận đúng dữ liệu mà phải kiểm tra **số lần subscribe nguồn**, **thời điểm ngắt nguồn** và **giá trị nào được replay**.

### 13.1. Hai consumer cùng dùng một upstream

```ts
import {
  Observable, Subject, shareReplay
} from 'rxjs';

describe('shareReplay - sharing', () => {
  it('chia sẻ một upstream và replay giá trị gần nhất', () => {
    const events$ = new Subject<number>();
    let starts = 0;
    let stops = 0;

    const source$ = new Observable<number>(subscriber => {
      starts++;
      const inner = events$.subscribe(subscriber);
      return () => {
        stops++;
        inner.unsubscribe();
      };
    });

    const shared$ = source$.pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );

    const a: number[] = [];
    const b: number[] = [];

    const subA = shared$.subscribe(value => a.push(value));
    events$.next(10);

    const subB = shared$.subscribe(value => b.push(value));
    expect(b).toEqual([10]); // Replay cho B.

    events$.next(20);
    expect(a).toEqual([10, 20]);
    expect(b).toEqual([10, 20]);
    expect(starts).toBe(1);

    subA.unsubscribe();
    expect(stops).toBe(0); // B vẫn quan sát.

    subB.unsubscribe();
    expect(stops).toBe(1); // refCount về 0, ngắt upstream.
  });
});
```

### 13.2. Hoàn tất rồi vẫn replay khi `refCount: true`

```ts
import { defer, of, shareReplay } from 'rxjs';

it('giữ giá trị của nguồn đã complete', () => {
  let starts = 0;
  const cached$ = defer(() => {
    starts++;
    return of('U01');
  }).pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  const a: string[] = [];
  const b: string[] = [];

  cached$.subscribe(value => a.push(value));
  cached$.subscribe(value => b.push(value));

  expect(starts).toBe(1);
  expect(a).toEqual(['U01']);
  expect(b).toEqual(['U01']);
});
```

### 13.3. `refCount: false` giữ upstream sống khi không ai nghe

```ts
import {
  Observable, Subject, shareReplay
} from 'rxjs';

it('không tự ngắt upstream vô hạn khi refCount false', () => {
  const events$ = new Subject<number>();
  let stops = 0;

  const source$ = new Observable<number>(subscriber => {
    const sub = events$.subscribe(subscriber);
    return () => {
      stops++;
      sub.unsubscribe();
    };
  });

  const shared$ = source$.pipe(
    shareReplay({ bufferSize: 1, refCount: false })
  );

  const first = shared$.subscribe();
  first.unsubscribe();
  expect(stops).toBe(0); // Vẫn còn upstream.

  events$.next(99);
  const later: number[] = [];
  const lateSub = shared$.subscribe(value => later.push(value));
  expect(later).toEqual([99]);

  // Kết thúc upstream để không giữ tài nguyên sau test.
  events$.complete();
  lateSub.unsubscribe();
  expect(stops).toBe(1);
});
```

### 13.4. Kiểm tra hủy HTTP khi không còn subscriber

`HttpTestingController` giúp xác minh một Observable HTTP chia sẻ chỉ tạo một request và có thể bị cancel khi tất cả consumer unsubscribe **trước khi response đến**:

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { shareReplay } from 'rxjs';

it('chỉ một GET và hủy khi refCount về 0 trước response', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);

  const shared$ = http.get<{ id: string }>('/api/item').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  const subA = shared$.subscribe();
  const subB = shared$.subscribe();

  const req = httpMock.expectOne('/api/item'); // Không có GET thứ hai.
  subA.unsubscribe();
  expect(req.cancelled).toBeFalse();

  subB.unsubscribe();
  expect(req.cancelled).toBeTrue();

  // Request đã chủ động hủy trong test.
  httpMock.verify({ ignoreCancelled: true });
});
```

Với test cache **sau hoàn tất**, thay vì unsubscribe trước response, hãy `req.flush({ id: 'U01' })`, rồi subscribe consumer mới và dùng `httpMock.expectNone('/api/item')` để xác nhận không tạo GET thứ hai.

### 13.5. Kiểm thử biến thể reset sau khi refCount về 0

Khi nguồn **chưa complete**, có thể kiểm tra vòng subscribe mới không nhận buffer cũ từ vòng đã bị ngắt:

```ts
import { Subject, shareReplay } from 'rxjs';

it('tạo vòng chia sẻ mới sau khi tất cả rời khi nguồn chưa complete', () => {
  const source$ = new Subject<number>();
  const shared$ = source$.pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  const first: number[] = [];
  const subA = shared$.subscribe(value => first.push(value));

  source$.next(1);
  subA.unsubscribe();

  const second: number[] = [];
  const subB = shared$.subscribe(value => second.push(value));

  expect(first).toEqual([1]);
  expect(second).toEqual([]); // Không replay giá trị vòng đã reset.

  source$.next(2);
  expect(second).toEqual([2]);
  subB.unsubscribe();
});
```

Với stream có thời gian, dùng `TestScheduler` để kiểm tra lịch subscribe/unsubscribe, giá trị replay và thời điểm reset; không cần ngủ thật vài giây trong unit test. Trong Angular, thêm test route param đổi khi hai component đang dùng chung cache, mutation invalidate, logout clear và response cũ đến sai thứ tự.

## 14. Bài tập tự thực hành

### Bài A — Subscriber đến muộn nhận gì?

```ts
import { of, shareReplay } from 'rxjs';

const source$ = of(1, 2, 3, 4).pipe(
  shareReplay({ bufferSize: 2, refCount: true })
);

const a: number[] = [];
const b: number[] = [];

source$.subscribe(value => a.push(value));
source$.subscribe(value => b.push(value));
```

Hãy dự đoán `a`, `b` và số lần upstream `of` được subscribe.

<details>
<summary>Đáp án bài A</summary>

`a = [1, 2, 3, 4]`, `b = [3, 4]`. `of` đã complete đồng bộ ở subscription đầu. `shareReplay` giữ tối đa hai giá trị cuối và phát lại cho B; upstream chỉ được subscribe **một lần**.

</details>

### Bài B — Thay đổi `refCount` có ảnh hưởng gì?

Một nguồn `interval(1000)` chạy vô hạn. Subscriber A đăng ký, nhận vài giá trị rồi unsubscribe; không còn subscriber nào. So sánh:

```ts
const x$ = interval(1000).pipe(shareReplay(1));

const y$ = interval(1000).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

<details>
<summary>Đáp án bài B</summary>

`x$` dùng `refCount: false` theo hành vi mặc định, vì vậy upstream interval **có thể tiếp tục chạy** dù A đã rời đi. `y$` dùng `refCount: true`; khi không còn subscriber trước khi nguồn complete, upstream bị unsubscribe. Nếu có subscriber mới sau đó, `y$` tạo vòng interval mới và không replay buffer từ vòng đã reset.

</details>

### Bài C — Vì sao cache không được chia sẻ?

```ts
getUsers$() {
  return this.http.get('/api/users').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Hai component gọi `getUsers$()` mỗi component một lần. Vì sao vẫn có thể có hai GET? Hãy đề xuất cách sửa.

<details>
<summary>Đáp án bài C</summary>

Mỗi lần gọi `getUsers$()` tạo một **Observable mới**, có `shareReplay` riêng, nên không chia sẻ upstream giữa hai lời gọi. Có thể giữ một property:

```ts
private readonly users$ = this.http.get('/api/users').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

getUsers$() {
  return this.users$;
}
```

Nếu cần nhiều bộ dữ liệu theo ID/filter, dùng `Map<key, Observable<T>>` và invalidation thích hợp. Khi dữ liệu đã complete, cache có thể tồn tại lâu; thêm chính sách làm mới sau mutation/TTL.

</details>

### Bài D — Chọn cấu hình và vòng đời

Một màn hình theo dõi trạng thái job mỗi 5 giây. Hai widget cùng theo dõi, có thể được ẩn/hiện độc lập. Job có thể chuyển sang `DONE`. Hãy chọn:

1. `bufferSize` nào nếu widget đến muộn chỉ cần trạng thái mới nhất?
2. `refCount` nào nếu không muốn polling tiếp tục khi cả hai widget đều rời đi?
3. Khi nhận `DONE`, vòng polling cần làm gì?
4. Nếu user bắt đầu **job mới với cùng khóa cũ**, cần làm gì với cache?
5. Nếu widget A unsubscribe trong khi B vẫn đang theo dõi, request HTTP hiện tại có bị hủy không?

<details>
<summary>Gợi ý bài D</summary>

1. `bufferSize: 1`.
2. `refCount: true`, với điều kiện cả hai widget subscribe **cùng một Observable** do một facade/service giữ.
3. Nên phát `DONE` rồi complete theo điều kiện nghiệp vụ, ví dụ `takeWhile(status => status !== 'DONE', true)` đặt trước `shareReplay`.
4. Tạo cache entry/observable theo job ID hoặc request version mới; invalidate cache cũ khi ngữ nghĩa dữ liệu thay đổi.
5. **Không**, nếu B vẫn đang subscribe cùng vòng: refCount chưa về 0, upstream tiếp tục phục vụ B.

</details>

## 15. Checklist chọn `shareReplay`

- [ ] Có cần **một upstream subscription chia sẻ** giữa nhiều consumer không? Hay chỉ cần mỗi consumer chạy riêng?
- [ ] Mọi consumer có thực sự lấy **cùng một Observable object** không?
- [ ] Subscriber đến muộn cần **bao nhiêu giá trị gần nhất**? `bufferSize: 1` đã đủ chưa?
- [ ] Nguồn là HTTP hữu hạn đã complete hay `interval`/WebSocket/polling còn sống?
- [ ] Khi consumer cuối rời đi **trước completion**, upstream có nên dừng không? Cấu hình `refCount` đã đúng chưa?
- [ ] Đã hiểu `refCount: true` **không tự xóa cache của nguồn đã complete** chưa?
- [ ] Có đang dùng `shareReplay(1)` trên nguồn vô hạn mà quên `refCount: false` mặc định không?
- [ ] Có vô tình dùng `windowTime` như cơ chế TTL tự tạo request mới không?
- [ ] Cache key đã tính đến ID, query, tenant, tài khoản và quyền truy cập chưa?
- [ ] Khi mutation thành công/logout/đổi tenant, cache được invalidate đúng lúc chưa?
- [ ] Consumer đang mở có được thông báo dữ liệu mới sau invalidation, hay chỉ những consumer đến sau mới refetch?
- [ ] Có xử lý lỗi API tách khỏi dữ liệu rỗng hợp lệ và tránh cache fallback sai không?
- [ ] Có cần một nguồn sự thật duy nhất giữa data-access cache, Signal và NgRx Store không?
- [ ] Với stream polling, có điểm dừng terminal, teardown và cache sharing theo scope đúng chưa?
- [ ] Đã kiểm thử số request/upstream subscribe, replay khi đến muộn, reset khi refCount về 0, cache sau complete và invalidation chưa?

**Ghi nhớ:** **`bufferSize` quyết định bao nhiêu giá trị `next` được replay; `refCount` quyết định liệu upstream đang chạy có bị unsubscribe khi không còn consumer hay không.** Với HTTP GET hữu hạn, `shareReplay({ bufferSize: 1, refCount: true })` thường giúp deduplicate và replay response, nhưng nguồn **đã complete vẫn có thể giữ cache**. Với polling vô hạn, `refCount: true` giúp ngừng upstream khi người quan sát cuối rời đi. Trong Angular, điều quan trọng không kém cấu hình là **giữ đúng cùng Observable, chọn phạm vi service/Store, làm mới dữ liệu và dọn vòng đời subscription theo nghiệp vụ**.
