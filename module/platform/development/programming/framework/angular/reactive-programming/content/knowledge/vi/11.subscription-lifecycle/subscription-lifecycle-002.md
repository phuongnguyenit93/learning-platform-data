# AsyncPipe và quản lý subscription theo vòng đời view

Một component Angular có thể hiển thị số thông báo mới từ WebSocket, danh sách sản phẩm từ HTTP hoặc kết quả tìm kiếm sau mỗi lần người dùng gõ. Nếu tự gọi `subscribe()` rồi quên hủy, component đã rời màn hình nhưng subscriber vẫn có thể giữ tham chiếu tới component, tiếp tục xử lý sự kiện hoặc cho phép request cũ cập nhật state. **`AsyncPipe`** giúp chuyển trách nhiệm quản lý subscription của dữ liệu **được hiển thị trong template** sang Angular, gắn nó với **vòng đời của view chứa pipe**.

Bài thuộc chương **Vòng đời đăng ký** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng tới tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm ở đây là hiểu **khi nào `AsyncPipe` subscribe, đánh dấu view cần kiểm tra, unsubscribe và subscribe lại**; đồng thời xác định giới hạn của nó để thiết kế luồng phản ứng đúng và kiểm thử được.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cách `AsyncPipe` lấy giá trị mới nhất từ Observable hoặc Promise trong template và vì sao không cần `subscribe()` thủ công chỉ để hiển thị dữ liệu.
2. Phân biệt vòng đời **component**, **embedded view**, **pipe instance**, **subscription**, **producer** và **HTTP request**.
3. Dự đoán khi nào subscription được tạo và hủy khi `@if` bật/tắt một nhánh, router thay component hoặc tham chiếu Observable trong biểu thức template thay đổi.
4. Tránh các lỗi thường gặp: gọi hàm tạo Observable ngay trong template, dùng nhiều `| async` trên nguồn lạnh, tạo subscription lồng nhau hoặc chỉ ẩn DOM bằng CSS.
5. Dùng `AsyncPipe` cùng `ChangeDetectionStrategy.OnPush`, trạng thái `loading/success/error`, `switchMap`, NgRx selector và `toSignal` đúng mục đích.
6. Chọn `takeUntilDestroyed`/`DestroyRef` cho subscription phục vụ **side effect thủ công**, không lạm dụng nó cho mọi luồng vốn đã được `AsyncPipe` sở hữu.
7. Viết kiểm thử chứng minh subscription được hủy khi view bị phá hủy, nguồn được thay thế và dữ liệu cũ không còn tác động giao diện.

## 2. `AsyncPipe` thực sự làm gì?

`AsyncPipe` được sử dụng bằng cú pháp `observable$ | async` hoặc `promise | async` trong template Angular. Với một Observable, nó:

1. **Subscribe** khi biểu thức template chứa pipe được đánh giá với một nguồn hợp lệ và pipe chưa theo dõi nguồn đó.
2. Giữ **giá trị `next` mới nhất**, trả giá trị ấy cho template ở các lần kiểm tra.
3. Khi có giá trị mới, **đánh dấu view/component cần được kiểm tra thay đổi** để Angular cập nhật phần hiển thị phù hợp.
4. **Unsubscribe** khi instance `AsyncPipe` bị hủy cùng view chứa nó.
5. Nếu biểu thức truyền sang **một Observable/Promise khác về tham chiếu**, nó ngừng theo dõi nguồn cũ và bắt đầu theo dõi nguồn mới.

`AsyncPipe` cũng hỗ trợ Promise: khi Promise resolve, template có thể nhận giá trị. Nhưng Promise JavaScript vốn không có thao tác unsubscribe/cancel tương đương Observable; khi view biến mất, `AsyncPipe` không thể tự thu hồi công việc Promise đã bắt đầu.

Ví dụ đơn giản:

```ts
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component } from '@angular/core';
import { interval, map } from 'rxjs';

@Component({
  selector: 'app-counter',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Số giây: {{ seconds$ | async }}</p>`
})
export class CounterComponent {
  readonly seconds$ = interval(1000).pipe(
    map(index => index + 1)
  );
}
```

`interval(1000)` không tự complete trong ví dụ, nhưng ta không phải cất một `Subscription` ở component. Khi component/view chứa pipe bị phá hủy, Angular hủy subscription mà pipe đang giữ. `AsyncPipe` không làm `interval` gốc phát `complete`; nó chỉ ngừng theo dõi và để teardown của nguồn giải phóng timer thuộc subscription đó.

**Quan trọng:** `async` trong template là **Angular pipe**, không phải từ khóa `async` của hàm TypeScript và không phải `await`. Nó không đợi cả Observable hoàn tất rồi mới hiển thị; thông thường template được cập nhật theo từng giá trị `next`.

### 2.1. Giá trị trước lần phát đầu tiên

Trước khi nguồn có giá trị, biểu thức `observable$ | async` có thể trả `null`. Nếu Observable phát đồng bộ ngay khi subscribe, template có thể thấy giá trị đầu tiên ngay trong lần kiểm tra tương ứng; không nên dựa vào điều này cho mọi nguồn.

```ts
import { of, timer } from 'rxjs';

readonly immediate$ = of('sẵn sàng');
readonly delayed$ = timer(1000);
// delayed$ chưa phát gì trước một giây.
```

Với một HTTP request bất đồng bộ, template cần trạng thái **đang tải** riêng thay vì giả định `null` nghĩa là “không có dữ liệu”. Tương tự, `[]` (mảng rỗng được phát qua `next`) là kết quả hợp lệ, khác hoàn toàn việc chưa nhận response.

### 2.2. `AsyncPipe` không tự giải quyết lỗi nghiệp vụ

Nếu Observable phát terminal `error`, `AsyncPipe` không tự biến lỗi thành một state `{ kind: 'error' }` hữu ích cho UI. Hãy xử lý lỗi tại pipeline phù hợp trước khi truyền cho template, hoặc có cơ chế bắt lỗi toàn ứng dụng. Không để giao diện dựa vào “giá trị null” để suy ra lỗi mạng.

```ts
import { catchError, map, of, startWith } from 'rxjs';

type ViewState =
  | { kind: 'loading' }
  | { kind: 'success'; count: number }
  | { kind: 'error'; message: string };

