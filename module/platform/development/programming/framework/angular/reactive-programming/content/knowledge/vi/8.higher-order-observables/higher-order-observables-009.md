# Đặt catchError bên trong hay bên ngoài để kiểm soát vòng đời luồng

Một ô tìm kiếm trong Angular gửi yêu cầu HTTP theo từ khóa người dùng. Lần tìm kiếm đầu gặp lỗi mạng; người dùng sửa từ khóa và thử lại. Nếu giao diện không phản hồi ở lần thứ hai, nguyên nhân có thể không nằm ở API mà ở **vị trí đặt `catchError` trong pipeline RxJS**.

Với luồng bậc cao (*higher-order Observable*), `switchMap`, `mergeMap`, `concatMap` hay `exhaustMap` tạo và đăng ký vào các Observable con. Đặt `catchError` **bên trong** luồng con thường cho phép phục hồi **một tác vụ** rồi tiếp tục nhận sự kiện nguồn; đặt `catchError` **bên ngoài** toán tử làm phẳng thường bắt lỗi ở **toàn bộ pipeline** và thay thế subscription nguồn bằng một Observable khác. Hai vị trí phục vụ hai chính sách vòng đời khác nhau.

Bài thuộc chương **Luồng bậc cao** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ, bất đồng bộ; kiểm soát đăng ký; hủy yêu cầu cũ; kiểm thử chuyển đổi trạng thái. Ta sẽ dùng cùng một bối cảnh tìm kiếm khóa học để giải thích kỹ về lỗi, việc hoàn tất, hủy và cách kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `error` là tín hiệu kết thúc của một subscription Observable, và `catchError` hoạt động bằng cách **thay thế Observable lỗi**.
2. Phân biệt `catchError` trong `switchMap` với `catchError` ngoài `switchMap` về sự kiện nào còn được xử lý sau lỗi.
3. Đọc được ranh giới lỗi của các operator làm phẳng khác, gồm `mergeMap`, `concatMap` và `exhaustMap`.
4. Tách lỗi có thể phục hồi của một HTTP request khỏi lỗi cấu trúc hoặc lỗi ở nguồn phát sự kiện.
5. Kết hợp `catchError` với `retry`, `finalize`, `switchMap`, Angular `HttpClient`, Signals và NgRx Effects mà vẫn quản lý đúng vòng đời.
6. Viết marble test và Angular HTTP test xác minh lỗi đầu tiên **không làm mất khả năng tìm kiếm lần tiếp theo**.

## 2. Trước hết: `error` kết thúc một Observable như thế nào?

Một Observable có thể:

- Gửi 0, 1 hoặc nhiều lần `next(value)`.
- Kết thúc bình thường với `complete()`.
- Kết thúc thất bại với `error(reason)`.

Đối với **một subscription**, `error` và `complete` đều là tín hiệu kết thúc: sau đó không có các lần `next` hợp lệ tiếp theo từ subscription ấy.

```text
success$ : next(A) ── next(B) ── complete
failed$  : next(A) ── error(X)
                         |
                         +-- không thể next(B) từ chính subscription đã lỗi
```

`catchError` không “xóa đi lỗi để Observable cũ tự chạy tiếp”. Nó bắt lỗi từ **chuỗi phía trên vị trí của nó**, rồi đăng ký vào một **Observable thay thế** do hàm xử lý lỗi trả về:

```ts
import { catchError, of, throwError } from 'rxjs';

const faulty$ = throwError(() => new Error('Mất kết nối'));
const recovered$ = faulty$.pipe(
  catchError(() => of('Dữ liệu dự phòng'))
);

recovered$.subscribe({
  next: value => console.log(value),
  complete: () => console.log('Đã hoàn tất')
});

// Dữ liệu dự phòng
// Đã hoàn tất
```

Trong ví dụ này:

1. Nguồn `faulty$` lỗi.
2. `catchError` nhận lỗi rồi chuyển sang `of('Dữ liệu dự phòng')`.
3. `of` phát một lần và **complete**.
4. Observable kết quả `recovered$` cũng complete. `faulty$` không được chạy lại.

**Nguyên tắc mấu chốt:** cần nhìn xem **Observable nào** bị lỗi và **Observable nào** đang được thay thế. Điều đó quyết định những lần phát về sau có còn người lắng nghe không.

## 3. Hai vị trí của `catchError` trong `switchMap`

Giả sử `queryChanges$` phát nhiều từ khóa trong vòng đời component. Mỗi từ khóa dẫn tới một request HTTP qua `switchMap`.

### 3.1. Đặt `catchError` ở ngoài: luồng tìm kiếm có thể kết thúc

```ts
import { catchError, of, switchMap } from 'rxjs';

const results$ = queryChanges$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', { params: { q: query } })
  ),
  catchError(() => of<Course[]>([]))
);
```

Diễn biến khi HTTP cho từ khóa `"angular"` lỗi:

```text
queryChanges$:  "angular" ------------ "rxjs" --------->
                    |                      |
                    v                      X không còn subscription
switchMap:       HTTP A -- error
                            |
outer catchError             +--> of([]) --> complete
                                         |
result$:                                [] --> COMPLETE
```

Lỗi của HTTP A được truyền ra khỏi `switchMap`, tới `catchError` **ngoài cùng**. Khi nhánh thay thế `of([])` complete, toàn bộ `results$` complete. Subscription vào `queryChanges$` đã kết thúc, nên query `"rxjs"` sau đó không được xử lý.

