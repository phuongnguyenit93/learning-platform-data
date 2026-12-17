# concat để nối nguồn theo thứ tự hoàn tất

Trong Angular, đôi khi ta có nhiều nguồn dữ liệu cần xử lý **lần lượt**: hiển thị bản lưu cục bộ trước, sau đó mới lấy dữ liệu từ máy chủ; phát một action thông báo đang tải rồi mới phát action kết quả; hoặc thực hiện các công việc chỉ được bắt đầu sau khi công việc trước **hoàn tất**. RxJS cung cấp hàm tạo Observable `concat` và operator `concatWith` cho cách ghép này.

Đây là bài trong chương **Kết hợp luồng** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu chung của mô-đun là tổ chức trạng thái và sự kiện bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Với `concat`, yếu tố quyết định nhất là **tín hiệu `complete`**, không đơn thuần là việc nguồn trước đã phát một giá trị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác khi nào `concat(A$, B$, C$)` đăng ký vào từng nguồn và phát giá trị nào.
2. Phân biệt **thứ tự đăng ký**, **thứ tự phát**, **thời điểm hoàn tất** và **thời điểm công việc gốc bắt đầu**.
3. Xử lý các tình huống nguồn rỗng, không bao giờ kết thúc, phát lỗi, bị unsubscribe hoặc là nguồn hot.
4. Lựa chọn `concat`, `concatWith`, `concatMap`, `merge`, `switchMap` hay `forkJoin` theo đúng mục tiêu.
5. Xây dựng luồng Angular hiển thị dữ liệu cache rồi cập nhật bằng HTTP; kết hợp `switchMap` để bỏ yêu cầu tìm kiếm cũ.
6. Dùng marble test và `HttpTestingController` chứng minh thứ tự và hành vi hủy.

## 2. Ý nghĩa chính xác của `concat`

`concat(sourceA$, sourceB$, sourceC$)` tạo một Observable mới. Khi có subscriber:

1. Nó **subscribe nguồn A** và phát lại các giá trị `next` của A.
2. Khi A gửi **`complete`**, nó **subscribe nguồn B** và phát lại các giá trị của B.
3. Khi B gửi **`complete`**, nó tiếp tục với C theo cùng quy tắc.
4. Observable kết quả chỉ **complete khi mọi nguồn đều complete**. Nếu một nguồn `error`, lỗi được chuyển ra ngay và không tự chuyển sang nguồn tiếp theo.

```text
Nguồn A$ :      a1 ----- a2 --|
Nguồn B$ :                         b1 --- b2 -|
Nguồn C$ :                                       c1 -|

concat(A$, B$, C$):
                a1 ----- a2 ------ b1 --- b2 ---- c1 -|
                               ^                ^
                               |                |
                           A complete      B complete
                           mới subscribe B mới subscribe C
```

Sơ đồ thể hiện **thứ tự logic**; các khoảng thời gian thực tế do nguồn và scheduler quyết định. Điều kiện mở cửa cho nguồn tiếp theo là **complete**, không phải số lượng giá trị hay độ trễ cố định.

### Ví dụ tối giản, cả hai nguồn phát đồng bộ

```ts
import { concat, of } from 'rxjs';

const first$ = of('A1', 'A2');
const second$ = of('B1', 'B2');

concat(first$, second$).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Tất cả đã hoàn tất')
});

// A1
// A2
// B1
// B2
// Tất cả đã hoàn tất
```

`of` phát đồng bộ khi được subscribe. Nguồn A phát hai giá trị và complete; ngay sau đó `concat` chuyển sang nguồn B. Không cần `await` hoặc `setTimeout` trong trường hợp này.

### Khi nguồn chứa bất đồng bộ

```ts
import { concat, map, of, timer } from 'rxjs';

const initial$ = of('Đang chuẩn bị');
const networkLike$ = timer(500).pipe(
  map(() => 'Đã có dữ liệu')
);

concat(initial$, networkLike$).subscribe(console.log);

// "Đang chuẩn bị" được phát ngay.
// Khoảng 500 ms sau: "Đã có dữ liệu".
```

`timer(500)` chỉ được subscribe **sau** khi `initial$` complete. Việc “phát trạng thái ngay, rồi phát kết quả đến sau” rất hữu ích để mô hình hóa giao diện phản ứng.

## 3. Chứng minh bằng thời điểm subscribe, không chỉ bằng giá trị

Để thấy thời điểm **bắt đầu nguồn thứ hai**, dùng `defer`: hàm tạo nguồn bên trong chỉ chạy khi nguồn được subscribe.

```ts
import { concat, defer, of, timer, map } from 'rxjs';

const first$ = defer(() => {
  console.log('Bắt đầu A');
  return timer(100).pipe(map(() => 'A hoàn thành'));
});

const second$ = defer(() => {
  console.log('Bắt đầu B');
  return of('B hoàn thành');
});

const combined$ = concat(first$, second$);
console.log('Đã tạo combined$');

combined$.subscribe({
  next: value => console.log(value),
  complete: () => console.log('Kết thúc chuỗi')
});

// Đã tạo combined$
// Bắt đầu A
// (khoảng 100 ms sau)
// A hoàn thành
// Bắt đầu B
// B hoàn thành
// Kết thúc chuỗi
```

