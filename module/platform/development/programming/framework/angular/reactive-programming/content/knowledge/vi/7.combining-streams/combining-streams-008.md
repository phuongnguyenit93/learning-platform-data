# Phân biệt combineLatest với forkJoin trên HTTP và luồng không hoàn tất

Trong ứng dụng Angular, có lúc ta cần đợi **hai HTTP request cùng hoàn tất** để mở một màn hình. Lúc khác, danh sách sản phẩm phải cập nhật mỗi khi **từ khóa hoặc danh mục** thay đổi. Cả hai đều là bài toán kết hợp Observable, nhưng một bài toán cần **snapshot cuối cùng**, còn bài toán kia cần **giá trị mới nhất theo thời gian**. Nếu chọn sai giữa `forkJoin` và `combineLatest`, một trang có thể chờ mãi, không phát dữ liệu, ghép response cũ với bộ lọc mới hoặc giữ các subscription không cần thiết.

Bài thuộc chương **Kết hợp luồng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm bài này là **phân biệt `combineLatest` với `forkJoin` trên HTTP và các nguồn không hoàn tất** dựa theo hợp đồng phát giá trị, hoàn tất, lỗi và hủy.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả điều kiện phát `next`, điều kiện `complete` của `combineLatest` và `forkJoin`.
2. Dự đoán kết quả khi các nguồn phát theo thứ tự khác nhau, có nhiều giá trị, hoàn tất rỗng hoặc không bao giờ hoàn tất.
3. Giải thích vì sao hai toán tử thường cho cùng một snapshot với `HttpClient.get` thông thường nhưng khác biệt rõ với `valueChanges`, selector NgRx và WebSocket.
4. Chọn toán tử cho **khởi tạo một lần**, **lọc dữ liệu tại client**, **tìm kiếm trên server** và **lấy snapshot từ store**.
5. Xử lý nguồn im lặng bằng `startWith` khi có giá trị mặc định hợp lệ, hoặc dùng `filter`, `take(1)` và `timeout` khi cần chờ dữ liệu hợp lệ.
6. Quản lý lỗi, hủy subscription, hủy HTTP cũ và kiểm thử chính xác thứ tự thông báo.

## 2. Hai hợp đồng thời gian khác nhau

**`combineLatest`** theo dõi giá trị mới nhất của từng nguồn. Nó chỉ bắt đầu phát khi **mọi nguồn đã có ít nhất một giá trị `next`**. Sau thời điểm đó, một `next` mới từ bất kỳ nguồn nào sẽ phát bộ giá trị tổng hợp mới.

**`forkJoin`** theo dõi giá trị cuối của từng nguồn, nhưng chỉ phát **một lần** khi **mọi nguồn đều đã `complete`** và mỗi nguồn có ít nhất một giá trị. Sau đó đầu ra cũng `complete`.

| Tiêu chí | `combineLatest` | `forkJoin` |
| --- | --- | --- |
| Mốc phát đầu tiên | Mỗi nguồn đã có một `next` | Tất cả nguồn đã `complete` và có dữ liệu |
| Số lần phát | Có thể nhiều lần | Tối đa một kết quả tổng hợp |
| Lưu giá trị nào | Giá trị mới nhất tại thời điểm phát | Giá trị cuối của mỗi nguồn |
| Có cần nguồn kết thúc mới phát? | Không | Có |
| Nguồn phát liên tục, không `complete` | Tiếp tục phát nếu đã đủ giá trị | Có thể chờ vô hạn |
| Nguồn chưa phát bất kỳ giá trị nào | Chưa thể phát bộ dữ liệu | Chưa thể phát kết quả |
| Một nguồn `complete` rỗng | Không thể phát bộ hợp lệ; đầu ra có thể chờ các nguồn khác hoàn tất | `complete` rỗng, không phát kết quả |
| Một nguồn `error` | Cả đầu ra lỗi nếu không bắt lỗi | Cả đầu ra lỗi nếu không bắt lỗi |
| Ý định điển hình | Trạng thái và bộ lọc thay đổi liên tục | Snapshot của các tác vụ hữu hạn |

Các toán tử nhận đầu vào dạng tuple hoặc object có tên trường:

```ts
import { combineLatest, forkJoin } from 'rxjs';

const current$ = combineLatest([a$, b$]);           // [A, B]
const final$ = forkJoin([a$, b$]);                   // [A, B]

const currentNamed$ = combineLatest({
  account: account$,
  flags: flags$
});                                                   // { account, flags }

const finalNamed$ = forkJoin({
  account: account$,
  flags: flags$
});                                                   // { account, flags }
```

Giả định `a$`, `b$`, `account$` và `flags$` đã được định nghĩa đúng kiểu. Trong dự án thực tế, object có tên trường giúp tránh nhầm thứ tự các kết quả.

### 2.1. Timeline cùng hai nguồn

`A1`, `A2`, `A3` và `B1`, `B2` lần lượt là thông báo `next`; `|` là `complete`.

```text
Thời điểm       t1     t2     t3     t4     t5     t6     t7
Nguồn A         A1            A2                  A3     |
Nguồn B                B1            B2     |

combineLatest          (A1,B1)(A2,B1)(A2,B2) (A3,B2)  |
forkJoin                                                 (A3,B2)|
```

Tại `t1`, `combineLatest` chưa có giá trị của B. Tại `t2`, nó phát cặp đầu tiên. Sau khi B `complete` ở `t5`, giá trị cuối `B2` vẫn có thể kết hợp với `A3` khi A phát tiếp. `forkJoin` phải đợi A `complete` ở `t7` và chỉ phát cặp cuối cùng.