Đây không phải lỗi của `switchMap`; mã đã yêu cầu “nếu **toàn bộ pipeline** lỗi, thay nó bằng một Observable chỉ phát mảng rỗng”. Lựa chọn này có thể hợp lý với **công việc một lần** nhưng không phù hợp khi cần duy trì tìm kiếm liên tục.

### 3.2. Đặt `catchError` ở trong: chỉ một request được phục hồi

```ts
import { catchError, of, switchMap } from 'rxjs';

const results$ = queryChanges$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', { params: { q: query } }).pipe(
      catchError(() => of<Course[]>([]))
    )
  )
);
```

Đường đi khi HTTP A lỗi:

```text
queryChanges$:  "angular" ---------------- "rxjs" ---------->
                    |                         |
                    v                         v
switchMap:       HTTP A -- error           HTTP B -- response
                    |                         |
inner catchError     +--> of([]) -- complete   +--> coursesB -- complete
                    |                         |
result$:            [] --------------------> coursesB -------->
                 (luồng ngoài vẫn subscribe vào queryChanges$)
```

Ở mẫu thứ hai, `catchError` nằm **trong Observable con** được `switchMap` subscribe. Nó xử lý lỗi của HTTP A và thay A bằng `of([])`. `switchMap` thấy **inner A hoàn tất bình thường**, còn subscription vào `queryChanges$` vẫn tồn tại. Khi người dùng nhập `"rxjs"`, `switchMap` tạo HTTP B như thường lệ.

Hai mẫu cùng phát `[]` cho lần lỗi đầu. Chỉ nhìn UI ngay lúc đó chưa thể phân biệt chúng; phải kiểm tra **lần nhập tiếp theo** hoặc **trạng thái subscription**.

### 3.3. Mã chạy thuần RxJS để quan sát cả hai

Ví dụ không cần máy chủ, vì `throwError` mô phỏng request thất bại:

```ts
import {
  catchError, of, Subject, switchMap, throwError
} from 'rxjs';

function getCourses(query: string) {
  return query === 'bad'
    ? throwError(() => new Error('API lỗi'))
    : of(['Khóa học ' + query]);
}

const innerQueries$ = new Subject<string>();
innerQueries$.pipe(
  switchMap(query =>
    getCourses(query).pipe(
      catchError(() => of(['Không lấy được dữ liệu']))
    )
  )
).subscribe({
  next: value => console.log('INNER:', value),
  complete: () => console.log('INNER complete')
});

innerQueries$.next('bad');  // INNER: ['Không lấy được dữ liệu']
innerQueries$.next('rxjs'); // INNER: ['Khóa học rxjs']
// Luồng chưa complete vì Subject chưa complete.

const outerQueries$ = new Subject<string>();
outerQueries$.pipe(
  switchMap(getCourses),
  catchError(() => of(['Không lấy được dữ liệu']))
).subscribe({
  next: value => console.log('OUTER:', value),
  complete: () => console.log('OUTER complete')
});

outerQueries$.next('bad');  // OUTER: ['Không lấy được dữ liệu']
                            // OUTER complete
outerQueries$.next('rxjs'); // Không có thêm log.
```

Hàm `getCourses` trả Observable đồng bộ để dễ thấy thứ tự. Với HTTP thực, yêu cầu được xử lý bất đồng bộ, nhưng nguyên tắc lỗi và thay thế vẫn giữ nguyên.

## 4. Bản chất: ranh giới của luồng bậc cao

Một higher-order pipeline thường có hai subscription liên quan:

1. **Subscription bên ngoài** tới nguồn sự kiện, ví dụ `FormControl.valueChanges`, một `Subject` hoặc `Actions` của NgRx.
2. **Subscription bên trong** tới Observable được tạo từ từng sự kiện, ví dụ `HttpClient.get(...)`, timer, WebSocket hoặc tác vụ SDK.

`switchMap` quản lý việc subscribe/unsubscribe Observable con. Nếu lỗi từ inner không được xử lý **ngay trong inner**, nó có thể lan ra `switchMap` và kết thúc subscription của toàn bộ pipeline.

| Vị trí `catchError` | Phạm vi lỗi được bắt | Khi trả `of(fallback)` | Còn nhận event mới từ nguồn ngoài? |
| --- | --- | --- | --- |
| **Trong** `switchMap(query => http$.pipe(catchError(...)))` | Lỗi phát sinh trong nhánh HTTP và các operator trước catch của nhánh | Inner phát fallback, inner complete | **Có**, nếu nguồn ngoài còn hoạt động |
| **Ngoài** `query$.pipe(switchMap(...), catchError(...))` | Lỗi từ toàn bộ các operator trước catch, gồm lỗi inner lan lên | Luồng kết quả phát fallback rồi complete | **Không**, với fallback `of(...)` |
| Trong inner, trả `EMPTY` | Lỗi của nhánh inner | Inner complete mà không phát trạng thái | **Có**, nhưng UI có thể kẹt loading |
| Ngoài, trả Observable dài hạn khác | Lỗi của toàn pipeline phía trên | Nguồn cũ bị thay bằng nguồn mới | Chỉ nhận dữ liệu từ **nguồn thay thế**, không tự nối lại nguồn ban đầu |

**Lưu ý về chữ “có thể”:** `catchError` ngoài có thể trả một Observable khác có nhiều lần phát, không bắt buộc phải trả `of(...)`. Nhưng subscription nguồn cũ đã lỗi **không tự được khôi phục** chỉ vì luồng thay thế còn sống. Muốn subscribe lại nguồn cũ phải thiết kế chính sách retry/resubscribe rõ ràng.