readonly state$ = this.api.loadItems().pipe(
  map(items => ({
    kind: 'success' as const,
    count: items.length
  })),
  catchError(() =>
    of<ViewState>({
      kind: 'error',
      message: 'Không thể tải dữ liệu'
    })
  ),
  startWith({ kind: 'loading' } as const)
);
```

Tất cả nhánh `ViewState` ở đây được phát như **giá trị `next`**; template có thể hiển thị thông báo tương ứng. Ví dụ giả định `this.api.loadItems()` đã được cung cấp. Với hệ thống quan trọng, việc phân loại lỗi phải dựa theo hợp đồng API thay vì dùng một fallback chung cho mọi bug.

## 3. Vòng đời: ai đang sở hữu cái gì?

Cần tách năm khái niệm dễ bị gộp thành “subscription của component”:

| Thành phần | Đối tượng chịu trách nhiệm | Khi nào tồn tại? |
| --- | --- | --- |
| Component instance | Angular và cây component/router | Khi component được tạo tới khi nó bị hủy |
| View chứa biểu thức `| async` | Angular view engine | Khi view đó được tạo tới khi bị phá hủy |
| Instance `AsyncPipe` | View chứa pipe | Theo thời gian sống của view và binding tương ứng |
| `Subscription` do pipe tạo | `AsyncPipe` | Từ lúc theo dõi Observable tới lúc pipe hủy hoặc thay nguồn |
| Producer thực tế (HTTP, timer, socket, service) | Source/teardown/cơ chế chia sẻ riêng | Có thể kết thúc cùng subscription hoặc tiếp tục sống độc lập |

Một **component có thể chứa nhiều view**. `@if`, `@for`, `ng-template`, `@defer` và các cấu trúc tạo nhánh động có thể tạo/hủy embedded view mà **component cha vẫn còn sống**. Nếu `AsyncPipe` nằm trong embedded view bị phá hủy, instance pipe và subscription tương ứng cũng bị hủy.

Ngược lại, nếu một service root giữ WebSocket đang chia sẻ cho cả ứng dụng, view ngừng subscribe **không nhất thiết** làm WebSocket server hoặc producer dùng chung đóng; điều đó phụ thuộc cách nguồn được xây dựng (`Subject`, `share`, `shareReplay`, refCount, teardown).

### 3.1. Sơ đồ quyền sở hữu

```mermaid
flowchart TD
  C["Angular Component"] --> V["View chứa template binding"]
  V --> P["AsyncPipe instance"]
  P --> S["RxJS Subscription"]
  S --> O["Observable pipeline"]
  O --> R["Nguồn HTTP / timer / state / socket"]
  V --> X["View bị phá hủy"]
  X --> U["Pipe tự unsubscribe"]
  U --> T["Teardown của subscription"]
  T --> Z["Producer có thể dừng, hoặc vẫn sống nếu chia sẻ"]
```

`AsyncPipe` xử lý **đường unsubscribe của subscription mà nó sở hữu**. Nó không mặc nhiên giải phóng một listener do code khác tự gắn bằng `addEventListener`, không hủy một subscription lồng bên trong `tap`, và không làm request phía server rollback.

## 4. Timeline: view được tạo, ẩn, hủy và tạo lại

Xét component có Signal `visible` điều khiển một nhánh `@if`:

```ts
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, signal } from '@angular/core';
import { finalize, interval } from 'rxjs';

@Component({
  selector: 'app-live-panel',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button (click)="visible.set(!visible())">
      Bật/tắt bảng dữ liệu
    </button>

    @if (visible()) {
      <p>Tick: {{ ticks$ | async }}</p>
    }
  `
})
export class LivePanelComponent {
  readonly visible = signal(true);

  readonly ticks$ = interval(1000).pipe(
    finalize(() => console.log('Đã dọn subscription của view'))
  );
}
```

Timeline khái niệm:

| Thời điểm | Hành động | Hậu quả với `AsyncPipe` |
| --- | --- | --- |
| `t0` | Component được tạo; `visible() === true` | Angular tạo nhánh `@if`; khi binding được kiểm tra, pipe subscribe |
| `t1` | `ticks$` phát `0` | Pipe nhận giá trị, đánh dấu view cần cập nhật; template hiển thị tick |
| `t2` | Người dùng tắt `visible` | Nhánh `@if` bị phá hủy; pipe unsubscribe, `finalize` chạy |
| `t3` | Source ngoài phát tiếp | Subscription cũ không còn nhận; với `interval` lạnh, timer của nó đã được dọn |
| `t4` | Người dùng bật lại | Nhánh mới được tạo; instance pipe mới subscribe vào `ticks$` |
| `t5` | Component/router bị hủy | Các view còn tồn tại và pipe trong đó được phá hủy; subscription tương ứng được dọn |

```text
visible:          true -------- false -------- true -------- destroy
view instance:    [view #1 --------X]         [view #2 --------X]
AsyncPipe:        subscribe -----unsubscribe   subscribe -----unsubscribe
interval lạnh:    tick0--tick1--stop            tick0--tick1--stop
```

Với `interval` là **nguồn lạnh**, subscription sau khi mở lại bắt đầu một timer mới từ `0`, không nhất thiết tiếp tục số tick trước đó. Với một `BehaviorSubject`/store chia sẻ, subscription mới có thể nhận ngay **giá trị hiện hành**; với HTTP lạnh, subscribe lại có thể tạo **request mới**.

### 4.1. Ẩn bằng CSS không đồng nghĩa hủy view

```html
<!-- View còn sống; chỉ thay đổi cách hiển thị. -->
<div [hidden]="!visible()">...</div>

<!-- Khi false, Angular phá hủy nhánh embedded view. -->
@if (visible()) {
  <div>...</div>
}
```

Với `[hidden]`, `display: none` hoặc một CSS class ẩn phần tử, view chứa `AsyncPipe` vẫn tồn tại, nên subscription thường vẫn hoạt động. Nếu muốn ngừng theo dõi dữ liệu khi panel không còn cần, hãy **điều khiển sự tồn tại của view** hoặc điều phối việc bật/tắt ở Observable theo yêu cầu nghiệp vụ.

Cũng cần xem **chính xác biểu thức `| async` nằm ở view nào**. Trong `@if (visible()) { <p>{{ data$ | async }}</p> }`, pipe nằm trong nhánh bị hủy. Nhưng nếu `data$ | async` nằm trong biểu thức điều kiện ở **view cha** luôn tồn tại, chỉ việc nhánh nội dung bên trong ẩn đi không có nghĩa pipe đó bị phá hủy. Quy tắc đúng là **vòng đời của view chứa instance pipe**, không phải việc DOM đang thấy trên màn hình.

### 4.2. Điều hướng Router

Khi Router thay component được gắn tại `router-outlet` và thực sự phá hủy view/component cũ, các `AsyncPipe` trong đó được cleanup. Nhưng việc một route bị **detach để tái sử dụng** bởi một `RouteReuseStrategy` tùy chỉnh không đồng nghĩa đã destroy; nếu view được giữ lại để reuse, cần hiểu chính sách vòng đời và cập nhật dữ liệu riêng của ứng dụng. Không được suy “nội dung đã rời màn hình = mọi subscription chắc chắn bị hủy” trong mọi cấu hình.

## 5. Khi tham chiếu Observable đổi, pipe thay subscription

`AsyncPipe` theo dõi **nguồn hiện tại mà biểu thức template cung cấp**. Khi tham chiếu đổi từ `sourceA$` sang `sourceB$` ở một lần kiểm tra thay đổi, pipe unsubscribe khỏi A rồi subscribe vào B.

```ts
import { AsyncPipe } from '@angular/common';
import { Component } from '@angular/core';
import { Observable, Subject } from 'rxjs';

@Component({
  selector: 'app-source-switcher',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <p>{{ current$ | async }}</p>
    <button (click)="useB()">Dùng nguồn B</button>
  `
})
export class SourceSwitcherComponent {
  private readonly a = new Subject<string>();
  private readonly b = new Subject<string>();

