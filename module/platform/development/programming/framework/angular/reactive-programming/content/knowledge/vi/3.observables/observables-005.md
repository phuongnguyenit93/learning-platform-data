# Pipeable operators và cách ghép chuỗi xử lý

Trong Angular, dữ liệu hiếm khi đi thẳng từ nguồn đến giao diện. Một ô tìm kiếm có thể phát ký tự liên tục; ứng dụng cần chuẩn hóa từ khóa, bỏ giá trị trùng, đợi người dùng ngừng gõ, gọi API, chỉ giữ kết quả phù hợp và xử lý lỗi. **Pipeable operators** của RxJS giúp mô tả các bước đó thành một chuỗi biến đổi có thể đọc, tái sử dụng và kiểm thử.

Bài thuộc chương **Observable** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, tập trung vào tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**. Ngoài cách dùng từng toán tử, bài giải thích vì sao **thứ tự ghép toán tử** quyết định thời điểm phát giá trị, thời điểm hủy yêu cầu cũ, vòng đời đăng ký và chuyển đổi trạng thái.

## 1. Sau bài học, bạn làm được gì?

1. Mô tả chính xác vai trò của `source`, `pipe(...)`, operator và `subscribe`.
2. Ghép `map`, `filter`, `tap`, `distinctUntilChanged`, `scan`, `startWith` mà vẫn theo dõi được kiểu và giá trị từng bước.
3. Phân biệt `debounceTime`, `throttleTime`, `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` theo yêu cầu thời gian.
4. Biết đặt `catchError`, `retry`, `finalize` và điểm dọn subscription phù hợp.
5. Tích hợp chuỗi RxJS với `HttpClient`, Angular Signals và NgRx Effects; kiểm thử pipeline bằng `TestScheduler`.

## 2. Pipeable operator thực sự là gì?

`Observable<T>` biểu diễn một nguồn có thể phát nhiều giá trị (`next`), kết thúc thành công (`complete`), hoặc kết thúc vì lỗi (`error`). Một **pipeable operator** là hàm nhận một Observable nguồn và trả ra một Observable mới; các operator thường được sử dụng bằng `source$.pipe(op1(), op2(), ...)`.

```ts
import { filter, map, of, tap } from 'rxjs';

const numbers$ = of(1, 2, 3, 4);

const result$ = numbers$.pipe(
  filter(n => n % 2 === 0),   // 2, 4
  map(n => n * 10),           // 20, 40
  tap(n => console.log('Giữa pipeline:', n))
);

result$.subscribe({
  next: value => console.log('Kết quả:', value),
  error: error => console.error('Lỗi:', error),
  complete: () => console.log('Hoàn tất')
});
```

Kết quả theo thứ tự: `Giữa pipeline: 20`, `Kết quả: 20`, `Giữa pipeline: 40`, `Kết quả: 40`, `Hoàn tất`.

Mô hình dữ liệu:

```text
numbers$           filter(chẵn)         map(* 10)          tap(log)           subscriber
1, 2, 3, 4 ─────────> 2, 4 ─────────────> 20, 40 ──────────> 20, 40 ─────────> next(20), next(40)
                                                                                  complete()
```

Chú ý bốn điểm:

- **Thứ tự có ý nghĩa.** Toán tử sau nhận kết quả của toán tử trước, không mặc định nhận lại dữ liệu gốc.
- **`pipe` chưa phải `subscribe`.** Với nguồn *cold/lazy* như `of` hoặc Angular `HttpClient.get`, tạo pipeline không tự kích hoạt việc phát dữ liệu; đăng ký mới kích hoạt. Một `Subject` đã có nguồn đang chạy là trường hợp *hot* và không phụ thuộc vào một subscriber cụ thể để tồn tại.
- **Mỗi `subscribe` có vòng đời riêng.** Subscribe hai lần vào HTTP Observable cold thường thực hiện hai HTTP request. Nhiều subscribe không đồng nghĩa tự dùng chung kết quả.
- **Operator không đổi được quy luật của nguồn nếu bạn chưa yêu cầu.** `map` hay `filter` thường xử lý đồng bộ khi nguồn phát; `timer`, `debounceTime` và phản hồi HTTP có yếu tố lên lịch hoặc chờ đợi.

Trong TypeScript, phần lớn operator có thể hiểu như một phép đổi kiểu `Observable<A> → Observable<B>`. Chẳng hạn `map((n: number) => String(n))` chuyển luồng số thành luồng chuỗi; TypeScript suy luận kiểu của toán tử kế tiếp từ kết quả này.

## 3. Bản đồ toán tử thường gặp