### Lỗi ở ngoài nhánh HTTP có thể không được catch bên trong

```ts
const states$ = queryChanges$.pipe(
  map(raw => {
    if (typeof raw !== 'string') {
      throw new Error('Query phải là chuỗi');
    }
    return raw.trim();
  }),
  switchMap(query =>
    http.get<Course[]>('/api/courses', { params: { q: query } }).pipe(
      catchError(() => of<Course[]>([]))
    )
  )
);
```

Nếu `map` **trước** `switchMap` ném lỗi, lỗi đó không nằm trong nhánh HTTP nên `catchError` bên trong không bắt được. Đây có thể là **lỗi lập trình hoặc lỗi dữ liệu đầu vào**, cần xử lý tại biên phù hợp. Không nên chỉ thêm catch ngoài rồi trả `[]` để che mọi lỗi.

Tương tự, nếu chính `queryChanges$` gửi `error`, subscription nguồn đó kết thúc. `catchError` trong từng HTTP request không biến một `Subject` đã error thành nguồn phát sự kiện mới.

## 5. `catchError` trong những higher-order operator khác

Quy tắc ranh giới inner/outer không chỉ dành cho `switchMap`.

| Operator | Khi có nhiều tác vụ | Lỗi inner không bắt tại nhánh đó | Cách phục hồi cục bộ |
| --- | --- | --- | --- |
| `switchMap` | Chỉ duy trì inner mới nhất; inner cũ bị unsubscribe | Lỗi lan ra, luồng ngoài bị kết thúc | `switchMap(x => work$(x).pipe(catchError(...)))` |
| `mergeMap` | Nhiều inner có thể chạy song song | Một lỗi có thể làm cả luồng kết quả error và unsubscribe các inner còn chạy | Bắt lỗi **mỗi inner** để tác vụ lỗi không kéo theo tác vụ độc lập khác |
| `concatMap` | Inner được xếp hàng, chạy lần lượt | Lỗi làm dừng pipeline; hàng đợi còn lại không được xử lý | Catch trong inner rồi complete để hàng đợi tiếp tục |
| `exhaustMap` | Bỏ event mới khi inner hiện tại còn hoạt động | Lỗi kết thúc pipeline; sự kiện về sau không còn được xử lý | Catch trong inner để inner hoàn tất, cho phép nhận lần mới |

### 5.1. `mergeMap`: một API lỗi không được làm mất các API độc lập

```ts
import { catchError, from, map, mergeMap, of } from 'rxjs';

interface LoadResult {
  id: string;
  status: 'success' | 'error';
}

const loadMany$ = from(['a', 'b', 'c']).pipe(
  mergeMap(id =>
    http.get('/api/courses/' + id).pipe(
      map((): LoadResult => ({ id, status: 'success' })),
      catchError(() => of<LoadResult>({ id, status: 'error' }))
    ),
    2 // Tối đa 2 request chạy đồng thời.
  )
);
```

Với cấu trúc này, lỗi của B được phát thành kết quả `{ id: 'b', status: 'error' }`, để A và C vẫn có thể hoàn tất. Nếu chuyển `catchError` ra sau `mergeMap`, một lỗi không được xử lý bên trong có thể ngắt cả nhóm request. Vì các request chạy song song, thứ tự kết quả không được đảm bảo.

### 5.2. `concatMap`: lỗi của một bước không phải lúc nào cũng dừng hàng đợi

```ts
import { catchError, concatMap, from, of } from 'rxjs';

const results$ = from(['a', 'b', 'c']).pipe(
  concatMap(id =>
    http.get('/api/courses/' + id).pipe(
      catchError(() => of({ id, skipped: true }))
    )
  )
);
```

Sau khi nhánh lỗi phát fallback rồi complete, `concatMap` có thể chuyển sang ID kế tiếp. Điều này **chỉ đúng nếu nghiệp vụ cho phép bỏ qua một bước thất bại**. Đối với các thao tác phụ thuộc hoặc ghi dữ liệu theo giao dịch, có thể phải dừng hàng đợi và báo lỗi thay vì tiếp tục.

### 5.3. `exhaustMap`: phục hồi để nút bấm có thể dùng lại

```ts
import { catchError, exhaustMap, map, of } from 'rxjs';

const submissions$ = submitClicks$.pipe(
  exhaustMap(() =>
    http.post('/api/feedback', formValue).pipe(
      map(() => ({ status: 'success' as const })),
      catchError(() => of({ status: 'error' as const }))
    )
  )
);
```

Khi request đang chạy, `exhaustMap` bỏ các lần nhấn khác. Nếu request lỗi nhưng được catch trong inner và fallback complete, lần nhấn **sau khi inner đã hoàn tất** có thể tạo request mới. Điều đó không đảm bảo các lần nhấn xảy ra *trong lúc request còn chạy* sẽ được chạy lại. Với thao tác ghi, phải có chính sách idempotency và xử lý phía máy chủ; unsubscribe không tương đương hoàn tác.

## 6. Chọn Observable thay thế: mỗi lựa chọn có hậu quả khác

`catchError((error, caught) => replacement$)` nhận lỗi và cần trả một `ObservableInput` thay thế. Lựa chọn thay thế quyết định nhánh tiếp tục phát, complete hay tiếp tục error.

