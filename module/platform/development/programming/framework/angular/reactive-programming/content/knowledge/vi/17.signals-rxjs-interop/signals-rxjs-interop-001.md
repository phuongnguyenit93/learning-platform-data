# Lựa chọn Signal cho state và Observable cho chuỗi sự kiện bất đồng bộ

Một màn hình Angular thường phải trả lời đồng thời hai câu hỏi: **“Giá trị hiện tại là gì?”** và **“Khi một sự kiện mới xảy ra, những công việc bất đồng bộ nào phải bắt đầu, bị thay thế hoặc kết thúc?”**. Ví dụ, ô tìm kiếm cần hiển thị ngay từ khóa đang gõ, nhưng request tới server chỉ nên được thực hiện sau khoảng chờ; khi từ khóa mới đến, kết quả tìm kiếm cũ không được phép ghi đè dữ liệu mới. Nếu dùng một công cụ cho mọi việc mà không phân biệt hai câu hỏi trên, ứng dụng dễ bị lặp trạng thái, rò subscription hoặc race condition.

Bài này thuộc chương **Signals và RxJS** trong module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, thay thế yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm là **lựa chọn ranh giới trách nhiệm** giữa Signal và Observable; đây là nguyên tắc thiết kế, **không** phải quy tắc cứng rằng “Signal luôn là state, Observable luôn là event”.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **snapshot hiện tại**, **sự kiện theo thời gian**, **quá trình bất đồng bộ** và **trạng thái kết quả bất đồng bộ**.
2. Chọn `signal`, `computed`, `Observable` và `Subject` theo nhu cầu tiêu thụ dữ liệu, không chỉ theo cách dữ liệu được tạo ra.
3. Hiểu các đặc điểm khác nhau của Signal (đọc đồng bộ, dependency tracking) và Observable (notification, subscription, complete/error/teardown).
4. Dùng `toSignal` và `toObservable` đúng vòng đời, hiểu trường hợp emission bị gộp sau khi Signal ổn định.
5. Xây màn hình tìm kiếm dùng Signal cho state, RxJS `switchMap` cho request và một kiểu trạng thái rõ ràng cho loading/success/error.
6. Nhận diện chỗ cần hủy HTTP cũ, tránh gọi `subscribe` trong `computed` và tránh biến state thành event log.
7. Kiểm thử quyết định thiết kế bằng marble test, `HttpTestingController` và kiểm tra hủy component.

## 1. Đừng chọn API trước khi định nghĩa dữ liệu

Hãy phân loại thứ ứng dụng đang xử lý:

| Câu hỏi | Ví dụ trong trang khóa học | Công cụ thường hợp lý |
| --- | --- | --- |
| **Giá trị hiện tại là gì?** | Từ khóa, bộ lọc, ID đang chọn, chế độ giao diện | `signal` hoặc Store state |
| **Giá trị nào tính được từ state?** | Danh sách lọc, số khóa hoàn thành, nút có được bật không | `computed` hoặc selector |
| **Một hành động vừa xảy ra?** | Nhấn Lưu, nhấn Làm mới, gửi lệnh thanh toán | Event stream, handler/command hoặc NgRx action |
| **Có nhiều notification theo thời gian?** | WebSocket, router events, giá trị form thay đổi, chuỗi tìm kiếm | `Observable` |
| **Cần điều phối công việc bất đồng bộ?** | Debounce, retry, timeout, hủy request cũ | Toán tử RxJS hoặc Effect có chính sách rõ |
| **UI đang thấy tình trạng nào?** | Idle, đang tải, thành công, lỗi, dữ liệu cũ | Signal/Store state hoặc Observable state dùng với `AsyncPipe` |

Đây là **những mục đích sử dụng**, không phải những nhóm dữ liệu loại trừ nhau. Ví dụ `FormControl.valueChanges` là Observable các lần thay đổi, nhưng giá trị form mới nhất cũng có ý nghĩa như state. `BehaviorSubject` và selector Observable của NgRx có thể biểu diễn current state. Một Signal cũng có thể chứa trạng thái “đang tải”, mặc dù trạng thái ấy được cập nhật bởi request bất đồng bộ.

**Câu hỏi thực dụng:** nếu một subscriber đến muộn, nó cần biết **giá trị hiện hành** hay cần **chứng kiến mọi sự kiện đã xảy ra**? Nếu cần giá trị hiện hành, mô hình state là trọng tâm. Nếu cần bảo đảm xử lý từng lệnh, một event stream với hợp đồng phân phối phù hợp quan trọng hơn.

~~~mermaid
flowchart TD
    IN["Nguồn đầu vào: người dùng / server"] --> Q{"Mục đích"}
    Q -->|"Đọc giá trị hiện tại"| S["Signal / Store state"]
    Q -->|"Xử lý chuỗi sự kiện"| E["Observable / action stream"]
    S --> C["computed / selector"]
    E --> O["debounce / switchMap / retry / timeout"]
    O --> R["Kết quả: loading / success / error"]
    R --> S
    C --> V["Angular template"]
    S --> V
~~~

## 2. Signal và Observable có hợp đồng khác nhau

### Signal

Signal là nơi chứa một **giá trị đọc đồng bộ**. Đọc bằng cách gọi Signal như hàm `current()`. Writable Signal hỗ trợ `set/update`, còn `computed` mô tả giá trị dẫn xuất **lazy và memoized** theo những Signal thực sự được đọc.

~~~typescript
import { computed, signal } from '@angular/core';

const keyword = signal('');
const includeArchived = signal(false);

const normalizedKeyword = computed(
  () => keyword().trim().toLocaleLowerCase('vi')
);

const canSearch = computed(
  () => normalizedKeyword().length >= 2
);

keyword.set(' Angular ');
console.log(normalizedKeyword()); // angular
console.log(canSearch());         // true
includeArchived.set(true);
~~~

Lời gọi `keyword()` trả giá trị **ngay tại thời điểm đọc**, không phải một Promise. Khi đọc trong `computed`, `effect` hoặc template Angular, hệ thống có thể theo dõi dependency để cập nhật consumer tương ứng. Thay đổi `includeArchived` trong ví dụ không buộc `canSearch` tính lại, vì nó không phải dependency của phép tính đó.

Signal **không có sẵn các thông báo `complete/error`** như một Observable. Nếu cần biểu diễn lỗi, mô hình nó thành dữ liệu, chẳng hạn `{ kind: 'error', message }`. Tương tự, cập nhật một Signal nhiều lần không mặc định tạo một “event log” bảo toàn từng giá trị trung gian cho mọi consumer.

### Observable

Observable mô tả **một nguồn notification theo thời gian**. Một subscription có thể nhận không hoặc nhiều `next`, sau đó `complete` hoặc `error`; consumer có thể `unsubscribe` và kích hoạt teardown phù hợp.

