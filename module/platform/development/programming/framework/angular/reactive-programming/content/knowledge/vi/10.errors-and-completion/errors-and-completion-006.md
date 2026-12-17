# finalize cho dọn dẹp khi complete, error hoặc unsubscribe

Một tác vụ bất đồng bộ trong Angular thường có **đường bắt đầu** rất rõ: người dùng mở màn hình, bấm nút, nhập từ khóa hoặc chọn một bản ghi. Nhưng **đường kết thúc** có thể khác nhau: HTTP trả dữ liệu, HTTP báo lỗi, người dùng chuyển sang truy vấn khác, hoặc component bị hủy giữa chừng. Nếu chỉ dọn dẹp khi tác vụ thành công, các trường hợp còn lại dễ để lại trạng thái tải sai, tài nguyên chưa thu hồi hoặc thông tin đo đạc thiếu chính xác.

RxJS cung cấp operator `finalize(callback)` để gắn một hành động vào **vòng đời kết thúc của subscription**, bất kể việc kết thúc đó đến từ `complete`, `error` hay `unsubscribe`. Bài thuộc chương **Lỗi và hoàn tất** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

Điều quan trọng là hiểu đúng phạm vi của `finalize`: **nó phản ứng với việc subscription kết thúc, không quyết định vì sao subscription kết thúc và cũng không tự khởi tạo cơ chế hủy.**

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `complete`, `error`, `unsubscribe` và cách `finalize` phản ứng với từng trường hợp.
2. Sử dụng `finalize` cho cleanup, ghi nhận thời lượng hoặc kết thúc một phạm vi hoạt động mà không nhầm nó với callback thành công.
3. Chọn vị trí `finalize` phù hợp khi có `catchError`, `retry`, `switchMap` và `shareReplay`.
4. Dùng `AsyncPipe`, `takeUntilDestroyed` hoặc `toSignal` để xác định vòng đời subscription Angular; hiểu rằng `finalize` không thay các cơ chế này.
5. Tránh race condition khi nhiều HTTP request lần lượt thay nhau và cùng chỉnh cờ `loading`.
6. Kiểm thử chính xác callback `finalize` chạy khi nguồn hoàn tất, phát lỗi hoặc bị hủy trước khi hoàn tất.
7. Quyết định cleanup nào thuộc producer, cleanup nào thuộc consumer và khi nào cần một trạng thái nghiệp vụ riêng cho từng request.

## 2. Ba cách một subscription kết thúc

RxJS Observable có thể phát không hoặc nhiều giá trị `next`, rồi kết thúc bằng một trong hai thông báo đầu cuối `complete` hoặc `error`. Consumer cũng có thể chủ động gọi `unsubscribe()` khi không còn cần lắng nghe.

| Cách kết thúc | Ai kích hoạt? | Observer nhận callback gì? | `finalize` chạy? |
| --- | --- | --- | --- |
| `complete()` | Nguồn Observable hoàn tất tự nhiên. | `subscribe({ complete })` được gọi. | **Có** |
| `error(reason)` | Nguồn kết thúc bởi lỗi chưa được phục hồi. | `subscribe({ error })` được gọi. | **Có** |
| `subscription.unsubscribe()` | Consumer trực tiếp hủy subscription. | Không tự gọi `complete` hoặc `error`. | **Có** |
| `switchMap` thay inner Observable | Operator hủy subscription của inner cũ. | Inner không vì vậy tự báo `complete`; output ngoài vẫn có thể tiếp tục. | **Có**, đối với `finalize` thuộc inner cũ |
| `takeUntil(notifier)` nhận một giá trị | Operator hoàn tất output theo tín hiệu notifier. | Observer **phía sau `takeUntil`** nhận `complete`. | **Có** |

Trường hợp cuối cần đặc biệt chú ý. `takeUntil` và `takeUntilDestroyed` là các operator có thể **làm output hoàn tất** khi nguồn thông báo hủy phát giá trị. Vì vậy callback `complete` đặt ở **phía sau** các operator này có thể chạy khi vòng đời component kết thúc. Điều đó **khác** với việc consumer gọi `unsubscribe()` thủ công, vốn không sinh thông báo `complete`. Dù khác nhau về notification, cả hai đều kích hoạt `finalize` của subscription bị đóng.

```mermaid
flowchart TD
    A[Consumer subscribe] --> B[Observable tạo nguồn hoặc bắt đầu công việc]
    B --> C[Phát next zero hoặc nhiều lần]
    C --> D{Kết thúc như thế nào?}
    D -->|Nguồn complete| E[Thông báo complete]
    D -->|Nguồn error| F[Thông báo error]
    D -->|Consumer unsubscribe| G[Không tự thông báo complete]
    E --> H[Subscription đóng]
    F --> H
    G --> H
    H --> I[Chạy teardown và callback finalize]
    I --> J[Thu hồi tài nguyên / ghi nhận kết thúc]
```

**Nguyên tắc:** `complete` và `error` nói về *kết quả vòng đời nguồn*; `unsubscribe` nói về *quyết định ngừng tiêu thụ*; `finalize` nói về *công việc cần làm khi subscription kết thúc*. Không dùng một trong ba khái niệm này để suy ra khái niệm còn lại nếu không có hợp đồng bổ sung.

## 3. Ví dụ tối thiểu: một callback cho cả ba trường hợp

```ts
import { NEVER, finalize, of, throwError } from 'rxjs';

// 1. Hoàn tất bình thường.
of('done').pipe(
  finalize(() => console.log('A: finalize')),
).subscribe({
  next: value => console.log('A:', value),
  complete: () => console.log('A: complete'),
});

// 2. Phát lỗi.
throwError(() => new Error('HTTP lỗi')).pipe(
  finalize(() => console.log('B: finalize')),
).subscribe({
  error: error => console.log('B: error', error.message),
});

// 3. Hủy khi nguồn chưa hoàn tất.
const pending = NEVER.pipe(
  finalize(() => console.log('C: finalize')),
).subscribe({
  complete: () => console.log('C: complete'),
});

pending.unsubscribe();
```