```mermaid
flowchart LR
  A["Nguồn A"] --> CL["combineLatest: cần mỗi nguồn có giá trị"]
  B["Nguồn B"] --> CL
  CL --> LIVE["Phát lại khi có giá trị mới"]
  A --> FJ["forkJoin: chờ mọi nguồn hoàn tất"]
  B --> FJ
  FJ --> FINAL["Phát một snapshot cuối"]
```

**Điểm cốt lõi:** `combineLatest` trả lời “mỗi nguồn đang có giá trị nào?”; `forkJoin` trả lời “mỗi nguồn kết thúc với giá trị nào?”.

## 3. Hai HTTP request thông thường: trông giống nhau

`HttpClient.get<T>()` của Angular, khi dùng chế độ lấy body mặc định, thường tạo Observable lạnh: một subscription gửi request, nhận một response body rồi `complete` nếu thành công, hoặc `error` nếu thất bại.

```ts
import { HttpClient } from '@angular/common/http';
import { combineLatest, forkJoin } from 'rxjs';

interface Profile {
  id: string;
  name: string;
}

interface Permissions {
  canEdit: boolean;
}

const profile$ = http.get<Profile>('/api/profile');
const permissions$ = http.get<Permissions>('/api/permissions');

const bootstrap$ = forkJoin({
  profile: profile$,
  permissions: permissions$
});

const alsoOneResult$ = combineLatest({
  profile: profile$,
  permissions: permissions$
});
```

Với **hai HTTP body hữu hạn, mỗi nguồn phát đúng một lần**, kết quả thường giống nhau: cả hai đợi request còn lại có dữ liệu, phát một object rồi kết thúc. Tuy nhiên, `forkJoin` diễn đạt rõ mục tiêu “**chỉ dùng snapshot khi các tác vụ đã hoàn tất**”. Nếu một nguồn sau này thành luồng cập nhật liên tục, khác biệt không còn nhỏ.

Không được suy từ ví dụ rằng mọi Observable của `HttpClient` chỉ có một `next`. Với `observe: 'events'`, request có thể phát `Sent`, tiến độ và `Response`; interceptor tùy chỉnh cũng có thể thay đổi phát xạ. `combineLatest` có thể phát các tổ hợp trung gian sau khi mọi nguồn có sự kiện đầu tiên; `forkJoin` chỉ phát sự kiện cuối của mỗi nguồn sau khi tất cả complete. Nếu cần body, sử dụng Observable body hoặc lọc/ánh xạ đến `HttpResponse` phù hợp trước khi kết hợp.

### 3.1. Observable lạnh và request bị gọi lại

`http.get` **chưa gửi request khi chỉ khai báo**. Mỗi subscription độc lập vào `bootstrap$` có thể tạo một lượt request mới:

```ts
bootstrap$.subscribe(console.log); // Một lượt profile + permissions.
bootstrap$.subscribe(console.log); // Có thể tạo thêm một lượt nữa.
```

Muốn nhiều nơi cùng dùng một snapshot, cân nhắc store/cache hoặc `shareReplay` với chính sách làm mới và vòng đời rõ ràng. Chia sẻ Observable không đồng nghĩa có giao dịch “exactly once” phía server.

## 4. Nguồn dài hạn: khác biệt quyết định

Nhiều nguồn của Angular thường **không tự hoàn tất** trong thời gian component đang hoạt động:

- `FormControl.valueChanges` tiếp tục phát khi người dùng chỉnh form.
- NgRx `store.select(...)` tiếp tục phát khi state đổi.
- `BehaviorSubject`/`Subject` chỉ hoàn tất nếu được chủ động cho kết thúc.
- `ActivatedRoute.queryParamMap` phản ánh các thay đổi route.
- WebSocket hoặc `interval` có thể hoạt động liên tục.

### 4.1. Kết hợp cấu hình HTTP với một bộ lọc sống

```ts
import { combineLatest, forkJoin, startWith } from 'rxjs';

const settings$ = http.get<SearchSettings>('/api/search-settings');

const category$ = categoryControl.valueChanges.pipe(
  startWith(categoryControl.value)
);

const reactive$ = combineLatest({
  settings: settings$,
  category: category$
});

const waitingForever$ = forkJoin({
  settings: settings$,
  category: category$
});
```

Giả định `categoryControl` là form control non-nullable và `SearchSettings` đã được định nghĩa.

- `reactive$` có thể phát khi HTTP trả về, vì `startWith` đã cho `category$` một giá trị đầu tiên. Khi user đổi category, nó lại phát object với settings cuối cùng và category mới.
- `waitingForever$` vẫn chờ `category$` `complete`. Nếu control sống suốt vòng đời trang thì `forkJoin` chưa bao giờ có kết quả.
- `startWith` **không làm nguồn complete**. Nó chỉ bảo đảm có một giá trị ban đầu.

### 4.2. `combineLatest` cũng có thể chờ mãi nếu nguồn im lặng

```ts
import { combineLatest, NEVER, of } from 'rxjs';

const noValue$ = combineLatest([
  of('ready'),
  NEVER
]);
```

`NEVER` không phát `next`, `error` hoặc `complete`. `combineLatest` không thể tạo cặp đầu tiên nên không phát và không complete trong ví dụ này. Nếu chuyển sang Promise bằng `firstValueFrom(noValue$)`, lời gọi `await` có thể treo vô thời hạn nếu không đặt timeout.

