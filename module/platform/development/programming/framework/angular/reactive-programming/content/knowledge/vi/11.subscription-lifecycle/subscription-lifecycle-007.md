# Hủy theo thay đổi đầu vào, điều hướng hoặc thao tác người dùng

Trong Angular, một thao tác tải dữ liệu có thể trở nên không còn phù hợp **trước khi API trả về**. Người dùng sửa từ khóa tìm kiếm, chuyển từ hồ sơ `U01` sang `U02`, rời màn hình hoặc nhấn nút **Hủy**. Nếu subscription cũ vẫn tiếp tục nhận kết quả, giao diện dễ hiển thị dữ liệu sai ngữ cảnh, giữ tài nguyên không cần thiết hoặc ghi đè trạng thái mới bằng phản hồi đến muộn.

Bài học thuộc chương **Vòng đời đăng ký** trong module `ANGULAR_REACTIVE_PROGRAMMING`. Ta sẽ thiết kế ba loại tín hiệu hủy — **đầu vào thay đổi**, **điều hướng/vòng đời màn hình** và **thao tác người dùng** — bằng RxJS, kết hợp **Signals** để lưu trạng thái hiện tại và **NgRx** để quản lý luồng action, Effect và reducer. Mục tiêu không chỉ là ngừng một Observable, mà còn chọn đúng **phạm vi hủy**, xác định ai sở hữu subscription và kiểm thử những lần phản hồi đến sai thứ tự.

## 1. Subscription là một tài nguyên có vòng đời

Một `Observable<T>` mô tả cách một nguồn phát `next`, `error` và `complete`. Lệnh `subscribe(...)` tạo ra một **subscription** gắn người quan sát với nguồn. Một subscription có thể kết thúc bởi:

1. **Nguồn `complete`**: nguồn kết thúc bình thường, ví dụ HTTP GET trả response rồi hoàn tất.
2. **Nguồn `error`**: nguồn thất bại và không tiếp tục phát.
3. **`unsubscribe()` từ phía consumer**: dừng việc quan sát và chạy teardown mà nguồn đã định nghĩa.
4. **Toán tử điều khiển vòng đời**: `takeUntil`, `takeUntilDestroyed`, `switchMap`... có thể hủy subscription tới upstream hoặc inner theo quy tắc riêng.

```ts
import { interval } from 'rxjs';

const subscription = interval(1_000).subscribe(value => {
  console.log('tick', value);
});

// Khi không còn cần quan sát:
subscription.unsubscribe();
console.log(subscription.closed); // true
```

**Không nên đồng nhất** `unsubscribe` với “server đã hủy công việc”. Nó trước hết là hành động ngừng **subscription phía client**. Với Angular `HttpClient`, unsubscribe thường có thể ngắt request phía client. Nhưng nếu request đã tới backend, server vẫn có thể xử lý xong một giao dịch. Với Promise thuần, unsubscribe khỏi `from(promise)` không tự hủy tác vụ Promise đã bắt đầu.

### Ba nguồn khiến dữ liệu cũ không còn hợp lệ

| Tình huống | Tín hiệu phát sinh | Subscription nên bị hủy | Ngữ nghĩa cần giữ |
|---|---|---|---|
| **Đầu vào thay đổi** | `queryControl.valueChanges`, `@Input` hoặc route param đổi | Tác vụ tải **dựa trên giá trị đầu vào cũ** | Chỉ kết quả gắn với đầu vào hiện tại được hiển thị |
| **Điều hướng / destroy** | Component bị hủy, route tham số thay đổi hoặc một phiên quan sát kết thúc | Subscription thuộc màn hình/phiên không còn hợp lệ | Không cập nhật view đã mất; không giữ timer/listener thừa |
| **Người dùng Hủy** | Một event click/action `cancelRequested` | Tác vụ hiện tại mà người dùng muốn hủy | Phân biệt ý định hủy với kết quả API đã hoàn tất hoặc backend xác nhận hủy |

Một luồng thực tế có thể chịu **cả ba điều kiện**. Ví dụ component chỉnh sửa đơn hàng phải bỏ request của đơn cũ khi `orderId` thay đổi, dọn subscription khi component destroy, và cho người dùng hủy một lần upload đang chạy.

## 2. Quan trọng: hủy quan sát, hủy vận chuyển và hủy nghiệp vụ

```text
UI phát yêu cầu               Client subscription            Backend
      |                                |                        |
      | --- bắt đầu GET / POST ------->| ---- HTTP request ---> |
      |                                |                        |
      | -- thay input / cancel ------->|                        |
      |                           unsubscribe                  |
      |                       ngừng nhận kết quả               |
      |                       có thể abort request             |
      |                                                        |
      |                            Backend vẫn có thể xử lý xong
```

Ba tầng cần thiết kế tách biệt:

- **Hủy quan sát**: subscriber không nhận emission mới; UI không dùng kết quả từ subscription đã đóng.
- **Hủy transport**: HTTP hoặc một nguồn hỗ trợ teardown cố gắng ngắt request/kết nối tại client.
- **Hủy nghiệp vụ**: backend chấp nhận một **command hủy riêng** và xác nhận trạng thái công việc, ví dụ `CANCELLED`.

Đối với `GET` đọc danh sách, việc bỏ response cũ thường là đủ. Đối với `POST` tạo đơn hoặc thanh toán, không thể giả định request bị hủy ở client nghĩa là server đã rollback. Trong trường hợp mất phản hồi, cần idempotency key, đối chiếu trạng thái hoặc API hủy theo hợp đồng backend.

`finalize` cũng không phải “đã thành công”: nó chạy khi Observable hoàn tất, lỗi **hoặc bị unsubscribe**.

```ts
import { finalize, interval, take } from 'rxjs';

interval(100).pipe(
  finalize(() => console.log('Teardown/cleanup')),
  take(2)
).subscribe(value => console.log(value));

// 0, 1, rồi "Teardown/cleanup".
// finalize cũng sẽ chạy nếu subscription bị hủy trước đó.
```

## 3. Hủy khi đầu vào thay đổi: `switchMap`

