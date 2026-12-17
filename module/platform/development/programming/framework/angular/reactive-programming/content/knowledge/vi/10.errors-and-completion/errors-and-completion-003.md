# Giữ luồng sự kiện sống sau khi một yêu cầu riêng lẻ thất bại

Người dùng tìm “xe đạp” trong một ứng dụng Angular, nhưng máy chủ tạm thời trả lỗi. Giao diện hiển thị “Không thể tải dữ liệu”. Sau đó người dùng nhập “máy ảnh” và mong đợi một lần tìm kiếm mới. Nếu `catchError` đặt sai chỗ, lần tìm đầu tiên có thể làm **toàn bộ luồng sự kiện ngừng hoạt động**: ô nhập vẫn thay đổi, nhưng không request nào được gửi tiếp.

Đây là vấn đề cốt lõi của chương **Lỗi và hoàn tất** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển trạng thái. Riêng bài này tập trung vào việc **khoanh vùng lỗi của từng tác vụ bất đồng bộ**, để một request thất bại vẫn cho phép nguồn sự kiện dài hạn như `valueChanges`, `Subject` hoặc NgRx `Actions` tiếp tục phát các yêu cầu tiếp theo.

Điều cần hiểu ngay từ đầu: **lỗi (`error`) là thông báo kết thúc của một Observable subscription**. `catchError` không biến một nguồn đã lỗi thành nguồn tiếp tục chạy như cũ; toán tử này **thay thế phần luồng gặp lỗi bằng một Observable khác**. Nếu cấu trúc luồng phù hợp, chỉ inner Observable của request hiện tại kết thúc và outer Observable vẫn sống.

Các ví dụ dùng TypeScript ở chế độ `strict`, RxJS 7 và cách viết Angular thông dụng. Các API tên `ListingApi` hoặc `ListingApiService` trong ví dụ là lớp giả định của ứng dụng, được mô tả đủ chữ ký để người học có thể tự triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt ba loại thông báo `next`, `error` và `complete` của Observable.
2. Giải thích vì sao một `error` không được xử lý sẽ chấm dứt pipeline và có thể làm một biểu mẫu ngừng gọi HTTP cho các lần nhập sau.
3. Đặt `catchError` **bên trong** `switchMap` (hoặc toán tử làm phẳng tương tự) để xử lý lỗi của từng request mà vẫn nghe outer stream.
4. Biểu diễn kết quả thành công và thất bại bằng kiểu trạng thái rõ ràng, tránh coi lỗi là danh sách rỗng.
5. Kết hợp `retry` có giới hạn, `finalize`, hủy request cũ và quản lý subscription đúng vòng đời.
6. Áp dụng cùng nguyên tắc với Angular Reactive Forms, Signals và NgRx Effects.
7. Viết marble test và test `HttpTestingController` chứng minh lỗi của lần A không cản trở lần B.

## 2. Ba thông báo của Observable: `next`, `error`, `complete`

Một Observable có thể phát **không, một hoặc nhiều** thông báo `next(value)`. Sau đó nó có thể `complete()` hoặc `error(reason)`. Trong hợp đồng Observable, `error` và `complete` là **hai thông báo kết thúc loại trừ nhau** đối với cùng một subscription; sau một thông báo kết thúc, subscriber không nhận tiếp `next` từ subscription đó.

```ts
import { Observable } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  subscriber.next(1);
  subscriber.next(2);
  subscriber.error(new Error('Nguồn thất bại'));
  subscriber.next(3); // Không được giao tới subscriber đã đóng.
});

source$.subscribe({
  next: value => console.log('next:', value),
  error: error => console.log('error:', (error as Error).message),
  complete: () => console.log('complete'),
});

// next: 1
// next: 2
// error: Nguồn thất bại
// Không in "next: 3"; không gọi complete.
```

| Thông báo | Ý nghĩa | Có tiếp tục nhận `next` trên subscription này không? |
|---|---|---|
| `next(value)` | Một giá trị được phát ra, có kiểu `T` trong `Observable<T>` | Có, nếu nguồn chưa kết thúc |
| `complete()` | Nguồn kết thúc bình thường | Không |
| `error(reason)` | Nguồn kết thúc với lỗi | Không |
| `unsubscribe()` | Bên sử dụng chủ động ngắt subscription | Không; đây **không phải** thông báo `complete` hay `error` |

Generic `Observable<T>` định kiểu **giá trị trong kênh `next`**. Nó không định nghĩa một kiểu lỗi riêng bằng tham số generic thứ hai. Trong RxJS, lỗi đi qua kênh `error`, có thể là `Error`, `HttpErrorResponse` hoặc giá trị khác; khi xử lý nên xem lỗi là `unknown` trước khi kiểm tra.

### “Nguồn sống” nghĩa là gì?

Với Angular Reactive Forms:

```ts
const formValues$ = keywordControl.valueChanges;
```

`valueChanges` là một **outer Observable dài hạn** thường còn phát cho tới khi vòng đời sử dụng kết thúc. Mỗi giá trị có thể tạo một **inner Observable HTTP**. Mục tiêu là giữ subscription tới `formValues$` còn hoạt động, ngay cả khi **một inner HTTP** phát `error`. Không có cách “hồi sinh” chính subscription của HTTP sau khi nó đã phát lỗi; thay vào đó, một emission mới của outer sẽ tạo một inner mới.

## 3. Lỗi dễ gặp: bắt lỗi ở ngoài `switchMap`

Xét một luồng tìm kiếm mà mỗi từ khóa tạo một request:

```ts
import { Observable, switchMap, catchError, of } from 'rxjs';

interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
}

interface ListingApi {
  search(query: string): Observable<readonly Listing[]>;
}

function problematicSearch(
  queries$: Observable<string>,
  api: ListingApi,
): Observable<readonly Listing[]> {
  return queries$.pipe(
    switchMap(query => api.search(query)),
    catchError(() => of<readonly Listing[]>([])),
  );
}
```

