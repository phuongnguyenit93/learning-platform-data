# delay, timeout và giới hạn thời gian chờ

Trong giao diện Angular, thời gian là một phần của luồng dữ liệu: người dùng nhập từ khóa liên tiếp, HTTP có thể trả lời chậm, một trạng thái tải cần hiển thị đúng lúc và request không được chờ vô hạn. Hai toán tử RxJS thường bị nhầm với nhau là **`delay`** và **`timeout`**. `delay` làm một thông báo xuất hiện **muộn hơn**; `timeout` đặt **giới hạn thời gian chờ thông báo** và phát lỗi hoặc chuyển sang nguồn dự phòng nếu giới hạn bị vượt quá.

Bài thuộc chương **Thời gian và scheduler** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Mục tiêu của bài này là sử dụng thời gian có chủ đích, biểu diễn trạng thái tải/lỗi rõ ràng và kiểm tra những hành vi phụ thuộc đồng hồ mà không chờ thời gian thực.

## 1. Mô hình thời gian của một Observable

Observable phát các thông báo `next(value)`, `error(error)` hoặc `complete()`. Một nguồn có thể không phát dữ liệu trong một khoảng thời gian dài; điều đó **chưa tự nói** nguồn đã lỗi hay hoàn thành. Toán tử thời gian thay đổi thời điểm một giá trị được chuyển tiếp hoặc quyết định khi nào cần xử lý trường hợp không có giá trị.

```text
Đăng ký                                      Thời gian →
t = 0       100 ms      300 ms       600 ms       900 ms

Nguồn:        A  -------------------- B ------------|
Sau delay(200):
                          A  -------------------- B --|
```

Sơ đồ chỉ mang tính minh họa thời điểm các thông báo `next`; `delay` không nhất thiết tạo khoảng cách cố định giữa hai giá trị. Nó dịch mỗi giá trị được phát sang muộn hơn một khoảng quy định.

| Nhu cầu | Công cụ phù hợp | Ý nghĩa |
| --- | --- | --- |
| Phát dữ liệu muộn hơn 300 ms | `delay(300)` | Dịch thời điểm quan sát giá trị |
| Đợi 300 ms **trước khi bắt đầu** gọi API | `timer(300).pipe(switchMap(() => api()))` | Trì hoãn khởi tạo công việc |
| Chờ tối đa 2 giây đến phản hồi đầu tiên | `timeout({ first: 2000 })` | Lỗi nếu chưa có thông báo `next` đầu tiên |
| Mỗi lần phát liên tiếp phải cách nhau dưới 1 giây | `timeout({ each: 1000 })` | Lỗi nếu nguồn im lặng quá lâu giữa các giá trị |
| Chờ tối đa 2 giây, sau đó trả trạng thái dự phòng | `timeout` kết hợp `catchError` hoặc `with` | Chuyển sang kết quả đã định nghĩa |
| Chỉ gọi tìm kiếm sau khi người dùng tạm ngừng nhập | `debounceTime(300)` | Bỏ các giá trị nhập bị thay thế trong thời gian đợi |
| Hủy request cũ ngay khi có truy vấn mới | `switchMap` | Tháo đăng ký nhánh bất đồng bộ cũ |

**Đơn vị số thời gian** của các toán tử này là mili giây. Bộ lập lịch và trạng thái hệ thống quyết định thời gian chạy thực tế; `300` là thời gian yêu cầu theo lịch, không phải cam kết chính xác tới mili giây trên mọi thiết bị.

## 2. `delay`: dịch thời điểm nhận thông báo

`delay(due)` trì hoãn việc chuyển tiếp những giá trị `next` đến subscriber. Nó **không thay đổi nội dung giá trị**, cũng không tạo thêm giá trị.

```ts
import { delay, of } from 'rxjs';

console.log('Trước subscribe');

of('Đã tải').pipe(
  delay(500),
).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Hoàn thành'),
});

console.log('Sau subscribe');
```

Theo trình tự thời gian thông thường:

```text
Trước subscribe
Sau subscribe
(khoảng 500 ms sau)
Đã tải
Hoàn thành
```

Cả `next` và việc hoàn thành đầu ra ở ví dụ này xuất hiện sau khoảng đợi. Nếu nguồn có nhiều giá trị, toán tử giữ thứ tự phát:

```ts
import { delay, of } from 'rxjs';

of('A', 'B', 'C').pipe(
  delay(300),
).subscribe(value => console.log(value));
```

`A`, `B` và `C` được phát gần nhau sau khoảng 300 ms, **không** cách nhau 300 ms. Nếu muốn lần lượt phát `A` lúc 300 ms, `B` lúc 600 ms và `C` lúc 900 ms, hãy dùng nguồn hoặc cơ chế lập lịch có nhịp phù hợp, không chỉ `delay(300)` trên `of(...)`.