Ba ý quan trọng:

- Tạo `combined$` **chưa subscribe** vào A hay B. Các nguồn cold trong ví dụ chỉ bắt đầu làm việc khi có subscription.
- B chưa được subscribe trong khi A đang đợi timer. A phải phát giá trị **và complete** rồi B mới bắt đầu.
- Nếu subscribe **hai lần** vào `combined$`, mỗi subscription thường khởi tạo một chuỗi A → B riêng. Nếu bên trong là HTTP cold, có thể phát sinh hai lượt request. Việc chia sẻ kết quả giữa nhiều subscriber là quyết định bổ sung, không có sẵn trong `concat`.

## 4. `concat` khác gì với `merge` và `forkJoin`?

Một số toán tử cùng “nhận nhiều nguồn”, nhưng mục tiêu hoàn toàn khác nhau:

| Công cụ | Thời điểm subscribe | Cách phát kết quả | Khi nào nên dùng |
| --- | --- | --- | --- |
| `concat(A$, B$)` | Subscribe A trước; chỉ subscribe B sau khi A complete | Toàn bộ phát của A, rồi toàn bộ phát của B | Phát trạng thái/nguồn theo giai đoạn, chạy nguồn theo thứ tự |
| `A$.pipe(concatWith(B$))` | Như `concat(A$, B$)` | Như `concat` | Muốn ghép thêm nguồn trong một `pipe` |
| `merge(A$, B$)` | Subscribe cả A và B (thông thường ngay khi subscribe kết quả) | Giá trị có thể xen kẽ theo thời điểm thực tế | Nhiều nguồn độc lập cần nhận ngay |
| `forkJoin([A$, B$])` | Subscribe các nguồn, chờ chúng hoàn tất | Một lần phát gồm các giá trị cuối khi mọi nguồn hoàn tất | Chờ nhiều request hữu hạn để có kết quả tổng hợp |
| `combineLatest([A$, B$])` | Subscribe các nguồn | Sau khi mỗi nguồn có ít nhất một giá trị, nguồn nào đổi cũng có thể phát tổ hợp mới | Đồng bộ nhiều trạng thái đang thay đổi |

`concat` không có chức năng “chờ A và B cùng xong rồi tạo một object”; đó là hành vi thường phù hợp hơn với `forkJoin`. Nó cũng không gom từng giá trị của A với giá trị tương ứng của B như `zip`. Nó nối tiếp **các đợt phát** của các nguồn.

### So sánh thứ tự với ví dụ bất đồng bộ

```ts
import { concat, map, merge, timer } from 'rxjs';

const slow$ = timer(300).pipe(map(() => 'SLOW'));
const fast$ = timer(50).pipe(map(() => 'FAST'));

concat(slow$, fast$).subscribe(console.log);
// SLOW (khoảng 300 ms từ lúc đăng ký)
// FAST (khoảng 350 ms từ lúc đăng ký)

merge(slow$, fast$).subscribe(console.log);
// FAST (khoảng 50 ms)
// SLOW (khoảng 300 ms)
```

Ví dụ chỉ nhằm so sánh **hai subscription độc lập**: khi subscribe vào `concat`, timer của `fast$` bắt đầu sau khi `slow$` complete; khi subscribe vào `merge`, hai timer bắt đầu gần như cùng lúc. Mốc thời gian trên mang tính minh họa, không phải độ chính xác được đảm bảo bởi hệ điều hành.

## 5. `concat`, `concatWith` và `concatMap` không đồng nghĩa

### `concat`: nối các Observable có sẵn

```ts
import { concat, of } from 'rxjs';

const all$ = concat(
  of('Kiểm tra kết nối'),
  of('Đọc cấu hình'),
  of('Hiển thị ứng dụng')
);
```

### `concatWith`: nối nguồn ngay trong chuỗi `pipe`

```ts
import { concatWith, of } from 'rxjs';

const all$ = of('Kiểm tra kết nối').pipe(
  concatWith(
    of('Đọc cấu hình'),
    of('Hiển thị ứng dụng')
  )
);
```

Hai cách trên có ý nghĩa tương đương khi dùng các nguồn tương ứng. Chúng không tự biến đổi nội dung nguồn A thành đầu vào cho B.

### `concatMap`: mỗi giá trị nguồn ngoài sinh một nguồn con

Giả sử có danh sách ID khóa học. Mỗi ID cần gọi HTTP; request sau chỉ bắt đầu khi request trước complete:

```ts
import { from, concatMap } from 'rxjs';
import { HttpClient } from '@angular/common/http';

interface Course {
  id: string;
  title: string;
}

function loadInOrder(http: HttpClient) {
  return from(['c1', 'c2', 'c3']).pipe(
    concatMap(id =>
      http.get<Course>('/api/courses/' + encodeURIComponent(id))
    )
  );
}
```

Nếu request `c1` mất 1 giây và `c2` mất 100 ms, `concatMap` vẫn **không** khởi động request `c2` cho tới khi `c1` complete. Nó giữ thứ tự của những Observable con theo thứ tự giá trị đầu vào.

So sánh:

| Operator | Mô hình | Giá trị mới đến trong lúc luồng con cũ đang chạy |
| --- | --- | --- |
| `concat` | `concat(A$, B$)`: các Observable nguồn đã được cung cấp | Không có nguồn ngoài tạo công việc mới; đợi nguồn hiện tại complete trước khi subscribe nguồn kế |
| `concatMap` | `ids$.pipe(concatMap(id => http.get(...)))` | Xếp hàng nguồn con, chạy tuần tự |
| `mergeMap` | Mỗi giá trị tạo một nguồn con | Có thể chạy nhiều nguồn con song song; kết quả có thể về khác thứ tự |
| `switchMap` | Mỗi giá trị tạo một nguồn con | Unsubscribe nguồn con trước, chọn nguồn con mới nhất |
| `exhaustMap` | Mỗi giá trị tạo một nguồn con | Bỏ các giá trị mới cho đến khi nguồn con đang chạy complete |

**Khi request thứ hai cần kết quả của request thứ nhất**, `concat` thường chưa đủ vì nó không truyền giá trị A sang phép tạo B. Chọn `concatMap` hoặc `switchMap` tùy hành vi cần:

```ts
interface Config {
  tenantId: string;
}

function loadTenantCourses(http: HttpClient) {
  return http.get<Config>('/api/config').pipe(
    concatMap(config =>
      http.get<Course[]>('/api/courses', {
        params: { tenantId: config.tenantId }
      })
    )
  );
}
```

Đoạn mã trên chạy HTTP thứ hai với `tenantId` thực sự đến từ HTTP thứ nhất. Việc dùng `concatMap` hợp lý nếu ta muốn bảo đảm mỗi lần cấu hình phát giá trị sẽ được xử lý tuần tự; với luồng cấu hình liên tục và chỉ cần giá trị mới nhất, cần đánh giá `switchMap`.

## 6. Bốn tình huống biên quyết định nguồn sau có chạy hay không

### 6.1. Nguồn đầu tiên phát ít nhất một giá trị nhưng không complete

```ts
import { concat, interval, of } from 'rxjs';

const neverEnding$ = interval(1000); // Phát 0, 1, 2... không tự complete.
concat(neverEnding$, of('Nguồn B')).subscribe(console.log);

// 0, 1, 2, ...
// 'Nguồn B' không bao giờ được phát nếu không dừng nguồn đầu.
```

`concat` chờ **`complete`**, không phải `next` đầu tiên. Để chủ động giới hạn A rồi đi tiếp:

```ts
import { take } from 'rxjs';

concat(
  interval(1000).pipe(take(3)),
  of('Nguồn B')
).subscribe(console.log);

// 0, 1, 2, Nguồn B
```

Trong Angular, `FormControl.valueChanges`, `Subject`, `BehaviorSubject` và luồng sự kiện DOM thường **không tự complete trong suốt vòng đời giao diện**. Dùng trực tiếp chúng làm nguồn đầu của `concat` sẽ khiến các nguồn sau không được subscribe.

### 6.2. Nguồn rỗng, nguồn không bao giờ hoàn tất và nguồn phát lỗi

```ts
import { concat, EMPTY, NEVER, of, throwError } from 'rxjs';

concat(of('A'), EMPTY, of('B')).subscribe(console.log);
// A, B: EMPTY complete ngay, không có next.

concat(of('A'), NEVER, of('B')).subscribe(console.log);
// Chỉ A: NEVER không phát và không complete.

concat(
  of('A'),
  throwError(() => new Error('Nguồn lỗi')),
  of('B')
).subscribe({
  next: console.log,
  error: error => console.log('Lỗi:', error.message)
});
// A, Lỗi: Nguồn lỗi
// B không được subscribe.
```

Không thấy giá trị mới có thể vì nguồn đã complete rỗng, còn đang đợi, đã error, hoặc không bao giờ complete. Muốn chẩn đoán đúng cần quan sát **subscribe/complete/error/unsubscribe**, không chỉ log `next`.

### 6.3. Muốn lỗi ở A không chặn B: bắt lỗi ngay trong A

```ts
import { catchError, concat, of, throwError } from 'rxjs';

const safeA$ = throwError(() => new Error('A lỗi')).pipe(
  catchError(() => of('Dùng giá trị dự phòng cho A'))
);

concat(safeA$, of('B')).subscribe(console.log);
// Dùng giá trị dự phòng cho A
// B
```

`catchError` thay A bằng nguồn dự phòng và nguồn dự phòng complete, nên `concat` được phép chuyển sang B.

Nếu đặt `catchError` **ngoài** toàn bộ `concat(...)`, lỗi ở A sẽ làm chuỗi concat ban đầu kết thúc; Observable thay thế bên ngoài có thể phát giá trị dự phòng nhưng **không tự tiếp tục B**:

```ts
concat(
  throwError(() => new Error('A lỗi')),
  of('B')
).pipe(
  catchError(() => of('Dự phòng toàn chuỗi'))
).subscribe(console.log);
// Dự phòng toàn chuỗi
// Không có B.
```

### 6.4. Khi unsubscribe giữa chừng

Nếu subscription của `concat(A$, B$)` bị hủy khi A chưa complete, `concat` unsubscribe A và **không bao giờ subscribe B**. Nếu B đang chạy, unsubscribe đi tới B. Teardown của nguồn quyết định tác vụ gốc có được hủy hay không.