Giả sử outer phát `'xe đạp'` và request cho từ khóa này lỗi. `switchMap` chuyển lỗi inner ra output của chính nó. `catchError` nằm **bên ngoài** bắt lỗi đó và thay thế **toàn bộ** pipeline bằng `of([])`. Sau khi `[]` được phát, `of([])` hoàn tất; subscription tới outer `queries$` không còn. Người dùng nhập `'máy ảnh'` sau đó nhưng pipeline đã kết thúc.

```text
queries$:            "xe đạp"  --------- "máy ảnh" -------->
                         |
HTTP xe đạp:          ---- error!
                         |
switchMap output:     ---- error!        (subscription dừng)
                         |
catchError ngoài:         [] |complete|

Các sự kiện tiếp theo của queries$ không đến được subscriber này.
```

Điểm tinh tế: `catchError` **đã “xử lý” lỗi**, nên bên nhận không thấy một thông báo `error` nữa. Tuy nhiên, điều đó **không đồng nghĩa** với việc outer vẫn được theo dõi. `catchError` đã chuyển sang Observable thay thế; khi Observable thay thế hoàn tất, toàn bộ chuỗi cũng hoàn tất.

Hai sai lầm có thể xuất hiện cùng lúc:

- **Luồng chết sau lỗi:** các thay đổi tiếp theo của form không còn tạo request.
- **Gộp lỗi và kết quả rỗng:** `[]` cũng là kết quả hợp lệ của một lần tìm kiếm thành công không có tin; giao diện không thể phân biệt máy chủ lỗi với “không tìm thấy”.

Nếu thật sự muốn kết thúc một quy trình sau lỗi đầu tiên, bắt ở ngoài có thể là chính sách đúng. Nhưng với **ô tìm kiếm tiếp diễn**, cần giới hạn phạm vi lỗi ở từng request.

## 4. Đặt `catchError` trong inner Observable

Hãy chuyển `catchError` vào **bên trong** hàm được truyền cho `switchMap`:

```ts
import { catchError, map, of, switchMap } from 'rxjs';

type SearchResult =
  | { readonly kind: 'success'; readonly query: string; readonly items: readonly Listing[] }
  | { readonly kind: 'failure'; readonly query: string; readonly message: string };

function resilientSearch(
  queries$: Observable<string>,
  api: ListingApi,
): Observable<SearchResult> {
  return queries$.pipe(
    switchMap(query =>
      api.search(query).pipe(
        map((items): SearchResult => ({
          kind: 'success',
          query,
          items,
        })),
        catchError(() => of<SearchResult>({
          kind: 'failure',
          query,
          message: 'Không thể tải danh sách. Vui lòng thử lại.',
        })),
      ),
    ),
  );
}
```

Mỗi lần outer phát một query, `switchMap` subscribe vào một inner HTTP mới. Nếu inner lỗi, `catchError` **thay inner lỗi bằng một Observable phát giá trị `failure` rồi hoàn tất**. Vì lỗi được xử lý trước khi thoát khỏi inner, outer subscription không nhận thông báo `error`.

Diễn biến mong đợi:

```text
queries$:              A -------------- B -------------- C ---->
inner A:                 --- error!
catchError A:                failure(A) |complete|
inner B:                                 ----- success(B) |complete|
inner C:                                                    --- error!
catchError C:                                                    failure(C)

output:                    failure(A)      success(B)          failure(C) --->
outer subscription:        vẫn hoạt động xuyên suốt
```

`catchError` **không tự thực hiện lại request**. Nó tạo một kết quả thay thế cho lần lỗi. Nếu muốn thử lại cùng request, dùng `retry` với chính sách riêng (phần sau) hoặc gửi thêm một lệnh tìm kiếm.

### Vì sao phải đặt ở trong?

| Vị trí `catchError` | Lỗi của request A | Có xử lý query B đến sau không? |
|---|---|---|
| Sau `switchMap` ở outer pipeline | Thay thế toàn bộ chuỗi đã lỗi bằng một nguồn fallback | Thường **không**, nếu fallback như `of(...)` hoàn tất |
| Trong `api.search(A).pipe(...)` của inner | Chỉ thay thế request A bằng một giá trị fallback | **Có**, khi outer còn được subscribe |
| Ở service HTTP dùng chung cho nhiều caller | Tùy service trả về fallback gì | Phải xem chính xác service trả kiểu dữ liệu và lỗi nào |

Một nguyên tắc thiết kế dễ nhớ: **lỗi tại ranh giới tác vụ độc lập nên được xử lý gần tác vụ đó**, nếu nghiệp vụ muốn các tác vụ khác tiếp tục.

## 5. Giữ lỗi như dữ liệu trạng thái, tránh che giấu thất bại

Người dùng cần biết khi nào hệ thống đang tải, đã nhận dữ liệu, hay cần thử lại. Vì vậy nên biểu diễn trạng thái bằng một *discriminated union* thay vì nhiều cờ `loading`, `hasError`, `items` có thể mâu thuẫn:

```ts
export type SearchState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly items: readonly Listing[];
    }
  | {
      readonly kind: 'failure';
      readonly query: string;
      readonly message: string;
    };
```

| `kind` | Dữ liệu có mặt | Ngữ nghĩa |
|---|---|---|
| `idle` | Không có truy vấn đang tải | Chưa tìm hoặc đã xóa điều kiện tìm kiếm |
| `loading` | `query` | Một lượt tìm kiếm đang chờ kết quả |
| `success` | `query`, `items` | HTTP thành công; `items: []` là **thành công rỗng** |
| `failure` | `query`, `message` | Lượt HTTP thất bại, cho phép thông báo lỗi và thử lại |

Nhờ đó, `failure` là **giá trị bình thường trong kênh `next`** của `Observable<SearchState>`; nó không kết thúc subscription. Điều này khác với một thông báo `error` của Observable.

```ts
const failureValue: SearchState = {
  kind: 'failure',
  query: 'xe đạp',
  message: 'Tìm kiếm chưa thành công',
};

const state$ = of<SearchState>(failureValue);
// Observable phát một state "failure" như giá trị next, rồi complete bình thường.
```