| Kết quả trả về trong catch | Hành vi | Khi phù hợp / cảnh báo |
| --- | --- | --- |
| `of({ status: 'error', message })` | Phát một state lỗi rồi complete inner | Giao diện cần báo lỗi, nhưng nguồn event ngoài tiếp tục |
| `of([])` | Phát một mảng rỗng rồi complete inner | Chỉ khi dữ liệu rỗng thật sự là fallback hợp lệ; dễ che lỗi |
| `EMPTY` | Complete inner ngay, không phát `next` | Luồng không cần kết quả của tác vụ lỗi; UI loading có thể bị kẹt |
| `throwError(() => error)` | Phát lỗi tiếp, không phục hồi | Muốn đẩy lỗi lên ranh giới xử lý cao hơn |
| `timer(...).pipe(switchMap(() => retryWork$))` | Đợi rồi thực hiện một nguồn thay thế | Cần kiểm soát số lần retry và khả năng hủy |
| `caught` | Subscribe lại Observable đã lỗi | Có thể tạo vòng lặp vô hạn nếu lỗi đồng bộ xảy ra liên tục; tránh dùng tùy tiện |

Ví dụ tốt hơn cho giao diện:

```ts
type RequestState<T> =
  | { status: 'success'; data: T }
  | { status: 'error'; message: string };

function loadState(query: string) {
  return http.get<Course[]>('/api/courses', {
    params: { q: query }
  }).pipe(
    map((data): RequestState<Course[]> => ({
      status: 'success', data
    })),
    catchError(() => of<RequestState<Course[]>>({
      status: 'error',
      message: 'Không thể tải khóa học.'
    }))
  );
}
```

Đây là ví dụ trong service hoặc component đã có `http: HttpClient` và kiểu `Course`. Dữ liệu trả về được mô hình hóa bằng **discriminated union** để template phân biệt “không có kết quả” với “lỗi tải dữ liệu”.

### Không dùng `EMPTY` cho mọi lỗi rồi mặc định UI tự hết loading

```ts
const silent$ = queryChanges$.pipe(
  switchMap(query =>
    http.get('/api/courses', { params: { q: query } }).pipe(
      catchError(() => EMPTY)
    )
  )
);
```

Pipeline này vẫn sẵn sàng cho query mới, nhưng khi HTTP lỗi **không có giá trị nào được phát** cho query đó. Nếu UI đang hiển thị `loading` và chỉ cập nhật trạng thái từ `next`, nó có thể tiếp tục hiển thị loading mãi. Phục hồi ở tầng RxJS chưa chắc đã phục hồi đúng **trạng thái nghiệp vụ**.

## 7. `retry` và `catchError`: vị trí thay đổi phạm vi thử lại

`retry` subscribe lại nguồn khi nó error, theo số lần và chính sách chờ được cấu hình. Nó thường được đặt **trước `catchError` trong nhánh HTTP** để thử lại request đó trước khi chuyển sang error state.

```ts
import {
  catchError, map, of, retry, switchMap
} from 'rxjs';

const states$ = queryChanges$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', {
      params: { q: query }
    }).pipe(
      retry({ count: 2, delay: 500 }),
      map((data): RequestState<Course[]> => ({
        status: 'success', data
      })),
      catchError(() => of<RequestState<Course[]>>({
        status: 'error',
        message: 'Không tải được sau khi thử lại.'
      }))
    )
  )
);
```

Với `retry({ count: 2, delay: 500 })`, một request có thể có **tối đa ba lần thực hiện**: lần đầu và hai lần thử lại, nếu đều lỗi. Khi một query mới đến, `switchMap` unsubscribe inner cũ; timer retry và HTTP thuộc inner cũ cũng bị hủy nếu nguồn tuân theo cơ chế teardown.

**Cân nhắc trước khi retry:**

- Tránh retry vô hạn, đặc biệt nếu lỗi được phát đồng bộ hoặc người dùng đang phát nhiều query.
- Không retry mù quáng lỗi xác thực, lỗi dữ liệu không hợp lệ hay thao tác ghi không an toàn khi lặp lại.
- Không đặt `retry` bên ngoài `switchMap` chỉ vì muốn “thử lại HTTP”: nó có thể subscribe lại **toàn bộ luồng sự kiện** và đánh mất những lần phát của nguồn hot trong thời gian gián đoạn.
- Đặt `catchError` trước `retry` rồi trả một Observable thành công có thể khiến `retry` **không bao giờ thấy lỗi** để thử lại.

## 8. `finalize`, hủy request và lỗi là ba sự kiện khác nhau

`finalize(callback)` chạy khi subscription **complete**, **error** hoặc **unsubscribe**. Nó không chỉ chạy khi HTTP thất bại, và `catchError` không được gọi khi một HTTP bị unsubscribe bình thường chỉ vì `switchMap` nhận query mới.

```ts
import { catchError, finalize, of, switchMap } from 'rxjs';

const results$ = queryChanges$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', {
      params: { q: query }
    }).pipe(
      catchError(() => of<Course[]>([])),
      finalize(() => console.log('Kết thúc nhánh:', query))
    )
  )
);
```

`finalize` chạy trong cả ba trường hợp: HTTP thành công và complete; HTTP lỗi được catch rồi fallback complete; hoặc query mới khiến `switchMap` hủy inner cũ. Nếu chỉ cần đo trạng thái dọn tài nguyên, nó phù hợp hơn `catchError`. Nếu cần hiển thị lỗi cho người dùng, vẫn phải dùng trạng thái lỗi riêng.

### Cẩn thận khi dùng chung cờ loading

```ts
// DỄ SAI khi nhiều request nối tiếp hoặc chồng nhau:
switchMap(query => {
  loading.set(true);
  return http.get('/api/courses', {
    params: { q: query }
  }).pipe(
    finalize(() => loading.set(false))
  );
});
```