```ts
import { concat, interval, of, takeUntil, Subject } from 'rxjs';

const stop$ = new Subject<void>();
const result$ = concat(
  interval(1000),
  of('B')
).pipe(takeUntil(stop$));

const subscription = result$.subscribe(console.log);
stop$.next(); // Hủy toàn bộ chuỗi trước khi B được subscribe.
subscription.unsubscribe(); // Có thể gọi lại, không gây hại.
```

**Vị trí `takeUntil` rất quan trọng**:

```ts
// CẨN THẬN: stop$ khiến A complete, do đó concat sẽ bắt đầu B.
concat(
  interval(1000).pipe(takeUntil(stop$)),
  of('B')
);

// Nếu ý định là hủy toàn bộ chuỗi, đặt takeUntil ngoài concat:
concat(interval(1000), of('B')).pipe(takeUntil(stop$));
```

Trong ví dụ này, tín hiệu dừng ở nguồn A được coi là **complete bình thường** đối với `concat`. Do đó B sẽ được mở sau khi A complete. Đây là lỗi dễ gặp khi dùng chuỗi nối nguồn để điều khiển vòng đời.

## 7. Nguồn cold, hot, Promise: thứ tự subscribe chưa chắc là thứ tự khởi động

### Observable cold

Với `HttpClient.get()` của Angular, Observable HTTP thường **cold**: tạo Observable chưa gửi request; request bắt đầu khi subscribe. Vì vậy `concat(httpA$, httpB$)` sẽ gửi request B khi A complete (nếu A không lỗi).

```ts
function loadSequentially(http: HttpClient) {
  return concat(
    http.get<Course[]>('/api/courses?category=angular'),
    http.get<Course[]>('/api/courses?category=rxjs')
  );
}
```

Nếu hai request độc lập mà không có nhu cầu tuần tự, thực hiện song song bằng `forkJoin` hoặc `merge` có thể giảm thời gian chờ; `concat` được chọn khi yêu cầu **thứ tự bắt đầu** thật sự quan trọng.

### Observable hot

Một `Subject` có thể phát trước khi `concat` subscribe nó. Các giá trị đã phát **không được `Subject` mặc định lưu lại**:

```ts
import { concat, Subject, timer, map } from 'rxjs';

const hotEvents$ = new Subject<string>();
const first$ = timer(100).pipe(map(() => 'A hoàn tất'));

concat(first$, hotEvents$).subscribe(console.log);

hotEvents$.next('SỰ KIỆN SỚM'); // Chưa có subscriber vào hotEvents$.
// Sau khoảng 100 ms: "A hoàn tất", rồi concat mới subscribe hotEvents$.
setTimeout(() => hotEvents$.next('SỰ KIỆN SAU'), 150);
setTimeout(() => hotEvents$.complete(), 200);
// "SỰ KIỆN SAU" được phát vì lúc này concat đã subscribe hotEvents$.
```

Không dựa vào thứ tự subscribe để “xếp hàng” sự kiện hot. Nếu cần dữ liệu cũ, phải chủ động thiết kế lưu/replay phù hợp hoặc chuyển nguồn thành cold theo nghiệp vụ.

### Promise được khởi tạo từ trước

```ts
import { concat, defer, from, of } from 'rxjs';

const startedEarly = fetch('/api/courses'); // Fetch bắt đầu ngay.
const misleading$ = concat(of('Bước 1'), from(startedEarly));
// Thông báo vẫn theo thứ tự, nhưng request đã bắt đầu trước.

const lazy$ = concat(
  of('Bước 1'),
  defer(() => from(fetch('/api/courses')))
);
// Với defer, fetch mới được tạo khi nguồn thứ hai được subscribe.
```

`concat` chỉ sắp xếp **việc subscribe và thông báo từ Observable**. Nó không thể đưa một Promise đã chạy về trạng thái chưa bắt đầu. `defer` giúp trì hoãn việc *tạo* Promise; nhưng unsubscribe `from(Promise)` **không tự abort** công việc Promise gốc. Nếu cần hủy thật sự, dùng nguồn có teardown phù hợp (ví dụ `HttpClient`, hoặc `fetch` với `AbortController`).

## 8. Bài toán Angular: hiển thị cache rồi làm mới từ HTTP

Xét màn hình tìm khóa học. Người dùng nhập từ khóa; nếu đã có kết quả cache trong bộ nhớ, muốn **hiển thị cache ngay** và sau đó **cập nhật bằng HTTP mới**. Khi người dùng thay đổi từ khóa, request cũ phải bị hủy để không đưa dữ liệu sai vào giao diện.

Quy tắc trạng thái:

| Điều kiện | Trạng thái được phát |
| --- | --- |
| Query rỗng | `idle`, danh sách rỗng |
| Query hợp lệ, chưa có cache | `loading`, danh sách rỗng |
| Query hợp lệ, có cache | `cached`, danh sách cache (có thể đã cũ) |
| HTTP hoàn thành thành công | `success`, danh sách mới và cập nhật cache |
| HTTP thất bại | `error`, thông báo lỗi; giữ cache nếu đã có |

