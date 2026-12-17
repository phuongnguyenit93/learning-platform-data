# Kiểu dữ liệu của Observable và thu hẹp kiểu trong pipeline

Trong Angular, một luồng RxJS có thể bắt đầu từ giá trị nhập vào biểu mẫu, đi qua các bước chuẩn hóa, gọi HTTP bất đồng bộ rồi tạo trạng thái để template hiển thị. Ở mỗi bước, **kiểu dữ liệu mà luồng phát ra** có thể thay đổi. Hiểu và kiểm soát sự thay đổi đó giúp tránh lỗi truy cập thuộc tính khi giá trị còn `null`, sử dụng dữ liệu API chưa kiểm chứng, hoặc vô tình bỏ qua một trường hợp lỗi trong giao diện.

Bài học thuộc chương **Observable** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm tại đây là **`Observable<T>` và thu hẹp kiểu (type narrowing) trong pipeline RxJS**. Các ví dụ dùng TypeScript ở chế độ `strict` và RxJS 7; API minh họa có thể điều chỉnh theo phiên bản Angular đang dùng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Đọc đúng ý nghĩa của `Observable<T>`, phân biệt kiểu giá trị phát ra với thông báo lỗi và hoàn tất.
- Giải thích TypeScript suy luận kiểu sau các toán tử `map`, `filter`, `switchMap`, `catchError` và khi ghép nhiều Observable.
- Viết **type guard/type predicate** để loại `null`/`undefined`, thu hẹp discriminated union và giữ nguyên giá trị hợp lệ như `0` hoặc chuỗi rỗng khi cần.
- Xử lý `Observable<unknown>` từ HTTP bằng kiểm tra dữ liệu lúc chạy trước khi chuyển sang kiểu nghiệp vụ.
- Thiết kế một pipeline Angular mà trạng thái `loading`, `success`, `failure` được biểu diễn rõ, phản hồi cũ được hủy đăng ký và lỗi từng request không làm hỏng luồng đầu vào.
- Kiểm thử cả dữ liệu đi qua pipeline lẫn tình huống phản hồi đến trễ.

## 2. `Observable<T>` là hợp đồng cho kênh giá trị

`Observable<T>` mô tả nguồn có thể **phát 0, 1 hoặc nhiều giá trị kiểu `T` theo thời gian**. Một subscription nhận thông báo `next(T)`, sau đó nguồn có thể phát `complete()` hoặc `error(...)`; hai thông báo kết thúc không phải giá trị kiểu `T`.

```ts
import { Observable, of } from 'rxjs';

const ids$: Observable<number> = of(101, 102, 103);

const subscription = ids$.subscribe({
  next: id => console.log(id.toFixed(0)), // id là number.
  error: error => console.error('Luồng gặp lỗi', error),
  complete: () => console.log('Đã hoàn tất'),
});

subscription.unsubscribe();
```

Ví dụ `of(...)` là nguồn hữu hạn và hoàn tất đồng bộ. Với nguồn dài hạn như `valueChanges`, kết nối WebSocket hay một `Subject`, subscription có thể tiếp tục sống cho đến khi được hủy hoặc nguồn kết thúc. `Observable<T>` chỉ mô tả **kiểu giá trị**: nó không tự hứa sẽ phát, sẽ hoàn tất, chạy đồng bộ, chạy một lần, hay tự hủy khi component bị phá hủy.

Ngoài ra, generic `T` **không định kiểu cho kênh lỗi**. Trong RxJS, callback `error` nhận lỗi do nguồn phát; vì vậy việc quy định lỗi nghiệp vụ phải được thực hiện bằng một kiểu sự kiện/trạng thái riêng hoặc bằng quy tắc xử lý lỗi, chứ không phải viết `Observable<T, Error>`.

Một bảng định hướng các kiểu thường gặp:

| Biểu thức | Kiểu giá trị của luồng | Ý nghĩa |
|---|---|---|
| `of(1, 2, 3)` | `Observable<number>` | Phát từng số |
| `of('a', 'b')` | `Observable<string>` | Phát từng chuỗi |
| `of([1, 2, 3])` | `Observable<number[]>` | Phát **một mảng** |
| `from([1, 2, 3])` | `Observable<number>` | Phát **từng phần tử mảng** |
| `of(null)` | `Observable<null>` | Phát một giá trị `null` hợp lệ |
| `EMPTY` | `Observable<never>` | Hoàn tất mà không phát giá trị |
| `http.get<unknown>(url)` | `Observable<unknown>` | Có dữ liệu nhưng chưa biết cấu trúc |
| `control.valueChanges` | Phụ thuộc kiểu của `FormControl` | Mặc định có thể gồm `null`; dùng `nonNullable` để tránh null do `reset()` |

