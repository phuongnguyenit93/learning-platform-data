# Phân biệt Signal đại diện state với event cần lưu mọi lần phát

Trong một ứng dụng Angular, người dùng có thể bấm nút **Làm mới** ba lần, nhưng trạng thái của màn hình trong suốt khoảng đó vẫn là **đang tải**. Một `Signal<'idle' | 'loading' | 'ready'>` mô tả rất tốt câu hỏi “**Hiện tại màn hình đang ở trạng thái nào?**”. Tuy nhiên, nếu yêu cầu nghiệp vụ là ghi lại **đủ cả ba lần bấm**, Signal trạng thái không thể tự thay thế một chuỗi sự kiện.

Sự khác biệt này dễ bị bỏ qua khi thiết kế hệ thống dùng Signals cùng RxJS và NgRx. Thói quen “đưa mọi thứ vào một Signal” có thể khiến lệnh gửi lại, thông báo, click liên tiếp, nhật ký thao tác hoặc action bị mất ngữ nghĩa. Ngược lại, dùng Subject làm nơi giữ mọi state hiện tại cũng khiến người đăng ký đến sau không biết dữ liệu mới nhất.

Bài thuộc chương **Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong phạm vi tổ chức trạng thái và luồng sự kiện Angular, chúng ta sẽ phân biệt **giá trị hiện tại**, **sự kiện xảy ra mỗi lần** và **lịch sử sự kiện phải được lưu**, rồi liên hệ tới đăng ký, hủy request cũ và kiểm thử các chuyển trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt một Signal biểu diễn **snapshot trạng thái hiện tại** với một luồng biểu diễn **các lần sự kiện xảy ra**.
2. Giải thích vì sao cập nhật Signal hai lần cùng giá trị không có nghĩa hai consumer sẽ nhận hai thông báo.
3. Hiểu `computed` và `effect` dùng cho dependency/state, không được dùng như hệ thống bảo đảm xử lý từng lần phát event.
4. Chọn `Subject`, `ReplaySubject`, Signal lưu danh sách hoặc kho event bền vững theo yêu cầu **live delivery**, **replay** và **lưu đủ lịch sử**.
5. Thiết kế một service Angular sở hữu Signal state và event stream, công khai giao diện chỉ đọc, không để component tự ý gọi `next`.
6. Biết rủi ro mất event khi chuyển `Observable` qua `toSignal` hoặc Signal qua `toObservable`.
7. Phân biệt việc **ghi nhận từng event** với chính sách **thực thi tác vụ bất đồng bộ** qua `concatMap`, `switchMap`, `exhaustMap`.
8. Kiểm thử các event lặp có cùng payload, subscriber đến sau, vòng đời component và lịch sử bất biến.

## 2. Ba câu hỏi khác nhau: state, event và event log

| Khái niệm | Câu hỏi nó trả lời | Dạng dữ liệu phù hợp | Ví dụ |
| --- | --- | --- | --- |
| **State** | “Hiện tại là gì?” | Signal, Store selector, BehaviorSubject. | `loading = true`, user hiện hành, sản phẩm đang chọn. |
| **Event** | “Điều gì vừa xảy ra, lần thứ mấy?” | `Subject`, event output, DOM event, NgRx action. | Người dùng bấm refresh, yêu cầu xuất file, nhận tin nhắn mới. |
| **Event log / journal** | “Tất cả lần xảy ra cần giữ lại là những lần nào?” | Danh sách append-only trong state, Store event log, lưu trữ backend hoặc hàng đợi bền vững. | Lịch sử thao tác, audit, giao dịch phải có mã định danh. |

Một event có thể **gây thay đổi state**, nhưng không phải event nào cũng tạo state mới.

Ví dụ:

- Người dùng bấm nút refresh ba lần khi dữ liệu đang tải.
- Có **3 event** kiểu `refreshRequested`.
- Trạng thái UI vẫn có thể là **1 giá trị** `loading`.
- Chính sách mạng có thể **bỏ qua** hai request dư thừa hoặc **xếp hàng** tùy nghiệp vụ.

Ba đại lượng “số lần yêu cầu”, “trạng thái hiện tại” và “số HTTP thực hiện” phải được xác định **độc lập**.

### 2.1. Hai chuỗi sự kiện khác nhau có thể cho cùng một state

```text
Chuỗi A:  refresh-clicked → refresh-clicked → refresh-clicked
State A:  loading         → loading         → loading

Chuỗi B:  refresh-clicked
State B:  loading

Kết quả state cuối: loading ở cả A và B.
Số lần refresh-clicked: 3 ở A, 1 ở B.
```

Nếu chỉ lưu `loading`, không thể khôi phục số lần người dùng đã bấm. Đây là mất thông tin do **lược bỏ lịch sử**, không phải lỗi của Angular.

```mermaid
flowchart TD
    E1[Event refresh #1] --> R[Reducer / chính sách xử lý]
    E2[Event refresh #2] --> R
    E3[Event refresh #3] --> R
    R --> S[State hiện tại: loading]
    E1 --> J[Journal có 3 bản ghi]
    E2 --> J
    E3 --> J
    S --> UI[Template đọc state]
    J --> AUDIT[Lịch sử các lần xảy ra]
```

Trong thực tế, journal có thể cần lưu sự kiện **trước** khi bắt đầu tác vụ hoặc sau khi server xác nhận, tùy yêu cầu “đã nhấn”, “đã gửi” hay “đã thực hiện thành công”. Hãy đặt tên và thời điểm ghi event đúng ý nghĩa nghiệp vụ.

## 3. Signal biểu diễn giá trị hiện tại

Angular `signal(initialValue)` cung cấp một giá trị có thể đọc đồng bộ bằng cách gọi hàm Signal. Writable Signal thay đổi qua `set` hoặc `update`, còn `computed` tạo giá trị dẫn xuất.

```ts
import { computed, signal } from '@angular/core';

type LoadStatus = 'idle' | 'loading' | 'ready';

const status = signal<LoadStatus>('idle');
const isBusy = computed(() => status() === 'loading');

console.log(status()); // idle
console.log(isBusy()); // false

status.set('loading');
console.log(status()); // loading
console.log(isBusy()); // true

status.set('loading'); // Vẫn cùng một giá trị state.
status.set('loading'); // Vẫn cùng một giá trị state.

console.log(status()); // loading
```

Mọi lần gọi `set` đều là **lệnh gán trạng thái**. Nó không tạo một event record cho mỗi lần gọi, cũng không bảo đảm rằng mỗi lần gán sẽ kích hoạt một lần xử lý trong `effect`. Nếu muốn đếm số lệnh đã xảy ra, phải lưu số đếm hoặc bản ghi bằng cơ chế khác.

### 3.1. Equality: giá trị không thay đổi có thể không thông báo

Writable Signal sử dụng cơ chế equality để quyết định giá trị mới có khác giá trị trước hay không. Mặc định, Angular dùng `Object.is` cho so sánh đồng nhất.

```ts
const state = signal('loading');

state.set('loading'); // Object.is('loading', 'loading') === true.
state.set('ready');   // Giá trị state thay đổi.
```

Với object/mảng, hai tham chiếu khác nhau thường được coi là giá trị khác theo so sánh mặc định; cùng tham chiếu thì thường là “không đổi” theo tiêu chí đó. Không mutate object bên trong Signal rồi kỳ vọng nó tự phát hiện thay đổi.

