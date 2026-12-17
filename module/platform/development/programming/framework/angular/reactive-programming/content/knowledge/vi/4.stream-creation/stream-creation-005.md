# Sử dụng EMPTY, NEVER và throwError để mô hình hóa hành vi nguồn

Trong lập trình phản ứng, một nguồn dữ liệu không nhất thiết phải phát giá trị. Có khi nguồn **không có dữ liệu và đã kết thúc**; có khi nguồn **chưa bao giờ phát và cũng không kết thúc**; có khi nguồn **thất bại ngay lúc đăng ký**. RxJS cung cấp ba công cụ ngắn gọn để diễn đạt ba tình huống này: `EMPTY`, `NEVER` và `throwError`.

Bài thuộc chương **Nguồn và tạo luồng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong Angular, Signals, RxJS và NgRx thường phối hợp để tổ chức trạng thái và sự kiện, kết hợp dữ liệu đồng bộ/bất đồng bộ, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chọn đúng nguồn RxJS giúp bạn biểu diễn rõ ý nghĩa nghiệp vụ của “không có kết quả”, “đang chờ” và “lỗi”, đồng thời kiểm soát vòng đời đăng ký khi xây dựng UI.

## 1. Ôn lại hợp đồng thông báo của Observable

Một Observable có thể gửi các thông báo sau cho Observer:

- `next(value)`: phát một giá trị; có thể xảy ra nhiều lần.
- `complete()`: kết thúc bình thường; sau đó không còn `next` hoặc `error`.
- `error(reason)`: kết thúc thất bại; sau đó không còn `next` hoặc `complete`.

Hợp đồng tổng quát:

```text
next(value)* → complete()
           hoặc
next(value)* → error(reason)
           hoặc
next(value)* → ...  (nguồn có thể tiếp tục không giới hạn)
```

Ký hiệu `*` là từ không đến nhiều lần. `complete` và `error` loại trừ nhau, và nguồn **có thể không phát giá trị nào** trước khi kết thúc.

Đặc biệt, `unsubscribe()` là **hành động của phía đăng ký**, không phải thông báo thứ tư. Hủy đăng ký khiến subscriber ngừng nhận dữ liệu và thực hiện dọn tài nguyên của luồng; nó không gọi callback `complete`.

Cả ba công cụ trong bài đều tạo nguồn **không gửi bất kỳ `next` nào**. Khác biệt nằm ở việc nguồn phát thông báo kết thúc nào.

## 2. So sánh nhanh EMPTY, NEVER và throwError

| Nguồn | `next` | `complete` | `error` | Subscription sau `subscribe` đồng bộ | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `EMPTY` | Không | Có, ngay lập tức | Không | Đã đóng (`closed === true`) | Không có giá trị và đã hoàn tất |
| `NEVER` | Không | Không | Không | Vẫn mở (`closed === false`) | Không có thông báo và không tự kết thúc |
| `throwError(() => new Error(...))` | Không | Không | Có, ngay lập tức | Đã đóng (`closed === true`) | Không thể tiếp tục vì lỗi |

“Ngay lập tức” ở đây là hành vi khi đăng ký trực tiếp với các nguồn mặc định của RxJS, không có operator trì hoãn hoặc scheduler riêng.

Hình dung bằng dòng thời gian, với `|` là `complete` và `#` là `error`:

```text
Thời điểm subscribe:  t=0 ─────────────────────────────► thời gian

EMPTY:                    |
NEVER:                    ────────────────────────────►
throwError:               #

Không nguồn nào phát một giá trị next.
```

Cách import:

```ts
import { EMPTY, NEVER, throwError } from 'rxjs';
```

`EMPTY` và `NEVER` là **hằng Observable**, còn `throwError` là **hàm tạo Observable lỗi**. Cả ba có thể dùng ở nơi cần trả về một `Observable<T>` vì chúng mang kiểu giá trị phát là `never` (`Observable<never>`): chúng không thể phát một giá trị `T` nào.

## 3. `EMPTY`: không phát giá trị, hoàn thành ngay

`EMPTY` đại diện cho một công việc đã kết thúc bình thường nhưng **không có kết quả để phát ra**.

```ts
import { EMPTY } from 'rxjs';

console.log('Trước subscribe');

const subscription = EMPTY.subscribe({
  next: value => console.log('next:', value),
  error: error => console.error('error:', error),
  complete: () => console.log('complete'),
});

console.log('Đã đóng?', subscription.closed);
```

