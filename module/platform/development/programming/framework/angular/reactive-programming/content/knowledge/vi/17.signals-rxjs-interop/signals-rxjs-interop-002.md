# Chuyển Observable sang Signal bằng toSignal

Trong Angular, nhiều nguồn dữ liệu quan trọng đã ở dạng **RxJS Observable**: phản hồi từ `HttpClient`, `FormControl.valueChanges`, bộ lọc tìm kiếm, dữ liệu NgRx Store hoặc các sự kiện thời gian thực. Trong khi đó, **Signal** cung cấp một cách đọc **giá trị hiện tại** rất thuận tiện cho component, `computed` và template Angular.

Hàm `toSignal()` trong `@angular/core/rxjs-interop` là cầu nối **Observable → Signal**. Nó đăng ký vào Observable, giữ lại giá trị `next` mới nhất và cho consumer đọc giá trị đó bằng cú pháp `state()`. Cầu nối này hữu ích nhưng đòi hỏi hiểu rõ **thời điểm subscribe, giá trị khởi tạo, xử lý lỗi, vòng đời hủy subscription và chính sách equality**.

Bài thuộc chương **Signals và RxJS** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Mục tiêu của bài là thiết kế ranh giới giữa **luồng sự kiện bất đồng bộ** và **snapshot trạng thái đồng bộ** sao cho không tạo request dư thừa, không làm mất thông tin lỗi và không rò rỉ subscription.

Sau bài học, bạn có thể:

1. Giải thích cơ chế `toSignal(source$)` và phân biệt nó với `AsyncPipe` hay `toObservable`.
2. Dùng đúng `initialValue`, `requireSync` và trường hợp giá trị ban đầu là `undefined`.
3. Tạo Signal trong **injection context** hợp lệ, hoặc truyền `Injector` khi cần.
4. Hiểu vòng đời tự hủy, `manualCleanup`, việc nguồn `complete` hoặc phát `error`.
5. Chuyển kết quả HTTP thành **state có tag** thay vì để template đọc Signal đang lỗi.
6. Phối hợp `switchMap` với `toSignal` để không nhận kết quả của request cũ.
7. Áp dụng `equal` khi thực sự an toàn về ngữ nghĩa và kiểm thử teardown, lỗi, nhiều subscriber.

## 1. `toSignal` giải quyết vấn đề gì?

Một Observable có thể phát nhiều thông báo theo thời gian. Một Signal, ngược lại, trả lời câu hỏi: **“Giá trị hiện tại là gì?”** Mỗi lần `source$` phát `next(value)`, `toSignal` lưu giá trị mới vào Signal; phía Angular có thể đọc `state()` đồng bộ.

```ts
import { Component, computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { interval, map } from 'rxjs';

@Component({
  selector: 'app-second-counter',
  standalone: true,
  template: `
    <p>Giây đã đếm: {{ seconds() }}</p>
    <p>Gấp đôi: {{ doubledSeconds() }}</p>
  `,
})
export class SecondCounterComponent {
  private readonly seconds$ = interval(1000).pipe(
    map(index => index + 1),
  );

  readonly seconds = toSignal(this.seconds$, { initialValue: 0 });
  readonly doubledSeconds = computed(() => this.seconds() * 2);
}
```

Khi component được khởi tạo, `toSignal` **đăng ký ngay** vào `seconds$`; mỗi giây, Signal cập nhật. Template đọc `seconds()` và `doubledSeconds()` như các giá trị đồng bộ. Khi component bị hủy, Angular tự dọn subscription theo vòng đời owner trong cấu hình mặc định.

Sơ đồ:

```mermaid
flowchart LR
    A["Observable nguồn: next(1), next(2), ..."] --> B["toSignal()"]
    B --> C["Signal lưu giá trị mới nhất"]
    C --> D["computed()"]
    C --> E["Template Angular"]
    D --> E
```

Cần phân biệt bốn trách nhiệm:

| Thành phần | Vai trò | Đọc dữ liệu thế nào? |
| --- | --- | --- |
| `Observable<T>` | Nguồn thông báo có thể đồng bộ hoặc bất đồng bộ | `subscribe`, `pipe`, `AsyncPipe` |
| `toSignal(source$)` | Đăng ký nguồn và giữ snapshot mới nhất | Trả `Signal<T>` hoặc `Signal<T \| undefined>` |
| `Signal<T>` | Giá trị hiện tại có thể đọc đồng bộ | `mySignal()` |
| `computed(...)` | Giá trị dẫn xuất từ Signal | `myComputed()` |

`toSignal` **không biến Observable thành WritableSignal công khai**. Signal trả về chỉ để đọc; `mySignal.set(...)` không phải thao tác hợp lệ. Nếu cần gửi lệnh hoặc thay đổi nguồn, hãy thiết kế một command, `Subject` nội bộ, FormControl hoặc action NgRx riêng.

## 2. `toSignal` đăng ký ngay: khác với việc chỉ khai báo Observable

Đây là một đặc tính dễ bị bỏ qua: việc **tạo Signal bằng `toSignal` khởi động subscription ngay lập tức**. Nếu nguồn là Observable lạnh, subscription có thể tạo side effect như gọi HTTP.

```ts
import { toSignal } from '@angular/core/rxjs-interop';
import { defer, of } from 'rxjs';

// Mã minh họa chạy trong constructor/field initializer Angular hợp lệ.
const response$ = defer(() => {
  console.log('Producer bắt đầu chạy');
  return of(['Angular', 'RxJS']);
});

const response = toSignal(response$, {
  initialValue: [] as readonly string[],
});

console.log(response());
// Producer bắt đầu chạy
// ['Angular', 'RxJS']
```

Với `of(...)`, giá trị được phát **đồng bộ ngay trong subscribe**, nên khi đọc `response()` sau lời gọi `toSignal`, Signal đã giữ danh sách được phát, không còn là mảng initial rỗng.

Với `HttpClient.get(...)`, phản hồi thường đến **bất đồng bộ**; khi vừa khởi tạo Signal, giá trị ban đầu vẫn là `initialValue`, rồi mới đổi khi HTTP trả lời.

### Không tạo `toSignal` trong hàm bị gọi lặp

```ts
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';

interface Course {
  readonly id: string;
  readonly title: string;
}

// PHẢN VÍ DỤ: phương thức trong component Angular, không nên gọi từ template.
class BadCounterExample {
  // Giả sử `http` đã được DI và `Course` là kiểu của ứng dụng.
  constructor(private readonly http: HttpClient) {}

  getCourseCount(): number {
    const courses = toSignal(this.http.get<readonly Course[]>('/api/courses'), {
      initialValue: [] as readonly Course[],
    });

    return courses().length;
  }
}
```

Ngoài việc `getCourseCount()` có thể không có injection context phù hợp, mỗi lần gọi còn tạo **một subscription mới**. HTTP có thể bị gọi lặp mà không do người dùng chủ động tải lại.

Phương án phù hợp:

```ts
// Bên trong component/service Angular:
private readonly courses$ =
  this.http.get<readonly Course[]>('/api/courses');

readonly courses = toSignal(this.courses$, {
  initialValue: [] as readonly Course[],
});

readonly courseCount = computed(() => this.courses().length);
```