### `delay` không trì hoãn việc subscribe hay gửi HTTP

```ts
import { delay } from 'rxjs';

// http được giả định là HttpClient được inject trong Angular.
const courses$ = http.get('/api/courses').pipe(
  delay(500),
);

courses$.subscribe(value => console.log(value));
```

Khi `subscribe`, `HttpClient` bắt đầu request theo cơ chế thông thường. `delay(500)` trì hoãn **phản hồi đến subscriber** sau khi request phát ra giá trị. Nó không có nghĩa “đợi 500 ms mới gửi request”.

Muốn thực sự trì hoãn **bắt đầu request**:

```ts
import { switchMap, timer } from 'rxjs';

const courses$ = timer(500).pipe(
  switchMap(() => http.get('/api/courses')),
);
```

Ở đây phải đợi `timer` phát `next` trước khi đăng ký vào HTTP Observable. Nếu người dùng rời màn hình hoặc thay truy vấn trước thời điểm đó và pipeline được hủy, request có thể chưa bao giờ được khởi tạo.

### Những trường hợp cần phân biệt

- `delay` chủ yếu trì hoãn các giá trị `next`. Khi nguồn đã hoàn thành, đầu ra đợi các giá trị đã lên lịch được chuyển tiếp trước khi hoàn thành; một nguồn hoàn thành rỗng như `EMPTY` không tự tạo giá trị để trì hoãn.
- Với RxJS thông dụng, **thông báo `error` được chuyển tiếp ngay**, không được biến thành một thành công muộn; đừng dùng `delay` để mô phỏng lỗi mạng sau đúng 500 ms.
- Hủy subscription **trước khi giá trị đã lên lịch được phát** sẽ ngăn giá trị đó đến observer.

Nếu cần tạo một **nguồn lỗi xảy ra sau thời gian đợi**, hãy trì hoãn việc bắt đầu nguồn lỗi bằng `timer`:

```ts
import { switchMap, throwError, timer } from 'rxjs';

const delayedFailure$ = timer(500).pipe(
  switchMap(() =>
    throwError(() => new Error('Không có phản hồi')),
  ),
);

delayedFailure$.subscribe({
  error: err => console.log(err.message),
});
```

## 3. `timeout`: đặt giới hạn cho sự im lặng của nguồn

Khác `delay`, `timeout` không làm giá trị đến trễ. Nó giám sát **khoảng thời gian chưa có thông báo phù hợp**. Nếu thời hạn bị vượt quá trước khi nguồn phát giá trị hoặc hoàn thành, RxJS mặc định phát **`TimeoutError`**, đồng thời hủy đăng ký nguồn đang theo dõi.

```ts
import { timer, timeout, TimeoutError } from 'rxjs';

// Nguồn sẽ chỉ phát giá trị sau 2.5 giây.
timer(2500).pipe(
  timeout({ first: 1000 }),
).subscribe({
  next: value => console.log('Nhận:', value),
  error: err => {
    if (err instanceof TimeoutError) {
      console.log('Quá 1 giây vẫn chưa nhận phản hồi');
    }
  },
});
```

Sau khoảng 1 giây, observer nhận `error` thay vì giá trị của `timer(2500)`. Subscription với timer gốc đã bị hủy nên timer không phát muộn vào observer đó.

### Phân biệt `first` và `each`

| Cấu hình | Áp dụng cho thông báo đầu tiên | Áp dụng sau từng `next` |
| --- | --- | --- |
| `timeout({ first: 2000 })` | Tối đa 2000 ms tới `next` đầu | Không đặt thêm giới hạn giữa các `next` |
| `timeout({ each: 2000 })` | Tối đa 2000 ms tới `next` đầu | Mỗi khoảng từ `next` trước tới `next` tiếp theo tối đa 2000 ms |
| `timeout({ first: 3000, each: 1000 })` | Lần đầu tối đa 3000 ms | Các lần kế tiếp tối đa 1000 ms |

`each` một mình cũng được áp dụng cho khoảng đợi đầu tiên. Với cấu hình có cả `first` lẫn `each`, sau khi nhận giá trị đầu tiên, đồng hồ theo `each` được đặt lại theo từng `next`. Khi nguồn `complete()` trước khi hết hạn, `timeout` hoàn thành bình thường.

Ví dụ **nguồn có phản hồi đầu tiên rất nhanh nhưng sau đó im lặng quá lâu**:

```ts
import { concat, of, switchMap, timer, timeout } from 'rxjs';

const messages$ = concat(
  of('Đã kết nối'),
  timer(3000).pipe(switchMap(() => of('Dữ liệu tiếp theo'))),
);

messages$.pipe(
  timeout({ first: 1000, each: 1000 }),
).subscribe({
  next: value => console.log('next:', value),
  error: err => console.log('error:', err.name),
});
```