Khi request A bị hủy vì query B, `finalize` của A đặt cờ loading về `false` trong lúc chuyển nhánh; sau đó nhánh B lại đặt `true`. Ngay cả khi trạng thái cuối trong ví dụ `switchMap` là đúng, cờ chung dễ tạo các chuyển đổi không cần thiết; với `mergeMap`, nhiều request song song còn khiến một request kết thúc và tắt loading của request khác. Đối với UI, nên **phát state gắn với request/query** qua `startWith`, `map` và `catchError`, thay vì để nhiều nhánh cạnh tranh ghi một biến boolean.

### `switchMap` với Promise không có cancellation

Nếu Observable con được tạo bằng `from(promise)`, unsubscribe vẫn ngăn kết quả cũ tới subscriber nhưng **không tự hủy Promise đang chạy**. Với Angular `HttpClient`, hủy subscription HTTP đang chạy sẽ yêu cầu abort request từ client. Dù request bị abort, tác vụ ghi phía máy chủ có thể đã được xử lý; không nên xem abort là bảo đảm hoàn tác.

Một lỗi đến từ một Promise đã bị loại bỏ không phải “lỗi của HTTP B”: subscription inner A đã bị hủy, nên nó không được phép cập nhật state của query B. Cần tách **lỗi thực** với **cancellation** để tránh hiện thông báo sai.

## 9. Angular hoàn chỉnh: pipeline tìm kiếm không chết sau một lỗi HTTP

Yêu cầu của component:

- Người dùng nhập từ khóa, trong đó chuỗi dưới hai ký tự trả về `idle`.
- Với query hợp lệ, phát `loading` ngay rồi đợi **250 ms** trước khi gọi API.
- Khi query mới đến, hủy timer/HTTP cũ **ngay lập tức**.
- Thành công phát `success`; HTTP lỗi phát `error`.
- Lần gõ sau lỗi vẫn tạo request mới.
- Template dùng Angular Signal để đọc trạng thái, subscription được dọn cùng component.

Giả định ứng dụng đã cấu hình `provideHttpClient()` và `GET /api/courses?q=...` trả mảng `Course[]`.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap, timer
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { status: 'idle'; courses: Course[] }
  | { status: 'loading'; courses: Course[] }
  | { status: 'success'; courses: Course[] }
  | { status: 'error'; courses: Course[]; message: string };

