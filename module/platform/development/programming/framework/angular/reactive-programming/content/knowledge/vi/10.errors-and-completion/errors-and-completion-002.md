# catchError để khôi phục bằng giá trị hoặc nguồn thay thế

Một request HTTP có thể thất bại vì mất mạng, máy chủ trả lỗi hoặc dữ liệu không hợp lệ. Trong ứng dụng Angular, điều quan trọng không chỉ là **hiển thị lỗi** mà còn quyết định **luồng nào được phép tiếp tục**: một thao tác tải dữ liệu có thể dùng kết quả dự phòng, trong khi luồng sự kiện tìm kiếm phải tiếp tục nhận các từ khóa tiếp theo. Toán tử `catchError` của RxJS cho phép **thay một Observable đã lỗi bằng một Observable khác** để điều khiển cách pipeline tiếp diễn.

Bài thuộc chương **Lỗi và hoàn tất** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng đến tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử chuyển đổi trạng thái. Trong bài này, trọng tâm là hợp đồng lỗi của Observable, cách chọn **giá trị thay thế**, **nguồn thay thế** và **phạm vi bắt lỗi** sao cho UI vẫn đúng.

Sau khi học, bạn có thể:

1. Giải thích `catchError` xử lý thông báo `error` và đăng ký nguồn thay thế như thế nào.
2. Phân biệt `of(fallback)`, `EMPTY`, `throwError` và một Observable API/cache dự phòng.
3. Dự đoán thời điểm `next`, `error`, `complete` và teardown sau khi phục hồi.
4. Đặt `catchError` đúng vị trí trong `switchMap`, `forkJoin`, `combineLatest` và chuỗi xử lý Angular.
5. Thiết kế state lỗi có thể phục hồi và kiểm thử việc tải lại, hủy request cũ.

## 1. Lỗi là tín hiệu kết thúc của Observable

Observable có thể phát nhiều giá trị qua `next(value)`, rồi kết thúc bằng **một trong hai tín hiệu**: `complete()` hoặc `error(reason)`. Sau khi phát `error`, nguồn không thể tiếp tục gửi `next` hay `complete` cho cùng subscription.

```text
Thành công:  next(A) ── next(B) ── complete()
Thất bại:   next(A) ── error(E)
Không dừng:  next(A) ── next(B) ── ...
```

Một Observable HTTP thông thường của Angular `HttpClient` thường phát một phản hồi thành công rồi `complete`, hoặc gửi một lỗi qua kênh `error`. Nhưng lỗi của một request **không nhất thiết** có nghĩa màn hình phải ngừng nhận sự kiện từ người dùng.

Hợp đồng này giải thích vì sao không thể viết:

```ts
import { Observable } from 'rxjs';

const source$ = new Observable<number>(observer => {
  observer.next(1);
  observer.error(new Error('Hỏng nguồn'));
  observer.next(2);  // Không được chuyển đến observer đã kết thúc.
  observer.complete(); // Không còn được chuyển đến observer.
});
```

Để tiếp tục tạo giá trị sau lỗi, phải **thay nguồn bị lỗi** hoặc thiết lập một **subscription mới**, chứ không thể khiến chính subscription đã nhận `error` hoạt động trở lại.

## 2. Cơ chế của `catchError`: thay luồng, không xóa lịch sử lỗi

Cú pháp thường dùng:

```ts
import { catchError, of } from 'rxjs';

// source$ là Observable<T> đã có.
const recovered$ = source$.pipe(
  catchError(err => of(fallbackValue)),
);
```

`catchError` nhận một hàm xử lý lỗi (selector). Khi **nguồn phía trước** phát `error(err)`, operator gọi hàm này và dùng **ObservableInput trả về** làm nguồn thay thế. Giá trị từ nguồn thay thế được chuyển tiếp đến subscriber phía sau.

```mermaid
flowchart LR
    A["Nguồn A"] -->|"next(1)"| C["catchError"]
    A -->|"error(E)"| C
    C -->|"gọi selector(E)"| B["Nguồn B dự phòng"]
    B -->|"next(fallback), complete"| C
    C -->|"next(1), next(fallback), complete"| S["Subscriber"]
```

Quy trình:

1. Đăng ký vào Observable đầu vào.
2. Khi nguồn phát `next`, `catchError` chuyển tiếp giá trị như bình thường.
3. Nếu nguồn phát `complete`, `catchError` chuyển tiếp `complete`; **selector không chạy**.
4. Nếu nguồn phát `error`, RxJS tháo đăng ký/teardown nguồn lỗi, gọi selector để lấy nguồn thay thế và đăng ký nguồn thay thế.
5. Luồng kết quả tiếp tục theo thông báo của nguồn thay thế: có thể phát giá trị rồi hoàn thành, tiếp tục vô hạn hoặc lỗi tiếp.

Điểm quan trọng: **`catchError` không tự làm cho Observable gốc chạy tiếp từ chỗ đã lỗi.** Nó thay đường đi sau lỗi bằng một Observable mới.

### Ví dụ đầu tiên: giá trị dự phòng

```ts
import { catchError, concat, of, throwError } from 'rxjs';

const source$ = concat(
  of(10, 20),
  throwError(() => new Error('Hỏng dữ liệu')),
);

source$.pipe(
  catchError((err: Error) => {
    console.log('Đã bắt lỗi:', err.message);
    return of(0);
  }),
).subscribe({
  next: value => console.log('next:', value),
  error: err => console.log('error:', err),
  complete: () => console.log('complete'),
});
```