Kết quả dự kiến: phát `'Đã kết nối'` ngay, sau đó khoảng 1 giây không có giá trị mới nên nhận `TimeoutError`. Thông báo `'Dữ liệu tiếp theo'` sau 3 giây **không đến** vì subscription của nguồn đã bị hủy.

### `timeout` không tự đặt hạn hoàn thành toàn tác vụ

Giả sử một stream cứ mỗi 800 ms phát một “heartbeat”, nhưng một công việc nghiệp vụ vẫn chưa hoàn thành sau 10 phút. `timeout({ each: 1000 })` sẽ **không** phát lỗi vì mỗi lần `next` đều đến trước hạn. Tương tự, `timeout({ first: 1000 })` chỉ bảo vệ lần nhận đầu và **không** theo dõi lúc nào stream cần `complete`.

Cần xác định đúng loại hạn:

- **Hạn chờ phản hồi đầu tiên:** dùng `first`.
- **Hạn chờ khoảng cách giữa hai giá trị:** dùng `each`.
- **Hạn hoàn thành của toàn công việc:** cần một deadline độc lập với các lần `next`; xem phần 8.

## 4. Phục hồi sau timeout: `catchError` và `with`

Mặc định `timeout` kết thúc luồng bằng `TimeoutError`. Ứng dụng thường phải chuyển sự kiện này thành trạng thái lỗi có thể hiển thị hoặc một kết quả dự phòng rõ ràng.

### 4.1. Dùng `catchError`

`catchError` giúp chuyển lỗi từ kênh `error` thành **giá trị trạng thái** mà giao diện có thể sử dụng. Nếu cần mọi thông báo đi qua một kiểu dữ liệu thống nhất, hãy chuyển giá trị thành trạng thái bằng `map` **trước** khi bắt lỗi:

```ts
import { TimeoutError, catchError, map, of, timer, timeout } from 'rxjs';

type LoadState =
  | { readonly status: 'loaded'; readonly value: number }
  | { readonly status: 'timeout' }
  | { readonly status: 'error' };

const state$ = timer(3000).pipe(
  timeout({ first: 1000 }),
  map((value): LoadState => ({ status: 'loaded', value })),
  catchError((err: unknown) => {
    const state: LoadState =
      err instanceof TimeoutError
        ? { status: 'timeout' }
        : { status: 'error' };

    return of(state);
  }),
);
```

Với trang có nút **Thử lại**, trạng thái `{ status: 'timeout' }` là một **giá trị mới qua `next`**; nó không có nghĩa nguồn HTTP bị lỗi đã tự phục hồi. Lần thử tiếp theo phải tạo/đăng ký vào yêu cầu mới.

### 4.2. Dùng `with` để chuyển sang Observable dự phòng

Cấu hình `timeout` hỗ trợ `with`, một hàm trả về Observable thay thế khi hết hạn:

```ts
import { of, timer, timeout } from 'rxjs';

const result$ = timer(3000).pipe(
  timeout({
    first: 1000,
    with: () => of(-1),
  }),
);

result$.subscribe({
  next: value => console.log('next:', value), // -1
  complete: () => console.log('complete'),
});
```

Khi timeout, RxJS hủy subscription nguồn cũ rồi đăng ký Observable từ `with`. Với `of(-1)`, observer nhận `-1` và `complete` thay vì nhận `TimeoutError`.

**Lựa chọn kỹ thuật:** `with` hữu ích khi fallback thực sự là một Observable phù hợp. Khi UI cần phân biệt rõ “không có dữ liệu”, “lỗi mạng” và “quá thời gian”, một kiểu kết quả có tag và `catchError` thường dễ theo dõi hơn giá trị đặc biệt `-1` dễ bị hiểu nhầm.

## 5. `delay` không thay `debounceTime`, `throttleTime` hoặc `auditTime`

Các toán tử thời gian có thể cùng nhận số mili giây nhưng ý nghĩa **khác nhau**.

Cho người dùng nhập ba chuỗi trong thời gian ngắn:

```text
Thời gian:      0ms       100ms       200ms                 600ms
Input:           "a"       "an"        "ang"
```

| Toán tử | Hành vi khái quát | Phù hợp khi |
| --- | --- | --- |
| `delay(300)` | Chuyển tiếp cả ba giá trị muộn hơn khoảng 300 ms | Muốn trì hoãn hiển thị hoặc lịch phát |
| `debounceTime(300)` | Chỉ phát `"ang"` nếu không có input mới suốt 300 ms sau đó | Chờ người dùng tạm ngừng gõ |
| `throttleTime(300)` | Theo cấu hình mặc định, phát giá trị đầu trong cửa sổ, bỏ những giá trị giữa cửa sổ | Giới hạn tần suất nhận sự kiện |
| `auditTime(300)` | Khi cửa sổ kết thúc, phát giá trị mới nhất nhận được trong cửa sổ | Lấy mẫu giá trị gần nhất theo từng đợt |
| `timeout({ each: 300 })` | **Phát lỗi** khi một khoảng không có giá trị vượt quá 300 ms | Phát hiện nguồn im lặng quá lâu |