`BehaviorSubject` thường phát ngay giá trị hiện tại cho subscriber, nhưng giá trị đó có thể là `null` hay trạng thái `loading`. Có **emission** chưa chắc có **giá trị hợp lệ về nghiệp vụ**.

### 4.3. Hai bộ lọc đang sống

```ts
import {
  combineLatest,
  distinctUntilChanged,
  map,
  startWith
} from 'rxjs';

const filters$ = combineLatest({
  query: queryControl.valueChanges.pipe(
    startWith(queryControl.value)
  ),
  category: categoryControl.valueChanges.pipe(
    startWith(categoryControl.value)
  )
}).pipe(
  map(({ query, category }) => ({
    query: query.trim(),
    category
  })),
  distinctUntilChanged(
    (a, b) =>
      a.query === b.query && a.category === b.category
  )
);
```

Mỗi khi **một trong hai form control** đổi, `combineLatest` phát bộ lọc mới nhất. `forkJoin` không phù hợp vì `valueChanges` không phải tác vụ hữu hạn. Để giảm request khi người dùng gõ nhanh, có thể thêm `debounceTime` sau khi ghép bộ lọc hoặc điều phối cập nhật cả form qua một action duy nhất.

## 5. Dùng `forkJoin` với snapshot của nguồn không hoàn tất

Đôi khi cần một snapshot từ NgRx selector cùng một HTTP request. Khi đó hãy biến selector sống thành Observable **hữu hạn**.

### 5.1. `take(1)` lấy phát xạ đầu tiên và complete

```ts
import { forkJoin, take } from 'rxjs';

const initial$ = forkJoin({
  currentUser: store.select(selectCurrentUser).pipe(take(1)),
  settings: http.get<Settings>('/api/settings')
});
```

`take(1)` phát giá trị đầu tiên rồi `complete` đầu ra, dù selector gốc không complete. Điều này cho phép `forkJoin` hoàn tất nếu HTTP cũng hoàn tất. Tuy nhiên, nếu selector phát `null` ban đầu rồi mới phát `User`, `take(1)` sẽ **chốt ngay `null`**.

### 5.2. Lọc trạng thái hợp lệ trước khi chốt

```ts
import { filter, forkJoin, take, timeout } from 'rxjs';

interface User {
  id: string;
}

const userOnce$ = store.select(selectCurrentUser).pipe(
  filter((user): user is User => user !== null),
  take(1),
  timeout({ first: 5_000 })
);

const initial$ = forkJoin({
  user: userOnce$,
  settings: http.get<Settings>('/api/settings')
}).pipe(
  timeout({ first: 8_000 })
);
```

`filter` chỉ cho user hợp lệ đi tiếp; `take(1)` nhận user ấy rồi complete. `timeout({ first: 5_000 })` bảo vệ ca chưa có user hợp lệ, dù selector vẫn có thể đang phát `null` liên tục.

`timeout({ first: 8_000 })` ở **đầu ra forkJoin** chặn thời gian tối đa chờ toàn bộ snapshot, kể cả khi settings HTTP không phản hồi. Vì `forkJoin` phát một lần tại mốc cuối, đây là thời hạn cho **kết quả kết hợp đầu tiên**, chứ không phải cho từng emission trung gian.

`take(1)` tự nó không đặt hạn thời gian: nếu source mãi im lặng thì vẫn pending. Trong sản phẩm, hãy nêu rõ giá trị nào hợp lệ, sau bao lâu coi là lỗi và yêu cầu có thể bị hủy ở thời điểm nào.

### 5.3. Snapshot không bảo đảm nhất quán phiên bản

`take(1)` chốt user tại lúc selector phát đầu tiên, còn HTTP có thể trả vài giây sau. `forkJoin` chỉ **đồng bộ thời điểm nhận kết quả**, không tạo một transaction nhất quán giữa các nguồn. Nếu nghiệp vụ cần user và settings thuộc cùng phiên bản, dùng phiên bản/ID truy vấn để kiểm tra, hoặc API cung cấp snapshot nhất quán.

## 6. `EMPTY`, `NEVER` và kết quả rỗng

Không có dữ liệu có thể là ba tình huống khác nhau:

1. Observable phát **mảng rỗng** bằng `next([])` rồi complete: vẫn là một giá trị thật.
2. Observable `EMPTY`: **complete mà không có một `next` nào**.
3. Observable `NEVER`: **không phát, không lỗi, không complete**.

| Nguồn | `combineLatest` | `forkJoin` |
| --- | --- | --- |
| `of(1)` và `of(2)` | Phát `[1, 2]` rồi complete | Phát `[1, 2]` rồi complete |
| `of(1)` và `of([])` | Phát `[1, []]` rồi complete | Phát `[1, []]` rồi complete |
| `of(1)` và `EMPTY` | Không có cặp kết quả; với các nguồn hữu hạn, đầu ra complete rỗng | Complete mà không phát kết quả |
| `of(1)` và `NEVER` | Không có cặp; không complete | Không có kết quả; không complete |
| A phát rồi complete; B tiếp tục phát mãi | Có thể tiếp tục ghép giá trị cuối A với B | Không phát khi B chưa complete |