```ts
type Task = Readonly<{
  id: string;
  done: boolean;
}>;

const tasks = signal<readonly Task[]>([
  { id: 't1', done: false },
]);

tasks.update(items =>
  items.map(task =>
    task.id === 't1' ? { ...task, done: true } : task,
  ),
);

console.log(tasks()[0].done); // true
```

Thao tác trên trả một mảng mới và một object mới cho phần tử bị thay đổi. Điều này giúp dependency theo dõi được lần cập nhật **state**. Nhưng dù mỗi lần tạo object mới có thể khiến Signal bị đánh dấu thay đổi, đó vẫn không phải cam kết mỗi object mới sẽ được mọi `effect` nhìn thấy như một event riêng nếu các lần thay đổi xảy ra gần nhau.

### 3.2. Custom equality có thể hợp lý cho state nhưng rất nguy hiểm cho event

```ts
type QueryState = Readonly<{ term: string; page: number }>;

const query = signal<QueryState>(
  { term: '', page: 1 },
  {
    equal: (a, b) =>
      a.term === b.term && a.page === b.page,
  },
);

query.set({ term: '', page: 1 }); // State tương đương, không cần tính lại.
```

Comparator giúp tránh thông báo/thực hiện dẫn xuất dư thừa cho **state tương đương về nghiệp vụ**. Nếu dùng kiểu như `{ kind: 'toast', message: 'Đã lưu' }` để đại diện cho **event** và comparator coi hai payload giống nhau là bằng nhau, việc bấm “Lưu” hai lần có thể bị gộp theo tiêu chí equality.

Đừng sửa comparator chỉ để ép Signal hoạt động như event bus. Hãy chọn trừu tượng phù hợp với từng loại dữ liệu.

## 4. `computed` và `effect` quan sát state, không phải hệ thống ghi event

`computed` được dùng để dẫn xuất trạng thái bằng hàm thuần. Nó được tính theo dependency đã đọc, lazy và có memoization; không phải một phép gọi callback bắt buộc cho mọi thao tác `set`.

`effect` phản ứng với Signal mà callback đọc. Hiệu ứng Angular được lên lịch thông qua cơ chế đồng bộ hóa/change detection tương ứng với injection context; các cập nhật Signal đồng bộ liên tiếp **có thể được gộp trước khi effect chạy**. Vì vậy, không dùng số lần effect chạy để đếm số event của người dùng.

Ví dụ minh họa:

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-signal-event-trap',
  standalone: true,
  template: '<button (click)="fireTwice()">Gửi 2 lần</button>',
})
export class SignalEventTrapComponent {
  readonly lastToast = signal<string | null>(null);

  constructor() {
    effect(() => {
      const message = this.lastToast();
      if (message !== null) {
        console.log('toast state:', message);
      }
    });
  }

  fireTwice(): void {
    this.lastToast.set('Đã lưu');
    this.lastToast.set('Đã lưu');
  }
}
```

Lỗi thiết kế không phải ở `console.log`, mà ở giả định “hai lần `set('Đã lưu')` tương đương hai lần sự kiện toast”. Giá trị cuối của `lastToast` chỉ là `'Đã lưu'`. Theo equality mặc định, lần gán giống hệt lần trước không tạo thay đổi state mới. Ngay cả với hai giá trị khác nhau gán liên tiếp, effect cũng không cam kết xử lý đủ mọi trạng thái trung gian.

**Effect phù hợp** khi đồng bộ hóa một side effect với **state mới nhất**, chẳng hạn cập nhật tiêu đề trang hoặc tích hợp một API imperative cần nhận trạng thái hiện hành. **Event stream phù hợp** khi mỗi lần xảy ra cần được xử lý riêng, ví dụ mỗi lần click, mỗi lệnh in hoặc mỗi bản tin mới.

### 4.1. Counter là state tổng hợp, không phải lịch sử

Nếu chỉ cần biết **đã bấm bao nhiêu lần**, một counter Signal là hợp lý:

```ts
const refreshClickCount = signal(0);

function onRefreshClick(): void {
  refreshClickCount.update(count => count + 1);
}
```

Sau ba lần gọi, `refreshClickCount() === 3`. Dù effect có thể chỉ quan sát con số cuối trong cùng một đợt cập nhật, **state số đếm đã ghi nhận ba lần tăng**. Nhưng counter không lưu thời điểm, payload, ID của từng click hay thứ tự xen kẽ với event loại khác. Khi cần đầy đủ thông tin đó, dùng journal.

## 5. Luồng sự kiện live: `Subject` phát mỗi lần `next`

RxJS `Subject<T>` cung cấp cách đẩy các lần event tới những subscriber **đang hoạt động**.

```ts
import { Subject } from 'rxjs';

type RefreshEvent = Readonly<{
  kind: 'refresh-requested';
  source: 'toolbar' | 'shortcut';
}>;

const eventSubject = new Subject<RefreshEvent>();
const received: RefreshEvent[] = [];

const subscription = eventSubject.subscribe(event => {
  received.push(event);
});

eventSubject.next({ kind: 'refresh-requested', source: 'toolbar' });
eventSubject.next({ kind: 'refresh-requested', source: 'toolbar' });
eventSubject.next({ kind: 'refresh-requested', source: 'toolbar' });

console.log(received.length); // 3
subscription.unsubscribe();
```

Các payload giống nhau nhưng đó là **ba lệnh `next` riêng**. Subject mặc định chuyển notification đồng bộ tới subscriber hiện tại khi `next` được gọi; nếu thêm scheduler/operator bất đồng bộ thì cách lên lịch có thể thay đổi, nhưng không có quy tắc tự động gộp event bằng equality của Signal.

Tuy nhiên, **Subject không lưu lịch sử**:

```ts
const clicks = new Subject<number>();

clicks.next(1); // Chưa có subscriber: event này không được lưu.

const late: number[] = [];
const sub = clicks.subscribe(value => late.push(value));

clicks.next(2);
console.log(late); // [2], không có 1.

sub.unsubscribe();
```

Vì vậy, cần phân biệt:

- “Mọi event **trong thời gian tôi đang subscribe** đều cần được xử lý”: Subject có thể phù hợp.
- “Một subscriber đến sau vẫn cần đọc các event trước đó”: cần replay/buffer hoặc event log.
- “Không được mất event kể cả app đóng, mạng lỗi hoặc server restart”: cần lưu trữ bền vững và cơ chế xác nhận/đọc bù; Subject trong bộ nhớ **không đủ**.

### 5.1. `BehaviorSubject` cũng không giữ mọi lần event

`BehaviorSubject<T>` luôn giữ **giá trị hiện tại** để phát cho subscriber mới; vì vậy nó thích hợp cho trạng thái hơn là lịch sử sự kiện.

```ts
import { BehaviorSubject } from 'rxjs';

const currentStatus = new BehaviorSubject('idle');

currentStatus.next('loading');
currentStatus.next('loading');

const late: string[] = [];
const sub = currentStatus.subscribe(value => late.push(value));

console.log(late); // ['loading'], không phải hai lần loading.
sub.unsubscribe();
```

Một subscriber **đã đăng ký trước** hai lệnh `next('loading')` có thể nhận cả hai emission nếu không có operator lọc. Nhưng subscriber mới chỉ nhận giá trị được giữ cuối, không thể suy ra bao nhiêu lần lặp trước đó. `BehaviorSubject` không phải event journal.

### 5.2. `ReplaySubject` giữ một cửa sổ, không tự bảo đảm mọi event mãi mãi

```ts
import { ReplaySubject } from 'rxjs';

