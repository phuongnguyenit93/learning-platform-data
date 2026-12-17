# Xử lý nguồn rỗng bằng `defaultIfEmpty` khi cần

## Mục tiêu học tập

Trong **Angular Reactive Programming**, chúng ta kết hợp luồng dữ liệu bằng **RxJS**, chuyển kết quả bất đồng bộ thành **Signals** và có thể quản lý trạng thái chia sẻ bằng **NgRx**. Khi xử lý dữ liệu, một Observable có thể **hoàn tất mà chưa từng phát giá trị**. Trường hợp này khác hẳn với việc HTTP trả một danh sách rỗng, hoặc một luồng phát giá trị `null` hay phát lỗi.

Bài học trong chương **Biến đổi và lọc** giải thích cách dùng toán tử `defaultIfEmpty` đúng lúc: chỉ bổ sung một giá trị dự phòng khi luồng hoàn tất **không có thông báo `next` nào**. Bạn cũng sẽ biết khi nào không nên dùng toán tử này, cách kết hợp với `filter`, `take`, `switchMap`, HTTP, Signals và cách kiểm thử các chuyển đổi trạng thái.

Sau bài học, bạn có thể:

1. Phân biệt **Observable rỗng**, **giá trị rỗng** và **Observable lỗi**.
2. Dự đoán chính xác `defaultIfEmpty` có phát giá trị dự phòng hay không trong từng tình huống.
3. Chọn vị trí đặt `defaultIfEmpty` trong pipeline để phản ánh đúng yêu cầu nghiệp vụ.
4. Kết hợp `defaultIfEmpty` với luồng HTTP/Angular và không làm mất thông tin lỗi.
5. Kiểm thử trường hợp không có bản ghi, có bản ghi, phát lỗi và hủy đăng ký.

## 1. "Nguồn rỗng" trong RxJS nghĩa là gì?

Một Observable có thể gửi ba loại thông báo:

- **`next(value)`**: phát một giá trị; có thể phát nhiều lần.
- **`error(err)`**: kết thúc luồng bằng lỗi.
- **`complete()`**: kết thúc luồng bình thường.

Trong ngữ cảnh `defaultIfEmpty`, **nguồn rỗng** là nguồn gửi `complete` **trước khi có bất kỳ `next` nào** trong phạm vi mà toán tử đang quan sát.

```text
Không rỗng:  source ── a ── b ── |      (có hai next, rồi complete)
Rỗng:        source ─────────── |      (không next, rồi complete)
Chưa kết thúc:source ─────────── …      (chưa next, cũng chưa complete)
Lỗi:         source ─────────── #      (error, không phải complete)
```

Ký hiệu `|` là hoàn tất, `#` là lỗi. Điều quan trọng: **rỗng là đặc tính của chuỗi thông báo, không phải ý nghĩa bên trong một giá trị**.

Ví dụ:

```ts
import { EMPTY, NEVER, of, throwError } from 'rxjs';

const empty$ = EMPTY;                       // complete ngay, không next
const emptyArray$ = of([]);                 // next([]) rồi complete
const nullValue$ = of(null);                // next(null) rồi complete
const zero$ = of(0);                        // next(0) rồi complete
const false$ = of(false);                   // next(false) rồi complete
const never$ = NEVER;                       // không next, không complete
const failed$ = throwError(() => Error('Lỗi')); // error
```

`EMPTY` hoàn tất ngay mà không phát. Ngược lại `of([])` **phát đúng một giá trị**, là mảng rỗng. `of(null)` cũng phát đúng một giá trị. `NEVER` không phát cũng không hoàn tất; nó không thể tự kích hoạt fallback của `defaultIfEmpty`.

Đây là nguyên nhân phổ biến khiến một người lập trình viết `defaultIfEmpty([])` sau HTTP GET nhưng không thấy điều gì thay đổi: HTTP vẫn đã phát **một lần** với giá trị `[]`.

## 2. `defaultIfEmpty` hoạt động như thế nào?

Cú pháp cơ bản:

```ts
import { defaultIfEmpty } from 'rxjs';

const result$ = source$.pipe(
  defaultIfEmpty(fallbackValue)
);
```

Toán tử theo dõi xem upstream đã phát `next` nào hay chưa:

- Nếu **đã có ít nhất một `next`**, nó chuyển tiếp các giá trị như bình thường; khi upstream hoàn tất, nó hoàn tất, **không** phát fallback.
- Nếu **chưa có `next` và upstream hoàn tất**, nó phát **một lần** `fallbackValue`, sau đó hoàn tất.
- Nếu upstream **lỗi**, lỗi được chuyển tiếp; fallback không thay lỗi.
- Nếu subscription **bị hủy trước khi hoàn tất**, fallback không được phát do hành động hủy đơn thuần.
- Nếu upstream **không bao giờ hoàn tất**, toán tử sẽ tiếp tục chờ.

```ts
import { EMPTY, of, defaultIfEmpty } from 'rxjs';

EMPTY.pipe(
  defaultIfEmpty('Không có bản ghi')
).subscribe(console.log);
// In: "Không có bản ghi"

of('Angular').pipe(
  defaultIfEmpty('Không có bản ghi')
).subscribe(console.log);
// In: "Angular" (không phát fallback)

of([] as string[]).pipe(
  defaultIfEmpty(['Dự phòng'])
).subscribe(console.log);
// In: [] (vì [] vẫn là một next hợp lệ)
```

