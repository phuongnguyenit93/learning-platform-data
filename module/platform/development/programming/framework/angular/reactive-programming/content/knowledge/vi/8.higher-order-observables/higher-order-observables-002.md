# `switchMap` để chuyển sang nguồn mới và ngắt đăng ký nguồn cũ

Trong Angular, người dùng có thể gõ “xe đạp”, ngay sau đó gõ tiếp “xe đạp điện” trong khi HTTP cho truy vấn trước vẫn chưa trả về. Nếu xử lý từng lần nhập bằng một `subscribe()` độc lập, kết quả cũ có thể đến sau và ghi đè kết quả mới. Đây là trường hợp điển hình cần **luồng bậc cao (higher-order Observable)** và toán tử **`switchMap`**: mỗi giá trị đầu vào chọn một nguồn Observable mới, đồng thời ngắt đăng ký nguồn bên trong đã chọn trước đó.

Bài học thuộc chương **Luồng bậc cao** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng đến cách tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm ở đây là hiểu chính xác **`switchMap` chuyển nguồn khi nào, dọn subscription ra sao, có giới hạn gì khi hủy HTTP**, và cách áp dụng nó vào giao diện mà “chỉ kết quả mới nhất còn giá trị”.

Các đoạn mã dùng TypeScript với `strict` và API phổ biến của RxJS 7/Angular. Những ví dụ nêu rõ các giả định về nguồn, thời gian và vòng đời; không cần một ứng dụng backend thực để hiểu nguyên lý.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Observable<T>`, `Observable<Observable<T>>` và một Observable đã được làm phẳng (*flattened*).
2. Mô tả trình tự `switchMap` xử lý outer emission, ngắt đăng ký inner cũ, tạo và theo dõi inner mới.
3. Giải thích “unsubscribe request” khác gì “máy chủ hoàn tác một thao tác đã nhận”.
4. Phân biệt `switchMap`, `mergeMap`, `concatMap` và `exhaustMap` theo nghiệp vụ.
5. Viết pipeline tìm kiếm Angular với `FormControl`, `HttpClient`, trạng thái `idle/loading/success/failure`, kiểm soát lỗi và hủy đăng ký.
6. Chọn vị trí `debounceTime`, `catchError` và luồng lệnh “Thử lại” để không giữ kết quả cũ hoặc bỏ mất ý định của người dùng.
7. Kiểm thử hành vi switch bằng `TestScheduler` và chứng minh inner cũ thực sự bị unsubscribe.

## 2. Vì sao gọi là Observable bậc cao?

Một Observable thông thường phát giá trị:

```ts
import { Observable, of } from 'rxjs';

const query$: Observable<string> = of('xe đạp', 'máy ảnh');
```

Giả sử `search(query)` là hàm bất đồng bộ trả về `Observable<readonly Listing[]>`, trong đó `Listing` là kiểu dữ liệu tin cho thuê:

```ts
interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
}

interface ListingApi {
  search(query: string): Observable<readonly Listing[]>;
}
```

Nếu chỉ dùng `map`:

```ts
import { map } from 'rxjs';

function makeNestedStream(
  query$: Observable<string>,
  api: ListingApi,
): Observable<Observable<readonly Listing[]>> {
  return query$.pipe(
    map(query => api.search(query)),
  );
}
```

Luồng kết quả phát **từng Observable con** chứ chưa phát danh sách. Đó là *higher-order Observable*. Mỗi truy vấn tạo một nguồn trong (*inner Observable*) và đặt ra bài toán: khi các inner có thể chạy chồng lên nhau, kết quả nào được chuyển tiếp?

`switchMap` kết hợp hai việc: **ánh xạ** từ giá trị outer sang inner, rồi **làm phẳng** thành một luồng giá trị của inner đang được chọn.

```ts
import { switchMap } from 'rxjs';

function makeLatestResults(
  query$: Observable<string>,
  api: ListingApi,
): Observable<readonly Listing[]> {
  return query$.pipe(
    switchMap(query => api.search(query)),
  );
}
```

Ở đây:

- **Outer Observable:** `query$` phát chuỗi tìm kiếm.
- **Projection function:** `query => api.search(query)` nhận một chuỗi và trả về một nguồn trong.
- **Inner Observable:** request HTTP/Observable cho từng truy vấn.
- **Output Observable:** giá trị được inner **hiện hành** phát ra, có kiểu `Observable<readonly Listing[]>`.

Không có `Observable<Observable<readonly Listing[]>>` ở đầu ra. Việc quyết định theo dõi inner nào đã nằm trong `switchMap`. Tên “switch” diễn đạt đúng thao tác **chuyển kết nối đang hoạt động**.

## 3. Trình tự của `switchMap`

Giả sử mỗi truy vấn gọi HTTP và có thời gian phản hồi khác nhau:

| Thời điểm | Sự kiện | Điều `switchMap` thực hiện |
|---|---|---|
| `t = 0 ms` | Outer phát `A = 'xe đạp'` | Tạo và subscribe inner A |
| `t = 100 ms` | Outer phát `B = 'máy ảnh'` | Unsubscribe inner A, tạo và subscribe inner B |
| `t = 150 ms` | A lẽ ra trả dữ liệu | Không còn subscription tới A; kết quả A không đi qua pipeline này |
| `t = 220 ms` | B trả dữ liệu | Chuyển dữ liệu B xuống subscriber của output |
| `t = 300 ms` | Outer phát `C = 'ống kính'` | Ngắt B nếu còn chạy, subscribe inner C |

Một mô hình thời gian:

```text
outer:           A ---------- B ---------------- C -------|
inner A:          └───── chưa xong ──X
inner B:                      └──── giá trị B ──|
inner C:                                         └── giá trị C ──|
output:                              B                    C ────|