Kết quả:

```text
Trước subscribe
complete
Đã đóng? true
```

Observer **không nhận `next`**, kể cả `next(undefined)` hay `next([])`. `EMPTY` khác với các Observable phát một giá trị rỗng:

```ts
import { EMPTY, of } from 'rxjs';

EMPTY.subscribe({
  next: value => console.log('EMPTY next:', value),
  complete: () => console.log('EMPTY complete'),
});

of(undefined).subscribe({
  next: value => console.log('of(undefined) next:', value),
  complete: () => console.log('of(undefined) complete'),
});

of([]).subscribe({
  next: value => console.log('of([]) next:', value),
  complete: () => console.log('of([]) complete'),
});
```

Luồng đầu chỉ in `EMPTY complete`. Hai luồng sau đều gọi `next` **một lần**, lần lượt với `undefined` và mảng `[]`, rồi mới gọi `complete`.

Đây là khác biệt quan trọng khi xây dựng UI: nếu cần gửi thông điệp **“danh sách hiện tại là rỗng”** cho observer, `of([])` thường phù hợp; `EMPTY` chỉ báo **“nhánh này không tạo dữ liệu”**.

### Khi nào dùng EMPTY?

Giả sử ứng dụng cần tải dữ liệu bổ sung khi người dùng bật tính năng tùy chọn. Nếu tính năng đang tắt và caller chỉ cần biết công việc phụ đã hoàn thành, `EMPTY` diễn đạt một **nhánh bỏ qua hợp lệ**:

```ts
import { EMPTY, Observable } from 'rxjs';

interface PrefetchResult {
  readonly cachedItems: number;
}

function optionalPrefetch(
  enabled: boolean,
  fetchItems: () => Observable<PrefetchResult>,
): Observable<PrefetchResult> {
  return enabled ? fetchItems() : EMPTY;
}
```

Khi `enabled === false`, subscriber nhận `complete` mà không nhận giá trị. Caller **không nên** chờ `next` để biết có thể kết thúc việc gì đó trong trường hợp này.

Trong các pipeline dùng `switchMap`, `EMPTY` có thể bỏ qua một sự kiện:

```ts
import { EMPTY, from, switchMap, of } from 'rxjs';

const commands$ = from(['open', 'skip', 'close']);

commands$.pipe(
  switchMap(command =>
    command === 'skip' ? EMPTY : of(command.toUpperCase()),
  ),
).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Xong'),
});

// OPEN
// CLOSE
// Xong
```

Ở đây, `EMPTY` chỉ hoàn thành **inner Observable** cho sự kiện `skip`; nó **không** chấm dứt nguồn ngoài `commands$`. Nếu chỉ muốn bỏ qua giá trị trước khi biến đổi, `filter(command => command !== 'skip')` thường diễn đạt ý định đơn giản hơn.

## 4. `NEVER`: không phát và không kết thúc

`NEVER` mô tả một luồng **im lặng vô hạn**: không `next`, không `complete`, cũng không `error`.

```ts
import { NEVER, finalize } from 'rxjs';

const subscription = NEVER.pipe(
  finalize(() => console.log('Đã dọn subscription')),
).subscribe({
  next: value => console.log('next:', value),
  error: error => console.log('error:', error),
  complete: () => console.log('complete'),
});

console.log('Đang mở?', !subscription.closed); // true

subscription.unsubscribe();

console.log('Đã đóng?', subscription.closed);  // true
```

Kết quả:

```text
Đang mở? true
Đã dọn subscription
Đã đóng? true
```

Không có dòng `complete` vì việc `unsubscribe()` không biến thành thông báo hoàn thành. `finalize` chạy khi subscription được dọn, dù do `complete`, `error` hay `unsubscribe`.

**`NEVER` không có nghĩa là “đợi cho đến khi dữ liệu đến”.** Tự bản thân `NEVER` **không có đường phát dữ liệu về sau**. Nếu muốn chờ người dùng nhấp nút hoặc WebSocket nhận bản tin, phải dùng nguồn sự kiện thật như `fromEvent`, Observable WebSocket hoặc một `Subject` được kết nối đúng cách.

### Trường hợp sử dụng phù hợp

`NEVER` thường hữu ích khi:

- Viết bài tập hoặc kiểm thử tình huống **nguồn không có bất kỳ thông báo nào**, chẳng hạn xác nhận cơ chế timeout/hủy.
- Mô hình hóa một nhánh được cố ý giữ mở trong ví dụ về `concat`, `race`, `switchMap` hoặc quản lý vòng đời.
- Thể hiện bằng kiểu luồng rằng một điều kiện **không có tín hiệu kết thúc** cho đến khi bên ngoài hủy.

Với ứng dụng thực tế, `NEVER` dễ gây lỗi nếu người viết kỳ vọng `complete`: giao diện có thể hiển thị loading mãi, lời gọi `firstValueFrom` không bao giờ settle, hoặc pipeline dùng `concat` không bao giờ đi đến nhánh sau. Khi cần đợi một **sự kiện sẽ xảy ra**, hãy chọn Observable của sự kiện đó; khi cần chờ có giới hạn, kết hợp `timeout` hoặc một cơ chế hủy rõ ràng.

## 5. `throwError`: phát lỗi và kết thúc ngay

`throwError` tạo Observable **thất bại khi được đăng ký**:

```ts
import { throwError } from 'rxjs';

const invalidRequest$ = throwError(
  () => new Error('Từ khóa tìm kiếm không hợp lệ'),
);

console.log('Đã tạo nguồn');

invalidRequest$.subscribe({
  next: value => console.log('next:', value),
  error: (err: Error) => console.log('error:', err.message),
  complete: () => console.log('complete'),
});
```

Kết quả:

```text
Đã tạo nguồn
error: Từ khóa tìm kiếm không hợp lệ
```

Chú ý cú pháp `throwError(() => new Error(...))`: **error factory** cho phép tạo đối tượng lỗi tại thời điểm đăng ký. Dùng cú pháp này thay vì đưa trực tiếp đối tượng lỗi vào những ví dụ mới. Một Observable có thể được đăng ký nhiều lần; mỗi lần đăng ký có thể nhận một đối tượng lỗi mới.

### `throwError` khác gì `throw`?

Hai cách đều có thể dẫn đến kênh `error`, nhưng dùng ở ngữ cảnh khác nhau:

```ts
import { from, map, switchMap, throwError, of } from 'rxjs';

// Trong callback map: có thể ném exception thông thường.
// RxJS sẽ đưa exception này đến kênh error của chuỗi.
const parsed$ = from(['10', 'invalid']).pipe(
  map(text => {
    const value = Number(text);
    if (!Number.isFinite(value)) {
      throw new Error('Không phải số hợp lệ');
    }
    return value;
  }),
);

// Trong callback switchMap: phải trả về một Observable.
// throwError diễn đạt nhánh thất bại dưới dạng nguồn Observable.
const requested$ = of(-1).pipe(
  switchMap(id =>
    id < 0
      ? throwError(() => new Error('ID không hợp lệ'))
      : of({ id }),
  ),
);
```

Trong project callback của `switchMap`, ném lỗi bằng `throw` cũng được RxJS chuyển sang kênh `error`, nhưng `throwError` phù hợp khi muốn **trả về** một Observable trong biểu thức rẽ nhánh hoặc API có chữ ký trả `Observable<T>`.

Không nhầm `throwError` với `of(new Error(...))`:

```ts
import { of, throwError } from 'rxjs';

of(new Error('Lỗi như dữ liệu')).subscribe({
  next: err => console.log('next:', err.message),
  complete: () => console.log('complete'),
});

throwError(() => new Error('Lỗi nguồn')).subscribe({
  error: err => console.log('error:', err.message),
});
```

`of(new Error(...))` phát một **giá trị bình thường** thuộc kiểu `Error`; nó vẫn hoàn thành thành công. `throwError` gửi thông báo kết thúc lỗi và không gọi `complete`.

Nếu stream có thể lỗi, hãy có chiến lược xử lý lỗi: dùng callback `error` ở cuối luồng, hoặc xử lý/phục hồi bằng `catchError` trong pipeline. Để lỗi không được xử lý có thể tạo lỗi chưa bắt trong ứng dụng.

## 6. Hệ quả khi ghép nguồn: EMPTY đi tiếp, NEVER đứng lại, throwError dừng lỗi

Sự khác biệt rõ nhất khi cả ba nằm giữa các nhánh của `concat`. Toán tử `concat` chờ nguồn hiện tại **hoàn thành** rồi mới đăng ký nguồn kế tiếp.