  current$: Observable<string> = this.a.asObservable();

  sendA(value: string): void {
    this.a.next(value);
  }

  sendB(value: string): void {
    this.b.next(value);
  }

  useB(): void {
    this.current$ = this.b.asObservable();
  }
}
```

Trong ví dụ, sau khi Angular kiểm tra lại binding và nhận thấy `current$` đã đổi sang Observable của B, subscription với A bị hủy. Các sự kiện `a.next(...)` sau đó không còn cập nhật pipe; B trở thành nguồn mới.

**Lưu ý:** hành vi này xảy ra khi **tham chiếu nguồn truyền tới pipe thay đổi**, không phải mỗi khi một Observable hiện có phát `next`. Việc A phát giá trị mới không tự làm Angular tạo subscription mới vào A.

### 5.1. Bẫy: tạo Observable ngay trong template

```ts
// PHẢN VÍ DỤ: mỗi lần gọi hàm có thể tạo Observable HTTP mới.
getCourses$(): Observable<Course[]> {
  return this.http.get<Course[]>('/api/courses');
}
```

```html
<!-- Không nên làm vậy: hàm tạo Observable mới khi template được đánh giá. -->
<p>{{ getCourses$() | async | json }}</p>
```

Mỗi lần biểu thức `getCourses$()` được đánh giá, nó trả một **Observable mới về tham chiếu**. `AsyncPipe` có thể unsubscribe request trước, subscribe request mới; trong ứng dụng có change detection thường xuyên, điều này tạo lặp request, mất dữ liệu hoặc trạng thái loading không bao giờ ổn định.

Thay bằng **thuộc tính Observable ổn định**:

```ts
readonly courses$ = this.http.get<Course[]>('/api/courses');
```

```html
<p>{{ courses$ | async | json }}</p>
```

Khi dữ liệu phụ thuộc ID hoặc query thay đổi, hãy tạo một pipeline ổn định từ **luồng thay đổi đầu vào** rồi dùng `switchMap` bên trong; không cần gọi hàm tạo HTTP Observable từ template mỗi lần kiểm tra.

### 5.2. Đổi nguồn không bảo đảm dừng tác vụ phía server

Khi A là request HTTP, unsubscribe thường hủy request ở phía client và không nhận response cũ. Điều này không chứng minh server chưa xử lý request trước khi nhận tín hiệu hủy. Đặc biệt với `POST`/thao tác ghi, phải có chính sách idempotency, đối soát hoặc yêu cầu hoàn tất toàn bộ; không dựa vào thay binding nguồn để “rollback”.

## 6. Một `AsyncPipe` tương ứng một subscription riêng

Có hai cách viết template rất khác nhau về số subscription:

```html
<!-- Hai chỗ dùng async có thể tạo hai subscription riêng. -->
<p>Tiêu đề: {{ (course$ | async)?.title }}</p>
<p>Mã: {{ (course$ | async)?.id }}</p>
```

```html
<!-- Đánh giá AsyncPipe một lần; dùng lại giá trị đã unwrap. -->
@if (course$ | async; as course) {
  <p>Tiêu đề: {{ course.title }}</p>
  <p>Mã: {{ course.id }}</p>
}
```

Mỗi biểu thức `| async` có instance pipe riêng. Khi cùng một **Observable lạnh** như `HttpClient.get` được dùng nhiều lần, các pipe này có thể tạo nhiều subscription và nhiều HTTP request. Dùng alias trong `@if` hoặc cấu trúc tương đương giúp **đọc cùng một giá trị từ một subscription** trong phần template đó.

Một lưu ý: `@if (course$ | async; as course)` chỉ hiển thị nhánh khi giá trị được unwrap là truthy. Nếu dữ liệu có thể là `0`, `false` hoặc chuỗi rỗng nhưng đó vẫn là giá trị hợp lệ, không nên sử dụng điều kiện truthy như cách xác minh “đã tải thành công”. Hãy dùng một object trạng thái có `kind` hoặc điều kiện kiểm tra rõ ràng.

### 6.1. Nhiều subscriber trên nguồn nóng hay nguồn lạnh

- **Nguồn lạnh** (`HttpClient.get`, `defer`, `interval` thông thường): mỗi subscription có thể tạo công việc mới.
- **Nguồn nóng/chia sẻ** (`Subject`, NgRx store, một shared stream): nhiều subscriber có thể dùng chung một producer, nhưng mỗi subscriber vẫn là một subscription riêng và có chi phí xử lý callback.
- **Shared Observable** thông qua `shareReplay`: có thể gom nhiều subscription về một upstream trong phạm vi cấu hình và vòng đời chia sẻ.

Do vậy, hai `AsyncPipe` không nhất thiết **luôn** gửi hai HTTP request; kết quả phụ thuộc vào nguồn đã được chia sẻ hay chưa. Mặc dù vậy, việc dùng một lần rồi alias vẫn thường dễ đọc, ít lỗi và không tạo subscription dư thừa.

### 6.2. `shareReplay` để chia sẻ một HTTP snapshot

```ts
import { shareReplay } from 'rxjs';