~~~typescript
import { Observable } from 'rxjs';

const progress$ = new Observable<number>(subscriber => {
  let tick = 0;
  const id = setInterval(() => subscriber.next(++tick), 1000);

  return () => clearInterval(id);
});

const subscription = progress$.subscribe(value => {
  console.log('Tiến độ:', value);
});

// Khi không còn quan tâm:
subscription.unsubscribe();
~~~

Trong ví dụ trên, subscription gắn với timer thực, và teardown dọn timer khi unsubscribe. Với một Observable cold như `HttpClient.get`, subscribe thường bắt đầu request; với `Subject`, nhiều subscriber nghe chung một producer. **Không được mặc định mọi Observable đều cold hoặc đều có giá trị hiện tại ngay khi subscribe.**

### Bảng so sánh

| Khía cạnh | Signal | Observable |
| --- | --- | --- |
| Nhận giá trị hiện tại | `state()` đồng bộ | Tùy nguồn; có thể cần emission mới |
| Theo dõi cập nhật | Reactive dependency khi đọc trong consumer | `subscribe` để nhận notification |
| Dẫn xuất | `computed` | `map`, `scan`, `combineLatest` và các toán tử |
| Thứ tự sự kiện | Không phải event log tự động | Có thể mô tả chuỗi `next` và thứ tự notification |
| Lỗi / hoàn tất | Mô hình thành dữ liệu hoặc xử lý trong API liên quan | Kênh `error` và `complete` rõ ràng |
| Hủy / teardown | Theo consumer/lifecycle Angular | `unsubscribe`, `takeUntilDestroyed`, `switchMap`, v.v. |
| Thay thế request cũ | Không tự cung cấp quy tắc hủy HTTP | `switchMap` unsubscribe inner cũ |
| Hiển thị trong template | Gọi `state()` | `AsyncPipe` hoặc chuyển bằng `toSignal` |

**Kết luận tạm thời:** chọn Signal khi nơi đọc cần **current value và dẫn xuất đồng bộ**; chọn Observable khi cần **điều phối notification, bất đồng bộ và vòng đời subscription**. Sau đó tạo ranh giới interop nếu hai phía cần trao đổi dữ liệu.

## 3. Dẫn xuất đồng bộ: computed tốt hơn sao chép state bằng subscribe

Giả sử người dùng chọn nhiều khóa học; tổng số khóa đã chọn hoàn toàn tính được từ danh sách ID.

~~~typescript
import { computed, signal } from '@angular/core';

const selectedIds = signal<readonly number[]>([1, 3]);
const selectedCount = computed(() => selectedIds().length);
const hasSelection = computed(() => selectedCount() > 0);

selectedIds.update(ids => [...ids, 5]);
console.log(selectedCount()); // 3
console.log(hasSelection());  // true
~~~

Không cần một subscription chỉ để đồng bộ `selectedCount`:

~~~typescript
import { computed, signal } from '@angular/core';

const items = signal<readonly number[]>([1, 2]);
// Cách dư thừa, cần tránh khi dữ liệu chỉ là dẫn xuất:
const totalWritable = signal(0);
// Một effect/subscribe khác phải sao chép items().length vào totalWritable...

// Nên dùng một giá trị dẫn xuất:
const totalDerived = computed(() => items().length);
~~~

Nếu lưu hai bản writable của cùng một sự thật, ứng dụng phải lo thứ tự cập nhật, cleanup và trường hợp một bản bị quên cập nhật. `computed` giảm duplication và tự theo dõi dependency.

Tuy nhiên, đừng đặt request HTTP, `dispatch` hay một `subscribe` bên trong `computed`: callback computed có thể được gọi lại khi Angular cần tính giá trị, chứ **không** phải một lệnh điều phối công việc bất đồng bộ có chính sách hủy.

## 4. Khi dữ liệu là chuỗi sự kiện: RxJS giúp diễn đạt chính sách thời gian

Một event như “người dùng nhập từ khóa” có thể kích hoạt chuỗi thao tác:

1. Chuẩn hóa chuỗi.
2. Bỏ những từ khóa trùng theo quy tắc nghiệp vụ.
3. Chờ 300 ms trước khi gọi API.
4. Khi từ khóa mới tới, hủy/loại kết quả của nhánh cũ.
5. Chuyển phản hồi hoặc lỗi thành trạng thái UI.

RxJS cung cấp các toán tử mô tả những chính sách đó:

~~~typescript
import {
  debounceTime, distinctUntilChanged, map,
  Observable, switchMap
} from 'rxjs';

declare const input$: Observable<string>;
declare const searchApi: (query: string) => Observable<readonly string[]>;

const results$ = input$.pipe(
  map(value => value.trim()),
  distinctUntilChanged(),
  debounceTime(300),
  switchMap(query => searchApi(query))
);
~~~

Pipeline trên **không** giữ snapshot current-value đồng bộ để template gọi như Signal; nó mô tả **các emission và công việc bất đồng bộ**. Một vấn đề khác: vì `debounceTime` đặt **trước** `switchMap`, request cũ chỉ bị thay khi từ khóa mới **đi qua debounce**. Trong khoảng 300 ms đó, kết quả request cũ vẫn có thể tới. Nếu quy tắc là “ngay khi gõ mới phải vô hiệu hóa request cũ”, cần đưa sự kiện mới tới `switchMap` **trước** khoảng chờ, rồi đặt timer và HTTP bên trong cùng inner.

### Chọn toán tử theo ý nghĩa nghiệp vụ

| Toán tử bậc cao | Cách xử lý khi có event mới | Trường hợp thường gặp |
| --- | --- | --- |
| `switchMap` | Unsubscribe inner cũ và theo inner mới | Tìm kiếm, đọc chi tiết theo ID, refresh mới nhất |
| `concatMap` | Đợi inner trước hoàn tất rồi mới xử lý inner kế tiếp | Các lệnh cần thực thi tuần tự |
| `exhaustMap` | Bỏ qua event mới khi inner trước chưa hoàn tất | Chặn nhấn Gửi trùng trong lúc đang xử lý |
| `mergeMap` | Cho nhiều inner chạy đồng thời | Công việc độc lập có thể song song |

**Không dùng `switchMap` mặc định cho mọi lệnh ghi.** Unsubscribe request có thể làm consumer thôi quan tâm, nhưng không bảo đảm server đã hủy side effect. Với lệnh thanh toán/ghi dữ liệu, cần chọn chính sách theo tính idempotent, thứ tự và yêu cầu nghiệp vụ.

## 5. Ranh giới kiến trúc: state hiện hành, ý định và kết quả