Ý nghĩa đầu ra:

- Luồng **A** nhận `done`, observer nhận `complete`, rồi cleanup gắn bởi `finalize` được thực hiện.
- Luồng **B** chuyển lỗi vào callback `error`, và vẫn chạy cleanup.
- Luồng **C** chưa phát giá trị hay `complete`. Khi gọi `unsubscribe()`, nó chỉ chạy cleanup; không có thông báo `C: complete`.

`finalize` là một **operator**: nó trả về một Observable mới, và callback gắn với **mỗi subscription đi qua đoạn luồng đó**. Gọi `finalize(() => ...)` khi chưa có ai subscribe không khiến callback chạy ngay. Nếu source hoàn tất đồng bộ như `of(...)`, callback có thể chạy **ngay trong lúc thực hiện `subscribe()`**.

### So sánh với các cơ chế liên quan

| Cơ chế | Khi `complete` | Khi `error` | Khi hủy trực tiếp | Công dụng đúng |
| --- | --- | --- | --- | --- |
| `subscribe({ complete })` | Có | Không | Không | Xử lý thông báo hoàn tất bình thường của output. |
| `subscribe({ error })` | Không | Có | Không | Xử lý lỗi đầu cuối nếu còn phát ra tới observer. |
| `tap({ complete })` | Có | Không | Không | Quan sát thông báo hoàn tất khi đi qua pipeline. |
| `tap({ error })` | Không | Có | Không | Quan sát thông báo lỗi khi đi qua pipeline. |
| `finalize(callback)` | Có | Có | Có | Cleanup, telemetry, kết thúc phạm vi subscription. |
| Hàm teardown do `new Observable` trả về | Có | Có | Có | Giải phóng tài nguyên **do chính producer tạo**. |

Không nên biến `finalize` thành nơi xác định request **đã thành công**. Nó cũng chạy khi request thất bại hoặc bị hủy bởi thao tác chuyển màn hình.

## 4. `finalize` làm gì và không làm gì?

Hình dung luồng gồm hai phía:

- **Producer** có thể tạo timer, event listener, WebSocket listener hoặc một HTTP request.
- **Consumer** đăng ký dữ liệu, tạo loading indicator hoặc bắt đầu một phép đo.

Hàm teardown của `new Observable` thường chịu trách nhiệm thu hồi những gì **producer đã tạo**, còn `finalize` cho phép lớp vận hành hoặc tiêu thụ thực hiện việc kết thúc **gắn với một subscription cụ thể**.

```ts
import { Observable, finalize } from 'rxjs';

function heartbeat$(): Observable<number> {
  return new Observable<number>(subscriber => {
    let count = 0;
    const id = setInterval(() => subscriber.next(++count), 1000);

    // Trách nhiệm của producer.
    return () => {
      clearInterval(id);
      console.log('Producer: đã xóa timer');
    };
  });
}

const subscription = heartbeat$().pipe(
  finalize(() => console.log('Consumer: phiên lắng nghe kết thúc')),
).subscribe(value => console.log('tick', value));

subscription.unsubscribe();
```

Khi consumer hủy, timer được dọn qua teardown của nguồn và callback `finalize` cũng chạy. Không dùng `finalize` để bù cho việc producer quên `clearInterval`: nếu API tự tạo timer hoặc listener thì nơi cấp phát phải có hợp đồng thu hồi tương ứng.

**`finalize` không tự gọi `unsubscribe()`**. Nếu subscription vào `interval` tồn tại mãi và không có cơ chế dừng, việc thêm `finalize(...)` không làm timer tự kết thúc. Cần có sự kiện hoàn tất, tín hiệu hủy hoặc consumer chủ động unsubscribe.

### 4.1. Cleanup được đăng ký theo subscription, không chỉ theo Observable

```ts
import { Subject, finalize } from 'rxjs';

const events = new Subject<string>();
let finalized = 0;

const observed$ = events.pipe(
  finalize(() => { finalized++; }),
);

const a = observed$.subscribe();
const b = observed$.subscribe();

a.unsubscribe();
console.log(finalized); // 1: chỉ subscription a kết thúc.

events.next('still working'); // b vẫn đang nghe.
b.unsubscribe();
console.log(finalized); // 2: subscription b cũng đã kết thúc.
```

Một `Subject` là nguồn multicast, nhưng hai người nghe vẫn có **hai subscription riêng**. `finalize` đặt **sau** nguồn, trong pipeline mỗi consumer, chạy một lần cho mỗi subscription đó. Nó không tự `complete` nguồn `Subject` khi một người nghe rời đi.

Với callback cleanup có side effect, hãy thiết kế thao tác dọn dẹp an toàn, không phụ thuộc vào việc observer còn mở hay không. RxJS không gọi lại cùng một finalizer vì consumer lặp `unsubscribe()` trên cùng subscription đã đóng.

## 5. `catchError`: vị trí `finalize` quyết định đoạn luồng được quan sát

`catchError` có thể chặn một error và **thay nguồn bị lỗi bằng một Observable dự phòng**. Do đó, vị trí `finalize` trước hay sau `catchError` ảnh hưởng **thời điểm** nó chạy và ý nghĩa của log.

```ts
import { catchError, finalize, of, throwError } from 'rxjs';

const source$ = throwError(() => new Error('timeout'));

// Theo dõi chính nguồn ban đầu.
source$.pipe(
  finalize(() => console.log('original source ended')),
  catchError(() => of('fallback')),
).subscribe(console.log);

// Theo dõi toàn bộ chuỗi kể cả fallback.
source$.pipe(
  catchError(() => of('fallback')),
  finalize(() => console.log('whole recovered chain ended')),
).subscribe(console.log);
```

Ở cả hai phiên, subscriber cuối đều nhận `fallback` và hoàn tất bình thường. Nhưng:

