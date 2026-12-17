# Phân biệt phản ứng đồng bộ với xử lý bất đồng bộ

Trong Angular, **lập trình phản ứng (reactive programming)** là cách mô tả mối quan hệ giữa trạng thái, dữ liệu và sự kiện để phần phụ thuộc tự được cập nhật khi nguồn thay đổi. **Đồng bộ (synchronous)** và **bất đồng bộ (asynchronous)** lại nói về *thời điểm* một thao tác tạo ra kết quả. Hai khái niệm thuộc hai trục khác nhau: mã phản ứng không nhất thiết chạy bất đồng bộ, và thao tác bất đồng bộ không tự động trở thành phản ứng.

Bài học thuộc phần **Tư duy phản ứng** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện với **Angular Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ, bất đồng bộ; kiểm soát đăng ký; hủy yêu cầu cũ; kiểm thử các chuyển đổi trạng thái.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt sự **phụ thuộc dữ liệu** (phản ứng) với **thời điểm có kết quả** (đồng bộ/bất đồng bộ).
2. Giải thích vì sao `computed()` của Signals cập nhật giá trị khi đọc, nhưng `effect()` và giao diện không nhất thiết được thực thi ngay trong cùng ngăn xếp lời gọi.
3. Nhận biết một `Observable` RxJS có thể phát giá trị đồng bộ hoặc bất đồng bộ tùy nguồn.
4. Xây dựng luồng tìm kiếm Angular: nhận sự kiện, chờ người dùng ngừng gõ, gọi HTTP, hủy yêu cầu cũ, thể hiện `idle/loading/success/error`.
5. Phân biệt vai trò của Signals, RxJS và NgRx, đồng thời kiểm thử cập nhật tức thì và kết quả đến trễ.

## 1. Hai câu hỏi độc lập

**Câu hỏi về tính phản ứng:** “Khi A thay đổi, B có được tính lại hoặc thông báo tự động dựa trên quan hệ đã khai báo không?”

**Câu hỏi về thời gian:** “Kết quả có sẵn trước khi lời gọi hiện tại trả về, hay phải đợi một lượt xử lý/sự kiện khác?”

| Trường hợp | Ví dụ | Điều cần nhận ra |
| --- | --- | --- |
| Phản ứng, đồng bộ | `computed(() => price() * quantity())`; `BehaviorSubject.next()` phát đến subscriber hiện có | Giá trị phụ thuộc thay đổi và có thể quan sát ngay trong cùng lượt chạy. |
| Phản ứng, bất đồng bộ | Luồng `valueChanges` → HTTP → kết quả tìm kiếm | Giá trị/sự kiện mới kích hoạt luồng, còn phản hồi mạng đến sau. |
| Không phản ứng, đồng bộ | `const total = price * quantity` tính một lần | Phép tính tức thì, nhưng `total` không tự đổi khi biến nguồn đổi. |
| Không phản ứng, bất đồng bộ | `await fetch('/api/courses')` trong một hàm gọi một lần | Có chờ I/O, nhưng chưa mô hình hóa luồng thay đổi nguồn và kết quả liên tục. |

Một cú nhấp chuột minh họa rõ sự khác nhau: **sự kiện** xuất hiện ở thời điểm tương lai, nhưng phần mã xử lý cú nhấp có thể chạy hoàn toàn đồng bộ. “Có sự kiện” không có nghĩa toàn bộ mã xử lý là bất đồng bộ.

### Minh họa thời gian

```text
Phản ứng đồng bộ với Signal:
  quantity.set(3) ──> total() đọc ngay ──> nhận 360000
                       (cùng lượt chạy JavaScript)

Phản ứng với kết quả bất đồng bộ:
  nhập "angular" ──> chờ 300 ms ──> gửi HTTP ──> chờ mạng
                                                     |
                cập nhật kết quả <── nhận response <──┘
```

JavaScript trong trình duyệt thường thực thi một đoạn mã đồng bộ đến hết trước khi xử lý các tác vụ tiếp theo. `Promise.then`/phần tiếp tục của `await` được xếp vào hàng đợi microtask; các bộ hẹn giờ và sự kiện từ môi trường được xử lý khi đến lượt. Chúng ta không cần thuộc chi tiết hàng đợi để chọn Signals hay RxJS, nhưng cần hiểu: **đăng ký callback hôm nay không đồng nghĩa callback có kết quả ngay lúc đăng ký**.