readonly course$ = this.http.get<Course>('/api/courses/42').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true
  })
);
```

Nếu nhiều `AsyncPipe` subscribe vào **chính cùng `course$`**, `shareReplay` có thể chia sẻ subscription upstream và replay giá trị gần nhất cho người nghe đến sau. `refCount: true` có nghĩa khi không còn subscriber và nguồn chưa complete, việc chia sẻ thường unsubscribe upstream.

Nhưng đừng xem `shareReplay` như phương án “sửa mọi lỗi memory leak”:

- Với HTTP đã hoàn tất, giá trị có thể vẫn nằm trong replay cache tùy thời gian sống của Observable; cần chính sách làm mới dữ liệu, đổi tài khoản/tenant và xóa cache khi cần.
- Một producer kết nối lâu dài có quy tắc teardown riêng; phải kiểm tra cấu hình refCount và cơ chế chia sẻ thực tế.
- Nếu mỗi lần binding lại gọi một hàm **tạo `http.get(...).pipe(shareReplay(...))` mới**, các cache vẫn **không phải cùng một Observable** và có thể lặp request.
- Chia sẻ subscription không thay thế idempotency hay quyền phân quyền phía backend.

## 7. `AsyncPipe` và chiến lược phát hiện thay đổi `OnPush`

Một component `OnPush` được Angular kiểm tra theo tín hiệu cập nhật phù hợp, trong đó có thông báo từ `AsyncPipe`. Khi Observable phát `next`, `AsyncPipe` cập nhật giá trị nội bộ và đánh dấu view/component để Angular kiểm tra. Điều này giúp UI nhận giá trị mới mà không phải viết `ChangeDetectorRef.detectChanges()` mỗi lần phát.

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';

@Component({
  selector: 'app-notification-badge',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Số thông báo: {{ unreadCount$ | async }}</p>
  `
})
export class NotificationBadgeComponent {
  private readonly notifications = inject(NotificationStore);
  readonly unreadCount$ = this.notifications.unreadCount$;
}
```

Giả định `NotificationStore` cung cấp `Observable<number>` mang số lượng chưa đọc. Khi store phát số mới, pipe thông báo cho cơ chế phát hiện thay đổi và template cập nhật theo cấu hình Angular của ứng dụng.

Phản ví dụ:

```ts
// PHẢN VÍ DỤ nếu chỉ để đưa dữ liệu lên template:
unreadCount = 0;

ngOnInit(): void {
  this.notifications.unreadCount$.subscribe(value => {
    this.unreadCount = value;
  });
}
```

Đoạn trên không tự hủy subscription dài hạn và việc sửa một field bằng callback bất đồng bộ không có cùng cơ chế đánh dấu kiểm tra như `AsyncPipe`, đặc biệt trong ứng dụng `OnPush`/zoneless. Có thể sửa bằng `takeUntilDestroyed` + cơ chế update phù hợp, nhưng nếu mục tiêu chỉ là hiển thị số liệu, **`AsyncPipe` đơn giản và rõ quyền sở hữu hơn**.

Lưu ý: `AsyncPipe` chỉ đánh dấu để Angular tiến hành phát hiện thay đổi; nó không yêu cầu mỗi giá trị mới phải tạo lại toàn bộ component và không bảo đảm mọi side effect trong ứng dụng đều an toàn. Kiểm thử UI vẫn phải xác nhận dữ liệu thực tế đã được render.

## 8. Angular hoàn chỉnh: HTTP, state và một subscription template

Tình huống: component danh sách khóa học chỉ cần tải dữ liệu khi view tồn tại, hiển thị rõ ba trạng thái `loading`, `success` (kể cả mảng rỗng) và `error`.

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  Injectable
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  catchError,
  map,
  Observable,
  of,
  startWith
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type CoursesState =
  | { kind: 'loading' }
  | { kind: 'success'; courses: readonly Course[] }
  | { kind: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class CoursesApi {
  private readonly http = inject(HttpClient);

  load(): Observable<Course[]> {
    return this.http.get<Course[]>('/api/courses');
  }

  search(query: string): Observable<Course[]> {
    return this.http.get<Course[]>('/api/courses', {
      params: { q: query }
    });
  }
}

@Component({
  selector: 'app-courses',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (state$ | async; as state) {
      @if (state.kind === 'loading') {
        <p>Đang tải khóa học...</p>
      } @else if (state.kind === 'error') {
        <p role="alert">Không thể tải khóa học.</p>
      } @else if (state.kind === 'success') {
        @if (state.courses.length === 0) {
          <p>Chưa có khóa học nào.</p>
        } @else {
          <ul>
            @for (course of state.courses; track course.id) {
              <li>{{ course.title }}</li>
            }
          </ul>
        }
      }
    }
  `
})
export class CoursesComponent {
  private readonly api = inject(CoursesApi);

  readonly state$: Observable<CoursesState> = this.api.load().pipe(
    map(courses => ({
      kind: 'success' as const,
      courses
    })),
    catchError(() =>
      of<CoursesState>({
        kind: 'error',
        message: 'Không thể tải khóa học'
      })
    ),
    startWith({ kind: 'loading' } as const)
  );
}
```

Ví dụ giả định đã cấu hình `provideHttpClient()` ở bootstrap. Diễn giải vòng đời:

1. Khi view của component được tạo và Angular đánh giá `state$ | async`, pipe subscribe vào `state$`.
2. `startWith` phát `{kind:'loading'}` ngay ở đầu subscription.
3. `HttpClient.get` phát kết quả; `map` chuyển mảng thành `success`. Một mảng `[]` vẫn là dữ liệu hợp lệ.
4. Nếu HTTP phát lỗi, `catchError` đổi thành state `error`, tránh việc template chỉ nhận terminal error mà không có thông báo hữu ích.
5. Khi component/view chứa binding bị hủy trước lúc response đến, pipe unsubscribe. Request HTTP có thể bị hủy ở phía client và không còn kết quả gửi tới pipe.
6. `OnPush` vẫn cập nhật nhờ `AsyncPipe` đánh dấu view cần kiểm tra theo emission.

Trong ví dụ, `state$` là **một thuộc tính Observable ổn định** và template gọi `| async` **một lần**. Không cần `ngOnInit`, `ngOnDestroy` hoặc một field `Subscription` chỉ để hiển thị danh sách.

### 8.1. Vì sao `loading` là giá trị trong luồng?

Nếu template chỉ viết `@if (courses$ | async; as courses)`, trước khi HTTP trả kết quả, biểu thức có thể là `null`. Nhánh `else` không cho biết đó là “đang tải”, “lỗi” hay “chưa có dữ liệu” nếu không có giao thức khác. Dùng một **discriminated union** giúp UI có trạng thái rõ ràng, có thể mở rộng với `idle`, `refreshing`, `unavailable` hoặc `retrying` khi cần.

### 8.2. Điều gì xảy ra nếu view bị ẩn rồi mở lại?

Nếu component `CoursesComponent` bị hủy khi người dùng đổi trang, và sau đó được tạo lại, `state$` mới là một Observable lạnh và có thể gửi lại HTTP. Nếu chỉ một nhánh embedded view chứa pipe bị phá hủy rồi dựng lại trong **cùng component**, nó cũng có thể subscribe lại vào `state$` hiện tại và gửi HTTP mới. Nếu sản phẩm muốn giữ cache giữa các lượt mở, hãy tổ chức nguồn chung/caching ở service/store; **`AsyncPipe` không phải cơ chế cache dữ liệu giữa các view**.

## 9. Tìm kiếm thay đổi liên tục: `AsyncPipe` khác `switchMap`

`AsyncPipe` giải quyết **vòng đời subscription giữa template và Observable đầu ra**. Nó không tự biết “query nào mới nhất” nếu bạn tạo nhiều request bên trong một pipeline. Để hủy request cũ khi người dùng nhập từ khóa mới, dùng `switchMap` hoặc cách điều phối tương đương.

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; courses: readonly Course[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input [formControl]="query" aria-label="Tìm khóa học" />

    @if (searchState$ | async; as state) {
      @if (state.kind === 'idle') {
        <p>Nhập từ khóa để bắt đầu.</p>
      } @else if (state.kind === 'loading') {
        <p>Đang tìm: {{ state.query }}</p>
      } @else if (state.kind === 'error') {
        <p role="alert">Không thể tìm kiếm.</p>
      } @else if (state.kind === 'success') {
        <p>Có {{ state.courses.length }} kết quả.</p>
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly api = inject(CoursesApi);

  readonly query = new FormControl('', { nonNullable: true });

  readonly searchState$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(raw => raw.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query => {
      if (!query) {
        return of<SearchState>({ kind: 'idle' });
      }

      return this.api.search(query).pipe(
        map(courses => ({
          kind: 'success' as const,
          query,
          courses
        })),
        catchError(() =>
          of<SearchState>({
            kind: 'error',
            query,
            message: 'Không thể tìm kiếm'
          })
        ),
        startWith({ kind: 'loading', query } as const)
      );
    })
  );
}
```