- `finalize` **trước** `catchError` gắn với lần đăng ký vào **nguồn ban đầu**. Nó chạy khi nguồn lỗi và bị giải phóng, dù downstream còn tiếp tục bằng fallback.
- `finalize` **sau** `catchError` gắn với **toàn bộ chuỗi đã có khả năng phục hồi**. Nó chạy khi fallback hoàn tất, hoặc khi consumer hủy toàn chuỗi trước đó.

Với fallback không hoàn tất như một nguồn cập nhật liên tục, `finalize` cuối chuỗi không chạy cho đến khi toàn bộ subscription được đóng. Vì vậy, đừng dùng `finalize` sau `catchError` để suy ra *chính xác thời điểm request ban đầu dừng* nếu fallback còn sống dài hạn.

### 5.1. Bắt lỗi bên trong `switchMap` để giữ nguồn thao tác còn hoạt động

Trong Angular, người dùng có thể nhập nhiều từ khóa. Nếu một lần tìm kiếm lỗi, lần nhập tiếp theo vẫn phải hoạt động:

```ts
const state$ = query$.pipe(
  switchMap(query => api.search(query).pipe(
    map(items => ({ status: 'ready' as const, query, items })),
    catchError(() => of({
      status: 'error' as const,
      query,
      message: 'Tìm kiếm thất bại',
    })),
    finalize(() => console.debug('Kết thúc request', query)),
  )),
);
```

`query$` là Observable từ khóa và `api.search(query)` là HTTP Observable giả định có sẵn. `catchError` nằm **trong inner request**, nên lỗi một request được chuyển thành một giá trị state; `query$` bên ngoài vẫn tiếp nhận truy vấn tiếp theo. `finalize` ở cùng inner cũng chạy khi yêu cầu bị hủy bởi `switchMap` lúc có từ khóa mới.

Nếu đặt `catchError` ở ngoài cùng và fallback hoàn tất, toàn bộ chuỗi tìm kiếm có thể ngừng phản ứng với những thay đổi tiếp theo. Nếu chuyển lỗi thành một state, hãy cung cấp nhánh `loading` và chính sách stale result rõ ràng; mục 8 có ví dụ component đầy đủ.

## 6. `retry`: phân biệt mỗi lần thử và cả chiến dịch

`retry` tạo thêm **lần đăng ký tới upstream** khi nguồn báo lỗi theo cấu hình. Một `finalize` nằm **trước `retry`** thuộc vòng đời mỗi lần thử; một `finalize` nằm **sau `retry`** thuộc vòng đời cả chuỗi thử lại.

```ts
import { defer, finalize, of, retry, throwError } from 'rxjs';

let attempt = 0;
let eachAttemptFinalized = 0;
let operationFinalized = 0;

const unstable$ = defer(() => {
  attempt++;
  if (attempt < 3) {
    return throwError(() => new Error('temporary'));
  }
  return of('ok');
});

unstable$.pipe(
  finalize(() => { eachAttemptFinalized++; }),
  retry(2),
  finalize(() => { operationFinalized++; }),
).subscribe({
  next: value => console.log(value), // ok
  error: error => console.error(error),
});

console.log(attempt);             // 3
console.log(eachAttemptFinalized); // 3
console.log(operationFinalized);   // 1
```

**Đọc ngữ nghĩa, không chỉ nhìn con số:**

- `retry(2)` cho phép tối đa **hai lần đăng ký lại sau lần đầu**, tổng ba lần thử trong ví dụ.
- Cleanup của **mỗi lần thử upstream** được gắn ở trước `retry`.
- Cleanup của **toàn bộ hoạt động** được gắn ở cuối pipeline và chạy một lần khi thành công hoặc thất bại sau khi hết lần thử; nếu người dùng hủy giữa chừng thì nó cũng chạy.

Nếu hiện/ẩn spinner theo **toàn bộ hoạt động có retry**, đặt vòng đời spinner ở cấp hoạt động; không tắt rồi bật spinner mỗi lần thử. Nếu cần đo latency từng attempt, có thể đặt đo lường ở upstream của `retry`.

Với `retry({ count: 2, delay: 500 })`, việc hủy subscription trong thời gian chờ thử lại cũng ngắt lịch retry; `finalize` ở cấp toàn chuỗi chạy khi hủy. Không thử lại vô hạn các lỗi không thể khôi phục như đầu vào không hợp lệ hoặc từ chối quyền truy cập chỉ vì có operator `retry`.

## 7. `switchMap`: cleanup của request cũ khác cleanup của toàn màn hình

Vấn đề quen thuộc trong Reactive Programming là người dùng chọn sản phẩm A, rồi lập tức chọn B khi HTTP của A chưa hoàn tất. `switchMap` sẽ unsubscribe inner Observable A trước khi tạo inner subscription B.

```ts
const details$ = selectedId$.pipe(
  switchMap(id => api.getById(id).pipe(
    finalize(() => console.log('Request ended:', id)),
  )),
  finalize(() => console.log('Whole detail subscription ended')),
);
```

| Sự kiện | `finalize` bên trong `switchMap` | `finalize` bên ngoài |
| --- | --- | --- |
| Request A hoàn tất bình thường | Chạy cho A. | Chưa chạy nếu `selectedId$` vẫn hoạt động. |
| Chọn B trong lúc A đang chờ | Chạy cho A do inner A bị unsubscribe. | Chưa chạy. |
| Request B lỗi và inner đã được phục hồi bằng `catchError` | Chạy cho B. | Chưa chạy nếu outer vẫn hoạt động. |
| Toàn bộ consumer của `details$` unsubscribe khi request B đang chờ | Chạy cho B. | Chạy cho toàn subscription. |

**Không nhầm cleanup inner với trạng thái của request hiện tại.** Nếu request A bị hủy ngay khi B bắt đầu, `finalize(A)` vẫn chạy. Vì thế, mã:

```ts
switchMap(id => api.getById(id).pipe(
  finalize(() => loading.set(false)),
))
```