### 2.1. Bảng dự đoán hành vi

| Nguồn trước `defaultIfEmpty('F')` | Những gì downstream nhận | Giải thích |
| --- | --- | --- |
| `EMPTY` | `'F'`, `complete` | Nguồn hoàn tất không có `next` |
| `of('A')` | `'A'`, `complete` | Đã có giá trị |
| `of(0)` | `0`, `complete` | `0` là một giá trị |
| `of(false)` | `false`, `complete` | `false` là một giá trị |
| `of('')` | `''`, `complete` | Chuỗi rỗng vẫn là giá trị |
| `of(null)` | `null`, `complete` | `null` vẫn là giá trị |
| `of([])` | `[]`, `complete` | Mảng rỗng vẫn là giá trị |
| `NEVER` | Không phát và không hoàn tất | Chưa có tín hiệu `complete` để quyết định |
| `throwError(() => err)` | `error(err)` | Fallback không bắt lỗi |
| Một nguồn đang chờ rồi bị `unsubscribe()` | Không phát fallback lúc hủy | Hủy subscription không tự tạo `complete` |

### 2.2. Ví dụ ngắn có nhiều lần phát

```ts
import { of, filter, defaultIfEmpty } from 'rxjs';

const positive$ = of(-3, -1, 0).pipe(
  filter(value => value > 0),
  defaultIfEmpty(0)
);

positive$.subscribe(value => console.log(value)); // 0
```

`of(-3, -1, 0)` là nguồn **có ba giá trị**. Nhưng sau `filter`, cả ba đều bị loại. `defaultIfEmpty` **không nhìn thấy** giá trị nào, nên khi `filter` hoàn tất nó phát `0`.

Điều này dẫn đến một quy tắc quan trọng: trạng thái **rỗng phải được xác định ở vị trí toán tử được đặt**. Một nguồn ban đầu có dữ liệu vẫn có thể trở nên rỗng sau khi lọc.

## 3. Khi nào thực sự cần `defaultIfEmpty`?

### 3.1. Sau `filter`: không có phần tử nào thỏa điều kiện

Ví dụ có các đề xuất khóa học, nhưng chỉ muốn đề xuất **khóa học đã xuất bản**. Ta lấy phần tử đầu tiên hợp lệ. Nếu không có phần tử nào, giao diện cần nhận một giá trị `null` để hiển thị “Chưa có gợi ý”.

```ts
import { from, filter, take, defaultIfEmpty } from 'rxjs';

interface Course {
  id: string;
  title: string;
  published: boolean;
}

const courses: Course[] = [
  { id: 'c1', title: 'RxJS nền tảng', published: false },
  { id: 'c2', title: 'Signals nâng cao', published: false }
];

const recommended$ = from(courses).pipe(
  filter(course => course.published),
  take(1),
  defaultIfEmpty<Course, null>(null)
);

recommended$.subscribe(course => console.log(course));
// In: null (không có khóa học đã xuất bản)
```

Diễn biến:

1. `from(courses)` phát từng khóa học riêng lẻ.
2. `filter` bỏ các khóa học chưa xuất bản.
3. `take(1)` chỉ lấy một khóa học hợp lệ đầu tiên. Nếu không tìm được, nó hoàn tất khi nguồn đầu vào hoàn tất.
4. `defaultIfEmpty(null)` phát một giá trị dự phòng khi **không có khóa học nào đi qua**.

Nếu nguồn có khóa học hợp lệ, toán tử sẽ phát khóa học đó rồi hoàn tất, không phát thêm `null`.

**Lưu ý về kiểu dữ liệu:** với `defaultIfEmpty(null)`, kiểu kết quả cần biểu diễn được cả `Course` lẫn `null`, tức `Course | null`. Không nên ép kiểu che mất khả năng `null`, vì người dùng của Observable cần biết khi nào không có đề xuất.

### 3.2. Sau một luồng tùy chọn được phép không phát

Một service có thể chủ động trả `EMPTY` khi tính năng “xem trước” chưa có dữ liệu. Nếu hợp đồng service nói rằng việc hoàn tất không phát là bình thường, caller có thể cung cấp fallback:

```ts
import { EMPTY, Observable, of, defaultIfEmpty } from 'rxjs';

interface Preview {
  id: string;
  label: string;
}

function previewSource(enabled: boolean): Observable<Preview> {
  return enabled
    ? of({ id: 'p1', label: 'Bản xem trước' })
    : EMPTY;
}

const preview$ = previewSource(false).pipe(
  defaultIfEmpty<Preview, null>(null)
);
// Subscriber nhận null rồi complete.
```

Đây là một hợp đồng khác với HTTP lỗi: “chưa có bản xem trước” là kết quả bình thường, còn lỗi mạng cần được xử lý riêng.

### 3.3. Khi kết quả `filter` không còn phần tử nhưng nghiệp vụ cần một trạng thái rõ ràng

```ts
import { from, filter, take, defaultIfEmpty, map } from 'rxjs';

type Result =
  | { kind: 'found'; value: number }
  | { kind: 'not-found' };

const result$ = from([2, 4, 6]).pipe(
  filter(value => value > 10),
  take(1),
  map((value): Result => ({ kind: 'found', value })),
  defaultIfEmpty<Result, Result>({ kind: 'not-found' })
);
```