| Nhu cầu | Toán tử | Hành vi chính |
| --- | --- | --- |
| Biến đổi từng giá trị | `map` | 1 giá trị vào → 1 giá trị ra. |
| Giữ giá trị thỏa điều kiện | `filter` | Bỏ các lần phát không đạt điều kiện. |
| Quan sát/log không đổi giá trị | `tap` | Thực hiện tác dụng phụ; chuyển tiếp dữ liệu gốc. |
| Tính kết quả tích lũy | `scan` | Cập nhật bộ tích lũy mỗi lần nguồn phát. |
| Phát giá trị khởi tạo | `startWith` | Phát giá trị ban đầu trước khi tiếp tục nguồn. |
| Loại phát liên tiếp trùng nhau | `distinctUntilChanged` | So sánh lần phát mới với lần đã phát trước đó. |
| Đợi nguồn ngừng phát một khoảng | `debounceTime` | Chỉ phát giá trị mới nhất sau khoảng yên lặng. |
| Giới hạn tần suất phát | `throttleTime`, `auditTime` | Giảm tốc độ phát theo cửa sổ thời gian, với quy tắc chọn giá trị khác nhau. |
| Biến mỗi giá trị thành một luồng con | `switchMap` / `concatMap` / `mergeMap` / `exhaustMap` | Quyết định xử lý luồng con cũ và mới ra sao. |
| Ghép dữ liệu từ nhiều luồng | `combineLatestWith`, `withLatestFrom` | Dùng giá trị mới nhất từ luồng liên quan. |
| Khôi phục khi luồng lỗi | `catchError`, `retry` | Thay thế luồng lỗi hoặc thử subscribe lại. |
| Dọn tài nguyên sau kết thúc/hủy | `finalize` | Chạy khi complete, error hoặc unsubscribe. |
| Chia sẻ một subscription nguồn | `share`, `shareReplay` | Giúp nhiều subscriber dùng chung nguồn khi phù hợp. |

Phân biệt **creation function** với **pipeable operator**: `of(1, 2)`, `from(...)`, `timer(...)`, `combineLatest([...])` và `forkJoin({...})` tạo Observable; `map(...)`, `filter(...)`, `switchMap(...)`, `combineLatestWith(...)` là các hàm đưa vào `pipe(...)`.

## 4. Ghép toán tử đồng bộ: thay đổi một bước, kết quả thay đổi

Giả sử luồng gửi giá trị đơn hàng lần lượt là `100, 100, 200, 200, 50`. Chỉ ghi nhận những giá trị từ `100` trở lên, bỏ các giá trị liên tiếp trùng nhau, rồi cộng dồn:

```ts
import { distinctUntilChanged, filter, of, scan } from 'rxjs';

const totals$ = of(100, 100, 200, 200, 50).pipe(
  filter(amount => amount >= 100),             // 100, 100, 200, 200
  distinctUntilChanged(),                     // 100, 200
  scan((sum, amount) => sum + amount, 0)       // 100, 300
);

totals$.subscribe(value => console.log(value));
// 100
// 300
```

`scan` không giống `reduce`: `scan` phát giá trị tích lũy **sau mỗi lần nhận giá trị**; `reduce` chỉ phát khi nguồn hoàn tất. Đối với form, bảng điều khiển hay giỏ hàng cập nhật liên tục, `scan` thường hữu ích hơn.

Đổi vị trí `distinctUntilChanged()` xuống **sau** `scan(...)`:

```ts
const differentlyOrdered$ = of(100, 100, 200, 200, 50).pipe(
  filter(amount => amount >= 100),
  scan((sum, amount) => sum + amount, 0), // 100, 200, 400, 600
  distinctUntilChanged()                // 100, 200, 400, 600
);
```

Lúc này không còn giá trị liên tiếp trùng nhau *sau khi cộng dồn*, nên kết quả khác. **Operator xử lý đúng thứ bạn truyền cho nó**; người thiết kế pipeline phải quyết định trùng nhau là “trùng đầu vào”, “trùng đầu ra”, hay “trùng thuộc tính nào”.

### `distinctUntilChanged` với object

`distinctUntilChanged()` dùng so sánh `===` mặc định. Hai object có nội dung giống nhau nhưng tham chiếu khác nhau vẫn được xem là khác:

```ts
import { distinctUntilChanged, map, of } from 'rxjs';

const users$ = of(
  { id: 'u1', name: 'An' },
  { id: 'u1', name: 'An' },
  { id: 'u2', name: 'Bình' }
);

const uniqueById$ = users$.pipe(
  distinctUntilChanged((previous, current) => previous.id === current.id),
  map(user => user.name)
);
// "An", "Bình"
```