Kết quả:

```text
next: 10
next: 20
Đã bắt lỗi: Hỏng dữ liệu
next: 0
complete
```

Các giá trị `10`, `20` đã phát **không bị thu hồi**. Khi có lỗi, `of(0)` phát giá trị `0` rồi hoàn thành; subscriber cuối nhận `complete`, **không nhận callback `error`**. Đây là ví dụ phục hồi thành công vì nguồn thay thế thực sự cung cấp một giá trị hợp lệ theo hợp đồng của ứng dụng.

## 3. Phục hồi bằng `of(value)`: phải bảo toàn ý nghĩa nghiệp vụ

`of(value)` tạo Observable phát **một giá trị** rồi `complete`. Đây là cách đơn giản nhất để chuyển lỗi thành **một kết quả dự phòng**.

```ts
import { catchError, of, throwError } from 'rxjs';

const courses$ = throwError(() => new Error('API thất bại')).pipe(
  catchError(() => of(['Angular cơ bản'])),
);

courses$.subscribe({
  next: courses => console.log('Khóa học:', courses),
  complete: () => console.log('Hoàn tất lượt tải'),
});

// Khóa học: ['Angular cơ bản']
// Hoàn tất lượt tải
```

Tuy nhiên, **có thể trả fallback không có nghĩa fallback nào cũng đúng**. Ví dụ, nếu API thất bại mà trả `of([])`, người dùng có thể hiểu nhầm “không có khóa học” trong khi thực tế “chưa tải được khóa học”.

### Tách dữ liệu rỗng khỏi lỗi

Ưu tiên một kiểu kết quả có tag khi UI cần phân biệt nguyên nhân:

```ts
import { catchError, map, of } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type LoadResult =
  | { readonly kind: 'success'; readonly courses: readonly Course[] }
  | { readonly kind: 'failure'; readonly message: string };

// api.loadCourses(): Observable<readonly Course[]>
const result$ = api.loadCourses().pipe(
  map((courses): LoadResult => ({
    kind: 'success',
    courses,
  })),
  catchError(() => of<LoadResult>({
    kind: 'failure',
    message: 'Không tải được khóa học',
  })),
);
```

Hai tình huống dẫn đến kết quả khác nhau:

| Tình huống | Kết quả đúng nghĩa |
| --- | --- |
| HTTP thành công, server trả `[]` | `{ kind: 'success', courses: [] }` |
| HTTP không tải được | `{ kind: 'failure', message: 'Không tải được khóa học' }` |

Cả hai đều là **giá trị qua `next`** ở đầu ra `result$`, nên UI có thể lưu thành Signal/state và hiển thị đúng. Với trường hợp thất bại, mã không nên tiếp tục giả vờ có dữ liệu thành công.

### `of(undefined)`, `of(null)` và `of([])` đều có phát `next`

```ts
import { EMPTY, of } from 'rxjs';

of(undefined).subscribe({
  next: value => console.log('next undefined:', value),
  complete: () => console.log('of hoàn thành'),
});

EMPTY.subscribe({
  next: value => console.log('Không chạy:', value),
  complete: () => console.log('EMPTY hoàn thành'),
});
```

`of(undefined)` phát một giá trị `undefined` rồi hoàn thành. `EMPTY` **không phát giá trị** mà chỉ hoàn thành. Phân biệt này ảnh hưởng trực tiếp đến những nơi mong đợi `next` để cập nhật UI hoặc đến các operator như `forkJoin`.

## 4. So sánh fallback bằng `of`, `EMPTY`, `throwError` và `NEVER`

Hàm selector của `catchError` phải trả về một nguồn thay thế hợp lệ. Nguồn đó quyết định chuỗi kết quả sau lỗi:

| Selector | Subscriber phía sau nhận gì sau lỗi nguồn gốc? | Ý nghĩa |
| --- | --- | --- |
| `catchError(() => of(value))` | `next(value)` rồi `complete` | Phục hồi bằng dữ liệu dự phòng |
| `catchError(() => EMPTY)` | `complete` ngay, **không có `next` mới** | Bỏ qua lỗi và kết thúc nhánh |
| `catchError(err => throwError(() => err))` | `error(err)` | Giữ đường lỗi, không phục hồi |
| `catchError(() => NEVER)` | Không có thông báo tiếp theo và không tự hoàn thành | Nhánh im lặng vô hạn; có nguy cơ treo |
| `catchError(() => backup$)` | Thông báo do `backup$` phát | Chuyển sang nguồn dự phòng thực sự |

Ví dụ so sánh:

```ts
import { EMPTY, NEVER, catchError, of, throwError } from 'rxjs';

const failing$ = throwError(() => new Error('API lỗi'));

failing$.pipe(
  catchError(() => of('Dữ liệu cache')),
).subscribe({
  next: value => console.log('of:', value),
  complete: () => console.log('of: complete'),
});

failing$.pipe(
  catchError(() => EMPTY),
).subscribe({
  next: value => console.log('EMPTY next:', value),
  complete: () => console.log('EMPTY: complete'),
});

failing$.pipe(
  catchError(err => throwError(() => err)),
).subscribe({
  error: err => console.log('throwError:', err.message),
});

const hanging = failing$.pipe(
  catchError(() => NEVER),
).subscribe({
  complete: () => console.log('NEVER complete'),
});
hanging.unsubscribe();
```