**Phân biệt quan trọng:** `Observable<Listing[]>` phát ra **các snapshot danh sách**, còn `Observable<Listing>` phát ra **từng tin**. Nếu nhận một `Listing[]` rồi muốn xử lý từng phần tử, dùng `mergeMap(items => from(items))` hoặc toán tử phù hợp; nếu muốn giữ danh sách để hiển thị, không cần trải mảng thành từng giá trị.

## 3. TypeScript suy luận kiểu qua `pipe`

Giả sử miền dữ liệu cho ứng dụng tìm tin thuê gồm:

```ts
export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
  readonly tags: readonly string[];
}

const sample: Listing = {
  id: 'L-21',
  title: 'Máy ảnh du lịch',
  pricePerDayVnd: 150_000,
  tags: ['máy ảnh', 'du lịch'],
};
```

Mỗi toán tử có hợp đồng kiểu đầu vào/đầu ra. `map` biến đổi từ `T` sang `R`; `filter` thường giữ nguyên `T`, nhưng có thể biến `Observable<TUnion>` thành `Observable<TSubset>` nếu callback là một **type predicate**.

```ts
import { filter, map, distinctUntilChanged, of, Observable } from 'rxjs';

const source$: Observable<Listing> = of(sample);

const labels$: Observable<string> = source$.pipe(
  filter(item => item.pricePerDayVnd > 0), // Listing -> Listing.
  map(item => `${item.title}: ${item.pricePerDayVnd} VND/ngày`),
  // Listing -> string.
  distinctUntilChanged(),                  // string -> string.
);
```

Nếu thay `map` bằng `map(item => item.pricePerDayVnd)`, luồng sau đó sẽ là `Observable<number>`. TypeScript kiểm tra các bước kế tiếp bằng kiểu đã suy luận:

```ts
const prices$ = source$.pipe(
  map(item => item.pricePerDayVnd), // number.
  map(price => price.toFixed(0)),   // string.
);

// Lỗi biên dịch nếu cố gọi phương thức số trên chuỗi:
// prices$.pipe(map(price => price.toFixed(2)));
```

Không cần ép kiểu cho từng biến trung gian. Tuy nhiên, **khai báo kiểu đầu ra ở ranh giới công khai** (ví dụ thuộc tính `readonly labels$: Observable<string>`) giúp phát hiện sớm khi sửa pipeline làm thay đổi hợp đồng mà component khác đang dựa vào.

| Toán tử | Chức năng với kiểu | Điều cần lưu ý |
|---|---|---|
| `map<T, R>` | `Observable<T>` → `Observable<R>` | Biến đổi một giá trị thành giá trị khác; không tự trải mảng |
| `filter` với callback Boolean | Thường giữ `Observable<T>` | Không giả định mọi điều kiện Boolean đều cho kết quả thu hẹp kiểu như mong muốn |
| `filter` với type predicate | `Observable<T>` → `Observable<S>` (`S` là nhánh của `T`) | Xác nhận giá trị thực sự thỏa điều kiện của kiểu `S` |
| `tap` | Giữ `Observable<T>` | Phục vụ quan sát/tác động phụ; không phải toán tử chuyển hay thu hẹp kiểu |
| `switchMap` | Từ mỗi `T` tạo một `ObservableInput<R>`, đầu ra là `Observable<R>` | Hủy đăng ký luồng trong trước khi chuyển sang luồng mới |
| `catchError` | Có thể giữ kiểu hoặc thêm kiểu fallback | Đặt đúng vị trí để không kết thúc nguồn sự kiện bên ngoài |
| `scan` | Tích lũy sự kiện kiểu `T` thành state kiểu `S` | Cho phép tách `S` khỏi kiểu `T` nhờ seed/khai báo kiểu phù hợp |

## 4. Thu hẹp `null` và `undefined` bằng type guard