Với tính năng tìm kiếm, nguồn ngoài là **các giá trị truy vấn**; mỗi giá trị mới tạo một HTTP Observable bên trong. Khi từ khóa mới đến `switchMap`, subscription tới HTTP trước bị hủy và một HTTP mới được tạo.

```ts
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  catchError, distinctUntilChanged, map, of, switchMap
} from 'rxjs';

// Minh họa trong class đã có http: HttpClient và vòng đời subscription.
const queryControl = new FormControl('', { nonNullable: true });

const results$ = queryControl.valueChanges.pipe(
  map(query => query.trim()),
  distinctUntilChanged(),
  switchMap(query =>
    query
      ? http.get<string[]>('/api/search', {
          params: { q: query }
        }).pipe(
          catchError(() => of([] as string[]))
        )
      : of([] as string[])
  )
);
```

Dòng thời gian:

```text
Truy vấn:       "an" ----------- "angular" ----------------
HTTP an:          [---------------X]
HTTP angular:                        [---------response]|
Output:                             chỉ kết quả "angular"

X: ngừng subscription request cũ khi "angular" tới switchMap
```

**Lưu ý:** `switchMap` không bảo đảm lệnh đã gửi tới server bị rollback. Nó bảo đảm kết quả từ **inner bị hủy subscription** không tiếp tục đi xuống cùng pipeline sau thời điểm chuyển.

### 3.1. Tại sao `take(1)` không đủ?

`HttpClient.get<T>()` mặc định thường phát một response rồi complete. Thêm `take(1)` chỉ giới hạn **một response trên một request**, không biết request nào đã cũ khi truy vấn đổi.

```ts
// Không giải quyết cạnh tranh kết quả giữa nhiều lần gọi riêng biệt:
queryControl.valueChanges.subscribe(query => {
  http.get<string[]>('/api/search', { params: { q: query } })
    .subscribe(results => showResults(results));
});
```

Có thể có hai request `"an"` và `"angular"` hoạt động đồng thời; nếu response `"an"` đến sau, dữ liệu cũ ghi đè UI mới. Pipeline `switchMap` tránh việc mở các subscription HTTP độc lập như vậy.

### 3.2. Thứ tự `debounceTime` và `switchMap` ảnh hưởng thời điểm hủy

Pipeline phổ biến:

```ts
queryControl.valueChanges.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(query => http.get('/api/search', { params: { q: query } }))
);
```

có một chi tiết: **truy vấn mới phải đi qua `debounceTime` trước khi đến `switchMap`**. Trong khoảng 300 ms đang đợi, request cũ vẫn có thể trả về và được hiển thị. Đây không nhất thiết là lỗi nếu UI chấp nhận dữ liệu cũ trong lúc người dùng đang gõ; nhưng một số giao diện yêu cầu hủy/ngừng hiển thị ngay khi query thay đổi.

Khi cần hủy **ngay lúc đầu vào mới xuất hiện** nhưng vẫn muốn đợi 300 ms trước khi tạo HTTP mới, đặt bước chờ **bên trong** `switchMap`:

```ts
import { timer, catchError, distinctUntilChanged, map, of, switchMap } from 'rxjs';

const strictResults$ = queryControl.valueChanges.pipe(
  map(query => query.trim()),
  distinctUntilChanged(),
  switchMap(query =>
    query.length === 0
      ? of([] as string[])
      : timer(300).pipe(
          switchMap(() =>
            http.get<string[]>('/api/search', { params: { q: query } })
          ),
          catchError(() => of([] as string[]))
        )
  )
);
```

Mỗi query mới đến outer `switchMap` ngay, làm inner cũ bị unsubscribe — dù inner cũ đang chờ timer hay đang thực hiện HTTP. Sau đó query mới phải chờ 300 ms trước khi gửi request.

**Giới hạn diễn đạt:** nếu `map(trim)` và `distinctUntilChanged` bỏ một thay đổi ký tự chỉ gồm khoảng trắng, nó không được coi là một query mới theo chính sách **truy vấn đã chuẩn hóa**. Nếu mọi keystroke phải hủy ngay, cần đặt điểm hủy trước bước chuẩn hóa/loại trùng.

### 3.3. Đừng chọn `exhaustMap` cho kết quả tìm kiếm mới nhất

| Toán tử | Khi query mới tới mà HTTP cũ đang chạy | Kết quả có phù hợp tìm kiếm? |
|---|---|---|
| `switchMap` | Hủy subscription HTTP cũ, chuyển sang query mới | Thường đúng khi chỉ quan tâm query mới nhất |
| `exhaustMap` | **Bỏ query mới** trong lúc bận | Thường sai: UI có thể đứng ở kết quả query cũ |
| `concatMap` | Xếp hàng các query rồi chạy lần lượt | Có thể lãng phí request và hiển thị kết quả trễ |
| `mergeMap` | Cho các query chạy song song | Cần chống response cũ ghi đè state mới |

Không có một toán tử đúng cho mọi thao tác: với hành vi submit quan trọng, **bỏ/hủy/xếp hàng lệnh** là quyết định nghiệp vụ, không chỉ là tối ưu hiệu năng.

## 4. Angular Signals: chuyển kết quả theo đúng query hiện tại

