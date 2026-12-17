# Phân biệt chuỗi thay đổi state với yêu cầu giữ mọi event

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular kết hợp **Signals, RxJS và NgRx** để biểu diễn trạng thái, tiếp nhận sự kiện, xử lý dữ liệu đồng bộ/bất đồng bộ, hủy công việc cũ và kiểm thử các chuyển đổi trạng thái. Một lỗi kiến trúc dễ gặp là xem **mọi thay đổi của một Signal** tương đương **một sự kiện nghiệp vụ cần được xử lý**. Ví dụ, ứng dụng dùng `toObservable(count)` để gửi một sự kiện analytics cho *mỗi* lần người dùng nhấn nút. Nếu người dùng nhấn nhiều lần trong cùng một chu kỳ ổn định của Angular, số sự kiện nhận được có thể **ít hơn** số lần cập nhật `count`.

Bài này thuộc chương **Signals và RxJS**. Mục tiêu là tách hai loại dữ liệu: **state** trả lời “giá trị hiện tại là gì?” và **event** trả lời “đã xảy ra những gì, theo thứ tự nào?”. Sau đó, bạn sẽ biết khi nào nên dùng `signal`/`computed`, khi nào dùng `Subject` hoặc luồng action, khi nào `toObservable`/`toSignal` là đúng, và vì sao một luồng nhận đủ sự kiện trong bộ nhớ vẫn chưa bảo đảm lưu được từng sự kiện lên server.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **state snapshot**, **chuỗi giá trị trạng thái có thể quan sát**, **sự kiện/command** và **nhật ký sự kiện bền vững**.
2. Giải thích vì sao nhiều lần `signal.set()`/`update()` liên tiếp có thể chỉ tạo **một giá trị ổn định** khi đi qua `toObservable`, và vì sao `effect` không phải callback cho mọi lần ghi.
3. Chọn `Subject`, `BehaviorSubject`, `ReplaySubject` hoặc NgRx actions theo nhu cầu nhận giá trị hiện tại, replay hay giữ mọi sự kiện.
4. Thiết kế luồng trong Angular vừa giữ state hiện tại bằng Signal, vừa phát đủ sự kiện riêng cho consumer đang đăng ký.
5. Phân biệt chính sách `concatMap`/`mergeMap`/`switchMap`/`exhaustMap` khi yêu cầu xử lý **mọi event** hay **chỉ việc mới nhất**.
6. Xác định giới hạn của subscription, bộ nhớ, hủy HTTP và queue: “đã `next` thành công” **không phải** “đã được backend xác nhận”.
7. Viết unit test chứng minh số event được phát và snapshot state được ổn định theo các cơ chế khác nhau.

## 2. State và event không mang cùng hợp đồng

Hãy hình dung người dùng bấm nút “Thêm sản phẩm” ba lần:

```text
Ý định (event):      click#1   click#2   click#3
                         │        │        │
State sau sự kiện:       1  ────> 2  ────> 3
                                     │
                    Angular có thể quan sát state ổn định = 3

Nếu UI chỉ cần hiện "Số lượng: 3"        → cần state mới nhất.
Nếu kho phải ghi nhận đủ ba lệnh thêm     → cần đủ ba event.
```

Hai câu hỏi khác nhau:

| Câu hỏi | State | Event |
| --- | --- | --- |
| Dữ liệu mô tả điều gì? | Một **giá trị hiện tại** của hệ thống. | Một **việc đã xảy ra** tại một thời điểm. |
| Đọc đi đọc lại có ý nghĩa gì? | Nhận cùng snapshot nếu chưa thay đổi. | Không tạo lại event đã xảy ra. |
| Có cần từng bước trung gian không? | Thường **không**; màn hình chỉ cần kết quả cuối. | Có thể **cần**, nhất là đơn hàng, audit hoặc telemetry. |
| Consumer đến muộn cần gì? | Thường cần snapshot hiện tại. | Tùy nghiệp vụ: có thể không cần lịch sử, cần replay ngắn hoặc cần event log bền vững. |
| Công cụ thường dùng | `signal`, `computed`, selector Store. | `Subject`, command/action stream, queue/event log. |

**State không hẳn là mutable object; event không hẳn là HTTP request.** Đây là những vai trò dữ liệu. Một hệ thống có thể nhận sự kiện, áp dụng reducer thuần để tạo state mới, sau đó dùng state cho giao diện và dùng event cho phần nghiệp vụ khác.

### 2.1. “Chuỗi giá trị state” vẫn không phải “nhật ký mọi event”

Một Observable có thể phát **các snapshot state** theo thời gian, ví dụ `BehaviorSubject<number>` phát `0, 1, 2, 3`. Dù hiện tại nó chuyển được bốn giá trị, ý nghĩa của chúng vẫn là trạng thái sau cập nhật. Một event stream có thể mang `{ id, type, occurredAt, payload }` và bảo toàn danh tính, thứ tự, lý do của mỗi thao tác.

Nếu state chỉ lưu số lượng cuối cùng bằng `3`, ta **không thể suy ra chính xác** nó đến từ ba lần tăng, một lần đặt bằng 3 hay các thao tác tăng/giảm hỗn hợp. Khi cần audit hoặc thanh toán, phải giữ thông tin event ngay tại **ranh giới phát sinh hành động**.

## 3. Signal lưu giá trị hiện tại, không phải bộ đếm mọi event

```ts
import { signal } from '@angular/core';

const quantity = signal(0);

quantity.set(1);
quantity.set(2);
quantity.set(3);

console.log(quantity()); // 3: chỉ là giá trị hiện tại.
```

`signal` có thể được đọc đồng bộ bằng `()`. `set` và `update` thay đổi giá trị mà Signal giữ. Khi Angular chạy `computed` hoặc render template, framework quan tâm **dependency và giá trị có ý nghĩa ở thời điểm tính/render**, không tạo một queue bắt buộc phát từng lệnh ghi xuống mọi consumer.

Ngay cả khi nhiều lần ghi xảy ra:

```ts
const clicks = signal(0);

function clickThreeTimesSynchronously(): void {
  clicks.update(n => n + 1);
  clicks.update(n => n + 1);
  clicks.update(n => n + 1);
}

clickThreeTimesSynchronously();
console.log(clicks()); // 3.
```

Điều này **không** chứng minh một subscriber RxJS sẽ nhận đủ ba số `1, 2, 3` nếu subscriber nhận dữ liệu qua `toObservable(clicks)`. Để hiểu vì sao, cần xem cơ chế bridge giữa Signals và RxJS.

### 3.1. `computed` và `effect` cũng không là event log