`debounceTime` và `delay` không dùng thay nhau trong tìm kiếm. Đặt `delay(300)` trước HTTP chỉ khiến **mọi từ khóa** đến chậm hơn, chưa loại bỏ truy vấn trung gian. Đặt `debounceTime(300)` trước `switchMap` thường giảm số lần gọi API; nhưng khi request cũ đang chạy, nó chỉ bị hủy **khi truy vấn mới đi qua debounce**.

Nếu yêu cầu là **hủy request cũ ngay khi có sự kiện nhập mới**, hãy đặt thời gian chờ khởi tạo request **bên trong nhánh `switchMap` ngoài**:

```ts
import { switchMap, timer } from 'rxjs';

// query$ là Observable<string>, api.search(query) trả Observable HTTP.
const results$ = query$.pipe(
  switchMap(query =>
    timer(300).pipe(
      switchMap(() => api.search(query)),
    ),
  ),
);
```

Khi `query$` phát giá trị mới, `switchMap` ngoài hủy ngay cả nhánh đang chờ và request cũ đang chạy. Nhánh mới đợi 300 ms mới bắt đầu HTTP. Đây là một lựa chọn thiết kế khi ưu tiên chặn dữ liệu cũ cập nhật giao diện ngay lúc người dùng đổi truy vấn.

## 6. Đặt `timeout` ở đâu trong luồng HTTP?

Vị trí operator tạo khác biệt lớn về ý nghĩa của con số thời gian. Giả sử thời gian chờ tối đa dành **riêng cho HTTP** là 2 giây.

### 6.1. Giới hạn thời gian HTTP, không tính thời gian chờ trước đó

```ts
import { switchMap, timer, timeout } from 'rxjs';

const result$ = timer(300).pipe(
  switchMap(() =>
    http.get('/api/courses').pipe(
      timeout({ first: 2000 }),
    ),
  ),
);
```

Cách này đợi 300 ms mới đăng ký HTTP, sau đó cho HTTP tối đa 2 giây để phát giá trị đầu. Tổng thời gian từ khi vào nhánh có thể đạt khoảng 2,3 giây, chưa kể sai lệch lịch chạy.

### 6.2. Giới hạn cả thời gian chờ và HTTP

```ts
const result$ = timer(300).pipe(
  switchMap(() => http.get('/api/courses')),
  timeout({ first: 2000 }),
);
```

Ở đây `timeout` đặt ngoài nhánh timer nên ngân sách **2 giây bắt đầu từ lúc đăng ký result$**, bao gồm cả 300 ms đợi. Thời gian còn lại cho request thực tế có thể dưới 2 giây.

### 6.3. Đừng đặt timeout sau một state `loading` rồi tưởng đó là “chờ response đầu”

```ts
import { concat, of, timeout } from 'rxjs';

const wrongBudget$ = concat(
  of({ status: 'loading' }),
  http.get('/api/courses'),
).pipe(
  timeout({ first: 2000 }),
);
```

`of({ status: 'loading' })` phát `next` **ngay lập tức**. Bởi vậy `timeout({ first: 2000 })` đã thấy thông báo đầu tiên và **không còn giới hạn phần HTTP tiếp theo**. Nếu cần giới hạn HTTP, đặt `timeout({ first: 2000 })` **trong chính nhánh `http.get(...)`**, trước khi chuyển thành state `loaded`.

Đây là lỗi tinh tế: `timeout` đo thông báo của **Observable tại vị trí nó được đặt**, không phân biệt một thông báo đó là trạng thái giả lập hay phản hồi thật từ máy chủ.

## 7. Ví dụ Angular: tìm kiếm có trạng thái chờ, timeout và hủy request cũ

Ứng dụng minh họa trang tìm kiếm khóa học với các yêu cầu:

1. Người dùng nhập từ khóa; mỗi từ khóa mới thay thế nhánh tìm kiếm trước.
2. Sau 300 ms không bị thay thế, gọi HTTP tìm khóa học.
3. Từ khi bắt đầu HTTP, nếu quá 2 giây vẫn không có kết quả, phát trạng thái `timeout`.
4. Lỗi HTTP thông thường được phân biệt với timeout.
5. Khi component bị hủy, mọi timer và HTTP subscription liên quan đều được dọn.
6. Các trạng thái `idle`, `waiting`, `loading`, `loaded`, `timeout`, `error` được biểu diễn bằng dữ liệu rõ ràng để Angular cập nhật UI.