Đầu ra tìm kiếm phần tử thường có kiểu `Listing | undefined`; kiểu dữ liệu của FormControl mặc định có thể chứa `null`. Lỗi phổ biến là dùng `!` để ép bỏ kiểm tra null, hoặc dùng `filter(Boolean)` khi các giá trị như `0`, `false`, `''` vẫn có ý nghĩa.

Tạo hàm kiểm tra rõ ràng:

```ts
import { filter, Observable, of } from 'rxjs';

function isPresent<T>(value: T | null | undefined): value is T {
  return value !== null && value !== undefined;
}

const raw$: Observable<number | null | undefined> = of(0, null, 5, undefined);

const numbers$: Observable<number> = raw$.pipe(
  filter(isPresent),
);

// numbers$ phát 0 và 5: không loại giá trị 0 hợp lệ.
```

TypeScript nhận biết `value is T` trong chữ ký `isPresent` như **type predicate**. Khi dùng với overload phù hợp của `filter`, kiểu đầu ra chỉ còn `T`. Đây là một cam kết của người viết hàm: nếu hàm kiểm tra trả `true` cho giá trị sai kiểu, TypeScript sẽ tin nhầm.

Ví dụ xử lý danh sách:

```ts
import { from, map } from 'rxjs';

const items$: Observable<readonly Listing[]> = of([sample]);

const selected$: Observable<Listing> = items$.pipe(
  map(items => items.find(item => item.id === 'L-21')),
  // Observable<Listing | undefined>.
  filter(isPresent),
  // Observable<Listing>.
);
```

Ở đây, **không tìm thấy phần tử thì luồng không phát giá trị** cho lần phát đó. Nếu sản phẩm phải hiển thị “Không tìm thấy”, nên biểu diễn trường hợp này trong state hoặc union riêng thay vì loại bỏ bằng `filter`.

Ví dụ đối chiếu:

```ts
const values$: Observable<number | null> = of(0, null, 2);

// Có thể loại nhầm 0 cùng với null:
const truthy$ = values$.pipe(filter(Boolean));

// Chỉ loại null; vẫn giữ 0:
const safe$ = values$.pipe(filter(isPresent));
```

`filter(Boolean)` có chỗ dùng khi mục tiêu là giữ **các giá trị truthy**, nhưng không nên coi nó là phép kiểm tra thiếu dữ liệu chung. Trong TypeScript hiện đại, trình biên dịch đôi khi tự suy luận type predicate từ biểu thức đơn giản; khai báo `value is ...` tường minh vẫn giúp thể hiện hợp đồng rõ ràng và nhất quán giữa các cấu hình thư viện.

## 5. Thu hẹp discriminated union trong luồng sự kiện

Trong Angular, API hoặc store thường phát nhiều biến thể kết quả. Một trường phân biệt như `kind` cho phép xác định nhánh dữ liệu nào được phép đọc.

```ts
type SearchOutcome =
  | { readonly kind: 'success'; readonly listings: readonly Listing[] }
  | { readonly kind: 'not-found'; readonly query: string }
  | { readonly kind: 'rejected'; readonly code: 403 | 429; readonly message: string };

type SearchSuccess = Extract<SearchOutcome, { kind: 'success' }>;

function isSuccess(outcome: SearchOutcome): outcome is SearchSuccess {
  return outcome.kind === 'success';
}

const outcomes$: Observable<SearchOutcome> = of<SearchOutcome>(
  { kind: 'not-found', query: 'máy quay hiếm' },
  { kind: 'success', listings: [sample] },
  { kind: 'rejected', code: 429, message: 'Thử lại sau' },
);

const successfulLists$: Observable<readonly Listing[]> = outcomes$.pipe(
  filter(isSuccess),          // SearchOutcome -> SearchSuccess.
  map(result => result.listings), // SearchSuccess -> readonly Listing[].
);
```

`result.listings` chỉ có nghĩa ở nhánh `success`. Nếu thử đọc nó trực tiếp từ `SearchOutcome`, TypeScript sẽ báo lỗi. `filter(isSuccess)` làm hợp đồng đó trở nên đúng ở **các bước tiếp theo** trong pipeline.

Trong giao diện, loại bỏ `not-found` và `rejected` có thể khiến người dùng không biết điều gì đang xảy ra. Có hai mục tiêu khác nhau:

- Luồng chỉ dành cho xử lý danh sách thành công: `filter(isSuccess)` hợp lý.
- Luồng dùng để điều khiển toàn bộ giao diện: giữ **đầy đủ union**, dùng `map`, `scan` hoặc `switch` trong template để hiển thị đúng từng nhánh.

Đừng dùng `tap` làm bước thu hẹp:

```ts
import { tap } from 'rxjs';

const logged$ = outcomes$.pipe(
  tap(value => {
    if (value.kind === 'success') {
      console.log(value.listings.length); // Được narrow trong callback.
    }
  }),
  // Kiểu ở đây vẫn là Observable<SearchOutcome>.
);
```

Thu hẹp ở trong callback `tap` không tự thay đổi generic của Observable sau `tap`; dùng `filter` với type guard hoặc `map` để tạo kiểu đầu ra mới.

## 6. `unknown` từ HTTP: kiểm tra lúc chạy rồi mới thu hẹp

`HttpClient.get<Listing[]>('/api/listings')` giúp TypeScript gán kiểu cho giá trị trả về, nhưng tham số generic **không kiểm tra JSON thực tế**. Khi làm việc ở biên API hoặc dữ liệu không đáng tin cậy, `unknown` buộc người viết xác minh cấu trúc trước khi sử dụng.

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isListing(value: unknown): value is Listing {
  if (!isRecord(value)) return false;

  const price = value['pricePerDayVnd'];
  const tags = value['tags'];

  return (
    typeof value['id'] === 'string' &&
    typeof value['title'] === 'string' &&
    typeof price === 'number' &&
    Number.isFinite(price) &&
    price >= 0 &&
    Array.isArray(tags) &&
    tags.every(tag => typeof tag === 'string')
  );
}

function parseListings(payload: unknown): readonly Listing[] {
  if (!Array.isArray(payload) || !payload.every(isListing)) {
    throw new Error('Phản hồi danh sách tin không hợp lệ');
  }
  return payload;
}
```

Parser này kiểm tra các trường dùng trong ví dụ, gồm cả giá thuê không âm. Yêu cầu nghiệp vụ có thể cần kiểm tra thêm `id` không rỗng, giới hạn độ dài, mã tiền tệ, quy tắc ngày tháng... Dùng thư viện schema validation cũng được, miễn kết quả chạy qua kiểm tra thực tế trước khi được xem là `Listing[]`.

```ts
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import { map } from 'rxjs';

const http = inject(HttpClient); // Ví dụ này chạy trong Angular injection context.

const rawListings$: Observable<unknown> = http.get<unknown>('/api/listings');
const listings$: Observable<readonly Listing[]> = rawListings$.pipe(
  map(parseListings), // unknown -> readonly Listing[] hoặc phát lỗi.
);
```

Khi parser ném lỗi, lỗi đi qua **kênh `error`** của Observable. Nó không làm generic trở thành `Observable<readonly Listing[] | Error>`. Muốn hiển thị lỗi như một **giá trị trạng thái**, phải xử lý bằng `catchError` và tạo biến thể dữ liệu tương ứng.

Không dùng `as Listing[]` hay `any` chỉ để làm biến mất lỗi biên dịch: điều đó bỏ qua việc kiểm tra đầu vào, và thuộc tính thiếu hoặc sai kiểu sẽ gây lỗi muộn khi render hoặc tính toán.

## 7. Kiểu đầu ra của `switchMap` và `catchError`

`switchMap` nhận giá trị từ luồng ngoài rồi tạo một nguồn bên trong. Đầu ra chính là kiểu của **giá trị được nguồn bên trong phát**, không phải `Observable<Observable<R>>`.

```ts
import { map, of, switchMap } from 'rxjs';

const queries$: Observable<string> = of('xe đạp', 'máy ảnh');

const resultCounts$: Observable<number> = queries$.pipe(
  switchMap(query => of(query.length)),
  // string -> Observable<number> -> luồng kết quả Observable<number>.
);
```

Mỗi truy vấn mới khiến `switchMap` hủy **subscription** tới luồng trong trước đó. Với một request `HttpClient` đang chờ, việc hủy đăng ký thường hủy request ở phía client; không có bảo đảm máy chủ chưa xử lý request. Nếu nghiệp vụ phải nhận mọi kết quả, cần cân nhắc `concatMap`, `mergeMap` hay `exhaustMap` theo quan hệ thứ tự và tính đồng thời.

`catchError` có thể thay đổi kiểu đầu ra nếu trả về một giá trị fallback khác kiểu nguồn:

```ts
import { catchError } from 'rxjs';