```ts
import { computed, effect, signal } from '@angular/core';

// Minh họa trong component/service được Angular tạo.
const count = signal(0);
const double = computed(() => count() * 2);

effect(() => {
  console.log('Giá trị quan sát:', count());
});
```

`computed` **lazy và memoized**: callback chỉ tính khi giá trị được cần đọc và phụ thuộc bị invalidated. `effect` chạy theo cơ chế scheduling/stabilization của Angular; nó **không phải callback đồng bộ cho mỗi `set()`**. Nếu cần gửi ba lần analytics cho ba lần click, đừng dùng `effect(() => log(count()))` làm nguồn sự kiện.

Ví dụ `effect` phải được **tạo trong injection context** phù hợp, như constructor/field initializer của component do Angular tạo, hoặc cung cấp `Injector` tường minh. Hãy xem việc effect chạy lại như cơ chế **đồng bộ side effect theo state**, không phải một nhật ký thao tác không được bỏ sót.

## 4. `toObservable(signal)` phản ánh state đã ổn định

`toObservable` thuộc `@angular/core/rxjs-interop`. Nó kết nối Signal với một Observable bằng cách dùng cơ chế theo dõi Signal và phát giá trị thông qua một nguồn replay bên trong. Có hai chi tiết phải nhớ:

1. **Giá trị ban đầu** có thể được gửi **đồng bộ cho subscriber** nếu nguồn replay nội bộ đã có sẵn giá trị tại thời điểm subscribe.
2. **Các lần thay đổi tiếp theo** được phát theo cơ chế **effect/stabilization** của Angular. Nhiều `set`/`update` đồng bộ trước khi Angular ổn định **có thể chỉ phát giá trị cuối cùng**.

Vì vậy `toObservable` là cầu nối phù hợp cho **trạng thái đang biến đổi**, không phải cơ chế bảo toàn tất cả thao tác ghi Signal.

### 4.1. Ví dụ một loạt cập nhật trong cùng lượt đồng bộ

```ts
import { Component, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-state-bridge-demo',
  standalone: true,
  template: `
    <button type="button" (click)="updateThreeTimes()">Cập nhật</button>
    <p>Hiện tại: {{ value() }}</p>
  `
})
export class StateBridgeDemoComponent {
  readonly value = signal(0);

  constructor() {
    // Constructor có injection context cho toObservable/takeUntilDestroyed.
    toObservable(this.value).pipe(
      takeUntilDestroyed()
    ).subscribe(v => console.log('State quan sát:', v));
  }

  updateThreeTimes(): void {
    this.value.set(1);
    this.value.set(2);
    this.value.set(3);
    console.log('State đọc trực tiếp:', this.value()); // 3.
    // Sau khi Angular ổn định, có thể nhận 3 mà không nhận 1 và 2.
  }
}
```

Không nên cố “đếm event” bằng số dòng log từ `values$`. Giá trị `0` ban đầu có thể xuất hiện trước hoặc sau lời gọi `subscribe` tùy thời điểm Signal/bridge đã được đồng bộ; chi tiết scheduling này không thay đổi nguyên tắc: **không có bảo đảm phát từng lần `set`**.

### 4.2. Vì sao Angular có thể gộp các cập nhật?

```text
JavaScript cùng một lượt:
  state.set(1)
  state.set(2)
  state.set(3)
  └───────────────> state hiện tại = 3

Angular effect / stabilization:
  Đọc giá trị state hiện hành: 3
  Phát notification: 3

Không có hợp đồng:
  state.set(1) ──> notification(1)
  state.set(2) ──> notification(2)
  state.set(3) ──> notification(3)
```

Cách tối ưu này thường **đúng cho UI**. Khi một form field đổi vài lần trong cùng một lượt xử lý, render trạng thái ổn định cuối giúp tránh công việc không cần thiết. Nhưng nó **không phù hợp** nếu nghiệp vụ yêu cầu xử lý mỗi ý định thay đổi.

### 4.3. Trường hợp phù hợp với `toObservable`

- Từ khóa tìm kiếm hiện tại: chỉ cần dữ liệu cho query mới nhất.
- Mã sản phẩm được chọn: chỉ cần tải chi tiết của lựa chọn đang có hiệu lực.
- Bộ lọc và phân trang: mỗi lần trạng thái ổn định được dùng để khởi tạo việc tải dữ liệu.
- Tùy chọn hiển thị: cần đồng bộ thư viện biểu đồ theo cấu hình hiện tại, không cần xem tất cả lần thay đổi trung gian.

Nếu yêu cầu là “mỗi thay đổi có một nghiệp vụ riêng bắt buộc thực hiện”, **đừng mặc định** `toObservable(signal)` là nguồn event.

## 5. RxJS `Subject` phát từng `next` cho subscriber đang nghe

`Subject<T>` vừa là một Observable multicast vừa có phương thức `next(value)` để phát sự kiện. Với subscriber **đang được đăng ký** và không có operator làm rơi/gộp giá trị ở downstream, mỗi `next` được chuyển đi khi gọi:

```ts
import { Subject } from 'rxjs';

interface ClickEvent {
  sequence: number;
  occurredAt: number;
}

const clicks$ = new Subject<ClickEvent>();
const received: number[] = [];

const subscription = clicks$.subscribe(event => {
  received.push(event.sequence);
});

clicks$.next({ sequence: 1, occurredAt: Date.now() });
clicks$.next({ sequence: 2, occurredAt: Date.now() });
clicks$.next({ sequence: 3, occurredAt: Date.now() });

console.log(received); // [1, 2, 3].
subscription.unsubscribe();
```

Ở đây `Date.now()` chỉ là **dữ liệu thời điểm của event**, không phải nguồn để phân biệt mỗi event; `sequence` cho danh tính và thứ tự rõ ràng trong ví dụ. Hai event có thể được tạo trong cùng một mili giây, nên không dùng timestamp một mình làm khóa duy nhất.

**Giới hạn quan trọng:** `Subject` thông thường **không lưu event cho subscriber đến muộn** và **không bảo đảm giao đến nơi nào sau khi không có consumer**. Nếu `next` xảy ra trước khi subscriber được đăng ký, subscriber ấy sẽ bỏ lỡ event. Unsubscribe cũng khiến consumer không nhận event về sau.

### 5.1. So sánh những nguồn RxJS thường dùng