Dòng cuối cùng không tạo callback `complete` vì `unsubscribe()` chỉ hủy đăng ký, không phải tín hiệu `complete` của nguồn.

### Khi nào `EMPTY` hợp lý?

`EMPTY` phù hợp nếu **nhánh đó thực sự là công việc tùy chọn** và caller không cần giá trị thay thế. Ví dụ một tác vụ prefetch không thiết yếu có thể bỏ qua khi mạng lỗi:

```ts
import { catchError, EMPTY } from 'rxjs';

// api.prefetchSuggestions() được dùng để làm nóng cache, không trả UI.
const prefetch$ = api.prefetchSuggestions().pipe(
  catchError(() => EMPTY),
);
```

Nếu caller cần phân biệt **“prefetch thành công”** với **“đã bỏ qua do lỗi”**, `EMPTY` không thể tự biểu thị điều đó; hãy dùng kiểu trạng thái riêng.

Không chọn `NEVER` để “giữ loading cho tới khi mạng quay lại”: `NEVER` không có cơ chế nhận lại dữ liệu trong tương lai, và các chuỗi chờ `complete` có thể mắc kẹt vô hạn.

## 5. Phục hồi bằng Observable khác: cache, endpoint dự phòng, dữ liệu offline

Selector không bị giới hạn ở `of(...)`. Nó có thể trả về một Observable HTTP dự phòng, một Observable đọc cache hoặc bất kỳ nguồn nào phù hợp với kiểu dữ liệu cần dùng.

Giả sử ứng dụng tìm khóa học từ API chính, nhưng nếu API chính lỗi thì thử một endpoint dự phòng **có cùng hợp đồng dữ liệu và cùng bộ lọc**:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Course[]> {
    return this.http.get<readonly Course[]>('/api/courses', {
      params: { q: query },
    }).pipe(
      catchError(() =>
        this.http.get<readonly Course[]>('/api/courses-backup', {
          params: { q: query },
        }),
      ),
    );
  }
}
```

Trình tự khi API chính lỗi:

```text
subscribe
   │
   ├─ đăng ký /api/courses
   │                  └─ error
   ├─ catchError chọn nguồn /api/courses-backup
   │                  └─ next(courses) → complete
   └─ subscriber thấy next(courses) → complete
```

Với Angular `HttpClient`, mỗi Observable HTTP thông thường là **cold**: request dự phòng chưa được gửi chỉ vì bạn đã định nghĩa `catchError`; nó chỉ được đăng ký khi API chính báo lỗi. Đây là lựa chọn **failover**, không phải gọi cả hai API song song.

**Giả định cần kiểm tra:** endpoint dự phòng phải trả cấu trúc dữ liệu, quyền truy cập và semantics của bộ lọc tương thích. Nếu endpoint dự phòng chứa dữ liệu cũ hoặc khác phạm vi, UI nên có trạng thái `stale`/`fromCache` để người dùng biết dữ liệu không phải phản hồi chính mới nhất.

### Nếu nguồn dự phòng cũng lỗi?

Một lỗi từ Observable được trả về bởi `catchError` vẫn có thể đi đến subscriber. `catchError` ở ngoài **không tự bắt lần nữa lỗi do chính nguồn thay thế của nó phát**. Muốn đặt chính sách cuối cùng, thêm handler phù hợp:

```ts
import { catchError, of } from 'rxjs';

// primary$ và backup$ cùng có kiểu Observable<readonly Course[]>.
const withFallback$ = primary$.pipe(
  catchError(() => backup$),
  catchError(() => of([] as readonly Course[])),
);
```

Handler thứ hai chỉ chạy nếu cả đường chính và đường thay thế chưa tạo được kết quả hợp lệ và chuỗi phát lỗi. Nhưng `of([])` vẫn có nguy cơ **che lỗi bằng dữ liệu rỗng**. Một phương án rõ hơn là chuyển kết quả cuối thành tag `failure`, kèm thông điệp và nguồn sử dụng. Không nên tiết lộ chi tiết lỗi nhạy cảm từ backend trong thông báo UI.

### Dùng `defer` khi nguồn dự phòng phải được tạo đúng lúc

Nếu việc tạo dự phòng có side effect hoặc cần đọc trạng thái cache **tại thời điểm xảy ra lỗi**, dùng `defer`:

```ts
import { catchError, defer, from } from 'rxjs';

// cache.readCourses() trả Promise<readonly Course[]>.
const recovered$ = primary$.pipe(
  catchError(() =>
    defer(() => from(cache.readCourses())),
  ),
);
```

`defer` gọi hàm được cung cấp khi nguồn dự phòng được đăng ký, thay vì gọi thao tác cache từ trước. Nếu Promise bị reject, lỗi đó đi qua kênh `error`. Hủy RxJS subscription khỏi `from(Promise)` **không thể bảo đảm hủy công việc Promise đang chạy**; nó chỉ ngừng chuyển kết quả cho subscriber đã hủy. Với các nguồn có cơ chế cancellation thật (như HTTP/AbortController), cần quản lý teardown tương ứng.

## 6. Đặt `catchError` trong hay ngoài `switchMap`?

Đây là khác biệt quan trọng khi xử lý input lâu dài trong Angular. `switchMap` nhận nhiều truy vấn từ người dùng, với mỗi truy vấn tạo một Observable HTTP. Mục tiêu thông thường là:

- Request A có thể lỗi nhưng **truy vấn B vẫn được xử lý**.
- Nếu B đến khi A còn chạy, `switchMap` **hủy subscription của A**, không cho kết quả cũ ghi đè state mới.
- Màn hình bị hủy thì mọi subscription đang hoạt động đều được dọn.

### Đặt `catchError` **bên trong** request: giữ nguồn sự kiện sống

```ts
import { Subject, catchError, of, switchMap } from 'rxjs';