type LoadResult =
  | { readonly kind: 'success'; readonly items: readonly Listing[] }
  | { readonly kind: 'failure'; readonly message: string };

const load$: Observable<LoadResult> = listings$.pipe(
  map((items): LoadResult => ({ kind: 'success', items })),
  catchError(() => of<LoadResult>({
    kind: 'failure',
    message: 'Không thể tải dữ liệu',
  })),
);
```

Khai báo kiểu `LoadResult` cho kết quả `map` và fallback khiến hợp đồng của cả pipeline ổn định. **Không** nên thay lỗi bằng `of([])` một cách mặc định nếu giao diện cần phân biệt “tìm thành công nhưng không có kết quả” với “máy chủ thất bại”.

### Đặt `catchError` đúng vị trí

```ts
// Tốt: lỗi một request trở thành giá trị, outer$ vẫn nghe lần tìm tiếp theo.
const safe$ = queries$.pipe(
  switchMap(query => http.get<unknown>('/api/listings', {
    params: { q: query },
  }).pipe(
    map(parseListings),
    catchError(() => of<readonly Listing[]>([])),
  )),
);

// Cần cân nhắc: lỗi HTTP đi ra outer pipe và catchError thay toàn bộ luồng.
// Sau khi fallback hoàn tất, nguồn valueChanges ban đầu không còn được theo dõi.
const endsAfterError$ = queries$.pipe(
  switchMap(query => http.get<unknown>('/api/listings', {
    params: { q: query },
  }).pipe(map(parseListings))),
  catchError(() => of<readonly Listing[]>([])),
);
```

Đoạn `safe$` chỉ minh họa **vị trí bắt lỗi**, không phải thiết kế UX hoàn chỉnh vì đang gộp lỗi và danh sách rỗng vào cùng `[]`. Phần tiếp theo chuyển lỗi thành một biến thể state riêng.

## 8. Ví dụ hoàn chỉnh trong Angular: type-safe pipeline tìm kiếm

Một `FormControl` có tùy chọn `nonNullable: true` sẽ mang giá trị kiểu `string`, kể cả sau `reset()`. Kết hợp chuẩn hóa truy vấn, chống gọi lặp, hủy request cũ, kiểm tra dữ liệu HTTP và biểu diễn state dưới dạng union:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  Observable, catchError, concat, debounceTime, distinctUntilChanged,
  map, of, shareReplay, startWith, switchMap,
} from 'rxjs';

type SearchView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | { readonly kind: 'success'; readonly query: string; readonly items: readonly Listing[] }
  | { readonly kind: 'failure'; readonly query: string; readonly message: string };

@Injectable({ providedIn: 'root' })
export class ListingSearchFacade {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly view$: Observable<SearchView> = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),         // Observable<string>.
    map(query => query.trim()),                  // string -> string.
    debounceTime(250),                           // string -> string.
    distinctUntilChanged(),                      // string -> string.
    switchMap(query => {
      if (query === '') {
        return of<SearchView>({ kind: 'idle' });
      }

      const response$: Observable<SearchView> = this.http.get<unknown>(
        '/api/listings', { params: { q: query } },
      ).pipe(
        map(parseListings),                      // unknown -> readonly Listing[].
        map((items): SearchView => ({            // Listing[] -> SearchView.
          kind: 'success', query, items,
        })),
        catchError(() => of<SearchView>({
          kind: 'failure',
          query,
          message: 'Không thể tải danh sách. Vui lòng thử lại.',
        })),
      );

      return concat(
        of<SearchView>({ kind: 'loading', query }),
        response$,
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

**Dòng kiểu trong ví dụ:**

```text
FormControl<string>
  -> valueChanges: Observable<string>
  -> trim/debounce/distinct: Observable<string>
  -> switchMap: Observable<SearchView>
       -> HTTP: Observable<unknown>
       -> parseListings: Observable<readonly Listing[]>
       -> map: Observable<SearchView>
       -> catchError: Observable<SearchView>
  -> shareReplay: Observable<SearchView>