Ví dụ component đầy đủ hơn dùng `FormControl` cho input, RxJS cho concurrency và Signal cho **giá trị hiện tại** của màn hình. Giao diện phát trạng thái `loading` ngay khi query mới xuất hiện; không chờ timer 300 ms mới hiển thị trạng thái mới.

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap, timer
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="query" placeholder="Tìm sản phẩm" />

    @if (state().kind === 'loading') {
      <p>Đang tìm...</p>
    }
    @if (state().kind === 'error') {
      <p>Không thể tải kết quả.</p>
    }
    @if (state().kind === 'ready') {
      <ul>
        @for (product of products(); track product.id) {
          <li>{{ product.name }}</li>
        }
      </ul>
    }
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly query = new FormControl('', { nonNullable: true });
  readonly state = signal<SearchState>({ kind: 'idle' });

  readonly products = () => {
    const current = this.state();
    return current.kind === 'ready' ? current.products : [];
  };

  constructor() {
    this.query.valueChanges.pipe(
      startWith(this.query.value),
      map(query => query.trim()),
      distinctUntilChanged(),
      switchMap(query =>
        query === ''
          ? of({ kind: 'idle' } as const)
          : timer(300).pipe(
              switchMap(() =>
                this.http.get<Product[]>('/api/products', {
                  params: { q: query }
                })
              ),
              map(products => ({
                kind: 'ready' as const,
                query,
                products
              })),
              catchError(() =>
                of({
                  kind: 'error' as const,
                  query,
                  message: 'Tải dữ liệu thất bại'
                })
              ),
              startWith({ kind: 'loading' as const, query })
            )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(nextState => this.state.set(nextState));
  }
}
```

Giả định ứng dụng cấu hình `provideHttpClient()` và endpoint trả mảng `Product[]`.

Đây là ba lớp trách nhiệm:

- **Sự kiện đầu vào:** `valueChanges`, bao gồm lần phát khởi tạo nhờ `startWith`.
- **Vòng đời request:** `switchMap` hủy truy vấn cũ; `timer(300)` trì hoãn request mới, nhưng không trì hoãn việc hủy request cũ.
- **Trạng thái UI:** `state` giữ `idle/loading/ready/error` và query tương ứng. Không dùng một boolean trơ để suy ra query nào đang được tải.

`catchError` được đặt **bên trong** nhánh HTTP/timer của từng query, để một lỗi request không chấm dứt toàn bộ `valueChanges`. `takeUntilDestroyed` đặt **sau** `switchMap` để khi component bị hủy, subscription tới cả outer và inner còn chạy cũng được hủy.

Khi đang ở `loading`, `products()` trả mảng rỗng — đây là chính sách UI cố ý. Một ứng dụng khác có thể giữ kết quả cũ kèm nhãn “đang cập nhật”; khi đó phải nêu rõ kết quả hiển thị thuộc query nào, tránh đánh đồng với query đang nhập.

## 5. Hủy khi route param thay đổi, kể cả component được tái sử dụng

Một component `/users/:userId` có thể được router dùng lại khi điều hướng từ `/users/U01` sang `/users/U02`. **Không nên mặc định** component sẽ luôn bị destroy rồi tạo mới khi chỉ một route param thay đổi. Nếu chỉ dọn qua `ngOnDestroy`, subscription cũ có thể vẫn tồn tại khi cùng component xử lý ID mới.

Với dữ liệu phụ thuộc ID, hãy coi **`ActivatedRoute.paramMap` là nguồn đầu vào** và dùng `switchMap` theo ID:

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap
} from 'rxjs';

interface UserProfile {
  id: string;
  displayName: string;
}

type ProfileState =
  | { kind: 'missing-id' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; profile: UserProfile }
  | { kind: 'error'; id: string; message: string };

@Component({
  selector: 'app-user-profile',
  standalone: true,
  template: `
    @switch (state().kind) {
      @case ('missing-id') { <p>Thiếu mã người dùng.</p> }
      @case ('loading') { <p>Đang tải hồ sơ...</p> }
      @case ('ready') { <p>{{ profileName() }}</p> }
      @case ('error') { <p>Không thể tải hồ sơ.</p> }
    }
  `
})
export class UserProfileComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly state = signal<ProfileState>({ kind: 'missing-id' });

  readonly profileName = () => {
    const current = this.state();
    return current.kind === 'ready' ? current.profile.displayName : '';
  };

  constructor() {
    this.route.paramMap.pipe(
      map(params => params.get('userId')),
      distinctUntilChanged(),
      switchMap(id =>
        id === null
          ? of({ kind: 'missing-id' } as const)
          : this.http.get<UserProfile>(
              '/api/users/' + encodeURIComponent(id)
            ).pipe(
              map(profile => ({ kind: 'ready' as const, id, profile })),
              catchError(() =>
                of({
                  kind: 'error' as const,
                  id,
                  message: 'Lỗi tải hồ sơ'
                })
              ),
              startWith({ kind: 'loading' as const, id })
            )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(nextState => this.state.set(nextState));
  }
}
```

Trình tự khi người dùng chuyển `U01 → U02`:

1. `paramMap` phát ID `U02`.
2. `distinctUntilChanged` kiểm tra ID có khác giá trị trước hay không.
3. `switchMap` hủy subscription HTTP cho `U01` và subscribe HTTP cho `U02`.
4. `startWith` đưa UI sang `loading: U02`; khi response đến mới thành `ready: U02`.
5. Nếu component thực sự bị destroy, `takeUntilDestroyed` dọn **toàn bộ** luồng route và HTTP đang hoạt động.

**Không dựa vào `snapshot.paramMap` để quan sát thay đổi ID.** `snapshot` là ảnh chụp ở một thời điểm; nếu component được tái sử dụng, ảnh chụp cũ không tự cập nhật một subscription.

### 5.1. Đổi query param, fragment hoặc route khác

Nguồn đầu vào có thể là `queryParamMap` hoặc một Signal/Observable từ router thay vì `paramMap`, tùy contract URL. Phải chọn **đúng phần URL mà yêu cầu HTTP phụ thuộc**; thay `userId` không có nghĩa mọi đổi fragment đều cần gọi API mới.

Điều hướng sang một component khác thường làm component hiện tại bị destroy theo chiến lược router mặc định; `takeUntilDestroyed` là lớp bảo vệ phù hợp. Tuy nhiên:

- Một route có thể **tái sử dụng cùng instance** khi param thay đổi.
- Custom `RouteReuseStrategy` có thể **detach** component thay vì destroy ngay; khi đó lifecycle destroy không bảo đảm diễn ra tại lúc bạn nghĩ màn hình “đã rời”.
- Navigation có thể bị **hủy** bởi guard hoặc thất bại. Không nên coi mọi `NavigationStart` đều đồng nghĩa route hiện tại chắc chắn không còn hợp lệ.

Nếu bài toán yêu cầu hủy tại **một sự kiện điều hướng cụ thể**, hãy xác định rõ mốc `NavigationStart`, `NavigationEnd`, `NavigationCancel` và phạm vi feature, thay vì đặt `takeUntil(router.events.pipe(filter(NavigationStart)))` bừa bãi cho mọi luồng. Nhiều trường hợp chỉ cần kết hợp **route data stream + `switchMap` + `takeUntilDestroyed`** như ví dụ.

## 6. Hủy theo thao tác người dùng: một event phải thực sự được phát

Hành động “Hủy tải” thường chỉ là **một lần xảy ra**. Ta có thể biểu diễn bằng `Subject<void>` do component/feature sở hữu, rồi nối qua `takeUntil(cancel$)`.

```ts
import { Subject, takeUntil } from 'rxjs';

const cancel$ = new Subject<void>();

const subscription = someLongRunningRequest$.pipe(
  takeUntil(cancel$)
).subscribe({
  next: result => console.log(result),
  complete: () => console.log('Luồng kết thúc')
});

// Khi người dùng nhấn nút Hủy:
cancel$.next();
```

Với `takeUntil`, **`cancel$.next()` mới là tín hiệu dừng**. `cancel$.complete()` đơn lẻ chỉ kết thúc notifier và **không khiến nguồn chính dừng**.

```ts
import { Subject, takeUntil } from 'rxjs';

const source$ = new Subject<number>();
const cancel$ = new Subject<void>();
const values: number[] = [];

source$.pipe(takeUntil(cancel$)).subscribe(value => values.push(value));

source$.next(1);
cancel$.complete(); // Không phải tín hiệu stop đối với takeUntil.
source$.next(2);

console.log(values); // [1, 2]
```

Với notifier dành cho **một lượt duy nhất**, có thể gọi `cancel$.next(); cancel$.complete()`. Nhưng nếu người dùng được phép bắt đầu nhiều lượt và bấm Hủy nhiều lần, **đừng hoàn tất Subject dùng chung quá sớm**: lần Hủy sau không thể phát `next` trên một Subject đã complete.

### 6.1. Đặt `takeUntil` bên trong hay bên ngoài `switchMap`?

**Hủy một tác vụ hiện tại và vẫn cho phép bắt đầu tác vụ mới**:

```ts
import { Subject, switchMap, takeUntil } from 'rxjs';

const start$ = new Subject<void>();
const cancel$ = new Subject<void>();

// api.download(): Observable<DownloadResult> do service cung cấp.
const downloads$ = start$.pipe(
  switchMap(() =>
    api.download().pipe(
      takeUntil(cancel$)
    )
  )
);
```

`cancel$.next()` dừng **inner hiện tại**; outer `start$` vẫn hoạt động, nên lần click tải sau vẫn được xử lý.

Nếu chuyển `takeUntil` ra ngoài:

```ts
const downloads$ = start$.pipe(
  switchMap(() => api.download()),
  takeUntil(cancel$)
);
```

thì `cancel$.next()` hoàn tất **toàn bộ pipeline** và hủy cả subscription đến `start$`. Một lần `start$.next()` mới **không thể** dùng lại subscription đã kết thúc. Đây có thể là đúng yêu cầu nếu Hủy nghĩa là **đóng vĩnh viễn phiên**, nhưng sai nếu UI có nút “Tải lại”.

### 6.2. Một component có nút Tải và Hủy

Ví dụ dùng `exhaustMap` để không tải chồng lấn, `takeUntil(cancel$)` chỉ hủy **inner của lượt đang tải**, và `takeUntilDestroyed` dọn vòng đời màn hình:

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, exhaustMap, map, of,
  startWith, takeUntil
} from 'rxjs';