## 2. Đồng bộ trong Signals: giá trị hiện tại và giá trị dẫn xuất

```ts
import { computed, signal } from '@angular/core';

const price = signal(120_000);
const quantity = signal(2);
const total = computed(() => price() * quantity());

console.log(total()); // 240000
quantity.set(3);
console.log(total()); // 360000, đọc được ngay sau set()
```

Ở đây, `quantity` là trạng thái có thể ghi, `total` là trạng thái dẫn xuất. Angular ghi nhận `total` phụ thuộc vào `price` và `quantity`. Khi một nguồn đổi, giá trị cache của `computed` bị vô hiệu; lần đọc `total()` tiếp theo sẽ tính ra giá trị mới một cách **đồng bộ**. Phép tính dẫn xuất được thực hiện lười (lazy) và lưu kết quả (memoized); không cần tự gọi hàm “cập nhật tổng tiền”.

Điểm dễ nhầm:

- `quantity.set(3)` và lần đọc `total()` ngay sau đó cho kết quả mới; điều này **không** có nghĩa trình duyệt đã vẽ lại DOM ngay lúc `set()` được gọi.
- `effect(() => ...)` của Angular được lên lịch thực thi trong quá trình đồng bộ hóa/change detection; không dùng `effect` như một callback bảo đảm chạy ngay sau `set()`. Dùng `computed` cho giá trị dẫn xuất, `effect` khi cần đồng bộ sang API mang tác dụng phụ.
- Signal luôn cung cấp một **giá trị hiện tại** khi gọi `mySignal()`. Nếu dữ liệu đến từ HTTP, Signal có thể chứa trạng thái ban đầu `loading` rồi chuyển sang `success` hoặc `error`; bản thân việc “đọc Signal” vẫn là đồng bộ.

**Quy tắc thực hành:** dữ liệu tính được ngay từ trạng thái sẵn có, như tổng giỏ hàng, bộ lọc tại chỗ, số mục đã chọn, thường phù hợp với `signal` và `computed`.

## 3. RxJS không đồng nghĩa với bất đồng bộ

`Observable<T>` mô tả một nguồn có thể phát **0, 1 hoặc nhiều giá trị theo thời gian**. Thời điểm phát phụ thuộc vào nguồn và các operator, chứ không phụ thuộc việc nó có tên `Observable`.

Ví dụ phát **đồng bộ**:

```ts
import { BehaviorSubject } from 'rxjs';

const count$ = new BehaviorSubject(0);

console.log('A');
const subscription = count$.subscribe(value => console.log('count:', value));
count$.next(1);
console.log('B');
subscription.unsubscribe();

// A
// count: 0
// count: 1
// B
```

Subscriber nhận giá trị hiện tại của `BehaviorSubject` ngay khi đăng ký; gọi `next(1)` cũng thông báo cho subscriber theo đường đồng bộ. Tương tự, `of(1, 2, 3)` thường phát các giá trị và hoàn tất ngay khi được subscribe nếu không có operator làm thay đổi lịch thực thi.

Ngược lại:

```ts
import { timer } from 'rxjs';

console.log('A');
timer(0).subscribe(() => console.log('B'));
console.log('C');

// A
// C
// B
```

`timer(0)` lên lịch phát ở lượt xử lý sau. `fromEvent(input, 'input')` phát khi tương tác của người dùng thực sự xảy ra; `HttpClient.get()` phát phản hồi khi mạng hoàn tất. Do đó, **“đang dùng RxJS” không trả lời được câu hỏi “callback sẽ chạy ngay hay chạy sau?”**.

Với Angular `HttpClient`, Observable HTTP thường là **cold**: tạo `this.http.get(...)` chưa gửi yêu cầu; việc subscribe mới kích hoạt request. Subscribe nhiều lần có thể tạo nhiều request. Khi unsubscribe khỏi một yêu cầu HTTP đang chạy, Angular có thể hủy request đó; các luồng HTTP thông thường hoàn tất sau khi nhận phản hồi. Đây là cơ sở để `switchMap` loại bỏ request cũ khi có tìm kiếm mới.

## 4. Phân rã một bài toán Angular: tìm kiếm khóa học

Giả sử giao diện có ô nhập từ khóa. Người dùng lần lượt gõ `ang` rồi `angular`. Hệ thống cần:

1. Ghi nhận từ khóa mới ngay khi thay đổi.
2. Đợi từ khóa ổn định **300 ms** trước khi gửi request.
3. Hủy lượt chờ hoặc HTTP cũ **ngay khi có từ khóa mới khác**.
4. Thông báo rõ trạng thái `idle`, `loading`, `success`, `error`.
5. Dừng đăng ký khi component bị hủy.

Ta dùng **RxJS cho luồng sự kiện và bất đồng bộ**, sau đó dùng `toSignal` để template Angular đọc một trạng thái hiện tại.

### 4.1. Component mẫu

Giả định ứng dụng đã cấu hình `provideHttpClient()` và API `GET /api/courses?q=...` trả về mảng khóa học dạng `{ id, title }`.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable, of, timer } from 'rxjs';
import {
  catchError, distinctUntilChanged, map, startWith, switchMap
} from 'rxjs/operators';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { status: 'idle'; data: Course[] }
  | { status: 'loading'; data: Course[] }
  | { status: 'success'; data: Course[] }
  | { status: 'error'; data: Course[]; message: string };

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
        @case ('idle') { <p>Nhập từ khóa để tìm.</p> }
        @case ('loading') { <p>Đang tìm kiếm...</p> }
        @case ('error') { <p role="alert">{{ current.message }}</p> }
        @case ('success') {
          @for (course of current.data; track course.id) {
            <p>{{ course.title }}</p>
          } @empty {
            <p>Không tìm thấy khóa học.</p>
          }
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = new FormControl('', { nonNullable: true });

  readonly state$: Observable<SearchState> = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (!query) {
        return of<SearchState>({ status: 'idle', data: [] });
      }

      return timer(300).pipe(
        switchMap(() =>
          this.http.get<Course[]>('/api/courses', { params: { q: query } })
        ),
        map((data): SearchState => ({ status: 'success', data })),
        catchError(() => of<SearchState>({
          status: 'error',
          data: [],
          message: 'Không thể tải danh sách khóa học.'
        })),
        startWith({ status: 'loading', data: [] } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.state$, {
    initialValue: { status: 'idle', data: [] } as SearchState
  });
}
```

**Giải thích thứ tự operator:**

| Thành phần | Vai trò |
| --- | --- |
| `FormControl.valueChanges` | Nguồn sự kiện từ ô nhập; chỉ phát khi có thay đổi. |
| `startWith(this.query.value)` | Bổ sung giá trị ban đầu để luồng có trạng thái từ lúc khởi tạo. |
| `map(trim)` + `distinctUntilChanged()` | Chuẩn hóa từ khóa; bỏ thay đổi không làm đổi chuỗi tìm kiếm. |
| `switchMap(query => ...)` bên ngoài | Khi xuất hiện query mới, hủy toàn bộ luồng query trước: cả bộ hẹn giờ lẫn HTTP còn chạy. |
| `timer(300)` | Chỉ bắt đầu HTTP nếu query không bị thay thế trong 300 ms. |
| `switchMap(() => http.get(...))` bên trong | Chuyển từ tín hiệu hết thời gian chờ sang kết quả HTTP. |
| `startWith({ status: 'loading' })` bên trong | Cung cấp trạng thái đang xử lý ngay khi nhận query hợp lệ. |
| `map` và `catchError` bên trong | Biến phản hồi/lỗi thành trạng thái; lỗi của một request không làm chết luồng tìm kiếm. |
| `toSignal(state$, { initialValue })` | Tạo một subscription trong ngữ cảnh component, cung cấp giá trị hiện tại để template đọc và tự dọn khi component bị hủy. |

Ở đây **độ trễ 300 ms** là một quy tắc nghiệp vụ nhằm giảm request, còn phản hồi HTTP là bất đồng bộ vì phụ thuộc I/O. Mọi trạng thái sau cùng được đưa về một dạng dữ liệu thống nhất để hiển thị.

### 4.2. Vì sao đặt `switchMap` trước `timer(300)`?

Cách viết phổ biến là:

```ts
queryChanges$.pipe(
  debounceTime(300),
  switchMap(query => http.get('/api/courses', { params: { q: query } }))
);
```

Cách này đúng trong nhiều giao diện: yêu cầu cũ được hủy **khi từ khóa mới đi qua `debounceTime`**, tức sau 300 ms không có phím mới. Trong khoảng 300 ms đó, HTTP cũ vẫn có thể hoàn tất và cập nhật giao diện.

Component ở mục 4.1 đặt `switchMap` bên ngoài `timer(300)` để hủy request cũ **ngay khi query mới xuất hiện**, rồi mới chờ 300 ms trước khi gửi request mới. Quyết định này phù hợp khi giao diện không được phép hiển thị kết quả của từ khóa đã bị thay thế. Đây là khác biệt về yêu cầu thời gian, không phải quy tắc rằng mọi ứng dụng bắt buộc viết cùng một kiểu.

### 4.3. Chuỗi chuyển đổi trạng thái

```text
t = 0 ms     Người dùng nhập "ang"     -> loading; hẹn giờ A
t = 300 ms   A vẫn là query mới nhất    -> gửi HTTP A
t = 350 ms   Người dùng nhập "angular" -> hủy HTTP A; loading; hẹn giờ B
t = 650 ms   B vẫn là query mới nhất    -> gửi HTTP B
t = ...      HTTP B trả về             -> success + danh sách B

Nếu HTTP B lỗi                         -> error + thông báo
Nếu người dùng xóa hết từ khóa         -> idle + mảng rỗng;
                                          hủy luồng đang chạy
```

**Hủy request là hủy việc quan tâm tới kết quả cũ**. Trong Angular `HttpClient`, unsubscribe khỏi HTTP đang chạy thường đồng thời abort request ở phía client. Điều này không đảm bảo máy chủ chưa bắt đầu hoặc chưa hoàn thành thao tác của nó. Đặc biệt, không dùng việc hủy request làm cơ chế duy nhất bảo vệ tính đúng đắn của thao tác ghi dữ liệu.

### 4.4. Những operator dễ chọn nhầm

| Operator | Khi nguồn phát giá trị mới trong lúc tác vụ cũ còn chạy | Phù hợp |
| --- | --- | --- |
| `switchMap` | Unsubscribe tác vụ cũ, chuyển sang tác vụ mới | Tìm kiếm, xem chi tiết theo ID mới nhất. |
| `concatMap` | Xếp hàng, xử lý lần lượt | Gửi các thay đổi cần giữ thứ tự. |
| `mergeMap` | Cho phép nhiều tác vụ chạy song song | Các tác vụ độc lập, cần nhận đủ kết quả. |
| `exhaustMap` | Bỏ qua giá trị mới cho đến khi tác vụ hiện tại xong | Ngăn nhấn gửi biểu mẫu nhiều lần. |

Không chọn `switchMap` cho thao tác lưu/thanh toán chỉ vì cần “tránh race”: unsubscribe không nhất thiết hoàn tác việc máy chủ đã nhận. Việc xử lý lỗi, idempotency và quản lý trạng thái phía máy chủ là những yêu cầu riêng của thao tác ghi.

## 5. Signals, RxJS và NgRx đảm nhiệm những phần khác nhau

| Công cụ | Trọng tâm | Ví dụ trong bài |
| --- | --- | --- |
| **Signals** | Đọc và suy ra **trạng thái hiện tại** bằng phụ thuộc phản ứng | `query()`, `computed()`, giá trị `state()` để render. |
| **RxJS** | Biểu diễn **chuỗi sự kiện và thao tác theo thời gian**; phối hợp, hủy, chuyển luồng | `valueChanges`, `timer`, `switchMap`, HTTP và lỗi. |
| **NgRx Store** | Quản lý trạng thái ứng dụng chia sẻ bằng action, reducer, selector | Toàn ứng dụng cùng dùng danh sách khóa học và trạng thái tải. |
| **NgRx Effects** | Nghe action, xử lý I/O/side effect, phát action kết quả | Nhận `Search`, gọi API, phát `Search Succeeded/Failed`. |

NgRx **không làm reducer bất đồng bộ**: reducer phải là phép chuyển trạng thái thuần, đồng bộ, có thể dự đoán. Tác vụ HTTP nên ở Effects; action thành công/thất bại được phát khi có kết quả, sau đó reducer đồng bộ tính state mới.

Ví dụ rút gọn về ranh giới:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, createReducer, on, props } from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

interface Course { id: string; title: string; }
type LoadStatus = 'idle' | 'loading' | 'success' | 'error';
interface CoursesState {
  status: LoadStatus;
  courses: Course[];
  error: string | null;
}

export const searchCourses = createAction(
  '[Courses Page] Search', props<{ query: string }>()
);
export const searchSucceeded = createAction(
  '[Courses API] Search Succeeded', props<{ courses: Course[] }>()
);
export const searchFailed = createAction(
  '[Courses API] Search Failed', props<{ message: string }>()
);

const initialState: CoursesState = {
  status: 'idle', courses: [], error: null
};

export const coursesReducer = createReducer(
  initialState,
  on(searchCourses, state => ({
    ...state, status: 'loading' as const, error: null
  })),
  on(searchSucceeded, (state, { courses }) => ({
    ...state, status: 'success' as const, courses, error: null
  })),
  on(searchFailed, (state, { message }) => ({
    ...state, status: 'error' as const, error: message
  }))
);

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchCourses),
    switchMap(({ query }) =>
      this.http.get<Course[]>('/api/courses', { params: { q: query } }).pipe(
        map(courses => searchSucceeded({ courses })),
        catchError(() => of(searchFailed({
          message: 'Không thể tải khóa học.'
        })))
      )
    )
  ));
}
```

Đoạn này minh họa một feature đã đăng ký Store/Effects. Component chỉ dispatch `searchCourses({ query })` và chọn state để hiển thị. Việc chờ 300 ms, chuẩn hóa query hoặc hủy ngay lúc gõ có thể được đặt ở luồng sự kiện trước khi dispatch, tùy hành vi mong muốn. `switchMap` trong Effect hủy HTTP khi **action Search mới thực sự đến**, không thể tự biết người dùng đã gõ thêm ký tự nếu chưa có action mới.

## 6. Quản lý vòng đời đăng ký và lỗi

Một subscription có thể kéo dài vô hạn: `valueChanges`, `fromEvent`, `interval`, WebSocket hay một `Subject`. Nếu component mất đi mà subscription vẫn giữ callback/tham chiếu đến component, có nguy cơ rò rỉ tài nguyên và cập nhật sai ngữ cảnh.

Các lựa chọn thường dùng trong Angular:

- Template với `observable$ | async`: `AsyncPipe` đăng ký và dọn subscription theo vòng đời view; hữu ích khi template trực tiếp dùng Observable.
- `toSignal(observable$, { initialValue })`: tạo một subscription để chuyển luồng sang Signal, mặc định dọn theo ngữ cảnh tạo; tránh gọi `toSignal` lặp lại ở mỗi lần tính/render.
- `takeUntilDestroyed()` từ `@angular/core/rxjs-interop`: dọn subscription khi bạn chủ động `subscribe` trong component/directive. Nếu gọi ngoài injection context, truyền `DestroyRef` phù hợp.

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

startListening(): void {
  this.someLongLivedStream$
    .pipe(takeUntilDestroyed(this.destroyRef))
    .subscribe(value => this.handleValue(value));
}
```

Mẫu trên là **minh họa các dòng trong một class**, không phải khai báo biến `private` ở cấp tệp. Với luồng tìm kiếm tại mục 4, `toSignal` đã quản lý subscription; không cần thêm một `subscribe` thủ công cho cùng luồng.

**Vị trí `catchError` quan trọng:** đặt nó trong nhánh HTTP của `switchMap` để biến lỗi từng yêu cầu thành state lỗi, nhưng vẫn tiếp tục nghe những lần gõ tiếp theo. Nếu để lỗi thoát ra khỏi luồng ngoài, toàn bộ subscription tìm kiếm có thể kết thúc sau lỗi đầu tiên. Không biến mọi lỗi thành mảng rỗng nếu giao diện cần phân biệt “không có kết quả” với “request thất bại”.

## 7. Kiểm thử hai loại hành vi

### 7.1. Giá trị đồng bộ phải đọc được ngay

```ts
import { computed, signal } from '@angular/core';

it('tính lại tổng tiền khi nguồn đổi', () => {
  const quantity = signal(2);
  const total = computed(() => quantity() * 120_000);

  expect(total()).toBe(240_000);
  quantity.set(3);
  expect(total()).toBe(360_000); // không cần tick() hay await
});
```

Test này xác minh phép dẫn xuất. Nó không phải test thời điểm DOM được render hay thời điểm `effect()` được thực thi.

### 7.2. Request cũ phải bị hủy và state chuyển đúng

Với component ở mục 4, dùng HTTP testing của Angular và đồng hồ giả để điều khiển 300 ms, thay vì đợi mạng thật:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';

it('hủy request cũ ngay khi đổi query, chỉ nhận kết quả mới', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CourseSearchComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const fixture = TestBed.createComponent(CourseSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  component.query.setValue('ang');
  expect(component.state().status).toBe('loading');
  tick(300);
  const oldRequest = http.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'ang'
  );

  component.query.setValue('angular');
  expect(oldRequest.cancelled).toBeTrue();
  expect(component.state().status).toBe('loading');

  tick(299);
  http.expectNone(req => req.params.get('q') === 'angular');
  tick(1);

  const newRequest = http.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'angular'
  );
  const courses = [{ id: '1', title: 'Angular căn bản' }];
  newRequest.flush(courses);

  expect(component.state()).toEqual({
    status: 'success', data: courses
  });

  fixture.destroy();
  http.verify();
}));
```

Các kiểm tra bổ sung cần có khi triển khai thật: query rỗng chuyển sang `idle`; HTTP lỗi chuyển `error` nhưng lần tìm kiếm sau vẫn hoạt động; gõ liên tục trước 300 ms không gửi request; hủy component khi HTTP còn chạy không để callback cập nhật view đã bị hủy. Với NgRx, có thể kiểm thử riêng reducer (thuần, đồng bộ) và Effect (điều khiển luồng action/HTTP theo thời gian).

## 8. Những phát biểu dễ sai

| Phát biểu | Cách hiểu đúng |
| --- | --- |
| “Reactive nghĩa là chạy async.” | Reactive là quan hệ cập nhật theo thay đổi; cập nhật có thể đồng bộ hoặc bất đồng bộ. |
| “Observable lúc nào cũng async.” | `of`, `BehaviorSubject` có thể phát đồng bộ; HTTP, timer và sự kiện đến về sau. |
| “`signal.set()` làm DOM vẽ lại ngay.” | Giá trị Signal đọc ngay được; Angular lên lịch đồng bộ hóa/render theo cơ chế của framework. |
| “`effect()` giống callback đồng bộ của `subscribe`.” | `effect` được Angular lên lịch; không nên dựa vào việc nó chạy ngay sau mỗi `set()`. |
| “`switchMap` xóa mọi tác động của request cũ.” | Nó unsubscribe luồng cũ; không bảo đảm hoàn tác tác động đã xảy ra trên máy chủ. |
| “Thêm `debounceTime` trước `switchMap` là hủy request ngay lúc gõ.” | Request cũ chỉ bị hủy khi từ khóa đã qua debounce; nếu cần hủy tức thì, đổi cấu trúc luồng. |
| “Có `catchError(() => of([]))` là xong.” | Cách đó che mất khác biệt giữa lỗi và kết quả trống; nên mô hình hóa state rõ ràng. |

## 9. Tự luyện tập

1. Với `const a = signal(4); const b = computed(() => a() * 5); a.set(6);`, kết quả `b()` ngay sau đó là bao nhiêu? Có thể kết luận DOM đã cập nhật ngay không?
2. Dự đoán thứ tự log của `of('X').subscribe(console.log); console.log('Y');`. Sau đó thay `of` bằng `timer(0)` rồi giải thích khác biệt.
3. Nếu đặt `debounceTime(300)` trước `switchMap`, request A đang chạy và người dùng vừa gõ query B, A có thể còn phát kết quả trong 300 ms kế tiếp không? Viết lại pipeline để hủy A ngay.
4. Với nút “Thanh toán”, nên dùng `switchMap`, `concatMap` hay `exhaustMap` để tránh lần nhấn chồng lên nhau? Giải thích thêm vì sao phải xử lý tính lặp/idempotency ở máy chủ.
5. Bổ sung test cho đường chuyển `loading → error → loading → success` và kiểm tra luồng vẫn nghe query sau lỗi đầu tiên.

**Gợi ý tự đối chiếu:** (1) `30`, không thể kết luận về DOM; (2) với `of` là X rồi Y, với `timer(0)` là Y rồi giá trị timer; (3) có thể, dùng `switchMap(query => timer(300).pipe(switchMap(...)))`; (4) `exhaustMap` thường phù hợp để bỏ nhấn mới trong khi đang xử lý, nhưng vẫn phải bảo vệ phía server; (5) đặt `catchError` trong Observable HTTP bên trong `switchMap` và kiểm tra từng state.

## Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): trạng thái phản ứng, `computed` và thời điểm cập nhật.
- [Angular — Effects](https://angular.dev/guide/signals/effect): cách lên lịch `effect`, phân biệt với giá trị dẫn xuất.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable`, subscription và giá trị ban đầu.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): HTTP Observable, subscribe và hủy request.
- [NgRx — Effects](https://ngrx.io/guide/effects): luồng action và xử lý tác vụ bên ngoài Store.