Nếu mục tiêu là bỏ lần phát trùng **sau phép chuẩn hóa chuỗi**, hãy đặt `map(value => value.trim().toLowerCase())` **trước** `distinctUntilChanged()`. Nếu muốn bỏ các giá trị đã từng xuất hiện ở mọi thời điểm, không chỉ liên tiếp, đó là yêu cầu khác và cần cơ chế lưu các giá trị đã thấy (ví dụ `distinct`, có cân nhắc bộ nhớ).

## 5. Toán tử thời gian: cùng luồng, khác cách chọn giá trị

Giả sử người dùng nhập tại các thời điểm tương đối: `0 ms: "a"`, `100 ms: "an"`, `200 ms: "ang"` và `700 ms: "angular"`.

- `debounceTime(300)` bỏ các giá trị trước khi chuỗi im lặng 300 ms; dự kiến phát `"ang"` vào khoảng 500 ms và `"angular"` vào khoảng 1000 ms, nếu luồng vẫn đang hoạt động.
- `throttleTime(300)` với cấu hình mặc định phát giá trị đầu cửa sổ rồi bỏ các giá trị tiếp theo trong cửa sổ; dự kiến phát `"a"` và `"angular"`.
- `auditTime(300)` chờ hết một cửa sổ kể từ lần phát mở cửa sổ và lấy giá trị mới nhất trong cửa sổ đó; dự kiến phát `"ang"` quanh 300 ms và `"angular"` quanh 1000 ms.

Những mốc trên là mô hình thời gian để học operator, không phải cam kết millisecond chính xác trên máy thật vì trình duyệt và scheduler còn quyết định lúc callback được chạy.

```ts
import {
  debounceTime, distinctUntilChanged, filter, map
} from 'rxjs';
import { FormControl } from '@angular/forms';

const search = new FormControl('', { nonNullable: true });

const query$ = search.valueChanges.pipe(
  map(value => value.trim()),
  distinctUntilChanged(),
  filter(query => query.length >= 2),
  debounceTime(300)
);
```

Pipeline trên chỉ phát các từ khóa từ hai ký tự, sau chuẩn hóa và chờ. Tuy nhiên, nếu người dùng xóa trắng ô nhập thì `filter` sẽ chặn giá trị rỗng, nên subscriber sẽ **không nhận được tín hiệu xóa kết quả**. Nếu cần đưa giao diện về `idle` khi ô rỗng, hãy xử lý nhánh rỗng trong `switchMap` hoặc dùng một pipeline điều khiển trạng thái rõ ràng như phần 7.

## 6. Higher-order mapping: một giá trị sinh ra một luồng mới

Điểm khác biệt cơ bản:

```ts
// map: number -> number
source$.pipe(map(value => value * 2));

// map với HTTP: string -> Observable<Course[]>
// Kết quả là Observable<Observable<Course[]>>, thường chưa phải thứ template cần.
queries$.pipe(map(query => http.get<Course[]>('/api/courses', {
  params: { q: query }
})));

// switchMap: string -> Observable<Course[]>, sau đó làm phẳng thành Observable<Course[]>
queries$.pipe(switchMap(query => http.get<Course[]>('/api/courses', {
  params: { q: query }
})));
```

`map` chỉ chuyển đổi giá trị; **higher-order mapping operators** vừa tạo Observable con vừa quản lý việc subscribe vào nó.

| Operator | Nếu tác vụ trước chưa xong mà có giá trị mới | Trường hợp nên chọn |
| --- | --- | --- |
| `switchMap` | Unsubscribe luồng con trước, chuyển sang luồng con mới | Tìm kiếm, chuyển trang chi tiết theo ID mới nhất. |
| `concatMap` | Đợi luồng con trước hoàn tất, sau đó xử lý tiếp theo thứ tự | Lưu từng thao tác cần giữ thứ tự. |
| `mergeMap` | Subscribe song song vào nhiều luồng con; kết quả có thể về khác thứ tự | Tải nhiều tài nguyên độc lập. Có thể giới hạn mức đồng thời. |
| `exhaustMap` | Bỏ qua giá trị mới trong khi luồng con đang chạy | Gửi form một lần, bỏ nhấn lặp khi request còn chạy. |

### Timeline tương phản

```text
Nguồn:        A -------- B ----- C ---------->
Mỗi request:  ------- (mất thời gian, thời lượng có thể khác nhau)

switchMap:    chạy A, A bị hủy khi B đến; B bị hủy khi C đến; chỉ tiếp tục C
concatMap:    A hoàn tất -> B bắt đầu -> B hoàn tất -> C bắt đầu
mergeMap:     A, B và C có thể chồng nhau; ai xong trước phát trước
exhaustMap:   trong khi A còn chạy, B và C bị bỏ qua; giá trị mới chỉ được nhận khi rảnh
```