Một thiết kế hữu ích:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant S as Signal state
    participant E as Event stream
    participant R as RxJS pipeline
    participant API as HTTP API
    participant UI as Template
    U->>S: Sửa query hiển thị
    U->>E: Phát ý định tìm kiếm
    E->>R: Event query mới
    R->>R: Hủy inner cũ / đặt timer
    R->>API: GET khi tới hạn
    API-->>R: Thành công hoặc lỗi
    R->>S: Cập nhật SearchState hợp lệ
    S-->>UI: Đọc state() để render
~~~

Ba lớp có trách nhiệm độc lập:

- **State đầu vào:** `query`, `selectedId`, `sortMode`; nơi đọc có thể lấy snapshot hiện tại.
- **Event/command:** “gõ mới”, “nhấn refresh”, “lưu dữ liệu”; cần định nghĩa lượt nào được xử lý, bỏ qua hay xếp hàng.
- **State đầu ra:** `idle/waiting/loading/success/error`; giúp UI mô tả tình trạng hiện hành, chứ không yêu cầu UI tự suy đoán từ trạng thái HTTP.

Không cần ba hệ thống state khác nhau. Ta có thể giữ query bằng một Signal, dùng `Subject` làm event đầu vào và chuyển Observable kết quả thành Signal bằng `toSignal`. Với feature sử dụng NgRx, Store có thể sở hữu state còn action/effect điều phối công việc.

## 6. toSignal: từ Observable sang current-value state

`toSignal` trong `@angular/core/rxjs-interop` subscribe vào Observable và cung cấp một Signal giữ giá trị mới nhất nhận được. Đây là cầu nối cho những nơi muốn đọc state bằng `state()`.

~~~typescript
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import { catchError, map, of } from 'rxjs';

interface Course {
  readonly id: number;
  readonly title: string;
}

type LoadState =
  | { kind: 'loading' }
  | { kind: 'success'; items: readonly Course[] }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-course-loader',
  standalone: true,
  template: `
    @if (state().kind === 'loading') {
      <p>Đang tải...</p>
    } @else if (state().kind === 'error') {
      <p role="alert">Không tải được danh sách.</p>
    } @else {
      <p>Dữ liệu đã sẵn sàng.</p>
    }
  `
})
export class CourseLoaderComponent {
  private readonly http = inject(HttpClient);

  private readonly state$ = this.http.get<readonly Course[]>(
    '/api/courses'
  ).pipe(
    map((items): LoadState => ({ kind: 'success', items })),
    catchError(() => of<LoadState>({
      kind: 'error', message: 'Không tải được danh sách.'
    }))
  );

  readonly state = toSignal(this.state$, {
    initialValue: { kind: 'loading' } as LoadState
  });
}
~~~

Ví dụ cần cấu hình `provideHttpClient()` trong ứng dụng. Giá trị `initialValue` biểu thị trạng thái loading khi HTTP chưa phản hồi; không cần thêm `startWith` chỉ để phát cùng trạng thái mặc định lần nữa. `toSignal` **subscribe ngay khi được tạo**, không chờ đến lúc template đọc `state()`. Vì thế, một nguồn HTTP cold ở đây có thể bắt đầu request trong quá trình tạo component.

### Những hợp đồng cần ghi nhớ

| Trường hợp | Hành vi cần hiểu |
| --- | --- |
| Observable chưa phát giá trị | `toSignal(source$)` có thể trả `undefined` khi chưa có `initialValue` |
| Có `initialValue` | Signal có giá trị mặc định ngay, sau đó được thay bởi emission |
| `requireSync: true` | Chỉ dùng khi source **được bảo đảm phát đồng bộ ngay lúc subscribe**; nếu không, vi phạm hợp đồng runtime |
| Observable phát lỗi chưa được xử lý | Lỗi có thể được ném khi Signal được đọc; nên chuyển sang state lỗi trước bridge |
| Observable complete | Signal thường giữ **giá trị cuối cùng**, không có `complete` giống RxJS |
| Nhiều lần gọi `toSignal` | Có thể tạo nhiều subscription vào source cold; không lặp bridge không cần thiết |
| Component/injector bị hủy | Theo mặc định, bridge tự unsubscribe theo injection context tạo nó |

**Ví dụ requireSync phù hợp:**