`forkJoin` hoàn tất **không có `next`** nếu một nguồn complete mà không cung cấp giá trị. Với `combineLatest`, nếu một nguồn không bao giờ có giá trị thì không thể tạo bộ dữ liệu; các nguồn khác vẫn sống có thể khiến đầu ra tiếp tục chờ dù không thể phát bộ hợp lệ.

```ts
import { combineLatest, EMPTY, forkJoin, NEVER, of } from 'rxjs';

combineLatest([of('A'), EMPTY]).subscribe({
  next: value => console.log('combine next', value),
  complete: () => console.log('combine complete')
});
// Không có combine next; các nguồn hữu hạn kết thúc.

forkJoin([of('A'), EMPTY]).subscribe({
  next: value => console.log('fork next', value),
  complete: () => console.log('fork complete')
});
// Không có fork next; hoàn tất rỗng.

const a$ = combineLatest([of('A'), NEVER]);
const b$ = forkJoin([of('A'), NEVER]);
// Cả hai không tự có kết quả.
```

### 6.1. Không dùng fallback thiếu ý nghĩa

`defaultIfEmpty(fallback)` cung cấp giá trị khi một source complete rỗng; `startWith(initial)` phát ngay giá trị đầu tiên. Chỉ dùng khi fallback là dữ liệu hợp lệ theo nghiệp vụ.

```ts
import { defaultIfEmpty, forkJoin } from 'rxjs';

const permissions$ = loadPermissions$().pipe(
  defaultIfEmpty([] as string[])
);

const snapshot$ = forkJoin({
  profile: profile$,
  permissions: permissions$
});
```

Nếu HTTP thất bại do mất mạng, tự coi quyền bằng `[]` có thể che một lỗi hệ thống. Cần phân biệt **success với dữ liệu rỗng**, **không có emission**, **error** và **đang chờ**. Một API trả `[]` là giá trị hợp lệ; `EMPTY` không tương đương.

## 7. Xử lý lỗi của một nguồn

Nếu bất kỳ source nào `error` và lỗi không được bắt, cả `combineLatest` lẫn `forkJoin` đều truyền `error` xuống dưới và dọn các subscription còn lại. `forkJoin` không phát bộ kết quả một phần chỉ vì một HTTP đã thành công.

### 7.1. Snapshot yêu cầu mọi nguồn thành công

```ts
const initial$ = forkJoin({
  profile: http.get<Profile>('/api/profile'),
  permissions: http.get<Permissions>('/api/permissions')
});

initial$.subscribe({
  next: data => console.log('Snapshot:', data),
  error: error => console.error('Khởi tạo thất bại:', error)
});
```

Đây là hành vi phù hợp nếu thiếu bất kỳ dữ liệu nào thì màn hình không hợp lệ.

### 7.2. Fallback ở từng nguồn khi nghiệp vụ cho phép

```ts
import { catchError, forkJoin, of } from 'rxjs';

const initial$ = forkJoin({
  profile: http.get<Profile>('/api/profile'),
  permissions: http.get<Permissions>('/api/permissions').pipe(
    catchError(() =>
      of<Permissions>({ canEdit: false })
    )
  )
});
```

Chỉ dùng `{ canEdit: false }` nếu đây là chính sách fallback đã được chấp nhận. Nếu cần phân biệt “quyền bị từ chối” và “không thể kiểm tra quyền”, hãy mô hình hóa trạng thái lỗi riêng.

Không nên viết:

```ts
// Dùng EMPTY ở đây sẽ làm forkJoin complete mà không phát snapshot:
const optional$ = http.get<Permissions>('/api/permissions').pipe(
  catchError(() => EMPTY)
);

const initial$ = forkJoin({
  profile: profile$,
  permissions: optional$
});
```

`catchError(() => EMPTY)` không tạo một giá trị fallback; nó tạo một nguồn complete rỗng. Nếu UI chỉ đặt `loading=false` trong callback `next`, UI sẽ có thể kẹt dù `forkJoin` đã complete.

### 7.3. Lỗi ở luồng sống

```ts
const live$ = combineLatest({
  permissions: permissions$,
  filters: filters$
}).pipe(
  catchError(() => of({
    permissions: [] as readonly string[],
    filters: defaultFilters
  }))
);
```

Bắt lỗi **bên ngoài** `combineLatest` sẽ thay cả chuỗi bằng Observable fallback, sau đó thường complete. Những lần đổi bộ lọc tiếp theo không còn được nghe bởi subscription ấy.

Có thể bắt lỗi từng nguồn để các nguồn còn lại tiếp tục phát:

```ts
const live$ = combineLatest({
  permissions: permissions$.pipe(
    catchError(() => of<readonly string[]>([]))
  ),
  filters: filters$
});
```

Nhưng nguồn permissions sau lỗi đã bị thay bằng giá trị fallback hữu hạn; muốn thực sự cập nhật lại quyền cần có retry/refresh riêng. Việc chấp nhận fallback vẫn là quyết định nghiệp vụ.

## 8. Angular: tải snapshot khởi tạo bằng `forkJoin`

Ví dụ component sau giả định ứng dụng đã cấu hình `provideHttpClient()`. Dữ liệu hồ sơ và cờ tính năng cần được tải trước khi hiển thị nội dung. Component dùng `toSignal` để quản lý subscription theo vòng đời Angular.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  forkJoin,
  map,
  of,
  startWith,
  timeout
} from 'rxjs';

interface Profile {
  id: string;
  name: string;
}

interface Permissions {
  canEdit: boolean;
}