Nhớ rằng `switchMap` **hủy subscription**. Với Angular `HttpClient`, unsubscribe một HTTP request đang chờ thường abort request phía client và ngăn response cũ cập nhật giao diện; không thể bảo đảm máy chủ đã dừng một thao tác ghi. Vì vậy đừng chọn `switchMap` để quản lý thanh toán hoặc ghi dữ liệu chỉ vì nó “hủy cái cũ”.

Nếu muốn giới hạn tải song song, `mergeMap(project, concurrency)` có tham số số tác vụ đồng thời tối đa:

```ts
import { from, mergeMap } from 'rxjs';

const ids = ['c1', 'c2', 'c3', 'c4'];
const details$ = from(ids).pipe(
  mergeMap(
    id => http.get<Course>('/api/courses/' + encodeURIComponent(id)),
    2 // tối đa hai HTTP request chạy đồng thời
  )
);
```

Tài nguyên trong ví dụ `http` và kiểu `Course` được giả định đã khai báo trong service/component. Kết quả của `mergeMap` không đảm bảo theo thứ tự `ids`; nếu thứ tự là yêu cầu, cân nhắc `concatMap` hoặc gắn ID vào kết quả và sắp xếp sau.

## 7. Ví dụ Angular: ghép pipeline tìm kiếm có trạng thái

Yêu cầu: nhập từ khóa, nhận `loading` ngay khi query có nghĩa thay đổi, đợi 300 ms trước khi gọi HTTP, **hủy cả lượt chờ và request cũ ngay lúc có query mới**, chuyển sang `success` hoặc `error`, và dọn subscription khi component bị hủy.

API giả định: `GET /api/courses?q=angular` trả về danh sách `Course[]`. Ứng dụng đã cấu hình `provideHttpClient()`.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { ReactiveFormsModule, FormControl } from '@angular/forms';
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
        @case ('idle') { <p>Hãy nhập từ khóa.</p> }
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
    startWith(this.query.value),              // có cả giá trị ban đầu
    map(raw => raw.trim()),
    distinctUntilChanged(),                  // bỏ query giống nhau liên tiếp
    switchMap(query => {
      if (query === '') {
        return of<SearchState>({ status: 'idle', courses: [] });
      }

      return timer(300).pipe(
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
          message: 'Không tải được khóa học.'
        })),
        startWith({
          status: 'loading',
          courses: []
        } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.state$, {
    initialValue: { status: 'idle', courses: [] } as SearchState
  });
}
```

### Đọc pipeline từ trái sang phải

1. `valueChanges` chỉ phát khi form control thay đổi, nên `startWith` bổ sung giá trị khởi tạo.
2. `map(trim)` và `distinctUntilChanged` loại những thay đổi không làm đổi query đã chuẩn hóa.
3. `switchMap` **bên ngoài** hủy Observable đang xử lý query trước ngay khi có query mới; query rỗng chuyển về `idle` tức thì.
4. `timer(300)` đợi đủ 300 ms. Nếu có query mới trong thời gian đó, `switchMap` ngoài hủy timer cũ nên không gửi HTTP cũ.
5. `switchMap` bên trong chuyển từ timer sang HTTP; khi API phản hồi, `map` đóng gói kết quả thành `success`.
6. `catchError` nằm trong nhánh request: lỗi một request thành `error`; luồng `valueChanges` bên ngoài vẫn hoạt động cho lần gõ tiếp theo.
7. `startWith(loading)` **ở cuối nhánh query** phát trạng thái loading ngay khi nhánh được subscribe, tức trước timer và HTTP. Nếu chuyển `startWith` ra ngoài toàn bộ pipeline, loading sẽ chỉ xảy ra khi luồng toàn thể được đăng ký lần đầu.
8. `toSignal` subscribe vào `state$` trong injection context của component, cung cấp trạng thái hiện tại cho template và mặc định tự dọn khi component bị hủy.

**Vì sao không mặc định viết `debounceTime(300), switchMap(http)`?** Cách đó hủy request cũ **sau khi query mới qua debounce**, tức request A vẫn có thể trả kết quả trong 300 ms người dùng đã bắt đầu nhập B. Đây vẫn là lựa chọn hợp lệ nếu sản phẩm chấp nhận kết quả A trong khoảng chờ. Ví dụ trên yêu cầu hủy tức thì, nên đặt `switchMap` ngoài `timer`.

### Trình tự dự kiến

| Thời điểm | Tác động | Trạng thái/phần việc |
| --- | --- | --- |
| `t = 0 ms` | Người dùng gõ `ang` | `loading`; timer A bắt đầu. |
| `t = 300 ms` | Không có query mới | HTTP A bắt đầu. |
| `t = 350 ms` | Người dùng đổi thành `angular` | Hủy HTTP A; `loading`; timer B bắt đầu. |
| `t = 650 ms` | Query B ổn định | HTTP B bắt đầu. |
| `t > 650 ms` | HTTP B trả kết quả | `success` với khóa học cho B. |
| B bất kỳ lúc nào | HTTP B trả lỗi | `error`; vẫn sẵn sàng nhận query mới. |
| Bất kỳ lúc nào | Người dùng xóa trắng | `idle` và hủy nhánh đang chạy. |

Điểm thiết kế đáng lưu ý: `timer` tạo độ trễ có chủ đích, trong khi HTTP có độ trễ do I/O. Pipeline vẫn là **reactive** vì mọi lần phát/đăng ký mới được nối thành quy tắc xử lý thống nhất.

## 8. Xử lý lỗi, retry và finalize: đặt ở đâu?

Observable có thể kết thúc bằng `complete` hoặc `error`; sau `error` nguồn subscription đó không tiếp tục phát các giá trị tiếp theo. Vì vậy, **vị trí `catchError` xác định phạm vi khôi phục**.

Ví dụ thường làm luồng tìm kiếm dừng sau lỗi đầu:

```ts
// DỄ SAI nếu muốn tiếp tục lắng nghe query mới:
const result$ = query$.pipe(
  switchMap(query => http.get<Course[]>('/api/courses', {
    params: { q: query }
  })),
  catchError(() => of<Course[]>([])) // outer stream được thay thế rồi complete
);
```

Sửa bằng cách bắt lỗi ở **Observable con**:

```ts
const result$ = query$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', {
      params: { q: query }
    }).pipe(
      catchError(() => of<Course[]>([]))
    )
  )
);
```

Mẫu sửa trên tiếp tục nhận query mới, nhưng trả `[]` khi lỗi khiến giao diện không phân biệt lỗi với “không có kết quả”. Ở ứng dụng thật, nên trả trạng thái `error` như phần 7 nếu UX cần thông báo.

### Retry một cách có kiểm soát

```ts
import { retry, catchError, of } from 'rxjs';

