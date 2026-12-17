# Lấy giá trị từ Promise mà vẫn hiểu giới hạn hủy tác vụ gốc

Khi xây dựng ứng dụng Angular, bạn thường gặp API trả về `Promise<T>`: `fetch()` của trình duyệt, một thư viện SDK, hoặc một hàm `async` có sẵn. RxJS cho phép đưa kết quả đó vào pipeline Observable bằng `from(promise)`. Tuy nhiên, cần phân biệt thật rõ: **ngừng nhận kết quả**, **trì hoãn việc bắt đầu**, và **hủy tác vụ thực sự đang chạy** là ba hành vi khác nhau.

Bài thuộc chương **Nguồn và tạo luồng** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Nội dung kết nối cách tạo luồng từ Promise với mục tiêu tổ chức trạng thái, sự kiện trong Angular bằng **Signals, RxJS, NgRx**; phối hợp xử lý đồng bộ/bất đồng bộ; quản lý subscription; hủy yêu cầu cũ; và kiểm thử các chuyển đổi trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển `Promise<T>` thành `Observable<T>` với `from` và xử lý kết quả, lỗi, hoàn tất.
2. Giải thích vì sao `from(promise)` không tự hủy công việc bên trong Promise khi unsubscribe.
3. Phân biệt thời điểm tạo Promise giữa `from(loadData())` và `defer(() => from(loadData()))`.
4. Dùng `switchMap` để bỏ kết quả quá hạn, đồng thời biết lúc nào tác vụ gốc vẫn tiếp tục.
5. Thiết kế Observable thực sự yêu cầu hủy `fetch` bằng `AbortController`, hoặc chọn `HttpClient` của Angular.
6. Viết kiểm thử chứng minh cả hai điều: kết quả cũ bị bỏ và tác vụ có/không nhận được tín hiệu hủy.

## 2. Promise và Observable có hợp đồng khác nhau

Một `Promise<T>` đại diện cho **một kết quả cuối**: hoàn thành với `T` (fulfilled) hoặc thất bại với lý do lỗi (rejected). Promise không cung cấp phương thức `unsubscribe()` hay `cancel()` chuẩn. Gọi `resolve`/`reject` nhiều lần cũng không làm Promise phát nhiều giá trị.

Một `Observable<T>` có thể phát 0, 1 hoặc nhiều lần `next(value)`, rồi `complete()` hoặc `error(reason)`. Khi gọi `subscribe(...)`, bạn nhận được đối tượng `Subscription` với `unsubscribe()` để chấm dứt sự tham gia của subscriber vào luồng. Tùy cách **nguồn Observable được tạo**, thao tác hủy có thể dọn bộ hẹn giờ, gỡ event listener, abort network request hoặc chỉ bỏ các thông báo đến sau.

| Câu hỏi | Promise | Observable tạo bởi `from(promise)` |
| --- | --- | --- |
| Có thể có bao nhiêu giá trị kết quả? | Tối đa một kết quả fulfilled. | Phát một giá trị rồi complete, hoặc error nếu Promise rejected. |
| Khi nào công việc bắt đầu? | Do hàm tạo Promise/công việc gốc quyết định; thường bắt đầu ngay khi hàm được gọi. | `from` không điều khiển thời điểm công việc đã bắt đầu của Promise được truyền vào. |
| Có thể đăng ký nhiều người nhận? | Có thể gắn nhiều `then`/`catch`. | Có thể có nhiều subscriber vào cùng Observable. |
| `unsubscribe()` làm gì? | Không có API này. | Ngăn subscriber nhận `next/error/complete` về sau; **không tự hủy Promise gốc**. |
| Có thể dừng network/CPU đang chạy? | Chỉ nếu API gốc cung cấp cơ chế riêng, ví dụ `AbortSignal`. | Phụ thuộc vào teardown của nguồn; `from(promise)` riêng lẻ không có cơ chế abort. |

**Quy tắc nền tảng:** Cancellation là khả năng của **tác vụ gốc và giao thức điều khiển nó**, không phải tính năng tự phát sinh khi ta đổi kiểu biểu diễn sang Observable.

## 3. Lấy giá trị từ Promise bằng `from`

### 3.1. Ví dụ ngắn nhất

```ts
import { from, map } from 'rxjs';

const promise = Promise.resolve({ id: 'c1', title: 'Angular Signals' });
const course$ = from(promise).pipe(
  map(course => course.title)
);

course$.subscribe({
  next: title => console.log('Khóa học:', title),
  error: error => console.error('Lỗi:', error),
  complete: () => console.log('Hoàn tất')
});

// Khóa học: Angular Signals
// Hoàn tất
```

`from(promise)` nhận kết quả resolved, phát một lần `next`, rồi `complete`. Nếu Promise bị reject, Observable phát `error`. Dữ liệu giữ được kiểu TypeScript: `Promise<Course>` trở thành `Observable<Course>`.