type InitialState =
  | { kind: 'loading' }
  | { kind: 'success'; profile: Profile; permissions: Permissions }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-overview',
  standalone: true,
  template: `
    @if (state().kind === 'loading') {
      <p>Đang tải dữ liệu...</p>
    } @else if (state().kind === 'error') {
      <p>Không thể khởi tạo màn hình.</p>
    } @else if (state().kind === 'success') {
      <p>Dữ liệu đã sẵn sàng.</p>
    }
  `
})
export class OverviewComponent {
  private readonly http = inject(HttpClient);

  readonly state = toSignal(
    forkJoin({
      profile: this.http.get<Profile>('/api/profile'),
      permissions: this.http.get<Permissions>('/api/permissions')
    }).pipe(
      timeout({ first: 8_000 }),
      map(({ profile, permissions }) => ({
        kind: 'success' as const,
        profile,
        permissions
      })),
      catchError(() =>
        of<InitialState>({
          kind: 'error',
          message: 'Không thể tải đủ dữ liệu'
        })
      ),
      startWith({ kind: 'loading' } as const)
    ),
    { initialValue: { kind: 'loading' } as InitialState }
  );
}
```

Vòng đời:

1. `toSignal` subscribe, kích hoạt hai HTTP lạnh được truyền vào `forkJoin`.
2. `forkJoin` đợi cả hai hoàn tất và có response; khi đó `map` tạo state `success`.
3. Nếu không có snapshot trong 8 giây, `timeout` phát lỗi và hủy các subscription liên quan; `catchError` chuyển thành state `error`.
4. `startWith` phát trạng thái `loading` trước response; template có trạng thái ngay nhờ `initialValue`.
5. Khi component bị hủy, subscription do `toSignal` quản lý được dọn theo injection context mặc định.

Lưu ý unsubscribe HTTP thường hủy request ở client; không đảm bảo server đã hoàn tác công việc. Để làm mới dữ liệu theo nút Refresh, tạo luồng action refresh và điều phối một **lượt `forkJoin` mới** thay vì kỳ vọng snapshot hiện tại tự cập nhật.

## 9. Angular: `combineLatest` đầu vào, `switchMap` gọi HTTP

Khi API phải tìm kiếm **theo bộ lọc hiện tại**, luồng nên có quan hệ sau:

```mermaid
flowchart LR
  Q["queryControl.valueChanges"] --> F["combineLatest: bộ lọc hiện hành"]
  C["categoryControl.valueChanges"] --> F
  F --> D["debounce / distinct"]
  D --> S["switchMap: request theo bộ lọc"]
  S --> HTTP["HTTP search"]
  HTTP --> STATE["idle/loading/success/error"]
  STATE --> UI["toSignal → template"]
```

Ví dụ Angular Reactive Forms:

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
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

interface Product {
  id: string;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; items: readonly Product[] }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" aria-label="Từ khóa" />
    <select [formControl]="categoryControl">
      <option value="all">Tất cả</option>
      <option value="book">Sách</option>
      <option value="tool">Công cụ</option>
    </select>
    @if (state().kind === 'loading') {
      <p>Đang tìm kiếm...</p>
    } @else if (state().kind === 'error') {
      <p>Tìm kiếm thất bại.</p>
    } @else if (state().kind === 'success') {
      <p>Đã nhận kết quả.</p>
    }
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });
  readonly categoryControl = new FormControl('all', { nonNullable: true });

  private readonly filters$ = combineLatest({
    query: this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value)
    ),
    category: this.categoryControl.valueChanges.pipe(
      startWith(this.categoryControl.value)
    )
  }).pipe(
    map(({ query, category }) => ({
      query: query.trim(),
      category
    })),
    debounceTime(250),
    distinctUntilChanged(
      (a, b) =>
        a.query === b.query && a.category === b.category
    )
  );

  readonly state = toSignal(
    this.filters$.pipe(
      switchMap(({ query, category }) => {
        if (!query) {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: query, category }
        }).pipe(
          map(items => ({
            kind: 'success' as const,
            items
          })),
          startWith({ kind: 'loading' } as const),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              message: 'Không thể tìm kiếm'
            })
          )
        );
      })
    ),
    { initialValue: { kind: 'idle' } as SearchState }
  );
}
```

**Vì sao tổ chức như vậy?** `combineLatest` giữ cặp bộ lọc mới nhất; `startWith` đảm bảo mỗi control có giá trị đầu; `debounceTime` giảm thay đổi nhanh; `distinctUntilChanged` bỏ cặp bộ lọc trùng. `switchMap` sau đó quản lý **request của đúng bộ lọc ấy** và hủy subscription cũ khi có bộ lọc mới. `catchError` nằm ở inner HTTP, giúp lượt tìm kiếm tiếp theo vẫn hoạt động sau một lỗi. `toSignal` quản lý subscription phục vụ template.

### 9.1. Bẫy ghép “bộ lọc mới + response cũ”

```ts
// PHẢN VÍ DỤ nếu results$ chứa kết quả cho query cũ:
const display$ = combineLatest({
  filters: filters$,
  results: results$
});
```

Khi bộ lọc đổi từ A sang B, `combineLatest` có thể **ngay lập tức ghép B với results của A** vì nó giữ giá trị mới nhất của từng nguồn. Điều đó sai nếu dữ liệu kết quả có quan hệ phụ thuộc với bộ lọc. `switchMap(filters => api.search(filters))` làm quan hệ này tường minh: response của subscription A không đi vào luồng kết quả sau khi B đã thay thế A.

