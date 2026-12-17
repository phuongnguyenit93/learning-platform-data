# BehaviorSubject với giá trị hiện tại và dữ liệu khởi tạo

Khi một component Angular xuất hiện sau khi dữ liệu đã thay đổi, component đó cần biết **trạng thái hiện tại** chứ không chỉ nghe các sự kiện xảy ra từ thời điểm nó đăng ký. `BehaviorSubject` trong RxJS giải quyết nhu cầu này: nó luôn được khởi tạo bằng một giá trị, giữ giá trị mới nhất, rồi phát ngay giá trị đang giữ cho subscriber mới **khi Subject vẫn hoạt động**.

Bài học nằm trong chương **Subject và multicast** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng đến tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ và bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ở đây, trọng tâm là hiểu đúng **giá trị khởi tạo (seed)**, **giá trị hiện tại**, thời điểm subscriber nhận giá trị và cách ứng dụng chúng vào state của Angular.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `BehaviorSubject` bắt buộc nhận giá trị khi tạo và phát giá trị đó cho subscriber đầu tiên.
2. Dự đoán chính xác log của subscriber đăng ký sớm, đăng ký muộn, đăng ký sau `complete` hoặc `error`.
3. Phân biệt `Subject`, `BehaviorSubject`, `ReplaySubject(1)` và Observable cold trong bài toán giá trị ban đầu.
4. Thiết kế kiểu state khởi tạo rõ ràng như `idle/loading/success/error`, tránh coi dữ liệu chưa tải là dữ liệu rỗng.
5. Đóng gói `BehaviorSubject` trong service, công khai quyền đọc và cập nhật state bất biến.
6. Kết hợp với Angular Signals, RxJS bất đồng bộ và viết kiểm thử các chuyển đổi trạng thái.

## 1. BehaviorSubject là gì?

`BehaviorSubject<T>` vừa là **Observable** mà nhiều subscriber có thể quan sát, vừa là **Observer** mà chủ sở hữu có thể gọi `next(value)` để phát giá trị mới. Khác với `Subject<T>` thông thường, nó:

- Yêu cầu **một giá trị khởi tạo** ngay trong constructor: `new BehaviorSubject<T>(initialValue)`.
- Giữ **một giá trị gần nhất** làm giá trị hiện tại, không lưu toàn bộ lịch sử.
- Khi subscriber đăng ký lúc Subject còn hoạt động, nó phát **đồng bộ** giá trị hiện tại cho subscriber đó; sau đó subscriber tiếp tục nhận các lần `next` mới.
- Multicast: khi `next` được gọi, các subscriber đang hoạt động cùng nhận thông báo phát ra từ một nguồn chung.

~~~mermaid
flowchart LR
    I["new BehaviorSubject(0)"] --> B[("Current = 0")]
    A["Subscriber A đăng ký"] --> B
    B -->|"A nhận 0 ngay"| A
    N["next(1)"] --> B1[("Current = 1")]
    B1 -->|"A nhận 1"| A
    C["Subscriber B đăng ký muộn"] --> B1
    B1 -->|"B nhận 1 ngay"| C
    N2["next(2)"] --> B2[("Current = 2")]
    B2 -->|"A và B nhận 2"| AB["A, B"]
~~~

Đây là sơ đồ **diễn tiến thời gian** của một Subject: các hình trụ là những ảnh chụp trạng thái ở các thời điểm khác nhau, không phải ba đối tượng `BehaviorSubject` khác nhau.

### So sánh các nguồn

| Nguồn | Cần seed? | Subscriber mới nhận gì khi nguồn đang hoạt động? | Ví dụ sử dụng |
| --- | --- | --- | --- |
| `Subject<T>` | Không | Chỉ nhận emission từ sau khi đăng ký | Sự kiện click, thông báo tức thời |
| `BehaviorSubject<T>` | **Có** | Nhận ngay **một giá trị hiện tại**, rồi những giá trị mới | State hiện tại, lựa chọn bộ lọc |
| `ReplaySubject<T>(1)` | Không | Nhận tối đa một giá trị đã phát; nếu chưa phát thì chờ | Dữ liệu chưa có seed hợp lệ nhưng cần replay khi đã tải |
| Observable cold (ví dụ `of`, HTTP) | Không phải đặc tính seed | Thường khởi chạy một lần thực thi riêng cho mỗi subscription | Request HTTP, phép tính theo từng lượt |