Trong hệ thống có nhiều loại lỗi, có thể dùng `errorCode` với các giá trị phân biệt như `'network' | 'rate-limited' | 'server'`, nhưng thông tin lộ ra UI nên là thông điệp an toàn và có ích. Không trực tiếp in stack trace, token hoặc nội dung lỗi nội bộ từ máy chủ.

## 6. Các cách thay thế lỗi: `of`, `EMPTY`, `throwError` và `retry`

Mỗi Observable được trả từ `catchError` dẫn đến hành vi khác nhau:

```ts
import { EMPTY, catchError, of, throwError } from 'rxjs';

// Biến lỗi thành một giá trị để UI hiển thị:
const withFailure$ = request$.pipe(
  catchError(() => of<SearchState>({
    kind: 'failure',
    query: 'xe đạp',
    message: 'Không thể tải dữ liệu',
  })),
);

// Bỏ qua giá trị của request lỗi; inner hoàn tất mà không phát gì:
const ignored$ = request$.pipe(
  catchError(() => EMPTY),
);

// Chuyển tiếp lỗi ra ngoài khi không thể xử lý ở tầng này:
const rethrown$ = request$.pipe(
  catchError(error => throwError(() => error)),
);
```

Giả sử `request$` là một Observable HTTP. Ý nghĩa:

- `of(failure)` phát một giá trị và complete. Đặt trong `switchMap` cho phép UI biết **request đã thất bại** mà outer vẫn tiếp tục.
- `EMPTY` complete mà không phát giá trị. Nếu trước đó UI đã nhận `loading`, nó có thể **kẹt ở loading** cho tới một sự kiện khác. Dùng `EMPTY` khi thực sự muốn bỏ qua lỗi không cần phản hồi UI, chẳng hạn một nhánh telemetry không quan trọng.
- `throwError(() => error)` tiếp tục báo `error` cho tầng bên ngoài. Nó phù hợp khi tầng hiện tại không có đủ chính sách xử lý; nếu không có tầng khác bắt lỗi, toàn bộ output sẽ kết thúc.
- `retry(...)` **đăng ký lại vào nguồn** sau khi lỗi, theo chính sách số lần và thời gian. Nó phải được thiết kế riêng, không thay thế việc hiển thị `failure` sau khi hết lượt thử.

Trong code minh họa này, `SearchState` và `request$` là những định nghĩa đã giới thiệu ở phần trước; mỗi đoạn thể hiện một lựa chọn thay vì cần sử dụng cả ba cùng lúc.

Không nên dùng:

```ts
catchError(() => of<readonly Listing[]>([]))
```

cho luồng giao diện nếu lỗi cần hiển thị. Cách đó khiến **HTTP lỗi** và **HTTP thành công nhưng không có kết quả** giống hệt nhau. Nếu nghiệp vụ thực sự cho phép dùng dữ liệu mặc định khi lỗi, hãy thể hiện ý nghĩa của fallback (ví dụ `kind: 'cached'` hoặc `stale: true`) và ghi rõ nguồn dữ liệu.

## 7. Ví dụ Angular đầy đủ: một lần lỗi không làm hỏng ô tìm kiếm

Facade dưới đây dùng `FormControl` nhận giá trị nhập, `switchMap` điều phối HTTP, `catchError` **bên trong inner** và `shareReplay` chia sẻ trạng thái cho nhiều nơi đọc. Khi một request lỗi, người dùng có thể sửa từ khóa và tìm tiếp.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  Observable, catchError, concat, distinctUntilChanged, map,
  of, shareReplay, startWith, switchMap,
} from 'rxjs';

export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
}

export type SearchState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly items: readonly Listing[];
    }
  | {
      readonly kind: 'failure';
      readonly query: string;
      readonly message: string;
    };

function readableError(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      return 'Không thể kết nối. Hãy kiểm tra mạng rồi thử lại.';
    }
    if (error.status === 429) {
      return 'Có quá nhiều yêu cầu. Hãy thử lại sau.';
    }
    if (error.status >= 500) {
      return 'Máy chủ đang gặp sự cố. Hãy thử lại sau.';
    }
  }
  return 'Không thể tìm tin. Vui lòng thử lại.';
}

@Injectable({ providedIn: 'root' })
export class ListingSearchFacade {
  private readonly http = inject(HttpClient);

  readonly keyword = new FormControl('', { nonNullable: true });