const recentEvents = new ReplaySubject<string>(2);

recentEvents.next('A');
recentEvents.next('B');
recentEvents.next('C');

const replayed: string[] = [];
const sub = recentEvents.subscribe(value => replayed.push(value));

console.log(replayed); // ['B', 'C']; A đã ra ngoài buffer.
sub.unsubscribe();
```

`ReplaySubject(2)` phù hợp khi chỉ muốn người đăng ký muộn nhận **hai event gần nhất**. `ReplaySubject` không giới hạn buffer sẽ giữ nhiều dữ liệu trong bộ nhớ và có thể gây tăng sử dụng RAM nếu event không ngừng đến. Replay trong bộ nhớ cũng không bảo đảm khả năng khôi phục sau khi reload trang hoặc khi tiến trình chết.

`shareReplay({ bufferSize: 1 })` cũng chỉ replay theo buffer của **một nguồn đã được chia sẻ**, không biến một notification event thành nhật ký bền vững. Nếu cần xử lý mọi event trong một khoảng dài, phải nói rõ khả năng mất event, chính sách replay và giới hạn bộ nhớ.

## 6. Bảng chọn công cụ theo ngữ nghĩa

| Tình huống | Phương án chính | Rủi ro nếu chọn sai |
| --- | --- | --- |
| Tab hiện đang được chọn | `signal<TabId>` hoặc selector state. | Subject không có subscriber đầu có thể mất lựa chọn ban đầu. |
| Trạng thái tải HTTP hiện hành | Signal hoặc union state `idle/loading/ready/error`. | Dùng từng toast/click để suy ra state dễ mâu thuẫn. |
| Click xuất file mỗi lần | `Subject<ExportRequested>` hoặc output event khi có listener. | Signal chứa `'export'` có thể gộp những lần lặp. |
| Số lần đã bấm refresh | `signal<number>` với `update(count => count + 1)`. | Chỉ lưu counter sẽ thiếu payload/timestamp từng lần. |
| 10 thông báo mới nhất cho người mở view sau | Buffer có giới hạn hoặc danh sách state 10 phần tử. | Subject trần làm subscriber mới mất dữ liệu cũ. |
| Lịch sử đủ mọi thao tác trong phiên | Journal append-only do owner duy trì, đọc dưới dạng state. | Signal “lastEvent” không thể tái dựng lịch sử. |
| Audit phải tồn tại qua restart | Lưu trữ server/database/event log với ID và xác nhận ghi. | Subject/Signal/ReplaySubject trong RAM không bền vững. |
| Nhiều action cập nhật cùng một state NgRx | Dispatch action, reducer cập nhật Store, selector đọc state. | Selector không phải kênh nhận mọi action khi state không đổi. |

Không có một giải pháp “dùng Signal cho tất cả” hay “dùng RxJS cho tất cả”. Thiết kế đúng thường dùng **state cho cái đang là** và **event cho cái vừa xảy ra**, rồi một reducer/owner biến event thành state phù hợp.

## 7. Service Angular quản lý cả event live và lịch sử

Giả sử một dashboard cần xử lý từng lần người dùng yêu cầu làm mới hoặc xuất báo cáo. Đồng thời giao diện giám sát phải hiển thị **danh sách tất cả thao tác của phiên đang chạy**, kể cả thao tác phát khi chưa mở bảng lịch sử.

Ta có thể dùng:

- Signal lưu **lịch sử thao tác hiện có**, bằng cách **append bất biến** mỗi event.
- Subject phát **từng event live** tới những consumer đang subscribe.
- Một phương thức nghiệp vụ duy nhất tạo event có **sequence** và phát vào cả hai đầu ra.

```ts
import { Injectable, signal } from '@angular/core';
import { Observable, Subject } from 'rxjs';

export type ActivityEvent =
  | Readonly<{
      kind: 'refresh-requested';
      sequence: number;
      atMs: number;
    }>
  | Readonly<{
      kind: 'export-requested';
      sequence: number;
      atMs: number;
      format: 'csv' | 'json';
    }>;

@Injectable({ providedIn: 'root' })
export class ActivityJournal {
  private nextSequence = 0;

  private readonly historyState = signal<readonly ActivityEvent[]>([]);
  readonly history = this.historyState.asReadonly();

  private readonly eventsSubject = new Subject<ActivityEvent>();
  readonly events$: Observable<ActivityEvent> =
    this.eventsSubject.asObservable();

  requestRefresh(): void {
    this.publish({
      kind: 'refresh-requested',
      sequence: ++this.nextSequence,
      atMs: Date.now(),
    });
  }

  requestExport(format: 'csv' | 'json'): void {
    this.publish({
      kind: 'export-requested',
      sequence: ++this.nextSequence,
      atMs: Date.now(),
      format,
    });
  }

  private publish(event: ActivityEvent): void {
    // Ghi trước để history vẫn có bản ghi khi không có subscriber live.
    this.historyState.update(entries => [...entries, event]);

    // Thông báo cho các subscriber đang hoạt động.
    this.eventsSubject.next(event);
  }
}
```

Nếu gọi:

```ts
journal.requestRefresh();
journal.requestRefresh();
journal.requestExport('csv');