là một thiết kế dễ gây race khi `loading` là cờ chung cho cả màn hình. Cleanup của A có thể tắt spinner trong khi B đang được khởi động hoặc vẫn đang chạy. Tốt hơn là để **mỗi emission của state** mang `id` và `status`, hoặc dùng một bộ đếm/request token có hợp đồng rõ ràng nếu thực sự có nhiều tác vụ đồng thời.

Trong ví dụ tiếp theo, `finalize` chỉ ghi nhận lifecycle và không trực tiếp quyết định trạng thái render.

## 8. Ví dụ Angular: tìm kiếm có trạng thái và finalize đúng phạm vi

Ta xây một component đơn giản với `FormControl`, HTTP request cho từ khóa hiện tại và một union state. Khi người dùng đổi từ khóa, `switchMap` hủy request cũ; khi component bị hủy, `AsyncPipe` kết thúc subscription của view.

### 8.1. API service

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type Product = Readonly<{
  id: string;
  name: string;
}>;

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(term: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products', {
      params: { q: term },
    });
  }
}
```

Ví dụ giả định ứng dụng có `provideHttpClient()` và API tương ứng. Nơi dùng dữ liệu có thể bổ sung việc xác thực schema/chuẩn hóa response nếu backend không bảo đảm kiểu đã khai báo.

### 8.2. Component tạo đúng một chuỗi trạng thái

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  Observable,
  catchError,
  debounceTime,
  distinctUntilChanged,
  finalize,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

// Product và SearchApi được định nghĩa ở trên.

type SearchState =
  | Readonly<{ status: 'idle' }>
  | Readonly<{ status: 'loading'; term: string }>
  | Readonly<{ status: 'ready'; term: string; items: readonly Product[] }>
  | Readonly<{ status: 'error'; term: string; message: string }>;

@Component({
  selector: 'app-search-products',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  template: `
    <input [formControl]="query" placeholder="Tìm sản phẩm" />

    @if (state$ | async; as state) {
      @switch (state.status) {
        @case ('idle') {
          <p>Nhập từ khóa để bắt đầu.</p>
        }
        @case ('loading') {
          <p>Đang tìm: {{ state.term }}</p>
        }
        @case ('error') {
          <p>{{ state.message }}</p>
        }
        @case ('ready') {
          <p>{{ state.items.length }} kết quả cho {{ state.term }}</p>
          @for (item of state.items; track item.id) {
            <p>{{ item.name }}</p>
          } @empty {
            <p>Không có sản phẩm phù hợp.</p>
          }
        }
      }
    }
  `,
})
export class SearchProductsComponent {
  private readonly api = inject(SearchApi);
  readonly query = new FormControl('', { nonNullable: true });

  readonly state$: Observable<SearchState> = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(term => term.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(term => {
      if (!term) {
        return of<SearchState>({ status: 'idle' });
      }

      return this.api.search(term).pipe(
        map((items): SearchState => ({ status: 'ready', term, items })),
        catchError(() => of<SearchState>({
          status: 'error',
          term,
          message: 'Không tìm thấy dữ liệu vì request thất bại.',
        })),
        startWith({ status: 'loading', term } as SearchState),
        finalize(() => console.debug('Request subscription ended', term)),
      );
    }),
  );
}
```

**Vì sao cách này nhất quán?**

- `query.valueChanges` là nguồn sự kiện do form sở hữu, `startWith` đưa giá trị hiện tại vào lần đăng ký đầu.
- `debounceTime(250)` giảm request khi nhập liên tiếp; `distinctUntilChanged` bỏ các từ khóa lặp sau chuẩn hóa.
- `switchMap` biến request cũ thành không còn hợp lệ khi từ khóa mới đến.
- `startWith({status: 'loading'})` gắn trạng thái tải vào đúng **term** của request.
- `catchError` biến lỗi request thành **giá trị trạng thái**, nên luồng form tiếp tục hoạt động cho truy vấn kế tiếp.
- `finalize` quan sát vòng đời **từng request**, không sửa một cờ loading chung.
- `AsyncPipe` là chủ subscription của view và tự unsubscribe khi view bị hủy.

**Một giới hạn cần nói rõ:** Vì có `debounceTime(250)`, request cũ chỉ bị hủy **khi từ khóa mới vượt qua debounce**, không phải ngay ở phím gõ đầu tiên. Nếu yêu cầu UX là vô hiệu hóa kết quả cũ ngay khi người dùng bắt đầu gõ, cần thêm tín hiệu invalidation từ input thô hoặc một phiên bản truy vấn trong state.

### 8.3. Timeline hoàn tất, hủy và lỗi

| Thời điểm | Sự kiện | State dự kiến | `finalize` |
| --- | --- | --- | --- |
| `t0` | Nhập `ang`, hết debounce | `loading(ang)` | Chưa chạy cho `ang`. |
| `t1` | Nhập `angular`, hết debounce trong lúc `ang` đang chờ | `loading(angular)` | Chạy cho `ang` do unsubscribe. |
| `t2` | HTTP `angular` thành công | `ready(angular, items)` | Chạy cho `angular` khi inner hoàn tất. |
| `t3` | Nhập `rxjs` rồi HTTP lỗi | `error(rxjs)` | Chạy cho `rxjs` sau nhánh phục hồi. |
| `t4` | Nhập từ khóa tiếp | `loading(term mới)` | Luồng form vẫn nhận giá trị mới. |
| `t5` | Rời trang trong lúc request còn chờ | Consumer không cần state nữa | Chạy cho inner đang chờ khi `AsyncPipe` unsubscribe. |

Unsubscribe `HttpClient` thường khiến hoạt động HTTP phía **client** bị hủy nếu chưa hoàn tất. Nó **không chứng minh** tác vụ đã được backend hủy hoặc transaction đã rollback. `finalize` là hook tại phía subscription client, không phải thông báo xác nhận thành công nghiệp vụ từ server.