  readonly state$: Observable<SearchState> = this.keyword.valueChanges.pipe(
    startWith(this.keyword.value),
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      // Vẫn cho chuỗi rỗng đi tới switchMap để hủy request cũ.
      if (query === '') {
        return of<SearchState>({ kind: 'idle' });
      }

      const response$: Observable<SearchState> = this.http
        .get<readonly Listing[]>('/api/listings', {
          params: { q: query },
        })
        .pipe(
          map((items): SearchState => ({
            kind: 'success',
            query,
            items,
          })),
          catchError((error: unknown) => of<SearchState>({
            kind: 'failure',
            query,
            message: readableError(error),
          })),
        );

      return concat(
        of<SearchState>({ kind: 'loading', query }),
        response$,
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

**Diễn biến khi người dùng tìm lần lượt “xe đạp” rồi “máy ảnh”:**

1. `startWith` đưa giá trị form ban đầu vào pipeline. Với chuỗi rỗng, `switchMap` trả `idle`.
2. Khi người dùng nhập `'xe đạp'`, pipeline phát `loading('xe đạp')` rồi subscribe HTTP tương ứng.
3. Nếu HTTP lỗi, `catchError` đổi lỗi thành `failure('xe đạp')`. Inner kết thúc bình thường **sau khi phát giá trị failure**. Subscription tới `valueChanges` vẫn còn.
4. Người dùng nhập `'máy ảnh'`. Outer phát giá trị mới, `switchMap` tạo inner mới; UI phát `loading('máy ảnh')` rồi `success` hoặc `failure` tùy request.
5. Nếu người dùng thay đổi từ khóa **trong khi** request trước chưa xong, `switchMap` ngắt subscription inner cũ trước khi theo dõi inner mới.
6. Xóa từ khóa tạo `idle`; nó cũng khiến request cũ bị ngắt. Không đặt `filter(query => query !== '')` trước `switchMap` nếu muốn xóa làm hủy request.

Trong ví dụ này `distinctUntilChanged` ngăn xử lý những chuỗi chuẩn hóa lặp liên tiếp. Nhưng nếu người dùng gặp lỗi rồi bấm nút **“Thử lại”** mà không đổi từ khóa, một lệnh riêng sẽ cần được đưa vào luồng; không nên lọc mất lệnh đó bằng comparator của query (mục 10).

`http.get<readonly Listing[]>` chỉ khai báo kiểu TypeScript và không xác thực JSON thực tế. Với dữ liệu API không đáng tin, nên lấy `unknown` và kiểm tra/parse trước khi phát `success`. Lỗi parser ném ra trong `map` cũng sẽ được `catchError` bên trong inner xử lý, nên không phá outer stream.

### Template sử dụng `AsyncPipe`

```ts
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ReactiveFormsModule } from '@angular/forms';

@Component({
  standalone: true,
  selector: 'app-listing-search',
  imports: [AsyncPipe, ReactiveFormsModule],
  templateUrl: './listing-search.component.html',
})
export class ListingSearchComponent {
  readonly facade = inject(ListingSearchFacade);
}
```

```html
<input type="search"
       aria-label="Tìm tin cho thuê"
       [formControl]="facade.keyword" />

@if (facade.state$ | async; as view) {
  @if (view.kind === 'idle') {
    <p>Nhập từ khóa để bắt đầu.</p>
  } @else if (view.kind === 'loading') {
    <p role="status">Đang tìm: {{ view.query }}</p>
  } @else if (view.kind === 'failure') {
    <p role="alert">{{ view.message }}</p>
  } @else if (view.kind === 'success') {
    @if (view.items.length === 0) {
      <p>Không có tin phù hợp.</p>
    } @else {
      @for (item of view.items; track item.id) {
        <article>
          <h3>{{ item.title }}</h3>
          <p>{{ item.pricePerDayVnd }} VND/ngày</p>
        </article>
      }
    }
  }
}
```

`AsyncPipe` quản lý subscription theo vòng đời view; `shareReplay({ bufferSize: 1, refCount: true })` cho các subscriber vào **cùng instance** `state$` chia sẻ một pipeline. Khi không còn subscriber, upstream được ngắt; có subscriber mới, `startWith` lấy giá trị form hiện tại để bắt đầu theo dõi trở lại. Không tạo một `http.get(...).pipe(shareReplay(...))` mới trong mỗi lần một component đọc, nếu mục tiêu là dùng chung kết quả.

## 8. Thử lại request có giới hạn với `retry`

Lỗi mạng tạm thời hoặc HTTP 5xx có thể phù hợp để thử lại một số lần. Ngược lại, lỗi validation 400, không tìm thấy 404 hoặc lỗi phân quyền 401 thường cần xử lý riêng, không lặp request vô ích. **`retry` tự subscribe lại nguồn**, vì vậy chỉ nên áp dụng khi nghiệp vụ cho phép (đặc biệt thận trọng với thao tác ghi dữ liệu).

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { retry, throwError, timer } from 'rxjs';

function isTransient(error: unknown): boolean {
  return error instanceof HttpErrorResponse
    && (error.status === 0 || error.status >= 500);
}

const resilientHttp$ = http.get<readonly Listing[]>('/api/listings', {
  params: { q: query },
}).pipe(
  retry({
    count: 2, // Tối đa 2 lần thử lại sau lần gọi đầu tiên.
    delay: (error: unknown, retryIndex: number) => {
      if (!isTransient(error)) {
        return throwError(() => error);
      }
      return timer(300 * retryIndex); // Chờ 300 ms rồi 600 ms.
    },
  }),
  map((items): SearchState => ({
    kind: 'success',
    query,
    items,
  })),
  catchError((error: unknown) => of<SearchState>({
    kind: 'failure',
    query,
    message: readableError(error),
  })),
);
```

Trong snippet này `http` là `HttpClient` đã được inject, `query` là chuỗi hiện tại; `Listing`, `SearchState` và `readableError` đã được định nghĩa ở mục trước. Quan hệ thứ tự **`retry` trước `catchError`** quan trọng: HTTP được thử lại khi còn đủ lượt; sau khi hết lượt, lỗi cuối cùng mới được chuyển thành `failure` cho UI.

Với `count: 2`, một request có thể được thực hiện tối đa **3 lần** (lần đầu và hai lần thử lại). Thời gian chờ minh họa tăng 300 ms, 600 ms, không phải thuật toán backoff áp dụng cho mọi API. Trong sản phẩm thật, còn có thể cần độ ngẫu nhiên (*jitter*), tôn trọng `Retry-After` cho HTTP 429, giới hạn tổng thời gian và chính sách retry tập trung ở tầng HTTP.

Nếu outer `switchMap` chuyển sang query mới trong khi request cũ đang đợi retry, nó ngắt subscription inner cũ; lịch `timer` và request đang chờ retry cũng được dọn theo subscription. Không để cơ chế retry vô hạn giữ màn hình mãi ở `loading`.

**Chú ý:** `retry` không “giữ cùng một lần thực thi HTTP” sống sau lỗi. Nó **đăng ký một lần nữa** vào Observable HTTP, thường tạo request mới. Vì vậy, retry thao tác tạo đơn hàng hoặc thanh toán có thể gây tác động lặp nếu backend không hỗ trợ idempotency; cần quy tắc riêng cho các tác vụ ghi.

## 9. `finalize`, hủy yêu cầu cũ và vòng đời subscription

`finalize` nhận callback chạy khi **subscription của đoạn luồng đó kết thúc**: do `complete`, `error` hoặc `unsubscribe`. Nó hữu ích cho dọn tài nguyên/ghi nhận vòng đời, nhưng không có nghĩa request thành công.

```ts
import { finalize, switchMap } from 'rxjs';

const traced$ = queries$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      finalize(() => {
        console.log('Inner đã kết thúc hoặc bị hủy:', query);
      }),
      catchError(() => of<readonly Listing[]>([])),
    ),
  ),
);
```

`queries$` là `Observable<string>`, `api.search` có chữ ký ở mục 3. Khi `switchMap` nhận query B mới, nó unsubscribe inner A và `finalize` của A chạy **ngay cả khi A chưa phát `next` hoặc `error`**. Khi một inner lỗi, `finalize` cũng có thể chạy; đây không phải dấu hiệu thành công.

### Cẩn trọng khi dùng cờ `loading`

Đoạn mã sau thường dẫn tới logic khó kiểm soát:

```ts
switchMap(query => {
  loading = true;
  return api.search(query).pipe(
    finalize(() => { loading = false; }),
  );
})
```

Khi request A bị hủy và B bắt đầu, thời điểm đặt `loading = false` từ `finalize` của A có thể làm giao diện hiển thị trạng thái không khớp với B, đặc biệt nếu cờ còn được sửa ở nơi khác. Dùng **trạng thái theo từng sự kiện** `loading/success/failure` và một nguồn cập nhật rõ ràng thường an toàn, dễ kiểm thử hơn. Nếu dùng cờ riêng, phải gắn nó với đúng request hoặc xác định nghiêm ngặt thứ tự cập nhật.

`switchMap` unsubscribe HTTP cũ ở phía client; trong Angular, thao tác này thường hủy request chưa hoàn tất qua cơ chế vận chuyển. Nó **không bảo đảm** máy chủ chưa xử lý hoặc hoàn tác request trước. Với kết quả đến qua nguồn khác nằm ngoài subscription `switchMap`, cân nhắc thêm `requestId` ở reducer để từ chối phản hồi cũ.

Nếu component tự gọi `subscribe()`, hãy dọn theo vòng đời bằng `takeUntilDestroyed()` trong injection context hoặc cách quản lý tương đương. Với template dùng `AsyncPipe` hay bridge `toSignal`, Angular cung cấp cơ chế quản lý subscription phù hợp vòng đời. Không để nguồn sự kiện dài hạn tiếp tục giữ tài nguyên sau khi view không còn sử dụng.

## 10. Lệnh “Thử lại” cùng từ khóa là một sự kiện mới

Một pipeline thường đặt `distinctUntilChanged` trước HTTP để loại truy vấn lặp. Tuy nhiên, **bấm “Thử lại” sau lỗi là hành động có chủ đích** và phải được xử lý kể cả khi `query` không đổi. Tách luồng **điều kiện tìm kiếm** khỏi luồng **lệnh thực thi**:

```ts
import {
  Subject, merge, withLatestFrom, shareReplay,
} from 'rxjs';