console.log(journal.history().map(event => event.sequence)); // [1, 2, 3]
console.log(journal.history().map(event => event.kind));
// ['refresh-requested', 'refresh-requested', 'export-requested']
```

thì ba lần thao tác **được lưu thành ba phần tử khác nhau** trong Signal `history`. Các phần tử có sequence riêng, dù hai event đầu cùng kind. Một consumer đọc `history()` sau đó có đủ ba bản ghi **khi service instance còn tồn tại**; một consumer đăng ký muộn vào `events$` **không nhận lại ba event đó** vì `Subject` không replay.

### 7.1. Vì sao đây không còn là “Signal cho một event”?

`history` là **state của một danh sách sự kiện đã xảy ra**, không phải một Signal `lastEvent` bị dùng để phát lệnh. Mỗi lần ghi:

```ts
this.historyState.update(entries => [...entries, event]);
```

tạo **mảng mới** và bảo toàn các bản ghi trước đó. Một `computed` hoặc template có thể đọc danh sách mới nhất, bao gồm tất cả bản ghi đã append, ngay cả khi việc render không chạy sau từng lần append.

Chính vì vậy, Signal vẫn rất phù hợp để **đại diện cho trạng thái của event log**, với điều kiện **mỗi event thực sự được thêm vào log** bằng một đường ghi rõ ràng. Không dùng một `signal<ActivityEvent | null>` chỉ giữ event cuối rồi gọi đó là lịch sử.

### 7.2. Phạm vi và độ bền của journal trong ví dụ

Service được cung cấp ở root nên lịch sử sống theo **application injector** hiện tại, trừ khi có logic xóa hoặc hủy riêng. Sau khi refresh trang, mở một phiên SSR mới hoặc khởi động lại ứng dụng, dữ liệu trong RAM không tự được khôi phục.

`sequence` chỉ tăng đơn điệu **trong một instance ActivityJournal**, không phải ID toàn cục qua nhiều tab, thiết bị hay server. `atMs` lấy từ đồng hồ client, có thể bị lệch. Đừng dùng chúng làm cơ sở duy nhất cho thứ tự pháp lý hoặc audit bắt buộc.

Ngoài ra, một mảng append-only không giới hạn sẽ tăng RAM và chi phí sao chép khi event lớn. Nếu chỉ cần UI hiển thị 50 event gần nhất, hãy định nghĩa **recent history** với giới hạn; nếu thật sự cần **đủ mọi event**, hãy có storage phù hợp thay vì hy vọng giữ toàn bộ dữ liệu trong bộ nhớ trình duyệt.

### 7.3. Tránh hai đường cập nhật không kiểm soát

Trong thiết kế trên, component **không thể gọi** `eventsSubject.next(...)` hay `historyState.set(...)` vì hai nguồn ghi đều private. Chỉ các phương thức `requestRefresh()` và `requestExport()` có quyền tạo event.

Nếu tách nhiều producer, hãy buộc chúng qua một lệnh `record(...)` hoặc action của Store với hợp đồng thống nhất. Đừng để component A append history, còn component B phát trực tiếp vào Subject mà không ghi history: như vậy log và event live sẽ không nhất quán.

## 8. Component hiển thị history và xử lý sự kiện live

Ví dụ component có một vùng hiển thị lịch sử dựa trên Signal và một vùng thông báo xử lý từng lần refresh.

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { filter } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-activity-panel',
  standalone: true,
  template: `
    <button (click)="journal.requestRefresh()">Làm mới</button>
    <button (click)="journal.requestExport('csv')">Xuất CSV</button>

    <p>Đã ghi: {{ journal.history().length }} sự kiện.</p>

    @for (event of journal.history(); track event.sequence) {
      <p>#{{ event.sequence }}: {{ event.kind }}</p>
    }

    <p>Số lần refresh nhận trực tiếp trong phiên view: {{ liveRefreshCount() }}</p>
  `,
})
export class ActivityPanelComponent {
  readonly journal = inject(ActivityJournal);
  private readonly destroyRef = inject(DestroyRef);

  readonly liveRefreshCount = signal(0);

  constructor() {
    this.journal.events$.pipe(
      filter(event => event.kind === 'refresh-requested'),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(() => {
      this.liveRefreshCount.update(value => value + 1);
    });
  }
}
```

Trong component này:

- `history().length` và `@for` đọc **trạng thái của log**, nên lần render tiếp theo có thể hiển thị toàn bộ các event đã lưu.
- `events$` phát từng event live tới component khi nó đang được subscribe.
- `liveRefreshCount` là **state tổng hợp** từ những event mà component đã thực sự nhận trong vòng đời của nó.
- Khi component bị hủy, `takeUntilDestroyed` dừng subscription live. Root `ActivityJournal` không bị hủy chỉ vì component này rời đi.
- Nếu mở component muộn, `history` có thể gồm các event đã xảy ra trước đó, nhưng `liveRefreshCount` ban đầu bằng 0; đó là hai đại lượng có hợp đồng khác nhau.

Nếu muốn số lần refresh **toàn phiên**, hãy dẫn xuất từ `history()` thay vì đếm chỉ những event nhận live:

```ts
import { computed } from '@angular/core';

// Trong component:
readonly totalRefreshCount = computed(() =>
  this.journal.history().filter(event =>
    event.kind === 'refresh-requested',
  ).length,
);
```

`totalRefreshCount` là phép tính từ state của log, nên giữ đủ các bản ghi mà journal đã append khi service đang tồn tại. Nó không phụ thuộc component có subscribe đúng thời điểm phát event hay không.

## 9. `toObservable`: chuyển Signal sang stream nhưng không biến nó thành event journal

Angular cung cấp `toObservable(signal)` trong `@angular/core/rxjs-interop`. Nó giúp hệ thống RxJS đọc **các phiên bản trạng thái được ổn định** của Signal.

```ts
import { Component, inject, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-selected-shop',
  standalone: true,
  template: '',
})
export class SelectedShopComponent {
  readonly selectedShop = signal('A');

  readonly selectedShop$ = toObservable(this.selectedShop);

  changeFast(): void {
    this.selectedShop.set('B');
    this.selectedShop.set('C');
  }
}
```

Sau `changeFast()`, đọc đồng bộ `selectedShop()` trả `'C'`. Nhưng không được khẳng định `selectedShop$` sẽ phát **cả B rồi C** thành hai notification riêng: `toObservable` sử dụng cơ chế effect/stabilization, và nhiều lần thay đổi đồng bộ có thể được hợp nhất thành giá trị cuối sau khi Signal ổn định.

`toObservable` phù hợp để **kết hợp state hiện tại** với HTTP hoặc các Observable khác, ví dụ chọn cửa hàng mới nhất để gọi API bằng `switchMap`. Nó không phù hợp nếu yêu cầu là ghi lại mọi lần người dùng đã chọn cửa hàng, kể cả chọn lặp lại cùng ID.

### 9.1. `toSignal`: từ luồng emission thành giá trị mới nhất

`toSignal(observable)` tạo một Signal giữ **giá trị gần nhất** mà Observable đã phát; nó không lưu toàn bộ lịch sử.

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context của component/service:
readonly lastEvent = toSignal(this.journal.events$, {
  initialValue: null as ActivityEvent | null,
});
```

Nếu `events$` phát liên tiếp event 10, 11, 12, `lastEvent()` chỉ cho bạn giá trị hiện tại mà Signal đang giữ, không phải một danh sách 10–12. Consumer theo dõi qua `effect` cũng không được dùng như bộ đếm **bảo đảm nhận ba lần**. Event xảy ra trước khi `toSignal` subscribe vào Subject cũng không được phát lại.

Nếu cần chuyển event stream thành **state tổng hợp**, có thể dùng `scan` trước khi gọi `toSignal`:

```ts
import { scan } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Đoạn này nằm trong injection context hợp lệ:
readonly countSinceSubscribed = toSignal(
  this.journal.events$.pipe(
    scan(count => count + 1, 0),
  ),
  { initialValue: 0 },
);
```

`scan` tăng số đếm **cho từng emission mà subscription nhận được**. Dù Signal chỉ hiển thị số đếm cuối sau khi Angular đồng bộ hóa, con số đã tích lũy các event trong phiên lắng nghe. Tuy nhiên, nó vẫn **không đếm được** event phát trước khi subscription bắt đầu.

### 9.2. Những phép chuyển đổi mang tính mất thông tin

| Chuyển đổi | Giữ lại | Có thể bị mất |
| --- | --- | --- |
| `Signal<T>` → `toObservable(signal)` | Trạng thái được ổn định để RxJS tiêu thụ. | Các lần `set` trung gian hoặc lặp cùng giá trị. |
| `Observable<Event>` → `toSignal(events$)` | Event gần nhất mà Signal nhận được. | Lịch sử emission trước đó, event trước lúc subscribe. |
| `Subject<Event>` → `ReplaySubject(n)` | Tối đa n event trong buffer cho subscriber muộn. | Event nằm ngoài buffer, event khi app không hoạt động. |
| `Observable<Event>` → `scan(reducer)` → Signal | State tổng hợp của những event đã nhận. | Nội dung chi tiết nếu reducer chỉ lưu kết quả gộp; event trước subscription. |
| Event → journal append-only | Các event thực sự được ghi vào journal. | Event không đi qua đường ghi; dữ liệu sau khi RAM mất nếu không persist. |

Để “không bỏ lỡ bất kỳ event nào” cần một **hợp đồng ghi nhận** và kiểm thử phù hợp. Chỉ lựa chọn tên operator chưa đủ.

## 10. Từ event sang state bằng reducer thuần

Một kiến trúc phản ứng phổ biến có dạng:

```text
User action / API message
          |
          v
       Event stream
          |
          v
 Reducer / update policy
          |
          v
     State hiện hành
          |
          v
    Signal / selector
          |
          v
     Angular template