Hai endpoint trong bài là giả định; ứng dụng cần cấu hình `provideHttpClient()`.

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  TimeoutError, catchError, concat, distinctUntilChanged,
  map, of, startWith, switchMap, timer, timeout,
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type SearchState =
  | { readonly status: 'idle'; readonly courses: readonly Course[] }
  | { readonly status: 'waiting'; readonly courses: readonly Course[] }
  | { readonly status: 'loading'; readonly courses: readonly Course[] }
  | { readonly status: 'loaded'; readonly courses: readonly Course[] }
  | { readonly status: 'timeout'; readonly courses: readonly Course[] }
  | { readonly status: 'error'; readonly courses: readonly Course[] };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="query">Tìm khóa học</label>
    <input id="query" [formControl]="keyword" />

    @if (state().status === 'waiting') {
      <p>Đang chờ nhập xong...</p>
    }
    @if (state().status === 'loading') {
      <p>Đang tải...</p>
    }
    @if (state().status === 'timeout') {
      <p role="alert">Yêu cầu quá thời gian. Hãy thử lại.</p>
    }
    @if (state().status === 'error') {
      <p role="alert">Không tải được dữ liệu.</p>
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

  readonly keyword = new FormControl('', { nonNullable: true });
  readonly state = signal<SearchState>({ status: 'idle', courses: [] });
  readonly resultCount = computed(() => this.state().courses.length);

  constructor() {
    this.keyword.valueChanges.pipe(
      startWith(this.keyword.value),
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (query === '') {
          return of<SearchState>({ status: 'idle', courses: [] });
        }

        // Một truy vấn mới hủy toàn bộ nhánh cũ ngay lập tức.
        return concat(
          of<SearchState>({ status: 'waiting', courses: [] }),
          timer(300).pipe(
            switchMap(() =>
              concat(
                of<SearchState>({ status: 'loading', courses: [] }),
                this.http.get<readonly Course[]>('/api/courses', {
                  params: { q: query },
                }).pipe(
                  // Chỉ đo thời gian chờ response của HTTP.
                  timeout({ first: 2000 }),
                  map((courses): SearchState => ({
                    status: 'loaded', courses,
                  })),
                  catchError((err: unknown) => {
                    const status =
                      err instanceof TimeoutError ? 'timeout' : 'error';
                    return of<SearchState>({ status, courses: [] });
                  }),
                ),
              ),
            ),
          ),
        );
      }),
      // Đặt cuối chuỗi: hủy cả nhánh timer và HTTP bên trong.
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(nextState => this.state.set(nextState));
  }
}
```

Diễn biến khi người dùng nhập `"ang"`:

```text
t = 0 ms:   query = "ang"       → state waiting
t = 300 ms: bắt đầu HTTP       → state loading
t < 2300 ms: HTTP có response → state loaded
hoặc
t ≈ 2300 ms: chưa có response  → state timeout
```

Các mốc là **minh họa** khi không có truy vấn mới và timer chạy đúng lịch; chúng không phải deadline tuyệt đối của hệ điều hành.

Nếu người dùng thay `"ang"` thành `"angular"` ở t = 400 ms khi request đầu vẫn chạy, `switchMap` ngoài hủy request `"ang"` trước khi tạo nhánh của `"angular"`. Kết quả của request cũ không còn được chuyển đến subscriber đang cập nhật state; Angular `HttpClient` thường abort request phía client khi hủy subscription. Máy chủ vẫn có thể đã bắt đầu xử lý, nên **hủy subscription không có nghĩa thao tác phía server đã bị hoàn tác**.

Lỗi được bắt **trong Observable HTTP**. Một request timeout hoặc lỗi không làm chết luồng `valueChanges`, nên lần nhập mới vẫn có thể tìm kiếm tiếp. Các giá trị dẫn xuất như `resultCount` dùng `computed`; không cần duy trì riêng một biến đếm cập nhật thủ công.

### Giới hạn của ví dụ

Mẫu trên là tìm kiếm từ khóa tự động. Sau timeout, nếu người dùng **giữ nguyên từ khóa** rồi bấm nút Thử lại, `distinctUntilChanged()` sẽ không tự phát lần tìm kiếm mới. Thực tế cần thiết kế thêm luồng `retryClick$`/action để kích hoạt yêu cầu mới với cùng từ khóa, hoặc cung cấp một hàm retry rõ ràng. Không nên giả định một lần click Retry tương đương với việc thay đổi input.

## 8. Giới hạn tổng thời gian hoàn thành cả một tác vụ

`timeout({ first })` chỉ quan sát lần phát đầu; `timeout({ each })` chỉ giới hạn khoảng cách giữa các lần phát. Nếu một nhiệm vụ phát **các bản tin tiến độ đều đặn** nhưng không bao giờ `complete`, cả hai cơ chế có thể không đáp ứng yêu cầu **“tác vụ phải kết thúc trong 5 giây”**.

Để giới hạn **tổng thời gian từ khi đăng ký**, có thể tạo một notifier độc lập phát lỗi khi hết ngân sách:

```ts
import { mergeMap, takeUntil, throwError, timer } from 'rxjs';