const queries$ = new Subject<string>();

// api.search(query): Observable<readonly string[]>
const results$ = queries$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      catchError(() => of([] as readonly string[])),
    ),
  ),
);

const subscription = results$.subscribe({
  next: values => console.log('Kết quả:', values),
  error: err => console.error('Lỗi chưa xử lý:', err),
});

queries$.next('angular'); // Giả sử API lỗi: subscriber nhận [].
queries$.next('rxjs');    // Vẫn có thể tiếp tục tạo request mới.
subscription.unsubscribe();
```

`catchError` ở đây chỉ thay **nhánh request đang lỗi**. Sau khi nhánh được thay bằng `of([])` và hoàn thành, **`queries$` bên ngoài vẫn mở**, đợi các truy vấn tiếp theo.

> Đoạn này minh họa phạm vi xử lý lỗi. Trong UI thật, nên dùng giá trị có tag `success/failure` thay vì trả `[]` cho mọi lỗi.

### Đặt `catchError` **bên ngoài** `switchMap`: có thể làm ngừng lắng nghe

```ts
const results$ = queries$.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of([] as readonly string[])),
);
```

Nếu bất kỳ request nào lỗi, operator ngoài thay **toàn bộ pipeline** bằng `of([])`. Observable kết quả phát `[]` rồi `complete`; subscriber này **không còn lắng nghe các lần `queries$.next(...)` sau đó**.

Hai cách trên nhìn giống nhau nhưng **khác về vòng đời**:

| Vị trí handler | Khi request A lỗi | Truy vấn B xuất hiện sau lỗi |
| --- | --- | --- |
| `switchMap(q => api(q).pipe(catchError(...)))` | Inner A phục hồi | Được xử lý |
| `switchMap(q => api(q)), catchError(...)` | Toàn pipeline được thay thế | Không được xử lý bởi subscription đã kết thúc |

Nếu nghiệp vụ yêu cầu **một lỗi phải dừng hẳn phiên làm việc**, bắt lỗi ở ngoài có thể là lựa chọn có chủ đích. Nhưng với các luồng tìm kiếm, filter, auto-refresh hay thao tác người dùng dài hạn, thường cần xử lý **trong từng tác vụ**.

### `switchMap` không biến một lỗi thành cancellation

Nếu A đã lỗi và handler được gọi, đó là **error của request A**. Nếu B đến trước khi A phát lỗi, `switchMap` hủy A; lỗi đến quá muộn của nguồn bị hủy không còn được chuyển đến subscriber. **`unsubscribe` không tự phát callback `complete` hay `error`.** Vì vậy không dùng các callback đó làm cách duy nhất để reset trạng thái UI cho một request đã bị hủy.

## 7. Lỗi trong luồng kết hợp: `forkJoin`, `combineLatest`, `merge`

Khi dùng nhiều nguồn, cần trả lời câu hỏi: **một nguồn lỗi có làm hỏng cả tổ hợp không, hay có thể thay riêng nguồn đó?**

### 7.1. `forkJoin`: fallback từng nhánh trước khi ghép

`forkJoin` chờ mọi nguồn **phát ít nhất một giá trị rồi hoàn thành**, sau đó trả một bộ kết quả cuối. Nếu một nguồn lỗi mà không được xử lý, tổ hợp lỗi và hủy các subscription còn hoạt động.

```ts
import { catchError, forkJoin, of } from 'rxjs';

// courses$ trả Observable<readonly Course[]>.
// preferences$ trả Observable<UserPreferences>.
const pageData$ = forkJoin({
  courses: courses$, // Bắt buộc; nếu lỗi thì toàn tổ hợp lỗi.
  preferences: preferences$.pipe(
    catchError(() => of({ theme: 'light' as const })),
  ),
});
```

Chỉ nhánh `preferences` có fallback vì UI có thể dùng theme mặc định. Nếu `courses` là dữ liệu bắt buộc, không nên biến lỗi của nó thành thành công rỗng.

So sánh bắt lỗi **ngoài**:

```ts
const pageData$ = forkJoin({
  courses: courses$,
  preferences: preferences$,
}).pipe(
  catchError(() => of({
    courses: [] as readonly Course[],
    preferences: { theme: 'light' as const },
  })),
);
```

Cách này thay **toàn bộ kết quả ghép** khi bất kỳ nguồn nào lỗi, nên có thể bỏ mất dữ liệu đã tải thành công của nguồn còn lại. Nó vẫn hợp lệ nếu nghiệp vụ định nghĩa “thiếu bất kỳ nguồn nào thì hiển thị nguyên một màn hình dự phòng”.

Một lưu ý: `catchError(() => EMPTY)` ở một nhánh của `forkJoin` không cấp giá trị dự phòng. Nếu nhánh đó hoàn thành mà **không có `next`**, `forkJoin` có thể `complete` **mà không phát tuple**.

### 7.2. `combineLatest`: nguồn dự phòng và vòng đời dài hạn

`combineLatest` chỉ bắt đầu phát khi **mọi nguồn** đã phát ít nhất một giá trị, rồi phát khi bất kỳ nguồn nào thay đổi. Nếu một nguồn lỗi, mặc định kết quả lỗi. Nếu thay nguồn lỗi bằng `of(fallback)`, nguồn thay thế phát một giá trị rồi hoàn thành; `combineLatest` vẫn có thể **giữ giá trị fallback cuối cùng** để phối hợp với các nguồn còn hoạt động.

```ts
import { catchError, combineLatest, of } from 'rxjs';