```

Ví dụ với giỏ hàng, hai event thêm cùng một mặt hàng là hai lần thao tác riêng:

```ts
type CartEvent =
  | Readonly<{ type: 'item-added'; sku: string }>
  | Readonly<{ type: 'item-removed'; sku: string }>;

type CartState = Readonly<Record<string, number>>;

function reduceCart(
  current: CartState,
  event: CartEvent,
): CartState {
  const oldQuantity = current[event.sku] ?? 0;

  if (event.type === 'item-added') {
    return {
      ...current,
      [event.sku]: oldQuantity + 1,
    };
  }

  if (oldQuantity === 0) return current;

  return {
    ...current,
    [event.sku]: oldQuantity - 1,
  };
}
```

Có thể dùng cả hai event để tính ra state:

```ts
import { Subject, scan, startWith } from 'rxjs';

const cartEvents$ = new Subject<CartEvent>();

const cartState$ = cartEvents$.pipe(
  scan(reduceCart, {} as CartState),
  startWith({} as CartState),
);

const subscription = cartState$.subscribe(console.log);

cartEvents$.next({ type: 'item-added', sku: 'P01' });
cartEvents$.next({ type: 'item-added', sku: 'P01' });

// State cuối có P01: 2.
subscription.unsubscribe();
```

Ở đây:

- Có **hai event** `item-added`, dù payload giống hệt.
- Reducer chạy cho mỗi event **được subscriber hiện hành nhận** và biến thành state mới với số lượng tăng.
- State hiện hành chỉ cần giữ số lượng `P01 = 2`, không bắt buộc giữ danh sách hai event.
- Nếu `cartEvents$` là Subject và không có subscription ở thời điểm event phát, phép tính trong `scan` sẽ không nhận được event cũ. Đối với state nghiệp vụ cần tồn tại độc lập UI, hãy đặt owner và cơ chế lưu state rõ ràng thay vì coi một pipeline cold không có subscriber là Store vĩnh viễn.

### 10.1. Event có thể cùng nội dung nhưng khác danh tính

Nếu cần idempotency hoặc audit, event nên có `eventId`/sequence được cấp bởi nguồn có thẩm quyền, thay vì chỉ dựa vào `type` và payload. Hai cú click cùng nội dung không tự động là một event trùng cần xóa: chúng có thể là hai hành động hợp lệ.

Ngược lại, một request gửi lại do mạng có thể mang **cùng eventId** và phải được backend khử trùng lặp để tránh ghi hai lần. Phân biệt **hai hành động thật** và **cùng một hành động được truyền lại** là vấn đề nghiệp vụ, không thể giải quyết chỉ bằng `distinctUntilChanged()`.

## 11. Xử lý mỗi event bất đồng bộ: chọn flattening operator theo hợp đồng

Ngay cả khi đã **ghi nhận đủ event**, ứng dụng có thể không cần thực hiện một HTTP cho từng event. Cần tách hai chính sách:

1. **Recording policy:** event nào cần ghi lại trước khi xử lý?
2. **Execution policy:** với mỗi event, có cần chạy tác vụ? Nếu tác vụ trước chưa xong thì bỏ, hủy, xếp hàng hay chạy song song?

| Operator | Event thứ hai đến khi inner HTTP đầu còn chờ | Khi nào phù hợp? |
| --- | --- | --- |
| `concatMap` | Xếp hàng và thực hiện sau HTTP đầu, nếu subscription còn sống và không có lỗi đầu cuối chưa xử lý. | Mọi lệnh cần thực hiện đủ, theo thứ tự; phải quản lý hàng chờ. |
| `mergeMap` | Có thể chạy thêm HTTP song song. | Các tác vụ độc lập, kết quả có thể đến khác thứ tự; cân nhắc giới hạn concurrency. |
| `switchMap` | Unsubscribe HTTP trước và bắt đầu HTTP mới. | Truy vấn chỉ cần kết quả mới nhất, ví dụ search hoặc chọn ID mới. |
| `exhaustMap` | Bỏ qua event mới khi HTTP đầu còn chạy. | Nút refresh cần chặn request chồng, chấp nhận bỏ thao tác dư. |

Ví dụ nút **Làm mới** có thể ghi đủ số lần bấm trong journal nhưng dùng `exhaustMap` để tránh request chồng:

```ts
import { exhaustMap, filter } from 'rxjs';

const refreshResults$ = journal.events$.pipe(
  filter(event => event.kind === 'refresh-requested'),
  exhaustMap(() => api.loadCurrentData()),
);
```

`journal` và `api` là các instance đã được cấp trong phạm vi ví dụ. Khi người dùng bấm ba lần trong lúc HTTP đang chạy, journal có ba bản ghi nhưng `refreshResults$` có thể chỉ khởi động **một request**. Đây là hành vi có chủ đích nếu refresh dư được phép bỏ.

Nếu yêu cầu “mọi lần gửi lệnh phải thực hiện đủ”, cân nhắc `concatMap` với xử lý lỗi trong từng inner request, quản lý số lượng hàng chờ và nguồn sở hữu lâu đủ để xử lý hết. Không dùng `switchMap` cho lệnh thanh toán rồi coi việc hủy subscription là đã rollback transaction trên backend.

### 11.1. Vòng đời subscription vẫn quyết định có mất công việc không

`concatMap` không biến Subject thành hàng đợi bền vững:

- Event phát khi không có subscriber vào pipeline có thể bị bỏ qua.
- Consumer unsubscribe sẽ hủy inner đang hoạt động và những việc còn trong queue thuộc subscription đó.
- Nếu inner phát lỗi chưa được xử lý, output có thể kết thúc, không xử lý event tiếp theo.
- Reload hoặc crash làm mất dữ liệu RAM.

Vì vậy, nếu nghiệp vụ yêu cầu **mọi event phải được xử lý**, nơi sở hữu tác vụ phải tồn tại phù hợp (feature service, backend queue, worker có lưu trữ) và có cơ chế retry/xác nhận, không chỉ đổi `switchMap` thành `concatMap`.

## 12. Sự kiện cần lưu đủ và bền vững: từ journal RAM sang backend

Có hai mức yêu cầu thường bị trộn lẫn:

- **Quan sát đủ trong phiên UI:** dùng một owner tạo event, append vào danh sách state và phát event live; có thể kiểm tra số lượng, thứ tự khi app còn hoạt động.
- **Lưu đủ cho mục đích audit/khôi phục:** cần store bền vững, ID sự kiện, xử lý lỗi ghi, retry/idempotency và quy tắc xác nhận khi nào việc ghi thực sự hoàn tất.

Một chuỗi đáng tin cậy hơn cho thao tác bắt buộc phải ghi có thể là:

```text
Nhận command từ UI
  -> Tạo eventId duy nhất và payload hợp lệ
  -> Ghi vào durable store hoặc gửi cho backend nhận ghi
  -> Nhận xác nhận / đối chiếu trạng thái khi mạng lỗi
  -> Phát state mới cho giao diện
  -> Nếu phát live event, chỉ rõ nó là "accepted", "persisted" hay "processed"