Nếu yêu cầu UX là giữ dữ liệu A trong lúc chờ B, hãy đặt trường `previousItems` hoặc `isStale` trong state; không mô tả dữ liệu A như kết quả của B.

### 9.2. Khi nào ghép HTTP snapshot với state sống là hợp lý?

Nếu HTTP tải **toàn bộ danh mục sản phẩm** và bộ lọc chỉ được áp dụng tại client, việc kết hợp dữ liệu catalog với category là phù hợp:

```ts
interface CatalogProduct {
  id: string;
  category: string;
}

const catalog$ = http.get<readonly CatalogProduct[]>('/api/catalog');

const visibleProducts$ = combineLatest({
  products: catalog$,
  category: category$
}).pipe(
  map(({ products, category }) =>
    category === 'all'
      ? products
      : products.filter(product => product.category === category)
  )
);
```

Trong ví dụ này, cùng một snapshot sản phẩm hợp lệ cho mọi category, nên thay category chỉ cần tính lại dữ liệu tại client. Nếu server mới là nơi thực hiện lọc, phải gọi lại API theo bộ lọc bằng `switchMap`.

## 10. NgRx: selector sống và effect snapshot

NgRx selector là luồng state dài hạn; HTTP trong effect thường hữu hạn.

- Kết hợp hai selector phục vụ UI: dùng `combineLatest` khi cần nhiều Observable, hoặc tạo **một selector dẫn xuất** nếu tất cả dữ liệu đều nằm trong store.
- Kết hợp hai HTTP độc lập cho một action tải: dùng `forkJoin`.
- Khi cần snapshot selector trong `forkJoin`: `filter` giá trị hợp lệ, `take(1)` và timeout nếu có khả năng im lặng.
- Khi nhiều action đến liên tiếp: toán tử flattening trong effect quyết định lượt nào được quyền hoàn thành và cập nhật store.

Ví dụ effect tải dashboard, giả định `DashboardApi` và `DashboardActions` đã được định nghĩa:

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, forkJoin, map, of, switchMap } from 'rxjs';

@Injectable()
export class DashboardEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(DashboardApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(DashboardActions.loadRequested),
      switchMap(() =>
        forkJoin({
          summary: this.api.getSummary(),
          alerts: this.api.getAlerts()
        }).pipe(
          map(({ summary, alerts }) =>
            DashboardActions.loadSucceeded({ summary, alerts })
          ),
          catchError(() =>
            of(DashboardActions.loadFailed({
              message: 'Không thể tải dashboard'
            }))
          )
        )
      )
    )
  );
}
```

`forkJoin` đợi hai API hoàn tất rồi phát một action thành công. `switchMap` hủy subscription lượt cũ khi action mới đến; cách này thích hợp với thao tác đọc mà chỉ lượt mới nhất còn ý nghĩa. Với lệnh ghi bắt buộc hoàn tất từng lần, cần cân nhắc `concatMap` và thiết kế quyền ghi phù hợp. `catchError` ở inner giúp effect tiếp tục nghe action mới sau lỗi HTTP.

## 11. Hủy, timeout và Promise

### 11.1. `forkJoin` với nguồn không complete cần deadline

```ts
import { forkJoin, NEVER, of, timeout } from 'rxjs';

const data$ = forkJoin({
  config: of('ready'),
  live: NEVER
}).pipe(
  timeout({ first: 5_000 })
);
```

Không có `timeout`, `data$` không có kết quả trong ví dụ. `timeout({ first: 5_000 })` áp lên **đầu ra của `forkJoin`** phát lỗi nếu không có snapshot trong hạn, đồng thời đóng subscription upstream.

Với `combineLatest` sống, `timeout({ first })` chỉ bảo vệ mốc phát bộ dữ liệu đầu tiên. Sau khi đã phát, luồng có thể tiếp tục tồn tại. Hãy quản lý vòng đời qua `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` khi subscribe thủ công.

### 11.2. `takeUntilDestroyed` phải bao cả inner

Trong code đặt bên trong một component Angular có `DestroyRef`:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { switchMap } from 'rxjs';

private readonly destroyRef = inject(DestroyRef);

this.filters$.pipe(
  switchMap(filters => this.api.search(filters)),
  takeUntilDestroyed(this.destroyRef)
).subscribe(items => this.handleItems(items));
```

Đây là đoạn minh họa trong class, không phải một file TypeScript hoàn chỉnh độc lập. `takeUntilDestroyed` đặt sau `switchMap` để việc hủy cuối cùng cũng dọn subscription inner HTTP đang chạy. Nếu dùng `toSignal` hoặc `AsyncPipe` cho UI, chúng đã quản lý subscription theo ngữ cảnh Angular tương ứng.

### 11.3. Đừng đợi `lastValueFrom` trên `combineLatest` sống

```ts
import { combineLatest, lastValueFrom } from 'rxjs';

// PHẢN VÍ DỤ: category$ không complete.
// const final = await lastValueFrom(
//   combineLatest([settingsHttp$, category$])
// );
```

Dù `combineLatest` đã phát các bộ dữ liệu, `lastValueFrom` vẫn chờ **`complete`**. Nếu category sống vô hạn, Promise có thể pending mãi. Chỉ cần cặp đầu tiên thì dùng `firstValueFrom` với `timeout`; muốn trạng thái UI liên tục thì giữ Observable hoặc chuyển thành Signal. `forkJoin` chỉ đúng nếu mọi nguồn đã có điều kiện hoàn tất hữu hạn.