X = subscription tới inner A bị ngắt khi outer phát B.
```

Các quy tắc chính:

1. **Giá trị đầu tiên** của outer tạo inner đầu tiên.
2. **Mỗi lần outer phát tiếp**, `switchMap` ngắt subscription của inner trước **ngay lúc sự kiện mới được xử lý**, rồi kết nối tới inner mới. Đây là điểm bảo vệ khỏi kết quả cũ.
3. Inner đang hoạt động có thể phát **nhiều giá trị**; tất cả giá trị đó được chuyển tiếp cho tới khi xuất hiện outer emission mới hoặc inner kết thúc.
4. Nếu outer **hoàn tất**, output vẫn đợi inner đang hoạt động hoàn tất rồi mới `complete`. Nếu outer chưa hoàn tất, việc một inner kết thúc không tự hoàn tất output.
5. Nếu outer hoặc inner phát **`error` chưa được xử lý**, lỗi truyền ra output và subscription liên quan bị dọn. Một lần lỗi có thể khiến luồng tìm kiếm không nghe các truy vấn sau nữa.
6. Unsubscribe vào output sẽ ngắt subscription tới cả outer và inner đang hoạt động.

Điểm số 2 không có nghĩa `switchMap` chỉ giữ “giá trị cuối” của mọi inner. Nếu inner A đã kịp phát dữ liệu **trước** khi B xuất hiện, dữ liệu A vẫn được phát ra; switch không quay ngược thời gian để xóa dữ liệu đã giao. Với một HTTP request chỉ trả một lần, điều thường thấy là A chưa kịp trả thì đã bị ngắt.

### Nhìn ở mức subscription

```ts
import { finalize, interval, Subject, switchMap, take, tap } from 'rxjs';

const commands$ = new Subject<string>();

const sub = commands$.pipe(
  switchMap(command =>
    interval(1000).pipe(
      take(3),
      tap(tick => console.log(command, tick)),
      finalize(() => console.log('Dọn inner:', command)),
    ),
  ),
).subscribe();

commands$.next('A');
commands$.next('B'); // Ngắt A trước khi theo dõi B.
sub.unsubscribe();   // Ngắt B và subscription outer.
```

Hai lệnh `next` ở ví dụ này diễn ra liên tiếp đồng bộ, nên A chưa kịp phát tick đầu tiên. Tuy nhiên, `finalize` của A vẫn chạy do A bị **unsubscribe**, dù A chưa `complete`. `finalize` của B chạy khi `sub.unsubscribe()`. Điều này giúp kiểm tra việc dọn tài nguyên, nhưng không nên mặc định suy ra vì `finalize` chạy mà request đã hoàn tất thành công.

## 4. Unsubscribe là gì, và “hủy yêu cầu” có giới hạn nào?

Điều `switchMap` bảo đảm là **hủy đăng ký (*unsubscribe*) inner cũ**. Tác động thực tế phụ thuộc vào cơ chế teardown của Observable:

- Với `interval`, bộ hẹn giờ tương ứng được dọn.
- Với `fromEvent`, listener do subscription đó thiết lập được tháo.
- Với `HttpClient` Angular, việc unsubscribe khỏi request HTTP chưa hoàn tất **thường hủy request tại client** qua cơ chế vận chuyển đang dùng.
- Với một Observable tự viết không triển khai teardown đúng cách, công việc bên ngoài vẫn có thể chạy, dù subscriber đã đóng và không nhận tiếp giá trị.

**Không có bảo đảm tổng quát rằng máy chủ sẽ ngừng xử lý hoặc hoàn tác thay đổi đã nhận.** Ví dụ, nếu một request đặt hàng đã đến backend, unsubscribe ở client không có nghĩa đơn hàng sẽ bị xóa. Dùng `switchMap` cho các thao tác ghi dữ liệu bắt buộc hoàn tất có thể đánh rơi phản hồi hoặc tạo trạng thái khó kiểm soát.

Một Observable viết đúng nên cung cấp teardown khi tạo:

```ts
import { Observable } from 'rxjs';