Không nên dùng `BehaviorSubject` để mô hình hóa mọi sự kiện. Một sự kiện “đã bấm gửi” không nhất thiết có **giá trị hiện tại có ý nghĩa** để phát lại cho người vừa đăng ký. `BehaviorSubject` phù hợp với **state**, trong khi `Subject` thường phù hợp với **event**.

## 2. Quan sát giá trị khởi tạo và các subscriber đến muộn

Đọc đoạn RxJS dưới đây rồi dự đoán toàn bộ thứ tự `console.log`:

~~~typescript
import { BehaviorSubject } from 'rxjs';

const count$ = new BehaviorSubject<number>(0);

console.log('Trước A');
const a = count$.subscribe(value => console.log('A:', value));
console.log('Sau A');

count$.next(1);

console.log('Trước B');
const b = count$.subscribe(value => console.log('B:', value));
console.log('Sau B');

count$.next(2);
a.unsubscribe();
count$.next(3);
b.unsubscribe();
~~~

**Kết quả:**

~~~text
Trước A
A: 0
Sau A
A: 1
Trước B
B: 1
Sau B
A: 2
B: 2
B: 3
~~~

Có bốn điểm cần quan sát:

1. `new BehaviorSubject(0)` thiết lập current value bằng `0`, nhưng chưa in log của subscriber.
2. `subscribe(A)` gọi callback `A: 0` **trước khi** lời gọi subscribe trả về; do đó `A: 0` nằm giữa hai log “Trước A” và “Sau A”.
3. Sau `next(1)`, current value trở thành `1`. Subscriber B đến muộn lập tức nhận `1`, **không nhận lại 0**, vì `BehaviorSubject` chỉ nhớ giá trị mới nhất.
4. Sau khi A `unsubscribe`, nó không còn nhận `3`; B vẫn nhận vì subscription của B độc lập.

### Trục thời gian

~~~mermaid
sequenceDiagram
    participant Owner as Chủ sở hữu Subject
    participant S as BehaviorSubject
    participant A as Subscriber A
    participant B as Subscriber B
    Owner->>S: Khởi tạo seed = 0
    A->>S: subscribe()
    S-->>A: next(0) đồng bộ
    Owner->>S: next(1)
    S-->>A: next(1)
    B->>S: subscribe()
    S-->>B: next(1) đồng bộ
    Owner->>S: next(2)
    S-->>A: next(2)
    S-->>B: next(2)
    A->>S: unsubscribe()
    Owner->>S: next(3)
    S-->>B: next(3)
~~~

**Điều cốt lõi:** số lần `next` không bằng số lần subscriber nhận giá trị. Một emission gửi tới tất cả người đang đăng ký; một subscriber mới nhận thêm một emission ngay lúc đăng ký để biết giá trị hiện tại.

## 3. Current value không đồng nghĩa lịch sử sự kiện

Hãy so sánh hai cách lưu thông báo:

~~~typescript
import { BehaviorSubject, Subject } from 'rxjs';

const event$ = new Subject<string>();
const status$ = new BehaviorSubject<string>('idle');

event$.next('Đã lưu');
status$.next('success');

event$.subscribe(value => console.log('Event:', value));
status$.subscribe(value => console.log('Status:', value));
~~~

Log:

~~~text
Status: success
~~~

Người đăng ký `event$` bỏ lỡ sự kiện “Đã lưu” đã xảy ra. Người đăng ký `status$` nhận ngay state “success”, vì đây là **trạng thái hiện tại**. Do đó dùng `BehaviorSubject` cho một `toast$` có thể tạo hiệu ứng kỳ lạ: component mới mở lại hiển thị toast cũ như vừa xảy ra.

`BehaviorSubject` cũng **không phải event log**. Nếu owner gọi `next('loading')`, `next('success')`, `next('idle')` trước khi B đăng ký, B chỉ thấy `idle`. Nếu cần phát lại một số emission, `ReplaySubject` với cấu hình bộ đệm phù hợp hoặc hệ thống log sự kiện là bài toán khác.

### `value` và `getValue()`

Chủ sở hữu có thể lấy snapshot đồng bộ:

~~~typescript
const themeSubject = new BehaviorSubject<'light' | 'dark'>('light');