Trong **mỗi query**, `concat` nối *trạng thái ban đầu* và *trạng thái HTTP*. Giữa các query, `switchMap` bảo đảm chỉ query mới nhất được duy trì.

### 8.1. Ví dụ component standalone

Giả định Angular đã cấu hình `provideHttpClient()` và API `GET /api/courses?q=...` trả JSON kiểu `Course[]`.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, concat, distinctUntilChanged, map,
  of, startWith, switchMap, tap
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { status: 'idle'; courses: Course[] }
  | { status: 'loading'; courses: Course[] }
  | { status: 'cached'; courses: Course[] }
  | { status: 'success'; courses: Course[] }
  | { status: 'error'; courses: Course[]; message: string };

const idle: SearchState = { status: 'idle', courses: [] };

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
        @case ('idle') { <p>Nhập từ khóa để bắt đầu.</p> }
        @case ('loading') { <p>Đang tải khóa học...</p> }
        @case ('cached') { <p>Đang hiển thị dữ liệu lưu tạm; sẽ làm mới.</p> }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
        }
        @case ('success') { <p>Đã cập nhật từ máy chủ.</p> }
      }
      @for (course of current.courses; track course.id) {
        <p>{{ course.title }}</p>
      } @empty {
        @if (current.status === 'success') {
          <p>Không có kết quả phù hợp.</p>
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly cache = new Map<string, Course[]>();

  readonly query = new FormControl('', { nonNullable: true });

  readonly state$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(raw => raw.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query === '') {
        return of<SearchState>(idle);
      }

      const cached = this.cache.get(query);
      const provisional: SearchState =
        cached !== undefined
          ? { status: 'cached', courses: cached }
          : { status: 'loading', courses: [] };

      const fresh$ = this.http.get<Course[]>('/api/courses', {
        params: { q: query }
      }).pipe(
        tap(courses => this.cache.set(query, courses)),
        map((courses): SearchState => ({
          status: 'success', courses
        })),
        catchError(() => of<SearchState>({
          status: 'error',
          courses: cached ?? [],
          message: 'Không thể làm mới danh sách khóa học.'
        }))
      );

      return concat(
        of(provisional), // Phát ngay, rồi complete.
        fresh$          // Sau complete mới subscribe HTTP.
      );
    })
  );

  readonly state = toSignal(this.state$, {
    initialValue: idle
  });
}
```

**Diễn giải thứ tự:**

1. `FormControl.valueChanges` cung cấp từ khóa; `startWith` thêm giá trị hiện tại tại lúc subscribe.
2. `trim` và `distinctUntilChanged` tránh chạy lại nếu query đã chuẩn hóa không đổi.
3. `switchMap` ngoài hủy nhánh query cũ ngay khi query mới xuất hiện. Với `HttpClient`, unsubscribe request đang chạy sẽ yêu cầu hủy request phía client.
4. Cache dùng `Map` theo query; **mảng rỗng vẫn là một cache hit hợp lệ**, vì thế kiểm `cached !== undefined` chứ không kiểm `cached?.length`.
5. `concat(of(provisional), fresh$)` phát `loading` hoặc `cached` trước, rồi subscribe HTTP. `of` complete ngay nên HTTP bắt đầu sau lần phát trạng thái đó.
6. `tap` cập nhật cache khi có dữ liệu mới; `map` chuyển phản hồi thành `success`. `catchError` nằm ở nhánh HTTP để chuyển lỗi thành `error`, không làm mất khả năng nhận query sau.
7. `toSignal` subscribe vào `state$` trong injection context, để template đọc `state()` và tự dọn subscription khi component bị hủy.

Đây là cache **trong bộ nhớ của component**, không phải cơ chế lưu bền hoặc cache xuyên phiên. Khi component được tạo lại, dữ liệu cache mất. Trong sản phẩm thật, có thể chuyển cache sang service/store và có chiến lược hết hạn, refresh, phân quyền theo người dùng.

**Lưu ý tinh tế:** luồng `switchMap` mới sẽ ngăn kết quả HTTP cũ truyền đến `tap` trong chuỗi này sau khi request bị hủy; nhưng với tác vụ ghi đã thực hiện trên máy chủ, unsubscribe không đồng nghĩa hoàn tác. Ví dụ chỉ là GET tra cứu.

### 8.2. Nếu cache cũng bất đồng bộ

Khi dữ liệu cache nằm trong IndexedDB hoặc API đọc trả Promise, dùng `defer` để tạo Promise lúc subscribe:

```ts
import { catchError, concat, defer, from, map, of } from 'rxjs';

// Giả định readCachedCourses(query) trả Promise<Course[] | undefined>.
const cached$ = defer(() => from(readCachedCourses(query))).pipe(
  map((courses): SearchState =>
    courses !== undefined
      ? { status: 'cached', courses }
      : { status: 'loading', courses: [] }
  ),
  catchError(() => of<SearchState>({
    status: 'loading', courses: []
  }))
);

const fresh$ = http.get<Course[]>('/api/courses', {
  params: { q: query }
}).pipe(
  map((courses): SearchState => ({ status: 'success', courses }))
);