const resilient$ = http.get<Course[]>('/api/courses', {
  params: { q: 'angular' }
}).pipe(
  retry({ count: 2, delay: 500 }),
  catchError(() => of<Course[]>([]))
);
```

`retry({ count: 2, delay: 500 })` có thể tạo tổng cộng **3 lần subscribe/request** (lần đầu và tối đa hai lần thử lại), với 500 ms giữa các lần thử. Không tự động retry mọi lỗi hoặc mọi HTTP ghi: cần xét mã lỗi, độ an toàn lặp lại và tốc độ request. Khi luồng bị unsubscribe, các lần retry chưa diễn ra cũng được hủy theo subscription.

### `finalize` không chỉ chạy khi thành công

```ts
import { finalize } from 'rxjs';

const request$ = http.get<Course[]>('/api/courses').pipe(
  finalize(() => console.log('Request đã kết thúc hoặc bị hủy'))
);
```

`finalize` chạy khi `complete`, `error` **hoặc unsubscribe**. Đặt nó ở nhánh HTTP cho tài nguyên của request; đặt ở cuối luồng dài hạn của component thì thường chỉ chạy lúc ngắt subscription hoặc toàn bộ luồng kết thúc. Với tìm kiếm cạnh tranh, đừng viết `finalize(() => isLoading.set(false))` một cách máy móc: finalize của request A bị hủy có thể tắt loading trong khi request B vừa bắt đầu. Trạng thái từ một state machine/pipeline như phần 7 an toàn hơn.

## 9. Kết hợp nhiều nguồn: thời điểm nào được phát?

### `combineLatestWith`: nguồn nào đổi cũng có thể phát

```ts
import { combineLatestWith, map } from 'rxjs';