console.log(themeSubject.value);       // light
themeSubject.next('dark');
console.log(themeSubject.getValue());  // dark
~~~

`value` dựa trên `getValue()`. Đây là snapshot **ngay tại thời điểm đọc**, không tạo subscription và không tự thông báo khi có thay đổi sau đó. Sau khi Subject bị `error`, `getValue()` có thể ném lỗi; sau khi đối tượng Subject bị `unsubscribe` trực tiếp, việc đọc cũng không còn hợp lệ. Trong Angular, template thường nên dùng `async` pipe, Signal hoặc stream đọc thay vì liên tục truy cập `.value` thủ công.

## 4. Chọn dữ liệu khởi tạo đúng nghĩa nghiệp vụ

Giá trị seed không chỉ để “cho constructor chạy được”. Nó mô tả **những gì hệ thống biết tại thời điểm chưa có dữ liệu mới**.

| Dữ liệu | Seed có nghĩa | Seed dễ gây hiểu nhầm |
| --- | --- | --- |
| Số lượng mục đang chọn | `0` nếu mặc định chưa chọn mục nào | `0` khi thật ra chưa tải được tổng số từ server |
| Từ khóa tìm kiếm | Chuỗi rỗng nếu người dùng chưa nhập | Một từ khóa giả chỉ để có giá trị |
| Theme | `'system'` nếu ứng dụng mặc định theo hệ thống | `'light'` nếu chưa biết lựa chọn đã lưu mà lại hiển thị như xác định |
| Danh sách từ API | State `{ kind: 'idle' }` hoặc `{ kind: 'loading' }` | `[]` nếu UI sẽ hiểu “đã tải xong và không có dữ liệu” |
| Người dùng hiện tại | `{ kind: 'unknown' }` trước khi kiểm tra phiên | `null` nếu cùng dùng `null` cho cả “chưa kiểm tra” và “đã đăng xuất” |

**Phân biệt dữ liệu rỗng với dữ liệu chưa có.** Một danh sách rỗng `[]` có thể là kết quả hợp lệ từ API. Nếu khởi tạo `BehaviorSubject<Course[]>([])`, subscriber đến ngay lúc bắt đầu rất dễ hiểu nhầm là API đã trả về không có khóa học. Nên dùng kiểu state thể hiện cả tiến trình.

~~~typescript
interface Course {
  id: number;
  title: string;
}

type CoursesState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; items: readonly Course[] }
  | { kind: 'error'; message: string };

const coursesSubject = new BehaviorSubject<CoursesState>({
  kind: 'idle'
});
~~~

Luồng trạng thái có thể là:

~~~mermaid
stateDiagram-v2
    [*] --> idle
    idle --> loading: Bắt đầu tải
    loading --> success: HTTP thành công
    loading --> error: HTTP thất bại
    success --> loading: Làm mới
    error --> loading: Thử lại
    loading --> idle: Hủy và trả về mặc định
~~~

Trong `success`, `items: []` có nghĩa **đã tải xong nhưng kết quả trống**. Trong `idle`, chưa có yêu cầu hoặc chưa cần tải. `loading` có nghĩa yêu cầu đang chờ. Một kiểu hợp (discriminated union) giảm khả năng sinh ra tổ hợp bất hợp lý như `isLoading = true` đồng thời `hasError = true`.

### Vì sao không dùng `skip(1)` một cách máy móc?

Vì BehaviorSubject phát seed ngay khi subscribe, một số người thêm `skip(1)` để bỏ giá trị đầu. Cách làm đó **bỏ emission đầu tiên cho mỗi subscription**, kể cả khi nó chính là dữ liệu hiện tại cần hiển thị:

~~~typescript
import { BehaviorSubject, skip } from 'rxjs';

const state$ = new BehaviorSubject<'idle' | 'ready'>('idle');
state$.next('ready');

state$.pipe(skip(1)).subscribe(value => console.log(value));
// Không in "ready": snapshot hiện tại đã bị bỏ qua.
~~~

Nếu component cần phân biệt “chưa sẵn sàng”, hãy thiết kế state có nhánh `idle/loading` và **lọc theo ý nghĩa** khi thật sự cần. Không nên sửa nguồn `BehaviorSubject` thành `Subject` chỉ vì không muốn thấy seed.