Thay vì dùng `0` để biểu diễn “không tìm thấy” (dễ nhầm với giá trị hợp lệ), một **discriminated union** cho người đọc biết rõ kết quả thuộc loại `found` hay `not-found`. Đây là lựa chọn tốt khi dữ liệu số có thể bằng `0`, hoặc khi `null` cần mang nhiều ý nghĩa khác nhau.

## 4. Khi nào không nên dùng `defaultIfEmpty`?

### 4.1. HTTP trả mảng rỗng

`HttpClient.get<Course[]>('/api/courses')` thông thường phát **một phản hồi** rồi hoàn tất. Nếu server trả JSON `[]`, Observable đã phát `next([])` và `defaultIfEmpty` không làm gì.

```ts
const courses$ = http.get<Course[]>('/api/courses').pipe(
  defaultIfEmpty([{ id: 'fallback', title: 'Không có khóa học', published: false }])
);
```

Đoạn trên **không** tạo khóa học giả khi server trả `[]`. Cũng không nên đánh tráo dữ liệu rỗng bằng một bản ghi giả để hiển thị thông báo. Giao diện cần xử lý mảng rỗng một cách trung thực:

```ts
const courses$ = http.get<Course[]>('/api/courses').pipe(
  map(courses => ({
    courses,
    isEmpty: courses.length === 0
  }))
);
```

Trong template Angular, có thể dùng `@for (...) { ... } @empty { ... }`, hoặc tính `isEmpty` bằng `computed()` từ Signal chứa danh sách.

### 4.2. Muốn thay `null`, `undefined` hoặc chuỗi rỗng

Nếu nguồn đã phát `null`, `defaultIfEmpty` xem đó là một giá trị và không phát fallback. Khi yêu cầu là **thay giá trị không hợp lệ**, dùng `map` và biểu thức điều kiện phù hợp:

```ts
import { of, map } from 'rxjs';

const label$ = of<string | null>(null).pipe(
  map(label => label ?? 'Chưa có nhãn')
);
// Phát 'Chưa có nhãn'.
```

`??` chỉ thay `null` hoặc `undefined`, không thay `0`, `false` hay `''`. Nếu chuỗi trắng cũng không hợp lệ:

```ts
const displayLabel$ = of('  ').pipe(
  map(label => label.trim()),
  map(label => label.length ? label : 'Chưa có nhãn')
);
```

Có thể dùng `filter` để bỏ giá trị không hợp lệ rồi `defaultIfEmpty` **nếu nguồn chắc chắn hoàn tất**. Tuy nhiên với luồng sự kiện dài hạn, cách làm đó thường không có fallback vì luồng chưa hoàn tất; dùng `map` với giá trị dự phòng theo từng lần phát khi cần.

### 4.3. Luồng DOM, router, timer hoặc store kéo dài

`fromEvent(button, 'click')`, `FormControl.valueChanges`, `ActivatedRoute.paramMap`, `interval(...)` hoặc selector store có thể chạy rất lâu và không tự hoàn tất trong khi component còn tồn tại.

```ts
// Đây KHÔNG phải cách thêm giá trị ban đầu cho input:
const term$ = keywordControl.valueChanges.pipe(
  defaultIfEmpty('')
);
```

`defaultIfEmpty('')` chỉ có thể phát khi `valueChanges` **hoàn tất mà chưa phát gì**. Nếu cần **giá trị hiện tại khi bắt đầu đăng ký**, dùng `startWith(keywordControl.value)`:

```ts
import { startWith, distinctUntilChanged } from 'rxjs';

const term$ = keywordControl.valueChanges.pipe(
  startWith(keywordControl.value),
  distinctUntilChanged()
);
```

Router cũng vậy: nếu query parameter không có, dùng `map(params => params.get('category') ?? 'all')`, vì **thiếu tham số trong một giá trị `ParamMap`** khác với **Observable không phát giá trị**.

### 4.4. Luồng phát lỗi

`defaultIfEmpty` không thay `error`. Nếu HTTP trả mã lỗi hoặc mạng thất bại, ứng dụng nên phân biệt `error` với `not-found`. Có thể biến lỗi thành trạng thái rõ ràng bằng `catchError`, hoặc giữ lỗi để tầng phù hợp xử lý. Không tự động trả dữ liệu dự phòng rồi giấu lỗi nếu nghiệp vụ cần biết tải dữ liệu thất bại.

```ts
import { catchError, of, map } from 'rxjs';

type LoadResult<T> =
  | { kind: 'loaded'; data: T }
  | { kind: 'error'; message: string };

const state$ = http.get<Course[]>('/api/courses').pipe(
  map((data): LoadResult<Course[]> => ({ kind: 'loaded', data })),
  catchError(() => of<LoadResult<Course[]>>({
    kind: 'error',
    message: 'Không tải được dữ liệu'
  }))
);
```

HTTP trả `[]` trở thành `{ kind: 'loaded', data: [] }`. HTTP lỗi trở thành `{ kind: 'error', ... }`. Hai trạng thái không bị trộn.

## 5. Vị trí toán tử quyết định ý nghĩa fallback

### 5.1. Đặt trước hay sau `filter`