```

**Không khẳng định** một event đã được lưu bền vững chỉ vì `Subject.next(event)` trả về, hoặc `signal.update(...)` chạy xong. Chúng cập nhật bộ nhớ và thông báo consumer; không chứng minh database đã ghi thành công.

Nếu backend đã nhận request nhưng client mất kết nối trước khi đọc response, trạng thái kết quả có thể **không rõ**. Retry mù có thể tạo bản ghi trùng nếu API không hỗ trợ idempotency. Một thiết kế audit đúng cần khóa idempotency, cơ chế đối soát và chiến lược xử lý at-least-once/exactly-once theo năng lực hệ thống.

### 12.1. Khả năng khôi phục và thứ tự

Sequence trong service Angular chỉ duy nhất **trong phiên của instance**. Nếu có hai tab hoặc nhiều thiết bị, thứ tự toàn cục phải được xác định tại nơi phối hợp, thường là backend. Timestamp từ client không phải thước đo đáng tin cậy cho thứ tự pháp lý khi đồng hồ sai.

Nếu các event nghiệp vụ có payload lớn, không lưu vô hạn trong một Signal array của root service. Có thể giữ 20–100 event mới nhất để render UI và truy vấn journal bền vững từ server khi người dùng mở màn hình lịch sử.

### 12.2. Phân biệt notification, event nghiệp vụ và outcome

Ví dụ thao tác xuất báo cáo có thể có chuỗi:

```text
ExportRequested (người dùng bấm)
ExportAccepted  (server nhận lệnh)
ExportFinished  (server tạo file xong)
ExportFailed    (server thất bại)
```

Đây là **bốn loại sự kiện khác nhau**. Không dùng một Signal `'exporting'` để khẳng định cả bốn đã xảy ra. State có thể là `idle / exporting / ready / error` được dẫn xuất từ chuỗi event, còn log lưu cụ thể những bước cần truy vết.

## 13. NgRx: action là thông điệp, selector là state

Trong NgRx, component thường **dispatch action** để mô tả điều đã xảy ra hoặc yêu cầu cần xử lý. Reducer cập nhật state, selector đọc giá trị hiện tại, Effect xử lý nghiệp vụ bất đồng bộ.

```ts
import { createAction, createReducer, createSelector, on, props } from '@ngrx/store';

export const refreshRequested = createAction(
  '[Catalog] Refresh Requested',
);

export const refreshSucceeded = createAction(
  '[Catalog API] Refresh Succeeded',
  props<{ count: number }>(),
);

interface CatalogState {
  readonly loading: boolean;
  readonly count: number;
  readonly requestsSeen: number;
}

const initialState: CatalogState = {
  loading: false,
  count: 0,
  requestsSeen: 0,
};

export const catalogReducer = createReducer(
  initialState,
  on(refreshRequested, state => ({
    ...state,
    loading: true,
    requestsSeen: state.requestsSeen + 1,
  })),
  on(refreshSucceeded, (state, { count }) => ({
    ...state,
    loading: false,
    count,
  })),
);
```

Ba lần dispatch `refreshRequested()` tạo ba action occurrence. Reducer có thể tăng `requestsSeen` lên ba, dù `loading` vẫn `true`. Selector `selectLoading` chỉ phản ánh giá trị loading hiện tại, không phải kênh nhận đủ ba action.

### 13.1. Effect xử lý action không đồng nghĩa action log bền vững

`Actions` trong NgRx là luồng action mà Effect đăng ký và xử lý theo vòng đời runtime của nó. Nó hữu ích cho orchestration, nhưng **không phải cơ sở dữ liệu audit được lưu qua restart**. NgRx DevTools có lịch sử debug tùy cấu hình, không nên coi nó là durable business event store.

```ts
// Ví dụ khung Effect: service và action API do feature định nghĩa.
readonly refresh$ = createEffect(() => this.actions$.pipe(
  ofType(refreshRequested),
  exhaustMap(() => this.api.loadCatalog().pipe(
    map(result => refreshSucceeded({ count: result.length })),
    catchError(() => of(refreshFailed())),
  )),
));
```

Ngữ nghĩa: mọi `refreshRequested` đều có thể được reducer xử lý để cập nhật `requestsSeen`, nhưng Effect dùng `exhaustMap` nên một số event đến khi HTTP đang chạy **không tạo HTTP mới**. Đây là cách tách **ghi nhận hành động** và **chính sách thực hiện**. Ví dụ giả định `refreshFailed`, `this.actions$`, `this.api` và các operator đã được import/khai báo ở feature.

Nếu cần xử lý mọi command với bảo đảm nghiêm ngặt, cần thêm queue/persistence phù hợp ngoài NgRx Store và Effect.

## 14. Vòng đời và owner: component, root service hay feature?

| Chủ sở hữu | Hợp đồng thông dụng | Điều cần kiểm tra |
| --- | --- | --- |
| Component | Event click live và state chỉ có ý nghĩa khi view tồn tại. | Subscription dừng khi component bị destroy; không hứa giữ event sau khi đóng. |
| Service root | State hoặc journal trong phiên ứng dụng; nhiều component có thể dùng chung. | Reset khi logout/đổi user; giới hạn bộ nhớ; Subject không tự dọn vì không có consumer. |
| Feature service / component-scoped facade | Event và state của một workspace/editor/phiên thao tác. | Mỗi host có đúng instance riêng; không ghi chồng event giữa editor A/B. |
| NgRx Store/Effect | State feature, xử lý action, selector hiện tại. | Action có cần persistence không; Effect có vòng đời thích hợp không. |
| Backend durable journal | Log cần tồn tại qua crash/restart và được nhiều client đọc lại. | EventId, idempotency, authorization, ordering, retry và đối soát. |

### 14.1. Cleanup live event trong Angular

Nếu subscribe thủ công để gọi side effect từ event stream, dùng `DestroyRef`:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Trong component/service có injection context:
private readonly destroyRef = inject(DestroyRef);

startListening(): void {
  this.journal.events$.pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(event => this.handle(event));
}
```

Đoạn này là khung thành viên của class đã có `journal` và `handle`. Chỉ gọi `startListening()` một lần cho mỗi phiên nếu không muốn tạo nhiều subscription. `takeUntilDestroyed` hủy subscription khi context tương ứng bị hủy, **không tự ghi lại event** phát khi context không hoạt động.

Nếu pipeline có `switchMap` tạo inner HTTP, đặt cleanup **sau operator tạo inner** khi muốn hủy toàn cây; đặt nó trước `switchMap` có thể chỉ làm outer complete mà không hủy inner chưa kết thúc. Với template chỉ render Observable, ưu tiên `AsyncPipe`; với Signal bridge, `toSignal` mặc định cleanup theo injection context nơi nó được tạo.

### 14.2. Đồng bộ và bất đồng bộ không phải hai loại state khác nhau

Signals rất phù hợp để biểu diễn snapshot đồng bộ của state do HTTP hoặc WebSocket cuối cùng cập nhật. RxJS phù hợp để điều phối sự kiện theo thời gian và request. NgRx phù hợp khi trạng thái/phạm vi action lớn cần quy tắc có cấu trúc.

Sự phân chia không nên là “mọi HTTP thì RxJS, mọi thứ đồng bộ thì Signal”. Tốt hơn là dựa vào **ngữ nghĩa**:

- Chỉ cần giá trị hiện tại hoặc dẫn xuất hiện tại: Signal/selector.
- Cần lần phát, thứ tự hoặc policy cho từng message: Observable event stream.
- Cần replay hoặc lịch sử: log/buffer theo hợp đồng.
- Cần bảo đảm ghi và khôi phục: storage bền vững.

## 15. Kiểm thử: đừng chỉ nhìn state cuối

Một bài test chỉ kiểm tra `status() === 'loading'` sau ba lần bấm sẽ không phát hiện việc ba event đã bị mất thông tin. Cần test riêng **số event**, **thứ tự**, **lịch sử** và **vòng đời subscriber**.

### 15.1. Ba event giống nhau vẫn được ghi đủ ba lần

```ts
import { ActivityJournal, ActivityEvent } from './activity-journal';

describe('ActivityJournal', () => {
  it('ghi mọi lần refresh dù payload cùng loại', () => {
    const journal = new ActivityJournal();
    const live: ActivityEvent[] = [];

    const sub = journal.events$.subscribe(event => live.push(event));

    journal.requestRefresh();
    journal.requestRefresh();
    journal.requestRefresh();

    expect(live.length).toBe(3);
    expect(journal.history().length).toBe(3);
    expect(journal.history().map(e => e.sequence)).toEqual([1, 2, 3]);
    expect(journal.history().map(e => e.kind)).toEqual([
      'refresh-requested',
      'refresh-requested',
      'refresh-requested',
    ]);

    sub.unsubscribe();
  });
});
```

Ví dụ giả định service `ActivityJournal` được đặt trong file tương ứng. Vì service không inject phụ thuộc nào, có thể khởi tạo trực tiếp bằng `new` trong unit test; khi thêm dependency, dùng `TestBed` hoặc fake provider.

### 15.2. Late subscriber của Subject không nhận replay, nhưng history vẫn còn

```ts
it('subscriber mới không nhận event cũ của Subject', () => {
  const journal = new ActivityJournal();

  journal.requestRefresh();
  journal.requestRefresh();

  const late: ActivityEvent[] = [];
  const sub = journal.events$.subscribe(event => late.push(event));

  expect(late.length).toBe(0);
  expect(journal.history().map(e => e.sequence)).toEqual([1, 2]);

  journal.requestExport('json');

  expect(late.map(e => e.sequence)).toEqual([3]);
  expect(journal.history().map(e => e.sequence)).toEqual([1, 2, 3]);

  sub.unsubscribe();
});
```

Test này kiểm chứng sự khác nhau giữa **live stream** và **journal state** mà không cần đoán thời điểm effect của Angular sẽ chạy.

### 15.3. Snapshot cũ không bị mutate khi append

```ts
it('append bất biến, không sửa snapshot trước', () => {
  const journal = new ActivityJournal();

  journal.requestRefresh();
  const firstSnapshot = journal.history();

  journal.requestExport('csv');
  const nextSnapshot = journal.history();

  expect(firstSnapshot.length).toBe(1);
  expect(nextSnapshot.length).toBe(2);
  expect(nextSnapshot).not.toBe(firstSnapshot);

  expect(firstSnapshot[0].sequence).toBe(1);
  expect(nextSnapshot[1].sequence).toBe(2);
});
```

Mảng cũ vẫn giữ một phần tử vì `update(entries => [...entries, event])` tạo mảng mới. Để bảo vệ dữ liệu dùng chung, các object event được gán kiểu readonly và consumer không nên mutate chúng. `asReadonly()` giới hạn quyền gọi `set/update` ở compile time, nhưng không tự đóng băng sâu payload runtime.

### 15.4. Test vòng đời subscriber của Angular component

```ts
import { TestBed } from '@angular/core/testing';
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  template: '',
})
class EventListenerTestComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly journal = inject(ActivityJournal);

  received = 0;

  constructor() {
    this.journal.events$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(() => { this.received++; });
  }
}

it('ngừng nhận event khi component bị destroy', () => {
  TestBed.configureTestingModule({
    imports: [EventListenerTestComponent],
    providers: [ActivityJournal],
  });

  const journal = TestBed.inject(ActivityJournal);
  const fixture = TestBed.createComponent(EventListenerTestComponent);

  journal.requestRefresh();
  expect(fixture.componentInstance.received).toBe(1);

  fixture.destroy();
  journal.requestRefresh();

  expect(fixture.componentInstance.received).toBe(1);
  expect(journal.history().length).toBe(2);
});
```

Sau khi view bị hủy, consumer không còn nhận live event; root/test-injector service vẫn ghi bản ghi thứ hai vào history. Đây là behavior đúng khi log thuộc owner có vòng đời rộng hơn component.

### 15.5. Ma trận test nên có

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Ba lần `set('loading')` vào Signal state | Giá trị hiện hành là `loading`; **không** coi đây là ba event đã lưu. |
| Ba lần `Subject.next` với payload giống nhau | Subscriber đang nghe nhận ba notification. |
| Event trước lúc subscriber đăng ký | Subject không replay; journal vẫn giữ nếu owner đã ghi. |
| `ReplaySubject(2)` sau ba event | Late subscriber nhận hai event cuối, không phải toàn bộ lịch sử. |
| Hai event được append cùng tick JavaScript | `history()` giữ hai record, dù template/effect có thể render một lần sau đó. |
| `toObservable(signal)` sau nhiều `set` đồng bộ | Không viết test kỳ vọng bắt buộc mọi giá trị trung gian được emit. |
| `toSignal(event$)` | Chỉ giữ latest state, không biến output thành danh sách event. |
| Tắt/đóng component | Subscription live ngừng; root journal chỉ dừng nếu chính root owner bị dọn. |
| `exhaustMap` xử lý ba refresh khi request đang chạy | Journal có thể ghi ba event nhưng chỉ một HTTP được thực thi. |
| Phải ghi bền vững | Test thất bại ghi/retry/idempotency và đọc lại sau restart ở tầng storage. |

## 16. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `signal('toast')` rồi `set('toast')` hai lần để hiển thị hai thông báo | Các lần lặp không được xử lý như hai event độc lập. | Subject/output event hoặc queue thông báo có ID riêng. |
| Dùng `effect` làm nơi đếm mọi `set` | Lịch chạy effect và equality có thể gộp thay đổi. | Đếm lúc nhận event hoặc reducer xử lý event, không đếm callback effect. |
| Dùng `signal(lastEvent)` rồi gọi đó là event log | Chỉ còn event cuối. | Append tất cả event vào log state hoặc durable storage. |
| Dùng `Subject` cho sự kiện cần đọc lại sau khi subscribe | Event phát trước subscription mất. | Replay có giới hạn hoặc event log được lưu. |
| Dùng `ReplaySubject(1)` rồi hứa lưu mọi sự kiện | Event cũ bị đẩy khỏi buffer. | Định nghĩa retention phù hợp hoặc storage bền vững. |
| Dùng `BehaviorSubject` để tái dựng lịch sử action | Chỉ có giá trị hiện tại cho subscriber mới. | Action/event stream và journal theo mục đích. |
| Dùng `toObservable(signal)` rồi kỳ vọng mỗi `set` thành một event | Các thay đổi đồng bộ có thể được gộp khi Signal ổn định. | Tạo event tại thời điểm action thật sự xảy ra. |
| Dùng `toSignal(events$)` cho luồng phải xử lý mọi occurrence | Signal chỉ giữ snapshot mới nhất. | Subscribe event stream ở owner phù hợp hoặc dùng `scan` để tổng hợp. |
| Dùng `distinctUntilChanged()` trên event cần giữ mọi lần lặp | Loại bỏ event hợp lệ có payload giống event trước. | Chỉ dedupe khi nghiệp vụ coi chúng thực sự trùng, có eventId hợp lệ. |
| Dùng `switchMap` cho lệnh phải xử lý đủ mọi sự kiện | Request cũ bị hủy subscription. | Queue/`concatMap` và owner bền vững nếu yêu cầu thực hiện đủ. |
| Coi `Subject.next` là xác nhận đã lưu vào database | Có thể mất log khi reload/crash. | Persist và nhận acknowledgment thật từ storage/backend. |
| Giữ mọi event vô hạn trong Signal array root | RAM tăng và sao chép mảng tốn kém. | Giới hạn recent UI state, lưu journal bền vững ở nơi thích hợp. |
| Một số component append history, số khác chỉ `next` vào Subject | History và live stream lệch nhau. | Mọi event đi qua một command/recording API thống nhất. |
| Lưu log nhạy cảm root mà không reset khi đổi user | Rủi ro hiển thị dữ liệu từ phiên cũ. | Phân vùng và làm sạch dữ liệu theo user/tenant, backend kiểm tra quyền. |