Tạo **một lần** tại nơi có vòng đời xác định, rồi đọc `courseCount()` bất kỳ lúc nào. `computed` làm phép dẫn xuất thuần; việc đọc lại nó **không đăng ký HTTP lần nữa**.

### Có phải mọi Observable đều nên dùng `toSignal`?

Không. Nếu dữ liệu chỉ được hiển thị trong template, `AsyncPipe` có thể đủ. Nếu bạn cần phối hợp với các Signal khác bằng `computed` hoặc đọc đồng bộ trong class, `toSignal` thường thuận tiện hơn. Quyết định phải dựa trên **quyền sở hữu subscription và loại dữ liệu** thay vì chỉ vì có một API mới.

## 3. Giá trị trước `next` đầu tiên: `undefined`, `initialValue`, `requireSync`

Khác Signal, Observable không bắt buộc phải phát một giá trị ngay khi được đăng ký. Vì vậy `toSignal` phải xác định **đọc gì khi chưa có `next`**.

| Cách gọi | Khi nguồn chưa phát `next` | Kiểu/điều kiện |
| --- | --- | --- |
| `toSignal(source$)` | Trả `undefined` | `Signal<T \| undefined>` |
| `toSignal(source$, { initialValue: initial })` | Trả `initial` | Signal có thể trả `T` hoặc kiểu của initial |
| `toSignal(source$, { requireSync: true })` | **Yêu cầu** nguồn phát ngay lúc subscribe | Trả `Signal<T>`; vi phạm sẽ gây lỗi runtime |

### 3.1. Không truyền `initialValue`: phải xử lý `undefined`

```ts
import { HttpClient } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

interface Course {
  readonly id: string;
  readonly title: string;
}

@Component({
  selector: 'app-courses-optional',
  standalone: true,
  template: `
    @if (courses(); as list) {
      <p>Đã có phản hồi: {{ list.length }} khóa học</p>
    } @else {
      <p>Chưa có phản hồi.</p>
    }
  `,
})
export class CoursesOptionalComponent {
  private readonly http = inject(HttpClient);

  readonly courses = toSignal(
    this.http.get<readonly Course[]>('/api/courses'),
  );
}
```

Trước khi HTTP phát, `courses()` là `undefined`, không phải `[]`. Sau phản hồi thành công, nó trở thành mảng — mảng này có thể rỗng thật sự nếu API trả `[]`.

**Quan trọng:** `undefined` ở đây chỉ nghĩa **chưa nhận được giá trị**, không đủ biểu diễn các trạng thái nghiệp vụ như `loading/error/empty`. Khi UI cần phân biệt đầy đủ, dùng một model trạng thái có tag ở phần 7.

### 3.2. Truyền `initialValue`

```ts
readonly courses = toSignal(
  this.http.get<readonly Course[]>('/api/courses'),
  { initialValue: [] as readonly Course[] },
);
```

Cách này hữu ích khi empty list là một giá trị hiển thị ban đầu được sản phẩm chấp nhận. Nhưng nó có nhược điểm: `courses().length === 0` **không phân biệt** “đang chờ HTTP” và “API đã trả danh sách rỗng”. Nếu hai trường hợp cần UI khác nhau, hãy lưu cả `status`.

### 3.3. `requireSync: true` cho nguồn phát đồng bộ thật sự

```ts
import { BehaviorSubject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Thực thi trong injection context Angular hợp lệ.
const statusSubject = new BehaviorSubject<'idle' | 'loading'>('idle');

const status = toSignal(statusSubject.asObservable(), {
  requireSync: true,
});

console.log(status()); // 'idle'
```

`BehaviorSubject` phát giá trị hiện tại ngay khi subscriber đăng ký. Do đó `requireSync` hợp lý **nếu pipeline không chèn toán tử làm mất phát đồng bộ ban đầu**.

```ts
import { delay } from 'rxjs';

const asynchronousStatus$ = statusSubject.pipe(
  delay(10),
);

// KHÔNG dùng requireSync: nguồn không phát next ngay khi subscribe.
// toSignal(asynchronousStatus$, { requireSync: true }) → lỗi runtime.
```

**`requireSync` là một khẳng định hợp đồng mạnh**, không phải cách làm HTTP trả về nhanh hơn. Khi nguồn là `HttpClient.get`, `timer`, một stream phụ thuộc network hoặc bất kỳ nguồn không chắc phát đồng bộ, dùng `initialValue` hoặc chấp nhận `undefined`.

Không kết hợp `requireSync: true` và `initialValue` như hai lựa chọn mặc định cho cùng một lời gọi; kiểu API phân biệt hai chế độ nhằm diễn đạt rõ kỳ vọng.

## 4. `initialValue` là lựa chọn nghiệp vụ, không chỉ là giá trị cho hết lỗi TypeScript

Dùng `initialValue: []` chỉ để không phải xử lý `undefined` thường dẫn đến UI hiển thị “Không có kết quả” trong khi request vẫn đang chạy.

Một model rõ nghĩa hơn:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
}

type CoursesState =
  | { readonly status: 'loading'; readonly courses: readonly Course[] }
  | { readonly status: 'loaded'; readonly courses: readonly Course[] }
  | { readonly status: 'error'; readonly message: string };

const initialCoursesState: CoursesState = {
  status: 'loading',
  courses: [],
};
```

Với Observable trả `CoursesState`:

```ts
const state = toSignal(coursesState$, {
  initialValue: initialCoursesState,
});
```

Template có thể phân biệt:

| `state().status` | UI nên thể hiện |
| --- | --- |
| `loading` | Spinner, skeleton hoặc thông báo đang tải |
| `loaded` và mảng rỗng | Thông báo “không có kết quả” **sau khi tải thành công** |
| `loaded` và mảng có dữ liệu | Danh sách khóa học |
| `error` | Lỗi và đường cho người dùng thử lại |

Nếu trang cho phép refresh mà vẫn muốn giữ nội dung cũ, có thể thiết kế `refreshing` cùng `courses` gần nhất; không buộc phải chuyển toàn bộ màn hình thành danh sách rỗng.

### Khi `initialValue` bị giá trị đồng bộ thay thế ngay

```ts
import { of } from 'rxjs';

// Trong injection context hợp lệ:
const value = toSignal(of(7), { initialValue: 0 });

console.log(value()); // 7, không phải 0
```

`initialValue` chỉ là trạng thái **trước thông báo đầu tiên**. Với `of(7)`, lần phát đầu xảy ra đồng bộ trong subscribe, nên giá trị đọc sau khi `toSignal` trả về đã là `7`.

## 5. Injection context và `Injector`: tạo Signal đúng nơi sở hữu

Theo cấu hình mặc định, `toSignal` cần một **injection context** để đăng ký cleanup theo vòng đời Angular. Những nơi quen thuộc hợp lệ gồm:

- Field initializer của component/directive/service được Angular khởi tạo.
- Constructor của class Angular được tạo qua DI.
- Hàm được gọi bên trong `runInInjectionContext(...)` khi có `Injector` phù hợp.

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';

@Component({
  selector: 'app-course-info',
  standalone: true,
  template: `<p>Có {{ courses().length }} khóa học</p>`,
})
export class CourseInfoComponent {
  private readonly http = inject(HttpClient);

  // Field initializer: injection context hợp lệ của component.
  readonly courses = toSignal(
    this.http.get<readonly string[]>('/api/courses'),
    { initialValue: [] as readonly string[] },
  );
}
```