const retryCommands$ = new Subject<void>();

const canonicalQuery$ = keyword.valueChanges.pipe(
  startWith(keyword.value),
  map((value: string) => value.trim()),
  distinctUntilChanged(),
  shareReplay({ bufferSize: 1, refCount: true }),
);

const triggers$ = merge(
  canonicalQuery$,
  retryCommands$.pipe(
    withLatestFrom(canonicalQuery$),
    map(([, currentQuery]) => currentQuery),
  ),
);

// Sau đó dùng triggers$.pipe(switchMap(query => ...)).
// Không đặt distinctUntilChanged() sau merge: nó có thể loại lệnh retry.

function retryNow(): void {
  retryCommands$.next();
}
```

Đoạn này giả sử `keyword` là `FormControl<string>` có `nonNullable: true`, và logic gọi HTTP vẫn bắt lỗi **trong inner** như mục 7. `canonicalQuery$` giữ giá trị tìm kiếm mới nhất đã chuẩn hóa; `retryCommands$` không phải một giá trị query mới mà là lệnh phải chạy thêm một lượt. `withLatestFrom` chỉ phát khi luồng điều kiện đã có giá trị, điều mà `startWith` tạo ra khi pipeline được subscribe.

Một `Subject` thông thường **không lưu lệnh đã phát trước khi có subscriber**. Với nút trên một view đang hoạt động, điều đó thường phù hợp. Nếu cần hàng đợi lệnh khi ứng dụng offline hoặc view chưa tồn tại, cần cơ chế bền vững riêng.

### Phân biệt retry tự động và retry bằng nút

| Cách | Kích hoạt | Có cần phát lại query từ outer không? |
|---|---|---|
| `retry({ count: 2 })` | Inner HTTP lỗi và còn đủ lượt | Không; RxJS tự subscribe lại nguồn HTTP |
| `Subject<void>` “Thử lại” | Người dùng nhấn nút | Có một **trigger mới**, dù query không đổi |
| Người dùng nhập query mới | `FormControl.valueChanges` phát | Có; `switchMap` chuyển sang request mới |

Chọn cơ chế phù hợp với trạng thái UX. Có thể thử tự động với số lượt hữu hạn, rồi hiển thị `failure` để người dùng quyết định thử lại. Không ẩn một chuỗi retry vô hạn trong ứng dụng.

## 11. Các toán tử làm phẳng khác cũng cần khoanh vùng lỗi

Nguyên tắc **bắt lỗi tại từng inner** không chỉ dành cho `switchMap`. Tùy ý nghĩa nghiệp vụ, bạn có thể cần `mergeMap`, `concatMap` hoặc `exhaustMap`:

| Toán tử | Điều phối inner | Tình huống | Nếu một inner lỗi không được bắt |
|---|---|---|---|
| `switchMap` | Ngắt inner cũ khi có đầu vào mới | Chỉ quan tâm kết quả tìm kiếm mới nhất | Output lỗi và outer không còn được theo dõi |
| `mergeMap` | Cho nhiều inner chạy đồng thời | Tác vụ độc lập | Output lỗi; các inner khác có thể bị unsubscribe |
| `concatMap` | Xếp hàng và xử lý từng inner theo thứ tự | Công việc phải chạy tuần tự | Output lỗi; hàng đợi phía sau có thể không được thực hiện |
| `exhaustMap` | Bỏ input mới khi inner đang chạy | Ngăn gửi lặp khi đang xử lý | Output lỗi; không tiếp tục nhận input mới |

Ví dụ với các tác vụ độc lập được phép chạy song song:

```ts
import { mergeMap } from 'rxjs';