```ts
import { concat, EMPTY, NEVER, of, throwError } from 'rxjs';

// 1) EMPTY hoàn thành nên concat được chuyển sang of('B').
concat(of('A'), EMPTY, of('B')).subscribe({
  next: value => console.log('EMPTY:', value),
  complete: () => console.log('EMPTY: complete'),
});

// 2) NEVER không hoàn thành nên không bao giờ đến of('B').
const pending = concat(of('A'), NEVER, of('B')).subscribe({
  next: value => console.log('NEVER:', value),
  complete: () => console.log('NEVER: complete'),
});
pending.unsubscribe(); // Dừng luồng vốn sẽ còn mở.

// 3) throwError làm cả chuỗi kết thúc lỗi, không chạy of('B').
concat(
  of('A'),
  throwError(() => new Error('Không thể tiếp tục')),
  of('B'),
).subscribe({
  next: value => console.log('ERROR:', value),
  error: err => console.log('ERROR:', err.message),
  complete: () => console.log('ERROR: complete'),
});
```

Kết quả dự kiến:

```text
EMPTY: A
EMPTY: B
EMPTY: complete

NEVER: A

ERROR: A
ERROR: Không thể tiếp tục
```

| Nguồn giữa `concat(of('A'), …, of('B'))` | Có phát `B`? | Chuỗi ngoài kết thúc thế nào? |
| --- | --- | --- |
| `EMPTY` | Có | `complete` |
| `NEVER` | Không | Không tự kết thúc; có thể bị hủy |
| `throwError(...)` | Không | `error` |

Một hệ quả tương tự xuất hiện ở `forkJoin`, toán tử chỉ phát khi **mọi nguồn có giá trị cuối và hoàn thành**:

```ts
import { EMPTY, NEVER, forkJoin, of } from 'rxjs';

// Không nhận next: một nhánh kết thúc mà không từng có giá trị.
forkJoin([of(1), EMPTY]).subscribe({
  next: values => console.log('next:', values),
  complete: () => console.log('Đã hoàn thành nhưng không có kết quả'),
});

// Không phát và không tự hoàn thành: nhánh NEVER không có giá trị,
// đồng thời không bao giờ gửi complete.
const joined = forkJoin([of(1), NEVER]).subscribe({
  next: values => console.log(values),
  complete: () => console.log('complete'),
});
joined.unsubscribe();
```

**Quy tắc thiết kế:** nếu định dùng `forkJoin` để lấy dữ liệu cho trang, đừng vô tình trả `EMPTY` từ một nhánh mà bạn lại kỳ vọng kết quả dạng mảng đầy đủ. Nếu đó là danh sách rỗng hợp lệ, dùng `of([])` để phát **một giá trị**. `NEVER` khiến thao tác phối hợp phải được hủy hoặc bị timeout; `throwError` đẩy lỗi cho toàn bộ phép phối hợp nếu không được phục hồi.

## 7. Chọn `EMPTY`, `of(fallback)`, `NEVER` hay `throwError` theo nghiệp vụ

Xét dịch vụ tìm kiếm khóa học. Bộ lọc rỗng có thể mang một trong hai ý nghĩa:

- **Không cần thực hiện yêu cầu** và không muốn cập nhật gì: trả `EMPTY`.
- **Cần xóa danh sách kết quả cũ**: trả `of([])` để UI nhận một giá trị rỗng mới.

Nếu tham số sai, nên biểu diễn đó là lỗi bằng `throwError`. Nếu hệ thống thật sự có cơ chế đợi sự kiện, dùng Observable của sự kiện ấy; hầu như không nên thay bằng `NEVER` trong code ứng dụng.

Ví dụ dịch vụ:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { EMPTY, Observable, of, throwError } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

@Injectable({ providedIn: 'root' })
export class CourseSearchApi {
  private readonly http = inject(HttpClient);

  // Dành cho caller không muốn đổi UI khi input trống.
  searchIfProvided(rawQuery: string): Observable<readonly Course[]> {
    const query = rawQuery.trim();

    if (query === '') {
      return EMPTY;
    }

    if (query.length > 100) {
      return throwError(
        () => new RangeError('Từ khóa không được quá 100 ký tự'),
      );
    }

    return this.http.get<readonly Course[]>('/api/courses', {
      params: { q: query },
    });
  }