const filteredCourses$ = courses$.pipe(
  combineLatestWith(textFilter$),
  map(([courses, query]) =>
    courses.filter(course =>
      course.title.toLowerCase().includes(query.toLowerCase())
    )
  )
);
```

Sau khi **cả hai nguồn đã phát ít nhất một giá trị**, mỗi thay đổi của danh sách *hoặc* bộ lọc đều tính lại kết quả. Nếu một nguồn chưa phát, kết quả chưa phát; `startWith` có thể cung cấp giá trị ban đầu khi phù hợp.

### `withLatestFrom`: chỉ nguồn chính kích hoạt phát

```ts
const savePayload$ = saveClicks$.pipe(
  withLatestFrom(currentFormState$),
  map(([, form]) => form)
);
```

Chỉ lần nhấp lưu mới tạo payload. Thay đổi `currentFormState$` một mình không phát gì; nguồn phụ cũng phải từng phát ít nhất một giá trị.

### `forkJoin`: chờ các nguồn hoàn tất

```ts
import { forkJoin } from 'rxjs';

const dashboard$ = forkJoin({
  profile: http.get('/api/profile'),
  summary: http.get('/api/summary')
});
```

`forkJoin` phù hợp khi cần kết quả cuối của **tất cả** request một lần, vì nó phát khi tất cả nguồn đã hoàn tất; nếu một nguồn không bao giờ hoàn tất, `forkJoin` cũng không phát kết quả cuối. Nếu một nguồn hoàn tất mà chưa phát giá trị nào, `forkJoin` có thể hoàn tất mà không phát giá trị tổng hợp.

Với NgRx, các chuỗi kết hợp này thường được dùng trong Effects để ghép action với state hiện tại, nhưng cần để ý trường hợp subscriber chưa có giá trị, đặc biệt nếu tự tạo selector/stream.

## 10. Đăng ký, hủy và chia sẻ kết quả

### Một pipeline có thể tạo nhiều request

```ts
const courses$ = http.get<Course[]>('/api/courses');

courses$.subscribe();
courses$.subscribe();
// Thông thường: 2 request GET độc lập.
```

Nếu nhiều vị trí đồng thời dùng cùng một truy vấn và thật sự muốn chia sẻ kết quả, cân nhắc:

```ts
import { shareReplay } from 'rxjs';