const results$ = taskIds$.pipe(
  mergeMap(id => api.loadTask(id).pipe(
    map(value => ({ kind: 'success' as const, id, value })),
    catchError(() => of({
      kind: 'failure' as const,
      id,
      message: 'Tác vụ thất bại',
    })),
  )),
);
```

Ở đây `taskIds$` phát ID công việc, `api.loadTask(id)` trả Observable dữ liệu. Với `mergeMap`, mỗi task có thể hoàn tất theo thời gian riêng; bắt lỗi ở inner giúp một task thất bại không cản các task khác. Nếu `value` được dùng trong UI, hãy khai báo discriminated union đầy đủ cho kết quả thay vì chỉ suy từ `as const`.

Với thao tác **ghi dữ liệu bắt buộc hoàn tất**, tránh mặc định dùng `switchMap`: unsubscribe ở client không có nghĩa thao tác phía server được hoàn tác. Chọn `concatMap` nếu phải giữ thứ tự, `mergeMap` nếu độc lập và có thể đồng thời, hoặc `exhaustMap` nếu muốn bỏ nút bấm lặp khi một lượt đang chạy. Bắt lỗi từng inner vẫn cần thiết nếu các lượt tiếp theo phải tiếp tục.

## 12. Liên hệ với Signals và NgRx

### Angular Signals: giữ snapshot state hiện tại

`toSignal` trong `@angular/core/rxjs-interop` có thể chuyển `Observable<SearchState>` thành một Signal đọc đồng bộ. `toSignal` tạo subscription ngay khi được khởi tạo trong injection context và mặc định tự dọn theo vòng đời của context.

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  selector: 'app-search-signal',
  template: '<p>{{ state().kind }}</p>',
})
export class SearchSignalComponent {
  private readonly facade = inject(ListingSearchFacade);
  private readonly initialState: SearchState = { kind: 'idle' };

  readonly state = toSignal(this.facade.state$, {
    initialValue: this.initialState,
  });
}
```

`initialValue` giúp Signal có kiểu `SearchState` ngay cả trước emission đầu tiên. **Điểm quan trọng:** Signal không tự sửa được pipeline đã phát `error` kết thúc. Cần xử lý lỗi **trong RxJS** trước khi chuyển sang Signal, để `state()` có thể liên tục nhận `loading`, `failure`, rồi `success` của các lần tìm sau.

### NgRx Effects: lỗi của một action không làm chết Effect

Effect thường đăng ký vào dòng `Actions` dài hạn. Nếu một inner HTTP lỗi thoát lên ngoài, Effect có thể chấm dứt subscription hoặc phải dựa vào cơ chế xử lý/resubscribe lỗi của NgRx. Để luồng hành động có hành vi rõ ràng, hãy **biến lỗi từng request thành failure action ở trong inner**.

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createActionGroup, props } from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

export const SearchActions = createActionGroup({
  source: 'Listing Search',
  events: {
    Requested: props<{ query: string }>(),
    Succeeded: props<{ query: string; items: readonly Listing[] }>(),
    Failed: props<{ query: string; message: string }>(),
  },
});

@Injectable()
export class SearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ListingApiService);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(SearchActions.requested),
    switchMap(({ query }) => this.api.search(query).pipe(
      map(items => SearchActions.succeeded({ query, items })),
      catchError(() => of(SearchActions.failed({
        query,
        message: 'Không thể tải danh sách',
      }))),
    )),
  ));
}
```

Ở đây `ListingApiService` là service đã được cung cấp trong Angular DI và có phương thức `search(query: string): Observable<readonly Listing[]>`. Effect được đăng ký bằng `provideEffects` hoặc cấu hình NgRx tương ứng; reducer xử lý `requested/succeeded/failed` để tạo state.

Nếu thất bại, Effect phát `SearchActions.failed` như một **action bình thường**; `Actions` vẫn có thể phát `SearchActions.requested` tiếp theo. Với luồng tìm kiếm mới nhất, `switchMap` phù hợp. Nếu mỗi action tạo một tác vụ phải hoàn tất độc lập, hãy chọn toán tử điều phối khác; vị trí xử lý lỗi vẫn là trong inner.

Một lỗi có thể được NgRx xử lý theo cơ chế mặc định của phiên bản đang sử dụng, nhưng không nên dựa vào việc framework tự đăng ký lại để che giấu vị trí `catchError` không đúng. Hãy mô hình hóa failure action và xác nhận Effect vẫn xử lý lần tiếp theo bằng test.

## 13. Kiểm thử bằng `TestScheduler`: A lỗi, B vẫn thành công

Marble test kiểm soát thời điểm phát và lỗi bằng **thời gian ảo**, không phụ thuộc `setTimeout` thực. Trong `TestScheduler.run`, mỗi dấu `-` biểu diễn một frame thời gian ảo (thường là 1 ms theo cấu hình `run`).

### Đặt `catchError` trong inner

```ts
import { of, catchError, map, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('catchError placement', () => {
  it('vẫn xử lý B sau khi request A lỗi', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      // A ở frame 2; B ở frame 7; outer complete frame 15.
      const queries = hot('--a----b-------|', {
        a: 'bad',
        b: 'good',
      });

      const result = queries.pipe(
        switchMap(query => (
          query === 'bad'
            ? cold<string>('--#', undefined, 'backend-error')
            : cold<string>('---x|', { x: 'items' })
        ).pipe(
          map(value => query + ':' + value),
          catchError(() => of(query + ':failure')),
        )),
      );

      // A lỗi frame 4 => fallback phát ngay frame 4.
      // B phát thành công frame 10; outer vẫn complete ở frame 15.
      expectObservable(result).toBe('----e-----s----|', {
        e: 'bad:failure',
        s: 'good:items',
      });
    });
  });
});
```

Kết quả kiểm thử xác nhận **A phát trạng thái thất bại nhưng không khiến B biến mất**. Nếu đặt `catchError` ở ngoài `switchMap`, thử thay:

```ts
const result = queries.pipe(
  switchMap(query =>
    query === 'bad'
      ? cold('--#', undefined, 'backend-error')
      : cold('---x|', { x: 'items' }),
  ),
  catchError(() => of('fallback')),
);