function withTotalDeadline<T>(
  source$: import('rxjs').Observable<T>,
  milliseconds: number,
) {
  const deadline$ = timer(milliseconds).pipe(
    mergeMap(() =>
      throwError(() => new Error('Đã vượt tổng thời gian cho phép')),
    ),
  );

  // Notifier phát error => takeUntil chuyển tiếp error và hủy source$.
  return source$.pipe(takeUntil(deadline$));
}
```

Ví dụ:

```ts
import { interval, take } from 'rxjs';

const progress$ = interval(400).pipe(take(30));
// Phát đều trong nhiều giây rồi mới complete.

withTotalDeadline(progress$, 2000).subscribe({
  next: progress => console.log('Tiến độ:', progress),
  error: err => console.log('Thất bại:', err.message),
  complete: () => console.log('Hoàn tất trong thời hạn'),
});
```

Sau khoảng 2 giây nếu source chưa hoàn thành, deadline phát `error`, `takeUntil` truyền lỗi và dọn đăng ký nguồn. Nếu tiến độ kết thúc sớm hơn, subscription của deadline cũng được dọn.

Nếu yêu cầu chỉ là **dừng lặng lẽ** mà không coi quá hạn là lỗi, có thể dùng `takeUntil(timer(2000))`. Tuy nhiên `takeUntil` phát `complete` khi timer báo hết hạn, khiến observer không tự phân biệt giữa **hoàn thành tự nhiên** và **bị cắt vì deadline**. Đối với nghiệp vụ cần xác định thành công/thất bại, hãy truyền một trạng thái hoặc lỗi có ý nghĩa thay vì hiểu mọi `complete` là thành công.

## 9. Scheduler: ai quyết định khi tác vụ được lên lịch?

Scheduler trong RxJS quy định **khi nào và trên cơ chế nào công việc được thực thi**. Các toán tử dùng thời gian như `delay`, `timer`, `timeout` có thể dựa vào scheduler để sắp xếp thông báo theo lịch.

| Scheduler/cơ chế | Đặc điểm | Khi nào cần quan tâm |
| --- | --- | --- |
| `asyncScheduler` | Thường dùng tác vụ theo thời gian bất đồng bộ; là mặc định cho nhiều toán tử thời gian | `delay(300)`, `timer(300)`, `timeout(...)` |
| `asapScheduler` | Lên lịch sớm theo cơ chế tác vụ bất đồng bộ được ưu tiên | Phân tích thứ tự thực thi; không thay thế deadline HTTP |
| `queueScheduler` | Xử lý theo hàng đợi đồng bộ trong cách dùng phổ biến | Kiểm soát thứ tự công việc đồng bộ |
| `animationFrameScheduler` | Lên lịch theo nhịp vẽ của môi trường hỗ trợ animation frame | Cập nhật giao diện cần phối hợp render |
| `TestScheduler` | Dùng **thời gian ảo** trong bài kiểm thử RxJS | Kiểm tra delay/timeout mà không chờ mili giây thật |

Chọn scheduler **không** tự tạo chính sách hủy request, không xử lý lỗi HTTP và không chuyển state thành công. Ví dụ `delay(300, scheduler)` vẫn có ý nghĩa **trì hoãn giá trị 300 đơn vị thời gian của scheduler**, không làm request bắt đầu trễ nếu HTTP đã được đăng ký.

Với `TestScheduler.run`, ký hiệu marble thường tương ứng **1 frame = 1 ms** của thời gian ảo. Nhờ đó có thể kiểm thử hành vi ở 2.000 ms mà không tốn 2 giây thực, đồng thời tránh kiểm thử “chạy được trên máy tôi nhưng đôi khi fail trên CI”.

## 10. Kiểm thử `delay` và `timeout` với TestScheduler

Ví dụ dưới dùng cú pháp assertion của Jasmine/Jest (`expect(actual).toEqual(expected)`), `TestScheduler` trong `rxjs/testing` và nguồn `cold` để điều khiển lịch phát.

### 10.1. `delay` dịch giá trị

```ts
import { delay } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  // Nguồn phát a ở frame 0, complete ở frame 1.
  const source$ = cold('a|', { a: 'A' });

  // a được trì hoãn 3 frame; completion đợi giá trị này.
  expectObservable(source$.pipe(delay(3))).toBe('---(a|)', {
    a: 'A',
  });
});
```

`---(a|)` nghĩa là `next('A')` và `complete` cùng frame 3.

### 10.2. `timeout` khi chờ giá trị đầu quá lâu

```ts
import { TimeoutError, catchError, of, timeout } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  const source$ = cold('----a|', { a: 1 });

  const monitored$ = source$.pipe(
    timeout({ first: 3 }),
    catchError((err: unknown) =>
      of(err instanceof TimeoutError ? 'timeout' : 'unexpected'),
    ),
  );

  // Frame 3: timeout xảy ra trước khi a đến ở frame 4.
  expectObservable(monitored$).toBe('---(t|)', { t: 'timeout' });
});
```

Nếu thay `source$` bằng một nguồn phát giá trị trước frame 3, timeout không xảy ra. Nếu source phát rồi complete bình thường trong thời hạn, subscriber nhận thông báo bình thường.

### 10.3. `each` bắt khoảng im lặng giữa hai giá trị

```ts
import { TimeoutError, catchError, of, timeout } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  // a ở frame 1, b ở frame 5.
  const source$ = cold('-a---b|', { a: 'A', b: 'B' });

  const monitored$ = source$.pipe(
    timeout({ first: 3, each: 2 }),
    catchError((err: unknown) =>
      of(err instanceof TimeoutError ? 'timeout' : 'unexpected'),
    ),
  );

  // a được phát frame 1, sau đó quá 2 frame im lặng.
  expectObservable(monitored$).toBe('-a-(t|)', {
    a: 'A',
    t: 'timeout',
  });
});
```

Marble `-a-(t|)` thể hiện `a` ở frame 1 và timeout ở frame 3. Nếu muốn đảm bảo nguồn bị hủy đúng lúc, bổ sung assertion trên `.subscriptions` bằng `expectSubscriptions`; đây là bằng chứng mạnh hơn cho việc cleanup ngoài quan sát giá trị.

### 10.4. Kiểm thử hủy request cũ

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  // A ở frame 0, B ở frame 3, outer complete frame 8.
  const queries$ = cold('a--b----|', { a: 'A', b: 'B' });

  const results$ = queries$.pipe(
    switchMap(query => cold('----x|', { x: query })),
  );

  // A đáng ra phát ở frame 4 nhưng bị B hủy tại frame 3.
  // Chỉ có B ở frame 7; toàn luồng complete frame 8.
  expectObservable(results$).toBe('-------b|', { b: 'B' });
});
```