## 12. Kiểm thử timing thay vì chỉ kết quả cuối

Các test dưới đây dùng Jasmine/Jest với RxJS thuần. Kiểm thử nên xác nhận **thời điểm phát**, **số lần phát**, **complete**, **lỗi** và **hủy**.

### 12.1. Một luồng phát nhiều lần, một luồng đợi cuối

```ts
import { Subject, combineLatest, forkJoin } from 'rxjs';

it('combineLatest phát liên tục, forkJoin phát một lần cuối', () => {
  const a$ = new Subject<number>();
  const b$ = new Subject<string>();
  const combined: string[] = [];
  const joined: string[] = [];
  let completeA = 0;
  let completeB = 0;

  combineLatest([a$, b$]).subscribe({
    next: ([a, b]) => combined.push(String(a) + '-' + b),
    complete: () => completeA++
  });
  forkJoin([a$, b$]).subscribe({
    next: ([a, b]) => joined.push(String(a) + '-' + b),
    complete: () => completeB++
  });

  a$.next(1);
  expect(combined).toEqual([]); // b$ chưa phát.

  b$.next('x');
  a$.next(2);
  b$.next('y');
  b$.complete();
  a$.next(3);

  expect(combined).toEqual(['1-x', '2-x', '2-y', '3-y']);
  expect(joined).toEqual([]);

  a$.complete();

  expect(joined).toEqual(['3-y']);
  expect(completeA).toBe(1);
  expect(completeB).toBe(1);
});
```

### 12.2. Timeout tránh test bị treo với `NEVER`

```ts
import {
  firstValueFrom,
  forkJoin,
  NEVER,
  of,
  timeout,
  TimeoutError
} from 'rxjs';

it('giới hạn thời gian của forkJoin', async () => {
  await expectAsync(
    firstValueFrom(
      forkJoin({
        config: of('ready'),
        live: NEVER
      }).pipe(timeout({ first: 20 }))
    )
  ).toBeRejectedWithError(TimeoutError);
});
```

Test không có `timeout` sẽ chờ vô hạn. Với test thời gian phức tạp, dùng `TestScheduler`/marble để kiểm soát scheduler và xác nhận subscription.

### 12.3. Nguồn hoàn tất rỗng khác với mảng rỗng

```ts
import { EMPTY, forkJoin, of } from 'rxjs';

it('forkJoin không phát nếu một nguồn complete rỗng', () => {
  const values: unknown[] = [];
  let completed = false;

  forkJoin([of(1), EMPTY]).subscribe({
    next: value => values.push(value),
    complete: () => {
      completed = true;
    }
  });

  expect(values).toEqual([]);
  expect(completed).toBe(true);
});

it('mảng rỗng vẫn là một giá trị hợp lệ', () => {
  const values: unknown[] = [];
  forkJoin([of([]), of(1)]).subscribe(value => values.push(value));
  expect(values).toEqual([[[], 1]]);
});
```

### 12.4. Query mới hủy request cũ

```ts
import { Subject, switchMap } from 'rxjs';

it('không nhận response cũ sau khi đổi bộ lọc', () => {
  const filters$ = new Subject<'A' | 'B'>();
  const requestA$ = new Subject<string>();
  const requestB$ = new Subject<string>();
  const received: string[] = [];

  const sub = filters$.pipe(
    switchMap(filter => filter === 'A' ? requestA$ : requestB$)
  ).subscribe(value => received.push(value));

  filters$.next('A');
  filters$.next('B');
  requestA$.next('old');
  requestB$.next('new');

  expect(received).toEqual(['new']);
  sub.unsubscribe();
});
```

### 12.5. Các ca nên kiểm thử thêm

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Hai HTTP trả theo thứ tự ngược | `forkJoin` phát một snapshot sau khi cả hai complete; thứ tự tuple/object theo định nghĩa đầu vào |
| `combineLatest` gồm HTTP và control | Đổi control sau HTTP thành công vẫn có kết quả kết hợp mới |
| Control chưa `startWith` | `combineLatest` đợi tới khi control có `next` đầu |
| Selector phát `null` rồi User | `filter` trước `take(1)` lấy đúng User |
| Một nguồn `EMPTY` | `forkJoin` complete mà không `next` |
| Một nguồn `NEVER` | Deadline làm timeout và teardown |
| HTTP lỗi | Lỗi được chuyển thành state rõ ràng hoặc fallback có chủ đích |
| Component destroy khi HTTP chưa trả | Không có callback cập nhật UI sau destroy |
| Hai subscription vào HTTP lạnh | Kiểm tra số request và chính sách chia sẻ |
| Bộ lọc B đến trước response A | Response A không ghi đè B sau `switchMap` |

## 13. Bài thực hành: màn hình đơn hàng

Ứng dụng Angular có:

- `ordersHttp$ = http.get<Order[]>('/api/orders')`: một response rồi complete nếu thành công.
- `exchangeRateHttp$ = http.get<Rate>('/api/exchange-rate')`: một response rồi complete.
- `statusControl.valueChanges`: trạng thái lọc đơn hàng sống, không tự complete.
- `store.select(selectCurrentUser)`: có thể phát `null` rồi `User`, cũng không tự complete.
- Trang có thể đóng khi request đang chạy; một HTTP có thể lỗi hoặc rất chậm.