function delayedValue(value: string): Observable<string> {
  return new Observable(subscriber => {
    const timerId = setTimeout(() => {
      subscriber.next(value);
      subscriber.complete();
    }, 500);

    return () => clearTimeout(timerId);
  });
}
```

Khi `switchMap` unsub inner do `delayedValue` tạo ra, `clearTimeout` được gọi. Đây là ví dụ có khả năng hủy công việc phía client vì nguồn đã khai báo teardown rõ ràng. Với mạng, hệ thống hàng đợi hoặc backend, trách nhiệm dọn tài nguyên cần được xét theo từng loại nguồn.

## 5. Khi nào nên dùng `switchMap`?

Hãy hỏi: **Khi đầu vào mới xuất hiện, công việc cũ còn cần thiết cho kết quả hiện tại không?** Nếu không, `switchMap` thường là lựa chọn phù hợp.

| Tình huống | `switchMap` phù hợp? | Lý do |
|---|---|---|
| Gõ từ khóa và chỉ hiển thị danh sách của từ khóa mới nhất | Có | Kết quả của từ khóa cũ không còn là dữ liệu UI muốn xem |
| Đổi ID hồ sơ đang xem | Có | Chỉ cần dữ liệu của ID đang chọn |
| Đổi bộ lọc trên bảng thống kê | Có | Bộ lọc mới làm kết quả cũ trở nên không liên quan |
| Chọn vùng bản đồ rồi tải chi tiết vùng hiện tại | Thường có | Không cần tiếp tục hiển thị chi tiết vùng đã bỏ chọn |
| Gửi tuần tự các thay đổi cần giữ đúng thứ tự | Thường không | Ngắt kết nối có thể làm mất kết quả hoặc làm khó xác nhận thao tác |
| Tạo nhiều đơn hàng độc lập | Không nên mặc định | Mỗi lệnh tạo đơn có thể cần được xử lý và theo dõi riêng |
| Ngăn người dùng nhấn gửi biểu mẫu nhiều lần trong lúc đang gửi | Thường chọn `exhaustMap` | Bỏ sự kiện nhấn mới trong khi lượt đầu chưa kết thúc |
| Tải nhiều file độc lập song song | Thường chọn `mergeMap` | Các tác vụ đều có giá trị và có thể chạy đồng thời |

Điều này dẫn tới bảng so sánh bốn toán tử làm phẳng phổ biến.

## 6. So sánh `switchMap`, `mergeMap`, `concatMap`, `exhaustMap`

Giả sử outer phát ba sự kiện `A, B, C` khi các inner có thể chưa hoàn tất:

| Toán tử | Khi outer phát giá trị mới mà inner cũ còn chạy | Tính chất quan trọng | Ví dụ |
|---|---|---|---|
| `switchMap` | Unsubscribe inner cũ, chuyển sang inner mới | Chỉ theo dõi tác vụ mới nhất | Tìm kiếm, bộ lọc, điều hướng hồ sơ |
| `mergeMap` | Giữ inner cũ và bắt đầu inner mới | Đồng thời; phản hồi có thể về không theo thứ tự đầu vào | Công việc độc lập |
| `concatMap` | Chờ inner cũ hoàn tất, xếp hàng inner mới | Xử lý tuần tự, giữ thứ tự | Cập nhật cần theo đúng thứ tự |
| `exhaustMap` | Bỏ qua sự kiện outer mới khi inner đang chạy | Một tác vụ tại một thời điểm; không xếp hàng sự kiện bị bỏ | Chống nhấn gửi lặp |

Minh họa khi A kéo dài và B đến trong lúc A đang chạy:

```text
Outer:       A ----- B ----- C ------------------>

switchMap:   [A---X][B---X][C----complete]
mergeMap:    [A-----------complete]
                   [B-----------complete]
                         [C-----------complete]