~~~typescript
import { BehaviorSubject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Trong một Angular injection context hợp lệ:
const onlineSubject = new BehaviorSubject<boolean>(true);
const online = toSignal(onlineSubject, { requireSync: true });

console.log(online()); // boolean, không cần undefined/initialValue.
~~~

`BehaviorSubject` phát giá trị hiện có ngay khi subscribe, nên đáp ứng hợp đồng này. Nếu sau đó thêm `debounceTime(300)` hoặc một toán tử biến emission thành bất đồng bộ, **không** thể giữ giả định `requireSync: true`.

### Cleanup thuộc về owner tạo bridge

Một `toSignal` tạo trong component thường được dọn khi component bị hủy. Nhưng nếu tạo trong **service root**, subscription có thể tồn tại suốt ứng dụng. Điều này có thể là chủ đích với state toàn cục, nhưng không phù hợp cho mọi request chỉ phục vụ một màn hình. Chọn scope provider và vòng đời bridge theo owner.

## 7. toObservable: đưa Signal vào pipeline RxJS

`toObservable` chuyển một Signal thành Observable để bạn dùng các toán tử RxJS. Nó dựa trên cơ chế effect của Angular để quan sát Signal.

~~~typescript
import { Component, inject, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import {
  catchError, distinctUntilChanged, map, of,
  shareReplay, switchMap
} from 'rxjs';

interface Course {
  readonly id: number;
  readonly title: string;
}

@Component({
  selector: 'app-search-bridge',
  standalone: true,
  template: `
    <input [value]="query()" (input)="onInput($event)" />
  `
})
export class SearchBridgeComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  readonly results$ = toObservable(this.query).pipe(
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(q =>
      q.length >= 2
        ? this.http.get<readonly Course[]>('/api/courses', {
            params: { q }
          }).pipe(catchError(() => of([] as readonly Course[])))
        : of([] as readonly Course[])
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  onInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
~~~

Đây là **mẫu cầu nối**, template chưa subscribe `results$`, nên Observable HTTP nằm trong `switchMap` chưa chạy cho đến khi có consumer, ví dụ `AsyncPipe`. `toObservable` được tạo trong injection context của component. Nó không tự biến mọi request thành công việc eager; bridge có cơ chế effect để quan sát Signal, còn pipeline HTTP cold vẫn phụ thuộc subscription.

### Quan trọng: Signal ổn định không phải event log

~~~typescript
query.set('a');
query.set('ab');
query.set('abc');
~~~

Khi ba cập nhật xảy ra liên tiếp trong cùng một lượt thực thi, `toObservable` **không bảo đảm phát đủ ba giá trị**. Các emission tiếp theo thường phản ánh Signal sau khi Angular ổn định; nhiều lần `set` đồng bộ có thể được gộp, chỉ còn `abc`.

Điều này phù hợp nếu cần **current query mới nhất**, nhưng không phù hợp nếu nghiệp vụ yêu cầu **ghi lại mọi thao tác**. Ví dụ “mỗi lần nhấn xác nhận thanh toán” không nên chỉ đếm từ thay đổi của một `signal<boolean>` vì hai lần nhấn có thể mang cùng một state.

### Khi nào dùng Subject thay vì toObservable?

Nếu cần phát ý định **ngay tại điểm thao tác** và không muốn mất event trung gian do stabilization, phát sự kiện trực tiếp:

~~~typescript
import { Subject } from 'rxjs';
import { signal } from '@angular/core';

const query = signal('');
const queryChanged = new Subject<string>();

function onQueryInput(value: string): void {
  query.set(value);          // State hiện tại cho UI.
  queryChanged.next(value); // Event phát ngay tới subscriber hiện có.
}
~~~

`Subject` **không replay** event đã phát cho subscriber đến sau. Nếu event phải được xử lý ngay cả khi consumer chưa sẵn sàng, cần thiết kế thêm queue/persistence hoặc cơ chế delivery theo nghiệp vụ; không mặc định Subject là hàng đợi bền vững.

**Cách chọn:** `toObservable` giúp diễn đạt một **state đang thay đổi** dưới dạng nguồn RxJS. `Subject`/event handler thích hợp khi **mỗi hành động** và thời điểm phát event là phần của hợp đồng.

## 8. Ví dụ Angular hoàn chỉnh: Signal cho UI, RxJS cho tìm kiếm bất đồng bộ

Ta xây một component độc lập với các yêu cầu:

- Ô nhập hiển thị ngay ký tự vừa gõ qua Signal `query`.
- Nếu từ khóa sau `trim` có dưới hai ký tự, UI về `idle`.
- Với từ khóa hợp lệ, phát `waiting` rồi chờ **300 ms**.
- Sau 300 ms, phát `loading` và gửi HTTP.
- Bất kỳ từ khóa mới **khác sau chuẩn hóa** nào đều hủy nhánh đang chờ hoặc HTTP cũ ngay khi event tới pipeline.
- HTTP thành công phát `success`; lỗi phát `error` mà **không làm chết luồng nhập từ khóa**.
- Component dùng `OnPush`, hiển thị kết quả bằng một Signal lấy từ `toSignal`, tự dọn subscription khi rời view.

### Kiểu trạng thái rõ ràng

~~~typescript
// search-state.ts
export interface Course {
  readonly id: number;
  readonly title: string;
}

export type SearchState =
  | { kind: 'idle' }
  | { kind: 'waiting'; query: string }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string; message: string };
~~~

Tại mỗi thời điểm UI chỉ có một `kind`. Một mảng rỗng sau HTTP thành công là `success(items: [])`, **không** giống lỗi mạng. Không dùng một boolean `loading` cộng với mảng `results` để tự suy luận tất cả trạng thái.

### Component standalone với cơ chế điều phối đầy đủ

~~~typescript
// course-search.component.ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject, signal
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, concat, distinctUntilChanged, map, of,
  shareReplay, startWith, Subject, switchMap, timer
} from 'rxjs';
import { Course, SearchState } from './search-state';

@Component({
  selector: 'app-course-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="course-query">Tìm khóa học</label>
    <input
      id="course-query"
      type="search"
      [value]="query()"
      (input)="onInput($event)"
    />

    @if (state(); as current) {
      @switch (current.kind) {
        @case ('idle') {
          <p>Nhập ít nhất hai ký tự.</p>
        }
        @case ('waiting') {
          <p role="status">Đang chờ ổn định từ khóa "{{ current.query }}"...</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ current.query }}"...</p>
        }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
        }
        @case ('success') {
          <p>Kết quả cho "{{ current.query }}":</p>
          <ul>
            @for (course of current.items; track course.id) {
              <li>{{ course.title }}</li>
            } @empty {
              <li>Không tìm thấy khóa học.</li>
            }
          </ul>
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  // Nguồn state: template có thể đọc đồng bộ.
  private readonly writableQuery = signal('');
  readonly query = this.writableQuery.asReadonly();

  // Nguồn event: phát ngay ở mỗi tương tác.
  private readonly queryChanges = new Subject<string>();

  readonly state$ = this.queryChanges.pipe(
    startWith(''),
    map(raw => raw.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({ kind: 'idle' });
      }

      // switchMap OUTER nhìn thấy từ khóa mới trước timer 300 ms.
      return concat(
        of<SearchState>({ kind: 'waiting', query }),
        timer(300).pipe(
          switchMap(() =>
            concat(
              of<SearchState>({ kind: 'loading', query }),
              this.http.get<readonly Course[]>(
                '/api/courses', { params: { q: query } }
              ).pipe(
                map((items): SearchState => ({
                  kind: 'success', query, items
                })),
                catchError(() => of<SearchState>({
                  kind: 'error',
                  query,
                  message: 'Không thể tìm kiếm. Hãy thử lại.'
                }))
              )
            )
          )
        )
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  // Một bridge duy nhất, được Angular dọn theo component.
  readonly state = toSignal(this.state$, {
    initialValue: { kind: 'idle' } as SearchState
  });

  onInput(event: Event): void {
    this.setQuery((event.target as HTMLInputElement).value);
  }

  setQuery(raw: string): void {
    this.writableQuery.set(raw);
    this.queryChanges.next(raw);
  }
}
~~~

**Ứng dụng phải cấu hình `provideHttpClient()`**, ví dụ ở `app.config.ts`. API `/api/courses` là endpoint giả định; tiêu chí lọc, quyền truy cập và định dạng response phải tương ứng backend thực tế.

### Tại sao có cả Signal và Subject?

`query` là state của ô nhập: component và template có thể đọc nó ngay. `queryChanges` là **event điều phối**, cho phép `switchMap` nhận thông báo ngay tại `next` để hủy nhánh cũ trước khi chờ 300 ms. Ta không dùng hai writable state khác nhau; Subject **không** giữ một bản state để đồng bộ ngược lại.

Nếu ứng dụng không cần quan sát từng event trung gian hoặc hủy trong đúng lượt event, có thể thay `Subject` bằng `toObservable(this.query)` và chấp nhận hợp đồng ổn định/coalescing của Signal. Đây là **quyết định thiết kế theo yêu cầu**, không phải một công thức cố định cho tất cả biểu mẫu.

### Diễn tiến khi nhập hai từ khóa liên tiếp

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant Q as Signal query
    participant EV as Subject
    participant SW as switchMap ngoài
    participant A as Request A
    participant B as Request B
    participant ST as Signal state
    U->>Q: Nhập "angular"
    U->>EV: next("angular")
    EV->>SW: query angular
    SW->>ST: waiting angular
    Note over SW: Qua 300 ms
    SW->>ST: loading angular
    SW->>A: GET angular
    U->>Q: Nhập "rxjs"
    U->>EV: next("rxjs")
    EV->>SW: query rxjs
    SW->>A: unsubscribe A
    SW->>ST: waiting rxjs
    Note over SW: Qua 300 ms
    SW->>ST: loading rxjs
    SW->>B: GET rxjs
    B-->>ST: success rxjs
    Note over A: A không còn quyền phát vào UI
~~~

Vì `catchError` được đặt **bên trong nhánh HTTP**, một lỗi tải danh sách không hoàn tất toàn bộ `state$`; lần nhập kế tiếp vẫn có thể gửi request. `shareReplay` ở ngoài giúp các consumer đọc **cùng instance `state$`** dùng chung producer khi đang có subscriber. Trong component này `toSignal` đang là consumer chính; thêm một `AsyncPipe` vào `state$` sẽ không tự tạo request độc lập trong cùng thời điểm nếu vẫn dùng đúng instance.

**Cần phân biệt unsubscribe client với server:** `switchMap` đóng subscription HTTP cũ; tùy backend HTTP, điều đó có thể hủy truyền tải phía client, nhưng **không bảo đảm server hủy transaction đã bắt đầu**. Nếu một SDK Promise tự ghi state bên ngoài Observable và không hỗ trợ abort, cần request ID/generation gate tại điểm ghi để ngăn response cũ thay state mới.

### Vì sao không dùng debounceTime trước switchMap?

Với `queryChanges.pipe(debounceTime(300), switchMap(http))`, từ khóa mới phải vượt qua 300 ms trước khi `switchMap` nhận nó. Trong thời gian chờ, HTTP cũ có thể trả về và hiển thị kết quả cũ. Ở component trên, `switchMap` nhận **event mới ngay**, đóng inner cũ, và chỉ **inner mới** chịu trách nhiệm đợi 300 ms trước khi gửi HTTP.

**Lưu ý về `distinctUntilChanged`:** nó loại những query giống hệt nhau **sau `trim`**. Nếu cần nút “Tìm lại” với cùng từ khóa, phải thêm một event refresh riêng vào luồng điều phối; chỉ phát lại cùng chuỗi có thể bị chặn. Ngoài ra, code trên không chuẩn hóa chữ hoa/chữ thường, nên `Angular` và `angular` vẫn là hai query khác nhau; đó là chính sách có thể điều chỉnh.

## 9. Các lỗi thiết kế khi truyền state qua ranh giới

### Lỗi 1: subscribe trong computed

~~~typescript
// Chống chỉ định:
const result = computed(() => {
  const query = keyword();
  http.get('/api/courses', { params: { q: query } })
    .subscribe(items => console.log(items));
  return query;
});
~~~

`computed` chạy khi có consumer đọc và cần tính lại; nó **không** tự quản lý các subscription HTTP được tạo bên trong. Mỗi lần đánh giá lại có thể sinh thêm công việc, và request cũ có thể hoàn tất muộn. Chuyển side effect sang RxJS pipeline/Effect có teardown và giữ computed cho tính toán đồng bộ.

### Lỗi 2: effect làm bản sao state mà không cần thiết

~~~typescript
// Nếu total chỉ bằng items().length, không cần hai nguồn writable:
const total = signal(0);
// effect(() => total.set(items().length)); // Dễ tạo đồng bộ state dư thừa.

// Nên:
const totalDerived = computed(() => items().length);
~~~

Nếu thật sự cần cập nhật state từ bên ngoài (HTTP, SDK), hãy xác định owner của luồng và điểm commit hợp lệ. Không dùng effect như giải pháp thay thế mọi phép dẫn xuất.

### Lỗi 3: hiểu nhầm “source complete” và “bridge đã dừng”

Một Observable HTTP hoàn tất sau phản hồi; Signal từ `toSignal` có thể giữ giá trị cuối cùng sau completion. Đó là hành vi phù hợp với **snapshot**, nhưng nó không tự động phát request mới hoặc tự biết dữ liệu đã quá hạn. Muốn refresh, cần luồng event riêng, TTL/invalidation và chính sách cache tương ứng.

### Lỗi 4: xem Observable như state đồng bộ bắt buộc

~~~typescript
import { Subject } from 'rxjs';

const clicked = new Subject<void>();
clicked.next(); // Nếu chưa có subscriber, sự kiện này không được replay.
~~~

`Subject` không cung cấp `currentValue`. Ngược lại, `BehaviorSubject` có current value và phát đồng bộ cho subscriber mới. Khi chọn giữa Signal/BehaviorSubject/Store, hãy đánh giá **phạm vi chia sẻ, codebase hiện có và cách tiêu thụ**, không chỉ tính năng “lấy giá trị mới nhất”.

### Lỗi 5: state mới nhất không tương đương lịch sử thao tác

Một Signal `savePressed = signal(false)` được `set(true)` hai lần không bảo đảm tạo ra **hai** công việc lưu. Nếu cần đếm/xử lý tất cả lệnh, dùng event handler, `Subject<SaveCommand>`, hoặc NgRx action; nếu cần hiển thị “đang lưu” thì dùng state riêng.

## 10. Tích hợp với Reactive Forms

`FormControl.valueChanges` vốn là Observable các lần thay đổi form; không nhất thiết phải chuyển nó sang Signal rồi lại chuyển ngược sang Observable để dùng `debounceTime`.

~~~typescript
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap
} from 'rxjs';

interface Course {
  readonly id: number;
  readonly title: string;
}

@Component({
  selector: 'app-form-search',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  template: `
    <input [formControl]="queryControl" />
    @if (courses$ | async; as courses) {
      <p>Đang có {{ courses.length }} kết quả.</p>
    }
  `
})
export class FormSearchComponent {
  private readonly http = inject(HttpClient);
  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly courses$ = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    map(text => text.trim()),
    distinctUntilChanged(),
    switchMap(q => q.length >= 2
      ? this.http.get<readonly Course[]>(
          '/api/courses', { params: { q } }
        ).pipe(catchError(() => of([] as readonly Course[])))
      : of([] as readonly Course[])
    )
  );
}
~~~

Đây là **mẫu tối giản minh họa giữ Observable khi đầu vào vốn là Observable**. Nó chưa debounce, chưa phân biệt empty result và lỗi mạng, và chưa bảo vệ UI bằng state union; với feature thực tế hãy bổ sung những chính sách này như mẫu chính ở mục 8.

Nếu template và các phép `computed` khác cần đọc current form value như Signal, có thể dùng `toSignal(control.valueChanges.pipe(startWith(control.value)), { initialValue: control.value })`. Nhưng không tạo bridge hai chiều chỉ vì muốn mọi kiểu dữ liệu đều đi qua một API.

## 11. NgRx: Store giữ state, Effects xử lý chuỗi action

Trong một ứng dụng đã dùng NgRx, nguyên tắc thường tương ứng:

- **State và selector:** Store giữ source of truth; selector Observable hoặc `Store.selectSignal` đưa giá trị cho view.
- **Action:** diễn đạt sự kiện/ý định có ý nghĩa nghiệp vụ.
- **Effect:** xử lý chuỗi action và HTTP/SDK, có thể chọn `switchMap`, `exhaustMap` hay `concatMap` theo quy tắc.
- **Reducer:** là điểm commit state từ action; không gọi HTTP bên trong reducer.

~~~typescript
// Ví dụ một functional Effect: action và api giả định đã khai báo.
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import {
  searchRequested, searchSucceeded, searchFailed
} from './courses.actions';
import { CoursesApi } from './courses-api';

export const searchCoursesEffect = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(CoursesApi)
  ) => actions$.pipe(
    ofType(searchRequested),
    switchMap(({ query }) =>
      api.search(query).pipe(
        map(items => searchSucceeded({ query, items })),
        catchError(() => of(searchFailed({
          query,
          message: 'Không thể tìm kiếm.'
        })))
      )
    )
  ),
  { functional: true }
);
~~~

`Actions` là nguồn dài hạn; API thường phát một response rồi complete hoặc error. `catchError` nằm trong inner để một lỗi request không kết thúc toàn bộ Effect. Khi cần chặn action success đến muộn ngoài pipeline (SDK không hủy được, nhiều effect cùng ghi), reducer có thể kiểm tra `requestId` tại điểm commit. Một action do người dùng nhấn Lưu không nhất thiết phù hợp `switchMap` như action tìm kiếm.

### Đọc state từ Store bằng Signal

~~~typescript
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectSelectedCourse } from './courses.selectors';