const stages$ = concat(cached$, fresh$);
```

Đây là mẫu khái niệm dùng trong service/method có sẵn `query`, `http` và `readCachedCourses`. `fresh$` chỉ được subscribe sau khi `cached$` complete. Nếu cache Promise không bao giờ settle, HTTP sẽ không bắt đầu; nếu cache lỗi và không có `catchError` nội bộ, HTTP sẽ không được subscribe. Việc unsubscribe `from(Promise)` không tự hủy tác vụ cache gốc nếu API cache không hỗ trợ hủy.

Không phải hệ thống nào cũng cần chờ đọc cache xong mới gọi HTTP. Nếu cần tải song song để giảm thời gian chờ, hãy chọn một cấu trúc khác và quy định rõ thứ tự hiển thị; `concat` phù hợp khi **thứ tự giai đoạn là yêu cầu**.

## 9. NgRx Effects: action thông báo trước, action kết quả sau

NgRx Store quản lý trạng thái toàn ứng dụng bằng action và reducer; reducer chuyển state **đồng bộ, thuần**. Effect dùng RxJS để xử lý công việc bất đồng bộ, phát thêm action cho reducer.

Ví dụ một action tìm kiếm cần phát `searchLoading` trước khi chạy HTTP, sau đó phát `searchSucceeded` hoặc `searchFailed`. `concat` bảo đảm luồng loading complete trước khi subscribe luồng HTTP.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import { catchError, concat, map, of, switchMap } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

export const searchRequested = createAction(
  '[Courses Page] Search Requested',
  props<{ query: string }>()
);
export const searchLoading = createAction(
  '[Courses API] Search Loading',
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
      concat(
        of(searchLoading({ query })),
        this.http.get<Course[]>('/api/courses', {
          params: { q: query }
        }).pipe(
          map(courses => searchSucceeded({ query, courses })),
          catchError(() => of(searchFailed({
            query, message: 'Không tải được khóa học.'
          })))
        )
      )
    )
  ));
}
```

- `of(searchLoading(...))` phát action loading đồng bộ rồi complete.
- `concat` sau đó subscribe HTTP và chuyển action kết quả khi có response.
- `switchMap` bên ngoài xử lý action tìm kiếm mới bằng cách unsubscribe nhánh HTTP cũ; nó không điều khiển thời điểm phát action mới từ component.
- `catchError` nằm trong HTTP để Effect vẫn nhận lần tìm kiếm tiếp theo sau một lỗi.

Nếu phải xử lý **lệnh ghi dữ liệu tuần tự** và không được bỏ lệnh, `concatMap` thường hợp lý hơn `switchMap`. Với thanh toán hoặc tạo giao dịch, phải bổ sung bảo vệ idempotency và xác nhận phía server; không xem unsubscribe là thao tác hoàn tác.

## 10. Kiểm thử thứ tự bằng marble test

`TestScheduler` cho phép mô phỏng thời gian ảo của RxJS và kiểm tra chính xác lúc chuyển từ nguồn A sang B. Ở đây dùng nguồn **cold** để phép thử chứng minh thời điểm subscribe.

### 10.1. Kiểm tra thứ tự phát và thời điểm subscribe

```ts
import { concat } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chỉ subscribe B sau khi A complete', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const sourceA$ = cold('a-b-|', {
      a: 'A1',
      b: 'A2'
    });
    const sourceB$ = cold('c-d|', {
      c: 'B1',
      d: 'B2'
    });

    const result$ = concat(sourceA$, sourceB$);

    expectObservable(result$).toBe('a-b-c-d|', {
      a: 'A1',
      b: 'A2',
      c: 'B1',
      d: 'B2'
    });

    expectSubscriptions(sourceA$.subscriptions).toBe('^---!');
    expectSubscriptions(sourceB$.subscriptions).toBe('----^--!');
  });
});
```

Trong biểu diễn marble:

- `a` được phát ở frame 0; `b` ở frame 2; A complete ở frame 4.
- Chỉ đến frame 4, `concat` mới subscribe B; vì B là cold, `c` phát ngay tại frame 4, `d` ở frame 6, rồi B complete tại frame 7.
- `^` biểu thị subscribe, `!` biểu thị unsubscribe/kết thúc subscription; hai kỳ vọng subscription kiểm tra đúng ranh giới.

Nếu chỉ kiểm tra dãy `A1, A2, B1, B2` mà không kiểm subscriptions, test có thể bỏ sót bug khởi động B quá sớm nhưng giữ kết quả lại.

### 10.2. Lỗi ở A ngăn subscribe B

```ts
it('không mở nguồn B nếu A error', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const error = new Error('A thất bại');
    const a$ = cold('a-#', { a: 'A' }, error);
    const b$ = cold('b|', { b: 'B' });

    expectObservable(concat(a$, b$)).toBe(
      'a-#', { a: 'A' }, error
    );
    expectSubscriptions(b$.subscriptions).toBe([]);
  });
});
```

Đây là hành vi đúng của `concat`: lỗi không phải là `complete`. Để B vẫn chạy, cần quyết định một chính sách khôi phục lỗi **bên trong A** như mục 6.3.

## 11. Kiểm thử Angular: cache xuất hiện trước HTTP, query mới hủy request cũ