## 9. Cleanup và trạng thái loading: các trường hợp dễ sai

### 9.1. Khi có một request độc lập duy nhất

Nếu một tác vụ có vòng đời tách biệt, code có thể sử dụng `finalize` để đóng tài nguyên giao diện tương ứng, chẳng hạn dừng phép đo thời gian hoặc bỏ trạng thái “đang chạy” của **chính tác vụ đó**.

```ts
const startedAt = performance.now();

api.getSummary().pipe(
  finalize(() => {
    const elapsedMs = performance.now() - startedAt;
    console.debug('Subscription kết thúc sau', elapsedMs, 'ms');
  }),
).subscribe({
  next: summary => render(summary),
  error: error => showError(error),
});
```

Đoạn code giả định `api`, `render` và `showError` đã được định nghĩa trong phạm vi ví dụ. Với đo thời gian **từ lúc subscribe**, cách an toàn hơn là dùng `defer` để ghi lại thời điểm bắt đầu ở **mỗi subscription**:

```ts
import { defer, finalize } from 'rxjs';

const monitored$ = defer(() => {
  const startedAt = performance.now();

  return api.getSummary().pipe(
    finalize(() => {
      console.debug('elapsedMs', performance.now() - startedAt);
    }),
  );
});
```

Nếu có hai subscriber, mỗi người có `startedAt` riêng; không dùng biến thời gian chung được tạo trước rồi suy rằng nó đại diện cho vòng đời từng request.

### 9.2. Khi request thay nhau liên tục

Với màn hình có `switchMap`, spinner là một phần của **state yêu cầu hiện hành**, không phải một cờ độc lập mà mọi request cũ đều có quyền tắt. Ví dụ phản mẫu:

```ts
// Anti-pattern: cờ loading chung bị cleanup của yêu cầu cũ sửa.
query$.pipe(
  switchMap(term => {
    loading.set(true);
    return api.search(term).pipe(
      finalize(() => loading.set(false)),
    );
  }),
).subscribe();
```

Khi `query$` phát từ khóa mới, `switchMap` cần dọn inner cũ, gọi `finalize` của inner cũ và khởi tạo inner mới. Việc set cờ trước/sau cleanup có thể khiến UI xuất hiện những trạng thái trung gian không mong muốn. Đặc biệt, nếu có thêm retry, nhiều consumer hoặc request song song, một boolean chung càng không có đủ thông tin để đại diện mọi tác vụ.

**Giải pháp phù hợp hơn:** phát `loading(term)` trước request, `ready(term, data)` khi thành công, `error(term, message)` khi thất bại và để `switchMap` chọn request còn hiệu lực. Nếu sản phẩm muốn biểu diễn nhiều request đồng thời, dùng một tập request token hoặc mô hình số lượng tác vụ hoạt động có kiểm soát; đừng dùng `finalize` của request bất kỳ để tắt toàn bộ spinner.

### 9.3. Khi yêu cầu tự hoàn tất đồng bộ

Với `of(value)`, `EMPTY` hoặc một callback SDK phát xong ngay trong `subscribe`, `finalize` có thể chạy trước khi biến giữ subscription được gán xong:

```ts
import { of, finalize } from 'rxjs';

let finished = false;

const subscription = of(42).pipe(
  finalize(() => { finished = true; }),
).subscribe();

console.log(finished);            // true
console.log(subscription.closed); // true
```

Vì vậy không viết `finalize` với giả định biến `subscription` chắc chắn đã được gán từ câu lệnh `const subscription = ...` đang thực thi. Cleanup nên dựa vào tài nguyên và dữ liệu được khai báo rõ trong lexical scope của lần đăng ký.

## 10. Chia sẻ nguồn: `finalize` ở upstream khác ở từng consumer

Trong ứng dụng Angular, nhiều consumer có thể đọc cùng một Observable được chia sẻ bằng `share` hoặc `shareReplay`. Vị trí `finalize` đối với operator chia sẻ quyết định **đang dọn subscription upstream hay đang dọn từng consumer**.

```ts
import { Observable, finalize, share } from 'rxjs';

let sourceStarted = 0;
let sourceTornDown = 0;
let consumerFinished = 0;

const source$ = new Observable<number>(subscriber => {
  sourceStarted++;
  let value = 0;
  const timer = setInterval(() => subscriber.next(++value), 1000);

  return () => {
    sourceTornDown++;
    clearInterval(timer);
  };
});

const shared$ = source$.pipe(
  finalize(() => console.log('Upstream subscription ended')),
  share(),
);

const forConsumers$ = shared$.pipe(
  finalize(() => { consumerFinished++; }),
);

const a = forConsumers$.subscribe();
const b = forConsumers$.subscribe();

console.log(sourceStarted); // 1: share dùng một upstream.

a.unsubscribe();
console.log(consumerFinished); // 1: A đã đóng.
console.log(sourceTornDown);    // 0: B vẫn giữ upstream.

b.unsubscribe();
console.log(consumerFinished); // 2
console.log(sourceTornDown);    // 1: consumer cuối cùng rời đi.
```

`share()` mặc định dùng `refCount`-style behavior để ngắt nguồn khi không còn consumer. `finalize` **trước `share`** theo dõi subscription upstream đang được chia sẻ; `finalize` **sau `share`** theo dõi từng subscription của consumer. Với một nguồn dùng chung còn nhiều người nghe, cleanup của consumer A không nên đóng socket hoặc timer mà consumer B vẫn cần.

Khi dùng `shareReplay({ bufferSize: 1, refCount: true })`, cần đặc biệt xác định vòng đời upstream đối với nguồn còn sống lâu và ngữ nghĩa cache khi nguồn đã complete. `refCount: true` giúp upstream nguồn dài hạn được ngắt khi số consumer về 0, nhưng **không có nghĩa mọi lần subscribe sau đó đều tạo request HTTP mới** nếu kết quả hoàn tất đã được cache. Cần mô tả rõ chính sách cache/refresh độc lập với `finalize`.