```ts
import { of, filter, defaultIfEmpty } from 'rxjs';

// A: Sau khi lọc hết, defaultIfEmpty phát 0.
const a$ = of(1, 2).pipe(
  filter(number => number > 10),
  defaultIfEmpty(0)
);

// B: Có giá trị đi qua defaultIfEmpty trước khi lọc.
// Sau đó filter loại hết: kết quả B không có next.
const b$ = of(1, 2).pipe(
  defaultIfEmpty(0),
  filter(number => number > 10)
);
```

Trong trường hợp A, toán tử quan sát **nguồn đã lọc** nên thấy luồng rỗng. Trong trường hợp B, toán tử thấy hai giá trị `1` và `2` nên không phát `0`, dù sau đó `filter` bỏ hết chúng.

Câu hỏi thiết kế: **“Rỗng” được định nghĩa trước hay sau điều kiện lọc?** Với yêu cầu “không tìm được sản phẩm hợp lệ”, fallback phải đặt **sau** bước lọc sản phẩm hợp lệ.

### 5.2. `startWith` và `defaultIfEmpty` không tương đương

`startWith(value)` phát một giá trị **ngay khi subscription bắt đầu**, kể cả nguồn sau đó còn phát dữ liệu. `defaultIfEmpty(value)` chỉ phát fallback khi nguồn hoàn tất mà chưa phát giá trị.

```ts
import { EMPTY, startWith, defaultIfEmpty } from 'rxjs';

// Phát 'loading', rồi 'empty', rồi complete.
const first$ = EMPTY.pipe(
  defaultIfEmpty('empty'),
  startWith('loading')
);

// Phát 'loading', rồi complete; không phát 'empty'.
const second$ = EMPTY.pipe(
  startWith('loading'),
  defaultIfEmpty('empty')
);
```

Trong `second$`, `startWith` đã phát `'loading'`, nên `defaultIfEmpty` không xem luồng là rỗng. Khi cần phân biệt đang tải với không có dữ liệu, hãy thiết kế **trạng thái riêng cho từng request** chứ không đặt fallback ở vị trí làm mất thông tin.

### 5.3. So sánh với `take(1)`, `first()` và `throwIfEmpty`

| Công cụ | Với nguồn hoàn tất mà không phát giá trị | Khi dùng |
| --- | --- | --- |
| `take(1)` | Hoàn tất mà không phát | Muốn lấy tối đa một giá trị |
| `take(1), defaultIfEmpty(fallback)` | Phát fallback rồi hoàn tất | Muốn lấy tối đa một giá trị, có phương án không tìm thấy |
| `first()` không có default | Phát `EmptyError` | Bắt buộc phải có ít nhất một giá trị |
| `first(predicate, defaultValue)` | Phát giá trị mặc định khi không tìm thấy và nguồn hoàn tất | Cần phần tử đầu thỏa điều kiện, có default |
| `throwIfEmpty()` | Chuyển việc thiếu giá trị thành lỗi | Thiếu dữ liệu là lỗi hợp đồng |
| `toArray()` | Phát `[]` khi nguồn hoàn tất | Muốn gom mọi phần tử thành một mảng, kể cả mảng rỗng |

Ví dụ:

```ts
import { EMPTY, first, take, defaultIfEmpty, toArray } from 'rxjs';

EMPTY.pipe(
  take(1),
  defaultIfEmpty('Không có')
).subscribe(console.log);
// Phát 'Không có'.

EMPTY.pipe(
  toArray()
).subscribe(console.log);
// Phát [].

EMPTY.pipe(
  first()
).subscribe({
  error: error => console.log(error.name)
});
// Phát EmptyError vào kênh error.
```

Đặt `defaultIfEmpty` **sau** `first()` không biến `EmptyError` thành fallback, bởi `first()` đã phát lỗi, không phải hoàn tất rỗng. Nếu dùng `first`, truyền default theo đúng API hoặc dùng `filter + take(1) + defaultIfEmpty` để thể hiện rõ các bước.

### 5.4. `catchError` có thể vô tình làm mất ý nghĩa lỗi

```ts
import { EMPTY, catchError, defaultIfEmpty } from 'rxjs';

// Rủi ro: chuyển mọi lỗi thành EMPTY trước rồi thành fallback.
const ambiguous$ = http.get<Course[]>('/api/courses').pipe(
  catchError(() => EMPTY),
  defaultIfEmpty([] as Course[])
);
```

Nếu HTTP lỗi, downstream nhận `[]` giống hệt tình huống không có dữ liệu. Cách này **chỉ phù hợp nếu hợp đồng nghiệp vụ chủ ý coi mọi lỗi như danh sách rỗng**; trong phần lớn màn hình cần thông báo lỗi, phải giữ trạng thái lỗi riêng.

Trong ví dụ Angular ở mục 6, `catchError` tạo `kind: 'error'`, còn `defaultIfEmpty(null)` chỉ mô tả việc không tìm thấy phần tử sau lọc; hai nhánh có ý nghĩa khác nhau.

### 5.5. Tác động của `toArray` đến việc rỗng

Giả sử muốn xuất toàn bộ ID hợp lệ:

```ts
import { from, filter, map, toArray, defaultIfEmpty } from 'rxjs';

const ids$ = from([
  { id: 'a', enabled: false },
  { id: 'b', enabled: false }
]).pipe(
  filter(item => item.enabled),
  map(item => item.id),
  toArray(),
  defaultIfEmpty(['fallback'])
);
// Phát [] chứ không phát ['fallback'].
```