Cẩn trọng với một phương thức được gọi từ sự kiện click hoặc callback timer: đó **không mặc định** là injection context.

### Tạo ngoài injection context: truyền `Injector` rõ ràng

```ts
import { Component, Injector, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

@Component({
  selector: 'app-runtime-preview',
  standalone: true,
  template: `@if (preview) { <p>{{ preview() }}</p> }`,
})
export class RuntimePreviewComponent {
  private readonly injector = inject(Injector);

  preview?: import('@angular/core').Signal<string>;

  connect(source$: Observable<string>): void {
    // connect() có thể được gọi từ một callback ngoài injection context.
    this.preview = toSignal(source$, {
      initialValue: 'Chưa có bản xem trước',
      injector: this.injector,
    });
  }
}
```

`Injector` được truyền sẽ cung cấp context cần thiết cho việc dọn subscription. **Nhưng lưu ý:** mỗi lần `connect(...)` gọi `toSignal` sẽ tạo **một subscription mới**. Nếu nghiệp vụ thay đổi nguồn thường xuyên, hãy dùng `switchMap` hoặc một cơ chế owner lâu dài, không gọi `toSignal` lặp mà bỏ quên subscription cũ.

Nguyên tắc thường dùng: **định nghĩa Observable động một lần, gọi `toSignal` một lần**, thay vì tạo Signal mới sau từng click. Chỉ dùng `Injector` trong callback nếu thực sự không thể tạo tại initializer/constructor và đã có chiến lược quản lý từng kết nối.

### Scope của Injector quyết định tuổi thọ subscription

Nếu gọi `toSignal` trong service `providedIn: 'root'`, subscription mặc định gắn với vòng đời service/root injector, có thể sống trong cả phiên ứng dụng. Nếu dữ liệu chỉ dành cho một màn hình, đặt nguồn và `toSignal` trong component hoặc service cung cấp tại component (`providers: [...]`) thường phù hợp hơn.

## 6. Hoàn thành, lỗi và teardown của Observable nguồn

Một Observable có ba con đường quan trọng:

```text
next(A), next(B), complete()
next(A), error(E)
next(A), ... , unsubscribe từ consumer
```

`toSignal` diễn giải chúng như sau:

| Thông báo/hành động | Signal phản ứng thế nào? | Vòng đời |
| --- | --- | --- |
| `next(value)` | Giữ giá trị mới nhất, theo equality | Subscription còn hoạt động nếu nguồn chưa kết thúc |
| `complete()` | Tiếp tục trả **giá trị cuối cùng**; không tự đổi sang trạng thái `completed` | Subscription hoàn thành và teardown |
| `error(err)` | Lỗi được giữ để **ném khi Signal được đọc** | Subscription lỗi và teardown |
| Component/service owner bị destroy | Hủy subscription ở chế độ tự cleanup | Không tự phát giá trị hay callback `complete` của nguồn |
| `unsubscribe` upstream do operator | Nguồn được teardown theo luật Observable | Không đồng nghĩa API đã thành công |

### `complete` không tự xóa giá trị

```ts
import { of } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context hợp lệ:
const answer = toSignal(of(10, 20, 30), { requireSync: true });

console.log(answer()); // 30
// Observable đã complete, Signal vẫn giữ 30.
```

Vì vậy đừng dùng **“Signal còn có giá trị”** làm bằng chứng rằng một WebSocket còn kết nối hoặc HTTP vẫn đang chạy. Giá trị Signal là snapshot, không phải trạng thái subscription.

### Khi Observable báo lỗi

```ts
import { Subject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context hợp lệ:
const source = new Subject<number>();
const current = toSignal(source.asObservable(), {
  initialValue: 0,
});

source.next(5);
console.log(current()); // 5

source.error(new Error('Nguồn dữ liệu thất bại'));

// Lần đọc sau lỗi có thể ném lỗi.
// console.log(current());  // throws
```

`initialValue: 0` **không bắt hoặc xóa** lỗi. Nếu Signal được đọc trong template, lỗi có thể ảnh hưởng render/thay đổi kiểm tra, vì vậy với nguồn HTTP dễ lỗi nên **biểu diễn error thành dữ liệu trước `toSignal`**.

## 7. Xử lý lỗi thành dữ liệu trước khi chuyển sang Signal

Một pattern hữu ích là dùng **discriminated union**:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
}

type LoadResult =
  | { readonly kind: 'loading' }
  | { readonly kind: 'loaded'; readonly courses: readonly Course[] }
  | { readonly kind: 'error'; readonly message: string };
```

Sau đó chuyển HTTP Observable thành Observable của `LoadResult`, và **chỉ lúc đó** gọi `toSignal`:

```ts
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith } from 'rxjs';

@Component({
  selector: 'app-course-load',
  standalone: true,
  template: `
    @switch (loadResult().kind) {
      @case ('loading') {
        <p>Đang tải...</p>
      }
      @case ('loaded') {
        <p>Đã tải danh sách khóa học.</p>
      }
      @case ('error') {
        <p role="alert">{{ errorMessage() }}</p>
      }
    }
  `,
})
export class CourseLoadComponent {
  private readonly http = inject(HttpClient);

  private readonly result$ =
    this.http.get<readonly Course[]>('/api/courses').pipe(
      map((courses): LoadResult => ({ kind: 'loaded', courses })),
      catchError(() => of<LoadResult>({
        kind: 'error',
        message: 'Không thể tải danh sách khóa học',
      })),
      startWith({ kind: 'loading' } as LoadResult),
    );

  readonly loadResult = toSignal(this.result$, {
    initialValue: { kind: 'loading' } as LoadResult,
  });