Đoạn này kiểm tra cơ chế cancellation của `switchMap`, điều mà `delay` hoặc `timeout` tự chúng không thay thế. Với ứng dụng Angular có HTTP thật, `HttpTestingController` giúp mô phỏng request, phát phản hồi/lỗi và quan sát request đã bị hủy khi subscription bị teardown.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `delay(300)` để “đợi người dùng gõ xong” | Vẫn phát mọi truy vấn đã đi vào luồng | Dùng `debounceTime` hoặc `switchMap` với nhánh timer nếu cần hủy ngay |
| Đặt `delay` sau HTTP và tưởng request bắt đầu muộn | Request có thể đã gửi ngay khi subscribe | Đặt `timer` trước HTTP hoặc tạo Observable qua cơ chế trì hoãn subscribe |
| Dùng `timeout({ first: ... })` sau `startWith(loading)` | Giá trị `loading` làm thỏa điều kiện có thông báo đầu, HTTP có thể chờ mãi | Đặt timeout trên Observable HTTP trước khi thêm state `loading` |
| Chỉ đặt `timeout({ first: ... })` trên stream nhiều lần phát | Lần đầu đến đúng hạn, các khoảng im lặng sau không bị giám sát | Dùng thêm `each` nếu cần kiểm soát khoảng giữa các giá trị |
| Dùng `timeout({ each: ... })` để khống chế **tổng** thời gian | Nguồn liên tục phát tiến độ vẫn có thể chạy mãi | Tạo deadline độc lập tính từ khi bắt đầu tác vụ |
| Bắt timeout ở ngoài toàn bộ luồng tìm kiếm | Một lỗi có thể làm hoàn thành luồng lắng nghe input | Đặt `catchError` trong nhánh HTTP của `switchMap` |
| Tưởng timeout chỉ “báo cảnh báo” nhưng vẫn giữ nguồn cũ | RxJS thường hủy subscription nguồn khi timeout | Thiết kế retry hoặc fallback thành subscription mới |
| `takeUntil` đặt trước `switchMap` | Có thể không hủy ngay inner đang chạy | Đặt cơ chế hủy vòng đời ở cuối pipeline |
| Tưởng `unsubscribe` gọi `complete` | Không chạy logic chỉ đặt trong callback `complete` | Dùng teardown hoặc `finalize` khi cần cleanup |
| Kiểm thử bằng `setTimeout` thật | Test lâu, phụ thuộc CI/máy chạy | Dùng `TestScheduler` để đo thời gian ảo |
| Coi mọi lỗi HTTP là `TimeoutError` | UI hiện sai nguyên nhân và khó xử lý lại | Kiểm tra `err instanceof TimeoutError`, tách lỗi HTTP thông thường |
| Gọi `retry` vô hạn sau timeout | Có thể tạo vòng lặp request kéo dài | Đặt số lần thử lại và deadline theo nghiệp vụ |