concatMap:   [A----complete][B----complete][C----complete]
exhaustMap:  [A----complete]          (B, C bị bỏ nếu đến khi A đang chạy)
```

Đây là sơ đồ nguyên tắc, không phải kết quả định thời cho mọi nguồn. Với `exhaustMap`, C chỉ bị bỏ nếu nó thật sự đến lúc A còn hoạt động. Với `concatMap`, nếu một inner không bao giờ hoàn tất, các công việc đã xếp hàng phía sau sẽ không được chạy.

**Không chọn `switchMap` chỉ để “code ngắn hơn”.** Hãy quyết định có thể bỏ công việc cũ hay không. Hủy subscription vẫn không thay thế việc thiết kế thao tác ghi có tính idempotent, kiểm soát retry hoặc bảo đảm ở phía server.

## 7. Ứng dụng Angular: tìm kiếm tin cho thuê với state rõ ràng

Màn hình cần bốn pha:

- `idle`: chưa tìm hoặc đã xóa từ khóa.
- `loading`: đang xử lý một truy vấn.
- `success`: đã có kết quả; `items: []` nghĩa là tìm thành công nhưng không có tin.
- `failure`: request thất bại; người dùng cần biết lỗi để thử lại.

Định nghĩa state bằng *discriminated union* để các thuộc tính chỉ xuất hiện ở pha liên quan:

```ts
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
```

Ví dụ facade ở dưới dùng Reactive Forms, gọi API khi từ khóa có ý nghĩa thay đổi, hủy request cũ, biến lỗi thành state và cho nhiều component dùng chung một pipeline.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  Observable, catchError, concat, distinctUntilChanged, map,
  of, shareReplay, startWith, switchMap,
} from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ListingSearchFacade {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly state$: Observable<SearchState> = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query === '') {
        return of<SearchState>({ kind: 'idle' });
      }

      const response$: Observable<SearchState> = this.http
        .get<readonly Listing[]>('/api/listings', {
          params: { q: query },
        }).pipe(
          map((items): SearchState => ({
            kind: 'success', query, items,
          })),
          catchError(() => of<SearchState>({
            kind: 'failure',
            query,
            message: 'Không thể tải danh sách. Vui lòng thử lại.',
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

Theo dõi từng bước:

1. `startWith` tạo giá trị truy vấn ban đầu khi pipeline được subscribe; với form rỗng, nhánh đầu phát `idle`.
2. `map(trim)` chuẩn hóa khoảng trắng đầu/cuối. `distinctUntilChanged` tránh xử lý lại các chuỗi liên tiếp giống nhau.
3. **`switchMap` nằm sau bước chuẩn hóa**. Mỗi query mới có ý nghĩa làm ngắt subscription của request trước, nếu có, ngay khi query đó đến.
4. Với query rỗng, `switchMap` trả `of({kind:'idle'})`. Nó vẫn ngắt request cũ, thay vì bỏ query rỗng bằng `filter` rồi để kết quả cũ tiếp tục chảy.
5. Với query khác rỗng, `concat` phát `loading` trước, sau đó theo dõi Observable HTTP phát `success` hoặc `failure`.
6. `catchError` ở bên trong inner HTTP, nên một lỗi không làm kết thúc nguồn `valueChanges`; người dùng vẫn có thể nhập từ khóa khác.
7. `shareReplay({bufferSize:1,refCount:true})` nằm sau `switchMap` để các subscriber của cùng instance `state$` dùng chung upstream và nhận state gần nhất; ngắt subscription nguồn khi không còn người nghe.

Đặt `shareReplay` **sau** pipeline có nghĩa hai component subscribe vào cùng `state$` không vô tình tạo hai request độc lập cho cùng một lần gõ. Nếu service tạo một `state$` mới ở mỗi lần gọi method, các luồng vẫn có thể không chia sẻ với nhau: hãy giữ instance chung ở nơi có vòng đời phù hợp.

`http.get<readonly Listing[]>` khai báo kiểu cho TypeScript, **không xác minh JSON lúc chạy**. Trong ứng dụng phải nhận dữ liệu không đáng tin cậy, nên dùng `http.get<unknown>` rồi parse/validate trước khi phát `success`.

### Đọc state trong template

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
<input
  type="search"
  aria-label="Tìm tin cho thuê"
  [formControl]="facade.queryControl"
/>

@if (facade.state$ | async; as view) {
  @if (view.kind === 'idle') {
    <p>Nhập từ khóa để bắt đầu.</p>
  } @else if (view.kind === 'loading') {
    <p role="status">Đang tìm: {{ view.query }}</p>
  } @else if (view.kind === 'failure') {
    <p role="alert">{{ view.message }}</p>
  } @else if (view.kind === 'success') {
    @if (view.items.length === 0) {
      <p>Không tìm thấy tin phù hợp.</p>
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

`AsyncPipe` quản lý subscription theo vòng đời view. Nhờ union type, nhánh `success` mới đọc `items`, còn nhánh `failure` mới đọc `message`; không cần các cờ Boolean có thể mâu thuẫn với nhau.

## 8. `debounceTime` và thời điểm ngắt request

Khi người dùng gõ liên tục, nhiều ứng dụng đặt `debounceTime(250)` trước `switchMap` để không gọi HTTP cho mọi phím:

```ts
const state$ = query$.pipe(
  map(query => query.trim()),
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(query => query === ''
    ? of<SearchState>({ kind: 'idle' })
    : loadState(query)),
);
```

Giả sử `query$` là `Observable<string>`, và `loadState(query)` tạo `Observable<SearchState>` phát `loading` rồi `success/failure`. Đây là mẫu hợp lệ khi chỉ muốn request sau một khoảng dừng gõ, nhưng có hệ quả đáng chú ý:

**Request cũ chưa bị `switchMap` ngắt ngay lúc người dùng gõ ký tự mới.** Vì `debounceTime` đang trì hoãn sự kiện chuyển cho `switchMap`, request cũ có thể trả dữ liệu trong khoảng 250 ms đó. Đặc biệt, xóa ô tìm kiếm cũng bị trì hoãn, nên kết quả trước đó có thể vẫn hiển thị tới khi debounce phát chuỗi rỗng.

Nếu cần **ngắt request cũ ngay tại sự kiện truy vấn mới**, nhưng chỉ **bắt đầu request mới sau 250 ms**, hãy để `switchMap` nhìn thấy query trước khi chờ:

```ts
import { timer } from 'rxjs';