## 5. Hoàn tất và lỗi: subscriber muộn có còn nhận current value?

Câu “BehaviorSubject luôn phát giá trị hiện tại cho subscriber mới” cần điều kiện: **Subject vẫn đang hoạt động**. Sau `complete` hoặc `error`, hành vi thay đổi.

~~~typescript
import { BehaviorSubject } from 'rxjs';

const progress$ = new BehaviorSubject<number>(0);
progress$.next(100);
progress$.complete();

progress$.subscribe({
  next: value => console.log('Muộn:', value),
  complete: () => console.log('Muộn: complete')
});
~~~

Kết quả:

~~~text
Muộn: complete
~~~

Subscriber đến **sau `complete()`** không nhận lại `100`; nó chỉ nhận thông báo `complete`. Subscriber đã đăng ký trước `complete` nhận giá trị theo thời điểm rồi nhận `complete`.

Trường hợp lỗi:

~~~typescript
import { BehaviorSubject } from 'rxjs';

const status$ = new BehaviorSubject<string>('idle');
status$.next('loading');
status$.error(new Error('Mất kết nối'));

status$.subscribe({
  next: value => console.log('Muộn:', value),
  error: error => console.log('Muộn:', error.message)
});
// Muộn: Mất kết nối
~~~

Vì `error` là thông báo kết thúc, subscriber muộn nhận **error**, không nhận lại `loading`.

| Trạng thái của BehaviorSubject | Subscriber mới nhận |
| --- | --- |
| Còn hoạt động, chưa `next` | Seed |
| Còn hoạt động, đã `next(x)` | Giá trị hiện tại x |
| Đã `complete()` | Chỉ `complete`, không replay x |
| Đã `error(e)` | Chỉ `error(e)`, không replay x |

Điểm khác đáng nhớ: `ReplaySubject(1)` có thể replay giá trị đã lưu rồi mới gửi `complete` hoặc `error` cho người đăng ký muộn, còn `BehaviorSubject` không replay current value sau khi đã dừng. Vì vậy, không nên coi hai lớp này hoán đổi hoàn toàn cho nhau.

Trong state service dùng lâu dài, **lỗi mạng thông thường nên là một giá trị state `{ kind: 'error' }`**, không phải gọi `subject.error(err)`. Làm như vậy giữ được khả năng chuyển từ error sang loading khi người dùng thử lại.

## 6. Thiết kế service Angular: quyền ghi tập trung, quyền đọc công khai

Để tránh nhiều component tùy ý gọi `next`, hãy giữ `BehaviorSubject` là field **private**, expose `asObservable()` để component chỉ đọc, và đưa mọi cập nhật qua các method có chủ đích.

Ví dụ feature chọn khóa học (dữ liệu hoàn toàn đồng bộ):

~~~typescript
import { Injectable } from '@angular/core';
import { BehaviorSubject, distinctUntilChanged, map } from 'rxjs';

interface SelectionState {
  readonly selectedIds: readonly number[];
}

@Injectable({ providedIn: 'root' })
export class CourseSelectionStore {
  private readonly stateSubject = new BehaviorSubject<SelectionState>({
    selectedIds: []
  });

  readonly state$ = this.stateSubject.asObservable();
  readonly count$ = this.state$.pipe(
    map(state => state.selectedIds.length),
    distinctUntilChanged()
  );

  toggle(id: number): void {
    const current = this.stateSubject.value;
    const selected = current.selectedIds.includes(id);
    const nextIds = selected
      ? current.selectedIds.filter(value => value !== id)
      : [...current.selectedIds, id];

    // Một object/array mới; không sửa trực tiếp state đang được chia sẻ.
    this.stateSubject.next({ selectedIds: nextIds });
  }

  clear(): void {
    this.stateSubject.next({ selectedIds: [] });
  }
}
~~~

Đọc ví dụ theo luồng:

~~~mermaid
flowchart LR
    E["Click chọn khóa học"] --> T["toggle(id)"]
    T --> N["Tạo SelectionState mới"]
    N --> B[("BehaviorSubject current state")]
    B --> O["state$ (asObservable)"]
    O --> U["async pipe / toSignal"]
    O --> C["map số phần tử → count$"]
    C --> V["Giao diện hiển thị số mục chọn"]
~~~