`toArray()` **tự phát mảng rỗng** khi upstream hoàn tất không có phần tử. Do đó `defaultIfEmpty` đặt sau nó không kích hoạt. Nếu mục tiêu là một mảng kết quả thì `[]` thường chính là giá trị đúng, không cần thêm fallback.

## 6. Ví dụ Angular hoàn chỉnh: gợi ý khóa học đã xuất bản

Giả định API `GET /api/courses?q=<term>` trả mảng `Course[]`, trong đó một khóa học có `published: boolean`. Màn hình cần hiển thị **khóa học đã xuất bản đầu tiên** trong kết quả. Nếu server trả mảng rỗng hoặc toàn khóa học chưa xuất bản, hiển thị “Chưa có khóa học phù hợp”. Nếu HTTP lỗi, hiển thị thông báo lỗi.

Ví dụ dùng **Angular 17+**, Signals, RxJS và `HttpClient`. Cần cấu hình `provideHttpClient()` ở bootstrap. Endpoint, bộ lọc xuất bản và kiểu dữ liệu là giả định minh họa.

```mermaid
flowchart LR
    K["Signal: term"] --> O["toObservable + debounce"]
    O --> S["switchMap: HTTP GET"]
    S --> A["Course[]"]
    A --> F["from + filter(published) + take(1)"]
    F --> D["defaultIfEmpty(null)"]
    D --> L["ready(course | null)"]
    S --> E["catchError -> error"]
    L --> V["toSignal -> Template"]
    E --> V
```

### 6.1. Mã component

```ts
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  defaultIfEmpty,
  distinctUntilChanged,
  filter,
  from,
  map,
  mergeMap,
  of,
  startWith,
  switchMap,
  take
} from 'rxjs';

interface Course {
  id: string;
  title: string;
  published: boolean;
}

type RecommendationState =
  | { kind: 'loading'; course: null }
  | { kind: 'ready'; course: Course | null }
  | { kind: 'error'; course: null };

const INITIAL_STATE: RecommendationState = {
  kind: 'loading',
  course: null
};

@Component({
  selector: 'app-recommended-course',
  standalone: true,
  template: `
    <label>
      Tìm khóa học
      <input #searchBox
             (input)="term.set(searchBox.value)"
             placeholder="Nhập từ khóa" />
    </label>

    @if (state().kind === 'loading') {
      <p>Đang tìm khóa học...</p>
    }

    @if (state().kind === 'error') {
      <p role="alert">Không tải được khóa học. Hãy thử lại.</p>
    }

    @if (state().kind === 'ready') {
      @if (state().course; as course) {
        <p>Gợi ý: {{ course.title }}</p>
      } @else {
        <p>Chưa có khóa học phù hợp.</p>
      }
    }
  `
})
export class RecommendedCourseComponent {
  private readonly http = inject(HttpClient);

  // Nguồn trạng thái đồng bộ do component sở hữu.
  readonly term = signal('');

  // Mỗi lần từ khóa mới có hiệu lực, hủy đăng ký HTTP cũ.
  readonly state = toSignal(
    toObservable(this.term).pipe(
      map(value => value.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap(term =>
        this.http.get<Course[]>('/api/courses', {
          params: { q: term }
        }).pipe(
          // HTTP phát một mảng; from chuyển mảng thành từng Course.
          mergeMap(courses => from(courses)),
          filter(course => course.published),
          take(1),
          // Nếu không có khóa học nào qua bộ lọc, phát null.
          defaultIfEmpty<Course, null>(null),
          map((course): RecommendationState => ({
            kind: 'ready',
            course
          })),
          startWith({
            kind: 'loading',
            course: null
          } as RecommendationState),
          // Lỗi HTTP có nhánh riêng, không bị hiểu thành "không tìm thấy".
          catchError(() => of<RecommendationState>({
            kind: 'error',
            course: null
          }))
        )
      )
    ),
    { initialValue: INITIAL_STATE }
  );
}
```

### 6.2. Vì sao `defaultIfEmpty` đặt ở vị trí này?

- **HTTP `get<Course[]>`** luôn được kỳ vọng phát một giá trị mảng ở nhánh thành công. Nếu mảng là `[]`, bản thân HTTP **không rỗng** theo nghĩa RxJS.
- **`mergeMap(courses => from(courses))`** tạo các thông báo `next(course)`, mỗi khóa học một thông báo. Với mảng `[]`, inner `from([])` hoàn tất mà không phát; kết quả sau `mergeMap` cũng có thể hoàn tất rỗng.
- **`filter(course => course.published)`** có thể loại toàn bộ khóa học, khiến pipeline không còn `next`.
- **`take(1)`** chọn một khóa học hợp lệ đầu tiên; nếu không có, nó hoàn tất mà không phát.
- **`defaultIfEmpty(null)`** chuyển trường hợp *không có khóa học hợp lệ* thành một giá trị `null` có thể hiển thị.
- **`map`** chuyển `Course | null` thành `RecommendationState` có `kind: 'ready'`. Như vậy “không tìm thấy” thuộc trạng thái tải thành công, còn HTTP lỗi thuộc `kind: 'error'`.
- **`startWith`** phát trạng thái `loading` khi mỗi request bắt đầu; đặt *sau* `defaultIfEmpty` để không vô hiệu hóa fallback.
- **`catchError`** đặt trong HTTP nội bộ, nên một lỗi không kết thúc toàn bộ luồng từ khóa; người dùng có thể nhập tiếp để thử lại.