  // Dành cho caller cần kết quả rõ ràng, kể cả danh sách rỗng.
  searchOrClear(rawQuery: string): Observable<readonly Course[]> {
    const query = rawQuery.trim();

    if (query === '') {
      return of([]);
    }

    return this.searchIfProvided(query);
  }
}
```

`/api/courses` là endpoint minh họa; ứng dụng Angular cần cấu hình `provideHttpClient()`. Một `HttpClient.get` thông thường trả một Observable lạnh: khi đăng ký, request mới được thực hiện. Việc hủy đăng ký thường abort request phía trình duyệt; không bảo đảm đảo ngược mọi công việc máy chủ đã bắt đầu.

### Bảng quyết định

| Bạn muốn diễn đạt | Dùng | Điều Observer nhìn thấy |
| --- | --- | --- |
| “Nhánh này bỏ qua, công việc kết thúc bình thường” | `EMPTY` | Chỉ `complete` |
| “Danh sách hợp lệ hiện tại là rỗng” | `of([])` | `next([])` rồi `complete` |
| “Có đúng một kết quả `null`” | `of(null)` | `next(null)` rồi `complete` |
| “Nguồn phải đứng im, không kết thúc cho đến khi bị hủy” | `NEVER` | Không thông báo nào |
| “Tham số không hợp lệ, cần thất bại” | `throwError(() => error)` | Chỉ `error` |
| “Chờ một event thật trong tương lai” | `fromEvent`, `Subject`, API stream phù hợp | `next` khi event thực sự xảy ra |
| “Chờ có giới hạn” | Nguồn thực + `timeout` hoặc tín hiệu hủy | Giá trị, lỗi timeout hoặc hoàn thành theo cấu hình |

Không dùng `EMPTY` để **giả lập lỗi** rồi mong callback `error` chạy. Không dùng `NEVER` làm giá trị dự phòng khi API thất bại nếu UI cần biết sự thất bại. Không dùng `throwError` cho trường hợp bình thường là “không có khóa học” khi nghiệp vụ coi đó là một danh sách rỗng.

## 8. Xử lý lỗi với `catchError`: phục hồi, bỏ qua hay chuyển tiếp?

`catchError` nhận lỗi từ nguồn phía trước và **trả về một Observable thay thế**. Nguồn thay thế quyết định chuyện gì xảy ra tiếp theo:

```ts
import { EMPTY, catchError, of, throwError } from 'rxjs';

// HTTP lỗi → bỏ qua kết quả lỗi, nhánh thay thế hoàn thành.
const skipError = httpRequest$.pipe(
  catchError(() => EMPTY),
);

// HTTP lỗi → gửi danh sách dự phòng, rồi hoàn thành.
const fallback = httpRequest$.pipe(
  catchError(() => of([])),
);

// HTTP lỗi → chuyển lỗi thành lỗi có ngữ cảnh rồi kết thúc thất bại.
const withContext = httpRequest$.pipe(
  catchError(err =>
    throwError(() => new Error('Tải khóa học thất bại', { cause: err })),
  ),
);
```

Trong đoạn ví dụ trên, `httpRequest$` là một Observable HTTP giả định đã được tạo ở nơi khác. Mỗi nhánh minh họa một **chính sách xử lý lỗi khác nhau**, không phải ba cách có thể tùy tiện thay thế nhau.

- `catchError(() => EMPTY)` khiến **nhánh đang lỗi** kết thúc bình thường mà không phát giá trị thay thế. Với giao diện đang chờ một `next` để tắt loading, điều này dễ làm UI bị kẹt nếu không có quản lý trạng thái/tài nguyên khác.
- `catchError(() => of([]))` phát một giá trị hợp lệ giúp subscriber có thể cập nhật danh sách rỗng. Cần cân nhắc vì chuyển lỗi thành `[]` cũng có thể che mất nguyên nhân gốc.
- `catchError(err => throwError(...))` giữ đường đi lỗi, nhưng có thể cung cấp thêm thông tin. Observer hoặc tầng cao hơn vẫn phải xử lý lỗi này.

Trong code production, kiểu `Error` có tùy chọn `{ cause }` khi môi trường TypeScript/JavaScript hỗ trợ; nếu dự án dùng target cũ, có thể tạo `Error` thông thường và lưu nguyên nhân bằng cơ chế tương thích.

### Đặt `catchError` ở đâu trong `switchMap`?

Với luồng thao tác người dùng kéo dài, đặt handler **trong Observable request con** nếu muốn một request lỗi mà lần tìm kiếm sau vẫn tiếp tục:

```ts
import { EMPTY, Subject, catchError, switchMap, of } from 'rxjs';