// filter$ là Observable của bộ lọc dài hạn.
// permissions$ là Observable quyền truy cập có thể lỗi.
const viewModel$ = combineLatest({
  filter: filter$,
  permissions: permissions$.pipe(
    catchError(() => of({ canEdit: false })),
  ),
});
```

Khi quyền truy cập không tải được, fallback `canEdit: false` là chính sách **từ chối theo mặc định**, miễn là nghiệp vụ chấp nhận. `combineLatest` vẫn có thể cập nhật tổ hợp khi bộ lọc thay đổi. Nhưng nguồn quyền đã lỗi **không tự kết nối lại** sau khi dùng `of(...)`; việc khôi phục quyền sau này cần thiết kế luồng làm mới hoặc retry riêng.

### 7.3. `merge`: một nguồn lỗi có thể kết thúc toàn bộ

`merge(a$, b$)` chuyển tiếp giá trị từ cả hai nguồn. Nếu A lỗi và không có handler, kết quả `merge` lỗi và dọn đăng ký với B. Nếu A là nguồn không thiết yếu, bọc riêng A với `catchError(() => EMPTY)` có thể cho phép B tiếp tục phát. Tuy nhiên, hành vi đó cũng **ẩn lỗi A**; hãy log hoặc phát một state lỗi nếu người dùng cần biết A đã thất bại.

Nguyên tắc tổng quát: đặt `catchError` **càng gần ranh giới tác vụ có chính sách dự phòng rõ ràng càng tốt**. Đừng dùng một handler ở cuối tất cả pipeline để âm thầm che mọi lỗi khác loại.

## 8. Ví dụ Angular đầy đủ: lỗi API thành trạng thái, luồng tìm kiếm vẫn sống

Ví dụ dưới minh họa Reactive Forms, RxJS, Signals và quản lý vòng đời trong một component. Mục tiêu: ô tìm kiếm có thể nhận nhiều lần nhập; request cũ bị hủy khi có từ khóa mới; lỗi API được chuyển thành state `error` thay vì giết luồng `valueChanges`.

Endpoint `/api/courses` là minh họa; ứng dụng phải cấu hình `provideHttpClient()`.

```ts
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError, concat, distinctUntilChanged,
  map, of, startWith, switchMap,
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type SearchState =
  | { readonly status: 'idle'; readonly courses: readonly Course[]; readonly message: null }
  | { readonly status: 'loading'; readonly courses: readonly Course[]; readonly message: null }
  | { readonly status: 'loaded'; readonly courses: readonly Course[]; readonly message: null }
  | { readonly status: 'error'; readonly courses: readonly Course[]; readonly message: string };