`toSignal` được tạo trong injection context của component và quản lý subscription theo vòng đời của nó. Khi component bị hủy, Angular dọn subscription; khi từ khóa mới phát, `switchMap` hủy đăng ký yêu cầu cũ. Hủy subscription phía client có thể khiến Angular ngừng chờ kết quả HTTP, nhưng không bảo đảm máy chủ hoàn tác công việc đã thực hiện.

**Chú ý về debounce:** khi người dùng vừa gõ một ký tự mới, `debounceTime(250)` chưa phát từ khóa ngay. Trong khoảng đó, request cũ vẫn có thể trả kết quả; `switchMap` chỉ thay thế request khi từ khóa mới thực sự được phát. Nếu giao diện yêu cầu vô hiệu hóa kết quả cũ ngay khi bắt đầu gõ, cần thiết kế thêm cơ chế đánh dấu dữ liệu không còn hợp lệ.

### 6.3. Các tình huống vận hành

| Tình huống | HTTP trả về hoặc phát tín hiệu | Kết quả UI |
| --- | --- | --- |
| Có khóa học đã xuất bản | `[{ id: 'a', published: false }, { id: 'b', published: true }]` | `ready` với khóa học `b` |
| Có khóa học nhưng không khóa nào xuất bản | `[{ id: 'a', published: false }]` | `ready` với `course: null` |
| Danh sách rỗng | `[]` | `ready` với `course: null` |
| Server lỗi | HTTP `error` | `error`, không giả làm “không tìm thấy” |
| Đổi từ khóa trong lúc request cũ chờ | Có một query mới sau debounce | Hủy đăng ký request cũ; chỉ dùng kết quả còn hiệu lực |
| Component bị hủy | Unsubscribe toàn pipeline | Không cập nhật màn hình cũ; không tự phát fallback do hủy |

### 6.4. Khi lọc trên client thì có cần RxJS rườm rà như vậy không?

Không nhất thiết. Nếu API đã trả toàn bộ danh sách và component giữ danh sách đó trong một Signal, có thể dùng `computed` để chọn khóa học đầu tiên hợp lệ:

```ts
import { computed, signal } from '@angular/core';

const courses = signal<readonly Course[]>([]);
const recommendation = computed(
  () => courses().find(course => course.published) ?? null
);
```

`Array.find` trả `undefined` khi không tìm thấy; `?? null` thay thế giá trị đó **trong phép tính đồng bộ**. Đây là cách đơn giản hơn khi không cần chuyển mảng thành nhiều giá trị Observable. `defaultIfEmpty` hữu ích khi **chính pipeline Observable có thể hoàn tất mà không phát**, chẳng hạn sau bước lọc và lấy một phần tử từ một nguồn nhiều thông báo.

Nguyên tắc thiết kế: chọn `computed` cho dữ liệu dẫn xuất đồng bộ từ Signals, chọn `map`/`filter`/`defaultIfEmpty` cho luồng RxJS khi hợp đồng phát giá trị và hoàn tất đòi hỏi, và dùng NgRx selector cho dữ liệu dẫn xuất từ trạng thái được NgRx sở hữu.

## 7. Những lỗi thiết kế cần tránh

### 7.1. Nhầm “không có kết quả” với “không có thông báo”

`of([])`, `of(null)`, `of(0)` đều đã phát `next`. `defaultIfEmpty` không kiểm tra nội dung giá trị. Nếu muốn thay danh sách rỗng theo nghiệp vụ, dùng `map`, `computed` hoặc một trạng thái `isEmpty` rõ ràng.

### 7.2. Đặt fallback trước bước lọc

Khi có mục tiêu “không có giá trị nào thỏa điều kiện”, phải lọc trước rồi mới dùng `defaultIfEmpty`. Nếu đặt fallback trước `filter`, toán tử không biết phần tử sau này bị loại hết.

### 7.3. Dùng fallback để che lỗi mạng

`catchError(() => EMPTY)` rồi `defaultIfEmpty([])` có thể biến lỗi HTTP thành “không có dữ liệu”. Nếu cần phân biệt, ánh xạ lỗi sang trạng thái `error`, và chỉ dùng fallback cho nguồn hoàn tất rỗng hợp lệ.

### 7.4. Dùng `defaultIfEmpty` để thêm dữ liệu khi khởi tạo

`FormControl.valueChanges`, DOM event, router và timer dài hạn không tự hoàn tất khi chưa có event. `defaultIfEmpty` không thay được `startWith` hoặc việc đọc giá trị hiện tại của Signal.

### 7.5. Đặt `defaultIfEmpty` sau một `startWith` dùng để phát loading

`startWith` đã phát một `next`, vì vậy `defaultIfEmpty` sau nó sẽ không phát fallback. Đưa fallback vào pipeline chọn dữ liệu **trước** khi biến kết quả thành các thông báo trạng thái tải.

### 7.6. Mặc định unsubscribe sẽ kích hoạt fallback