```

Cần chú ý bốn điểm:

1. `startWith(this.queryControl.value)` phát truy vấn hiện tại khi có subscriber; debounce đang áp dụng cả lần phát đầu tiên. Nếu UI cần trạng thái `idle` hiển thị ngay và chỉ debounce truy vấn không rỗng, hãy thiết kế nhánh xử lý đó riêng.
2. `catchError` nằm **bên trong** `switchMap`, nên một lần HTTP thất bại vẫn cho phép `valueChanges` xử lý lần nhập tiếp theo.
3. `switchMap` ngừng theo dõi request cũ khi có truy vấn mới. `shareReplay({ bufferSize: 1, refCount: true })` cho các subscriber hiện tại dùng chung kết quả và bỏ subscription nguồn khi không còn subscriber; không dùng `shareReplay(1)` mà quên cân nhắc vòng đời cho một luồng không hoàn tất.
4. `SearchView` đảm bảo dữ liệu `items` chỉ xuất hiện ở nhánh thành công. `items: []` là kết quả thành công rỗng, khác với `idle` hoặc `failure`.

Ví dụ Angular component và template dùng `AsyncPipe`:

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
<input type='search' [formControl]='facade.queryControl' aria-label='Tìm tin cho thuê' />

@if (facade.view$ | async; as view) {
  @if (view.kind === 'idle') {
    <p>Nhập từ khóa để bắt đầu.</p>
  } @else if (view.kind === 'loading') {
    <p role='status'>Đang tìm: {{ view.query }}</p>
  } @else if (view.kind === 'failure') {
    <p role='alert'>{{ view.message }}</p>
  } @else if (view.kind === 'success') {
    @if (view.items.length === 0) {
      <p>Không có tin phù hợp.</p>
    } @else {
      @for (item of view.items; track item.id) {
        <article>{{ item.title }}: {{ item.pricePerDayVnd }} VND/ngày</article>
      }
    }
  }
}
```

`AsyncPipe` quản lý subscription cho template và hủy đăng ký khi view bị hủy. Nếu viết `.subscribe()` thủ công trong component hoặc service có vòng đời hữu hạn, cần quản lý việc hủy (chẳng hạn `takeUntilDestroyed()` trong Angular injection context). Với nguồn dùng cho Signals, `toSignal` từ `@angular/core/rxjs-interop` có thể chuyển `Observable<SearchView>` thành `Signal<SearchView | ...>`; hãy đưa `initialValue` rõ ràng nếu nguồn không bảo đảm phát ngay để tránh thêm `undefined` vào kiểu của Signal.

```ts
import { inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

// Trong Angular injection context:
const facade = inject(ListingSearchFacade);
const initialView: SearchView = { kind: 'idle' };
const view = toSignal(facade.view$, {
  initialValue: initialView,
});
// view() có kiểu SearchView; không phải SearchView | undefined.
```

`toSignal` đăng ký ngay và được Angular tự dọn theo vòng đời injection context mặc định. Đừng đồng thời dùng `AsyncPipe` và `toSignal` để đăng ký nhiều lần không cần thiết vào cùng một luồng; chọn đường sử dụng phù hợp cho component.

## 9. Kết hợp nhiều Observable mà vẫn giữ kiểu đúng

Đối với dữ liệu phụ thuộc đồng thời vào danh sách và ID được chọn, `combineLatest` cho ra tuple để `map` sử dụng:

```ts
import { combineLatest, of, map, filter } from 'rxjs';

const allListings$: Observable<readonly Listing[]> = of([sample]);
const selectedId$: Observable<string> = of('L-21');

const maybeSelected$: Observable<Listing | undefined> = combineLatest([
  allListings$,
  selectedId$,
]).pipe(
  map(([items, id]) => items.find(item => item.id === id)),
);

const selectedListing$: Observable<Listing> = maybeSelected$.pipe(
  filter(isPresent),
);
```

Mảng truyền vào `combineLatest` được TypeScript suy luận là tuple nguồn gồm danh sách và chuỗi. Trong callback, `items` có kiểu `readonly Listing[]`, còn `id` là `string`. Đổi vị trí các nguồn thì logic giải cấu trúc cũng phải đổi theo; dùng dạng object nguồn có tên khi kết hợp nhiều nguồn để giảm sai sót do thứ tự.