interface ExportFile {
  id: string;
  downloadUrl: string;
}

type ExportState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'ready'; file: ExportFile }
  | { kind: 'error'; message: string }
  | { kind: 'cancelled' };

@Component({
  selector: 'app-export-download',
  standalone: true,
  template: `
    <button (click)="start()" [disabled]="state().kind === 'loading'">
      Tải kết quả
    </button>
    <button (click)="cancel()" [disabled]="state().kind !== 'loading'">
      Hủy tải
    </button>

    @if (state().kind === 'loading') {
      <p>Đang tải...</p>
    }
    @if (state().kind === 'ready') {
      <p>Tải xong dữ liệu.</p>
    }
    @if (state().kind === 'cancelled') {
      <p>Đã hủy theo dõi lượt tải.</p>
    }
    @if (state().kind === 'error') {
      <p>Không tải được dữ liệu.</p>
    }
  `
})
export class ExportDownloadComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly startRequests$ = new Subject<void>();
  private readonly cancelRequests$ = new Subject<void>();

  readonly state = signal<ExportState>({ kind: 'idle' });

  constructor() {
    this.startRequests$.pipe(
      exhaustMap(() =>
        this.http.get<ExportFile>('/api/exports/E01').pipe(
          map(file => ({ kind: 'ready', file } as const)),
          catchError(() =>
            of({ kind: 'error', message: 'API lỗi' } as const)
          ),
          takeUntil(this.cancelRequests$),
          startWith({ kind: 'loading' } as const)
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(nextState => this.state.set(nextState));
  }

  start(): void {
    if (this.state().kind === 'loading') return;
    this.startRequests$.next();
  }

  cancel(): void {
    if (this.state().kind !== 'loading') return;
    this.cancelRequests$.next();
    this.state.set({ kind: 'cancelled' });
  }
}
```

Trách nhiệm của từng công cụ:

- `startRequests$` mô tả những lần người dùng yêu cầu Tải.
- `exhaustMap` không tạo request khác khi request trước chưa kết thúc.
- `startWith` đặt state `loading` mỗi khi một inner được chấp nhận.
- `takeUntil(cancelRequests$)` dừng **inner của lượt hiện tại** khi người dùng bấm Hủy.
- `catchError` chuyển lỗi HTTP thành state lỗi mà không làm chết outer `startRequests$`.
- `takeUntilDestroyed` dọn cả pipeline khi component thực sự bị destroy.
- `state` là Signal giữ trạng thái **hiện tại**, không phải log mọi sự kiện.

Ví dụ dùng một ID cố định để tập trung vào vòng đời; ứng dụng thật cần ID đến từ route hoặc dữ liệu người dùng và phải kiểm tra quyền truy cập. Đồng thời, không nên coi hủy GET tải metadata là lệnh hủy việc **xuất file** trên server — nếu cần hủy job backend, phải có API riêng và trạng thái xác nhận từ backend.

### 6.3. Một hành động Hủy có được phát tới mọi tác vụ?

Tùy phạm vi. Nếu `cancelRequests$` là notifier của cả feature, `cancel$.next()` có thể dừng mọi subscription đang dùng nó. Nếu chỉ muốn hủy một request trong nhiều request đồng thời, cần **phân biệt bằng `requestId`** hoặc tạo notifier riêng cho từng request.

Đây là lý do không nên tạo một `globalCancel$` vô danh rồi gắn nó vào mọi HTTP request toàn ứng dụng: một click trên một màn hình có thể vô tình ngắt công việc của màn hình khác.

## 7. Hủy do route thay đổi khác với hủy do component destroy

Dùng hai điều kiện trong cùng pipeline không thừa nếu chúng đại diện cho hai vòng đời:

```ts
this.route.paramMap.pipe(
  map(params => params.get('id')),
  distinctUntilChanged(),
  switchMap(id => id
    ? this.http.get('/api/items/' + encodeURIComponent(id))
    : of(null)
  ),
  takeUntilDestroyed(this.destroyRef)
).subscribe(value => {
  // Dữ liệu của ID mới, hoặc null khi không có ID.
});
```

`switchMap` quản lý **vòng đời của mỗi ID**; `takeUntilDestroyed` quản lý **vòng đời của toàn component**.

Ngược lại, đặt `takeUntilDestroyed` trước `switchMap` có thể tạo bẫy:

```ts
// Không khuyến khích khi mục tiêu là dọn cả HTTP inner khi destroy.
this.route.paramMap.pipe(
  takeUntilDestroyed(this.destroyRef),
  switchMap(() => this.http.get('/api/items/current'))
).subscribe();
```

Khi `takeUntilDestroyed` ở **upstream**, nó làm luồng route kết thúc khi destroy; nhưng `switchMap` downstream có thể **đợi inner đang chạy hoàn tất** trước khi output complete. Vì vậy request vẫn có thể còn subscription cho tới lúc inner kết thúc. Để dọn cả inner ngay khi destroy, ưu tiên `takeUntilDestroyed` **ở cuối pipeline sau các toán tử tạo inner**, hoặc đặt quản lý destroy rõ ràng trong inner.

Cùng một nguyên tắc áp dụng cho `takeUntil(cancel$)` với `mergeMap`, `concatMap`, `switchMap` và `exhaustMap`: **vị trí toán tử quyết định phạm vi subscription thực sự bị đóng**.

## 8. Khi cần quản lý nhiều phiên hoặc đổi bộ lọc liên tục

Giả sử một màn hình có `orderId$` và một nút “Làm mới”. Với mỗi ID hiện tại, người dùng có thể nhấn refresh nhiều lần; mỗi refresh tạo một HTTP request. Khi ID thay đổi, **toàn bộ phiên của ID cũ** phải dừng:

```ts
import {
  Subject, distinctUntilChanged, map, merge,
  of, startWith, switchMap, exhaustMap
} from 'rxjs';

const refreshClicks$ = new Subject<void>();

const orderDetails$ = this.route.paramMap.pipe(
  map(params => params.get('orderId')),
  distinctUntilChanged(),
  switchMap(orderId => {
    if (orderId === null) return of(null);

    // Mỗi lần đổi orderId tạo một phiên refresh mới.
    return merge(
      of(undefined),       // Tải ngay lần đầu của phiên.
      refreshClicks$       // Sau đó tải khi người dùng bấm Làm mới.
    ).pipe(
      exhaustMap(() =>
        this.http.get(
          '/api/orders/' + encodeURIComponent(orderId)
        )
      )
    );
  }),
  takeUntilDestroyed(this.destroyRef)
);
```

Ở đây:

1. `switchMap` **tầng ngoài** dừng cả phiên của ID cũ khi `orderId` thay đổi.
2. `exhaustMap` **tầng trong** bỏ các click refresh mới nếu HTTP hiện tại chưa complete.
3. `takeUntilDestroyed` **cuối pipeline** dọn route stream và inner request khi component bị hủy.

Đây là một mô hình **phân tầng vòng đời**: hủy khi ID thay đổi, nhưng trong một ID thì ưu tiên request hiện tại. Nếu yêu cầu refresh mới phải thay request trước, dùng `switchMap` ở tầng trong; nếu yêu cầu mọi refresh được xếp hàng, cân nhắc `concatMap`, song thường không cần xếp hàng những lệnh GET giống nhau.

Đoạn code dùng cùng `refreshClicks$` ở các phiên; khi phiên ID cũ bị unsubscribe, một click sau đó chỉ được xử lý bởi phiên đang hoạt động. Với nhiều màn hình/ID cùng lúc, mỗi phiên có thể cần kênh refresh riêng hoặc khóa rõ ràng.

## 9. NgRx: hủy Effect theo entity/request ID

Khi hoạt động tải dữ liệu thuộc nhiều component hoặc cần chia sẻ state xuyên màn hình, việc quản lý ở một **NgRx Effect** có thể phù hợp hơn subscription nằm trong component.

Ta định nghĩa action có kiểu:

```ts
import { createAction, props } from '@ngrx/store';

export const loadRequested = createAction(
  '[Detail] Load Requested',
  props<{ entityId: string; requestId: string }>()
);

export const loadCancelled = createAction(
  '[Detail] Load Cancelled',
  props<{ requestId: string }>()
);

export const loadSucceeded = createAction(
  '[Detail API] Load Succeeded',
  props<{ requestId: string; name: string }>()
);

export const loadFailed = createAction(
  '[Detail API] Load Failed',
  props<{ requestId: string; message: string }>()
);
```

Một Effect điều phối request mới, và nhận hủy **đúng requestId**:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, filter, map, of, switchMap, takeUntil } from 'rxjs';

import {
  loadRequested, loadCancelled, loadSucceeded, loadFailed
} from './detail.actions';

interface EntityResponse {
  name: string;
}

@Injectable()
export class DetailEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(loadRequested),
      switchMap(({ entityId, requestId }) =>
        this.http.get<EntityResponse>(
          '/api/details/' + encodeURIComponent(entityId)
        ).pipe(
          map(entity => loadSucceeded({
            requestId,
            name: entity.name
          })),
          catchError(() =>
            of(loadFailed({
              requestId,
              message: 'Không đọc được dữ liệu'
            }))
          ),
          takeUntil(
            this.actions$.pipe(
              ofType(loadCancelled),
              filter(action => action.requestId === requestId)
            )
          )
        )
      )
    )
  );
}
```

Chính sách ở đây:

- Một `loadRequested` mới **thay thế** request hiện tại trong phạm vi subscription Effect này do `switchMap`.
- `loadCancelled` đúng `requestId` dừng **inner HTTP hiện tại**, không complete `Actions` và không kết thúc Effect.
- `catchError` nằm trong inner để một lần API lỗi không làm chết Effect.
- Reducer cần lưu `requestId` đang hoạt động, chỉ áp dụng kết quả phù hợp và chuyển thành `cancelled` khi action Hủy được xử lý. Không suy diễn trạng thái Hủy chỉ từ việc không thấy response.

**Giới hạn:** `switchMap` tầng ngoài sẽ hủy request cũ ngay cả khi `entityId` khác. Điều này đúng khi feature chỉ có **một nội dung được chọn** ở một thời điểm, nhưng có thể sai nếu ứng dụng cần tải nhiều entity đồng thời. Khi cần nhiều công việc theo khóa, nên quản lý concurrency/phân nhóm theo `entityId` hoặc `requestId`, không áp dụng `switchMap` toàn cục mà không xét nghiệp vụ.

### Phân biệt hủy quan sát với hủy giao dịch trong NgRx

Nếu `loadCancelled` chỉ có nghĩa “UI không muốn nhận dữ liệu của request này nữa”, reducer có thể ghi state `cancelled` ngay. Nhưng với lệnh như “hủy đơn hàng đã gửi” hoặc “hủy báo cáo đang tạo”, nên có cặp action phân biệt:

- `cancelRequested`: người dùng đưa ra ý định.
- `cancelSucceeded`/`cancelRejected`: backend **xác nhận** hoặc từ chối hủy.

Không được gọi `complete()` trên `Actions`, vì đó là kênh chung của toàn bộ luồng action chứ không phải một lệnh Hủy của người dùng.

## 10. Promise và những nguồn không có teardown thực

`switchMap`/`takeUntil` hủy **subscription**, không nhất thiết hủy **tác vụ**. Ví dụ:

```ts
import { from } from 'rxjs';

let resolvePromise!: (value: string) => void;
const task = new Promise<string>(resolve => {
  resolvePromise = resolve;
});

const subscription = from(task).subscribe(value => {
  console.log(value);
});

subscription.unsubscribe();
resolvePromise('Đã xử lý xong');

// Không log kết quả vì subscription đã đóng;
// nhưng Promise vẫn resolve và công việc đã chạy.
```

Nếu một API chỉ hỗ trợ Promise, có thể dùng `AbortController` với `fetch` hoặc API tương đương, rồi liên kết `abort()` với teardown **nếu bên tạo Promise hỗ trợ hủy**.

Ví dụ Observable riêng bao bọc `fetch` có abort:

```ts
import { Observable } from 'rxjs';

interface Profile {
  id: string;
  name: string;
}

function fetchProfile$(id: string): Observable<Profile> {
  return new Observable<Profile>(subscriber => {
    const controller = new AbortController();

    fetch('/api/profiles/' + encodeURIComponent(id), {
      signal: controller.signal
    }).then(async response => {
      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }
      return (await response.json()) as Profile;
    }).then(
      profile => {
        if (!subscriber.closed) {
          subscriber.next(profile);
          subscriber.complete();
        }
      },
      error => {
        if (!subscriber.closed) subscriber.error(error);
      }
    );

    return () => controller.abort();
  });
}
```

Lúc downstream unsubscribe, teardown gọi `abort()`. Cách bao bọc này chỉ minh họa việc liên kết **hủy subscription với AbortSignal**; trong Angular nên **ưu tiên `HttpClient`** khi phù hợp, thay vì tự viết wrapper cho mọi endpoint.

Một kết nối bị abort không chứng minh công việc đã tới server bị rollback; điều đó vẫn phụ thuộc giao thức/backend.

## 11. Những lỗi thiết kế dễ gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Nested subscribe trong mỗi `valueChanges` | Mở nhiều HTTP subscription độc lập, kết quả cũ có thể ghi đè mới | `switchMap` theo input, quản lý một pipeline |
| `debounceTime` trước `switchMap` nhưng cần hủy ngay khi gõ | Request cũ vẫn có thể phát trong lúc debounce | Đưa debounce/timer vào inner `switchMap` hoặc kiểm tra query đi kèm result |
| Chỉ dùng `takeUntilDestroyed` khi route param đổi mà component tái sử dụng | HTTP dữ liệu ID cũ không được hủy khi ID thay đổi | `route.paramMap.pipe(switchMap(...), takeUntilDestroyed(...))` |
| Đặt `takeUntilDestroyed` trước toán tử tạo inner | Outer complete nhưng inner có thể tiếp tục | Đặt lifecycle operator sau higher-order operator |
| Chỉ gọi `cancel$.complete()` | `takeUntil` không dừng nguồn chính | `cancel$.next()` trước; nếu cần mới complete notifier |
| Đặt `takeUntil(cancel$)` ngoài `switchMap` khi muốn Tải lại | Hủy luôn outer, không nhận start mới | Đặt `takeUntil` trong inner |
| Dùng một notifier cancel global cho mọi request | Hủy nhầm tác vụ không liên quan | Phạm vi owner rõ và `requestId` nếu cần |
| Dùng `exhaustMap` với tìm kiếm mới nhất | Bỏ query mới khi đang bận | `switchMap` |
| Gọi `finalize(() => markSuccess())` | Canceled/error cũng có thể bị coi là thành công | Chỉ xác nhận thành công từ response hợp lệ |
| Tin rằng unsubscribe POST là rollback | Backend có thể đã xử lý | API hủy nghiệp vụ, idempotency và đối chiếu server state |
| Hủy do `NavigationStart` bất kể hướng điều hướng | Request bị hủy cả khi navigation bị chặn hoặc không liên quan | Gắn sự kiện vào param/route/session đúng ngữ cảnh |
| `from(promise)` và tưởng cancel dừng Promise | Công việc vẫn tiếp tục | Dùng API hỗ trợ abort hoặc HTTP Observable có teardown |

### Hủy có thể tạo trạng thái không hoàn tất ở backend

Đôi khi người dùng **không cần kết quả** nhưng công việc server **vẫn cần tiếp tục**, ví dụ tạo báo cáo theo job ID. Đóng trang chỉ nên dừng **polling của trang**, không gửi lệnh hủy job. Ngược lại, nút “Hủy tạo báo cáo” cần gửi một API command riêng và đợi backend xác nhận. Tên nút và thông điệp UI phải phản ánh chính xác khác biệt này.

## 12. Kiểm thử thay đổi đầu vào và hủy

### 12.1. Query mới không nhận kết quả của request cũ

Dùng `Subject` làm nguồn điều khiển trong unit test:

```ts
import { Subject, switchMap } from 'rxjs';

describe('hủy khi input thay đổi', () => {
  it('không đẩy kết quả request cũ sau khi query mới tới', () => {
    const queries$ = new Subject<string>();
    const oldRequest$ = new Subject<string>();
    const newRequest$ = new Subject<string>();
    const received: string[] = [];

    const sub = queries$.pipe(
      switchMap(query =>
        query === 'old' ? oldRequest$ : newRequest$
      )
    ).subscribe(value => received.push(value));

    queries$.next('old');
    oldRequest$.next('old/1');

    queries$.next('new');
    oldRequest$.next('old/late');
    newRequest$.next('new/1');

    expect(received).toEqual(['old/1', 'new/1']);
    expect(oldRequest$.observers.length).toBe(0);

    sub.unsubscribe();
  });
});
```

Việc đọc `oldRequest$.observers.length` minh họa trạng thái subscriber trong test RxJS, nhưng có thể phụ thuộc API cụ thể; khi kiểm thử ứng dụng nên ưu tiên khẳng định **không có giá trị cũ xuất hiện**, hoặc dùng teardown spy để kiểm chứng hủy.

### 12.2. `HttpTestingController` kiểm tra HTTP cũ bị hủy

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient, HttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

describe('search HTTP cancellation', () => {
  it('hủy subscription HTTP trước khi gọi query mới', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });

    const http = TestBed.inject(HttpClient);
    const httpMock = TestBed.inject(HttpTestingController);
    const query$ = new Subject<string>();
    const received: string[][] = [];

    const sub = query$.pipe(
      switchMap(q =>
        http.get<string[]>('/api/search', { params: { q } })
      )
    ).subscribe(value => received.push(value));

    query$.next('A');
    const requestA = httpMock.expectOne(request =>
      request.url === '/api/search' &&
      request.params.get('q') === 'A'
    );

    query$.next('B');
    expect(requestA.cancelled).toBeTrue();

    const requestB = httpMock.expectOne(request =>
      request.url === '/api/search' &&
      request.params.get('q') === 'B'
    );

    requestB.flush(['B/result']);
    expect(received).toEqual([['B/result']]);

    sub.unsubscribe();
    httpMock.verify();
  });
});
```

Kiểm thử này cho thấy khi query B tới, **subscription HTTP A bị hủy**. Nó không kiểm tra backend có xử lý A hay không; testing backend chỉ mô phỏng request phía Angular.

### 12.3. Hủy inner nhưng outer còn hoạt động

```ts
import { Subject, switchMap, takeUntil } from 'rxjs';