const immediateCancel$ = query$.pipe(
  map(query => query.trim()),
  distinctUntilChanged(),
  switchMap(query => {
    if (query === '') {
      return of<SearchState>({ kind: 'idle' });
    }

    return concat(
      of<SearchState>({ kind: 'loading', query }),
      timer(250).pipe(
        switchMap(() => loadResponse(query)),
      ),
    );
  }),
);
```

Trong đó `loadResponse(query)` trả `Observable<SearchState>` cho `success/failure` (và xử lý lỗi ở bên trong). Khi có query mới, outer `switchMap` ngắt **cả timer đang đợi hoặc HTTP đang chạy** của query trước. `loading` được phát ngay; HTTP chỉ bắt đầu khi timer hoàn tất sau 250 ms mà không có truy vấn mới. Nếu yêu cầu UX khác (chẳng hạn giữ danh sách cũ trong lúc nhập), cần mô hình trạng thái `refreshing` hay cơ chế hiển thị phù hợp thay vì thay đổi thứ tự operator một cách ngẫu nhiên.

Không có thứ tự duy nhất đúng cho mọi sản phẩm. Điều quan trọng là mô tả rõ **lúc nào state đổi**, **lúc nào request cũ được hủy**, và **lúc nào request mới được bắt đầu**, rồi viết test cho các mốc đó.

## 9. Vì sao `catchError` nên nằm bên trong `switchMap`?

Nếu inner HTTP lỗi mà không bắt lỗi, output của `switchMap` lỗi và dừng; thường sẽ không nhận các lần tìm kiếm tiếp theo.

```ts
// Phù hợp cho tìm kiếm tiếp diễn: lỗi chỉ kết thúc lượt HTTP hiện tại.
const resilient$ = query$.pipe(
  switchMap(query => api.search(query).pipe(
    map((items): SearchState => ({ kind: 'success', query, items })),
    catchError(() => of<SearchState>({
      kind: 'failure', query, message: 'Tìm kiếm thất bại',
    })),
  )),
);

// Dễ khiến luồng tìm kiếm ngừng sau một lỗi nếu fallback kết thúc:
const stoppedAfterError$ = query$.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of<readonly Listing[]>([])),
);
```

Ở mã thứ hai, `catchError` ngoài cùng thay thế toàn bộ Observable đã lỗi bằng `of([])`; khi fallback hoàn tất, luồng cũng hoàn tất và **không còn subscribe** tới `query$`. Ngoài ra, trả `[]` cho lỗi làm khó phân biệt lỗi với thành công nhưng không có kết quả.

Đặt `catchError` bên trong inner cũng có nghĩa khi xảy ra lỗi, lần outer emission mới sẽ vẫn tạo inner mới. Nếu gặp lỗi xác thực cần điều hướng, lỗi mạng cần thử lại theo chính sách, hoặc lỗi validation phải thông báo, hãy biểu diễn chúng có chủ đích thay vì nuốt mọi lỗi.

### `finalize` chạy cả khi bị hủy

```ts
const traced$ = query$.pipe(
  switchMap(query => api.search(query).pipe(
    finalize(() => console.log('Inner kết thúc hoặc bị hủy:', query)),
  )),
);
```

`finalize` chạy khi inner hoàn tất, lỗi **hoặc bị unsubscribe**. Vì thế, không dùng `finalize` làm bằng chứng “yêu cầu đã thành công” hay luôn phát `success` bên trong nó. Nếu dùng một cờ `loading` chung bên ngoài, `finalize` của request A có thể chạy đúng lúc request B bắt đầu; việc gán `loading = false` thiếu phân biệt request có nguy cơ hiển thị sai. Tạo `SearchState` theo từng lượt hoặc gắn `requestId` nếu kết quả có thể đi qua nhiều nguồn.

## 10. Khi query rỗng, retry và refresh cần thiết kế riêng

Ba trường hợp thường bị nhầm:

1. **Query rỗng:** là sự kiện có ý nghĩa, nên được đưa tới `switchMap` để ngắt request cũ và phát `idle`.
2. **Lặp cùng query do gõ thêm/xóa khoảng trắng:** có thể bỏ bằng `distinctUntilChanged` sau chuẩn hóa.
3. **Nhấn “Thử lại” với cùng query:** là **lệnh mới** cần được thực hiện, không thể để toán tử loại giá trị lặp chặn mất.

Một cách phân biệt giá trị điều kiện và lệnh hành động:

```ts
import {
  Subject, merge, withLatestFrom, shareReplay,
} from 'rxjs';