Nếu `selectedId$` có kiểu `string | null`, cần xử lý null bằng guard, hoặc giữ null như một trạng thái “chưa chọn”. Không nên viết `id!` khi không có bảo đảm thực tế.

Khi dùng NgRx, `store.select(...)` và `store.selectSignal(...)` phản ánh kiểu của selector. Nếu selector trả `Listing | undefined`, sự bất định vẫn tồn tại; store không tự biến nó thành `Listing`. Ở tầng hiển thị, có thể dùng union rõ nghĩa hoặc một `computed` để biểu diễn trường hợp chưa chọn/không tìm thấy.

## 10. Lỗi thường gặp và cách sửa

| Mã/ý định | Rủi ro | Hướng xử lý |
|---|---|---|
| `http.get<Listing[]>(url)` rồi tin dữ liệu luôn đúng | Generic không kiểm tra JSON | Đọc `unknown`, validate/parse ở biên API khi dữ liệu không đáng tin |
| `filter(Boolean)` để bỏ `null` | Bỏ luôn `0`, `false`, `''` | `filter(isPresent)` nếu chỉ muốn bỏ null/undefined |
| `filter(x => x.kind === 'success')` rồi dựa vào suy luận ở mọi môi trường | Khả năng suy luận predicate phụ thuộc mã và phiên bản TypeScript | Dùng type guard tường minh khi hợp đồng thu hẹp là quan trọng |
| `tap(x => { if (...) ... })` rồi đọc trường của một nhánh ở `map` tiếp theo | `tap` giữ nguyên generic | `filter` bằng predicate hoặc `map` thành dạng mới |
| `map(value => value as Listing)` | Ép kiểu không tạo kiểm tra lúc chạy | Viết parser/validator có điều kiện thực |
| `catchError` ngoài cùng của `valueChanges.pipe(...)` | Sau khi source lỗi và fallback kết thúc, luồng tìm kiếm dừng | Bắt lỗi trong từng luồng HTTP do `switchMap` tạo ra |
| `filter(items => items.length > 0)` trong luồng UI | Kết quả thành công rỗng bị biến thành không có emission | Dùng state `success` chứa `items: []` |
| `Observable<Listing[]>` bị hiểu là từng `Listing` | Dùng sai `map`, sai trạng thái render | Phân biệt stream của mảng và stream phần tử |
| Tự `.subscribe()` lồng trong `.subscribe()` | Khó quản lý thứ tự, lỗi và hủy đăng ký | Dùng `switchMap`, `concatMap` hoặc toán tử flatten phù hợp |

Một lỗi thiết kế khác là coi `loading`, `error`, `data` là ba luồng riêng nhưng không quy định chúng nhất quán theo cùng một yêu cầu. Trong UI bất đồng bộ, một `Observable<SearchView>` với các biến thể hợp lệ thường dễ kiểm thử hơn; trong xử lý chuyên biệt, các luồng con đã thu hẹp kiểu vẫn rất hữu ích.

## 11. Kiểm thử pipeline và cơ chế hủy kết quả cũ

Kiểm thử chức năng thu hẹp kiểu gồm hai tầng: TypeScript kiểm tra hợp đồng ở lúc biên dịch, còn bài test lúc chạy kiểm tra predicate thật sự giữ/loại giá trị đúng. Với bất đồng bộ, dùng `TestScheduler` để điều khiển thời điểm phát.

```ts
import { firstValueFrom, from, of, toArray, filter, map, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('Observable type narrowing', () => {
  it('giữ 0, chỉ loại null', async () => {
    const values = await firstValueFrom(
      of<number | null>(0, null, 2).pipe(
        filter(isPresent),
        toArray(),
      ),
    );
    expect(values).toEqual([0, 2]);
  });

  it('chỉ lấy dữ liệu ở nhánh success', async () => {
    const events: SearchOutcome[] = [
      { kind: 'not-found', query: 'không có' },
      { kind: 'success', listings: [sample] },
      { kind: 'rejected', code: 429, message: 'Thử lại' },
    ];

    const lists = await firstValueFrom(from(events).pipe(
      filter(isSuccess),
      map(value => value.listings),
      toArray(),
    ));

    expect(lists).toEqual([[sample]]);
  });

  it('switchMap không phát phản hồi cũ khi xuất hiện truy vấn mới', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      const queries = hot('a---b------|', { a: 'A', b: 'B' });
      const result = queries.pipe(
        switchMap(query => cold('-----r|', { r: query })),
      );

      // A bắt đầu tại t=0 nhưng bị B (t=4) hủy trước khi A trả t=5.
      // Chỉ B trả kết quả tại t=9.
      expectObservable(result).toBe('---------b-|', { b: 'B' });
    });
  });
});
```