describe('user cancel', () => {
  it('hủy lượt hiện tại nhưng vẫn bắt đầu lượt sau', () => {
    const starts$ = new Subject<void>();
    const cancel$ = new Subject<void>();
    const jobs: Subject<number>[] = [];
    const received: number[] = [];

    const sub = starts$.pipe(
      switchMap(() => {
        const job$ = new Subject<number>();
        jobs.push(job$);
        return job$.pipe(takeUntil(cancel$));
      })
    ).subscribe(value => received.push(value));

    starts$.next();
    jobs[0].next(1);
    cancel$.next();
    jobs[0].next(99);

    starts$.next();
    jobs[1].next(2);

    expect(jobs.length).toBe(2);
    expect(received).toEqual([1, 2]);

    sub.unsubscribe();
  });
});
```

### 12.4. Những biên nên kiểm tra thêm

1. Query A phát rồi query B đến **trước** response A; A đến muộn không ghi đè B.
2. Query đổi trong khoảng **debounce**: chính sách hủy ngay hay trì hoãn đã đúng chưa.
3. Route ID đổi khi component vẫn được dùng lại: request cũ bị dừng và UI hiển thị ID mới.
4. Component destroy giữa HTTP: không còn cập nhật Signal/Store từ subscription thuộc component.
5. Click Hủy trong lúc tải và sau khi hoàn tất: state phân biệt `cancelled` với `success`.
6. Click Hủy lần thứ hai sau khi Tải lại: notifier chưa bị `complete` sớm.
7. Một action Hủy sai `requestId`: không ngắt request khác.
8. HTTP lỗi và retry: `catchError` đặt đúng nơi để event stream vẫn hoạt động nếu yêu cầu.
9. Trường hợp request server đã hoàn tất nhưng client chưa nhận response: không tự báo rollback khi cancel.
10. Một route navigation bị guard chặn: không hủy sai công việc còn hợp lệ nếu chính sách chỉ dừng khi rời trang thành công.

## 13. Bài tập thực hành

### Bài A — Dự đoán kết quả khi nguồn đổi

```ts
import { Subject, switchMap } from 'rxjs';