| Nguồn | Giá trị ngay khi người nghe mới subscribe | Khi gọi `next` liên tiếp | Điều không được bảo đảm |
| --- | --- | --- | --- |
| `Subject<T>` | Không có giá trị lịch sử mặc định. | Đẩy từng giá trị tới subscriber đang nghe. | Không lưu sự kiện khi không có subscriber. |
| `BehaviorSubject<T>` | Phát giá trị hiện tại đã lưu. | Đẩy từng `next` cho subscriber đang nghe và giữ giá trị cuối. | Không replay *toàn bộ* lịch sử. |
| `ReplaySubject<T>(N)` | Replay tối đa `N` giá trị gần nhất theo cấu hình. | Đẩy từng `next` khi đang nghe. | Không phải durable queue; bộ nhớ có giới hạn hoặc cần đặt giới hạn. |
| `signal<T>` | Có thể đọc ngay giá trị hiện tại bằng `()`. | Mỗi `set/update` sửa state. | Không có contract notification cho từng lần ghi. |
| `toObservable(signal)` | Có thể phát snapshot nếu đã có giá trị trong replay nội bộ. | Phát qua scheduling/stabilization của Angular. | Không cam kết đầy đủ mọi trạng thái trung gian. |

**Điểm dễ nhầm:** `BehaviorSubject.next(1); next(2); next(3)` thông thường phát đủ ba giá trị cho subscriber đang nghe; nhưng khi chuyển nó thành **Signal rồi quay lại Observable qua `toObservable`**, đoạn cuối là **luồng state** có thể chỉ bộc lộ giá trị ổn định. Đổi kiểu dữ liệu có thể **đổi hợp đồng quan sát**, không phải phép bảo toàn vô điều kiện.

### 5.2. Có nên dùng `ReplaySubject(Infinity)` để giữ mọi event?

Không nên coi một replay buffer trong RAM là **nhật ký sự kiện đáng tin cậy**. Không giới hạn buffer có thể dẫn đến tăng bộ nhớ; reload trang sẽ mất dữ liệu; consumer/ứng dụng gặp sự cố vẫn có thể làm event biến mất. Nếu yêu cầu là **không được mất** một thao tác thanh toán hoặc một log kiểm toán, cần durable queue/event store, xác nhận từ server, retry có kiểm soát, nhận diện trùng và chính sách khôi phục.

## 6. Chọn theo mục tiêu: state-driven hay event-driven?

| Tình huống | Điều cần giữ | Thiết kế xuất phát |
| --- | --- | --- |
| Hiển thị số lượng hiện tại trong giỏ | Một số nguyên cuối cùng. | `signal(count)`, template đọc `count()`. |
| Tính tổng tiền từ giỏ hàng | Giá trị dẫn xuất từ state. | `computed(() => ...)` hoặc NgRx selector. |
| Ghi audit cho **mỗi lần** bấm thêm sản phẩm | Mọi command/event, có ID và kết quả xử lý. | Event stream/NgRx action; nếu không được mất cần queue bền vững. |
| Tìm kiếm theo từ khóa hiện hành | Query mới nhất, không cần mọi trạng thái trung gian. | `toObservable(query)` + `debounceTime` + `switchMap`. |
| Đếm **mọi** click vào nút khuyến mãi | Mỗi thao tác click thực. | Event handler → `Subject`/action, rồi giảm về state khi cần. |
| Đồng bộ cấu hình biểu đồ đang chọn | Snapshot cấu hình mới nhất. | Signal/`computed`, effect hoặc integration thích hợp. |
| Gửi từng giao dịch ghi dữ liệu theo thứ tự | Mọi command và thứ tự xử lý. | `concatMap`/queue theo nghiệp vụ, idempotency khi cần. |
| Chỉ gửi yêu cầu tra cứu mới nhất | Bỏ kết quả cũ có chủ đích. | `switchMap`. |
| Hiển thị lỗi/thành công của request gần nhất | Trạng thái hiện tại của một request. | Union state + `toSignal` hoặc Store. |

**Câu hỏi quyết định:** Nếu hai event xảy ra nhanh nhưng state cuối không đổi, hệ thống có vẫn phải làm **hai công việc riêng** không? Nếu có, bạn đang cần event stream, không phải chỉ giá trị Signal.

## 7. Tách event và state ngay tại ranh giới phát sinh hành động

Một thiết kế hữu ích là cho **một phương thức nghiệp vụ** quyết định khi nào state thay đổi và khi nào phát event. Ví dụ service ghi nhận thao tác nhấn nút, giữ trạng thái thống kê hiện hành bằng Signals và công bố luồng sự kiện riêng:

```ts
// click-events.service.ts
import { Injectable, signal } from '@angular/core';
import { Subject } from 'rxjs';

export interface ClickEvent {
  sequence: number;
  kind: 'promotion-click';
  occurredAt: number;
}

@Injectable({ providedIn: 'root' })
export class ClickEventsService {
  private readonly eventsSubject = new Subject<ClickEvent>();
  readonly events$ = this.eventsSubject.asObservable();

  private readonly countState = signal(0);
  private readonly latestState = signal<ClickEvent | null>(null);

  readonly clickCount = this.countState.asReadonly();
  readonly latestClick = this.latestState.asReadonly();

  recordClick(): void {
    const event: ClickEvent = {
      sequence: this.countState() + 1,
      kind: 'promotion-click',
      occurredAt: Date.now()
    };

    // State hiện tại phục vụ UI.
    this.countState.update(n => n + 1);
    this.latestState.set(event);

    // Event riêng cho những consumer cần từng thao tác.
    this.eventsSubject.next(event);
  }
}
```

Phương thức `recordClick()` được gọi **một lần trên mỗi hành động**. Dù Angular gộp những thay đổi Signal đồng bộ để tính lại view, `eventsSubject.next(...)` vẫn được gọi cho **từng event**. Đây là giải pháp khác căn bản với việc dựng luồng event bằng `toObservable(this.clickCount)`.

Một số lưu ý:

- `ClickEventsService` trong ví dụ là service root: mọi component dùng cùng injector root có thể chia sẻ state và event stream. Nếu chỉ cần dữ liệu theo một route, đưa provider về scope feature/route để tránh giữ state qua phiên không mong muốn.
- `Subject` chỉ gửi cho subscriber đã được đăng ký. **Phải tạo consumer trước khi có event**, hoặc sử dụng queue bền vững nếu event bắt buộc được xử lý kể cả khi consumer chưa sẵn sàng.
- `sequence` ở đây chỉ là số thứ tự **trong một instance service đang sống**; nó không phải ID toàn cục sau reload hay đa tab.
- Trong hệ thống quan trọng, giảm khả năng tạo state và event mâu thuẫn bằng một đường command duy nhất/reducer; đừng để nhiều component tự `set` state và tự phát event độc lập.

### 7.1. Component chỉ hiển thị state và phát command