Ở ví dụ này, phương thức `CoursesApi.search(query)` đã được khai báo trong service ở mục 8 và trả `Observable<Course[]>`. Kiểu `Course` ở mục đó cũng được dùng lại.

Hai tầng vòng đời **khác nhau nhưng bổ trợ**:

- **Inner HTTP:** `switchMap` hủy subscription của request trước khi có query mới; kết quả cũ không đi xuống pipeline sau khi inner đã bị hủy. `catchError` **bên trong inner** giúp một HTTP lỗi không làm hỏng luồng input.
- **Outer tới template:** `AsyncPipe` subscribe vào `searchState$` khi view tồn tại, và unsubscribe khỏi toàn bộ pipeline khi view chứa pipe bị phá hủy. Khi outer bị hủy, subscription vào inner hiện hành cũng được dọn theo quan hệ toán tử.

Đây là cách kết hợp **hủy request cũ theo nghiệp vụ** với **hủy toàn bộ luồng khi view không còn cần dữ liệu**. Không thể thay `switchMap` bằng `AsyncPipe` và kỳ vọng mọi kết quả HTTP cũ tự động bị loại nếu các request vẫn được tạo riêng không có quan hệ.

### 9.1. Lưu ý về thời điểm hủy khi dùng debounce

`debounceTime(250)` đứng **trước** `switchMap` nên query chỉ đi vào `switchMap` sau khoảng debounce. Khi người dùng gõ ký tự mới, inner HTTP hiện hành có thể vẫn hoạt động **trong thời gian debounce**. Trong tình huống cần hủy ngay tại phím gõ đầu tiên, hãy thiết kế pipeline hủy theo sự kiện raw input hoặc gắn request ID để chặn mọi response không hợp lệ so với ý định mới nhất. Với tìm kiếm thông thường, lựa chọn debounce như ví dụ có thể phù hợp, nhưng đây là quyết định UX có ý nghĩa về thời điểm hủy.

## 10. So sánh `AsyncPipe`, `toSignal` và `takeUntilDestroyed`

Angular hiện đại có nhiều cách tiêu thụ Observable. Chúng không thay thế hoàn toàn nhau vì **ranh giới sở hữu khác nhau**.

| Cơ chế | Dùng ở đâu? | Ai quản lý subscription? | Gắn với vòng đời nào? |
| --- | --- | --- | --- |
| `observable$ | async` | Template Angular | Instance `AsyncPipe` trong view | View chứa pipe và nguồn tham chiếu hiện tại |
| `toSignal(observable$)` | TypeScript trong injection context | RxJS interop Angular | Injection context/`DestroyRef` được cung cấp, theo mặc định |
| `source$.pipe(takeUntilDestroyed(...)).subscribe(...)` | Code TypeScript cần thực hiện side effect | Subscription của code, được operator tự đóng khi destroy | `DestroyRef` được dùng |
| `source$.subscribe(...)` thuần | Code tự quản lý vòng đời | Lập trình viên | Tự thiết kế `unsubscribe`/teardown |

### 10.1. Dùng `toSignal` khi template đọc bằng Signals

```ts
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

// Trong injection context của component/service:
readonly courses = toSignal(
  this.api.load().pipe(
    map(items => items)
  ),
  { initialValue: [] as Course[] }
);
```

`toSignal` subscribe vào Observable và cung cấp giá trị thông qua Signal. Theo mặc định, nó tự dọn subscription khi injection context tạo nó bị hủy. Khác `AsyncPipe`, `toSignal` thường **subscribe ngay lúc được gọi** thay vì chờ template có một binding đánh giá. Nếu component còn sống nhưng một nhánh `@if` không hiển thị, Signal đã tạo ở component vẫn có thể tiếp tục theo dõi nguồn.

`initialValue: []` trong ví dụ chỉ phù hợp khi sản phẩm thật sự chấp nhận “chưa tải” có cùng hiển thị như danh sách rỗng; với UI cần phân biệt loading/error, dùng state union như phần trước. Khi Observable có khả năng phát terminal `error`, nên chuyển lỗi thành state rõ ràng trước khi dùng `toSignal`.

**Không gọi `toSignal` lặp lại trong một `computed` hoặc getter mỗi lần render.** Tạo Signal một lần ở ngữ cảnh ổn định rồi đọc Signal. Điều này tương đương nguyên tắc không gọi hàm tạo Observable mới ngay trong binding `| async`.

### 10.2. `takeUntilDestroyed` cho subscription phải gọi bằng tay

`AsyncPipe` chỉ hữu ích khi dữ liệu trực tiếp đi vào template. Một tác vụ cần gọi API giám sát, tích hợp với một thư viện ngoài Angular hoặc xử lý side effect không thể luôn đặt trong template.

```ts
import {
  Component,
  DestroyRef,
  inject
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { filter, mergeMap } from 'rxjs';

@Component({
  selector: 'app-navigation-tracker',
  standalone: true,
  template: ''
})
export class NavigationTrackerComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly events = inject(NavigationEvents);
  private readonly analytics = inject(AnalyticsService);

  constructor() {
    this.events.pageViewed$.pipe(
      filter(page => page.isVisible),
      mergeMap(page => this.analytics.trackPage(page), 3),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      error: error => console.error('Tracking error:', error)
    });
  }
}
```