Ngay cả khi Promise đã resolved, thông báo từ `from(Promise.resolve(...))` cũng được xử lý theo cơ chế microtask của Promise, không phải callback đồng bộ trong lời gọi `subscribe`:

```ts
import { from } from 'rxjs';

console.log('A');
from(Promise.resolve('B')).subscribe(value => console.log(value));
console.log('C');

// A
// C
// B
```

Không suy từ tên `Observable` rằng mọi nguồn đều bất đồng bộ. `of(1)` có thể phát đồng bộ khi subscribe; **đây là sự khác biệt của nguồn Promise**.

### 3.2. Khi Promise bị reject

```ts
import { catchError, from, of } from 'rxjs';

const data$ = from(
  Promise.reject(new Error('Dịch vụ không sẵn sàng'))
).pipe(
  catchError(error => {
    console.error('Không lấy được dữ liệu:', error);
    return of<string>('Giá trị dự phòng');
  })
);

data$.subscribe(value => console.log(value));
// Giá trị dự phòng
```

`catchError` nhận lỗi từ luồng, có thể trả một Observable thay thế. Trong bài toán giao diện, thường nên mô hình hóa trạng thái `error` thay vì dùng giá trị dự phòng có thể khiến người dùng hiểu nhầm là dữ liệu thật.

Nếu tạo Promise từ trước nhưng không gắn handler và nó reject **trước khi có subscription**, môi trường JavaScript có thể báo *unhandled rejection*. `from` không phải biện pháp thay thế cho việc quản lý vòng đời lỗi của tác vụ đã được kích hoạt từ trước.

## 4. Hiểu đúng thời điểm tạo công việc: `from` và `defer`

Một lỗi phổ biến là cho rằng việc tạo `Observable` bằng `from` sẽ khiến mọi thứ tự động trở thành *lazy*.

### 4.1. Truyền một Promise đã được tạo

```ts
import { from } from 'rxjs';

function loadCourses(): Promise<string[]> {
  console.log('Hàm loadCourses được gọi');
  return fetch('/api/courses')
    .then(response => {
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return response.json() as Promise<string[]>;
    });
}

const request$ = from(loadCourses()); // Hàm chạy ngay ở dòng này.

console.log('Observable đã tạo');
// Dù chưa gọi request$.subscribe(), fetch đã được khởi động.
```

Thứ tự đáng chú ý:

1. JavaScript tính đối số `loadCourses()` **trước** khi gọi `from(...)`.
2. `loadCourses()` tạo Promise và thực hiện `fetch`.
3. `from` chỉ bọc Promise đã có để phát kết quả cho subscriber tương lai.

Subscribe hai lần vào **cùng** `request$` ở ví dụ trên không tự tạo hai request mới, vì cả hai đang quan sát **cùng một Promise** đã được tạo. Đó là hành vi của mẫu này, không phải quy tắc chung cho mọi Observable.

### 4.2. Dùng `defer` để trì hoãn khởi tạo

```ts
import { defer, from } from 'rxjs';

const request$ = defer(() => from(loadCourses()));

console.log('Chưa có fetch');
const firstSubscription = request$.subscribe({
  next: courses => console.log('Lượt 1:', courses),
  error: console.error
});
// loadCourses() được gọi khi subscribe.

const secondSubscription = request$.subscribe({
  next: courses => console.log('Lượt 2:', courses),
  error: console.error
});
// Gọi loadCourses() thêm lần nữa: mỗi subscription một Promise mới.
```

`defer(factory)` gọi `factory` **khi có subscription**, nên có thể tạo một Promise mới cho mỗi lần đăng ký. Điều này hữu ích khi muốn một request khởi chạy đúng lúc có người tiêu thụ.

> **Giới hạn vẫn giữ nguyên:** `defer` điều khiển **lúc bắt đầu**, không tự thêm cách **dừng Promise sau khi bắt đầu**. Sau khi `loadCourses()` đã chạy, unsubscribe vẫn chỉ dừng việc chuyển kết quả tới subscriber, trừ khi hàm gốc hỗ trợ hủy.

| Cách viết | Thời điểm gọi hàm gốc | Mỗi subscriber tạo công việc mới? | Unsubscribe dừng Promise gốc? |
| --- | --- | --- | --- |
| `const p = load(); from(p)` | Khi gọi `load()` | Không; dùng chung `p` | Không |
| `from(load())` | Khi biểu thức tạo Observable được tính | Không, nếu dùng lại Observable đó | Không |
| `defer(() => from(load()))` | Khi mỗi subscriber đăng ký | Có, theo mặc định | Không |
| `new Observable(subscriber => { /* start + teardown */ })` | Khi mỗi subscriber đăng ký | Có, theo mặc định | **Có thể**, nếu teardown thực sự gọi API hủy của công việc gốc |

## 5. Hủy subscription không phải hủy Promise

Xét một tác vụ có bộ hẹn giờ một giây:

```ts
import { from } from 'rxjs';

function computeLater(): Promise<number> {
  return new Promise(resolve => {
    console.log('Bắt đầu công việc');
    setTimeout(() => {
      console.log('Công việc gốc vẫn hoàn tất');
      resolve(42);
    }, 1000);
  });
}

const subscription = from(computeLater()).subscribe({
  next: value => console.log('Subscriber nhận:', value),
  complete: () => console.log('Subscriber complete')
});

subscription.unsubscribe(); // Hủy ngay.

// Bắt đầu công việc
// (khoảng 1 giây sau)
// Công việc gốc vẫn hoàn tất
// KHÔNG có log "Subscriber nhận" hoặc "Subscriber complete".
```

Sau `unsubscribe()`, RxJS bỏ thông báo từ Promise đã hoàn tất. Nhưng `setTimeout` vẫn chạy vì Promise không cung cấp cho `from` cơ chế `clearTimeout`. Thay `setTimeout` bằng API ghi dữ liệu lên máy chủ hay công việc CPU sẽ còn nguy hiểm hơn: ngừng nhận kết quả không chứng minh rằng tác vụ bên ngoài đã dừng.

Có thể nhìn thành bốn lớp:

```text
Người dùng không cần dữ liệu cũ nữa
       |
       v
[1] Unsubscribe ─────────> không thông báo cho subscriber cũ
       |
       v
[2] Teardown nguồn ──────> có thể gỡ listener, hủy timer hoặc gửi tín hiệu abort
       |
       v
[3] API tác vụ gốc ──────> có hỗ trợ và thực sự tiếp nhận tín hiệu hủy?
       |
       v
[4] Hệ thống từ xa ──────> tác động đã ghi có thể vẫn tồn tại
```

Với `from(promise)`, chỉ lớp **[1]** được đảm bảo bởi unsubscribe. Lớp [2] và [3] cần cơ chế riêng; lớp [4] không thể suy ra từ client.

## 6. `switchMap` bỏ kết quả cũ, nhưng chưa chắc dừng tác vụ gốc

Ví dụ người dùng tìm khóa học: vừa gõ `"sig"` đã đổi thành `"signals"`. Nếu các request chạy song song, kết quả của `"sig"` có thể về muộn và ghi đè kết quả mới. `switchMap` giải quyết **việc chọn dữ liệu mới nhất** bằng cách unsubscribe Observable con trước khi có query tiếp theo.

```ts
import { Subject, defer, from, switchMap } from 'rxjs';

function searchLegacy(query: string): Promise<string[]> {
  // SDK cũ chỉ trả Promise; chưa có cancel() hoặc AbortSignal.
  return legacySdk.searchCourses(query);
}

const queries$ = new Subject<string>();

const results$ = queries$.pipe(
  switchMap(query =>
    defer(() => from(searchLegacy(query)))
  )
);

const subscription = results$.subscribe({
  next: courses => console.log('Kết quả hợp lệ:', courses),
  error: error => console.error(error)
});

queries$.next('sig');       // Bắt đầu Promise A.
queries$.next('signals');   // Unsubscribe luồng A; bắt đầu Promise B.
// Nếu A hoàn tất sau đó, kết quả A không được chuyển tới subscriber.
// Công việc của A trong SDK vẫn có thể đang chạy.

subscription.unsubscribe();
```

`defer` ở ví dụ này minh họa mỗi lần `switchMap` đăng ký là một lần gọi SDK. Có thể viết ngắn `switchMap(query => from(searchLegacy(query)))` vì callback của `switchMap` cũng chỉ chạy khi có query. Cả hai cách **đều không hủy công việc Promise gốc**.

So sánh đúng bản chất:

| Nguồn bên trong `switchMap` | Khi query mới đến | Tác vụ gốc |
| --- | --- | --- |
| `from(legacySdk.search(query))` | Subscriber cũ bị hủy; kết quả cũ bị bỏ | SDK Promise có thể tiếp tục chạy |
| `defer(() => from(fetch(url)))` | Subscriber cũ bị hủy; kết quả cũ bị bỏ | `fetch` có thể tiếp tục vì không truyền `AbortSignal` |
| Observable có teardown gọi `controller.abort()` | Hủy subscriber cũ và kích hoạt abort | `fetch` được yêu cầu hủy; request đang chạy có thể bị ngắt |
| `http.get(...)` của Angular `HttpClient` | Hủy subscriber cũ | Angular abort request đang chạy |

### Phân biệt thêm: chờ gõ ổn định với hủy ngay khi gõ

```ts
// Mẫu A: hủy HTTP/Promise cũ sau khi query mới qua debounce.
queries$.pipe(
  debounceTime(300),
  switchMap(query => from(searchLegacy(query)))
);

// Mẫu B: hủy luồng cũ ngay khi query mới xuất hiện,
// rồi chờ 300 ms mới bắt đầu công việc của query mới.
queries$.pipe(
  switchMap(query =>
    timer(300).pipe(
      switchMap(() => from(searchLegacy(query)))
    )
  )
);
```