**Yêu cầu A:** Khi cả danh sách đơn hàng và tỷ giá hoàn tất, tạo một snapshot và giới hạn thời gian chờ 6 giây. Toán tử nào phù hợp?

**Yêu cầu B:** Khi người dùng đổi status, lọc **ở client** trên snapshot đã tải, không gọi lại API. Dùng toán tử nào và cấp giá trị ban đầu ở đâu?

**Yêu cầu C:** Lấy user đầu tiên khác `null` từ selector, nhưng không chờ vô hạn.

**Yêu cầu D:** So sánh trường hợp `exchangeRateHttp$` complete mà không phát giá trị với trường hợp phát `{ value: 0 }` rồi complete.

**Yêu cầu E:** Nếu bộ lọc phải chạy **trên server**, thiết kế lại để response thuộc bộ lọc A không ghi đè kết quả của B.

### Tự đối chiếu

Với A, dùng `forkJoin` cho hai HTTP hữu hạn; giới hạn chờ ở kết quả kết hợp:

```ts
const initial$ = forkJoin({
  orders: ordersHttp$,
  rate: exchangeRateHttp$
}).pipe(
  timeout({ first: 6_000 })
);
```

Với B, dùng `combineLatest` ghép snapshot cùng bộ lọc sống. `startWith` giúp control có giá trị ban đầu:

```ts
const visibleOrders$ = combineLatest({
  initial: initial$,
  status: statusControl.valueChanges.pipe(
    startWith(statusControl.value)
  )
}).pipe(
  map(({ initial, status }) =>
    status === 'all'
      ? initial.orders
      : initial.orders.filter(order => order.status === status)
  )
);
```

Giả định kiểu `Order` có trường `status`. Bởi dữ liệu được lọc tại client, thay status không cần yêu cầu HTTP mới.

Với C, lọc user hợp lệ trước, rồi chốt một giá trị và áp deadline:

```ts
const userOnce$ = store.select(selectCurrentUser).pipe(
  filter((user): user is User => user !== null),
  take(1),
  timeout({ first: 5_000 })
);
```

Với D, **complete rỗng** nghĩa là `forkJoin` thiếu một giá trị cuối, nên không phát snapshot. `{ value: 0 }` vẫn là một `next` thực sự; việc tỷ giá 0 có hợp lệ hay không phải được xác định bằng kiểm tra nghiệp vụ riêng.

Với E, `combineLatest([filters$, results$])` có thể ghép **bộ lọc mới với kết quả cũ**. Dùng `switchMap` để kết quả HTTP gắn đúng với bộ lọc sinh ra nó:

```ts
const filteredOrders$ = filters$.pipe(
  switchMap(filters =>
    api.searchOrders(filters).pipe(
      map(orders => ({
        kind: 'success' as const,
        filters,
        orders
      })),
      startWith({ kind: 'loading' as const, filters }),
      catchError(() =>
        of({ kind: 'error' as const, filters })
      )
    )
  )
);
```

`switchMap` hủy theo dõi request A khi bộ lọc B đến; response A đến muộn không đi vào subscription kết quả hiện hành. Nếu cần giữ dữ liệu cũ trong lúc tải mới, state phải biểu diễn rõ dữ liệu cũ thay vì nhận nó là kết quả của bộ lọc mới.

## 14. Checklist khi review luồng kết hợp

- Mục tiêu là **snapshot cuối cùng sau khi mọi tác vụ hoàn tất**, hay **giá trị mới nhất mỗi khi một nguồn đổi**?
- Mỗi nguồn có phát ít nhất một `next` không? Có `EMPTY`, `NEVER` hoặc `filter` chặn mọi giá trị không?
- Có nguồn nào không tự complete: `valueChanges`, selector NgRx, WebSocket hoặc `Subject`?
- Khi dùng `forkJoin` với nguồn sống, đã dùng `filter` giá trị hợp lệ, `take(1)` và timeout phù hợp chưa?
- Khi dùng `combineLatest`, mỗi nguồn đã có giá trị ban đầu chưa? `startWith` có ý nghĩa nghiệp vụ không?
- Hai HTTP body một response hay Observable gồm nhiều sự kiện progress? Điều đó thay đổi số lần `next` thế nào?
- Lỗi và nguồn complete rỗng được thể hiện bằng state rõ ràng chưa? Có trường hợp UI kẹt `loading` vì không có `next`?
- Kết quả HTTP có phụ thuộc bộ lọc? Nếu có, `switchMap` có được dùng để hủy request cũ và tránh ghép sai phiên bản không?
- Hai subscriber có tạo request lặp? Có chính sách cache/refresh và vòng đời rõ không?
- Khi component bị hủy, subscription và request đang chạy có được dọn không?
- Kiểm thử đã bao phủ thứ tự response đảo ngược, nguồn không hoàn tất, nguồn im lặng, `EMPTY`, `NEVER`, lỗi và hủy chưa?

**Nguyên tắc ghi nhớ:** `combineLatest` phát **giá trị mới nhất** khi tất cả nguồn đã có dữ liệu; `forkJoin` phát **giá trị cuối** sau khi tất cả nguồn **hoàn tất**. Với HTTP body hữu hạn, chúng có thể cho một kết quả giống nhau. Với state và sự kiện sống, khác biệt quyết định UI có tiếp tục cập nhật hay có chờ mãi. Hãy chọn toán tử theo hợp đồng thời gian của nguồn, dùng `switchMap` khi bộ lọc quyết định request, và luôn kiểm thử nguồn không phát hoặc không complete.