  readonly errorMessage = computed(() => {
    const result = this.loadResult();
    return result.kind === 'error' ? result.message : '';
  });
}
```

Các điểm thiết kế:

1. `startWith` phát giá trị `loading` ngay khi subscribe; Signal cũng có `initialValue` hợp lệ.
2. Phản hồi thành công được đổi thành `{kind:'loaded',courses}`.
3. Lỗi HTTP được đổi thành `{kind:'error',message}` qua `catchError`, không đi tới `error` terminal của `toSignal`.
4. Observable này là **một lượt tải hữu hạn**; khi đã lỗi hoặc thành công, nó hoàn thành. Nút **Thử lại** cần một luồng trigger tạo lượt request mới (xem phần 9).
5. Thông báo UI dùng message an toàn, không hiển thị nguyên văn thông tin nhạy cảm hay stack trace từ backend.

Một điểm nên tránh: `catchError(() => of([]))` làm “không tải được” trông giống “tải được danh sách rỗng”. Với màn hình có ý nghĩa trạng thái, dùng tag `error` làm dữ liệu.

## 8. `toSignal` không tự biến thành luồng phản ứng với mọi sự kiện

`toSignal` giữ **giá trị mới nhất**, không lưu trữ lịch sử từng thông báo Observable. Nếu nguồn phát `1`, `2`, `3` rất nhanh, phép đọc Signal **sau** chuỗi phát thấy `3`. Các `computed` hoặc `effect` trong Angular có thể được đánh giá theo lịch ổn định/render, không bảo đảm chạy riêng một lần cho mỗi sự kiện `next`.

```ts
import { Subject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context hợp lệ:
const events$ = new Subject<number>();
const latest = toSignal(events$.asObservable(), {
  initialValue: 0,
});

events$.next(1);
events$.next(2);
events$.next(3);

console.log(latest()); // 3
```

Nếu nghiệp vụ cần đếm **mọi lần bấm nút** kể cả cùng payload, đừng dùng một Signal chỉ giữ payload mới nhất như nhật ký sự kiện. Cách đúng là xử lý sự kiện ở RxJS/ngữ cảnh action:

```ts
import { scan, startWith } from 'rxjs';

const clickCount$ = clicks$.pipe(
  scan(count => count + 1, 0),
  startWith(0),
);

// Đưa tổng số đã được cộng dồn sang Signal, không đưa từng click vào một
// Signal rồi mong mỗi cập nhật cùng giá trị được ghi thành một event.
const clickCount = toSignal(clickCount$, { requireSync: true });
```

Ở đây `clicks$` là Observable sự kiện do ứng dụng cung cấp, ví dụ `Subject<void>`. `scan` xử lý từng event, còn Signal giữ **tổng tích lũy hiện tại** để UI đọc. `startWith(0)` bảo đảm nguồn phát đồng bộ tại subscription, nhưng **không chứng minh** event thật của người dùng sẽ đến đồng bộ hoặc HTTP đã trả lời.

### Phân biệt `toSignal` và `toObservable`

- `toSignal(observable$)`: **Observable → Signal**; giữ snapshot mới nhất.
- `toObservable(signal)`: **Signal → Observable**; để tiếp tục compose RxJS, nhưng có thể không phát mọi trạng thái trung gian nếu Signal được cập nhật nhiều lần trước ổn định.

Cả hai không phải phép biến đổi bảo toàn từng sự kiện như một nhật ký. Chọn ranh giới chuyển đổi dựa trên nhu cầu: **event stream bên RxJS, state hiện tại bên Signal**.

## 9. Ví dụ Angular hoàn chỉnh: tìm kiếm, hủy HTTP cũ và đọc bằng Signal

Một màn hình tìm khóa học có những yêu cầu:

1. Ô nhập phát truy vấn qua Reactive Forms.
2. Khi người dùng nhập từ khóa mới, **request của từ khóa cũ phải bị hủy ngay**.
3. Mỗi truy vấn có khoảng chờ 250 ms trước khi gửi HTTP; nếu bị thay thế trong lúc chờ thì không gửi.
4. UI phân biệt `idle`, `waiting`, `loading`, `loaded`, `error`.
5. Kết quả HTTP lỗi trở thành state hiển thị nhưng **luồng nhập vẫn sống**.
6. Toàn bộ pipeline chỉ được đăng ký một lần bởi `toSignal` và tự dọn khi component hủy.

Đoạn code minh họa dùng endpoint `/api/courses` và cần cấu hình `provideHttpClient()`.

```ts
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, concat, distinctUntilChanged,
  map, of, startWith, switchMap, timer,
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

interface SearchState {
  readonly status: 'idle' | 'waiting' | 'loading' | 'loaded' | 'error';
  readonly courses: readonly Course[];
  readonly message: string | null;
}

const initialState: SearchState = {
  status: 'idle',
  courses: [],
  message: null,
};

@Component({
  selector: 'app-signal-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="query">Từ khóa</label>
    <input id="query" [formControl]="query" />

    @if (state().status === 'waiting') {
      <p>Đợi người dùng nhập xong...</p>
    }
    @if (state().status === 'loading') {
      <p>Đang tải...</p>
    }
    @if (state().status === 'error') {
      <p role="alert">{{ state().message }}</p>
    }
    <p>Số kết quả: {{ resultCount() }}</p>
    <ul>
      @for (course of state().courses; track course.id) {
        <li>{{ course.title }}</li>
      }
    </ul>
  `,
})
export class SignalCourseSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = new FormControl('', { nonNullable: true });

  // RxJS xử lý event, thời gian chờ, cancellation và lỗi.
  private readonly state$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      // Query rỗng cũng phát một state để xóa kết quả cũ.
      if (!query) {
        return of<SearchState>(initialState);
      }

      return concat(
        of<SearchState>({
          status: 'waiting',
          courses: [],
          message: null,
        }),
        timer(250).pipe(
          switchMap(() =>
            concat(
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
                // Chỉ bắt lỗi của lượt HTTP này.
                catchError(() => of<SearchState>({
                  status: 'error',
                  courses: [],
                  message: 'Không thể tải khóa học',
                })),
              ),
            ),
          ),
        ),
      );
    }),
  );

  // Một subscription có vòng đời component, không cần subscribe thủ công.
  readonly state = toSignal(this.state$, {
    initialValue: initialState,
  });

  readonly resultCount = computed(() => this.state().courses.length);
}
```

### Timeline có thay truy vấn

```text
t = 0 ms:    query='ang'      → waiting; timer chờ 250 ms
t = 100 ms:  query='angular'  → hủy nhánh 'ang', waiting mới
t = 350 ms:  bắt đầu HTTP cho 'angular' → loading
t = 500 ms:  query='rxjs'     → hủy HTTP 'angular', waiting mới
t = 750 ms:  bắt đầu HTTP cho 'rxjs'    → loading
t = 900 ms:  HTTP 'rxjs' trả lời → loaded, state() có danh sách mới
```

Đây là mốc **minh họa theo lịch** khi timer chạy đúng thời gian, không phải cam kết đáp ứng tuyệt đối.

Điểm mấu chốt:

- `switchMap` **ngoài cùng** nhận ngay mọi truy vấn đã chuẩn hóa và khác nhau; nó hủy cả nhánh đang chờ timer lẫn HTTP đang chạy của truy vấn trước.
- `catchError` nằm **trong nhánh HTTP**, nên một lỗi API không đóng Observable `valueChanges`.
- `toSignal` chỉ **đọc state đã được mô hình hóa**. Nó không cần biết đang chờ timer hay request đã bị hủy bằng cơ chế nào.
- Khi component bị hủy, `toSignal` tự hủy subscription của cả pipeline. Trong cấu hình mặc định, không bắt buộc thêm `takeUntilDestroyed` chỉ để hủy cùng một subscription.
- `computed(resultCount)` dẫn xuất số phần tử từ Signal, không tạo thêm HTTP request.

**Lưu ý:** Vì có `distinctUntilChanged`, việc phát lại cùng query sẽ bị bỏ qua. Nếu cần nút “Thử lại” cho **chính query hiện tại**, nên thêm một event `retry$` và compose nó thành lượt tìm mới; đừng sửa giả dữ liệu query chỉ để vượt qua filter.

## 10. Vòng đời subscription và `manualCleanup`

Mặc định `toSignal` tự đăng ký **teardown** với `DestroyRef` của injection context. Khi owner bị destroy, subscription bị hủy; với HTTP lạnh, hủy subscription thường abort request phía client nếu request còn đang chạy.

```mermaid
flowchart TD
    A["Tạo component"] --> B["toSignal(source$) subscribe ngay"]
    B --> C{"Điều gì xảy ra?"}
    C -->|"source next"| D["Signal lưu giá trị mới nhất"]
    D --> C
    C -->|"source complete"| E["Giữ giá trị cuối, teardown"]
    C -->|"source error"| F["Lưu lỗi, teardown"]
    C -->|"component destroy"| G["unsubscribe, teardown"]
```

`toSignal` trả về Signal, **không trả `Subscription` để bạn gọi `.unsubscribe()` trực tiếp**. Quyền hủy thuộc về injection context theo cấu hình mặc định.

### `manualCleanup: true`

Tùy chọn `manualCleanup: true` cho phép không gắn subscription với vòng đời destroy của injection context; subscription sẽ tiếp tục cho tới khi **nguồn tự hoàn thành hoặc lỗi** (hoặc được dọn bởi cơ chế bên trong nguồn). Tùy chọn này phù hợp khi **nguồn hữu hạn tự kết thúc** và việc giữ subscription vượt vòng đời injector là một quyết định có chủ đích.

```ts
import { of } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Observable hữu hạn phát rồi complete.
const completed = toSignal(of('done'), {
  requireSync: true,
  manualCleanup: true,
});

console.log(completed()); // 'done'
```

Tuy nhiên **không** mặc định áp dụng `manualCleanup` cho `interval`, `valueChanges`, `Subject` dài hạn hay một request có thể không bao giờ trả lời. Bạn có thể tạo subscription tồn tại quá lâu và không có đường hủy trực tiếp từ Signal trả về.

| Loại nguồn | Chế độ thông thường nên chọn | Lý do |
| --- | --- | --- |
| `FormControl.valueChanges` trong component | Cleanup tự động | Nguồn có thể sống tới khi component rời |
| HTTP gắn với một màn hình | Cleanup tự động | Hủy request khi màn hình bị hủy |
| `interval`/WebSocket dài hạn | Cleanup tự động và quản lý kết nối | Tránh timer/kết nối tồn tại quá vòng đời |
| `of(...)` hoặc Observable hữu hạn chắc chắn complete | Tự động vẫn ổn; `manualCleanup` chỉ khi có chủ ý | Không cần ép giữ subscription |
| Nguồn được service root sở hữu | Cleanup theo scope root/service | Phù hợp nếu state sống cả ứng dụng |

### `takeUntilDestroyed` có cần thêm không?

Khi **chính `toSignal` là chủ sở hữu subscription duy nhất**, nó đã quản lý teardown trong cấu hình mặc định. Thêm `takeUntilDestroyed` cùng owner vào trước `toSignal` thường chỉ là cleanup trùng trách nhiệm. Nhưng nếu một pipeline còn được **subscribe thủ công ở nơi khác**, hoặc là nguồn dùng chung có owner riêng, từng subscription vẫn cần vòng đời riêng.

Cần phân biệt: `toSignal` hủy **subscription của chính nó**; nó không tự gọi `complete()` trên `Subject` được service khác chia sẻ, không đóng cửa stream cho mọi consumer còn hoạt động.

## 11. Nhiều lần `toSignal` từ một Observable: request và side effect có thể lặp

Giả sử API trả nguồn **cold**:

```ts
// Thực thi trong một component có HttpClient.
const courses$ = this.http.get<readonly Course[]>('/api/courses');

const coursesA = toSignal(courses$, { initialValue: [] });
const coursesB = toSignal(courses$, { initialValue: [] });
```

Hai lời gọi `toSignal` tạo **hai subscription**. Với HTTP cold, điều đó thường có nghĩa **hai HTTP request**, dù cùng tham chiếu `courses$`.

### Giải pháp tốt nhất: tạo một Signal dùng chung

```ts
readonly courses = toSignal(
  this.http.get<readonly Course[]>('/api/courses'),
  { initialValue: [] as readonly Course[] },
);

readonly courseCount = computed(() => this.courses().length);
readonly hasCourses = computed(() => this.courses().length > 0);
```

Một subscription cung cấp dữ liệu cho nhiều `computed` và nhiều vùng template.

### Khi cần chia sẻ Observable cho cả consumer RxJS và Signal

Nếu các module khác vẫn phải subscribe vào Observable, có thể dùng `shareReplay` ở scope thích hợp:

```ts
import { shareReplay } from 'rxjs';

// Cùng một instance Observable được lưu ở service/feature owner.
const courses$ = http.get<readonly Course[]>('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

// Chỉ nên tạo một toSignal nếu các consumer Signal cần cùng snapshot.
const courses = toSignal(courses$, {
  initialValue: [] as readonly Course[],
});
```

`shareReplay` giúp các subscriber đồng thời dùng chung một upstream, và có thể replay giá trị đã lưu cho người đến sau. Khi tất cả consumer rời **trước khi nguồn hoàn thành**, `refCount: true` có thể làm upstream bị hủy; lần subscribe tiếp theo có thể tạo request mới. Khi nguồn đã hoàn thành thành công và buffer còn được giữ, subscriber muộn có thể nhận giá trị cache mà không có HTTP mới.

**Vị trí side effect cũng quan trọng:** `tap(log)` **trước** điểm share đo emission upstream; `tap(log)` sau điểm share chạy theo mỗi subscription consumer (kể cả khi nhận replay). Việc chia sẻ không có nghĩa “một log duy nhất mãi mãi”; scope của Observable và lượt thực thi producer vẫn quyết định.

## 12. `equal` trong `toSignal`: lọc giá trị trùng nhưng đừng nuốt thông tin

`toSignal` cho phép truyền tùy chọn `equal` để quyết định hai giá trị liên tiếp có được coi là tương đương đối với **Signal kết quả**.

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// temperature$ là Observable<number>.
const temperature = toSignal(temperature$, {
  initialValue: 0,
  equal: (previous, current) => previous === current,
});
```

Với số thông thường, comparator này gần tương đương equality mặc định; chỉ nên thêm nếu có ý nghĩa và thật sự cần thiết. Quan trọng hơn, **comparator phải đầy đủ về ngữ nghĩa**.

Phản ví dụ nguy hiểm:

```ts
interface CourseSummary {
  readonly id: string;
  readonly title: string;
  readonly status: 'loading' | 'loaded' | 'error';
}

// coursesSummary$ là Observable<CourseSummary>.
// SAI: cùng ID nhưng title/status có thể đổi.
const summary = toSignal(coursesSummary$, {
  initialValue: {
    id: 'A',
    title: 'Angular',
    status: 'loading',
  } as CourseSummary,
  equal: (before, after) => before.id === after.id,
});
```

Nếu API phát:

```text
{ id: 'A', title: 'Angular', status: 'loading' }
→
{ id: 'A', title: 'Angular nâng cao', status: 'loaded' }
```

comparator trên trả `true`, khiến Signal có thể **giữ title/status cũ**. Một tối ưu cho widget chỉ xem ID đã làm hỏng state chung.

### Cách an toàn hơn: state gốc đầy đủ, derived view chỉ chứa ID

```ts
import { computed } from '@angular/core';

const summary = toSignal(coursesSummary$, {
  initialValue: {
    id: 'A',
    title: 'Angular',
    status: 'loading',
  } as CourseSummary,
});

// Giá trị dẫn xuất chỉ chứa ID; chỉ nó không quan tâm title/status.
const selectedId = computed(() => summary().id);
```

Nếu dữ liệu là danh sách và chỉ một widget cần so nội dung dãy ID, có thể đặt `computed(..., { equal: sameIds })` ở **dãy ID**, không chặn cập nhật object `Course` gốc.

**Không nên** dùng equality để bỏ qua lỗi, trạng thái `loading→loaded`, quyền truy cập hoặc phiên request mới chỉ vì ID dữ liệu không đổi. Equality tối ưu giá trị trạng thái; nó không thay thế việc lọc event, xử lý HTTP lỗi hoặc quản lý cancellation.

## 13. So sánh `toSignal`, `AsyncPipe`, `subscribe`, `toObservable`

| Cách dùng | Phù hợp nhất với | Thời điểm subscribe | Cleanup |
| --- | --- | --- | --- |
| `toSignal(source$)` | Cần giá trị đồng bộ trong component, `computed` hay template | **Ngay lúc tạo Signal** | Theo injection context (mặc định) |
| `source$ \| async` | Chỉ cần đọc Observable trong template | Khi view/pipe được tạo và dùng | `AsyncPipe` tự unsubscribe theo view |
| `source$.subscribe(...)` | Cần side effect có chủ sở hữu rõ ràng | Khi gọi `subscribe` | Caller tự quản hoặc `takeUntilDestroyed` |
| `toObservable(signal)` | Cần đưa state Signal sang pipeline RxJS | Tạo cơ chế theo dõi khi gọi `toObservable`; consumer nhận giá trị khi subscribe Observable kết quả | Effect nội bộ được dọn theo vòng đời owner |

### Khi nào dùng `AsyncPipe` là đơn giản nhất?

```ts
@Component({
  selector: 'app-suggestions',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (suggestions$ | async; as suggestions) {
      <p>{{ suggestions.length }} gợi ý</p>
    }
  `,
})
export class SuggestionsComponent {
  readonly suggestions$ = this.api.suggestions$;
}
```

Trong ví dụ này template chỉ cần danh sách, không có `computed` hay phép đọc đồng bộ ở TypeScript. `AsyncPipe` là một lựa chọn tự nhiên.

Nếu cần gộp nhiều giá trị Signal bằng `computed`:

```ts
readonly selectedCourseId = signal<string | null>(null);
readonly courses = toSignal(this.api.courses$, {
  initialValue: [] as readonly Course[],
});

readonly selectedCourse = computed(() =>
  this.courses().find(course => course.id === this.selectedCourseId()) ?? null,
);
```

Cách này giảm nhu cầu trộn Observable với subscription thủ công chỉ để cập nhật những bản sao state.

### Cẩn trọng với nhiều `AsyncPipe`

Mỗi `AsyncPipe` có thể tạo subscription cho biểu thức Observable của nó. Nếu lặp cùng một cold Observable ở nhiều template binding, có thể tạo request dư. Tương tự, nhiều lần gọi `toSignal` tạo nhiều subscription. Dùng **một view model** hoặc chia sẻ nguồn có chủ đích để tránh việc này.

## 14. Kết hợp với NgRx: selector Observable và nguồn chân lý

Trong NgRx, selector từ Store thường trả Observable state đã chọn:

```ts
import { Store } from '@ngrx/store';
import { toSignal } from '@angular/core/rxjs-interop';

// Bên trong component/service Angular có injection context.
// selectCourses và selectLoadStatus là selector feature đã định nghĩa.
const store = inject(Store);

const courses = toSignal(store.select(selectCourses), {
  initialValue: [] as readonly Course[],
});

const status = toSignal(store.select(selectLoadStatus), {
  initialValue: 'idle' as LoadStatus,
});
```

Điều này có thể phù hợp nếu ứng dụng vẫn giữ Store là **nguồn chân lý**, còn component chỉ cần đọc qua Signal. Không tạo thêm `BehaviorSubject` hoặc WritableSignal để cập nhật lại chính state Store một cách thủ công; điều đó dễ tạo **hai nguồn chân lý** và vòng đồng bộ.

Tùy API NgRx đang dùng, Store/selector có thể hỗ trợ đọc state qua Signal trực tiếp. Khi có API đó, cân nhắc sử dụng thay vì tự tạo nhiều bridge; quyết định phụ thuộc phiên bản và kiến trúc dự án.

### `requireSync` với selector?

Một số nguồn Store có thể phát giá trị đồng bộ khi subscribe. Nhưng đừng khẳng định **mọi pipeline selector đều luôn phát đồng bộ**: việc thêm `delay`, `observeOn`, `switchMap` sang HTTP hoặc operator khác có thể phá tính chất ấy. Nếu không có hợp đồng đồng bộ rõ ràng và kiểm thử, dùng `initialValue`/state ban đầu thích hợp thay vì `requireSync: true`.

### Action khác state

Nếu cần biết mỗi lần `loadRequested` được dispatch, phải xử lý luồng **action**. `toSignal(store.select(selectStatus))` chỉ giữ **trạng thái hiện tại**; hai action liên tiếp không đổi status không nhất thiết tạo hai giá trị Signal. Đừng dùng Signal để đếm mọi action nghiệp vụ.

## 15. Kiểm thử `toSignal`: giá trị khởi tạo, đồng bộ, lỗi và cleanup

Một bộ kiểm thử đúng cần xác nhận **giá trị** và **vòng đời subscription**. Với Angular, `TestBed.runInInjectionContext` cung cấp context cho những trường hợp test unit mà không tạo component; với test cleanup theo component, dùng `fixture.destroy()`.

### 15.1. `initialValue`, cập nhật và giá trị cuối sau complete

```ts
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

describe('toSignal basics', () => {
  it('đọc initialValue và cập nhật theo next', () => {
    TestBed.configureTestingModule({});

    const source = new Subject<number>();

    const value = TestBed.runInInjectionContext(() =>
      toSignal(source.asObservable(), { initialValue: -1 }),
    );

    expect(value()).toBe(-1);
    source.next(10);
    expect(value()).toBe(10);
    source.next(20);
    expect(value()).toBe(20);

    source.complete();
    expect(value()).toBe(20);
  });
});
```

Kiểm thử này khẳng định `complete` không làm Signal trở về giá trị ban đầu. `Subject` không phát lại giá trị trước đó cho subscriber muộn, nên nếu không có `initialValue`, trước `next` đầu kết quả sẽ là `undefined`.

Một test nữa nên xác nhận **subscription được tạo trước cả lần đọc Signal đầu tiên**:

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

it('toSignal subscribe ngay cả khi chưa ai đọc giá trị', () => {
  TestBed.configureTestingModule({});
  const started = jasmine.createSpy('producer started');

  const source$ = new Observable<number>(() => {
    started();
    return () => {};
  });

  TestBed.runInInjectionContext(() => {
    toSignal(source$, { initialValue: 0 });
    // Không gọi Signal() trong bài test này.
  });

  expect(started).toHaveBeenCalledTimes(1);
});
```

Lời gọi `toSignal` khởi động upstream theo hợp đồng của Observable nguồn; nó **không đợi** template đọc hoặc `computed` tiêu thụ Signal mới tạo.

### 15.2. `requireSync` bảo vệ đúng hợp đồng

```ts
import { BehaviorSubject, Subject } from 'rxjs';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';

it('requireSync hoạt động với nguồn phát đồng bộ', () => {
  TestBed.configureTestingModule({});

  const source = new BehaviorSubject(7);

  const value = TestBed.runInInjectionContext(() =>
    toSignal(source.asObservable(), { requireSync: true }),
  );

  expect(value()).toBe(7);
});

it('requireSync từ chối nguồn chưa phát đồng bộ', () => {
  TestBed.configureTestingModule({});

  const source = new Subject<number>();

  expect(() => TestBed.runInInjectionContext(() =>
    toSignal(source.asObservable(), { requireSync: true }),
  )).toThrow();
});
```

`requireSync` kiểm tra **giá trị có đến ngay trong subscription hay không**, không kiểm tra HTTP sẽ nhanh hay chưa đến sau một khoảng thời gian nào đó. Nếu pipeline có thể thay đổi, hãy tránh phụ thuộc tùy chọn này mà không có test.

### 15.3. Lỗi nguồn được ném khi đọc Signal

```ts
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

it('nguồn lỗi làm lần đọc Signal ném lỗi', () => {
  TestBed.configureTestingModule({});

  const source = new Subject<number>();

  const value = TestBed.runInInjectionContext(() =>
    toSignal(source.asObservable(), { initialValue: 0 }),
  );

  source.next(5);
  expect(value()).toBe(5);

  source.error(new Error('API failed'));
  expect(() => value()).toThrowError('API failed');
});
```

Nếu UI không muốn Signal có hành vi đọc-throws, hãy dùng `catchError` upstream để đổi lỗi thành `{kind:'error'}` và kiểm thử **state lỗi được phát qua `next`**.

### 15.4. Component destroy phải gây teardown

```ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

it('hủy subscription khi component bị destroy', () => {
  const release = jasmine.createSpy('teardown');

  const source$ = new Observable<number>(subscriber => {
    subscriber.next(1);

    // Giữ nguồn mở; chỉ destroy mới teardown.
    return () => release();
  });

  @Component({
    standalone: true,
    template: '',
  })
  class TestHostComponent {
    readonly value = toSignal(source$, { initialValue: 0 });
  }

  TestBed.configureTestingModule({
    imports: [TestHostComponent],
  });

  const fixture = TestBed.createComponent(TestHostComponent);

  expect(fixture.componentInstance.value()).toBe(1);
  expect(release).not.toHaveBeenCalled();

  fixture.destroy();

  expect(release).toHaveBeenCalledTimes(1);
});
```

Nếu chỉ kiểm tra `value() === 1`, test vẫn pass ngay cả khi subscription không được hủy. Assertion trên `release` mới chứng minh **teardown của producer đã chạy**.

### 15.5. HTTP cancellation bằng `HttpTestingController`

Một integration test nên kiểm tra rằng component tạo `toSignal(http.get(...))` bị destroy **trước khi request hoàn thành** thì HTTP subscription bị hủy. Mẫu test:

```ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  template: '',
})
class HttpSignalHost {
  private readonly http = inject(HttpClient);

  readonly courses = toSignal(
    this.http.get<readonly string[]>('/api/courses'),
    { initialValue: [] as readonly string[] },
  );
}

it('component destroy hủy request HTTP do toSignal đăng ký', () => {
  TestBed.configureTestingModule({
    imports: [HttpSignalHost],
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });

  const mock = TestBed.inject(HttpTestingController);
  const fixture = TestBed.createComponent(HttpSignalHost);
  const request = mock.expectOne('/api/courses');

  expect(request.cancelled).toBeFalse();

  fixture.destroy();

  expect(request.cancelled).toBeTrue();
  mock.verify();
});
```

Chính `request.cancelled === true` chứng minh HTTP subscription bị hủy; một assertion UI không còn hiển thị kết quả sau destroy **không đủ** để chứng minh request được abort ở phía client. Việc abort không bảo đảm máy chủ hoàn tác tác vụ đã bắt đầu.

## 16. Kiểm thử nhiều Signal không tạo HTTP/log trùng

Nếu nhiều consumer cần cùng dữ liệu, hãy kiểm tra **số lượt thực thi producer**, không chỉ kết quả.

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { defer, of, shareReplay, tap } from 'rxjs';

it('hai bridge chia sẻ một producer khi có shareReplay', () => {
  TestBed.configureTestingModule({});

  let starts = 0;
  let upstreamLogs = 0;

  const source$ = defer(() => {
    starts++;
    return of(42);
  }).pipe(
    tap(() => upstreamLogs++),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const [first, second] = TestBed.runInInjectionContext(() => [
    toSignal(source$, { requireSync: true }),
    toSignal(source$, { requireSync: true }),
  ]);

  expect(first()).toBe(42);
  expect(second()).toBe(42);
  expect(starts).toBe(1);
  expect(upstreamLogs).toBe(1);
});
```

Trường hợp này dùng `of(42)` hoàn thành đồng bộ, nên nguồn chia sẻ giữ giá trị để bridge thứ hai đọc replay. Trong ứng dụng thực tế, dù có `shareReplay`, **mỗi `toSignal` vẫn sở hữu một downstream subscription**. Khi cả hai bridge ở cùng owner, thường tạo **một** `toSignal` rồi dùng nhiều `computed` sẽ dễ kiểm soát hơn.

Một ca kiểm thử bổ sung nên xác nhận khi `shareReplay({ refCount:true })` có hai consumer, hủy một consumer **không** teardown upstream nếu consumer còn lại vẫn hoạt động; hủy consumer cuối trước khi nguồn hoàn thành mới dọn upstream.

## 17. Lỗi thường gặp và checklist review

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi `toSignal` trong getter/template method | Có thể tạo subscription mới liên tục; không có injection context | Tạo một lần ở field initializer/constructor |
| Dùng `requireSync: true` cho HTTP | Nguồn chưa phát đồng bộ, lỗi runtime | Dùng `initialValue` hoặc chấp nhận `undefined` |
| Dùng `initialValue: []` và coi đó là kết quả API rỗng | Không phân biệt chờ và kết quả rỗng thật | Dùng state `loading/loaded/error` |
| Không bắt lỗi Observable trước `toSignal` | Đọc Signal có thể ném lỗi sau HTTP thất bại | Bọc `catchError` thành trạng thái lỗi |
| `catchError` ở ngoài toàn bộ luồng input | Một lỗi request có thể làm pipeline kết thúc | Đặt handler bên trong `switchMap` |
| Tưởng `toSignal` tự hủy HTTP cũ khi query đổi | Nó chỉ giữ snapshot và quản lý subscription được sở hữu | Dùng `switchMap` cho cancellation theo truy vấn |
| Tạo nhiều `toSignal(http$)` trên một nguồn lạnh | Nhiều HTTP request hoặc side effect | Dùng một Signal/Observable chia sẻ |
| Dùng `manualCleanup` với nguồn vô hạn | Nguồn có thể sống ngoài vòng đời component | Giữ cleanup tự động hoặc có owner khác rõ ràng |
| Dùng `equal` chỉ so ID cho cả object | Có thể bỏ qua title/status/error/quyền thay đổi | Áp dụng equality đúng hợp đồng hoặc ở derived view |
| Coi một Signal là nhật ký mọi event | Chỉ có snapshot mới nhất, không nhất thiết mọi lần phát thành render | Xử lý action/event ở RxJS, lưu state dẫn xuất |
| Tự subscribe thêm nguồn đã dùng trong `toSignal` | Tạo thêm side effect/subscription | Một owner subscription hoặc share có chủ đích |
| Dùng `toSignal` trong service root cho state màn hình ngắn hạn | Subscription có thể sống rất lâu | Đặt bridge ở component/feature scope |
| Tưởng `complete` làm Signal reset | Signal vẫn giữ giá trị cuối | Biểu diễn trạng thái `completed` nếu cần |
| Chỉ test giá trị và bỏ qua teardown | HTTP/timer có thể còn chạy | Spy teardown, `fixture.destroy`, `request.cancelled` |
| Chuyển qua lại `toObservable` và `toSignal` không có lý do | Khó xác định nguồn chân lý, sinh subscription/lịch cập nhật thừa | Chọn ranh giới một chiều, rõ owner |

### Checklist trước khi merge

- [ ] Đã xác định **ai sở hữu** Observable và Signal kết quả.
- [ ] `toSignal` được tạo **một lần** trong injection context hợp lệ.
- [ ] Giá trị trước `next` đầu được mô hình hóa đúng: `undefined`, `initialValue` hoặc `requireSync`.
- [ ] Không dùng `requireSync` khi Observable có thể phát bất đồng bộ.
- [ ] HTTP lỗi được chuyển thành state có ý nghĩa nếu UI cần tiếp tục hoạt động.
- [ ] `switchMap` hủy đúng request cũ khi input đổi, không giao việc này cho `toSignal`.
- [ ] Cleanup mặc định được giữ cho nguồn dài hạn; dùng `manualCleanup` có lý do rõ ràng.
- [ ] `computed` dẫn xuất state; không tạo subscription mới khi đọc lại.
- [ ] Không dùng `equal` bỏ qua trường cần hiển thị hoặc trạng thái quyền/lỗi.
- [ ] Có test **giá trị**, **lỗi**, **complete** và **teardown**.
- [ ] Nếu có nhiều consumer, test số lần HTTP/producer thực sự chạy.
- [ ] Phân biệt rõ source of truth từ RxJS, Signals hoặc NgRx, tránh state mutable nhân bản.

## 18. Bài tập thực hành: chuyển luồng tìm kiếm thành Signal mà không làm rò rỉ request

Một màn hình học tập cần tìm khóa học. Dữ kiện:

- `query$` lần lượt phát `'a'` ở t = 0 ms, `'an'` ở t = 100 ms, `'angular'` ở t = 300 ms.
- Chỉ gửi HTTP nếu truy vấn không bị thay thế trong **250 ms**.
- Request đang chạy phải bị hủy **ngay khi truy vấn mới đến**, kể cả khi truy vấn mới chưa chờ đủ 250 ms.
- Khi HTTP thành công, API trả `readonly Course[]`.
- Khi HTTP lỗi, UI phát state `{ status: 'error', courses: [], message: '...' }`, vẫn tiếp tục nhận truy vấn mới.
- Khi component bị hủy, không còn timer hoặc HTTP subscription tiếp tục hoạt động.
- UI cần đọc `state()` và `computed(() => state().courses.length)`.

### Yêu cầu

1. Tạo `state$: Observable<SearchState>` từ `query$` với `switchMap` ngoài cùng và `timer(250)` nằm trong nhánh inner.
2. Giải thích vì sao `debounceTime(250)` đặt **trước** `switchMap` có thể trì hoãn thời điểm hủy request cũ.
3. Dùng `toSignal(state$, { initialValue: initialState })` ở component và giải thích tại sao không cần tự `subscribe`.
4. Tính thời điểm theo lịch sớm nhất để request cho `'angular'` bắt đầu. Nếu `'angular'` đến ở t = 300 ms và không có truy vấn sau, request bắt đầu vào khoảng bao nhiêu mili giây?
5. Với một nguồn HTTP `HttpClient.get`, có nên dùng `requireSync: true` không? Vì sao?
6. Khi source HTTP lỗi, mô tả khác nhau giữa **không có `catchError`** và **`catchError` bên trong inner request**.
7. Viết test `TestBed` cho `initialValue`, test `BehaviorSubject` với `requireSync`, test teardown trên `fixture.destroy()`.
8. Với HTTP testing, khởi tạo component, lấy request A, phát truy vấn B và assert request A bị hủy; sau đó destroy component và assert B bị hủy nếu còn pending.
9. Nếu UI có thêm một widget chỉ cần số lượng khóa học, bạn có gọi `toSignal` lại từ HTTP không? Thiết kế `computed` phù hợp.
10. Nếu nghiệp vụ cần đếm từng lần click “Tìm lại” với cùng query, tại sao chỉ dùng Signal chứa query hiện tại là chưa đủ?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Dùng `query$.pipe(switchMap(query => timer(250).pipe(switchMap(() => api.search(query).pipe(map(...), catchError(...)))))`. Có thể thêm `of(waiting)` trong mỗi nhánh để UI biết đang chờ.
2. Với `debounceTime` upstream, `switchMap` không thấy query mới cho đến khi debounce phát; request trước có thể tiếp tục trong khoảng chờ.
3. `toSignal` đăng ký một lần khi được tạo và tự cleanup theo vòng đời component; template đọc `state()`.
4. `'angular'` xuất hiện t = 300 ms nên request bắt đầu khoảng **550 ms** nếu không có thay đổi tiếp theo.
5. Không, HTTP thường phát bất đồng bộ; dùng state initial hoặc `undefined`.
6. Không bắt lỗi: lần đọc Signal sau terminal error có thể ném lỗi; bắt trong inner: phát state lỗi, luồng query ngoài còn sống.
7. Dùng `TestBed.runInInjectionContext` cho unit, dùng `fixture.destroy()` để chứng minh teardown component.
8. `HttpTestingController` xác nhận `TestRequest.cancelled`; không cần cố `flush` request đã hủy.
9. Không tạo bridge thứ hai không cần thiết; `readonly resultCount = computed(() => this.state().courses.length)`.
10. Signal giữ **giá trị hiện tại**, không ghi lại mọi hành động. Dùng một event stream/action retry riêng để tạo lượt request mới.

</details>

## Ghi nhớ

**`toSignal` chuyển một Observable thành Signal giữ giá trị `next` mới nhất và đăng ký nguồn ngay lúc được tạo.** Nó không tự hủy request cũ khi truy vấn thay đổi và không biến mỗi sự kiện thành một lần render riêng. Hãy chọn đúng **giá trị ban đầu** (`undefined`, `initialValue`, `requireSync`), tạo trong injection context, giữ cleanup tự động cho nguồn dài hạn, chuyển lỗi thành state trước khi tới Signal và dùng `switchMap` khi cần cancellation. Tạo **một bridge** ở đúng owner, dùng `computed` cho giá trị dẫn xuất, và kiểm thử cả dữ liệu lẫn **teardown** để tránh HTTP/timer còn hoạt động sau khi màn hình rời đi.