// api.search(query) trả về Observable<Course[]>.
const query$ = new Subject<string>();

const subscription = query$.pipe(
  switchMap(query => {
    if (!query.trim()) {
      return EMPTY; // Không phát kết quả khi query rỗng.
    }

    return api.search(query).pipe(
      catchError(() => of([])), // Xử lý lỗi của riêng request này.
    );
  }),
).subscribe(courses => console.log('Kết quả:', courses));
```

`api` là đối tượng dịch vụ ví dụ có phương thức `search`; đoạn mã tập trung vào vị trí đặt toán tử. Ở đây, request lỗi được thay bằng giá trị rỗng; **luồng `query$` bên ngoài còn hoạt động** để tiếp nhận các lần nhập tiếp theo. Nếu chuyển `catchError(() => EMPTY)` ra ngoài toàn bộ `switchMap`, một lỗi HTTP có thể làm chuỗi theo dõi `query$` kết thúc; các lần nhập sau không còn được xử lý.

Lưu ý thêm: khi query rỗng, `EMPTY` không tự xóa kết quả đã hiển thị. Nếu muốn xóa danh sách, hãy trả `of([])` hoặc một đối tượng trạng thái như `{ status: 'idle', courses: [] }`.

## 9. Ứng dụng trong Angular: mô hình hóa kết quả tìm kiếm

Một component Angular thường cần phân biệt **không tìm kiếm**, **đang tải**, **đã có kết quả** và **lỗi**. Nguồn Observable cung cấp thông báo; Signals giữ state để template đọc. Trong ví dụ này, chuỗi xử lý trả về một **giá trị state rõ ràng** ngay cả khi query trống, thay vì dùng `EMPTY` làm UI giữ dữ liệu cũ.

```ts
import { HttpClient } from '@angular/common/http';
import {
  Component, DestroyRef, computed, inject, signal,
} from '@angular/core';
import { toObservable, takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError, concat, distinctUntilChanged, map, of, switchMap,
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

interface SearchState {
  readonly status: 'idle' | 'loading' | 'loaded' | 'error';
  readonly courses: readonly Course[];
  readonly error: string | null;
}

@Component({
  selector: 'app-course-search',
  standalone: true,
  template: `
    <input #searchBox (input)="keyword.set(searchBox.value)"
      placeholder="Tìm khóa học" />
    @if (state().status === 'loading') {
      <p>Đang tải...</p>
    }
    @if (state().error) {
      <p role="alert">{{ state().error }}</p>
    }
    <p>Số kết quả: {{ resultCount() }}</p>
    <ul>
      @for (course of state().courses; track course.id) {
        <li>{{ course.title }}</li>
      }
    </ul>
  `,
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly keyword = signal('');
  readonly state = signal<SearchState>({
    status: 'idle',
    courses: [],
    error: null,
  });
  readonly resultCount = computed(() => this.state().courses.length);

  constructor() {
    toObservable(this.keyword).pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (query === '') {
          // Cần phát trạng thái để xóa kết quả cũ: dùng of(state).
          return of<SearchState>({
            status: 'idle',
            courses: [],
            error: null,
          });
        }

        return concat(
          of<SearchState>({
            status: 'loading',
            courses: [],
            error: null,
          }),
          this.http.get<readonly Course[]>('/api/courses', {
            params: { q: query },
          }).pipe(
            map(courses => ({
              status: 'loaded' as const,
              courses,
              error: null,
            })),
            catchError(() => of<SearchState>({
              status: 'error',
              courses: [],
              error: 'Không tải được khóa học',
            })),
          ),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(nextState => this.state.set(nextState));
  }
}
```

Giải thích các lựa chọn:

1. `keyword` là state gốc; `resultCount` là giá trị dẫn xuất từ state đang hiển thị.
2. Query trống trả `of<SearchState>({ status: 'idle', ... })` để **phát `next` xóa kết quả**. Dùng `EMPTY` ở đây sẽ không tự làm điều đó.
3. `concat(of(loading), http$)` phát state `loading` rồi đăng ký HTTP. Khi request thành công, luồng phát `loaded`; khi lỗi, `catchError` phát `error`.
4. `switchMap` thay nhánh cũ khi từ khóa đổi. Nếu HTTP cũ còn chạy, đăng ký cũ bị hủy; kết quả cũ không ghi đè state mới.
5. `takeUntilDestroyed` gắn vòng đời subscription với component. Không dùng `NEVER` làm placeholder loading vì có thể giữ nhánh hoạt động vô hạn nếu không có cơ chế chuyển trạng thái đúng đắn.

Ví dụ tập trung vào hợp đồng Observable và chuyển trạng thái. Khi triển khai thật có thể bổ sung `debounceTime`, chuẩn hóa từ khóa và kiểm thử thời gian để giới hạn tần suất HTTP; nếu đặt debounce **trước** `switchMap`, request cũ sẽ chỉ bị hủy khi truy vấn mới được phát ra khỏi debounce.

## 10. `NEVER` trong kiểm thử timeout và vòng đời

`NEVER` đặc biệt hữu ích để kiểm tra một ứng dụng có thể thoát khỏi trạng thái “chờ mãi” hay không.

```ts
import { NEVER, catchError, of, timeout } from 'rxjs';

const result$ = NEVER.pipe(
  timeout({ first: 500 }),
  catchError(() => of('Đã quá thời gian chờ')),
);

result$.subscribe({
  next: value => console.log(value),
  complete: () => console.log('Hoàn thành'),
});
```

Nếu không có nguồn phát nào trong 500 ms, `timeout` phát lỗi timeout; `catchError` thay bằng `of('Đã quá thời gian chờ')`. Observer nhận một chuỗi dự phòng, sau đó `complete`.

Trong một tình huống khác, nếu mục tiêu là **ngừng chờ mà không báo lỗi**, có thể dùng `takeUntil(timer(500))`:

```ts
import { NEVER, takeUntil, timer } from 'rxjs';

NEVER.pipe(
  takeUntil(timer(500)),
).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Ngừng chờ sau giới hạn'),
});
```

Luồng này không nhận `next` từ `NEVER`, nhưng nhận `complete` từ quy tắc dừng của `takeUntil` khi timer phát tín hiệu. **Chính operator bên ngoài** tạo thông báo hoàn thành, không phải `NEVER` tự hoàn thành.

`EMPTY` cũng là một case tốt để thử logic phân biệt **đã hoàn thành mà không có dữ liệu** với **đang chờ**. `throwError` giúp kiểm thử đường đi xử lý lỗi mà không cần request HTTP thật.

### Kiểm thử bằng TestScheduler

`TestScheduler` cho phép kiểm tra trực tiếp thông báo Observable bằng thời gian ảo. Đoạn dưới dùng cú pháp assertion kiểu Jasmine/Jest (`expect(...).toEqual(...)`):

```ts
import { EMPTY, NEVER, throwError } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ expectObservable }) => {
  expectObservable(EMPTY).toBe('|');

  expectObservable(throwError(() => 'bad-request')).toBe(
    '#',
    undefined,
    'bad-request',
  );

  // Hủy đăng ký ở frame do marble chỉ định.
  // Trong khoảng trước khi hủy, NEVER không gửi thông báo nào.
  expectObservable(NEVER, '----!').toBe('');
});
```

Trong marble diagram:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `a`, `b`, `1`, … | Một thông báo `next` |
| `|` | `complete` |
| `#` | `error` |
| `-` | Một khoảng thời gian ảo |
| `!` trong chuỗi subscription | Thời điểm hủy đăng ký |