`unsubscribe()` dừng subscription; bản thân hành động đó không phải `complete` và không làm `defaultIfEmpty` phát giá trị. Cẩn thận với toán tử **chủ động hoàn tất** chuỗi bằng notifier như `takeUntil`: nó có thể tạo một tín hiệu complete ở nhánh downstream. Vì vậy không đặt fallback sai vị trí sau toán tử vòng đời nếu việc hủy component có thể bị diễn giải thành “không tìm thấy dữ liệu”.

### 7.7. Dùng giá trị dự phòng có thể nhầm với dữ liệu hợp lệ

Nếu `0`, `false` hoặc `''` đều có ý nghĩa hợp lệ, dùng chúng làm “không có dữ liệu” có thể gây hiểu nhầm. Dùng `null` với kiểu union rõ ràng hoặc một trạng thái `{ kind: 'not-found' }`.

### 7.8. Đưa HTTP vào một `subscribe` lồng nhau

Khi một bộ lọc thay đổi, không gọi `http.get(...).subscribe(...)` trong subscription của nguồn thay đổi chỉ để rồi đẩy vào Subject khác. Dùng `switchMap` để gắn vòng đời HTTP với tham số đầu vào, kết hợp `catchError` ở mức request và `toSignal` hoặc `takeUntilDestroyed` để quản lý vòng đời Angular.

## 8. Kiểm thử đúng hợp đồng `defaultIfEmpty`

### 8.1. Kiểm thử đơn vị các trường hợp nền tảng

Các ví dụ dưới đây dùng Jasmine và RxJS đồng bộ, có thể đặt trong một file spec của dự án Angular.

```ts
import {
  EMPTY,
  NEVER,
  of,
  throwError,
  defaultIfEmpty,
  filter,
  take
} from 'rxjs';

describe('defaultIfEmpty', () => {
  it('phát dự phòng khi nguồn hoàn tất không có next', () => {
    const seen: number[] = [];

    EMPTY.pipe(
      defaultIfEmpty(99)
    ).subscribe(value => seen.push(value));

    expect(seen).toEqual([99]);
  });

  it('không thay mảng rỗng do source đã phát', () => {
    const seen: string[][] = [];

    of([] as string[]).pipe(
      defaultIfEmpty(['fallback'])
    ).subscribe(value => seen.push(value));

    expect(seen).toEqual([[]]);
  });

  it('phát dự phòng khi filter loại toàn bộ phần tử', () => {
    const seen: number[] = [];

    of(1, 2, 3).pipe(
      filter(value => value > 10),
      take(1),
      defaultIfEmpty(0)
    ).subscribe(value => seen.push(value));

    expect(seen).toEqual([0]);
  });

  it('không tự tạo fallback khi bị unsubscribe', () => {
    const seen: string[] = [];

    const sub = NEVER.pipe(
      defaultIfEmpty('fallback')
    ).subscribe(value => seen.push(value));

    sub.unsubscribe();
    expect(seen).toEqual([]);
  });

  it('giữ lỗi thay vì thay bằng fallback', () => {
    const errors: string[] = [];
    const seen: string[] = [];

    throwError(() => Error('network failed')).pipe(
      defaultIfEmpty('fallback')
    ).subscribe({
      next: value => seen.push(value),
      error: error => errors.push(error.message)
    });

    expect(seen).toEqual([]);
    expect(errors).toEqual(['network failed']);
  });
});
```

Bốn điều kiện phải được phân biệt: **không phát rồi complete**, **phát một giá trị có nội dung rỗng**, **error**, và **không hoàn tất trước khi unsubscribe**.

### 8.2. Kiểm thử thời gian ảo bằng `TestScheduler`

Với nguồn có lịch phát theo thời gian, `TestScheduler` giúp khẳng định fallback xuất hiện **đúng lúc hoàn tất**, chứ không xuất hiện ngay lúc subscription bắt đầu.

```ts
import { defaultIfEmpty } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('defaultIfEmpty with marbles', () => {
  it('phát fallback tại thời điểm nguồn rỗng complete', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('---|');
      const result$ = source$.pipe(defaultIfEmpty('F'));

      expectObservable(result$).toBe('---(f|)', { f: 'F' });
    });
  });

  it('không phát fallback nếu đã có giá trị', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('--a|', { a: 'A' });
      const result$ = source$.pipe(defaultIfEmpty('F'));

      expectObservable(result$).toBe('--a|', { a: 'A' });
    });
  });
});
```

Các test này trực tiếp kiểm tra **hợp đồng toán tử**. Khi muốn kiểm thử Angular HTTP, hãy dùng công cụ kiểm thử HTTP của Angular để phát dữ liệu lỗi hoặc thành công có chủ đích.

### 8.3. Kiểm thử với HTTP giả lập trong Angular

Ví dụ với `HttpTestingController` minh họa đúng tình huống HTTP trả **mảng có phần tử nhưng tất cả đều bị filter loại**:

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { defaultIfEmpty, filter, from, mergeMap, take } from 'rxjs';