## 11. Cleanup trong Angular: vòng đời thuộc ai?

`finalize` không tự quản lý lúc component bị hủy. Nó cần kết hợp với một cơ chế **tạo và kết thúc subscription** phù hợp.

| Cách tiêu thụ | Chủ subscription | Điều kiện kết thúc | `finalize` có ý nghĩa gì? |
| --- | --- | --- | --- |
| `{{ state$ | async }}` | `AsyncPipe` | View bị hủy hoặc input Observable đổi | Cleanup của pipeline đang được template dùng. |
| `toSignal(state$, ...)` | `toSignal` đăng ký ngay khi được tạo | Mặc định dọn theo injection context | Theo dõi vòng đời cầu nối Observable → Signal. |
| `state$.pipe(takeUntilDestroyed(destroyRef)).subscribe(...)` | Code Angular gọi subscribe | Context tương ứng bị hủy, output của `takeUntilDestroyed` hoàn tất | Cleanup của pipeline và tác vụ con khi context bị hủy. |
| NgRx Effect | NgRx runtime giữ đăng ký Effect | Theo scope Effect và operator/action hủy | Cleanup của request trong Effect theo vòng đời từng action. |

### 11.1. `takeUntilDestroyed` và `finalize`

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval, finalize } from 'rxjs';

@Component({
  selector: 'app-heartbeat',
  standalone: true,
  template: '',
})
export class HeartbeatComponent {
  private readonly destroyRef = inject(DestroyRef);