const ids$ = new Subject<string>();
const a$ = new Subject<number>();
const b$ = new Subject<number>();
const results: number[] = [];

ids$.pipe(
  switchMap(id => id === 'A' ? a$ : b$)
).subscribe(value => results.push(value));

ids$.next('A');
a$.next(10);
ids$.next('B');
a$.next(20);
b$.next(30);
```

Hỏi: `results` là gì? Nếu component được tái sử dụng khi ID đổi, vì sao `ngOnDestroy` không thay thế được `switchMap`?

<details>
<summary>Đáp án bài A</summary>

`results = [10, 30]`. Giá trị `20` bị bỏ vì subscription tới `a$` đã được hủy khi ID `B` đến `switchMap`. Một component tái sử dụng khi param đổi có thể chưa bị destroy, nên `ngOnDestroy` không được gọi đúng thời điểm cần hủy dữ liệu của ID trước.

</details>

### Bài B — Tìm bẫy của debounce

Xét hai cách:

```ts
// Cách 1
query$.pipe(
  debounceTime(300),
  switchMap(q => api.search(q))
);

// Cách 2
query$.pipe(
  switchMap(q =>
    timer(300).pipe(
      switchMap(() => api.search(q))
    )
  )
);
```

Hỏi: khi query mới đến trong lúc request cũ còn chạy, cách nào hủy subscription request cũ **ngay tại lần phát query mới**? Cách nào chỉ hủy sau khi chờ debounce?

<details>
<summary>Đáp án bài B</summary>

**Cách 2**: `switchMap` ngoài nhận query mới ngay, hủy inner cũ rồi lập lịch timer 300 ms trước khi gọi API. **Cách 1**: query mới phải qua `debounceTime(300)` trước khi đến `switchMap`; request cũ còn có thể phát trong khoảng chờ. Hai cách đều hữu ích tùy chính sách hiển thị.

</details>

### Bài C — Người dùng Hủy rồi Tải lại

Có `startClicks$`, `cancelClicks$` và `api.load()` trả Observable HTTP. Chọn vị trí `takeUntil(cancelClicks$)` sao cho Hủy chỉ dừng lượt đang tải, không ngừng lắng nghe `startClicks$` cho lượt mới.

<details>
<summary>Đáp án bài C</summary>

```ts
const load$ = startClicks$.pipe(
  switchMap(() =>
    api.load().pipe(
      takeUntil(cancelClicks$)
    )
  )
);
```

`takeUntil` ở **inner**. Với mục tiêu dừng toàn bộ phiên không cho Tải lại, có thể đặt `takeUntil` ở ngoài. Nhớ `cancelClicks$` phải **phát `next`**, không chỉ `complete`.

</details>

### Bài D — Hủy đúng phạm vi route và backend

Người dùng mở `/reports/R01`, bấm “Xuất báo cáo”, rồi chuyển sang `/reports/R02`. Backend đã nhận lệnh tạo job R01 nhưng chưa trả kết quả. Sau đó người dùng bấm “Hủy tạo báo cáo” ở R02.

Hãy chỉ ra:

1. Subscription nào nên được dừng khi ID đổi?
2. Có thể coi job R01 đã bị hủy chỉ vì UI rời R01 không?
3. Một lệnh Hủy tạo báo cáo cần mang thông tin nào để không hủy nhầm job?
4. Trạng thái nào chỉ được xác nhận sau phản hồi server?

<details>
<summary>Gợi ý bài D</summary>

1. Dừng những subscription **hiển thị/theo dõi dữ liệu của R01** khi route chuyển sang R02; đồng thời các subscription thuộc component phải dọn khi destroy.
2. **Không.** Backend có thể tiếp tục xử lý job R01 sau khi UI ngừng nghe.
3. Command hủy phải có **jobId/reportId/requestId** phù hợp và kiểm soát quyền truy cập.
4. Chỉ kết luận `CANCELLED`/`FAILED`/`DONE` theo trạng thái backend có thẩm quyền; `cancelRequested` là ý định client, không phải xác nhận server.

</details>

## 14. Checklist thiết kế vòng đời subscription

- [ ] Nguồn đầu vào nào khiến kết quả cũ **không còn liên quan**? `FormControl`, `@Input`, route param hay Signal?
- [ ] Có dùng `switchMap` đúng lớp để hủy request theo **giá trị mới**, tránh nested subscribe?
- [ ] Nếu có debounce, đã hiểu request cũ còn sống **trước khi query mới đến switchMap** hay chưa?
- [ ] Component có thể được router **tái sử dụng** khi ID đổi không? Có quan sát `paramMap`/`queryParamMap` không?
- [ ] Vòng đời **component** đã được xử lý bằng `takeUntilDestroyed`, `toSignal` hoặc `AsyncPipe` chưa?
- [ ] Lifecycle operator đã được đặt **sau higher-order operator** khi cần dọn cả inner?
- [ ] Sự kiện Hủy của người dùng có `next` thật hay chỉ gọi `complete` trên notifier?
- [ ] Với nút Hủy rồi Tải lại, `takeUntil(cancel$)` được đặt **trong inner** chưa?
- [ ] Có nhiều request đồng thời không? Hủy có khóa `requestId`/entity ID phù hợp không?
- [ ] Có phân biệt `cancelRequested` với backend `cancelConfirmed` không?
- [ ] Có tránh dùng `complete`/`finalize` làm bằng chứng nghiệp vụ thành công không?
- [ ] Nếu nguồn là Promise, có cơ chế abort thực sự hay chỉ ngừng quan sát?
- [ ] Có kiểm thử response đến muộn, route reuse, destroy, retry và nút Hủy nhiều lần không?
- [ ] Những tác vụ phải tồn tại sau khi rời UI đã có owner service/store/backend phù hợp chưa?

**Ghi nhớ:** Hủy theo **đầu vào thay đổi** thường cần `switchMap`; hủy theo **vòng đời component** thường cần `takeUntilDestroyed`, `AsyncPipe` hoặc `toSignal`; hủy theo **thao tác người dùng** cần một event rõ ràng như `cancel$.next()` hoặc action có kiểu. Hãy đặt toán tử đúng phạm vi **inner, phiên hay toàn component**, giữ state hiện tại trong Signals/NgRx và không coi unsubscribe ở client là bằng chứng backend đã hủy nghiệp vụ.