Giả định `NavigationEvents` và `AnalyticsService` là các dịch vụ ứng dụng, `trackPage` trả Observable. `mergeMap` cho phép một số lượt tracking độc lập chạy song song, giới hạn ở ba inner; `takeUntilDestroyed` ở **sau `mergeMap`** để khi destroy, cả nguồn ngoài lẫn các inner còn hoạt động đều bị hủy. Code tracking thật cần chính sách lỗi riêng để một lỗi telemetry không làm dừng nghe các sự kiện sau, và nếu mọi event bắt buộc được giao đến server thì phải có cơ chế hàng đợi/đảm bảo gửi riêng: hủy subscription theo view không bảo đảm delivery. Không gửi dữ liệu nhạy cảm tùy tiện.

Nếu chỉ hiển thị `pageViewed$` trong template, không cần tạo subscription thủ công giống đoạn này; dùng `AsyncPipe`. Dùng cả `AsyncPipe` và `takeUntilDestroyed` trên cùng pipeline chỉ để “chắc chắn không rò rỉ” thường thừa và có thể làm quyền sở hữu kém rõ.

### 10.3. Component và service root có vòng đời khác

Với service được cung cấp ở `root`, `DestroyRef` của service tương ứng với phạm vi injection đó, **không nhất thiết là vòng đời một component**. Nếu một service dùng `toSignal` hoặc `takeUntilDestroyed` với context root, subscription có thể sống lâu hơn màn hình. Khi cần vòng đời theo component, hãy tạo interop tại component hoặc truyền `DestroyRef`/cơ chế hủy đúng phạm vi; không mặc định mọi nơi gọi `inject(DestroyRef)` đều có cùng thời điểm destroy.

## 11. Cạm bẫy: những gì `AsyncPipe` không quản lý

### 11.1. Nó không hủy subscription do code khác tạo

```ts
// PHẢN VÍ DỤ: async pipe không biết subscription con này.
readonly users$ = this.query$.pipe(
  tap(query => {
    this.api.search(query).subscribe(
      users => this.usersSignal.set(users)
    );
  })
);
```

`AsyncPipe` chỉ subscribe vào `users$`. Subscription tạo bên trong `tap` không thuộc cây subscription do toán tử flattening quản lý; hủy pipe **không tự hủy** các subscription lồng này. Thay bằng `switchMap` để sở hữu inner, hoặc tổ chức một effect có cleanup rõ ràng.

### 11.2. Nó không hủy Promise thuần đã chạy

```ts
const pending = fetch('/api/data').then(response => response.json());
```

Nếu truyền `pending` cho `AsyncPipe` rồi view biến mất, pipe có thể ngừng nhận/hiển thị kết quả khi Promise settle, nhưng **Promise hoặc network fetch không tự bị abort**. Muốn hủy fetch, cần `AbortController` được nối đúng với vòng đời; nếu dùng `HttpClient` Observable, unsubscribe có cơ chế hủy client tương ứng.

Ngay cả khi dùng `from(fetch(...))` trong RxJS, unsubscribe khỏi Observable **không mặc nhiên hủy fetch** nếu không kết nối tín hiệu abort vào nguồn.

### 11.3. Nó không tắt producer chia sẻ ngoài phạm vi subscription

```ts
const socketMessages$ = sharedSocket.messages$;
```

Khi component ngừng dùng `socketMessages$ | async`, subscription ở view bị hủy. Nếu `sharedSocket` là kết nối chung do root service quản lý, socket có thể tiếp tục phục vụ các component khác. Đây có thể là **đúng thiết kế**, không phải memory leak. Nếu chỉ muốn kết nối sống khi còn người nghe, cần cấu hình nguồn chia sẻ và teardown/refCount phù hợp.

### 11.4. Nó không bảo vệ dữ liệu khỏi đột biến

`AsyncPipe` chỉ chuyển giá trị Observable thành dữ liệu template. Nếu service sửa object/array tại chỗ, bạn vẫn có nguy cơ state khó theo dõi hoặc view không cập nhật như kỳ vọng ở các vị trí khác. Dùng mô hình cập nhật bất biến/Signal `computed`/NgRx reducer thuần khi thích hợp.

### 11.5. Nó không biến `finalize` thành thông báo thành công

```ts
const data$ = this.api.load().pipe(
  finalize(() => console.log('Đã đóng subscription'))
);
```

`finalize` chạy khi `complete`, `error` **hoặc unsubscribe**. Khi `AsyncPipe` unsubscribe do view destroy, callback này cũng chạy. Đừng đặt logic “đã lưu thành công” hoặc “đã gửi đơn thành công” trong `finalize`; thành công phải căn cứ response/action phù hợp.

## 12. NgRx: selector và vòng đời view

Trong NgRx, `store.select(selector)` là Observable trạng thái thường sống dài hạn. `AsyncPipe` là cách phổ biến để tiêu thụ selector trong component mà không tự quản lý subscription.

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-cart-summary',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      <p>Số món: {{ vm.count }}</p>
      <p>Tổng tiền: {{ vm.total }}</p>
    }
  `
})
export class CartSummaryComponent {
  private readonly store = inject(Store);

  readonly vm$ = this.store.select(selectCartSummary);
}
```

Giả định selector `selectCartSummary` trả object `{count:number,total:number}` đã được tạo từ các selector/reducer theo kiểu dữ liệu ứng dụng. Khi store thay đổi, selector phát state mới và pipe đánh dấu view để cập nhật. Khi view bị phá hủy, pipe unsubscribe.

Nếu component cần nhiều trường cùng từ store, cân nhắc **selector dẫn xuất** tạo một view model thay vì ba hoặc bốn `store.select(...) | async` rời rạc. Việc một template có nhiều `AsyncPipe` trên store không nhất thiết tạo nhiều IO, vì store là nguồn chia sẻ; lợi ích chính của một selector/view model là rõ quan hệ dữ liệu và giảm xử lý/subscription thừa.

### 12.1. AsyncPipe không phải nơi phát action

Trong mô hình NgRx, template phát action khi có **ý định người dùng**:

```html
<button (click)="reload()">Làm mới</button>
```

```ts
reload(): void {
  this.store.dispatch(CartActions.reloadRequested());
}
```

Effect sẽ gọi HTTP theo action, reducer cập nhật state, selector phát giá trị mới và `AsyncPipe` hiển thị. Không nên đặt `store.dispatch(...)` trong hàm template được gọi mỗi lần kiểm tra thay đổi hoặc trong `tap` của chính selector đang đọc, vì có thể tạo vòng phản hồi hoặc request lặp.

## 13. Kiểm thử vòng đời view với AsyncPipe

Để xác minh quản lý subscription, ta cần kiểm thử **teardown thực sự**, không chỉ xác nhận DOM đã biến mất. Các ví dụ dưới đây dùng Angular `TestBed` với control flow `@if` và nguồn Observable do test kiểm soát.

### 13.1. Phá hủy và tạo lại embedded view