const retryCommand$ = new Subject<void>();

const normalizedQuery$ = queryControl.valueChanges.pipe(
  startWith(queryControl.value),
  map((query: string) => query.trim()),
  distinctUntilChanged(),
  shareReplay({ bufferSize: 1, refCount: true }),
);

const searchTriggers$ = merge(
  normalizedQuery$,
  retryCommand$.pipe(
    withLatestFrom(normalizedQuery$),
    map(([, query]) => query),
  ),
);

// Mỗi emission của searchTriggers$ có thể tạo một lượt HTTP riêng:
const state$ = searchTriggers$.pipe(
  switchMap(query => query === ''
    ? of<SearchState>({ kind: 'idle' })
    : loadState(query)),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Trong đoạn này, `queryControl` là `FormControl<string>` với `nonNullable: true`, còn `loadState(query)` trả `Observable<SearchState>` và **tự bắt lỗi** cho mỗi lượt HTTP. Khi có subscription tới `state$`, `merge` đăng ký vào `normalizedQuery$` trước nhánh retry; giá trị ban đầu từ `startWith` có sẵn cho `withLatestFrom`. **Không thêm `distinctUntilChanged()` sau `merge`**, vì nó sẽ loại lượt retry cùng từ khóa.

Lệnh được phát qua `Subject` thông thường khi không có người đăng ký sẽ không được lưu lại; nếu sản phẩm cần phục hồi lệnh sau khi view biến mất, phải thiết kế cơ chế hàng đợi/trạng thái bền vững riêng. Đây là bài toán vòng đời, không phải lỗi của `switchMap`.

## 11. Hủy request cũ không có nghĩa xử lý mọi race condition

`switchMap` chỉ kiểm soát những inner được **nó sở hữu subscription**. Có ba trường hợp khác cần phân biệt:

- **Nhiều nơi tự subscribe HTTP riêng:** nếu component A và B mỗi nơi có một pipeline khác nhau, `switchMap` của A không thể tự hủy request do B khởi tạo. Dùng một facade/Store chung và `shareReplay` nếu cùng dữ liệu cần dùng chung.
- **Nguồn ngoài không hỗ trợ hủy công việc:** unsubscribe ngăn dữ liệu đến subscriber đã đóng, nhưng công việc bên ngoài vẫn có thể tiếp tục; không dựa vào unsubscribe để đảm bảo thao tác phía server không xảy ra.
- **Kết quả được ghi từ đường khác:** nếu kết quả đi vào NgRx action hoặc callback độc lập nằm ngoài pipeline switch, việc loại dữ liệu cũ phải được thiết kế ngay tại nơi ghi state, thường bằng `requestId`/phiên bản hoặc thông tin truy vấn tương ứng.

Ví dụ reducer bảo vệ state khi nhiều nguồn cùng gửi sự kiện:

```ts
type LoadState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly requestId: number; readonly query: string }
  | { readonly kind: 'success'; readonly items: readonly Listing[]; readonly query: string };

type LoadEvent =
  | { readonly type: 'start'; readonly query: string; readonly requestId: number }
  | { readonly type: 'result'; readonly requestId: number; readonly items: readonly Listing[] };

function reduceLoad(state: LoadState, event: LoadEvent): LoadState {
  if (event.type === 'start') {
    return {
      kind: 'loading',
      query: event.query,
      requestId: event.requestId,
    };
  }

  if (state.kind !== 'loading' || state.requestId !== event.requestId) {
    return state; // Phản hồi không còn thuộc yêu cầu hiện tại.
  }

  return {
    kind: 'success',
    query: state.query,
    items: [...event.items],
  };
}
```

Hàng rào `requestId` không phải bắt buộc với một pipeline `switchMap` được sở hữu chặt chẽ và chỉ cập nhật state từ output của nó. Nó hữu ích khi hệ thống còn nhận callback/action từ các nguồn khác hoặc phải bảo vệ state ở tầng reducer. Dữ liệu API có object lồng nhau cần được xử lý bất biến đến cấp có thể bị sửa, không chỉ sao chép mảng ngoài nếu bên trong vẫn mutable.

## 12. Kết hợp với Signals và NgRx

### Signals đọc một nguồn Observable chung

Angular có `toSignal` trong `@angular/core/rxjs-interop` để biến Observable thành Signal. `toSignal` đăng ký ngay khi được tạo và mặc định tự dọn theo `DestroyRef` của injection context.

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-search-signal',
  standalone: true,
  template: `
    <p>{{ state().kind }}</p>
  `,
})
export class SearchSignalComponent {
  private readonly facade = inject(ListingSearchFacade);
  private readonly initialState: SearchState = { kind: 'idle' };