// Khi A lỗi frame 4, toàn bộ pipeline được thay bằng fallback:
expectObservable(result).toBe('----(f|)', { f: 'fallback' });
// B ở frame 7 không được xử lý.
```

Đoạn này là biến thể **bên trong callback `scheduler.run` của test trước**, dùng lại `queries`, `cold` và `expectObservable`. Ký hiệu `(f|)` nghĩa là `next(f)` và `complete` cùng frame.

### Kiểm thử hủy inner cũ

Việc giữ outer sống sau lỗi phải đi cùng chính sách loại request không còn phù hợp:

```ts
it('switchMap ngắt A khi B đến trước khi A trả kết quả', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const queries = hot('-a--b---------|', { a: 'A', b: 'B' });
    const requestA = cold('------x|', { x: 'resultA' });
    const requestB = cold('---x|', { x: 'resultB' });

    const result = queries.pipe(
      switchMap(query => query === 'A' ? requestA : requestB),
    );

    // A bắt đầu frame 1, bị B (frame 4) ngắt trước khi phát ở frame 7.
    // B phát ở frame 7; outer complete frame 14.
    expectObservable(result).toBe('-------b------|', {
      b: 'resultB',
    });
    expectSubscriptions(requestA.subscriptions).toBe('-^--!');
    expectSubscriptions(requestB.subscriptions).toBe('----^---!');
  });
});
```

`expectSubscriptions` kiểm tra trực tiếp **thời điểm unsubscribe**, chứ không chỉ xem giá trị A không xuất hiện. Trong một test tích hợp thực tế, có thể có nhiều nguồn cập nhật state; phải xác nhận phản hồi cũ không ghi đè dữ liệu mới.

## 14. Kiểm thử Angular HTTP: lỗi rồi tiếp tục, và hủy request cũ

`HttpTestingController` có thể mô phỏng lỗi HTTP mà không gọi mạng. Dưới đây là các test cho `ListingSearchFacade` ở mục 7:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ListingSearchFacade', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ListingSearchFacade,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('sau HTTP lỗi vẫn gọi được request mới và nhận success rỗng', () => {
    const facade = TestBed.inject(ListingSearchFacade);
    const httpMock = TestBed.inject(HttpTestingController);
    const states: SearchState[] = [];
    const subscription = facade.state$.subscribe(value => states.push(value));

    facade.keyword.setValue('xe đạp');
    const failed = httpMock.expectOne(request =>
      request.url === '/api/listings'
        && request.params.get('q') === 'xe đạp',
    );
    failed.flush(
      { message: 'Temporary failure' },
      { status: 503, statusText: 'Service Unavailable' },
    );
    expect(states[states.length - 1].kind).toBe('failure');

    // valueChanges vẫn còn được theo dõi sau lỗi.
    facade.keyword.setValue('máy ảnh');
    const successful = httpMock.expectOne(request =>
      request.url === '/api/listings'
        && request.params.get('q') === 'máy ảnh',
    );
    successful.flush([]);

    const last = states[states.length - 1];
    expect(last.kind).toBe('success');
    if (last.kind === 'success') {
      expect(last.items).toEqual([]); // Thành công rỗng khác failure.
    }

    subscription.unsubscribe();
    httpMock.verify();
  });

  it('ngắt request đang chờ khi người dùng đổi từ khóa', () => {
    const facade = TestBed.inject(ListingSearchFacade);
    const httpMock = TestBed.inject(HttpTestingController);
    const subscription = facade.state$.subscribe();

    facade.keyword.setValue('A');
    const oldRequest = httpMock.expectOne(request =>
      request.url === '/api/listings'
        && request.params.get('q') === 'A',
    );

    facade.keyword.setValue('B');
    expect(oldRequest.cancelled).toBeTrue();

    const newRequest = httpMock.expectOne(request =>
      request.url === '/api/listings'
        && request.params.get('q') === 'B',
    );
    newRequest.flush([]);

    subscription.unsubscribe();
    httpMock.verify({ ignoreCancelled: true });
  });
});
```

Test thứ nhất chứng minh nguồn sự kiện **tiếp tục xử lý B sau lỗi của A**, đồng thời phân biệt lỗi với thành công rỗng. Test thứ hai chứng minh `switchMap` ngắt request HTTP cũ khi một từ khóa mới được phát. Vì facade minh họa **không debounce**, test không cần `fakeAsync/tick`; nếu thêm `debounceTime`, phải tiến thời gian ảo và kiểm tra rõ thời điểm query mới thực sự đến `switchMap`.

Ngoài ra, nên kiểm tra kịch bản “lỗi A rồi người dùng nhấn **Thử lại** với cùng query” khi ứng dụng có nút retry riêng, bảo đảm lệnh không bị `distinctUntilChanged` loại. Với NgRx Effects, test lần lượt `requested(A) → failed(A) → requested(B) → succeeded(B)` để chứng minh Effect không kết thúc sau failed action.