Nếu thay `NEVER` bằng `EMPTY` ở kiểm thử thứ ba, kỳ vọng “không có thông báo” sẽ không còn đúng: `EMPTY` phát `complete` ngay.

## 11. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Trả `EMPTY` khi muốn UI hiển thị danh sách rỗng | Không có `next`; kết quả cũ có thể vẫn hiển thị | Dùng `of([])` hoặc `of({ status: 'idle', ... })` |
| Trả `NEVER` khi HTTP lỗi | Loading có thể kéo dài vô hạn; không có thông báo lỗi | Chuyển thành state lỗi bằng `of(...)`, hoặc dùng `throwError` để chuyển lỗi |
| Dùng `of(new Error(...))` để báo lỗi nguồn | Observer nhận một giá trị `Error` qua `next`, không vào handler `error` | Dùng `throwError(() => new Error(...))` |
| Chỉ dọn tài nguyên trong callback `complete` | Hủy bằng `unsubscribe` không gọi callback ấy | Dùng teardown, `finalize`, `takeUntilDestroyed` |
| Dùng `catchError(() => EMPTY)` ở ngoài toàn bộ chuỗi sự kiện | Chuỗi ngoài có thể hoàn thành sau lỗi, không còn xử lý sự kiện mới | Bắt lỗi bên trong nhánh request nếu cần giữ outer stream |
| Ghép `NEVER` vào `concat` rồi chờ nhánh kế | `concat` không thể đến nhánh sau | Dùng Observable có điều kiện kết thúc, hoặc thiết kế timeout/hủy |
| Trả `EMPTY` trong một nhánh `forkJoin` cần kết quả | Không có giá trị tổng hợp | Dùng `of(fallback)` để phát giá trị hợp lệ |
| Quên xử lý `error` từ `throwError` | Lỗi không được xử lý | Khai báo callback `error` hoặc chính sách `catchError` |