```ts
import { AsyncPipe } from '@angular/common';
import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';

@Component({
  selector: 'app-test-host',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (show()) {
      <span>{{ ticks$ | async }}</span>
    }
  `
})
class AsyncPipeTestHost {
  readonly show = signal(true);
  subscribed = 0;
  teardowns = 0;

  readonly ticks$ = new Observable<number>(subscriber => {
    this.subscribed++;
    subscriber.next(this.subscribed);

    return () => {
      this.teardowns++;
    };
  });
}

it('unsubscribe khi view bị hủy và subscribe lại khi view tạo mới', () => {
  const fixture = TestBed.createComponent(AsyncPipeTestHost);
  const host = fixture.componentInstance;

  fixture.detectChanges();
  expect(host.subscribed).toBe(1);
  expect(host.teardowns).toBe(0);
  expect(fixture.nativeElement.textContent.trim()).toBe('1');

  host.show.set(false);
  fixture.detectChanges();
  expect(host.teardowns).toBe(1);

  host.show.set(true);
  fixture.detectChanges();
  expect(host.subscribed).toBe(2);
  expect(fixture.nativeElement.textContent.trim()).toBe('2');

  fixture.destroy();
  expect(host.teardowns).toBe(2);
});
```

Nguồn trong test **không gọi `complete`**; vì vậy `teardown` được thực thi do `AsyncPipe` hủy subscription khi embedded view biến mất và khi fixture destroy, không phải do source tự complete.

### 13.2. Thay tham chiếu Observable: hủy nguồn cũ

```ts
import { AsyncPipe } from '@angular/common';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';

@Component({
  selector: 'app-switch-test',
  standalone: true,
  imports: [AsyncPipe],
  template: `<p>{{ current$ | async }}</p>`
})
class SwitchTestHost {
  readonly events: string[] = [];

  readonly sourceA$ = new Observable<string>(subscriber => {
    this.events.push('subscribe A');
    subscriber.next('A');
    return () => this.events.push('teardown A');
  });

  readonly sourceB$ = new Observable<string>(subscriber => {
    this.events.push('subscribe B');
    subscriber.next('B');
    return () => this.events.push('teardown B');
  });

  current$: Observable<string> = this.sourceA$;
}

it('unsubscribe A trước khi subscribe B khi binding đổi nguồn', () => {
  const fixture = TestBed.createComponent(SwitchTestHost);
  const host = fixture.componentInstance;

  fixture.detectChanges();
  expect(host.events).toEqual(['subscribe A']);

  host.current$ = host.sourceB$;
  fixture.detectChanges();

  expect(host.events).toEqual([
    'subscribe A',
    'teardown A',
    'subscribe B'
  ]);
  expect(fixture.nativeElement.textContent.trim()).toBe('B');

  fixture.destroy();
  expect(host.events[host.events.length - 1]).toBe('teardown B');
});
```

Kiểm thử này chứng minh việc thay **tham chiếu Observable** làm pipe đóng subscription cũ. Nó không chứng minh server đã hủy một lệnh ghi; đó là vấn đề protocol/IO ở lớp khác.

### 13.3. Hai lần dùng pipe có hai subscription

```ts
import { AsyncPipe } from '@angular/common';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';