```ts
// promotion-button.component.ts
import { Component, inject } from '@angular/core';
import { ClickEventsService } from './click-events.service';

@Component({
  selector: 'app-promotion-button',
  standalone: true,
  template: `
    <button type="button" (click)="click()">Xem ưu đãi</button>
    <p>Số lần nhấn: {{ events.clickCount() }}</p>
    <p>Event mới nhất: {{ events.latestClick()?.sequence ?? 'Chưa có' }}</p>
  `
})
export class PromotionButtonComponent {
  readonly events = inject(ClickEventsService);

  click(): void {
    this.events.recordClick();
  }
}
```

Template đọc `clickCount()`/`latestClick()`: nó quan tâm **snapshot hiện tại**. Event handler gọi một command rõ ràng. Không dùng `effect(() => sendAnalytics(clickCount()))` vì effect có thể không quan sát đủ các lần thay đổi trung gian.

### 7.2. Một consumer event riêng và teardown theo vòng đời

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ClickEventsService } from './click-events.service';

@Component({
  selector: 'app-click-debug',
  standalone: true,
  template: `<p>Đang theo dõi sự kiện</p>`
})
export class ClickDebugComponent {
  private readonly events = inject(ClickEventsService);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.events.events$.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(event => console.log('Event:', event.sequence));
  }
}
```

Khi component debug bị hủy, **consumer subscription** của nó dừng; producer `ClickEventsService` vẫn có thể phục vụ các consumer khác. Nếu event cần được gửi về server bất kể widget debug có đang mở hay không, không để widget debug làm **owner** của luồng upload.

## 8. Nếu mỗi event cần gửi HTTP: chọn flattening policy đúng

Giả sử mỗi lần nhấn nút cần gửi một thông báo riêng tới API. `Subject` giữ riêng event, nhưng chính **toán tử xử lý bất đồng bộ** quyết định event nào được xử lý/loại bỏ.

| Operator | Khi event tiếp theo đến lúc HTTP trước còn chạy | Có phù hợp với “xử lý mọi event” không? |
| --- | --- | --- |
| `concatMap` | Đưa inner mới vào hàng đợi, đợi HTTP trước hoàn thành. | Có thể phù hợp để giữ **thứ tự request** khi tất cả inner hữu hạn. |
| `mergeMap(project, N)` | Chạy thêm tối đa `N` inner; phần còn lại đợi. | Có thể phù hợp cho các event độc lập, nhưng kết quả hoàn thành có thể đảo thứ tự. |
| `switchMap` | Hủy subscription inner cũ, chỉ theo dõi inner mới. | **Không**, nếu mọi event đều bắt buộc được gửi. |
| `exhaustMap` | Bỏ qua event mới khi inner đang chạy. | **Không**, nếu không được phép bỏ event. |

**`concatMap` không đồng nghĩa giao thành công tất cả event.** Nó chỉ xếp lịch trong bộ nhớ. Nếu client rời trang, inner lỗi hoặc queue tăng quá nhanh, event vẫn có thể bị mất. Trong trường hợp thanh toán, audit bắt buộc hoặc điều kiện pháp lý, cần một tầng lưu bền vững và xác nhận.

### 8.1. Service upload event có queue tuần tự trong bộ nhớ

```ts
// activity-uploader.service.ts
import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY, Subject, catchError, concatMap, tap
} from 'rxjs';

interface ActivityEvent {
  sequence: number;
  kind: 'click';
  occurredAt: number;
}

@Injectable()
export class ActivityUploader {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly eventsSubject = new Subject<ActivityEvent>();
  private readonly countState = signal(0);
  private readonly lastErrorState = signal<string | null>(null);

  readonly count = this.countState.asReadonly();
  readonly lastError = this.lastErrorState.asReadonly();