Ở **mẫu B**, unsubscribe luồng cũ diễn ra ngay khi nhận query mới; nếu công việc cũ là Promise không thể hủy, nó vẫn chạy nhưng kết quả bị bỏ. `debounceTime` và `timer` chỉ thay đổi lịch bắt đầu, không thêm quyền abort cho SDK.

## 7. Khi API gốc hỗ trợ `AbortSignal`: kết nối teardown với `AbortController`

`fetch` có hỗ trợ hủy qua `AbortController`. Mỗi lần bắt đầu request, tạo **một controller riêng** rồi truyền `controller.signal` vào `fetch`. Khi RxJS unsubscribe, teardown của Observable gọi `controller.abort()`.

Ví dụ đầy đủ dùng trình duyệt hỗ trợ Fetch API:

```ts
import { Observable } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

export function searchCoursesFetch$(query: string): Observable<Course[]> {
  return new Observable<Course[]>(subscriber => {
    // Được tạo khi có subscribe; mỗi subscription có controller riêng.
    const controller = new AbortController();
    let settled = false;
    const url = '/api/courses?q=' + encodeURIComponent(query);

    void fetch(url, { signal: controller.signal })
      .then(async response => {
        // fetch không tự reject chỉ vì status HTTP là 404/500.
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }
        return (await response.json()) as Course[];
      })
      .then(courses => {
        settled = true;
        if (!subscriber.closed) {
          subscriber.next(courses);
          subscriber.complete();
        }
      })
      .catch((error: unknown) => {
        settled = true;
        // Khi bị abort do unsubscribe, subscriber đã đóng.
        if (!subscriber.closed) {
          subscriber.error(error);
        }
      });

    return () => {
      // Teardown chạy khi unsubscribe, complete hoặc error.
      // Không cần abort một request đã kết thúc.
      if (!settled) controller.abort();
    };
  });
}
```

Ở đây, **Observable tự quản lý nguồn**: phần thân `new Observable(...)` chỉ chạy khi subscribe; teardown được gắn vào cùng lần đăng ký. Nếu `switchMap` unsubscribe nó, controller của **request tương ứng** được abort. Một request khác có controller khác, nên không bị abort nhầm.

Khi abort một request `fetch` đang chạy, Promise liên quan thường reject với lỗi có tên `AbortError`. Nếu response đã nhận nhưng đang đọc body, việc đọc body cũng có thể bị ngắt. Nhánh `catch` vẫn phải xử lý rejection để tránh lỗi không được bắt. `subscriber.closed` bảo đảm không phát lỗi hoặc dữ liệu vào subscription đã dừng.

### Giới hạn ngay cả khi dùng `AbortController`

- `AbortController` chỉ có hiệu lực nếu **API gốc thực sự hỗ trợ và tuân theo `signal`**. Tạo controller nhưng không truyền signal vào tác vụ thì `abort()` không giải quyết được gì.
- Abort là **yêu cầu hủy phía client**; mạng hoặc server có thể đã nhận request. Đối với POST tạo đơn hàng/thanh toán, không coi abort là thao tác hoàn tác. Cần idempotency key, ràng buộc nghiệp vụ và xác nhận từ server.
- Không tái sử dụng một `AbortSignal` đã abort cho request mới; nó sẽ bị hủy ngay hoặc từ chối thực thi.
- Nếu SDK chỉ cung cấp Promise và không có `cancel`/`signal`, lớp bọc RxJS không thể tự tạo ra năng lực hủy tác vụ. Có thể **bỏ kết quả cũ** và/hoặc giới hạn tần suất tạo yêu cầu mới, nhưng không thể cam kết dừng phần việc gốc.

## 8. Với Angular HTTP: ưu tiên giữ `HttpClient` dưới dạng Observable

Khi chính ứng dụng kiểm soát việc gọi HTTP, Angular đã có `HttpClient` trả về Observable cold: request bắt đầu khi subscribe; unsubscribe sẽ abort request còn chạy. Ta không cần chuyển nó thành Promise rồi chuyển ngược lại.

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Subject, switchMap } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class CoursesSearchHttpService {
  private readonly http = inject(HttpClient);
  private readonly queries = new Subject<string>();

  readonly courses$ = this.queries.pipe(
    switchMap(query =>
      this.http.get<Course[]>('/api/courses', {
        params: { q: query }
      })
    )
  );

  search(query: string): void {
    this.queries.next(query);
  }
}

// Component subscribe vào courses$ (AsyncPipe/toSignal) trước,
// rồi gọi service.search('rxjs'), service.search('signals').
// Request 'rxjs' đang chạy sẽ được Angular abort khi 'signals' đến.
```

`inject(HttpClient)` nằm trong field initializer của service, một **injection context** hợp lệ. Ứng dụng cần cấu hình `provideHttpClient()`. Component nên dùng `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` để dọn subscription khi view bị hủy. Vì nguồn query là `Subject`, cần đăng ký trước khi gọi `search` nếu muốn nhận các kết quả tương ứng.

**Không nên làm vòng chuyển đổi vô ích:**

```ts
import { firstValueFrom, from } from 'rxjs';