  readonly state = toSignal(this.facade.state$, {
    initialValue: this.initialState,
  });
}
```

`initialValue` ngăn việc Signal có thêm `undefined` trước emission đầu tiên. Với nhiều component dùng chung facade, `shareReplay` trong facade giúp chia sẻ upstream giữa các subscription đồng thời. Đọc Signal nhiều lần trong template không tự tạo nhiều HTTP request; điều quan trọng là tránh tạo lại `toSignal` nhiều lần trong một hàm được gọi thường xuyên.

`switchMap` vẫn được đặt ở **luồng Observable** gọi HTTP, vì thao tác chuyển nguồn/hủy subscription là trách nhiệm của RxJS. Signal cung cấp snapshot trạng thái hiện tại và các giá trị dẫn xuất; không tự thay thế `switchMap` khi phải hủy nguồn bất đồng bộ.

### NgRx Effect sử dụng `switchMap`

Với store toàn ứng dụng, mỗi action yêu cầu tìm kiếm có thể tạo một inner HTTP. Nếu UX chỉ quan tâm truy vấn mới nhất, Effect có thể dùng `switchMap`:

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createActionGroup, props } from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

export const ListingActions = createActionGroup({
  source: 'Listing Search',
  events: {
    Requested: props<{ query: string }>(),
    Succeeded: props<{ query: string; items: readonly Listing[] }>(),
    Failed: props<{ query: string; message: string }>(),
  },
});

@Injectable()
export class ListingSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ListingApiService);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(ListingActions.requested),
    switchMap(({ query }) => this.api.search(query).pipe(
      map(items => ListingActions.succeeded({ query, items })),
      catchError(() => of(ListingActions.failed({
        query,
        message: 'Không thể tải danh sách',
      }))),
    )),
  ));
}
```

`ListingApiService` trong ví dụ là một service đã được cung cấp cho Angular DI, có phương thức `search(query: string): Observable<readonly Listing[]>`. Reducer NgRx xử lý `requested/succeeded/failed` để chuyển trạng thái; Effect chỉ điều phối tác vụ bất đồng bộ. Cần đăng ký Effect theo cấu hình ứng dụng (`provideEffects` hoặc `EffectsModule`).

Nếu action `requested` được phát từ nhiều tính năng độc lập, **một `switchMap` chung sẽ làm các request hủy lẫn nhau**. Khi cần nhiều luồng tìm kiếm độc lập theo ID component hay vùng dữ liệu, hãy phân chia hiệu ứng, nhóm theo khóa hoặc lựa chọn một cơ chế phù hợp với vòng đời từng tác vụ. Quy tắc “chỉ lấy cái mới nhất” phải có **phạm vi rõ ràng**.

## 13. Kiểm thử chuyển nguồn với `TestScheduler`