  startHeartbeat(): void {
    interval(1000).pipe(
      finalize(() => console.debug('Heartbeat cleaned')),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(tick => console.debug(tick));
  }
}
```

Ví dụ `startHeartbeat` chỉ nên được gọi **một lần** cho một phiên lắng nghe; `takeUntilDestroyed` không ngăn tự động việc code gọi `subscribe` nhiều lần. Khi component bị hủy, `takeUntilDestroyed` làm output kết thúc và giải phóng subscription tới `interval`, vì thế `finalize` chạy. Không đặt cleanup cao hơn một operator tạo inner stream nếu việc hoàn tất outer có thể để inner tiếp tục; thông thường, hãy gắn cơ chế dọn vòng đời ở cuối chuỗi tiêu thụ.

### 11.2. NgRx Effect: dọn request theo action, không nhầm với success

Một Effect có thể xử lý action tải chi tiết; `finalize` hữu ích cho log/telemetry của request, còn state nghiệp vụ do action thành công/thất bại quyết định.

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { of } from 'rxjs';
import { catchError, finalize, map, switchMap } from 'rxjs/operators';

@Injectable()
export class DetailsEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(DetailsApi);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(DetailsActions.loadRequested),
    switchMap(({ id }) => this.api.getById(id).pipe(
      map(detail => DetailsActions.loadSucceeded({ detail })),
      catchError(() => of(DetailsActions.loadFailed({ id }))),
      finalize(() => console.debug('Request kết thúc:', id)),
    )),
  ));
}
```

`DetailsApi` và các action được giả định đã khai báo trong feature. `switchMap` phù hợp khi action tải mới làm kết quả trước trở nên lỗi thời; `finalize` chạy khi request thành công, thất bại hoặc bị thay thế bởi request mới. Không dispatch `loadSucceeded` từ `finalize`, vì nó cũng chạy khi hủy và lỗi. Với Effect xử lý lệnh ghi cần thực hiện đủ, chọn operator khác theo hợp đồng nghiệp vụ thay vì mặc định dùng `switchMap`.

## 12. Kiểm thử ba đường kết thúc

Để tin rằng cleanup thực sự chạy, unit test nên quan sát **điểm dọn dẹp** thay vì chỉ so sánh output cuối cùng. Dùng `Subject` giúp chủ động phát `next`, `complete`, `error`, sau đó kiểm tra `finalize`.

### 12.1. Một callback cho complete, error và unsubscribe

```ts
import { Subject, finalize } from 'rxjs';

describe('finalize', () => {
  it('chạy sau complete và không chạy lặp khi unsubscribe thêm', () => {
    const source = new Subject<number>();
    let runs = 0;
    let completed = 0;

    const subscription = source.pipe(
      finalize(() => runs++),
    ).subscribe({
      complete: () => completed++,
    });

    source.next(1);
    expect(runs).toBe(0);

    source.complete();
    expect(completed).toBe(1);
    expect(runs).toBe(1);
    expect(subscription.closed).toBeTrue();

    subscription.unsubscribe();
    expect(runs).toBe(1);
  });

  it('chạy khi error', () => {
    const source = new Subject<number>();
    let finalized = 0;
    const errors: unknown[] = [];

    source.pipe(
      finalize(() => finalized++),
    ).subscribe({ error: error => errors.push(error) });

    const failure = new Error('simulated failure');
    source.error(failure);

    expect(errors).toEqual([failure]);
    expect(finalized).toBe(1);
  });

  it('chạy khi unsubscribe dù không nhận complete', () => {
    const source = new Subject<number>();
    let completed = false;
    let finalized = 0;

    const subscription = source.pipe(
      finalize(() => finalized++),
    ).subscribe({ complete: () => { completed = true; } });

    subscription.unsubscribe();

    expect(completed).toBeFalse();
    expect(finalized).toBe(1);
  });
});
```

Các ví dụ dùng matcher Jasmine phổ biến trong Angular. Chúng xác nhận callback `finalize` chạy một lần **cho mỗi subscription**, kể cả khi nguồn không tự hoàn tất.

### 12.2. Test `switchMap`: hủy A khi chuyển B, hủy B khi rời view

```ts
import { Observable, Subject, finalize, switchMap } from 'rxjs';

it('finalize inner A khi chuyển B, và inner B khi hủy view', () => {
  const selectedId$ = new Subject<string>();
  const released: string[] = [];

  function load(id: string): Observable<string> {
    // Nguồn cố ý không phát hoặc tự hoàn tất.
    return new Observable<string>(() => {
      return () => released.push(id);
    });
  }

  const subscription = selectedId$.pipe(
    switchMap(id => load(id).pipe(
      finalize(() => console.debug('finalized', id)),
    )),
  ).subscribe();

  selectedId$.next('A');
  expect(released).toEqual([]);

  selectedId$.next('B');
  expect(released).toEqual(['A']);

  subscription.unsubscribe();
  expect(released).toEqual(['A', 'B']);
});
```

Test có hai dấu hiệu khác nhau: callback `finalize` có thể được spy/log và teardown của producer được ghi vào `released`. Đối với logic nghiệp vụ thật, nên assert cả thao tác hủy/giải phóng tài nguyên và dữ liệu/state được đưa tới consumer, không chỉ log.

### 12.3. Angular HTTP: xác minh request cũ đã bị hủy phía client

Có thể kiểm thử component `SearchProductsComponent` ở mục 8 với `HttpTestingController`:

```ts
import { ComponentFixture, TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('SearchProductsComponent', () => {
  let fixture: ComponentFixture<SearchProductsComponent>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [SearchProductsComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    fixture = TestBed.createComponent(SearchProductsComponent);
    http = TestBed.inject(HttpTestingController);
    fixture.detectChanges(); // AsyncPipe đăng ký stream.
  });

  afterEach(() => {
    fixture.destroy();
    http.verify();
  });

  it('hủy request A khi B đi qua debounce', fakeAsync(() => {
    const query = fixture.componentInstance.query;

    query.setValue('A');
    tick(250);
    fixture.detectChanges();

    const requestA = http.expectOne(req =>
      req.url === '/api/products' && req.params.get('q') === 'A',
    );

    query.setValue('B');
    tick(250);
    fixture.detectChanges();

    expect(requestA.cancelled).toBeTrue();

    const requestB = http.expectOne(req =>
      req.url === '/api/products' && req.params.get('q') === 'B',
    );

    requestB.flush([{ id: 'b1', name: 'Sản phẩm B' }]);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Sản phẩm B');
    expect(fixture.nativeElement.textContent).not.toContain('Sản phẩm A');
  }));
});
```

`HttpTestingController.expectOne` cho phép kiểm tra `TestRequest.cancelled` khi `switchMap` unsubscribe request cũ. Với bộ test thực, nên kiểm tra state `error` và việc nhập lại từ khóa sau lỗi; đồng thời kiểm tra `finalize` qua telemetry spy nếu cần chứng minh callback được gọi. `http.verify()` phát hiện các request chưa được xử lý theo hợp đồng test; nó không xác nhận backend thật đã ngừng xử lý request.

### 12.4. Ma trận kiểm thử theo phạm vi

| Kịch bản | Cần xác nhận |
| --- | --- |
| HTTP hoàn tất thành công | State `ready` được phát; `finalize` của request chạy. |
| HTTP lỗi, `catchError` tạo state `error` | Luồng ngoài còn nhận hành động mới; `finalize` của request chạy. |
| User đổi ID khi request còn chờ | Inner cũ bị unsubscribe; `finalize` inner cũ chạy; state mới mang ID mới. |
| Component bị hủy khi request đang chờ | `AsyncPipe`/`takeUntilDestroyed` dừng subscription; `finalize` chạy. |
| Retry thành công sau nhiều lần thử | `finalize` cấp attempt chạy mỗi lần thử; cấp hoạt động chạy khi toàn chuỗi kết thúc. |
| Hai consumer của nguồn `share()` | Cleanup consumer A không đóng upstream còn phục vụ B. |
| Callback `complete` và hủy thủ công | Hủy thủ công không tự gọi `complete`; `takeUntil` có thể làm output `complete`. |
| Request cũ bị hủy trong lúc có request mới | Không cho cleanup cũ kết luận trạng thái `ready`/`loading` của request mới. |

## 13. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Cho rằng `finalize` chỉ chạy khi thành công | Hủy và lỗi cũng bị coi là thành công. | Success state chỉ đến từ emission/response hợp lệ. |
| Chỉ cleanup trong `subscribe({ complete })` | Không dọn khi error hoặc unsubscribe thủ công. | Dùng producer teardown hoặc `finalize` tùy quyền sở hữu. |
| Thêm `finalize` rồi tưởng source `interval` sẽ tự ngừng | Subscription dài hạn vẫn sống; callback chưa có cơ hội chạy. | Dùng `AsyncPipe`, `takeUntilDestroyed` hoặc unsubscribe có chủ đích. |
| Đặt `finalize` sau `catchError` mà tưởng theo dõi riêng HTTP gốc | Callback có thể đợi fallback hoàn tất. | Đặt theo đúng lớp nguồn/chuỗi cần đo. |
| Không phân biệt `finalize` trước và sau `retry` | Đếm sai số lần cleanup hoặc time measurement. | Theo dõi attempt và toàn hoạt động ở hai vị trí khác nhau. |
| Dùng một cờ `loading` bị mọi inner `finalize` chỉnh | Cleanup cũ có thể tác động trạng thái request mới. | View state có `term`/`id` và union `loading/ready/error`. |
| Dùng `finalize` upstream của `share` để dọn từng consumer | Callback có thể chỉ chạy khi upstream chung kết thúc. | Đặt `finalize` theo đúng lớp consumer hoặc upstream. |
| Component tự gọi `complete()` lên `Subject` của service root | Consumer khác mất luồng dùng chung. | Consumer unsubscribe; producer sở hữu lifecycle nguồn. |
| Gọi `unsubscribe()` và coi server transaction đã rollback | Kết luận sai về hành vi backend. | Xác nhận qua API nghiệp vụ và trạng thái server. |
| Đặt `catchError` ngoài `switchMap` cho chuỗi dài hạn | Một lỗi HTTP có thể kết thúc phản ứng với thao tác mới. | Bắt lỗi trong inner request; chuyển thành giá trị state. |
| Gọi `subscribe()` nhiều lần trong getter hoặc event handler | Tạo nhiều subscription độc lập, nhiều lần cleanup khó kiểm soát. | Tạo luồng khai báo và chỉ đăng ký theo vòng đời rõ ràng. |
| Dựa vào thứ tự log cleanup để điều khiển UI | Dễ phụ thuộc chi tiết operator và race bất đồng bộ. | Dùng mô hình state và nguồn sự thật duy nhất. |

## 14. Bài thực hành: dashboard tải trạng thái đơn hàng

Một dashboard Angular theo dõi đơn hàng do người dùng chọn. Người dùng có thể chọn A, rồi B trước khi A trả response; request B có thể bị lỗi. UI cũng có nút retry và có thể bị đóng giữa chừng. API `GET /api/orders/{id}` trả dữ liệu một lần rồi hoàn tất; người dùng không được cập nhật dữ liệu cũ của A khi đã chọn B.

**Dữ kiện tình huống:**

| Mốc | Sự kiện | Kỳ vọng |
| --- | --- | --- |
| `t=0ms` | Chọn đơn A. | Hiển thị `loading(A)`; bắt đầu HTTP A. |
| `t=120ms` | Chọn đơn B khi HTTP A chưa xong. | Hủy inner A; bắt đầu B; hiển thị `loading(B)`. |
| `t=200ms` | Backend của A đã xử lý xong dù client hủy. | Không nhận `ready(A)`; không kết luận server đã rollback. |
| `t=260ms` | HTTP B báo lỗi. | Hiển thị `error(B)`; luồng chọn đơn vẫn hoạt động. |
| `t=300ms` | Người dùng yêu cầu retry B. | Gọi lại API cho B theo chính sách retry đã định. |
| `t=360ms` | Người dùng rời trang khi request retry còn chờ. | Ngắt subscription; cleanup chạy; không phát UI mới. |

Các mốc tính từ lúc bắt đầu tình huống, là dữ kiện mô phỏng để thiết kế luồng. Không giả định request A và B có liên hệ nghiệp vụ hay được server thực hiện trong một transaction.

**Yêu cầu:**

1. Tạo `ViewState` với ít nhất `loading`, `ready`, `error`, mỗi state chứa `orderId`.
2. Dùng `switchMap` theo `selectedOrderId$` để đảm bảo A không thể trở thành state hiện hành sau khi đã chọn B.
3. Đặt một `finalize` để ghi nhận kết thúc **từng request HTTP**, và một `finalize` nếu cần ghi nhận kết thúc **toàn subscription của view**. Nêu lúc mỗi callback chạy ở timeline trên.
4. Quyết định `catchError` nên ở trong hay ngoài `switchMap` và giải thích ảnh hưởng đến thao tác chọn đơn tiếp theo.
5. Thiết kế retry B: nêu rõ thứ tự `retry` và `finalize` nếu cần theo dõi **mỗi lần thử** so với **cả chiến dịch**.
6. Chứng minh vì sao không nên dùng `finalize(() => isLoading = false)` với một boolean chung không gắn request.
7. Viết tối thiểu bốn test: complete, error, hủy A khi chuyển B, và hủy toàn subscription khi rời trang. Bổ sung kiểm tra request retry nếu mở rộng.

### Gợi ý tự đối chiếu

Với `switchMap`, `finalize(A)` chạy ở `t=120ms` do inner A bị unsubscribe, trong khi `finalize` toàn view **chưa chạy** nếu `selectedOrderId$` còn phát. B lỗi ở `t=260ms`, nên `finalize(B)` chạy sau khi inner B chuyển thành state lỗi qua `catchError` và hoàn tất. Retry B là **một phiên request mới**; nếu người dùng rời trang ở `t=360ms` khi request còn chờ, `finalize` của request retry và của toàn view đều chạy. Cập nhật trạng thái phải dựa vào `orderId` và emission hợp lệ, không dựa vào việc callback cleanup báo “xong”.

## 15. Checklist khi review `finalize`

- [ ] Đã phân biệt `complete`, `error` và `unsubscribe`; biết `finalize` chạy trong cả ba đường.
- [ ] Cleanup không tự suy ra request thành công, thất bại hay bị hủy nếu không có tín hiệu kết quả riêng.
- [ ] Mỗi `finalize` được đặt ở đúng phạm vi: nguồn gốc, inner request, mỗi lần retry, toàn hoạt động hay từng consumer.
- [ ] Producer có teardown để dọn timer, listener hoặc handle do chính producer tạo.
- [ ] Subscription dài hạn có điều kiện dừng rõ ràng; `finalize` không được nhầm là operator tự hủy.
- [ ] `catchError` ở vị trí phù hợp để lỗi một request không làm ngừng toàn bộ UI nếu không mong muốn.
- [ ] Cleanup của request cũ không được ghi đè state/loading của request mới.
- [ ] `AsyncPipe`, `toSignal`, `takeUntilDestroyed` hoặc NgRx Effect quản lý vòng đời theo chủ sở hữu.
- [ ] Nguồn dùng chung không bị một consumer vô tình đóng; chính sách `shareReplay`/cache được ghi rõ.
- [ ] Đã kiểm thử callback cleanup khi success, error, unsubscribe, retry và switchMap hủy inner.
- [ ] Không dựa vào việc hủy HTTP phía client để kết luận backend đã hoàn tác.

**Ghi nhớ:** `finalize` là điểm chung của ba đường kết thúc **complete, error và unsubscribe**. Đặt nó ở đúng phạm vi subscription để dọn dẹp hoặc ghi nhận vòng đời; dùng thông báo kết quả và trạng thái có kiểu để xác định thành công/thất bại; dùng `switchMap` hoặc cơ chế vòng đời Angular để quyết định **lúc nào cần hủy**. Sự tách biệt này giúp chương trình phản ứng dễ đọc, tránh race và dễ kiểm thử.