// Minh họa trong hàm có đối số http: HttpClient:
function wrappedRequest$(http: HttpClient) {
  const promise = firstValueFrom(http.get<Course[]>('/api/courses'));
  return from(promise);
}

// Unsubscribe Observable returned bởi wrappedRequest$ không truyền
// tín hiệu hủy về lần subscribe mà firstValueFrom đã tạo cho HTTP.
```

`firstValueFrom` tự subscribe vào HTTP Observable để tạo Promise; việc unsubscribe khỏi `wrapped$` không phải API hủy subscription nội bộ đó. Nếu chỉ cần stream cho Angular, giữ `http.get(...)` và ghép trực tiếp các operator.

## 9. Angular hoàn chỉnh: chuyển Promise của SDK cũ thành trạng thái đọc bằng Signal

Trong nhiều dự án, bạn không có quyền sửa thư viện bên thứ ba. Một adapter trả Promise vẫn có thể được kết hợp với RxJS để **không hiển thị kết quả cũ**, dù bản thân SDK không hỗ trợ cancel.

Giả định API `GET /api/courses?q=...` trả JSON `Course[]`. Service dưới đây mô phỏng SDK Promise không nhận `AbortSignal`:

```ts
import { Injectable } from '@angular/core';

export interface Course {
  id: string;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class LegacyCoursesApi {
  async search(query: string): Promise<Course[]> {
    const response = await fetch(
      '/api/courses?q=' + encodeURIComponent(query)
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }
    return (await response.json()) as Course[];
  }
}
```

Component chuyển `valueChanges` sang Observable trạng thái, rồi gọi `toSignal` để template đọc giá trị hiện tại:

```ts
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, defer, distinctUntilChanged, from,
  map, of, startWith, switchMap, timer
} from 'rxjs';
import { Course, LegacyCoursesApi } from './legacy-courses-api';

type SearchState =
  | { status: 'idle'; courses: Course[] }
  | { status: 'loading'; courses: Course[] }
  | { status: 'success'; courses: Course[] }
  | { status: 'error'; courses: Course[]; message: string };