- Seed `{ selectedIds: [] }` hợp lệ vì khi khởi tạo feature, mặc định **chưa chọn mục nào**.
- `toggle` là **điểm cập nhật state**. `state$` và `count$` chỉ là đường đọc.
- `count$` là dữ liệu **dẫn xuất**; không giữ thêm `BehaviorSubject<number>` riêng rồi cố đồng bộ với mảng ID.
- Code tạo array/object mới thay cho việc `push` hoặc `splice` trên state cũ. `asObservable()` ngăn caller dùng `next`, nhưng không tự đóng băng sâu object đang được phát.

### Component đọc state bằng `toSignal`

~~~typescript
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { CourseSelectionStore } from './course-selection.store';

@Component({
  selector: 'app-course-selection',
  standalone: true,
  template: `
    <button type="button" (click)="store.toggle(101)">
      Chọn/bỏ chọn khóa 101
    </button>
    <p>Đang chọn {{ selectedCount() }} khóa học.</p>
  `
})
export class CourseSelectionComponent {
  readonly store = inject(CourseSelectionStore);

  readonly state = toSignal(this.store.state$, {
    requireSync: true
  });
  readonly selectedCount = computed(
    () => this.state().selectedIds.length
  );
}
~~~

Vì `state$` ở đây đi **trực tiếp** từ một `BehaviorSubject` còn hoạt động, nó phát seed đồng bộ khi `toSignal` subscribe. Tùy chọn `requireSync: true` cho phép Signal có giá trị ngay từ đầu mà không cần `initialValue`. **Chỉ dùng `requireSync` khi có bảo đảm nguồn phát đồng bộ trên lần subscribe đó.** Nếu thêm `debounceTime`, `delay`, lọc bỏ tất cả giá trị đầu hoặc chuyển sang HTTP Observable, bảo đảm này có thể không còn và `toSignal` sẽ báo lỗi nếu không nhận được giá trị đồng bộ.

Đối với template chỉ đọc Observable, có thể dùng `async` pipe thay vì `toSignal`. Cả `async` pipe và `toSignal` đều quản lý subscription theo vòng đời tương ứng. Tránh tạo `toSignal` liên tục trong hàm được gọi ở template; hãy khởi tạo một lần trong injection context và dùng lại Signal đó.

### Khi nào nên dùng Signals thay BehaviorSubject?

Nếu trạng thái chủ yếu được **đọc và cập nhật đồng bộ trong Angular**, `signal` và `computed` thường giúp code ngắn gọn. Nếu phần lớn luồng đã là **RxJS Observable** hoặc cần kết hợp nhiều luồng thời gian, `BehaviorSubject` có thể là điểm phát state phù hợp. NgRx thường hữu ích khi cần action/reducer/effect và state dùng chung có nhiều chuyển đổi. Dù chọn cách nào, chỉ duy trì **một nguồn sự thật** cho cùng một thông tin; đừng tự sao chép state giữa BehaviorSubject và writable Signal rồi cập nhật hai chiều.

## 7. BehaviorSubject là đầu vào của luồng bất đồng bộ

Giá trị khởi tạo không có nghĩa công việc bất đồng bộ đã hoàn tất. Trong màn hình tìm kiếm, `BehaviorSubject<string>('')` lưu **điều kiện tìm kiếm hiện tại**; kết quả API vẫn phải được mô hình hóa bằng trạng thái `idle/loading/success/error`.

Ví dụ service dùng một BehaviorSubject cho từ khóa, xử lý từ khóa mới bằng `switchMap` và chia sẻ kết quả cho nhiều subscriber:

~~~typescript
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import {
  BehaviorSubject, catchError, concat, distinctUntilChanged,
  map, of, shareReplay, switchMap, timer
} from 'rxjs';

interface Course {
  id: number;
  title: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string; message: string };

@Injectable({ providedIn: 'root' })
export class CourseSearchStore {
  private readonly http = inject(HttpClient);
  private readonly querySubject = new BehaviorSubject<string>('');

  readonly query$ = this.querySubject.asObservable();