## 15. Những lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| HTTP lỗi một lần, nhập tiếp không gửi request | `catchError` ở ngoài `switchMap` và fallback đã complete | Chuyển xử lý lỗi vào inner HTTP |
| Không thấy lỗi trên UI, chỉ thấy “0 kết quả” | Dùng `of([])` cho mọi lỗi | Dùng state `failure` riêng, giữ `success` rỗng |
| UI kẹt ở `loading` sau lỗi | `catchError(() => EMPTY)` bỏ mọi phản hồi cho lượt lỗi | Phát `failure` hoặc state có ý nghĩa |
| Có `catchError` nhưng pipeline vẫn kết thúc | `catchError` trả `throwError`, hoặc một lỗi khác thoát ra | Xác định lỗi được xử lý ở tầng nào và nguồn nào là fallback |
| Retry lặp mãi, gây tải máy chủ | Retry vô hạn/không kiểm tra loại lỗi | Giới hạn `count`, thời gian chờ và loại lỗi được retry |
| Thao tác POST bị gửi lặp không chủ ý | Dùng retry máy móc trên tác vụ ghi | Thiết kế idempotency và xác nhận nghiệp vụ trước khi retry |
| Thấy `finalize` rồi coi request thành công | `finalize` cũng chạy khi error/unsubscribe | Phân biệt kết quả trong `next` hoặc state, dùng `finalize` cho cleanup |
| Xóa ô tìm kiếm vẫn hiện kết quả cũ | Lọc bỏ query rỗng trước `switchMap` | Cho query rỗng chuyển thành `idle` và hủy inner |
| Nhấn “Thử lại” cùng query nhưng không có gì xảy ra | Lệnh retry đi qua `distinctUntilChanged` của query | Tách luồng lệnh khỏi luồng điều kiện |
| Nhiều component có nhiều request trùng | Mỗi component subscribe nguồn lạnh riêng | Dùng một facade/store chung và `shareReplay` theo vòng đời |
| Error bắt ở inner nhưng outer vẫn chết | Bản thân outer phát `error` hoặc toán tử sau inner ném lỗi | Phân biệt lỗi của nguồn ngoài, nguồn trong và các bước phía sau |
| Nghĩ unsubscribe là rollback phía server | Hủy subscription chỉ kiểm soát nguồn và client | Thiết kế thao tác ghi có xác nhận/idempotency phù hợp |

## 16. Bài tập thực hành

Một màn hình tra cứu **hợp đồng thuê** có `selectedContractId$: Observable<string | null>`. Mỗi ID mới khiến Angular gọi `GET /api/contracts/:id` để lấy chi tiết. API có thể lỗi mạng, trả HTTP 503 hoặc thành công; `null` nghĩa là người dùng bỏ chọn hợp đồng. Giao diện còn có nút **“Thử lại”** để tải lại ID đang chọn, kể cả ID không đổi.

Định nghĩa dữ liệu:

```ts
interface Contract {
  readonly id: string;
  readonly customerName: string;
  readonly totalVnd: number;
}

type ContractView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly contractId: string }
  | { readonly kind: 'success'; readonly contract: Contract }
  | {
      readonly kind: 'failure';
      readonly contractId: string;
      readonly message: string;
    };
```

**Yêu cầu:**

1. Dùng `switchMap` nhận `selectedContractId$`. Khi nhận `null`, ngắt inner hiện tại và phát `idle`; khi nhận ID, phát `loading` trước khi gọi HTTP.
2. Đặt `catchError` sao cho HTTP của `C-01` lỗi vẫn cho phép người dùng chọn `C-02` và nhận kết quả thành công. Không biến lỗi thành `success` với dữ liệu giả.
3. Thử đặt `catchError` **bên ngoài** `switchMap`, dự đoán vì sao sau khi request đầu lỗi luồng có thể không xử lý ID tiếp theo.
4. Thêm `retry({ count: 2, ... })` chỉ cho các lỗi tạm thời. Nêu tổng số lần thử tối đa và tác dụng khi người dùng đổi ID trong lúc đang chờ retry.
5. Thiết kế luồng riêng cho nút **“Thử lại”** để cùng ID vẫn tạo request mới; không để `distinctUntilChanged` trên ID loại mất lệnh.
6. Viết marble test cho chuỗi: `C-01` lỗi, sau đó `C-02` thành công; chứng minh outer vẫn sống. Viết test ngắt request A khi B đến trước lúc A hoàn tất.
7. Bổ sung một câu giải thích vì sao `finalize` không thể dùng một mình để xác định request thành công, và vì sao không mặc định retry thao tác ghi hợp đồng.

**Gợi ý tự đối chiếu:** Quy trình cơ bản là `id$.pipe(switchMap(id => id === null ? of(idle) : concat(of(loading), http.get(...).pipe(map(success), catchError(() => of(failure))))))`. Phần `catchError` thuộc về **inner HTTP**; phần retry cần đứng trước fallback; lệnh retry là **trigger riêng**. Một outer stream không bị lỗi vẫn có thể tạo inner cho ID mới sau khi inner trước phát `failure`.

## 17. Ghi nhớ

**Một Observable đã phát `error` thì subscription đó kết thúc.** Khi muốn người dùng tiếp tục gửi các yêu cầu độc lập qua cùng một dòng sự kiện, hãy bắt lỗi **trong Observable của từng request**, chuyển thất bại thành **giá trị trạng thái có nghĩa**, rồi cho inner hoàn tất mà outer tiếp tục theo dõi. Đặt `catchError` ở ngoài `switchMap` với một fallback hữu hạn thường kết thúc toàn bộ pipeline sau lỗi đầu tiên.

Trong Angular, hãy kết hợp **`catchError` đúng phạm vi**, `switchMap` để hủy request cũ khi giá trị mới tới, `retry` giới hạn cho lỗi thật sự có thể thử lại, và `AsyncPipe`/`toSignal`/NgRx để quản lý trạng thái và vòng đời đăng ký. Kiểm thử chuỗi **A thất bại → B vẫn chạy và thành công** là phép thử bắt buộc cho giao diện tiếp diễn. Phân biệt **lỗi terminal của Observable**, **trạng thái nghiệp vụ `failure`**, **hoàn tất bình thường** và **unsubscribe do hủy** sẽ giúp hệ thống phục hồi đúng khi một tác vụ riêng lẻ gặp sự cố.