const initialState: SearchState = { status: 'idle', courses: [] };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Từ khóa
      <input [formControl]="query" />
    </label>

    @if (state(); as current) {
      @switch (current.status) {
        @case ('idle') { <p>Nhập từ khóa để tìm kiếm.</p> }
        @case ('loading') { <p>Đang tìm kiếm...</p> }
        @case ('error') { <p role="alert">{{ current.message }}</p> }
        @case ('success') {
          @for (course of current.courses; track course.id) {
            <p>{{ course.title }}</p>
          } @empty {
            <p>Không có kết quả.</p>
          }
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly api = inject(LegacyCoursesApi);
  readonly query = new FormControl('', { nonNullable: true });

  readonly state$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query === '') {
        return of<SearchState>(initialState);
      }

      return timer(300).pipe(
        switchMap(() =>
          defer(() => from(this.api.search(query)))
        ),
        map((courses): SearchState => ({
          status: 'success', courses
        })),
        catchError(() => of<SearchState>({
          status: 'error',
          courses: [],
          message: 'Không thể tải danh sách khóa học.'
        })),
        startWith({
          status: 'loading', courses: []
        } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.state$, {
    initialValue: initialState
  });
}
```

**Luồng hoạt động:**

1. Khi query mới xuất hiện, `switchMap` bên ngoài unsubscribe nhánh query cũ **ngay lập tức**.
2. `timer(300)` chưa hoàn tất thì request mới chưa được tạo. Nếu gõ tiếp trước 300 ms, timer cũ bị hủy.
3. Sau 300 ms, `defer` gọi `api.search(query)` và `from` chuyển Promise thành Observable.
4. Nếu Promise cũ đã bắt đầu rồi mới bị thay thế, kết quả của nó không còn được phát tới `state$`; **hàm `fetch` trong service cũ vẫn có thể tiếp tục** vì không có signal.
5. `catchError` nằm trong nhánh query để lỗi của một lần tìm kiếm thành `error` mà không kết thúc việc lắng nghe lần nhập tiếp theo.
6. `startWith({ status: 'loading' })` phát trạng thái loading ngay khi query hợp lệ, trước khi timer hoặc Promise hoàn thành. Query rỗng chuyển thẳng về `idle`.
7. `toSignal` tạo subscription trong ngữ cảnh component và mặc định dọn subscription khi component bị hủy; nó **không nâng cấp** năng lực hủy của Promise bên dưới.

Nếu SDK hỗ trợ `AbortSignal`, hãy thay adapter Promise bằng nguồn Observable có teardown như mục 7. Nếu trực tiếp gọi API HTTP trong Angular, nên dùng `HttpClient` như mục 8.

## 10. `firstValueFrom` và `lastValueFrom` là chiều chuyển đổi ngược

`from(promise)` đổi **Promise → Observable**. `firstValueFrom(observable$)` và `lastValueFrom(observable$)` đổi **Observable → Promise**; không phải cách để làm cho Promise ban đầu có thể hủy.

```ts
import {
  firstValueFrom, interval, lastValueFrom, of, take
} from 'rxjs';

const first = await firstValueFrom(of(10, 20, 30)); // 10
const last = await lastValueFrom(of(10, 20, 30));   // 30

const nextTick = await firstValueFrom(interval(1000)); // 0 sau khoảng 1 giây
const firstThreeLast = await lastValueFrom(
  interval(1000).pipe(take(3))
); // 2 sau ba lần phát
```

| Hàm | Điều kiện resolve | Cần chú ý |
| --- | --- | --- |
| `firstValueFrom(source$)` | Khi phát giá trị đầu tiên; tự unsubscribe khỏi nguồn sau đó | Nếu nguồn complete mà không phát gì, Promise reject `EmptyError` (trừ khi có cấu hình default). |
| `lastValueFrom(source$)` | Khi nguồn **complete**, trả giá trị cuối | Nếu không bao giờ complete, Promise có thể chờ mãi. Nguồn rỗng có thể reject `EmptyError`. |

Nếu stream dài hạn không bao giờ phát hoặc hoàn tất, cả hai API có thể khiến hàm `async` treo. Cân nhắc `timeout`, `take` hoặc quy tắc kết thúc hợp lý. Promise trả về không cung cấp cơ chế unsubscribe trực tiếp cho người gọi; việc gọi `from(firstValueFrom(...))` vẫn không tạo ra nút hủy công việc gốc.

## 11. NgRx Effects: quản lý action mới, không nhầm với hủy Promise

Trong NgRx, reducer chuyển trạng thái đồng bộ và thuần; Effect xử lý tác vụ ngoài Store. Nếu Effect gọi SDK trả Promise, `switchMap` giúp bỏ action tìm kiếm cũ nhưng không buộc SDK dừng công việc của action đó.

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, defer, from, map, of, switchMap
} from 'rxjs';
import { LegacyCoursesApi } from './legacy-courses-api';

// Giả định feature đã định nghĩa các action có payload:
// searchCourses({ query: string })
// searchSucceeded({ courses: Course[] })
// searchFailed({ message: string })

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(LegacyCoursesApi);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchCourses),
    switchMap(({ query }) =>
      defer(() => from(this.api.search(query))).pipe(
        map(courses => searchSucceeded({ courses })),
        catchError(() => of(searchFailed({
          message: 'Không thể tìm kiếm khóa học.'
        })))
      )
    )
  ));
}
```

Khi action tìm kiếm mới được dispatch, Effect ngừng nghe Promise của action trước; Promise đó có thể vẫn gọi API. Thao tác ghi dữ liệu như tạo giao dịch đòi hỏi chiến lược riêng (`concatMap`, `exhaustMap`, idempotency trên server...), vì **unsubscribe không hoàn tác một mutation đã được xử lý**.

## 12. Kiểm thử ranh giới hủy

Để kiểm thử đúng, phải tách ít nhất hai khẳng định:

- **Kết quả cũ không đến subscriber** sau khi unsubscribe hoặc `switchMap` chuyển nguồn.
- **Tác vụ gốc có bị ngắt hay không** phải kiểm tra qua tín hiệu hủy/teardown hoặc đối tượng API gốc; không thể suy ra chỉ từ việc không thấy `next`.

### 12.1. Unsubscribe ngăn thông báo nhưng Promise vẫn hoàn thành

Tạo Promise có thể chủ động resolve trong unit test:

```ts
import { from } from 'rxjs';

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}

it('unsubscribe không ngăn công việc bên trong Promise hoàn tất', async () => {
  const task = deferred<number>();
  let workFinished = false;

  const originalWork = task.promise.then(value => {
    workFinished = true; // Mô phỏng tác dụng phụ của tác vụ gốc.
    return value;
  });

  const received: number[] = [];
  const sub = from(originalWork).subscribe(value => received.push(value));
  sub.unsubscribe();

  task.resolve(42);
  await originalWork; // Đợi Promise gốc thực sự settle.

  expect(workFinished).toBeTrue();
  expect(received).toEqual([]);
});
```

Đây là bằng chứng tách biệt: subscriber không nhận dữ liệu, nhưng tác vụ Promise vẫn có thể hoàn thành. `TestScheduler` kiểm soát tốt các toán tử thời gian RxJS, còn Promise tự nhiên dùng **microtask** của JavaScript; khi kiểm thử Promise, nên dùng deferred/`await` rõ ràng thay vì giả định mọi Promise đều chạy theo scheduler ảo.

### 12.2. `switchMap` chỉ phát kết quả query mới nhất

```ts
import { Subject, from, switchMap } from 'rxjs';

it('bỏ kết quả Promise cũ sau khi query mới đến', async () => {
  const oldTask = deferred<string>();
  const newTask = deferred<string>();
  const tasks = new Map([
    ['old', oldTask],
    ['new', newTask]
  ]);

  const queries$ = new Subject<string>();
  const received: string[] = [];
  const sub = queries$.pipe(
    switchMap(query => from(tasks.get(query)!.promise))
  ).subscribe(value => received.push(value));

  queries$.next('old');
  queries$.next('new');

  oldTask.resolve('Kết quả cũ');
  await oldTask.promise;
  expect(received).toEqual([]);

  newTask.resolve('Kết quả mới');
  await newTask.promise;
  expect(received).toEqual(['Kết quả mới']);

  sub.unsubscribe();
});
```

Test chứng minh đúng hợp đồng **không hiển thị kết quả cũ**; không chứng minh API cũ bị abort.

### 12.3. Với `HttpClient`, kiểm tra request cũ đã bị cancel

```ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Subject, switchMap } from 'rxjs';

it('switchMap hủy HTTP cũ khi có query mới', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const http = TestBed.inject(HttpClient);
  const mock = TestBed.inject(HttpTestingController);
  const queries$ = new Subject<string>();

  const sub = queries$.pipe(
    switchMap(query =>
      http.get('/api/courses', { params: { q: query } })
    )
  ).subscribe();

  queries$.next('a');
  const requestA = mock.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'a'
  );

  queries$.next('angular');
  expect(requestA.cancelled).toBeTrue();

  const requestB = mock.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'angular'
  );
  requestB.flush([]);

  sub.unsubscribe();
  mock.verify({ ignoreCancelled: true });
});
```

Khác biệt cốt lõi với test 12.2 là `HttpClient` sở hữu request gốc và cung cấp teardown; test có thể kiểm tra thuộc tính `cancelled`, không chỉ kiểm tra các lần `next`.

## 13. Các lỗi thiết kế thường gặp

| Nhận định/cách viết | Vì sao không đúng hoặc nguy hiểm | Cách xử lý |
| --- | --- | --- |
| “`from(fetch(url))` làm HTTP lazy.” | `fetch(url)` được gọi trước khi `from`, request đã bắt đầu. | `defer(() => from(fetch(url)))` nếu cần lazy, và thêm abort nếu cần hủy. |
| “`defer` làm Promise có thể cancel.” | Nó chỉ trì hoãn thời điểm gọi hàm; không tạo API cancel. | Dùng API gốc hỗ trợ `AbortSignal` hoặc Observable có teardown. |
| “`switchMap` đã dừng Promise cũ.” | Nó unsubscribe Observable con và bỏ thông báo; Promise cũ có thể vẫn chạy. | Xác định rõ mục tiêu là bỏ kết quả cũ hay thực sự ngắt công việc. |
| “Không thấy callback nghĩa là server chưa xử lý.” | Client không nhận dữ liệu không đồng nghĩa thao tác trên server được hoàn tác. | Kiểm tra trạng thái server; dùng idempotency và hợp đồng nghiệp vụ. |
| “`takeUntil` sẽ cancel mọi async API.” | Nó chỉ hủy subscription; hiệu lực lên tác vụ gốc phụ thuộc teardown. | Truyền cancel signal đến nguồn được thiết kế để tiếp nhận. |
| “Tạo một `AbortController` dùng chung mọi request.” | Request mới có thể bị abort theo request cũ; signal đã abort không tái sử dụng được. | Mỗi request/subscription một controller. |
| “`fetch` tự throw khi nhận HTTP 404/500.” | `fetch` vẫn resolve `Response` với trạng thái HTTP lỗi. | Kiểm tra `response.ok` và ném lỗi phù hợp. |
| “`catchError` đặt đâu cũng giống nhau.” | Bắt lỗi ở cuối luồng tìm kiếm có thể làm subscription tìm kiếm kết thúc. | Bắt lỗi trong nhánh Promise/HTTP của `switchMap`. |
| “Chuyển `HttpClient` qua Promise rồi bọc lại giữ nguyên hủy.” | Unsubscribe Observable bọc ngoài không truyền tới subscription do `firstValueFrom` tạo. | Dùng trực tiếp `HttpClient` Observable cho luồng phản ứng. |
| “Promise được resolve là subscriber luôn nhận giá trị.” | Subscriber có thể đã unsubscribe trước khi microtask chuyển thông báo. | Không dựa vào callback đã bị hủy để thực hiện logic bắt buộc. |

## 14. Bài tập thực hành

### Bài 1 — Nhận diện thời điểm bắt đầu

Giả định `load()` tăng biến đếm `calls` mỗi lần được gọi và trả `Promise.resolve(1)`. Với mỗi mẫu sau, hãy cho biết `calls` bằng bao nhiêu (a) ngay sau khi tạo `stream$`, (b) sau khi subscribe hai lần.

```ts
// Mẫu A
const stream$ = from(load());

// Mẫu B (xét độc lập với A)
const stream$ = defer(() => from(load()));
```

### Bài 2 — Tách thông báo và công việc

Một Promise dùng `setTimeout` để ghi log `'Đã xử lý'` rồi resolve sau 500 ms. Sau khi subscribe bằng `from(promise)`, bạn unsubscribe ở 100 ms. Log trong tác vụ gốc còn xuất hiện không? Subscriber còn nhận `next` không? Vì sao?

### Bài 3 — Chọn công cụ

Xác định cách làm hợp lý với các yêu cầu:

1. Tìm kiếm từ khóa qua SDK chỉ có `Promise`; kết quả query cũ không được ghi đè query mới.
2. Tìm kiếm qua `fetch`; khi query mới đến cần gửi yêu cầu abort mạng cũ.
3. Tìm kiếm qua Angular `HttpClient`; muốn hủy request khi component rời màn hình.
4. Nút “Thanh toán” gửi yêu cầu tạo giao dịch; người dùng đổi trang ngay sau khi gửi.

### Bài 4 — Sửa lỗi callback

Tìm lỗi về **thời điểm tạo request** và **hiểu nhầm hủy** trong mã:

```ts
const request$ = from(fetch('/api/courses'));
const subscription = request$.subscribe();
subscription.unsubscribe();
console.log('Đã dừng HTTP hoàn toàn');
```

Hãy sửa theo hai mức: (a) chỉ cần request bắt đầu lúc subscribe; (b) cần abort request đang chạy lúc unsubscribe.

### Bài 5 — Viết kiểm thử

Viết một test với hai deferred Promise A và B cho `switchMap`: A được tạo trước, B đến sau; resolve A rồi B. Khẳng định subscriber chỉ nhận B. Sau đó thiết kế thêm phép đo để chứng minh **A vẫn hoàn thành công việc**, dù kết quả A không được phát.

### Đáp án và gợi ý đối chiếu

1. Mẫu A: (a) `calls = 1`, (b) vẫn `1` vì dùng lại một Promise; mẫu B: (a) `0`, (b) `2` vì mỗi subscription gọi factory.
2. Log của tác vụ gốc vẫn xuất hiện nếu không có cơ chế hủy timer; subscriber đã unsubscribe sẽ không nhận `next`.
3. (1) `switchMap` + `from/defer` để bỏ kết quả cũ, đồng thời chấp nhận SDK có thể tiếp tục; (2) Observable có teardown gắn `AbortController`; (3) dùng trực tiếp `HttpClient` kết hợp `AsyncPipe`/`toSignal`/`takeUntilDestroyed`; (4) cần chính sách nghiệp vụ/idempotency và xác nhận phía server, không coi abort là hoàn tác.
4. (a) `defer(() => from(fetch('/api/courses')))` chỉ tạo request khi subscribe; (b) dùng `new Observable` có `AbortController` như mục 7, hoặc `HttpClient` của Angular. Dòng log khẳng định đã dừng hoàn toàn là không có căn cứ nếu chỉ gọi unsubscribe.
5. Giải quyết như kiểm thử mục 12.2, đồng thời đặt cờ hoặc bộ đếm trong `then` của tác vụ A để xác nhận công việc của A vẫn đi đến điểm hoàn tất.

## 15. Ghi nhớ các ranh giới

**`from(promise)`** cho phép tiêu thụ kết quả/lỗi Promise theo giao diện Observable. **`defer`** cho phép trì hoãn việc **tạo** Promise đến khi subscribe. **`switchMap`** cho phép bỏ thông báo từ tác vụ không còn liên quan. **`AbortController`** hoặc API cancel do tác vụ gốc cung cấp mới có thể gửi tín hiệu dừng công việc. Trong Angular, **`HttpClient`** đã nối unsubscribe với việc abort request còn chạy.

Khi thiết kế pipeline, hãy đặt ba câu hỏi riêng: **Khi nào công việc bắt đầu? Khi nào kết quả còn hợp lệ? Nếu không còn hợp lệ, tác vụ gốc có thể dừng bằng cách nào?** Trả lời đúng cả ba mới giúp bạn quản lý tài nguyên và trạng thái đáng tin cậy.

## Tài liệu tham khảo

- [RxJS — `from`](https://rxjs.dev/api/index/function/from): tạo Observable từ Promise và các nguồn khác.
- [RxJS — `defer`](https://rxjs.dev/api/index/function/defer): trì hoãn tạo nguồn đến lúc đăng ký.
- [RxJS — `switchMap`](https://rxjs.dev/api/operators/switchMap): chuyển sang luồng con mới và unsubscribe luồng con cũ.
- [RxJS — `firstValueFrom`](https://rxjs.dev/api/index/function/firstValueFrom) và [`lastValueFrom`](https://rxjs.dev/api/index/function/lastValueFrom): chiều chuyển đổi Observable sang Promise.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): Observable cold của `HttpClient` và abort khi unsubscribe.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và vòng đời subscription.
- [MDN — Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch): kiểm tra `Response.ok` và hủy `fetch`.
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController): gửi tín hiệu hủy đến thao tác có hỗ trợ.