  readonly state$ = this.query$.pipe(
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (!query) {
        return of<SearchState>({ kind: 'idle' });
      }

      return concat(
        of<SearchState>({ kind: 'loading', query }),
        timer(300).pipe(
          switchMap(() => this.http.get<Course[]>(
            '/api/courses', { params: { q: query } }
          )),
          map((items): SearchState => ({
            kind: 'success', query, items
          })),
          catchError(() => of<SearchState>({
            kind: 'error',
            query,
            message: 'Không thể tải kết quả. Hãy thử lại.'
          }))
        )
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  setQuery(query: string): void {
    this.querySubject.next(query);
  }
}
~~~

**Đường đi trong ví dụ:**

1. Subscriber đầu tiên của `state$` kích hoạt pipeline; `querySubject` phát ngay seed `''` nên pipeline đưa ra `idle`, **không gửi HTTP**.
2. Khi `setQuery('angular')` được gọi, `querySubject` phát từ khóa mới, pipeline phát `loading` và đợi khoảng 300 ms trước khi gửi HTTP.
3. Nếu người dùng đổi từ khóa trong lúc chờ hoặc request còn chạy, `switchMap` ngoài cùng unsubscribe nhánh cũ. Kết quả nhánh cũ không được đưa vào `state$` sau khi đổi nhánh.
4. Khi API thành công, pipeline phát `success`; khi API lỗi, `catchError` bên trong nhánh phát `error`, cho phép từ khóa mới tiếp tục kích hoạt tìm kiếm.
5. `shareReplay({ bufferSize: 1, refCount: true })` giúp các subscriber đang theo dõi **cùng thuộc tính state$** chia sẻ pipeline và nhận giá trị gần nhất.

~~~mermaid
flowchart TD
    SEED["BehaviorSubject seed: query = ''"] --> Q[("query$")]
    EVT["Người dùng đổi từ khóa"] --> SET["setQuery(query)"]
    SET --> Q
    Q --> M["trim / distinctUntilChanged"]
    M --> SM["switchMap thay nhánh"]
    SM --> D{"query rỗng?"}
    D -->|Có| I["idle"]
    D -->|Không| L["loading"]
    L --> DEB["timer 300 ms"]
    DEB --> API["HTTP GET"]
    API -->|Thành công| OK["success(items)"]
    API -->|Lỗi| ERR["error(message)"]
    I --> SH["shareReplay(1)"]
    OK --> SH
    ERR --> SH
    L --> SH
    SH --> UI["async pipe / toSignal → Template"]
~~~

Điều cần hiểu đúng về `shareReplay` ở ví dụ này: stream chỉ hoạt động khi có subscriber. Với `refCount: true`, khi tất cả subscriber rời đi trước khi nguồn hoàn tất, upstream bị unsubscribe; nếu có subscriber mới đến sau, pipeline có thể đăng ký lại vào `querySubject`, lấy current query và bắt đầu request mới. Không coi cache kết quả là vô hạn hoặc tự động hợp lệ cho mọi query. Nếu cần cache qua các phiên đăng ký, cần thiết kế rõ chính sách thời hạn và làm mới.

**Không dùng `subject.error(...)` cho lỗi HTTP ở đây.** Lỗi yêu cầu được biểu diễn thành `SearchState` có `kind: 'error'`; `querySubject` vẫn sống để xử lý thao tác thử lại. `HttpClient` cũng cần được đăng ký trong app, chẳng hạn bằng `provideHttpClient()` tại cấu hình ứng dụng.

Vì ví dụ sử dụng `distinctUntilChanged()` trên từ khóa đã chuẩn hóa, gọi lại `setQuery` với **đúng từ khóa cũ** sẽ không kích hoạt một request mới. Nếu giao diện có nút **Thử lại** khi cùng từ khóa gặp lỗi, hãy tạo một tín hiệu retry riêng và đưa nó vào luồng tìm kiếm, hoặc mô hình hóa yêu cầu tìm lại bằng một command có định danh mới. Điều này cần thể hiện rõ trong thiết kế và kiểm thử.

## 8. Những tình huống cạnh cần biết

### 8.1. Cùng một object bị sửa trực tiếp

~~~typescript
const subject = new BehaviorSubject<{ count: number }>({ count: 0 });

const current = subject.value;
current.count = 10; // Đột biến object mà nhiều nơi đang giữ tham chiếu.

// Không gọi next: subscriber không được thông báo bằng emission mới.
// Cách cập nhật có chủ đích:
subject.next({ ...subject.value, count: 11 });
~~~

Vấn đề không chỉ là không phát `next`; khi một observer đang giữ tham chiếu tới object cũ, việc đột biến làm snapshot không còn nhất quán. Dùng kiểu `readonly`, tạo object mới và chỉ expose Observable để giới hạn quyền ghi.

### 8.2. Khởi tạo bằng `null` mà không có ý nghĩa rõ

~~~typescript
type UserState =
  | { kind: 'checking' }
  | { kind: 'signedOut' }
  | { kind: 'signedIn'; userId: string };

const userStateSubject = new BehaviorSubject<UserState>({
  kind: 'checking'
});
~~~

Nếu `null` đại diện đồng thời cho “chưa kiểm tra” và “không có người dùng”, UI không thể phân biệt lúc nào nên vẽ spinner, lúc nào hiển thị nút đăng nhập. Chọn seed theo **nghĩa miền nghiệp vụ**.

### 8.3. Không tự động so sánh bằng nhau

~~~typescript
const level$ = new BehaviorSubject<number>(1);
level$.subscribe(value => console.log('level', value));
level$.next(1); // Vẫn phát thêm level 1.
~~~

`BehaviorSubject` không tự bỏ qua giá trị trùng. Nếu cần ngăn render/xử lý lặp ở nhánh đọc, có thể dùng `distinctUntilChanged()`. Với object, toán tử này mặc định so sánh tham chiếu; muốn so sánh theo thuộc tính phải cung cấp comparator phù hợp.

### 8.4. Subscriber mới có thể kích hoạt code ngay trong subscribe

~~~typescript
const ready$ = new BehaviorSubject<boolean>(true);

console.log('A');
ready$.subscribe(value => console.log('next', value));
console.log('B');
~~~

Log là `A`, `next true`, `B`. Callback nhận seed chạy **đồng bộ**, nên cần cẩn thận nếu callback thay đổi state khác hoặc gọi lại `next` trên chính Subject: các lượt phát có thể lồng nhau (*reentrancy*). Không dựa vào thứ tự callback của nhiều subscriber để triển khai quy tắc nghiệp vụ.

## 9. Kiểm thử BehaviorSubject và dữ liệu khởi tạo

Với behavior đồng bộ, kiểm thử trực tiếp thứ tự emission là đủ; không cần sleep hoặc fake timer.

~~~typescript
import { BehaviorSubject } from 'rxjs';

describe('BehaviorSubject current value', () => {
  it('phát seed ngay, rồi phát current value cho subscriber muộn', () => {
    const subject = new BehaviorSubject<number>(0);
    const a: number[] = [];
    const b: number[] = [];

    const subscriptionA = subject.subscribe(value => a.push(value));
    expect(a).toEqual([0]); // Phát đồng bộ khi subscribe.

    subject.next(1);
    const subscriptionB = subject.subscribe(value => b.push(value));
    subject.next(2);

    expect(a).toEqual([0, 1, 2]);
    expect(b).toEqual([1, 2]);

    subscriptionA.unsubscribe();
    subject.next(3);
    expect(a).toEqual([0, 1, 2]);
    expect(b).toEqual([1, 2, 3]);

    subscriptionB.unsubscribe();
  });

  it('subscriber đến sau complete chỉ nhận complete', () => {
    const subject = new BehaviorSubject<number>(10);
    subject.next(20);
    subject.complete();

    const events: string[] = [];
    subject.subscribe({
      next: value => events.push('next ' + value),
      complete: () => events.push('complete')
    });

    expect(events).toEqual(['complete']);
  });
});
~~~

Với service Angular, kiểm thử thêm đường nghiệp vụ thay vì chỉ xem `Subject.next` có hoạt động:

| Tình huống | Thao tác | Kết quả cần khẳng định |
| --- | --- | --- |
| Khởi tạo selection | Subscribe vào `state$` | Nhận ngay `selectedIds: []` |
| Cập nhật lựa chọn | `toggle(101)` | State mới có ID 101, state cũ không bị đột biến |
| Subscriber đến muộn | Toggle trước, subscribe sau | Nhận ngay tập ID hiện tại, không cần replay toàn bộ thao tác |
| Bỏ chọn | `toggle(101)` lần hai | Nhận danh sách rỗng; count dẫn xuất bằng 0 |
| Khởi tạo tìm kiếm | Subscribe `state$` khi query rỗng | `idle`, chưa có HTTP request |
| Đổi từ khóa khi đang tải | A đang chạy, nhập B | Kết quả A không ghi đè trạng thái B |
| HTTP lỗi | API báo lỗi | `kind: 'error'`; đổi query tiếp vẫn hoạt động |
| Không còn subscriber | Cả hai rời stream đang hoạt động | Chia sẻ `refCount` dừng upstream theo hợp đồng |

Đối với luồng HTTP, có thể dùng `HttpTestingController` trong Angular để điều khiển phản hồi; đối với mốc timer 300 ms, dùng `fakeAsync/tick` hoặc RxJS `TestScheduler` tùy cách viết test. Mục tiêu là chứng minh **seed, quyền ghi và kết quả mới nhất**, không dựa vào thời gian mạng thực.

## 10. Bài tập thực hành

**Tình huống:** màn hình quản lý khóa học có dropdown chọn trạng thái hiển thị `'all' | 'published' | 'draft'`. Khi mở trang, mặc định hiển thị tất cả. Hai component độc lập cùng đọc bộ lọc: một component hiển thị nhãn bộ lọc, component kia tải dữ liệu theo bộ lọc. Component hiển thị nhãn có thể xuất hiện sau khi người dùng đã đổi bộ lọc.

### Yêu cầu

1. Tạo service giữ bộ lọc bằng `BehaviorSubject`, đặt seed là `'all'`. Expose Observable chỉ đọc và method `setFilter`.
2. Dự đoán log khi A subscribe, đổi filter thành `'published'`, B subscribe muộn, rồi đổi thành `'draft'`.
3. Mô hình hóa API bằng các trạng thái `idle/loading/success/error`. Khi filter đổi nhanh, chỉ dùng kết quả phù hợp filter hiện tại.
4. Chỉ rõ vì sao `Subject` thuần và `ReplaySubject(1)` không hoàn toàn tương đương với `BehaviorSubject('all')` khi component đăng ký trước lần thay đổi đầu tiên.
5. Viết ít nhất ba kiểm thử cho seed, late subscriber và response cũ về sau response mới.

### Gợi ý tự đối chiếu

Một cách thiết kế là:

~~~typescript
import { BehaviorSubject } from 'rxjs';

type CourseFilter = 'all' | 'published' | 'draft';

const filterSubject = new BehaviorSubject<CourseFilter>('all');
const filter$ = filterSubject.asObservable();

// Điểm ghi được đặt trong service:
function setFilter(value: CourseFilter): void {
  filterSubject.next(value);
}
~~~

Nếu A subscribe trước khi đổi filter và B subscribe sau khi `setFilter('published')`, A nhận `all`, `published`, `draft`; B nhận `published`, `draft`. `Subject` thuần không phát `all` cho A lúc đăng ký. `ReplaySubject(1)` không yêu cầu seed nên trước khi có `next` đầu tiên, A có thể chưa nhận giá trị nào; nếu chủ động `next('all')` ngay thì hành vi khi còn hoạt động gần giống nhưng hợp đồng khởi tạo vẫn khác.

Đối với request, luồng `filter$` có thể đi qua `distinctUntilChanged`, `switchMap`, các trạng thái tải/thành công/lỗi và `shareReplay` nếu nhiều component đọc cùng kết quả. Đừng gọi `error` lên `filterSubject` cho lỗi API: bộ lọc phải còn hoạt động để người dùng thử lại hoặc đổi lựa chọn.

## Tổng kết

`BehaviorSubject` phù hợp khi luồng có **giá trị hiện tại có ý nghĩa ngay từ đầu** và subscriber mới cần nhận snapshot mới nhất. Nó yêu cầu seed, phát seed đồng bộ khi đăng ký, cập nhật current value qua `next` và multicast giá trị cho những subscriber đang theo dõi. Thiết kế Angular đáng tin cậy cần thêm **seed đúng nghiệp vụ, quyền ghi tập trung, state bất biến, xử lý lỗi bất đồng bộ bằng giá trị trạng thái và quản lý vòng đời subscription**. Khi nắm chắc những điều này, bạn có thể kết nối `BehaviorSubject` với Signals hoặc tổ chức luồng RxJS/NgRx mà không nhầm giá trị khởi tạo với dữ liệu đã tải xong.