Với component Angular ở mục 8, có thể dùng `HttpTestingController` để kiểm tra subscription HTTP và chuyển đổi trạng thái. Để test không phụ thuộc dữ liệu cache từ lần trước, tạo component mới cho mỗi test.

### 11.1. Cache ban đầu rồi dữ liệu mới

Ví dụ kiểm thử trực tiếp chuỗi logic hai giai đoạn:

```ts
import { provideHttpClient, HttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { concat, map, of } from 'rxjs';

interface Course { id: string; title: string; }
type Stage =
  | { status: 'cached'; courses: Course[] }
  | { status: 'success'; courses: Course[] };

it('phát cached trước rồi success sau khi HTTP trả về', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);

  const stages$ = concat(
    of<Stage>({
      status: 'cached',
      courses: [{ id: '1', title: 'Bản cache' }]
    }),
    http.get<Course[]>('/api/courses').pipe(
      map((courses): Stage => ({ status: 'success', courses }))
    )
  );

  const received: Stage[] = [];
  stages$.subscribe(stage => received.push(stage));

  expect(received.map(stage => stage.status)).toEqual(['cached']);

  const request = controller.expectOne('/api/courses');
  request.flush([{ id: '1', title: 'Bản mới' }]);

  expect(received.map(stage => stage.status)).toEqual([
    'cached', 'success'
  ]);
  expect(received[1].courses[0].title).toBe('Bản mới');
  controller.verify();
});
```

### 11.2. `switchMap` hủy chuỗi concat của query cũ

```ts
import { Subject, concat, of, switchMap, map } from 'rxjs';

it('hủy HTTP của query cũ khi query mới xuất hiện', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);
  const queries$ = new Subject<string>();

  const states$ = queries$.pipe(
    switchMap(query =>
      concat(
        of('loading:' + query),
        http.get<Course[]>('/api/courses', {
          params: { q: query }
        }).pipe(map(() => 'success:' + query))
      )
    )
  );

  const states: string[] = [];
  const subscription = states$.subscribe(value => states.push(value));

  queries$.next('old');
  const oldRequest = controller.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'old'
  );

  queries$.next('new');
  expect(oldRequest.cancelled).toBeTrue();
  const newRequest = controller.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'new'
  );
  newRequest.flush([]);

  expect(states).toEqual([
    'loading:old', 'loading:new', 'success:new'
  ]);

  subscription.unsubscribe();
  controller.verify({ ignoreCancelled: true });
});
```

Kết quả quan trọng: `concat` đảm bảo *loading trước result của cùng query*, còn `switchMap` đảm bảo *query mới thay thế luồng của query cũ*. Hai công cụ xử lý **hai quan hệ thứ tự khác nhau**.

## 12. Lỗi thường gặp trong dự án thực

| Cách dùng/suy luận | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| `concat(subject$, http$)` với `subject$` sống suốt ứng dụng | Subject có thể không bao giờ complete, HTTP không được subscribe | Dùng `take(1)` nếu chỉ cần một giá trị, hoặc chọn công cụ khác |
| “A đã phát nên B sẽ tự chạy” | `next` không phải `complete` | Quan sát completion thực tế |
| `concat(from(fetch(...)), other$)` để trì hoãn Fetch | Fetch được tạo và bắt đầu trước khi `concat` subscribe | Dùng `defer` hoặc tốt hơn là `HttpClient` Observable |
| `concat(A$.pipe(takeUntil(stop$)), B$)` để hủy mọi việc | Stop làm A complete, khiến B bắt đầu | Đặt `takeUntil(stop$)` ngoài toàn chuỗi |
| B là Subject hot đã phát sự kiện | Sự kiện trước lúc subscribe bị bỏ | Thiết kế nguồn replay/cold khi cần dữ liệu quá khứ |
| B phụ thuộc vào kết quả A nhưng dùng `concat(A$, B$)` | Không truyền kết quả A sang logic tạo B | Dùng `concatMap` hoặc higher-order mapping phù hợp |
| Dùng `merge` nhưng yêu cầu request theo thứ tự | Kết quả có thể về xen kẽ hoặc đảo thứ tự | Chọn `concat`/`concatMap` nếu cần tuần tự |
| Dùng `concat` cho hai GET độc lập cần nhanh nhất | Tổng thời gian có thể dài hơn tải song song | Cân nhắc `forkJoin` khi cần toàn bộ kết quả cuối |
| `catchError` ngoài chuỗi, mong vẫn chạy B | Lỗi đã kết thúc concat; B không được subscribe | Bắt lỗi trong nguồn A rồi chuyển thành nguồn hoàn tất |
| Dùng `concatMap` cho một inner Observable không complete | Các giá trị tiếp theo bị xếp hàng vô hạn | Giới hạn inner bằng `take`/`timeout` hoặc chọn chiến lược khác |
| Subscribe thủ công mà không dọn vòng đời | Timer, event hoặc HTTP có thể tiếp tục quá vòng đời component | Dùng `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` |
| Cho rằng unsubscribe có thể hoàn tác mutation server | Teardown phía client không chứng minh server dừng ghi | Dùng idempotency và xác minh trạng thái từ server |

## 13. Bài tập thực hành

### Bài 1 — Dự đoán log

Cho:

```ts
import { concat, of, EMPTY } from 'rxjs';

concat(
  of('A1', 'A2'),
  EMPTY,
  of('B')
).subscribe({
  next: console.log,
  complete: () => console.log('DONE')
});
```

Hãy ghi thứ tự log. Nếu thay `EMPTY` bằng `NEVER` thì điều gì thay đổi?

### Bài 2 — Vì sao HTTP thứ hai không chạy?

```ts
const updates$ = new BehaviorSubject('ready');
const result$ = concat(
  updates$,
  http.get('/api/profile')
);
```

Giải thích tại sao nguồn HTTP sau có thể không bao giờ bắt đầu. Đề xuất ít nhất hai cách sửa tùy yêu cầu: chỉ lấy snapshot ban đầu, hoặc cần theo dõi cập nhật liên tục.

### Bài 3 — Phân biệt chiến lược

Chọn công cụ phù hợp và giải thích:

1. Hiển thị dữ liệu cache hữu hạn, sau đó làm mới HTTP.
2. Gọi hai API độc lập và chỉ hiển thị khi cả hai hoàn tất.
3. Nhận một luồng đơn hàng, xử lý lần lượt từng đơn không bỏ sót.
4. Tìm kiếm tự động theo từ khóa mới nhất; request cũ phải bị hủy.
5. Ghép hai luồng trạng thái để mỗi khi nguồn nào đổi đều tính lại kết quả.

### Bài 4 — Phân biệt hủy toàn chuỗi với hoàn tất một nguồn

Cho `A$` là `interval(1000)`, `B$` là `of('B')`, `stop$` là Subject phát khi người dùng rời trang. So sánh hành vi của:

```ts
const first$ = concat(A$.pipe(takeUntil(stop$)), B$);
const second$ = concat(A$, B$).pipe(takeUntil(stop$));
```

Trường hợp nào có thể vẫn phát B ngay khi người dùng rời trang? Trường hợp nào hủy toàn bộ subscription?

### Bài 5 — Tự viết marble test

Nguồn cold A có marble `a-b-|`, nguồn cold B có marble `c-d|`. Dự đoán marble kết quả của `concat(A$, B$)` và thời điểm subscribe B. Sau đó sửa A thành `a-b-#` (error ở frame 4); B có được subscribe không?

### Gợi ý và đáp án tự đối chiếu

1. Với `EMPTY`: `A1, A2, B, DONE`; với `NEVER`: `A1, A2` và không phát B hay DONE vì nguồn giữa không complete.
2. `BehaviorSubject` phát giá trị hiện tại khi subscribe nhưng thường không tự complete. Nếu chỉ cần snapshot: `updates$.pipe(take(1))` trước `concat`. Nếu cần kết hợp cập nhật liên tục, hãy cân nhắc `combineLatest`/`switchMap` hoặc thiết kế luồng riêng thay vì chờ completion.
3. Lần lượt: (1) `concat`; (2) `forkJoin`; (3) `concatMap`; (4) `switchMap`; (5) `combineLatest`. Công cụ phải khớp cả yêu cầu thời gian lẫn chiến lược xử lý lỗi.
4. `first$` sẽ cho A complete khi stop, từ đó có thể subscribe và phát B. `second$` kết thúc cả chuỗi khi stop nên không khởi động B nếu A còn chạy.
5. Kết quả `a-b-c-d|`; B bắt đầu tại frame 4 (sau complete của A). Nếu A error ở frame 4, kết quả phát lỗi và B không được subscribe.

## 14. Ghi nhớ để áp dụng

**`concat` nối các nguồn theo thứ tự hoàn tất.** Bắt đầu nguồn kế tiếp là hành vi được kích hoạt bởi `complete` của nguồn trước. Nếu nguồn trước còn chạy vô hạn, đã lỗi, hoặc chưa complete, các nguồn sau có thể không bao giờ được subscribe.

Trong Angular, `concat` hữu ích cho các **giai đoạn hữu hạn** như cache → HTTP hoặc action loading → action kết quả. Dùng thêm `switchMap` khi sự kiện tìm kiếm mới cần hủy nhánh cũ, `concatMap` khi mỗi giá trị đầu vào cần tạo một công việc xếp hàng, và cơ chế quản lý subscription phù hợp với vòng đời component. Khi kiểm thử, đừng chỉ kiểm giá trị đầu ra: hãy xác minh cả **thời điểm subscribe, complete, error và hủy**.

## Tài liệu tham khảo

- [RxJS — concat](https://rxjs.dev/api/index/function/concat): ghép các Observable tuần tự theo tín hiệu complete.
- [RxJS — concatWith](https://rxjs.dev/api/operators/concatWith): pipeable operator nối thêm nguồn phía sau.
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap): xử lý các Observable con theo hàng đợi.
- [RxJS — merge](https://rxjs.dev/api/index/function/merge) và [forkJoin](https://rxjs.dev/api/index/function/forkJoin): so sánh với ghép song song và chờ kết quả cuối.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): kiểm tra thứ tự phát và thời điểm đăng ký bằng `TestScheduler`.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): Observable HTTP, nhiều lần subscribe và hủy request.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và quản lý vòng đời.
- [NgRx — Effects](https://ngrx.io/guide/effects): phát action kết quả từ công việc bất đồng bộ.