  constructor() {
    // Subscribe từ khi service được tạo, trước khi record() nhận sự kiện.
    this.eventsSubject.pipe(
      concatMap(event =>
        this.http.post<void>('/api/activity', event).pipe(
          tap(() => this.lastErrorState.set(null)),
          catchError(() => {
            this.lastErrorState.set('Một event không gửi được');
            return EMPTY; // MINH HỌA: bỏ lô lỗi, không retry.
          })
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe();
  }

  record(): void {
    const sequence = this.countState() + 1;
    this.countState.set(sequence);
    this.eventsSubject.next({
      sequence,
      kind: 'click',
      occurredAt: Date.now()
    });
  }
}
```

Khác với việc theo dõi `count` qua `toObservable`, ở đây mỗi `record()` thực hiện một `Subject.next`. Vì `concatMap`, request thứ hai đợi request thứ nhất hoàn tất. `catchError` nằm **bên trong** request để một HTTP lỗi không làm chết toàn bộ consumer của `Subject`.

**Rủi ro có chủ đích trong ví dụ:**

- `catchError(() => EMPTY)` làm **mất event lỗi** thay vì retry; ví dụ chỉ dạy ranh giới giữa event/HTTP, **không phải thiết kế gửi audit đáng tin cậy**.
- `concatMap` có hàng đợi trong bộ nhớ; nếu input nhanh hơn backend trong thời gian dài, queue có thể tăng không giới hạn.
- `takeUntilDestroyed` hủy subscription khi scope service bị hủy; request đang chạy và event đang chờ có thể không được gửi. Nếu service được cung cấp ở component, đóng component có thể hủy toàn bộ queue.
- Nếu request POST được abort phía client, **backend vẫn có thể đã nhận/xử lý**. Gửi lại cần idempotency key để tránh thực hiện một thao tác ghi hai lần.

Trong ứng dụng có yêu cầu “không mất”, cần queue bền vững, đánh dấu trạng thái `pending/sent/acknowledged`, retry/backoff, nhận diện event trùng, và phương án phục hồi khi reload hoặc offline.

## 9. Trường hợp phù hợp: state mới nhất điều khiển HTTP tìm kiếm

Ngược lại, với tìm kiếm, người dùng thường **không cần HTTP cho mọi ký tự trung gian**; chỉ cần kết quả gắn với query đang có hiệu lực. Đây là trường hợp tốt cho `toObservable` và `switchMap`.

### 9.1. Typed search state

```ts
interface ProductDto {
  id: number;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; results: readonly ProductDto[] }
  | { kind: 'error'; query: string; message: string };
```

Union state tách được các trường hợp “chưa nhập”, “đang tải”, “danh sách rỗng thật sự” và “mạng lỗi”. Không biến lỗi HTTP thành mảng rỗng mà không có tín hiệu phân biệt.

### 9.2. Service kết nối Signals và RxJS

```ts
// product-search.service.ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, startWith, switchMap
} from 'rxjs';

interface ProductDto {
  id: number;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; results: readonly ProductDto[] }
  | { kind: 'error'; query: string; message: string };

@Injectable()
export class ProductSearchService {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  private readonly searchState$ = toObservable(this.query).pipe(
    map(text => text.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({ kind: 'idle' });
      }

      return this.http.get<readonly ProductDto[]>('/api/products', {
        params: { q: query }
      }).pipe(
        map((results): SearchState => ({
          kind: 'success', query, results
        })),
        catchError(() => of<SearchState>({
          kind: 'error',
          query,
          message: 'Không tải được sản phẩm'
        })),
        startWith({ kind: 'loading', query } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.searchState$, {
    initialValue: { kind: 'idle' } as SearchState
  });

  readonly resultCount = computed(() => {
    const current = this.state();
    return current.kind === 'success' ? current.results.length : 0;
  });

  changeQuery(text: string): void {
    this.query.set(text);
  }
}
```

Trong cấu trúc này:

1. `query()` luôn trả **giá trị hiện tại** để template đọc.
2. `toObservable(query)` đưa **state đã ổn định** vào luồng RxJS; không cần mọi trạng thái gõ trung gian.
3. `debounceTime` giảm số query khi gõ nhanh; `distinctUntilChanged` tránh gửi lại cùng query đã chuẩn hóa.
4. `switchMap` chuyển sang HTTP mới, hủy subscription HTTP cũ nếu nó còn hoạt động.
5. `toSignal` đăng ký vào Observable **ngay lúc được tạo trong injection context**, đưa trạng thái về một Signal đọc đồng bộ.
6. `computed` chỉ tính số kết quả; không tạo subscription hay gọi HTTP.

`ProductSearchService` nên được cung cấp tại scope phù hợp, ví dụ `providers` của component/route. Nếu service root tạo `toSignal`, subscription có thể sống lâu hơn một view. `HttpClient` thường hỗ trợ abort request khi unsubscribe nhưng **không bảo đảm rollback xử lý phía server**.

### 9.3. Hai bài toán giống UI nhưng khác hợp đồng

Giả sử người dùng nhập nhanh ba ký tự `a`, `ab`, `abc`:

- **UI tìm kiếm**: đợi ổn định và chỉ tải `abc` là hợp lý; bỏ query cũ là một quyết định nghiệp vụ đúng.
- **Ứng dụng phân tích thao tác gõ phím**: nếu cần đo *mỗi phím thực sự được nhấn*, dùng sự kiện `keydown`/`input` ở ranh giới phát sinh, không dựa vào những lần `query` được suy ra thành state; phải cân nhắc quyền riêng tư trước khi thu dữ liệu phím bấm.

Việc hai tình huống đều có một ô nhập liệu không đồng nghĩa chúng cần cùng một pipeline.

## 10. `toSignal` từ event stream: nó tạo state, không giữ toàn bộ lịch sử

`toSignal(events$)` là một **consumer của Observable**: nó subscribe ngay khi được tạo, nhận các thông báo và giữ **giá trị gần nhất** để đọc bằng `()`. Việc này **không biến một loạt event thành event log**.

```ts
import { Component } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

@Component({
  selector: 'app-latest-event',
  standalone: true,
  template: `
    <button type="button" (click)="emitThree()">Phát ba event</button>
    <p>Event cuối: {{ latestEvent() }}</p>
  `
})
export class LatestEventComponent {
  private readonly source = new Subject<number>();
  readonly latestEvent = toSignal(this.source, { initialValue: 0 });

  emitThree(): void {
    this.source.next(1);
    this.source.next(2);
    this.source.next(3);
    console.log(this.latestEvent()); // 3.
  }
}
```

`toSignal` vẫn **nhận** những `next` đã phát tới subscription của nó, nhưng `latestEvent()` chỉ đọc được **event cuối**. Nếu UI cần **số lượng sự kiện đã nhận**, hãy giảm chúng thành state tường minh bằng `scan` hoặc một reducer.

```ts
import { Injectable } from '@angular/core';
import { Subject, scan, startWith } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

@Injectable()
export class EventCountState {
  private readonly eventsSubject = new Subject<string>();
  private readonly totalSeen$ = this.eventsSubject.pipe(
    scan(total => total + 1, 0),
    startWith(0)
  );

  readonly totalSeen = toSignal(this.totalSeen$, { initialValue: 0 });

  emitThree(): void {
    this.eventsSubject.next('A');
    this.eventsSubject.next('B');
    this.eventsSubject.next('C');
    console.log(this.totalSeen()); // 3.
  }
}
```

`scan` là reducer chạy trên **từng notification được đưa tới nó**, nên có thể biến một chuỗi event thành state tổng hợp. Tuy nhiên, ví dụ chỉ đếm sự kiện **sau khi đã có subscription**; `Subject` không replay event đã xảy ra trước đó.

### 10.1. Khi cần danh sách sự kiện gần nhất

```ts
import { Observable, scan } from 'rxjs';

interface AuditEvent {
  sequence: number;
  type: string;
}

declare const eventStream$: Observable<AuditEvent>;

const recentEvents$ = eventStream$.pipe(
  scan((list: readonly AuditEvent[], event: AuditEvent) =>
    [...list, event].slice(-20),
    [] as readonly AuditEvent[]
  )
);
```

Trong ví dụ, `eventStream$` là một `Observable<AuditEvent>` đã được khai báo tại nơi sử dụng. Pipeline giữ **tối đa 20 sự kiện đã nhận** cho mục đích UI, không phải lịch sử hoàn chỉnh. Nếu muốn replay mảng kết quả cho nhiều widget, còn phải xem xét scope của stream, `shareReplay` và vòng đời consumer.

## 11. NgRx: action là event, selector là state

NgRx Store và Effects cung cấp một ví dụ rõ về việc tách **hành động** và **trạng thái**:

- `store.dispatch(action)` thể hiện một **event/command** có danh tính và payload.
- Reducer cập nhật **state hiện hành** từ state trước và action.
- Selector trả **snapshot dẫn xuất** từ state; nó không phải event log để replay mọi action.
- NgRx Effect quan sát action và điều phối I/O; toán tử flattening quyết định action nào tạo công việc, công việc nào bị hủy hoặc bỏ qua.

```text
Action A ─┐
Action B ─┼─> reducer ─> Store state hiện tại ─> selector ─> UI
Action C ─┘      │
                 └─> Effect ─> HTTP / công việc bên ngoài
```

### 11.1. Mọi action có cần gửi thành HTTP không?

```ts
// Trong một Effect có actions$ và api đã được inject.
actions$.pipe(
  ofType(auditActions.record),
  concatMap(({ event }) =>
    api.sendAudit(event).pipe(
      map(() => auditActions.recordSuccess({ id: event.id })),
      catchError(() => of(
        auditActions.recordFailure({ id: event.id })
      ))
    )
  )
);
```

Đây là **đoạn phác thảo**: `auditActions`, `actions$` và `api` được cung cấp tại scope Effect; cần import `ofType`, `concatMap`, `map`, `catchError` và `of` khi triển khai. Nó dùng `concatMap` nhằm đưa từng action audit vào một hàng đợi request tuần tự trong **một subscription Effect**. Hàng đợi vẫn chỉ nằm trong bộ nhớ, không có bảo đảm bền vững khi reload hoặc application crash.

Nếu dùng `switchMap`, một action mới có thể hủy request cũ; nếu dùng `exhaustMap`, action mới có thể bị bỏ qua lúc request trước còn chạy. Các toán tử này phù hợp cho nghiệp vụ **latest-only** hoặc **ignore-while-busy**, nhưng không được dùng vô tình cho trường hợp phải xử lý mọi audit event.

### 11.2. Có thể dùng selector để đếm action không?

Một selector đọc state như `selectCartCount` trả số lượng sản phẩm trong giỏ **hiện tại**. Nó không tự trả lời “có bao nhiêu action `AddItem` đã từng được dispatch”. Muốn có số lượt thực hiện, reducer phải **lưu một counter/nghiệp vụ cụ thể từ action**, hoặc event cần được ghi trong một hệ thống audit.

Đừng lén ghi từng event vào một effect trên `toObservable(store.selectSignal(...))` rồi kỳ vọng mọi action được bảo toàn. Cầu nối state sang Observable có cùng vấn đề: snapshot có thể bỏ qua giá trị trung gian, và reducer có thể tạo **cùng state** từ hai action khác nhau.

## 12. Scheduler, subscription và thời điểm quan sát

Cần phân biệt ba kiểu “mất event” khác nhau:

1. **Không được phát tới nguồn event**: code chỉ cập nhật Signal nhưng không tạo event tường minh. Không có event để lưu ngay từ đầu.
2. **Có event nhưng consumer không nghe**: `Subject.next` xảy ra trước khi subscribe hoặc sau khi unsubscribe. Với nguồn hot, consumer đó không nhận được.
3. **Consumer có nhận nhưng downstream loại/gộp/hủy**: `debounceTime`, `auditTime`, `switchMap`, `exhaustMap`, filtering hoặc cancellation làm một số event không tới công đoạn cuối.

```text
Command thực tế
    │
    ├── signal.set(...) ──> state hiện hành ──> toObservable ──> UI/HTTP latest
    │
    └── Subject.next(event) ──> subscriber ──> operator policy ──> công việc
                                                     │
                                      queue/ack/retry nếu không được mất
```

**`subscribeOn` và `observeOn` không tự biến state sampling thành event log.** Chúng thay đổi lịch subscribe/notification, không tái tạo event đã không còn được lưu. Tương tự, `shareReplay(1)` chỉ replay giá trị cuối trong giới hạn buffer, không có phép màu để khôi phục mọi lần `set` mà `toObservable` chưa từng phát.

### 12.1. Những dạng hủy không tương đương nhau

- **Hủy một consumer `Subject`**: consumer ngừng nhận event mới; producer và consumer khác có thể tiếp tục.
- **Hủy luồng `toSignal`/`toObservable`**: dừng subscription/bridge tương ứng theo vòng đời context, không xóa giá trị Signal nguồn.
- **`switchMap` hủy inner**: bỏ request/nguồn cũ khi giá trị mới đến; không phải rollback server.
- **`takeUntilDestroyed` ở cuối pipeline**: giúp dừng cả công việc đang được subscription sở hữu khi component/service bị hủy; không tự flush queue hoặc bảo đảm các event đã được gửi.

## 13. Thực tế “không mất event” cần định nghĩa mức bảo đảm

“Giữ mọi event” có nhiều nghĩa. Trước khi chọn operator, hãy hỏi **được giữ ở đâu và đến khi nào?**

| Yêu cầu | Cách tiếp cận | Giới hạn |
| --- | --- | --- |
| Mọi handler được gọi khi view đang mở đều phát một thông báo. | `Subject.next(event)` tại ranh giới thao tác. | Không có subscriber thì thông báo có thể mất. |
| Mọi event đã đến consumer phải được xử lý theo thứ tự. | `concatMap` với inner hữu hạn và xử lý lỗi từng inner. | Queue RAM mất khi đóng ứng dụng; backlog có thể tăng. |
| Nhiều công việc độc lập cùng chạy nhưng không quá tải. | `mergeMap(project, concurrency)`. | Thứ tự hoàn thành không bảo đảm; queue vẫn có thể tăng. |
| Consumer vào muộn cần nhìn vài event vừa qua. | `ReplaySubject(N)` hoặc state lịch sử hữu hạn. | Chỉ replay trong RAM và trong giới hạn đã chọn. |
| Không mất khi reload/offline/network lỗi, có xác nhận server. | Durable local queue, ID event/idempotency key, server ACK, retry/backoff, phục hồi. | Cần thiết kế giao thức, bảo mật, dung lượng và dọn dữ liệu. |

Nếu app yêu cầu *mỗi lần bấm nút đặt hàng là một ý định nghiệp vụ phải được xác nhận*, phải kiểm tra event đã **được ghi ở client**, **được gửi**, **được server nhận**, hay **được xử lý thành công**. Các mốc đó không tương đương. Một `Subject.next()` thành công chỉ chứng minh lời gọi đã gửi notification cho những subscriber hiện hữu theo semantics của nguồn và downstream.

Với dữ liệu nhạy cảm, không ghi toàn bộ nội dung nhập liệu vào event log chỉ vì “giữ mọi event”; chỉ thu những trường thực sự cần, có chính sách quyền truy cập và thời hạn lưu phù hợp.

## 14. Kiểm thử: snapshot cuối và mọi notification là hai phép đo khác nhau

Bộ test nên tách rõ **giá trị state cuối**, **số event phát ra**, **số request thực sự bắt đầu** và **tình huống bị hủy**. Không dùng số lần template render hoặc số lần `effect` chạy để kết luận có bao nhiêu thao tác người dùng.

### 14.1. Unit test: `Subject` giữ đủ sự kiện khi subscriber đang nghe

```ts
import { Subject } from 'rxjs';

it('đẩy đủ ba event cho consumer đã subscribe', () => {
  const events = new Subject<{ id: number }>();
  const received: number[] = [];
  const subscription = events.subscribe(event => received.push(event.id));

  events.next({ id: 1 });
  events.next({ id: 2 });
  events.next({ id: 3 });

  expect(received).toEqual([1, 2, 3]);
  subscription.unsubscribe();
});
```

Phép thử này kiểm tra **mỗi `Subject.next` tới một consumer đang nghe**, không phải bảo đảm về mạng hoặc lưu trữ bền vững.

### 14.2. Unit test: Signal chỉ cho snapshot mới nhất

```ts
import { signal } from '@angular/core';

it('đọc state hiện tại sau nhiều update đồng bộ', () => {
  const count = signal(0);
  count.update(n => n + 1);
  count.update(n => n + 1);
  count.update(n => n + 1);

  expect(count()).toBe(3);
});
```

Test này **không kiểm tra** `toObservable` đã phát bao nhiêu lần. Nó chỉ xác nhận một hợp đồng độc lập: đọc Signal bằng `()` luôn lấy được giá trị hiện hành sau các lệnh đồng bộ.

### 14.3. Kiểm thử `toObservable` sau một đợt cập nhật đồng bộ

```ts
import { Component, signal } from '@angular/core';
import { toObservable, takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-state-bridge-test',
  standalone: true,
  template: `<p>{{ value() }}</p>`
})
class StateBridgeTestComponent {
  readonly value = signal(0);
  readonly observed: number[] = [];

  constructor() {
    toObservable(this.value).pipe(
      takeUntilDestroyed()
    ).subscribe(value => this.observed.push(value));
  }
}

it('quan sát state đã ổn định, không đòi mọi bước set', async () => {
  TestBed.configureTestingModule({
    imports: [StateBridgeTestComponent]
  });

  const fixture = TestBed.createComponent(StateBridgeTestComponent);
  fixture.detectChanges();
  await fixture.whenStable();

  const host = fixture.componentInstance;
  const before = host.observed.length;

  host.value.set(1);
  host.value.set(2);
  host.value.set(3);

  fixture.detectChanges();
  await fixture.whenStable();

  expect(host.value()).toBe(3);
  expect(host.observed[host.observed.length - 1]).toBe(3);
  expect(host.observed.slice(before)).not.toContain(1);
  expect(host.observed.slice(before)).not.toContain(2);

  fixture.destroy();
});
```

Test chủ động tạo ba `set` trong **cùng đoạn đồng bộ**, sau đó mới để Angular xử lý change detection/stabilization. Nó không khẳng định thời điểm giao giá trị `0` ban đầu phải đồng bộ, và cũng không coi `toObservable` là event log. Trong môi trường test khác phiên bản, có thể cần một cơ chế flush effect/change detection tương ứng; tuyệt đối không suy ra tính chính xác từ những `setTimeout` thật không ổn định.

### 14.4. Kiểm thử HTTP với `concatMap`: request chờ theo thứ tự

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { ActivityUploader } from './activity-uploader.service';

it('ba event tạo ba request tuần tự khi đều hoàn thành', () => {
  TestBed.configureTestingModule({
    providers: [
      ActivityUploader,
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const uploader = TestBed.inject(ActivityUploader);
  const httpMock = TestBed.inject(HttpTestingController);

  uploader.record();
  uploader.record();
  uploader.record();

  const first = httpMock.expectOne('/api/activity');
  expect(first.request.body.sequence).toBe(1);
  first.flush(null);

  const second = httpMock.expectOne('/api/activity');
  expect(second.request.body.sequence).toBe(2);
  second.flush(null);

  const third = httpMock.expectOne('/api/activity');
  expect(third.request.body.sequence).toBe(3);
  third.flush(null);

  expect(uploader.count()).toBe(3);
  httpMock.verify();
});
```

Đây là **happy path**: HTTP hoàn thành bình thường, luồng queue vẫn sống và các request được khởi chạy theo thứ tự. Cần thêm test cho lỗi mạng, hủy scope trước khi flush, request quá chậm và trùng event ID nếu triển khai retry. Với queue bền vững, test phải kiểm tra **khôi phục sau reload** và điều kiện ACK ở backend, không chỉ `HttpTestingController`.

## 15. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nhầm lẫn | Hướng khắc phục |
| --- | --- | --- |
| Ba lần tăng Signal chỉ tạo một analytics event. | `toObservable` phát state sau stabilization, không giữ mọi `set`. | Phát event ở handler bằng `Subject.next`/action riêng. |
| `effect` không chạy ba lần sau ba `set` liên tiếp. | Effect theo scheduling/stabilization chứ không là callback per-write. | Nếu cần ba thao tác, tạo event stream. |
| Người nghe mới không thấy click vừa xảy ra. | `Subject` hot không replay. | Đăng ký consumer sớm hoặc dùng cơ chế replay/queue phù hợp. |
| Dùng `BehaviorSubject` nhưng chỉ thấy giá trị cuối khi subscribe muộn. | Nó giữ snapshot hiện hành, không lịch sử đầy đủ. | Dùng event log/replay giới hạn nếu cần lịch sử. |
| `toSignal(events$)` chỉ đọc được event cuối. | Signal là state hiện hành. | Dùng `scan` tạo counter/danh sách kết quả trước khi bridge. |
| Audit request cũ bị hủy khi event mới đến. | Dùng `switchMap` cho nghiệp vụ cần mọi event. | Cân nhắc `concatMap`/`mergeMap` theo thứ tự và concurrency. |
| Event mới bị bỏ khi request cũ còn chạy. | Dùng `exhaustMap`. | Chỉ dùng khi nghiệp vụ thật sự cho phép bỏ event. |
| Gửi đủ event trong test nhưng mất khi đóng tab. | Queue chỉ ở RAM; unsubscribe không flush. | Lưu bền vững, retry và ACK rõ ràng. |
| Concurrency nhỏ nhưng RAM vẫn tăng. | `mergeMap`/`concatMap` có backlog chờ. | Giới hạn nguồn/queue, đo tốc độ tiêu thụ, dùng storage phù hợp. |
| Hai component có cùng state nhưng hai HTTP request. | Hai cold stream độc lập hoặc `toSignal` tạo hai consumer. | Xác định owner và share một stream nếu thực sự cùng resource. |
| Store selector không phản ánh mỗi action đã dispatch. | Selector trả state dẫn xuất, không event history. | Reducer lưu metric nghiệp vụ hoặc Effect ghi event khi action đến. |
| Event có timestamp giống nhau bị coi là trùng. | Dùng `Date.now()` như ID duy nhất. | Dùng ID/sequence riêng và quy tắc idempotency. |

## 16. Bài tập thực hành

### Bài 1 — Dự đoán hai kết quả khác nhau

Một writable Signal `count` bắt đầu từ `0`. Trong cùng một callback đồng bộ, mã gọi `count.set(1)`, `count.set(2)`, `count.set(3)`. Hãy xác định `count()` cuối cùng là bao nhiêu. Một subscriber vào `toObservable(count)` có **được bảo đảm** nhận đủ các giá trị `1, 2, 3` không? Giải thích.

### Bài 2 — Event stream tối thiểu

Người dùng nhấn ba lần vào nút “Thêm vào giỏ”, và hệ thống cần phân biệt ba lần nhấn. Viết event type có `sequence` và `occurredAt`, tạo `Subject`, đăng ký consumer và phát ba event. Nếu subscriber chỉ đăng ký sau lần nhấn thứ hai, nó sẽ nhận gì?

### Bài 3 — Chọn cách cập nhật state

Một component chỉ muốn hiển thị **query hiện hành** và danh sách kết quả của query mới nhất. Hãy tổ chức `signal(query)`, `toObservable(query)`, `debounceTime`, `switchMap(HttpClient)` và `toSignal`. Những giá trị query trung gian có cần được tìm kiếm không? Nếu cần lưu số lần người dùng bấm Enter tìm kiếm, nên ghi event ở đâu?

### Bài 4 — Chọn flattening operator

Một hệ thống nhận năm command ghi dữ liệu liên tiếp; backend xử lý chậm. Yêu cầu là không chủ động bỏ command và cần giữ thứ tự gửi từ client. Chọn `concatMap`, `mergeMap`, `switchMap` hoặc `exhaustMap`. Vì sao lựa chọn đó **vẫn không đủ** để bảo đảm không mất command khi tab đóng?

### Bài 5 — NgRx action khác state selector

Hai action `AddItem` liên tiếp làm tổng giỏ tăng từ `0` lên `2`. Component chỉ quan tâm số lượng hiện tại, nhưng Effect cần audit cả hai action. Nguồn nào phục vụ component, nguồn nào phục vụ audit? Vì sao không lấy số lượng action đã xảy ra bằng cách đếm notification của selector sau khi chuyển sang `toObservable`?

### Bài 6 — Kiểm thử và tiêu chí hoàn thành

Viết test cho một `Subject<AuditEvent>` nhận ba `next` và bảo đảm subscriber đang nghe nhận `[1,2,3]`. Sau đó giả định mỗi event phải được backend xác nhận. Hãy liệt kê thêm ít nhất ba tình huống test mà unit test Subject chưa bao phủ (HTTP lỗi, timeout, đóng tab, retry trùng hoặc phục hồi queue).

### Bài 7 — State cuối giống nhau, nghiệp vụ khác nhau

Xét hai chuỗi: (A) `set(2)` một lần; (B) `set(1)` rồi `set(2)`. Cả hai có thể kết thúc ở state `2`. Nếu mỗi lần sửa số lượng là một event audit, có thể phân biệt A và B chỉ từ `state()` cuối hoặc `computed` không? Đề xuất cấu trúc command/event với payload trước-sau và một cách tạo state dẫn xuất.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. `count()` cuối cùng bằng `3`. `toObservable(count)` quan sát Signal qua effect/stabilization và **không bảo đảm** phát `1,2,3` riêng biệt. Nó có thể chỉ phát `3` sau khi các lần cập nhật đồng bộ ổn định.
2. Dùng `Subject<{ sequence: number; occurredAt: number }>`, subscribe trước và gọi `next` cho ba object riêng. Nếu đăng ký sau lần thứ hai, `Subject` thường chỉ cho consumer mới nhận event thứ ba; nó không replay event trước.
3. Với UI latest-only, có thể bỏ các query trung gian; `debounceTime` giảm request, `switchMap` hủy inner cũ, `toSignal` giữ state hiện hành. Event bấm Enter phải được phát ngay ở **event handler Enter** (hoặc dispatch action), không suy từ số lần `query` đổi.
4. `concatMap` giữ thứ tự subscription/request và không cố ý bỏ event khi inner hữu hạn. Nhưng queue trong RAM có thể mất khi đóng tab, HTTP lỗi có thể dừng luồng nếu không bắt lỗi, và client abort không đồng nghĩa server rollback; cần persistence, retry, ACK/idempotency.
5. Component đọc Store selector/Signal state hiện tại; Effect nhận mỗi action `AddItem` từ action stream để audit. Selector có thể không emit khi state coi là bằng nhau và bridge qua Signals có thể gộp trạng thái trung gian; không dùng selector như action log.
6. Test Subject đảm bảo các `next` tới subscriber đang nghe. Cần thêm test HTTP 500/timeout, hủy khi route/tab đóng, retry với ID trùng, queue restart sau reload/offline, và xác nhận ACK thực tế từ server.
7. Không thể suy ra chuỗi A/B chỉ từ state cuối `2` hoặc computed dẫn xuất thuần. Tạo event ở command handler có `sequence`, `before`, `after`, `reason`, rồi áp reducer lên những command để tạo state; audit xử lý event riêng, có durable log nếu cần.

</details>

## 17. Checklist lựa chọn state hay event

Trước khi thiết kế bridge giữa Signals và RxJS, hãy trả lời: **Consumer chỉ cần snapshot mới nhất hay từng thao tác? Một loạt `set/update` đồng bộ có được phép gộp không? Sự kiện có được tạo riêng tại handler không? Consumer đã đăng ký trước sự kiện chưa? Có operator nào chủ động debounce, filter, hủy hoặc bỏ event không? Queue có giới hạn, có lưu bền vững và ACK khi cần không? Ai sở hữu subscription, và hủy component có làm mất công việc còn chờ không?**

**Kết luận:** Signals và `computed` diễn tả **giá trị hiện tại và dữ liệu dẫn xuất**; `toObservable`/`toSignal` giúp kết nối state với RxJS nhưng **không biến state thành lịch sử của mọi sự kiện**. Khi nghiệp vụ yêu cầu mỗi thao tác, hãy tạo event/command riêng bằng `Subject` hoặc action stream và chọn toán tử xử lý theo chính sách rõ ràng. Khi chỉ cần giá trị mới nhất — chẳng hạn truy vấn tìm kiếm hoặc bộ lọc — hãy tận dụng stabilization, `debounceTime` và `switchMap`. Phân biệt đúng hai hợp đồng này là nền tảng để ứng dụng Angular phối hợp trạng thái đồng bộ và bất đồng bộ mà không bỏ sót event quan trọng, không xử lý request lỗi thời và có thể kiểm thử được.