const sharedCourses$ = http.get<Course[]>('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Khi hai subscriber cùng chờ request, `shareReplay` cho phép dùng chung một subscription và replay giá trị cuối cho subscriber đến sau. **Không mặc định biến nó thành cache vĩnh viễn**: Observable `sharedCourses$` sống bao lâu, nguồn có complete hay không, khi nào tái tạo Observable và có cần làm mới dữ liệu đều ảnh hưởng đến chính sách cache. Với nguồn vô hạn, `refCount: true` đặc biệt quan trọng để tránh giữ subscription nguồn khi không còn ai nghe; với request HTTP hữu hạn, nên cân nhắc nhu cầu làm mới dữ liệu và lỗi.

### Ba cách quản lý vòng đời trong Angular

| Cách | Khi nên dùng | Ai dọn subscription? |
| --- | --- | --- |
| `observable$ | async` trong template | Khi template chỉ cần stream để render | `AsyncPipe` tự subscribe và unsubscribe theo view. |
| `toSignal(observable$, { initialValue })` | Khi template/`computed` cần giá trị Signal hiện tại | Mặc định Angular dọn theo injection context tạo Signal. |
| `takeUntilDestroyed(destroyRef)` | Khi thực sự cần subscribe thủ công | Operator tự hoàn tất subscription khi `DestroyRef` bị hủy. |

Ví dụ subscribe thủ công đúng vòng đời:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Các dòng sau nằm bên trong class component/directive:
private readonly destroyRef = inject(DestroyRef);

initStream(): void {
  this.events$.pipe(
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(event => this.processEvent(event));
}
```

Đây là đoạn trích minh họa bên trong class; `this.events$` và `this.processEvent` là thành phần giả định đã khai báo. Đừng đặt `subscribe` vào `map` hoặc lồng `subscribe` bên trong một `subscribe` chỉ để gọi HTTP; lối viết đó khiến luồng con khó hủy và khó xử lý lỗi. `switchMap`, `mergeMap`, `concatMap` hoặc `exhaustMap` phù hợp hơn tùy hành vi mong muốn.

## 11. Pipeable operators trong NgRx Effects

NgRx quản lý trạng thái chia sẻ bằng **action → reducer → state**; reducer là phép chuyển trạng thái đồng bộ và thuần. **Effects** dùng RxJS để liên kết luồng action với HTTP và phát action thành công hoặc thất bại.

Ví dụ rút gọn khi feature đã định nghĩa action và đăng ký Effect:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';

// Giả định đã khai báo:
// searchCourses({ query: string })
// searchSucceeded({ courses: Course[] })
// searchFailed({ message: string })
// và interface Course.

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchCourses),
    switchMap(({ query }) =>
      this.http.get<Course[]>('/api/courses', {
        params: { q: query }
      }).pipe(
        map(courses => searchSucceeded({ courses })),
        catchError(() => of(searchFailed({
          message: 'Không tải được khóa học.'
        })))
      )
    )
  ));
}
```

Điểm cần nhớ: `ofType` lọc action, `switchMap` đổi action thành HTTP và hủy luồng con trước khi có **action mới**; `map` trả action kết quả; `catchError` bắt lỗi **bên trong** HTTP để Effect tiếp tục lắng nghe action. Nếu giao diện chỉ dispatch action sau 300 ms debounce, Effect không biết người dùng đã gõ tiếp trong khoảng đó; yêu cầu hủy tức thời phải được giải quyết tại nguồn phát action hoặc bằng sự kiện hủy phù hợp.

## 12. Kiểm thử pipeline theo thời gian bằng TestScheduler

Các toán tử thời gian và chuyển luồng không nên được xác nhận bằng `setTimeout` thật trong unit test. `TestScheduler.run(...)` cho phép mô phỏng virtual time và so sánh chuỗi phát bằng **marble diagram**.

### 12.1. Kiểm thử thứ tự lọc → bỏ trùng → cộng dồn

```ts
import { TestScheduler } from 'rxjs/testing';
import { distinctUntilChanged, filter, scan } from 'rxjs';

it('lọc trùng trước khi cộng dồn', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const input$ = cold('a-b-c-d-e|', {
      a: 100, b: 100, c: 200, d: 200, e: 50
    });

    const result$ = input$.pipe(
      filter(value => value >= 100),
      distinctUntilChanged(),
      scan((sum, value) => sum + value, 0)
    );

    expectObservable(result$).toBe('a---c----|', {
      a: 100, c: 300
    });
  });
});
```

Trong marble syntax, `-` là một frame thời gian ảo, các chữ cái đại diện lần phát, và `|` là complete. Đầu vào lần lượt phát tại frame 0, 2, 4, 6, 8; kết quả chỉ phát tại frame 0 và 4, sau đó complete ở frame 9.

### 12.2. Kiểm thử `switchMap` loại kết quả cũ

```ts
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs';

it('chỉ phát kết quả của query mới khi query cũ bị thay thế', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const query$ = hot('a--b----|', {
      a: 'ang',
      b: 'angular'
    });

    const response$ = query$.pipe(
      switchMap(query => cold('----x|', { x: query }))
    );

    expectObservable(response$).toBe('-------b|', {
      b: 'angular'
    });
  });
});
```

Request A được subscribe ở frame 0 và lẽ ra phát ở frame 4, nhưng query B đến ở frame 3 nên A đã bị unsubscribe. Request B phát ở frame 7. Không thấy `ang` trong kết quả; đó chính là hành vi cần kiểm thử.

**Các test ứng dụng Angular nên bổ sung:** xác nhận `HttpTestingController` thấy request cũ có `cancelled === true` khi đổi query; xác nhận query rỗng đưa state về `idle`; lỗi HTTP ra `error` nhưng lần nhập sau vẫn tìm kiếm được; tiêu hủy component chấm dứt subscription. Kết quả của bài test phụ thuộc vị trí `debounceTime`/`switchMap`, nên phải kiểm đúng hợp đồng thời gian thực tế của giao diện.

## 13. Lỗi thực hành thường gặp

| Cách viết hoặc suy luận | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Gọi `map` để trả về `http.get(...)` | Tạo Observable lồng nhau, chưa nhận trực tiếp dữ liệu HTTP. | Dùng higher-order mapping phù hợp. |
| Dùng `tap` để thay đổi dữ liệu thay vì `map` | Dễ tạo tác dụng phụ và kết quả khó đoán; `tap` vẫn phát giá trị ban đầu. | Dùng `map` cho biến đổi thuần, `tap` cho quan sát/side effect có kiểm soát. |
| `distinctUntilChanged()` với object mới mỗi lần | Phát object trùng nội dung vì so sánh tham chiếu. | Cung cấp comparator hoặc chiếu sang thuộc tính ổn định. |
| `filter(query => !!query)` trước xử lý trạng thái rỗng | Xóa hết từ khóa nhưng giao diện vẫn giữ kết quả cũ. | Xử lý query rỗng thành `idle`. |
| `catchError` ngoài pipeline dài hạn rồi trả `of([])` | Luồng bị thay thế và có thể complete sau lỗi đầu tiên. | Bắt lỗi trong nhánh HTTP. |
| `debounceTime` trước `switchMap` khi yêu cầu hủy tức thì | Request cũ vẫn còn được đăng ký trong lúc chờ debounce. | Đặt `switchMap` ngoài `timer` hoặc thiết kế cơ chế hủy sớm. |
| `subscribe` lồng trong `subscribe` | Khó kiểm soát thứ tự, lỗi và hủy luồng con. | Ghép bằng operator rồi subscribe tại ranh giới tiêu thụ. |
| Dùng `shareReplay` mà không nghĩ đến vòng đời | Cache cũ hoặc subscription sống quá lâu. | Xác định rõ phạm vi chia sẻ, `refCount` và chiến lược làm mới. |
| Không có handler lỗi hoặc trạng thái lỗi | Lỗi có thể làm kết thúc luồng/để UI thiếu thông báo. | Mô hình hóa `idle/loading/success/error` và phạm vi khôi phục. |

## 14. Bài tập tự luyện

**Bài 1 — Suy luận thứ tự.** Với nguồn `of(2, 2, 4, 3, 3, 6)`, dự đoán kết quả của hai pipeline sau, giải thích vì sao khác nhau:

```ts
const first$ = source$.pipe(distinctUntilChanged(), map(n => n % 2));
const second$ = source$.pipe(map(n => n % 2), distinctUntilChanged());
```

**Bài 2 — Thiết kế bộ lọc.** Có nguồn `query$` phát `' A '`, `'a'`, `'AB'`, `''`. Yêu cầu bỏ khoảng trắng, không phân biệt chữ hoa/thường, chỉ gọi HTTP khi query có ít nhất hai ký tự, nhưng xóa trắng phải đưa giao diện về `idle`. Viết chuỗi operator và lý giải vị trí của `filter` hoặc nhánh rỗng.

**Bài 3 — Chọn chiến lược.** Chọn `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` cho bốn tình huống: (a) tìm kiếm theo từ khóa mới nhất; (b) cập nhật lịch sử giao dịch phải giữ thứ tự; (c) lấy ảnh của nhiều bài viết độc lập, tối đa ba tác vụ song song; (d) bỏ nhấn nút gửi khi lần gửi trước đang chạy.

**Bài 4 — Vị trí xử lý lỗi.** Giải thích tại sao `catchError(() => of([]))` ở ngoài `switchMap` có thể khiến luồng tìm kiếm không nhận query tiếp theo. Sửa để lần nhập sau vẫn hoạt động và hiển thị đúng trạng thái lỗi.

**Bài 5 — Viết test ảo.** Tạo `TestScheduler` kiểm tra nguồn `a--b----|`, trong đó mỗi request mất bốn frame. Kết quả mong đợi với `switchMap` là gì? Nếu đổi thành `concatMap`, cách xử lý thứ tự và thời điểm phát khác nhau thế nào?

### Gợi ý tự đối chiếu

1. Pipeline đầu bỏ các phần tử bằng nhau liên tiếp trong nguồn, còn `2, 4, 3, 6` nên phát `0, 0, 1, 0` sau `map`. Pipeline sau tính số dư trước, nhận `0, 0, 0, 1, 1, 0` rồi bỏ giá trị dư trùng liên tiếp, nên chỉ phát `0, 1, 0`.
2. Chuẩn hóa `trim().toLowerCase()` trước `distinctUntilChanged()`; khi query rỗng thì phát `idle`, khi đủ dài thì gọi HTTP. Đừng chặn mất tín hiệu rỗng trước bước đổi state.
3. Tương ứng: (a) `switchMap`, (b) `concatMap`, (c) `mergeMap(project, 3)`, (d) `exhaustMap`; ở thao tác ghi vẫn cần cơ chế bảo vệ phía server.
4. Bắt lỗi trong Observable HTTP bên trong `switchMap`; nên chuyển lỗi thành state `error` thay vì giả làm kết quả rỗng.
5. `switchMap` hủy request A trước khi nó phát, chỉ nhận B. `concatMap` chạy A đến xong rồi mới bắt đầu B, nên có thể nhận cả hai theo thứ tự và hoàn tất muộn hơn.

## Tài liệu tham khảo

- [RxJS — Trang chính thức](https://rxjs.dev/): Observable, operator, tài liệu học và API reference.
- [RxJS — Operators](https://rxjs.dev/guide/operators): mục đích pipeable operator và cách phối hợp.
- [RxJS — Higher-order Observables](https://rxjs.dev/guide/higher-order-observables): các chiến lược chuyển Observable lồng nhau.
- [RxJS — Testing](https://rxjs.dev/guide/testing/marble-testing): `TestScheduler` và marble testing.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): Observable HTTP và hủy subscription.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và vòng đời subscription.
- [NgRx — Effects](https://ngrx.io/guide/effects): ghép luồng action với tác vụ bất đồng bộ.