const initialState: SearchState = {
  status: 'idle',
  courses: []
};

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Tìm khóa học
      <input [formControl]="query" />
    </label>

    @if (state(); as current) {
      @switch (current.status) {
        @case ('idle') { <p>Nhập ít nhất hai ký tự.</p> }
        @case ('loading') { <p>Đang tìm kiếm...</p> }
        @case ('error') { <p role="alert">{{ current.message }}</p> }
        @case ('success') {
          @for (course of current.courses; track course.id) {
            <p>{{ course.title }}</p>
          } @empty {
            <p>Không có kết quả phù hợp.</p>
          }
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = new FormControl('', { nonNullable: true });

  readonly state$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(raw => raw.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>(initialState);
      }

      return timer(250).pipe(
        switchMap(() =>
          this.http.get<Course[]>('/api/courses', {
            params: { q: query }
          })
        ),
        map((courses): SearchState => ({
          status: 'success', courses
        })),
        catchError(() => of<SearchState>({
          status: 'error',
          courses: [],
          message: 'Không thể tìm kiếm khóa học.'
        })),
        startWith({
          status: 'loading',
          courses: []
        } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.state$, {
    initialValue: initialState
  });
}
```

### Giải thích từng ranh giới

1. `valueChanges` là luồng sự kiện ngoài; `startWith(this.query.value)` bổ sung giá trị ban đầu khi subscribe.
2. `map(trim)` và `distinctUntilChanged` chuẩn hóa và tránh gửi lại query đã chuẩn hóa giống nhau liên tiếp.
3. `switchMap` **ngoài** nhận **mọi query mới**, kể cả query ngắn, để hủy nhánh query cũ. Không đặt `filter(query.length >= 2)` trước nó, vì như vậy query ngắn sẽ không hủy HTTP đang chạy.
4. Nhánh query rỗng/ngắn phát `idle` tức thì. Nhánh query hợp lệ phát `loading` nhờ `startWith`, rồi `timer(250)` bắt đầu khoảng chờ.
5. Sau 250 ms không có query mới, `switchMap` trong timer tạo HTTP. Nếu người dùng gõ tiếp, `switchMap` ngoài hủy cả timer hoặc HTTP đang chạy.
6. `map` biến HTTP response thành `success`; `catchError` ở **trong nhánh được tạo bởi `switchMap` ngoài** biến lỗi thành `error` rồi inner complete, để `valueChanges` tiếp tục được lắng nghe.
7. `toSignal` subscribe trong injection context của component, cung cấp một giá trị hiện tại cho template và mặc định dọn subscription khi component bị hủy.

Đặt `catchError` ở bên trong nhánh `timer(250).pipe(...)` giúp bảo vệ cả HTTP và phần biến đổi trạng thái của nhánh. Nếu nguồn `valueChanges` bên ngoài xảy ra lỗi bất thường, catch này không nhận được; lỗi ở nguồn điều khiển cần được sửa ở chính nguồn hoặc ở một ranh giới có chủ đích.

### Dòng thời gian

| Thời điểm | Sự kiện | Trạng thái và vòng đời |
| --- | --- | --- |
| `t = 0 ms` | Gõ `"angular"` | Phát `loading`; timer A bắt đầu |
| `t = 250 ms` | Không có query mới | Subscribe HTTP A |
| `t = 300 ms` | HTTP A lỗi | Catch trong inner, phát `error`; **outer vẫn sống** |
| `t = 400 ms` | Gõ `"rxjs"` | Phát `loading`; timer B bắt đầu |
| `t = 650 ms` | Query B chưa đổi | Subscribe HTTP B |
| `t = 700 ms` | HTTP B thành công | Phát `success` với kết quả B |
| `t = 750 ms` | Xóa input | Phát `idle`; hủy nhánh hiện tại nếu còn chạy |

Các mốc thời gian là ví dụ định hướng; mạng có thể phản hồi ở những thời điểm khác nhau. Điều phải được đảm bảo bằng cấu trúc pipeline là **lỗi của A không ngăn B**, và **query mới hủy kết quả đã lỗi thời**.

## 10. NgRx Effects: đừng để lỗi một HTTP làm dừng luồng action

Trong NgRx, reducer là phép chuyển trạng thái đồng bộ, thuần; Effect quan sát `Actions` và xử lý công việc như HTTP rồi phát action kết quả. Nếu lỗi HTTP được catch ở **ngoài** `switchMap` và trả `of(searchFailed(...))`, subscription tới `Actions` có thể kết thúc sau action lỗi đó. Hiệu ứng sẽ không còn nghe action tìm kiếm tiếp theo qua subscription ấy.

Ví dụ có đầy đủ action creator và Effect:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

export const searchRequested = createAction(
  '[Courses Page] Search Requested',
  props<{ query: string }>()
);
export const searchSucceeded = createAction(
  '[Courses API] Search Succeeded',
  props<{ query: string; courses: Course[] }>()
);
export const searchFailed = createAction(
  '[Courses API] Search Failed',
  props<{ query: string; message: string }>()
);

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchRequested),
    switchMap(({ query }) =>
      this.http.get<Course[]>('/api/courses', {
        params: { q: query }
      }).pipe(
        map(courses => searchSucceeded({ query, courses })),
        catchError(() => of(searchFailed({
          query,
          message: 'Không thể tải danh sách khóa học.'
        })))
      )
    )
  ));
}
```

**Phạm vi lỗi:** `catchError` xử lý lỗi của HTTP hiện tại, phát `searchFailed` rồi hoàn tất inner. `Actions` ngoài tiếp tục được theo dõi, nên action `searchRequested` sau có thể khởi động một request mới.

NgRx có cơ chế xử lý lỗi Effect riêng tùy phiên bản/cấu hình và có thể thực hiện resubscribe. **Không nên dựa vào cơ chế khôi phục chung đó để thay cho việc bắt lỗi nghiệp vụ tại từng HTTP**: khi resubscribe một luồng action hot, các action đã phát trong khoảng gián đoạn có thể bị bỏ lỡ; state lỗi và khả năng thử lại cũng khó kiểm soát.

Nếu muốn trạng thái loading riêng, component có thể dispatch `searchRequested` và reducer chuyển sang `loading` ngay tại action đó, sau đó nhận `searchSucceeded/searchFailed`. Khi query được chuẩn hóa, lọc hoặc debounce trước khi dispatch, phải bảo đảm yêu cầu hủy request cũ vẫn được thực hiện khi query mới làm kết quả cũ không còn hợp lệ.

## 11. Kiểm thử bằng `TestScheduler`: nhìn thấy vòng đời

Kiểm thử dữ liệu fallback chưa đủ. Ta cần phát **một sự kiện sau khi lỗi đầu xảy ra**, đồng thời kiểm tra nguồn ngoài còn được subscribe hay không.

### 11.1. Catch bên trong: lỗi A, nhưng vẫn nhận B

```ts
import { catchError, of, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('catchError trong switchMap giữ luồng query hoạt động', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const queries$ = hot('-a----b---|', {
      a: 'bad',
      b: 'good'
    });

    const result$ = queries$.pipe(
      switchMap(query =>
        (query === 'bad'
          ? cold('--#', undefined, new Error('API lỗi'))
          : cold('--s|', { s: 'success' })
        ).pipe(
          catchError(() => of('error'))
        )
      )
    );

    expectObservable(result$).toBe('---e----s-|', {
      e: 'error',
      s: 'success'
    });
    expectSubscriptions(queries$.subscriptions).toBe('^---------!');
  });
});
```

Trong marble này:

- Query A đến ở frame 1; HTTP A lỗi sau hai frame, tại frame 3.
- Inner catch phát `error` tại frame 3 rồi inner A complete.
- Query B đến ở frame 6; HTTP B phát `success` tại frame 8.
- Nguồn ngoài complete ở frame 10. Subscription vào nguồn ngoài tồn tại tới lúc đó.

### 11.2. Catch bên ngoài: fallback rồi complete, không xử lý B

```ts
it('catchError ngoài switchMap kết thúc luồng sau lỗi đầu', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const queries$ = hot('-a----b---|', {
      a: 'bad',
      b: 'good'
    });

    const result$ = queries$.pipe(
      switchMap(query =>
        query === 'bad'
          ? cold('--#', undefined, new Error('API lỗi'))
          : cold('--s|', { s: 'success' })
      ),
      catchError(() => of('error'))
    );

    expectObservable(result$).toBe('---(e|)', { e: 'error' });
    expectSubscriptions(queries$.subscriptions).toBe('^--!');
  });
});
```

Ở frame 3, inner A lỗi, outer catch phát fallback và complete **cùng frame**. Nguồn query bị unsubscribe ở frame 3. Giá trị B tại frame 6 không thể tạo HTTP B, dù nguồn hot vẫn có thể phát cho người nghe khác.

**Chú ý:** `TestScheduler` điều khiển tốt timer và các Observable đã được mô phỏng bằng marble; Promise thật dùng microtask JavaScript nên cần chiến lược kiểm thử riêng nếu pipeline chuyển từ Promise bằng `from(promise)`.

## 12. Kiểm thử Angular `HttpTestingController`: lỗi lần một, thành công lần hai

Ví dụ này kiểm trực tiếp một pipeline `switchMap` và `HttpClient`, không phụ thuộc mạng thật. Bài test bảo đảm lỗi đầu được chuyển thành state, và query thứ hai **thực sự tạo HTTP mới**.

```ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Subject, catchError, map, of, switchMap } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type ApiState =
  | { status: 'success'; courses: Course[] }
  | { status: 'error'; message: string };

it('HTTP lỗi không làm mất query tiếp theo khi catch trong inner', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const http = TestBed.inject(HttpClient);
  const mock = TestBed.inject(HttpTestingController);
  const queries$ = new Subject<string>();
  const states: ApiState[] = [];

  const sub = queries$.pipe(
    switchMap(query =>
      http.get<Course[]>('/api/courses', {
        params: { q: query }
      }).pipe(
        map((courses): ApiState => ({
          status: 'success', courses
        })),
        catchError(() => of<ApiState>({
          status: 'error', message: 'Lỗi HTTP'
        }))
      )
    )
  ).subscribe(state => states.push(state));

  queries$.next('bad');
  const first = mock.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'bad'
  );
  first.flush({ message: 'Unavailable' }, {
    status: 503,
    statusText: 'Service Unavailable'
  });

  expect(states.map(state => state.status)).toEqual(['error']);
  expect(sub.closed).toBeFalse();

  queries$.next('good');
  const second = mock.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'good'
  );
  second.flush([{ id: '1', title: 'Angular nâng cao' }]);

  expect(states.map(state => state.status)).toEqual([
    'error', 'success'
  ]);

  sub.unsubscribe();
  mock.verify();
});
```

Thêm hai ca kiểm thử giá trị:

1. **Catch ngoài:** dùng `queries$.pipe(switchMap(httpGet), catchError(() => of(errorState)))`, flush lỗi rồi khẳng định `sub.closed === true`. Sau đó `queries$.next('good')` không tạo HTTP mới.
2. **Hủy request cũ:** nhận query A, giữ HTTP A đang chờ, nhận query B và khẳng định `requestA.cancelled === true`. Không phát state lỗi cho A chỉ vì A bị hủy; flush B thành công và nhận state success của B.

Kết hợp cả hai loại test sẽ phân biệt được **khôi phục sau error** với **ngừng quan tâm tác vụ bị hủy**.

## 13. Những sai lầm thường gặp

| Cách hiểu/cách viết | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Đặt `catchError` ngoài `switchMap` cho một form cần sống lâu | Fallback complete và subscription form kết thúc sau lỗi đầu | Catch trong Observable HTTP của từng query |
| “`catchError` làm nguồn lỗi tự chạy tiếp” | Nguồn cũ đã error, chỉ nguồn thay thế đang được subscribe | Xác định rõ Observable nào đang được thay thế |
| Trả `of([])` cho mọi HTTP lỗi | Không phân biệt lỗi và danh sách trống | Phát state `error` với thông báo phù hợp |
| Trả `EMPTY` nhưng UI đợi `next` để tắt loading | UI có thể mắc kẹt ở loading | Phát state terminal cho tác vụ hoặc thiết kế lại state machine |
| Chỉ catch HTTP nhưng `map` trước `switchMap` ném lỗi | Lỗi ở nguồn điều khiển vẫn làm pipeline error | Xác thực sớm và xử lý lỗi ở đúng ranh giới |
| Bắt lỗi ngoài `mergeMap` và mong request khác vẫn chạy | Một inner lỗi có thể ngắt toàn bộ các inner còn lại | Bắt lỗi của từng inner khi tác vụ độc lập |
| Bắt lỗi ngoài `concatMap` và mong hàng đợi tiếp tục | Hàng đợi có thể dừng sau lỗi đầu | Catch từng inner nếu nghiệp vụ cho phép tiếp tục |
| Dùng `retry` ở cuối toàn bộ luồng sự kiện | Có thể resubscribe nguồn ngoài, bỏ lỡ event hot hoặc lặp sai phạm vi | Retry trong nhánh request với giới hạn rõ ràng |
| Dùng `catchError` để đo việc hủy do `switchMap` | Unsubscribe bình thường không phải tín hiệu error | Dùng `finalize` để quan sát teardown |
| Dùng `finalize` của từng HTTP để ghi chung `loading = false` | Request A bị hủy có thể ảnh hưởng state của request B | Mô hình hóa trạng thái theo từng query/tác vụ |
| Nghĩ `switchMap` luôn abort Promise | Unsubscribe không tự hủy Promise gốc | Dùng `HttpClient` hoặc API nhận `AbortSignal` |
| Dựa vào resubscribe mặc định của NgRx để “sửa” Effect | Có thể bỏ lỡ action và khó giữ thông báo lỗi chính xác | Catch lỗi nghiệp vụ ngay trong inner Effect |

## 14. Bài tập tự luyện

### Bài 1 — Dự đoán lần phát sau lỗi

Cho `query$` phát `'a'` rồi `'b'`. Request `'a'` error; request `'b'` thành công. Hai pipeline sau khác nhau thế nào?

```ts
const first$ = query$.pipe(
  switchMap(q => request$(q)),
  catchError(() => of('ERROR'))
);

const second$ = query$.pipe(
  switchMap(q =>
    request$(q).pipe(catchError(() => of('ERROR')))
  )
);
```

Giả sử cả hai lần phát của nguồn là những sự kiện riêng biệt và `'b'` đến sau khi request `'a'` đã error. Pipeline nào còn nhận `'b'`?

### Bài 2 — Trạng thái error

Biến một luồng `Observable<Course[]>` thành `Observable<SearchState>` có ít nhất `success` và `error`. Tại sao `catchError(() => of([]))` có thể làm giảm chất lượng UX? Có cần `startWith(loading)` không?

### Bài 3 — Lỗi khi xử lý 3 tác vụ độc lập

Ba ID khóa học `a, b, c` được tải bằng `mergeMap`. B lỗi HTTP nhưng A và C độc lập. Hãy viết pipeline để nhận được kết quả thành công/lỗi cho **từng ID**, không hủy các request còn lại vì lỗi của B.

### Bài 4 — Retry đúng phạm vi

Người dùng nhập `angular`, HTTP trả 503; hệ thống muốn retry tối đa hai lần, mỗi lần cách 500 ms. Nếu người dùng sửa từ khóa thành `rxjs` giữa hai lần retry, điều gì nên xảy ra? Hãy chọn vị trí của `retry`, `catchError` và `switchMap`.

### Bài 5 — Marble test

Nguồn query: `-a----b---|`. Inner A: `--#`, inner B: `--s|`. Hãy viết marble đầu ra khi catch lỗi A bằng `of('error')`:

1. Catch bên trong `switchMap`.
2. Catch bên ngoài `switchMap`.

Cho biết ở trường hợp nào subscription vào nguồn query còn tới khi nguồn complete.

### Bài 6 — Phân biệt error và cancel

Người dùng nhập A, HTTP A đang chờ. Họ nhập B và `switchMap` hủy A. Vì sao không nên hiển thị “Lỗi tải A” chỉ vì `finalize` của A chạy? Nếu A dùng `from(Promise)`, điều gì có thể vẫn tiếp tục ở tác vụ gốc?

### Gợi ý tự đối chiếu

1. `first$` nhận fallback rồi complete, nên không nhận B; `second$` phục hồi từng inner nên có thể nhận B. Điều kiện là nguồn query chưa tự complete/error.
2. Dùng `map(data => ({ status: 'success', data }))` và `catchError(() => of({ status: 'error', message }))` trong nhánh HTTP. `startWith({ status: 'loading' })` phù hợp khi muốn UI thông báo ngay lúc tác vụ bắt đầu. `[]` không cho biết đó là dữ liệu trống hay lỗi mạng.
3. `mergeMap(id => http.get(...).pipe(map(...success...), catchError(() => of(...error...))))`, có thể giới hạn concurrency để quản lý tài nguyên.
4. `switchMap(query => http.get(...).pipe(retry({ count: 2, delay: 500 }), catchError(...)))`. Query B hủy cả HTTP A lẫn retry đang chờ, rồi khởi động request riêng của B.
5. Catch bên trong: `---e----s-|`; catch bên ngoài: `---(e|)`. Chỉ trường hợp trong duy trì subscription tới nguồn query cho tới `|` ở frame 10.
6. `finalize` chạy cả khi complete, error và unsubscribe; cancel không đồng nghĩa HTTP lỗi. `from(Promise)` có thể đã unsubscribe và bỏ kết quả nhưng Promise gốc vẫn đang chạy nếu không có API cancel.

## 15. Ghi nhớ để áp dụng

**`catchError` đặt ở đâu sẽ xác định phạm vi phục hồi lỗi.** Trong bài toán nhiều sự kiện phát ra tác vụ con, hãy thường xuyên bắt lỗi nghiệp vụ trong từng Observable con của `switchMap`, `mergeMap`, `concatMap` hoặc `exhaustMap`. Như vậy một request lỗi có thể kết thúc đúng nhánh của nó mà không làm mất subscription tới nguồn sự kiện.

Catch ngoài vẫn hữu ích khi muốn **dừng cả công việc**, ghi nhận lỗi ở ranh giới ứng dụng hoặc chuyển sang một nguồn thay thế có chủ đích. Để dùng đúng, hãy trả lời ba câu hỏi: **Nguồn nào có thể lỗi? Nguồn nào cần tiếp tục sau lỗi? Fallback sẽ phát gì và hoàn tất khi nào?** Cuối cùng, kiểm thử cả **giá trị sau lỗi** lẫn **sự kiện tiếp theo**.

## Tài liệu tham khảo

- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): bắt lỗi và thay Observable nguồn bằng Observable khác.
- [RxJS — Error handling](https://rxjs.dev/guide/error-handling): hợp đồng error và xử lý lỗi trong Observable.
- [RxJS — Higher-order Observables](https://rxjs.dev/guide/higher-order-observables): luồng ngoài, luồng trong và các chiến lược làm phẳng.
- [RxJS — retry](https://rxjs.dev/api/operators/retry) và [finalize](https://rxjs.dev/api/operators/finalize): retry và vòng đời teardown.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): dùng `TestScheduler` kiểm tra thời điểm phát/subscribe.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): HTTP Observable và hủy subscription.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, kết hợp Observable với Signals.
- [NgRx — Effects](https://ngrx.io/guide/effects): xử lý HTTP bất đồng bộ và phát action kết quả/lỗi.