Kiểm thử quan trọng nhất của `switchMap` là: **inner A bị hủy khi B xuất hiện, và giá trị A đến muộn không tới output**. Marble test cho phép kiểm soát thời điểm mà không cần đợi thời gian thực.

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('switchMap', () => {
  it('hủy A khi B xuất hiện và chỉ phát kết quả B', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
      // A tại frame 0, B tại frame 4, outer complete tại frame 11.
      const commands = hot('a---b------|', { a: 'A', b: 'B' });
      const innerA = cold('-----x|', { x: 'kết quả A' });
      const innerB = cold('-----x|', { x: 'kết quả B' });

      const result = commands.pipe(
        switchMap(command => command === 'A' ? innerA : innerB),
      );

      // A dự định phát tại frame 5 nhưng bị ngắt tại frame 4.
      // B phát tại frame 9. Outer complete ở frame 11.
      expectObservable(result).toBe('---------b-|', {
        b: 'kết quả B',
      });

      expectSubscriptions(innerA.subscriptions).toBe('^---!');
      expectSubscriptions(innerB.subscriptions).toBe('----^-----!');
    });
  });
});
```

Phần `expectSubscriptions` quan trọng vì nó **chứng minh trực tiếp thời điểm unsubscribe**, không chỉ dựa vào việc giá trị A vắng mặt ở output. Trong ví dụ trên, inner B hoàn tất tại frame 10; output hoàn tất ở frame 11 khi outer hoàn tất.

### Outer hoàn tất trước inner thì sao?

```ts
it('đợi inner đang hoạt động hoàn tất khi outer đã complete', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const outer = cold('a|', { a: 1 });
    const result = outer.pipe(
      switchMap(() => cold('---x|', { x: 'done' })),
    );

    // Outer complete tại frame 1, inner phát tại 3 và complete tại 4.
    expectObservable(result).toBe('---x|', { x: 'done' });
  });
});
```

Với lớp Angular, dùng `HttpTestingController` để tạo hai request có thể điều khiển: nhập A, tạo request A; nhập B, tạo request B; xác nhận request A đã bị hủy/không còn kết quả tới state; `flush` B và kiểm tra UI chỉ nhận state của B. Cũng cần kiểm tra lỗi của B rồi tìm C thành công để chứng minh `catchError` nằm đúng trong inner.

Khi bật debounce, thêm test cho ba mốc: query mới làm hủy request cũ tại thời điểm nào, timer chờ có bị hủy khi gõ tiếp không, và query rỗng có chuyển state về `idle` ngay hay sau debounce theo yêu cầu sản phẩm. Đó là bằng chứng tốt hơn việc chỉ thấy “đã dùng `switchMap`”.

## 14. Bài tập thực hành

Một giao diện chọn **hợp đồng thuê** có đầu vào `selectedContractId$: Observable<string | null>`. Khi chọn ID, app gọi `GET /api/contracts/:id` và hiển thị chi tiết. Người dùng có thể chọn `C-01`, rồi `C-02` trước khi response của `C-01` trở về; khi bỏ chọn, đầu vào phát `null`. Phản hồi có thể thành công hoặc lỗi.

Quy định:

- Chỉ hợp đồng đang chọn mới được hiển thị.
- Bỏ chọn phải chuyển về `idle`, đồng thời ngắt subscription request cũ.
- Lỗi của một request không được ngăn người dùng chọn hợp đồng khác.
- Trạng thái `success` chứa hợp đồng, `failure` chứa ID và thông báo lỗi, `loading` chứa ID.
- Không có yêu cầu làm mới cùng ID bằng nút riêng trong bài tập này.

**Yêu cầu:**

1. Định nghĩa `Contract` với `id`, `customerName`, `totalVnd`, và union `ContractViewState` gồm `idle`, `loading`, `success`, `failure`.
2. Dùng `distinctUntilChanged` cho luồng ID liên tiếp (bao gồm `null`), sau đó dùng `switchMap` để chọn HTTP hoặc `of({kind:'idle'})`. **Không filter bỏ `null` trước `switchMap`.**
3. Với ID khác `null`, phát `loading` trước khi nhận kết quả, dùng `catchError` bên trong inner để phát `failure`.
4. Giải thích sự khác biệt giữa hủy request ở client và đảm bảo máy chủ ngừng xử lý.
5. Viết marble test có A tại frame 0, B tại frame 4 và cả hai request trả sau 5 frame; kỳ vọng chỉ kết quả B được phát. Thêm test bỏ chọn (`null`) khi request đang chạy.
6. Giả sử ngoài màn hình chi tiết còn có nút **“Lưu ghi chú”** tạo thay đổi bắt buộc hoàn tất; giải thích vì sao không mặc định dùng cùng `switchMap` cho thao tác ghi này, và đề xuất toán tử phù hợp theo yêu cầu thứ tự hoặc đồng thời.

**Gợi ý tự đối chiếu:** mô hình `outer.pipe(switchMap(id => id === null ? of(idle) : concat(of(loading), httpRequest(id).pipe(map(success), catchError(failure)))))` cho phép xử lý tất cả chuyển pha. Khi B xuất hiện, inner A bị unsubscribe; khi `null` xuất hiện, inner đang chạy bị unsubscribe và output phát `idle`. Với ghi chú phải giữ mọi thao tác theo thứ tự, `concatMap` thường thích hợp; với nhiều tác vụ độc lập có thể chạy đồng thời, `mergeMap` phù hợp hơn. Đừng đồng nhất unsubscribe với hoàn tác thay đổi phía server.

## 15. Ghi nhớ

**`switchMap` chọn một inner Observable mới và ngắt đăng ký inner trước khi outer phát giá trị tiếp theo.** Nó cho phép viết một luồng tìm kiếm, lọc hoặc điều hướng luôn theo dõi dữ liệu đang được người dùng quan tâm. Tuy nhiên, nó chỉ kiểm soát subscription; tác động hủy công việc thật phụ thuộc vào nguồn, và thao tác phía server không nhất thiết được hoàn tác.

Để áp dụng đúng trong Angular, hãy xác định **phạm vi “mới nhất”**, bảo đảm sự kiện xóa/reset đến được `switchMap`, bắt lỗi trong từng inner, phân biệt thời điểm debounce với thời điểm ngắt request, và quản lý vòng đời subscription bằng `AsyncPipe`, `toSignal`, `shareReplay` hay API hủy phù hợp. Khi nghiệp vụ cần giữ từng thao tác, cân nhắc `concatMap`, `mergeMap` hoặc `exhaustMap` thay vì áp dụng `switchMap` máy móc. Kiểm thử **thời điểm unsubscribe và chuyển state**, không chỉ giá trị cuối, giúp phát hiện những race condition mà giao diện bình thường rất khó tái hiện.