## 12. Bài tập: giới hạn thời gian tìm kiếm nhiều lần

Một màn hình Angular có dữ kiện:

- `query$` lần lượt phát `"a"` ở t = 0 ms, `"an"` ở t = 100 ms và `"angular"` ở t = 250 ms.
- Mỗi lần tìm kiếm cần **đợi 300 ms sau sự kiện truy vấn mới nhất** trước khi bắt đầu HTTP.
- Nếu HTTP chưa có phản hồi đầu tiên trong **2.000 ms kể từ lúc đăng ký HTTP**, trạng thái phải chuyển thành `timeout`.
- Màn hình cần có state `idle`, `waiting`, `loading`, `loaded`, `timeout`, `error`.
- Khi người dùng rời trang, không còn timer/request nào được phép cập nhật state của màn hình.

**Yêu cầu:**

1. Giải thích vì sao `delay(300)` trên `query$` không đáp ứng yêu cầu bỏ các truy vấn cũ.
2. Đặt `timer(300)` và `switchMap` thế nào để nhánh `"a"` và `"an"` bị hủy trước khi tạo request?
3. Với truy vấn `"angular"`, giả sử không có truy vấn mới, thời điểm bắt đầu HTTP sớm nhất theo lịch là khi nào? Deadline 2.000 ms tương ứng thời điểm nào?
4. Chỉ ra vị trí đúng của `timeout({ first: 2000 })` và `catchError` so với `http.get`, `switchMap`.
5. Nếu HTTP phát một trạng thái tiến độ ngay rồi im lặng, vì sao `first` không đủ? Khi nào dùng `each`, khi nào dùng deadline toàn tác vụ?
6. Thiết kế ba kiểm thử: một truy vấn mới hủy request cũ, một request timeout, một lần lỗi rồi tìm kiếm tiếp thành công.
7. Giải thích vì sao chỉ gọi `complete` của Subject nguồn input không bảo đảm hủy ngay inner HTTP đang chạy.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `delay` chỉ dịch thời điểm các thông báo; nó không loại các từ khóa bị thay thế.
2. Dùng `query$.pipe(switchMap(query => timer(300).pipe(switchMap(() => api.search(query)))))`. Mỗi truy vấn mới hủy nhánh trước, bao gồm timer và HTTP nếu đã bắt đầu.
3. `"angular"` xuất hiện ở 250 ms, nên timer 300 ms đưa thời điểm đăng ký HTTP vào khoảng **550 ms**. Timeout 2.000 ms cho HTTP sẽ rơi vào khoảng **2.550 ms** nếu chưa có response.
4. Đặt `timeout({ first: 2000 })` trên Observable HTTP. `catchError` trong cùng nhánh request chuyển lỗi thành trạng thái, để outer `query$` vẫn lắng nghe.
5. `first` kết thúc nhiệm vụ giám sát khi đã nhận thông báo đầu tiên; `each` theo dõi khoảng giữa các thông báo. Nếu cần buộc **toàn tác vụ hoàn thành**, thêm deadline độc lập.
6. Marble test hoặc HTTP testing xác minh cancellation; TestScheduler kiểm tra mốc timeout; một test lỗi rồi phát truy vấn mới để xác nhận stream còn hoạt động.
7. Khi nguồn ngoài complete, `switchMap` có thể đợi inner đang chạy; phải hủy subscription đầu ra hoặc dùng `takeUntilDestroyed` sau `switchMap` để dừng ngay.

</details>

## Ghi nhớ

**`delay` làm thông báo đến muộn hơn, `timeout` giới hạn thời gian nguồn được phép im lặng và cancellation chấm dứt quyền nhận dữ liệu của một subscription.** Chúng giải quyết những vấn đề khác nhau. Khi xây dựng Angular app, hãy đặt thời hạn đúng phạm vi (response đầu, giữa các response hay toàn tác vụ), dùng `switchMap` cho kết quả tìm kiếm mới nhất, đặt xử lý lỗi tại nhánh request và gắn subscription với vòng đời component. `TestScheduler` giúp kiểm chứng chính xác những quyết định dựa trên thời gian.