describe('course recommendation from HTTP', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('trả null khi không có khóa học đã xuất bản', () => {
    const seen: (Course | null)[] = [];

    http.get<Course[]>('/api/courses').pipe(
      mergeMap(courses => from(courses)),
      filter(course => course.published),
      take(1),
      defaultIfEmpty<Course, null>(null)
    ).subscribe(course => seen.push(course));

    httpMock.expectOne('/api/courses').flush([
      { id: 'c1', title: 'Angular', published: false }
    ]);

    expect(seen).toEqual([null]);
  });
});
```

Khi kiểm thử component đầy đủ, bổ sung các trường hợp HTTP trả `[]`, có khóa học hợp lệ, server lỗi, người dùng đổi từ khóa trước khi request cũ trả, và component bị hủy. Đối với debounce, dùng thời gian giả hoặc `TestScheduler`; không cần cho test chờ thời gian thực.

### 8.4. Bảng tự kiểm các chuyển đổi trạng thái

| Đầu vào hoặc sự kiện | Kết quả nên kiểm tra |
| --- | --- |
| `EMPTY` → `defaultIfEmpty(F)` | Phát `F` rồi complete |
| `of([])` → `defaultIfEmpty(F)` | Phát `[]`, không phát `F` |
| `of(0)` → `defaultIfEmpty(F)` | Phát `0` |
| Nguồn phát phần tử không hợp lệ → `filter` loại hết | Fallback phát khi nguồn đã lọc hoàn tất |
| Có phần tử hợp lệ đầu tiên → `take(1)` | Phần tử đó phát, không phát fallback |
| Nguồn phát lỗi | Đi vào kênh lỗi, fallback không tự thay lỗi |
| `NEVER` hoặc nguồn bị unsubscribe trước complete | Không có fallback |
| HTTP trả danh sách rỗng `[]` | UI thể hiện kết quả rỗng hợp lệ |
| HTTP lỗi | UI hiển thị lỗi, không giả làm “không tìm thấy” |
| Truy vấn mới được phát trong lúc HTTP cũ chờ | `switchMap` chỉ giữ kết quả của request còn hiệu lực |

## 9. Bài tập thực hành

Bạn xây dựng trang **chọn khóa học nổi bật** trong Angular. Backend giả định trả danh sách qua `GET /api/courses?level=<level>`, trong đó mỗi khóa học có `id`, `title`, `level`, `published` và `rating`.

Người dùng chọn `level`. Nghiệp vụ cần lấy **khóa học đã xuất bản đầu tiên có `rating >= 4`** trong danh sách trả về. Nếu không tìm được, hiển thị “Chưa có khóa học đạt điều kiện”. Nếu HTTP lỗi, phải hiển thị thông báo lỗi riêng. Khi người dùng đổi `level` trong lúc request cũ chờ, không cho kết quả lỗi thời ghi đè UI.

**Yêu cầu:**

1. Chỉ rõ đâu là nguồn sự kiện/bộ lọc, đâu là Observable kết quả HTTP, đâu là dữ liệu dẫn xuất.
2. Viết pipeline `HttpClient.get<Course[]>` → tách phần tử bằng `from` → `filter` → `take(1)` → `defaultIfEmpty(null)`.
3. Dùng `switchMap` ở luồng thay đổi `level`, ánh xạ kết quả sang trạng thái `loading / ready / error`, rồi chuyển sang Signal để template đọc.
4. Giải thích vì sao HTTP trả `[]` **không tự kích hoạt** `defaultIfEmpty` nếu đặt nó ngay sau `http.get<Course[]>`.
5. Viết test cho bốn trường hợp: có bản ghi đạt điều kiện; không có bản ghi phù hợp; HTTP lỗi; hủy request cũ khi `level` mới đến.
6. Đề xuất cách làm khác bằng `computed` nếu danh sách khóa học đã nằm trong Signal, và so sánh độ đơn giản của hai cách.

**Gợi ý tự đối chiếu:** nguồn HTTP một lần phát có thể chứa `[]`; chỉ khi tách mảng thành nhiều thông báo bằng `from` rồi lọc hết, luồng phần tử mới hoàn tất mà không có `next` để `defaultIfEmpty` phát `null`. Đặt `catchError` trong từng HTTP request để lỗi không giết toàn chuỗi chọn `level`; dùng `switchMap` nếu chỉ kết quả mới nhất còn giá trị; chọn `computed(() => courses().find(...) ?? null)` khi dữ liệu đã ở trạng thái đồng bộ.

## Ghi nhớ

- **`defaultIfEmpty` xử lý luồng hoàn tất không phát giá trị**, không kiểm tra xem giá trị có phải `[]`, `0`, `false`, `''` hay `null`.
- **Vị trí đặt toán tử quyết định khái niệm “rỗng”.** Khi muốn fallback sau khi không còn phần tử hợp lệ, đặt sau `filter` và các bước lựa chọn.
- **Không dùng `defaultIfEmpty` thay cho `startWith`, `map` hay `catchError`.** Giá trị ban đầu, giá trị rỗng và lỗi là ba tình huống khác nhau.
- **Lỗi và hủy không tương đương hoàn tất rỗng.** Đừng che lỗi HTTP hoặc mong unsubscribe phát fallback.
- **Trong Angular, giữ ranh giới rõ ràng:** RxJS điều phối nguồn bất đồng bộ và fallback theo hợp đồng; Signals/NgRx giữ và dẫn xuất trạng thái hiển thị; `switchMap` kiểm soát yêu cầu cũ; kiểm thử xác nhận từng nhánh `loading / ready / error`.