Trong mã production, thêm test cho `parseListings` với dữ liệu API bị thiếu trường, giá thuê âm, `tags` không phải mảng và mảng hợp lệ rỗng. Test tích hợp facade nên xác nhận lỗi HTTP của truy vấn A sinh `failure` nhưng truy vấn B sau đó vẫn phát `loading` rồi `success`; template phải thể hiện riêng `success` với danh sách rỗng.

Các bài test trên không chứng minh một type predicate bất kỳ luôn đúng với mọi đầu vào. Type predicate là logic do lập trình viên viết, vì vậy kiểm thử cạnh biên và xác thực schema tại ranh giới dữ liệu vẫn cần thiết.

## 12. Bài tập thực hành

Một màn hình tra cứu phiếu thuê có `Observable<RentalTicket | null>` phát phiếu hiện tại (hoặc `null` khi chưa chọn). API kiểm tra tình trạng phiếu trả về một trong ba biến thể:

```ts
type RentalTicket = {
  readonly id: string;
  readonly customer: string;
  readonly amountVnd: number;
};

type TicketStatus =
  | { readonly kind: 'active'; readonly ticket: RentalTicket }
  | { readonly kind: 'closed'; readonly ticketId: string }
  | { readonly kind: 'error'; readonly message: string };
```

**Yêu cầu:**

1. Viết `isPresent` rồi tạo `Observable<RentalTicket>` chỉ phát phiếu khác `null`, không dùng `as` hoặc non-null assertion `!`.
2. Viết `isActive` kiểu predicate cho `TicketStatus`, sau đó dùng `filter` và `map` để lấy `Observable<string>` chứa ID phiếu còn hiệu lực.
3. Dùng `switchMap` để tra tình trạng theo `id` khi chọn phiếu mới; giải thích điều gì xảy ra nếu phản hồi cho phiếu A đến sau khi người dùng chọn B.
4. Nếu API có thể trả lỗi, tạo một luồng **giữ cả nhánh `error`** cho UI; xử lý lỗi ở bên trong `switchMap` để vẫn cho phép chọn phiếu tiếp theo.
5. Viết test xác nhận dữ liệu `null` bị loại đúng, nhánh `closed` không bị nhận như `active`, và truy vấn cũ không ghi đè kết quả mới.

**Đối chiếu ngắn:** `filter(isPresent)` thu hẹp `RentalTicket | null` thành `RentalTicket`; type predicate `status is Extract<TicketStatus, { kind: 'active' }>` cho phép đọc `status.ticket.id`; `switchMap` ưu tiên request mới nhất về mặt subscription; `catchError` đặt bên trong lần gọi API giữ luồng sự kiện bên ngoài hoạt động. Đối với UI, không nên lọc bỏ nhánh `error` nếu người dùng cần biết request đã thất bại.

## 13. Ghi nhớ

`Observable<T>` cho biết **kiểu của mỗi giá trị `next`**, không bảo đảm giá trị sẽ xuất hiện hay nguồn sẽ hoàn tất. `map` biến `T` thành `R`, `filter` với type predicate biến union thành nhánh con, `switchMap` đưa kết quả từ luồng bất đồng bộ về cùng một luồng có kiểu rõ ràng, và `catchError` có thể đổi lỗi thành dữ liệu trạng thái. Với dữ liệu HTTP, `unknown` cùng parser bảo vệ ranh giới lúc chạy; dùng generic hoặc ép kiểu đơn thuần không thay thế việc kiểm chứng.

Trong Angular, kết hợp **hợp đồng kiểu chặt**, **pipeline xử lý đăng ký/hủy yêu cầu hợp lý**, và **state có các biến thể biểu đạt đầy đủ** giúp Signals, RxJS, NgRx cũng như template nhận dữ liệu đúng nghĩa ở đúng thời điểm. Khi một bước của pipeline bị khó hiểu, hãy ghi rõ kiểu Observable **trước và sau bước đó** rồi kiểm tra điều kiện thực tế mà mã đang bảo đảm.