## 12. Bài tập tự thực hành

Một trang thư viện khóa học có yêu cầu:

- Nếu `query` trống, danh sách trên màn hình phải được xóa.
- Nếu `query` dài hơn 100 ký tự, thông báo lỗi xác thực.
- Với `query` hợp lệ, gọi `/api/courses?q=...`.
- Nếu người dùng nhập truy vấn mới, yêu cầu cũ không được cập nhật lại UI.
- Nếu API không gửi phản hồi, sau 3 giây phải hiển thị lỗi timeout.

Hãy trả lời các câu hỏi sau trước khi mở phần gợi ý:

1. Tại nhánh query trống, nên trả `EMPTY` hay `of([])`? Giải thích bằng thông báo Observer thực sự nhận.
2. Với query quá dài, viết một hàm trả `Observable<readonly Course[]>` bằng `throwError` với error factory.
3. `NEVER` có phải nguồn phù hợp để mô hình hóa API đang chờ trong production? Nếu dùng `NEVER` để kiểm thử timeout, operator nào biến việc chờ thành lỗi?
4. Viết chuỗi thông báo cho `EMPTY`, `NEVER`, `throwError(() => new Error('X'))` và nêu callback nào được gọi.
5. Vì sao `catchError` nên được đặt trong Observable HTTP thuộc `switchMap` nếu lỗi một lần mà người dùng vẫn được tìm kiếm tiếp?
6. Với `concat(of(1), EMPTY, of(2))`, `concat(of(1), NEVER, of(2))` và `concat(of(1), throwError(...), of(2))`, kết quả nào có `next(2)`?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Dùng `of([])` vì Observer cần nhận `next([])` để cập nhật state; `EMPTY` không phát dữ liệu nào.
2. Ví dụ: `return throwError(() => new RangeError('Query quá dài'));`. Hàm trả Observable để caller có thể xử lý lỗi qua `catchError` hoặc callback `error`.
3. Nên dùng Observable của HTTP thực và `timeout({ first: 3000 })`. `NEVER` chỉ là nguồn mô phỏng không phản hồi; không đại diện cho request thật có khả năng trả dữ liệu.
4. `EMPTY`: chỉ `complete`; `NEVER`: không có callback; `throwError`: chỉ `error`.
5. Xử lý lỗi ở inner request giúp outer stream theo dõi input tiếp tục tồn tại sau khi một request lỗi.
6. Chỉ chuỗi có `EMPTY` phát `1`, rồi `2` và hoàn thành; chuỗi có `NEVER` dừng ở `1` cho đến khi bị hủy; chuỗi có `throwError` phát `1` rồi lỗi.

</details>

## Ghi nhớ

Khi cần chọn nguồn không phát dữ liệu, hãy đặt câu hỏi **“nhánh này đã hoàn thành, đang im lặng vô hạn hay thất bại?”**. Chọn `EMPTY` cho hoàn thành không có giá trị, `NEVER` cho không có thông báo/kết thúc và `throwError` cho tín hiệu lỗi. Khi UI cần nhận một **giá trị rỗng**, hãy dùng `of([])` hoặc một đối tượng trạng thái phù hợp. Kết hợp đúng ba nguồn này với `switchMap`, `catchError`, `timeout` và quản lý subscription là nền tảng để xây dựng luồng bất đồng bộ Angular có thể hủy và kiểm thử được.