@Component({
  selector: 'app-course-heading',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>{{ selectedCourse()?.title ?? 'Chưa chọn khóa học' }}</h2>
  `
})
export class CourseHeadingComponent {
  private readonly store = inject(Store);
  readonly selectedCourse = this.store.selectSignal(selectSelectedCourse);
}
~~~

Tùy phiên bản NgRx, có thể dùng `store.selectSignal(...)` hoặc `toSignal(store.select(...), { initialValue: ... })`; không nên giữ song song hai writable state cho cùng dữ liệu. **Signal dùng để đọc state không thay đổi hợp đồng action/reducer/effect của Store.**

## 12. Chia sẻ Observable và tránh subscribe trùng

Khi nhiều nơi cùng subscribe vào một HTTP Observable cold, có thể có nhiều request độc lập:

~~~typescript
// Chỉ minh họa cấu trúc; http đã được inject trong component/service.
const cold$ = http.get('/api/courses');
cold$.subscribe(); // Request 1.
cold$.subscribe(); // Request 2 (thông thường).
~~~

Nếu muốn chia sẻ **một producer** cho nhiều consumer của cùng một instance:

~~~typescript
import { shareReplay } from 'rxjs';

const shared$ = http.get('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

`shareReplay` giữ notification gần nhất và quản lý chia sẻ subscription theo cấu hình. Nhưng nó **không** tự hiểu TTL, key tìm kiếm, cache invalidation hoặc quyền truy cập người dùng. Không dùng nó như lời giải đầy đủ cho mọi bài toán cache.

**Đặc biệt:** nếu `toSignal(shared$)` được tạo một lần và `AsyncPipe` cùng đọc `shared$`, chúng có thể chia sẻ request. Nhưng nếu mỗi component gọi một factory tạo **instance `shared$` mới**, mỗi instance vẫn có producer riêng. Cần đặt nguồn chia sẻ ở đúng scope facade/service.

## 13. Quản lý vòng đời: không có “miễn phí subscription”

| Cách tiêu thụ | Ai giữ subscription? | Khi nào dọn? |
| --- | --- | --- |
| `AsyncPipe` | Angular view | Khi view hủy hoặc expression đổi nguồn |
| `toSignal(source$)` | Bridge tại injection context | Mặc định khi context ấy bị hủy |
| `source$.pipe(takeUntilDestroyed(destroyRef)).subscribe(...)` | Component/service | Khi `DestroyRef` tương ứng bị hủy |
| `switchMap` | Toán tử điều phối inner | Khi outer event mới tới hoặc outer dừng |
| `shareReplay({ refCount: true })` | Cơ chế multicast upstream | Khi subscriber cuối cùng rời nguồn đang hoạt động, theo hợp đồng nguồn |
| NgRx Effect được cung cấp | Framework/feature injector | Theo vòng đời cung cấp Effect |

Ví dụ side effect cần subscribe thủ công:

~~~typescript
import { Component, DestroyRef, inject } from '@angular/core';
import { Router, NavigationEnd } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { filter } from 'rxjs';

@Component({
  selector: 'app-navigation-analytics',
  standalone: true,
  template: '<p>Đang theo dõi điều hướng.</p>'
})
export class NavigationAnalyticsComponent {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.router.events.pipe(
      filter((event): event is NavigationEnd =>
        event instanceof NavigationEnd
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(event => {
      console.log('Đã điều hướng:', event.urlAfterRedirects);
    });
  }
}
~~~

Ở đây việc subscribe chỉ để thực hiện side effect theo vòng đời component; `takeUntilDestroyed` giúp dọn khi owner bị hủy. Với dữ liệu chỉ để render, `AsyncPipe` hoặc `toSignal` thường phù hợp hơn.

Nếu một `toSignal` được tạo trong service root, nó có thể giữ nguồn dài hạn như WebSocket sống suốt ứng dụng; đó là chủ ý hoặc là lỗi kiến trúc tùy yêu cầu. Hãy xem **vòng đời của provider**, không mặc định “Angular tự dọn” đồng nghĩa “dọn khi rời mọi route”.

## 14. Kiểm thử chuỗi sự kiện bằng TestScheduler

Để chứng minh `switchMap` bỏ kết quả từ nhánh cũ, hãy dùng thời gian ảo. Test không phụ thuộc `setTimeout` thật:

~~~typescript
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('search cancellation', () => {
  it('không nhận kết quả A sau khi B thay thế', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
      const input$ = hot('a-b-----|', { a: 'A', b: 'B' });
      const requestA$ = cold('-----x|', { x: 'A-result' });
      const requestB$ = cold('--y|', { y: 'B-result' });

      const result$ = input$.pipe(
        switchMap(query => query === 'A' ? requestA$ : requestB$)
      );

      expectObservable(result$).toBe('----b---|', {
        b: 'B-result'
      });
      expectSubscriptions(requestA$.subscriptions).toBe('^-!');
      expectSubscriptions(requestB$.subscriptions).toBe('--^--!');
    });
  });
});
~~~

Diễn tiến: A phát tại frame 0, B tại frame 2. `switchMap` unsubscribe A ở frame 2 trước khi A kịp phát x ở frame 5; B phát y tại frame 4 rồi complete; outer complete tại frame 8. Test khẳng định **subscription A đã bị đóng và kết quả A không tới observer**. Nó không chứng minh server đã ngừng xử lý công việc cũ.

## 15. Kiểm thử tích hợp Angular: timer, request và hủy khi rời view

Test sau sử dụng **đúng `CourseSearchComponent` ở mục 8**, giả lập thời gian chờ 300 ms với Angular `fakeAsync/tick` và tự điều khiển phản hồi HTTP bằng `HttpTestingController`.

~~~typescript
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { CourseSearchComponent } from './course-search.component';

describe('CourseSearchComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('đợi 300 ms và hủy HTTP cũ khi từ khóa mới tới', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    const component = fixture.componentInstance;
    fixture.detectChanges();

    expect(component.state().kind).toBe('idle');
    component.setQuery('angular');
    expect(component.state()).toEqual({
      kind: 'waiting', query: 'angular'
    });

    tick(299);
    http.expectNone(request => request.url === '/api/courses');
    tick(1);

    const first = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'angular'
    );
    expect(component.state()).toEqual({
      kind: 'loading', query: 'angular'
    });

    component.setQuery('rxjs'); // Đóng nhánh HTTP angular.
    expect(first.cancelled).toBeTrue();
    expect(component.state()).toEqual({
      kind: 'waiting', query: 'rxjs'
    });

    tick(300);
    const second = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'rxjs'
    );
    second.flush([{ id: 2, title: 'RxJS' }]);

    expect(component.state()).toEqual({
      kind: 'success',
      query: 'rxjs',
      items: [{ id: 2, title: 'RxJS' }]
    });

    fixture.destroy();
    http.verify({ ignoreCancelled: true });
  }));

  it('hủy timer đang đợi khi component bị destroy', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.setQuery('signals');
    tick(200);
    fixture.destroy(); // toSignal dọn subscription của state$.
    tick(100);

    http.expectNone(request => request.url === '/api/courses');
    http.verify();
  }));

  it('lỗi HTTP không làm hỏng các lần tìm kiếm tiếp theo', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    const component = fixture.componentInstance;
    fixture.detectChanges();

    component.setQuery('angular');
    tick(300);
    const first = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'angular'
    );
    first.flush('Service unavailable', {
      status: 503, statusText: 'Service Unavailable'
    });
    expect(component.state().kind).toBe('error');

    component.setQuery('rxjs');
    tick(300);
    const second = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'rxjs'
    );
    second.flush([{ id: 9, title: 'RxJS' }]);
    expect(component.state()).toEqual({
      kind: 'success',
      query: 'rxjs',
      items: [{ id: 9, title: 'RxJS' }]
    });

    fixture.destroy();
    http.verify();
  }));
});
~~~

Test này phụ thuộc cấu hình Angular test có hỗ trợ `fakeAsync`/Zone tương ứng. Với môi trường zoneless hoặc runner fake timer khác, hãy chọn phương pháp điều khiển clock phù hợp; `TestScheduler` thường hữu ích khi muốn test logic RxJS thuần riêng khỏi Angular.

### Kiểm thử thêm các ranh giới

1. Nhập từ khóa dài một ký tự sau khi đang tải: pipeline phải về `idle` và đóng inner HTTP cũ.
2. Nhập `angular` rồi `angular` lần nữa: với `distinctUntilChanged` sau chuẩn hóa, không gửi thêm HTTP.
3. HTTP trả mảng rỗng thành công: state là `success(items: [])`, không phải `error`.
4. HTTP lỗi khi đang tìm: state thành `error`, nhưng nhập từ khóa mới vẫn khởi chạy request khác.
5. Hai component tạo hai `CourseSearchComponent` độc lập: mỗi component sở hữu state và nguồn request của mình; nếu muốn chia sẻ, chuyển facade/state$ lên provider theo phạm vi feature.
6. SDK chỉ trả Promise không abort được: callback đã đóng không được ghi state sau khi màn hình thay đổi, cần gate request ID tại điểm commit nếu có writer nằm ngoài RxJS.

## 16. Các sai lầm phổ biến

| Cách hiểu hoặc cách làm sai | Điều có thể xảy ra | Hướng sửa |
| --- | --- | --- |
| “Signal luôn tốt hơn Observable.” | Khó xử lý retry, timeout, streaming và cancellation | Chọn theo loại tác vụ |
| “Observable chỉ dùng cho event.” | Bỏ qua Store selector, BehaviorSubject mang current state | Phân biệt semantics, không phân loại cứng theo API |
| “Signal lưu mọi lần nhấn.” | Các cập nhật giống nhau/trung gian không thành event riêng | Dùng event handler, Subject hoặc action |
| Tạo HTTP subscribe trong `computed` | Sinh request ngoài vòng đời kiểm soát | RxJS/Effect có cancellation và error handling |
| Tạo `toSignal` trong template/getter | Nhiều subscription, chi phí và lỗi injection context | Tạo một lần trong component/service |
| `toObservable` bảo đảm mỗi lần `set` thành một emission | Có thể gộp sau stabilization | Dùng event stream trực tiếp nếu không được mất event |
| `requireSync: true` cho nguồn async | Vi phạm hợp đồng phát đồng bộ | `initialValue`/kiểu `undefined` hoặc nguồn thực sự sync |
| Để lỗi HTTP thoát khỏi outer stream | Search sau đó không hoạt động | `catchError` trong inner và chuyển lỗi thành state |
| Đặt debounce **trước** switchMap khi cần hủy ngay | HTTP cũ còn có thể phát trong lúc chờ | Đưa event mới qua `switchMap` trước timer |
| Cho rằng unsubscribe hủy mọi việc trên server | Side effect server có thể vẫn chạy | Phân biệt client cancellation và commit guard |
| Dùng `catchError(() => of([]))` cho mọi UI | Không phân biệt lỗi mạng và kết quả rỗng | Discriminated union cho state |
| Root service giữ `toSignal` cho mọi màn hình | Subscription có thể sống quá feature | Chọn scope provider theo owner |
| Tạo nhiều instance `shareReplay` mỗi nơi | Mỗi instance vẫn có request riêng | Chia sẻ đúng Observable instance |
| Dùng `effect` sao chép mọi giá trị dẫn xuất | Thêm state dư thừa và rủi ro đồng bộ | `computed` cho phép tính thuần |
| Không kiểm thử teardown hoặc response đảo thứ tự | Dễ có dữ liệu stale và rò listener | Assert subscription, hủy request, lifecycle |

## 17. Quy trình quyết định trong một feature mới

Khi xây một màn hình cần cả state lẫn dữ liệu bất đồng bộ:

1. **Vẽ ranh giới:** dữ liệu nào cần current value? Event nào phải được xử lý thành từng lệnh riêng?
2. **Giữ một nguồn state rõ ràng:** Signal, facade hoặc NgRx Store; tránh nhiều bản writable của cùng dữ liệu.
3. **Dẫn xuất đồng bộ bằng computed:** số đếm, bộ lọc và điều kiện UI; không giấu side effect trong phép tính.
4. **Chọn kênh sự kiện:** Subject/Observable từ FormControl, Router, WebSocket hoặc action; dùng `toObservable` khi cần biểu diễn thay đổi state dưới dạng stream và chấp nhận stabilization.
5. **Chọn toán tử bất đồng bộ:** `switchMap`, `concatMap`, `exhaustMap` hoặc `mergeMap` theo semantics thực tế.
6. **Mô hình kết quả thành state:** `idle/waiting/loading/success/error`; giữ phân biệt giữa không có dữ liệu và lỗi tải.
7. **Chọn bridge tại biên:** `toSignal` cho UI muốn đọc Signal, hoặc `AsyncPipe` nếu view đã đọc Observable tự nhiên.
8. **Xác định owner:** component, feature service, root service, NgRx Effect; ai dọn subscription và lúc nào?
9. **Kiểm tra hủy và quyền ghi:** request mới tới, view bị hủy, Promise không hủy được, lỗi HTTP và retry.
10. **Kiểm thử đúng lớp:** computed bằng test đồng bộ; RxJS bằng marble; Angular/HTTP bằng TestBed và HttpTestingController.

## 18. Bài tập thực hành: chọn đúng biên Signal–Observable

**Tình huống:** ứng dụng học tập Angular có một màn hình tìm khóa học. Người dùng nhập một từ khóa, đổi danh mục và có thể nhấn **Làm mới**. Yêu cầu:

- Input phải hiển thị ngay giá trị hiện tại.
- Mỗi thay đổi từ khóa hợp lệ chờ **400 ms** trước khi gọi HTTP.
- Khi người dùng đổi từ khóa trong lúc request đang chạy, kết quả cũ **không được hiển thị thay kết quả mới**.
- Nhấn Làm mới cần gọi lại API ngay cả khi từ khóa và danh mục không đổi.
- Kết quả thành công rỗng khác lỗi mạng.
- Thoát khỏi component phải đóng subscription/timer của màn hình.
- Với yêu cầu nâng cao, từng lần nhấn nút **Lưu đăng ký học** phải được xử lý như một lệnh riêng, không được bỏ chỉ vì hai lần có cùng trạng thái.

### Việc cần làm

1. Phân loại `query`, `category`, `refreshClicked`, `saveClicked`, `results` và `loading/error` thành state, event hoặc derived state; giải thích các trường hợp chồng lắp.
2. Quyết định dùng `FormControl.valueChanges`, `toObservable(query)` hay `Subject` cho luồng tìm kiếm, dựa trên yêu cầu hủy ngay và giữ event.
3. Viết một `SearchState` discriminated union và pipeline với `switchMap` có timer 400 ms nằm trong inner.
4. Dùng `toSignal` **một lần** để template `OnPush` đọc state; hoặc dùng `AsyncPipe` nếu chọn giữ state$ dạng Observable.
5. Viết kiểm thử: gõ A, đợi 400 ms bắt đầu request, gõ B, A bị đóng, B trả trước, chỉ B được hiển thị.
6. Viết kiểm thử cho `refreshClicked` khi query không đổi: phải gọi HTTP mới, không bị `distinctUntilChanged` của query chặn.
7. Giải thích vì sao `signal<boolean>` không đủ làm hàng đợi cho nhiều lệnh lưu độc lập.
8. Mô tả vòng đời khi màn hình bị hủy và trường hợp API Promise không hỗ trợ abort.

### Gợi ý tự đối chiếu

| Thành phần | Hướng thiết kế thường phù hợp |
| --- | --- |
| `query` và `category` hiện hành | Writable Signal hoặc state trong form/Store |
| Nhãn “có thể tìm” | `computed` dựa trên query/category |
| Event input và refresh | Observable/Subject hoặc action có payload, phân biệt ý định |
| Chờ 400 ms | `timer(400)` trong inner của `switchMap` |
| HTTP | Cold Observable với error handling, lifecycle theo consumer |
| State UI | Union `idle/waiting/loading/success/error` |
| Bridge UI | `toSignal` hoặc `AsyncPipe`, không tạo bridge liên tục |
| Lệnh lưu từng lần | Event/command stream với chính sách xử lý lệnh |

Để nút **Làm mới** hoạt động với cùng query, hãy coi nó là **một loại event khác** và hợp nhất với event đổi bộ lọc:

~~~typescript
import { merge, Subject, map } from 'rxjs';

interface SearchIntent {
  query: string;
  force: boolean;
}

const queryChanged = new Subject<string>();
const refreshClicked = new Subject<void>();

// getCurrentQuery là hàm đọc state hiện tại của component/facade.
declare const getCurrentQuery: () => string;

const intent$ = merge(
  queryChanged.pipe(map(query => ({
    query, force: false
  } satisfies SearchIntent))),
  refreshClicked.pipe(map(() => ({
    query: getCurrentQuery(), force: true
  } satisfies SearchIntent)))
);
~~~

**Lưu ý:** nếu đặt `distinctUntilChanged` sau `merge` chỉ dựa vào `query`, event refresh cùng query lại có thể bị chặn. Có thể loại lặp **trong riêng nhánh `queryChanged`** rồi mới merge, hoặc dùng quy tắc so sánh có xét `force` và lần hành động. Khi UI đổi category, bổ sung category vào payload và vào khóa request.

## Tổng kết

**Signal** thích hợp để giữ **current state** và các giá trị dẫn xuất đồng bộ cho Angular template; **Observable** phù hợp để mô hình **notification theo thời gian và điều phối công việc bất đồng bộ** bằng các toán tử có chính sách hủy, retry, timeout và teardown. Nhưng đây là **sự phân chia theo trách nhiệm**, không phải giới hạn của API: Observable có thể mang state, còn Signal có thể lưu trạng thái kết quả HTTP. `toSignal` và `toObservable` cho phép kết nối hai mô hình, với những hợp đồng rõ về subscription, injection context và stabilization. Một feature đáng tin cậy phải biết **ai sở hữu state, ai phát event, ai có quyền ghi kết quả và ai dọn tài nguyên**; sau cùng, kiểm thử cả **giá trị, thứ tự sự kiện, hủy request cũ và vòng đời component**.