## 17. Bài thực hành: nút làm mới, xuất báo cáo và nhật ký phiên

Một dashboard Angular cho phép người dùng bấm **Làm mới dữ liệu** hoặc **Xuất CSV**. Backend có thể mất nhiều giây để tạo dữ liệu. Nhà quản trị muốn nhìn lại **mọi lần người dùng yêu cầu thao tác trong phiên**, kể cả khi hai lần bấm liên tiếp có cùng loại và màn hình lịch sử chỉ mở sau đó.

### Dữ kiện tình huống

| Thời điểm tương đối | Sự kiện | State tải hiện hành |
| --- | --- | --- |
| `t = 0ms` | Bấm refresh lần 1. | `loading` |
| `t = 30ms` | Bấm refresh lần 2 trong khi request đầu chưa hoàn tất. | Vẫn `loading` |
| `t = 60ms` | Bấm refresh lần 3 trong khi request đầu chưa hoàn tất. | Vẫn `loading` |
| `t = 100ms` | Bấm export CSV lần 1. | `loading` của refresh có thể vẫn giữ |
| `t = 150ms` | Mở bảng lịch sử. | Bảng phải hiển thị đủ các thao tác từ `t = 0ms` |
| `t = 200ms` | HTTP refresh hoàn tất. | `ready` |

Các mốc chỉ minh họa thứ tự sự kiện; không hàm ý đồng hồ client là nguồn đáng tin cậy cho audit pháp lý.

**Yêu cầu thực hành:**

1. Đếm số event đã xảy ra từ `t=0` đến `t=150ms` và số loại event khác nhau. Nêu vì sao chỉ dùng `signal<'loading' | 'ready'>` không thể suy ra kết quả.
2. Thiết kế `ActivityEvent` có `eventId/sequence`, `kind` và thời điểm; chỉ rõ event nào thuộc refresh và event nào thuộc export.
3. Tạo một Angular service có **Signal giữ lịch sử các event của phiên**, Subject phát event live, và API ghi duy nhất để không bỏ sót event khi chưa có subscriber.
4. Dùng `@for` và `track event.sequence` để render bảng lịch sử sau khi nó mở ở `t=150ms`. So sánh với một component chỉ subscribe `events$` tại thời điểm đó.
5. Chọn `exhaustMap` hoặc `concatMap` cho ba lần refresh theo hai đặc tả khác nhau: “được bỏ lần bấm dư” và “phải thực hiện đủ mỗi lần”. Giải thích vì sao số HTTP không nhất thiết bằng số event ghi được.
6. Viết unit test cho hai event refresh giống nhau, late subscriber, append bất biến và hủy subscription khi component rời đi.
7. Nếu yêu cầu mở lại ứng dụng ngày hôm sau vẫn thấy lịch sử, bổ sung kiến trúc lưu trữ bền vững, mã idempotency và chính sách phục hồi. Nêu giới hạn của Signal/Subject trong RAM.

### Gợi ý tự đối chiếu

Đến `t=150ms` có **4 event**: ba `refresh-requested` và một `export-requested`, gồm **2 loại event**. State refresh có thể vẫn chỉ là `loading`. Một `Subject` được subscribe lần đầu ở `t=150ms` không tự replay bốn event, nhưng Signal history đã được append trước đó có thể hiển thị đủ bốn record trong phiên.

Với yêu cầu “chỉ cần refresh dữ liệu mới nhất/không chồng request”, `exhaustMap` có thể bỏ hai trigger refresh trong khi request đầu đang chạy; journal vẫn có đủ ba sự kiện người dùng đã yêu cầu. Với “phải xử lý đủ ba lệnh”, `concatMap` có thể xếp hàng nhưng **không bảo đảm bền vững nếu consumer unsubscribe hoặc ứng dụng crash**. Muốn khôi phục sau reload cần backend/database/event log với cơ chế ghi nhận và đối soát rõ ràng.

## 18. Checklist khi review Signal và event

- [ ] Đã đặt câu hỏi: “đây là giá trị hiện tại hay một lần sự kiện xảy ra?”
- [ ] Signal dùng để biểu diễn state hiện tại, không coi mỗi `set` là một event đã được lưu.
- [ ] `computed`/`effect` được dùng để dẫn xuất/phản ứng với state, không làm event journal bằng số lần effect chạy.
- [ ] Event lặp cùng payload không bị dedupe vô tình khi nghiệp vụ yêu cầu ghi từng lần.
- [ ] Nếu dùng Subject, đã nêu rõ chỉ subscriber đang hoạt động mới nhận live event.
- [ ] Nếu cần replay, đã xác định buffer size và điều kiện mất dữ liệu cũ.
- [ ] Nếu cần lịch sử, có một đường append thống nhất, ID/sequence và policy retention.
- [ ] Nếu cần bảo đảm ghi qua restart, có storage bền vững, retry/acknowledgment/idempotency.
- [ ] `toObservable`/`toSignal` không được xem là phép chuyển đổi bảo toàn mọi emission.
- [ ] Khi event kích hoạt HTTP, đã chọn chính sách `concatMap`/`switchMap`/`exhaustMap` theo nghiệp vụ.
- [ ] Consumer live có cleanup bằng `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` phù hợp.
- [ ] State hoặc journal chia sẻ có owner và ranh giới user/tenant rõ ràng.
- [ ] Test kiểm tra **các event occurrence** và lịch sử, không chỉ state cuối cùng.

**Ghi nhớ:** Một Signal biểu diễn **điều đang đúng ở thời điểm hiện tại**. Một event biểu diễn **điều đã xảy ra trong một lần cụ thể**. Nếu muốn không bỏ sót mỗi lần xảy ra, hãy **ghi nhận tại điểm phát sinh** vào một journal có hợp đồng rõ ràng, và nếu cần bảo đảm bền vững thì persist ở tầng lưu trữ phù hợp. RxJS giúp chuyển và điều phối các event theo thời gian; Signals và NgRx selectors giúp biểu diễn state dẫn xuất; không nên yêu cầu một Signal `lastEvent` làm thay nhiệm vụ của event log.