@Component({
  selector: 'app-search-courses',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="query">Từ khóa</label>
    <input id="query" [formControl]="keyword" />

    @if (state().status === 'loading') {
      <p>Đang tải...</p>
    }
    @if (state().message; as errorMessage) {
      <p role="alert">{{ errorMessage }}</p>
    }
    <p>Số kết quả: {{ total() }}</p>
    <ul>
      @for (course of state().courses; track course.id) {
        <li>{{ course.title }}</li>
      }
    </ul>
  `,
})
export class SearchCoursesComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly keyword = new FormControl('', { nonNullable: true });
  readonly state = signal<SearchState>({
    status: 'idle',
    courses: [],
    message: null,
  });
  readonly total = computed(() => this.state().courses.length);

  constructor() {
    this.keyword.valueChanges.pipe(
      startWith(this.keyword.value),
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (query === '') {
          return of<SearchState>({
            status: 'idle',
            courses: [],
            message: null,
          });
        }

        return concat(
          of<SearchState>({
            status: 'loading',
            courses: [],
            message: null,
          }),
          this.http.get<readonly Course[]>('/api/courses', {
            params: { q: query },
          }).pipe(
            map((courses): SearchState => ({
              status: 'loaded',
              courses,
              message: null,
            })),
            // Bắt lỗi trong request con; không đóng luồng input.
            catchError((err: unknown) => {
              const message =
                err instanceof HttpErrorResponse && err.status === 0
                  ? 'Không thể kết nối máy chủ'
                  : 'Không tải được khóa học';
              return of<SearchState>({
                status: 'error',
                courses: [],
                message,
              });
            }),
          ),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(nextState => this.state.set(nextState));
  }
}
```

Diễn biến cần hiểu:

1. `startWith` tạo giá trị đầu cho luồng `valueChanges`, kể cả khi người dùng chưa nhập gì.
2. Query trống phát **một state `idle` qua `next`**; không dùng `EMPTY` vì UI cần xóa kết quả trước đó.
3. Query mới vào `switchMap` làm hủy nhánh trước; request cũ (nếu còn hoạt động) bị tháo đăng ký.
4. Nhánh mới phát state `loading`, sau đó đăng ký HTTP. Khi thành công, phát state `loaded`.
5. Khi request lỗi, `catchError` đổi lỗi thành **state `error` hợp lệ**, rồi inner Observable hoàn thành. `valueChanges` vẫn mở cho những lần nhập tiếp theo.
6. `takeUntilDestroyed` ở sau `switchMap` hủy toàn pipeline theo vòng đời component, bao gồm HTTP đang chạy. Hủy request phía client không bảo đảm máy chủ hoàn tác mọi xử lý đã bắt đầu.

`computed` được dùng cho số kết quả vì đây là giá trị **dẫn xuất đồng bộ** từ Signal `state`. Không cần một subscription khác để cập nhật một biến đếm độc lập.

### Vì sao không nên gọi `subject.error(err)` trên bus tìm kiếm?

Trong một thiết kế dùng `Subject<string>` để phát từ khóa, `subject.error(err)` sẽ kết thúc **chính Subject đó**: các subscriber hiện tại nhận `error`, người đăng ký sau cũng nhận lỗi kết thúc. Lỗi một HTTP request nên được xử lý ở **nhánh request**, không chuyển thành terminal error của bus sự kiện dài hạn. Trong hệ thống NgRx, hiệu ứng tải dữ liệu có thể chuyển lỗi thành action `loadFailure`; reducer lưu state lỗi, còn stream action của Store vẫn tiếp tục hoạt động.

## 9. `catchError`, `finalize`, `retry` và cancellation phối hợp ra sao?

### 9.1. `finalize` không có nghĩa là thành công

`finalize(callback)` chạy khi một subscription được dọn vì **complete, error hoặc unsubscribe**. Vị trí `finalize` quyết định nó gắn với **nguồn lỗi** hay **kết quả sau phục hồi**.

```ts
import { catchError, finalize, of, throwError } from 'rxjs';

throwError(() => new Error('API hỏng')).pipe(
  finalize(() => console.log('Đã dọn nguồn gốc')),
  catchError(() => of('fallback')),
  finalize(() => console.log('Đã dọn toàn chuỗi')),
).subscribe({
  next: value => console.log('next:', value),
  complete: () => console.log('complete'),
});
```

Nguồn gốc lỗi và được dọn; kết quả được thay bằng `of('fallback')` và hoàn thành; `finalize` ở cuối cũng chạy. Đừng dùng `finalize` như bằng chứng request thành công. Nếu cần lưu trạng thái kết thúc, hãy phát một giá trị `success/failure` rõ ràng hoặc xử lý callback thích hợp.

### 9.2. Hủy đăng ký không phải lỗi

```ts
import { Subject, finalize, switchMap } from 'rxjs';

const query$ = new Subject<string>();

const subscription = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      finalize(() => console.log('Đã dọn request:', query)),
    ),
  ),
).subscribe({
  next: courses => console.log(courses),
});

query$.next('a');
query$.next('an'); // Hủy subscription của request 'a'.
subscription.unsubscribe(); // Hủy cả luồng còn đang hoạt động.
```

Nếu request `a` bị hủy trước khi phát lỗi, callback `catchError` trên request đó **không chạy chỉ vì bị hủy**. `finalize` có thể chạy vì subscription được dọn. Hủy không tự tạo `next`, `error` hay `complete`.

### 9.3. Thử lại khác với dùng fallback

`retry({ count: 2 })` cho phép đăng ký lại nguồn khi nó báo lỗi, tối đa hai lần thử lại **sau lần đầu**. `catchError` cung cấp chính sách nếu các lần thử vẫn thất bại:

```ts
import { catchError, of, retry } from 'rxjs';

// httpRequest$ là Observable HTTP lạnh, đăng ký lại sẽ thử request.
const resilient$ = httpRequest$.pipe(
  retry({ count: 2 }),
  catchError(() => of({ status: 'failed' as const })),
);
```

Chỉ retry lỗi có khả năng tạm thời và trong giới hạn phù hợp. Với HTTP không idempotent (ví dụ tạo đơn hàng), việc tự động retry có thể tạo tác dụng phụ lặp lại, nên phải xét hợp đồng API/idempotency key. Cần cân nhắc delay/backoff khi retry để tránh tạo tải dồn lên máy chủ.

`catchError((err, caught) => caught)` về cơ bản có thể đăng ký lại pipeline từ đầu, nhưng với nguồn liên tục lỗi ngay, nó dễ tạo vòng retry vô hạn và có thể dẫn tới lặp quá mức. Đa số bài toán nên dùng `retry` với giới hạn rõ ràng và `catchError` cho chính sách cuối.

### 9.4. `catchError` không xử lý mọi loại “không có dữ liệu”

`catchError` chỉ chạy khi phía trước thực sự phát **`error`**. Nó **không được gọi** cho:

- `EMPTY`: nguồn `complete` mà không có `next`.
- `NEVER`: nguồn im lặng vô hạn và không `error`.
- `of([])`: nguồn phát một danh sách rỗng thành công.
- Một HTTP trả `200 OK` với nội dung `{ error: '...' }` như dữ liệu thông thường, nếu code chưa chuyển nội dung đó thành lỗi.

Nếu nghiệp vụ coi response không hợp lệ là lỗi, hãy validate/biến đổi giá trị trước rồi phát lỗi theo cơ chế phù hợp, hoặc mô hình hóa một state thất bại có tag. Với nguồn chờ quá lâu, dùng `timeout` để **tạo tín hiệu lỗi** theo deadline rồi `catchError` mới có thể xử lý.

## 10. Kiểm thử phục hồi lỗi bằng `TestScheduler`

Các kiểm thử cần xác nhận không chỉ **giá trị cuối**, mà còn **thứ tự thông báo**, `complete/error` và khả năng tiếp tục xử lý sự kiện sau một request thất bại.

### 10.1. Giá trị fallback và kết thúc

Đoạn dưới dùng `TestScheduler` cùng cú pháp assertion có trong Jasmine/Jest:

```ts
import { catchError, of } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  // a ở frame 1; lỗi ở frame 3.
  const source$ = cold('-a-#', { a: 1 }, new Error('API lỗi'));

  const recovered$ = source$.pipe(
    catchError(() => of(0)),
  );

  // Tại frame lỗi, fallback phát 0 rồi complete cùng frame.
  expectObservable(recovered$).toBe('-a-(b|)', {
    a: 1,
    b: 0,
  });
});
```

`-` biểu diễn thời gian ảo, ký hiệu `#` là `error`, `|` là `complete` và `(b|)` nghĩa là `next(b)` rồi `complete` cùng frame. Giá trị `a` đã phát trước lỗi vẫn có mặt trong đầu ra.

### 10.2. Nguồn dự phòng cũng lỗi

```ts
import { catchError } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  const primary$ = cold('--#', {}, 'primary-error');
  const backup$ = cold('-#', {}, 'backup-error');

  const recovered$ = primary$.pipe(
    catchError(() => backup$),
  );

  // Primary lỗi frame 2; backup đăng ký lúc đó, lỗi thêm 1 frame.
  expectObservable(recovered$).toBe('---#', {}, 'backup-error');
});
```

Kiểm thử này chứng minh `catchError` **không biến mọi chuỗi lỗi thành thành công**. Nếu nguồn thay thế lỗi, observer vẫn nhận lỗi từ nguồn thay thế.

### 10.3. Handler trong `switchMap` vẫn nhận sự kiện mới

```ts
import { catchError, of, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ hot, cold, expectObservable }) => {
  const queries$ = hot('-a---b----|', { a: 'bad', b: 'good' });

  const result$ = queries$.pipe(
    switchMap(query =>
      (query === 'bad'
        ? cold('--#', {}, new Error('Request lỗi'))
        : cold('--s|', { s: 'ok' })
      ).pipe(
        catchError(() => of('fallback')),
      ),
    ),
  );

  // bad lỗi ở frame 3 và được thay bằng fallback;
  // good phát ok ở frame 7, sau đó outer kết thúc frame 10.
  expectObservable(result$).toBe('---f---s--|', {
    f: 'fallback',
    s: 'ok',
  });
});
```

Nếu dời `catchError` ra **ngoài `switchMap`**, một lần request lỗi sẽ khiến `result$` được thay thế bằng `of('fallback')` và hoàn thành; sự kiện `b` xuất hiện sau lỗi không còn được xử lý trong cùng subscription.

### 10.4. Kiểm thử khi request bị hủy

Một kiểm thử bổ sung nên phát từ khóa B **trước khi request A phát lỗi**, rồi xác nhận lỗi A không đi tới output của pipeline đang hoạt động, `switchMap` đã hủy subscription A và B vẫn có kết quả. Dùng `expectSubscriptions` với `TestScheduler` để xác nhận thời điểm hủy chính xác. Trong Angular, `HttpTestingController` cho phép mô phỏng phản hồi/lỗi HTTP và kiểm tra request được đánh dấu `cancelled` khi bị unsubscribe.

## 11. Bảng quyết định và những sai lầm thường gặp

| Nhu cầu hoặc sai lầm | Tác động | Hướng xử lý |
| --- | --- | --- |
| API lỗi nhưng có cache đáng tin | Cần vẫn hiển thị dữ liệu, có thể là dữ liệu cũ | `catchError(() => cache$)`, kèm tag `fromCache/stale` nếu cần |
| Một nguồn trong `forkJoin` là tùy chọn | Lỗi nhánh phụ không nên làm hỏng cả trang | Bắt lỗi **tại nhánh phụ**, trả giá trị dự phòng hợp lệ |
| `catchError(() => of([]))` cho mọi lỗi | Lỗi mạng bị nhầm với danh sách rỗng | Trả state phân biệt `success/failure` |
| `catchError(() => EMPTY)` cho luồng cần `next` | Không có giá trị mới; UI có thể giữ state cũ | Trả `of(state)` hoặc chủ động quản lý complete |
| `catchError` bên ngoài luồng input dài hạn | Request lỗi làm chuỗi sự kiện hoàn thành | Đặt ở inner request của `switchMap` |
| `catchError` cho nguồn không phát và không lỗi | Handler không bao giờ chạy | Dùng `timeout` nếu có deadline nghiệp vụ |
| Fallback API lỗi lần nữa | Lỗi vẫn có thể đi ra subscriber | Thêm handler ở tầng kế tiếp hoặc biểu diễn thất bại |
| Dùng `retry` vô hạn | Có thể tạo nhiều request và tải hệ thống | Giới hạn số lần, backoff, xét tính idempotent |
| Nhầm `unsubscribe` với `error` | Xử lý nhầm lỗi cho thao tác bị hủy | Dùng teardown/`finalize`; phân biệt cancellation |
| Gọi `Subject.error()` cho một lỗi request | Kết thúc cả bus sự kiện chia sẻ | Bắt lỗi ở nhánh request và phát failure qua `next` |
| Bỏ qua kiểu lỗi | UI hiển thị thông tin kỹ thuật hoặc sai nguyên nhân | Ánh xạ `HttpErrorResponse`, `TimeoutError` sang thông báo an toàn |
| Chỉ kiểm tra một giá trị fallback | Không biết pipeline còn nhận sự kiện mới không | Kiểm thử cả chuỗi và subscription/cancellation |

**Ba câu hỏi trước khi viết `catchError`:** (1) Lỗi này thuộc **tác vụ nào**? (2) Dữ liệu dự phòng nào **thật sự hợp lệ**? (3) Sau lỗi, **nguồn sự kiện nào vẫn phải còn sống**? Trả lời ba câu hỏi này thường giúp chọn đúng vị trí handler.

## 12. Bài tập: phục hồi tìm kiếm và dữ liệu phụ

Một trang Angular hiển thị danh sách khóa học từ `coursesRequest$(query)` và tùy chọn giao diện từ `preferencesRequest$`. Yêu cầu:

- Từ khóa nhập có thể thay đổi nhiều lần; truy vấn mới phải hủy request khóa học cũ.
- Nếu API khóa học lỗi, UI phải hiển thị **lỗi**, nhưng người dùng vẫn tìm kiếm tiếp được.
- Nếu API tùy chọn giao diện lỗi, UI có thể dùng `{ theme: 'light' }` làm giá trị dự phòng.
- Khi rời màn hình, không còn subscription HTTP nào được cập nhật state.
- Một bộ lọc có thể được chọn lại sau khi request trước đã lỗi.

Hãy giải các câu sau:

1. Viết một `searchState$` dùng `switchMap` và `catchError` để request lỗi thành `{ kind: 'failure', message: '...' }`, còn thành công thành `{ kind: 'success', courses }`.
2. Giải thích vì sao đặt `catchError` ngoài `switchMap` có thể khiến lần nhập sau không được xử lý.
3. Với `forkJoin` lấy `courses` và `preferences`, đặt fallback `{ theme: 'light' }` ở nhánh nào? Vì sao `catchError(() => EMPTY)` không thích hợp nếu `forkJoin` cần giá trị cho mọi nhánh?
4. Nếu cache được đọc bất đồng bộ bằng Promise, dùng `defer(() => from(cache.read()))` có ý nghĩa gì? Hủy subscription có chắc hủy được Promise không?
5. Phân biệt hành vi `catchError(() => of([]))`, `catchError(() => EMPTY)` và `catchError(err => throwError(() => err))`.
6. Dùng `TestScheduler` kiểm tra một request đầu lỗi, phát state thất bại; một sự kiện truy vấn sau đó vẫn có thể tạo state thành công.
7. Thêm kiểm thử hủy request cũ, xác nhận không có kết quả hoặc lỗi muộn nào từ request đã hủy làm ghi đè state hiện tại.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Đặt `catchError` trong `api.search(query).pipe(...)` ở callback `switchMap`, rồi `map` kết quả thành `success` và lỗi thành `failure`.
2. Bắt lỗi ở ngoài thay thế **cả Observable của chuỗi input**, thường bằng một Observable hữu hạn rồi hoàn thành, nên subscription đó không lắng nghe lần nhập tiếp theo.
3. Đặt `catchError(() => of({ theme: 'light' }))` trên `preferencesRequest$`. `EMPTY` hoàn thành mà không có dữ liệu, làm `forkJoin` không phát kết quả đầy đủ.
4. `defer` tạo nguồn dự phòng tại thời điểm cần đăng ký, `from` chuyển Promise thành Observable. Unsubscribe không bảo đảm dừng thao tác Promise đã bắt đầu.
5. `of([])` phát một danh sách rỗng rồi complete; `EMPTY` chỉ complete; `throwError` chuyển tiếp kết thúc lỗi.
6. Kiểm thử marble có hai truy vấn; request thứ nhất phát `#` được inner handler thay bằng failure; request thứ hai phát success; outer stream vẫn sống tới khi nguồn truy vấn hoàn thành.
7. Dùng một request lạnh có lịch phát chậm, phát query mới trước khi nó kết thúc; xác nhận subscription của request cũ bị hủy và state chỉ nhận dữ liệu của request mới.

</details>

## Ghi nhớ

`catchError` **không xóa lỗi rồi tiếp tục chạy chính nguồn cũ**; nó **thay nguồn đã lỗi bằng một Observable khác**. `of(fallback)` phát dữ liệu dự phòng, `EMPTY` kết thúc nhánh không có giá trị, `throwError` tiếp tục báo lỗi, còn Observable cache/API dự phòng cung cấp một đường phục hồi khác. Trong Angular, hãy đặt handler đúng **phạm vi request** để một lỗi không làm chết luồng sự kiện dài hạn, biểu diễn failure thành dữ liệu trạng thái rõ ràng và kết hợp `switchMap` với `takeUntilDestroyed` để hủy request cũ và quản lý vòng đời an toàn.