@Component({
  selector: 'app-multiple-async',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <span>{{ count$ | async }}</span>
    <span>{{ count$ | async }}</span>
  `
})
class MultipleAsyncHost {
  subscribed = 0;

  readonly count$ = new Observable<number>(subscriber => {
    this.subscribed++;
    subscriber.next(10);
  });
}

it('mỗi AsyncPipe tạo một subscription vào nguồn lạnh', () => {
  const fixture = TestBed.createComponent(MultipleAsyncHost);
  fixture.detectChanges();

  expect(fixture.componentInstance.subscribed).toBe(2);
  fixture.destroy();
});
```

Mục đích test là đếm subscription, không phải khẳng định mỗi subscription luôn tạo network request. Nếu Observable được chia sẻ với `shareReplay` hoặc là `Subject`, tác động lên producer có thể khác.

### 13.4. Kiểm thử request cũ bị hủy khi query mới đến

```ts
import { Subject, switchMap } from 'rxjs';

it('hủy inner HTTP cũ khi query thay đổi', () => {
  const query$ = new Subject<'A' | 'B'>();
  const responseA$ = new Subject<string>();
  const responseB$ = new Subject<string>();
  const values: string[] = [];

  const subscription = query$.pipe(
    switchMap(query =>
      query === 'A' ? responseA$ : responseB$
    )
  ).subscribe(value => values.push(value));

  query$.next('A');
  query$.next('B');
  responseA$.next('stale');
  responseB$.next('fresh');

  expect(values).toEqual(['fresh']);
  subscription.unsubscribe();
});
```

Ở test này `switchMap`, không phải `AsyncPipe`, quản lý inner khi query đổi. Trong test component tích hợp, cần thêm xác nhận destroy ngừng nhận response hiện hành và UI không bị cập nhật sau khi view mất.

### 13.5. Những ca thử bổ sung

| Tình huống | Kỳ vọng |
| --- | --- |
| `@if` false phá hủy view chứa pipe | Teardown chạy; không còn nhận `next` qua subscription ấy |
| `[hidden]` hoặc CSS `display:none` | View chưa bị phá hủy; subscription vẫn còn |
| Thay tham chiếu `data$` | Unsubscribe nguồn cũ, subscribe nguồn mới |
| Dùng hai `| async` trên cùng Observable lạnh | Có hai subscription nếu không chia sẻ |
| Dùng alias `@if (vm$ | async; as vm)` | Một instance pipe cung cấp vm cho nhiều trường trong nhánh |
| HTTP lỗi | UI chuyển state `error` nếu pipeline có xử lý; không im lặng hoặc thành công giả |
| HTTP trả `[]` | State `success([])`, phân biệt với `null` trước response |
| Query A, B liên tiếp; A trả muộn | `switchMap` không chuyển response A sau khi A bị hủy |
| View mở lại | Nguồn lạnh có thể chạy lại; nguồn state chia sẻ có thể trả giá trị hiện hành |
| `toSignal` được tạo ở component nhưng nhánh ẩn | Subscription theo component context có thể còn hoạt động |
| Promise đang chạy | Phá hủy view không tự abort tác vụ Promise/fetch |
| NgRx selector | Pipe unsub khi view mất, store vẫn phục vụ thành phần khác |

## 14. Bài thực hành: trang chi tiết sản phẩm có panel ẩn

Một component Angular `ProductPage` có:

- `productId$`: Observable ID sản phẩm hiện hành, phát khi điều hướng trong cùng component.
- `api.loadProduct(id)`: Observable HTTP lạnh, thành công phát một object rồi complete; nếu bị unsubscribe giữa chừng, request client được hủy.
- `stockEvents$`: luồng cập nhật tồn kho từ một service WebSocket dùng chung, không tự complete khi panel đóng.
- `showStock = signal(false)`: bật/tắt panel tồn kho.
- `productVm$`: view model hiển thị tên sản phẩm, giá và trạng thái loading/error.

Code ban đầu:

```ts
getProduct$() {
  return this.api.loadProduct(this.currentId);
}

ngOnInit() {
  this.stockEvents$.subscribe(stock => {
    this.lastStock = stock;
  });
}
```

```html
<h2>{{ (getProduct$() | async)?.name }}</h2>
<p>{{ (getProduct$() | async)?.price }}</p>

<div [hidden]="!showStock()">
  <p>{{ stockEvents$ | async }}</p>
</div>
```

**Yêu cầu:**

1. Liệt kê ít nhất ba lỗi hoặc rủi ro liên quan đến số subscription và vòng đời.
2. Sửa phần sản phẩm để chỉ có **một thuộc tính Observable ổn định** được tạo từ `productId$`, dùng `switchMap` gọi HTTP theo ID mới và có state `loading/success/error`.
3. Sử dụng `AsyncPipe` **một lần** cho view model của sản phẩm, rồi hiển thị nhiều trường bằng alias.
4. Đổi phần panel tồn kho để **hủy subscription view** khi `showStock` trở thành false, nhưng không giả định sẽ đóng socket chung cho toàn hệ thống.
5. Nếu thay `AsyncPipe` bằng `toSignal` khởi tạo ở component cho `stockEvents$`, việc ẩn panel bằng `@if` có đảm bảo hủy subscription của Signal không? Giải thích.
6. Nêu hai kiểm thử chứng minh request cũ không ghi đè sản phẩm mới và panel tồn kho thực sự teardown khi bị đóng.

### Tự đối chiếu

Các lỗi ban đầu: gọi `getProduct$()` trong hai binding có thể tạo Observable mới trong mỗi lần change detection và lặp HTTP; hai `| async` có thể subscribe riêng; `ngOnInit` subscribe thủ công vào WebSocket mà không có hủy theo vòng đời; `[hidden]` chỉ ẩn DOM nên pipe trong panel vẫn đang subscribe.

Một hướng sửa phần sản phẩm:

```ts
type ProductVm =
  | { kind: 'loading' }
  | { kind: 'success'; product: Product }
  | { kind: 'error'; message: string };

readonly productVm$ = this.productId$.pipe(
  distinctUntilChanged(),
  switchMap(id =>
    this.api.loadProduct(id).pipe(
      map(product => ({
        kind: 'success' as const,
        product
      })),
      catchError(() =>
        of<ProductVm>({
          kind: 'error',
          message: 'Không thể tải sản phẩm'
        })
      ),
      startWith({ kind: 'loading' } as const)
    )
  )
);
```

```html
@if (productVm$ | async; as vm) {
  @if (vm.kind === 'loading') {
    <p>Đang tải...</p>
  } @else if (vm.kind === 'error') {
    <p>Không thể tải sản phẩm.</p>
  } @else if (vm.kind === 'success') {
    <h2>{{ vm.product.name }}</h2>
    <p>{{ vm.product.price }}</p>
  }
}

@if (showStock()) {
  <section>
    <h3>Tồn kho</h3>
    <p>{{ stockEvents$ | async }}</p>
  </section>
}
```

Khi ID mới tới, `switchMap` hủy inner HTTP cũ; `AsyncPipe` giữ một subscription vào `productVm$` trong view. Khi `showStock()` false, embedded view chứa pipe tồn kho bị phá hủy và unsubscribe. Kết nối WebSocket dùng chung có thể tiếp tục hoạt động cho thành phần khác.

Nếu thay bằng `toSignal(stockEvents$)` được tạo trong injection context của **component**, subscription đó thường sống theo component, **không tự hủy chỉ vì panel `@if` bị ẩn**. Cần chọn ranh giới sở hữu phù hợp với yêu cầu.

Test cần xác nhận: (1) phát ID A rồi B, cho response A tới sau B, DOM chỉ hiển thị B; (2) mở panel rồi đóng, bộ đếm teardown của subscription `stockEvents$` trong embedded view tăng một lần, đồng thời việc đóng panel không buộc service WebSocket chung ngừng phục vụ các subscriber khác.

## 15. Checklist review vòng đời `AsyncPipe`

Khi review một component Angular có RxJS, hãy kiểm tra:

- Dữ liệu chỉ dùng để **hiển thị** đã được đưa vào template bằng `AsyncPipe` hoặc chuyển sang Signal đúng ngữ cảnh thay vì subscribe thủ công không?
- Instance `AsyncPipe` nằm ở **view nào**? View có được phá hủy khi panel/route không còn cần dữ liệu không?
- Có dùng CSS `[hidden]` rồi tưởng subscription đã dừng không?
- Binding có gọi hàm **tạo Observable mới** hay getter trả HTTP Observable mới mỗi lần change detection không?
- Có nhiều biểu thức `| async` trên cùng nguồn lạnh và tạo request lặp ngoài dự kiến không? Có thể dùng alias hoặc một view model?
- Observable có cung cấp trạng thái `loading/success/error` rõ ràng, phân biệt `[]` với `null` trước lần phát đầu tiên không?
- Với `OnPush`, template được cập nhật qua `AsyncPipe`/Signal hay callback `subscribe` thủ công quên đánh dấu kiểm tra?
- Nếu ID/query thay đổi, pipeline có `switchMap` (hoặc toán tử phù hợp nghiệp vụ) để hủy inner cũ? `catchError` có ở phạm vi inner nếu muốn tiếp tục xử lý lần sau?
- Subscription trong code cần side effect có được dọn bằng `takeUntilDestroyed`/`DestroyRef` ở đúng phạm vi không?
- Producer chia sẻ trong root service có chính sách refCount, caching, refresh và teardown riêng không?
- Promise/fetch không cancel có bị hiểu nhầm là sẽ bị `AsyncPipe` hủy tác vụ không?
- `finalize` có bị dùng để kết luận thao tác thành công dù subscription chỉ bị hủy khi view mất không?
- Test có xác minh subscribe, unsubscribe, thay tham chiếu, view tạo lại, response đến muộn và không nhận dữ liệu sau destroy chưa?

**Điều cần nhớ:** `AsyncPipe` sở hữu **subscription phục vụ một binding trong view**, tự theo dõi giá trị mới và dọn subscription khi pipe bị hủy hoặc nguồn tham chiếu thay đổi. Nó không thay thế `switchMap` trong việc hủy request cũ theo ý nghĩa nghiệp vụ, không tự hủy subscription tự tạo ở nơi khác và không tự abort Promise hoặc producer dùng chung. Chọn đúng ranh giới **view → pipe → subscription → source**, kết hợp trạng thái rõ ràng và kiểm thử teardown, là nền tảng để Angular quản lý vòng đời phản ứng an toàn.
