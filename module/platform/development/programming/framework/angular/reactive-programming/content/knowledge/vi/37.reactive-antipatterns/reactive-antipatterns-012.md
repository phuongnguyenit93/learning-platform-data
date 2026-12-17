# Nhầm state mới nhất với lịch sử mọi sự kiện cần xử lý

Một ứng dụng Angular quản lý đơn hàng có ô **số lượng** và nút **Gửi đơn**. Người dùng chọn 1 sản phẩm, bấm gửi; ngay sau đó đổi thành 2 sản phẩm và bấm gửi lần nữa. Màn hình có thể chỉ hiển thị số lượng **2** — đó là **trạng thái mới nhất**, hoàn toàn đúng cho việc render. Nhưng nếu hệ thống chỉ quan sát một `signal(quantity)` và coi mỗi lần nó thay đổi là một đơn cần gửi, hai lệnh gửi có thể bị **gộp, bỏ lỡ hoặc nhầm payload**.

Sự cố tương tự xảy ra khi dùng `switchMap` cho tác vụ phải thực hiện đủ mọi lần, dùng `BehaviorSubject` như nhật ký sự kiện, hoặc cho rằng `toObservable(signal)` sẽ phát **mọi giá trị trung gian**. Các cơ chế này không hỏng: **chúng phục vụ những hợp đồng khác nhau**. Lỗi nằm ở việc dùng **ảnh chụp trạng thái hiện tại** thay cho **chuỗi sự kiện cần xử lý**.

Bài thuộc chương **Mẫu và lỗi thường gặp** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, có phạm vi tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Chủ đề này tập trung vào ranh giới **state vs event vs command vs event history**, tác động của scheduling/equality, cách chọn flattening operator, và bảo đảm không làm mất thao tác nghiệp vụ.

**Phạm vi ví dụ:** Angular hiện đại với Signals, RxJS, HttpClient, component standalone và NgRx Store/Effects. API `/api/order-requests`, dữ liệu, ID và trạng thái được giả định để học. Các đoạn mã được tổ chức thành tệp mô phỏng; không có giả định đã chạy build/test trong repo. Với tác vụ quan trọng như thanh toán hoặc duyệt đơn, client-side Observable **không đủ** để bảo đảm giao dịch bền vững hoặc “exactly once”; phần về backend sẽ chỉ rõ giới hạn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa chính xác **state snapshot**, **event notification**, **command/intent**, **event log** và **projection**.
2. Phân biệt **“chỉ giá trị cuối quan trọng”** với **“mỗi sự kiện là một lần xử lý riêng”**.
3. Giải thích tại sao `signal.set`/`update`, `computed`, `effect` và `toObservable` không phải công cụ ghi mọi lần thay đổi trung gian.
4. Dự đoán giá trị được giữ bởi `BehaviorSubject`, `ReplaySubject`, `Subject` và `shareReplay`.
5. Nhận diện dữ liệu bị mất khi đặt `distinctUntilChanged`, `debounceTime`, `throttleTime`, `auditTime`, `switchMap` hoặc `exhaustMap` lên stream mang **events cần xử lý đủ**.
6. Chọn `switchMap` cho **latest-wins**; `concatMap` cho **giữ thứ tự xử lý**; `mergeMap` cho **song song có policy**; `exhaustMap` cho **bỏ click trùng khi đang bận**.
7. Tạo snapshot bất biến của command **ngay tại thời điểm phát sự kiện**, thay vì đọc draft Signal vào thời điểm request được bắt đầu muộn hơn.
8. Xây service Angular có **Signal current state** và **Subject command stream** riêng, quản lý lifecycle và lỗi bên trong từng HTTP request.
9. Thiết kế state UI cho pending queue, success/failure và lịch sử gần đây nhưng không nhầm nó với audit log bền vững.
10. Kiểm thử bằng `TestScheduler` và `HttpTestingController` để xác minh **thứ tự, số lần, cancellation và payload đã chụp**.
11. Áp dụng cùng cách phân biệt trong NgRx Store/Actions/Effects và NgRx SignalStore.
12. Hiểu giới hạn của event bus trong RAM, replay theo buffer, retry, idempotency, at-least-once delivery và transactional outbox.
13. Đề xuất kiến trúc an toàn khi có navigation, reload, đổi user/tenant, nguồn dữ liệu lớn hoặc backpressure.
14. Sửa một anti-pattern mà UI trông đúng nhưng nghiệp vụ đã âm thầm mất sự kiện.

## 2. Ba khái niệm không được hoán đổi

### 2.1. State là ảnh chụp hiện tại

State trả lời: **“Bây giờ hệ thống đang ở trạng thái nào?”**

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(1);
const pricePerUnit = signal(120_000);

const total = computed(
  () => quantity() * pricePerUnit()
);

quantity.set(2);
quantity.set(3);

console.log(quantity()); // 3
console.log(total());    // 360000
```

Điều quan trọng ở đây là UI có thể render **số lượng cuối cùng bằng 3**. Nếu chỉ hỏi “người dùng hiện chọn bao nhiêu?”, không cần lưu lại từng lần chọn 1 → 2 → 3. `computed` trả kết quả từ dependencies hiện hành; nó **không phải nhật ký**.

### 2.2. Event là một điều đã xảy ra

Event trả lời: **“Điều gì đã xảy ra tại thời điểm nào?”**

```ts
interface QuantityChanged {
  readonly type: 'quantity.changed';
  readonly value: number;
  readonly occurredAt: number;
}

const changes: ReadonlyArray<QuantityChanged> = [
  { type: 'quantity.changed', value: 1, occurredAt: 1000 },
  { type: 'quantity.changed', value: 2, occurredAt: 1020 },
  { type: 'quantity.changed', value: 3, occurredAt: 1040 }
];
```

Nếu nghiệp vụ cần đo mỗi lần thay đổi (ví dụ lịch sử thao tác để phục vụ điều tra), ba event là ba mục khác nhau. Nếu mục tiêu chỉ là tính tổng tiền hiển thị, giá trị cuối **3** đã đủ. **Cùng một luồng hành động vật lý có thể có hai cách diễn giải tùy consumer.**

### 2.3. Command/intent là yêu cầu phải quyết định xử lý

Command mô tả **điều người dùng muốn hệ thống làm**, ví dụ “gửi đơn A với số lượng 1” hoặc “gửi đơn B với số lượng 2”. Event đã xảy ra có thể mô tả “người dùng bấm Gửi”; command là yêu cầu nghiệp vụ được hệ thống chấp nhận và xử lý theo policy.

```ts
interface SubmitOrderCommand {
  readonly commandId: number;
  readonly productId: string;
  readonly quantity: number;
}

const commands: ReadonlyArray<SubmitOrderCommand> = [
  { commandId: 41, productId: 'P-1', quantity: 1 },
  { commandId: 42, productId: 'P-1', quantity: 2 }
];
```

Đây là **hai lệnh**, dù sau đó UI chỉ hiển thị quantity=2. Nếu hợp đồng là “mỗi click hợp lệ tạo một yêu cầu”, **không được hợp nhất** hai command chỉ vì chúng cập nhật cùng một phần state.

### 2.4. Event history/log và projection

**Event history** là tập các event đã được ghi lại cùng thông tin thứ tự/identity; một **projection** có thể tính trạng thái từ lịch sử đó. Chẳng hạn:

```text
event #1: ItemAdded(product=P-1, qty=1)
event #2: ItemAdded(product=P-1, qty=2)

projection currentCartQty(P-1) = 3
history still has two events: #1 and #2
```

Nếu chỉ lưu `currentCartQty=3`, không thể chắc chắn lịch sử đã là `+1,+2`, `+3` hay nhiều lệnh khác. **Một snapshot không cho phép tái dựng lịch sử một cách duy nhất.** Nếu phải audit, reconcile hoặc phát lại nghiệp vụ, cần dữ liệu lịch sử được thu thập riêng.

Một `Subject` trong bộ nhớ **chưa phải audit log**. Muốn durability sau reload/crash phải có backend storage, durable queue hoặc event store với cơ chế xác nhận ghi và xử lý lỗi.

### 2.5. Bảng lựa chọn nhanh

| Câu hỏi nghiệp vụ | Dữ liệu tối thiểu cần giữ | Cơ chế thường phù hợp |
| --- | --- | --- |
| Người dùng hiện chọn mức âm lượng bao nhiêu? | Giá trị âm lượng mới nhất | Signal/computed |
| Kết quả tìm kiếm tương ứng từ khóa hiện tại? | Latest query + latest valid response | Signal + `switchMap` |
| Có bao nhiêu lần bấm nút gửi hợp lệ? | Từng intent được chấp nhận | Event/command stream |
| Có những yêu cầu chuyển tiền nào đã xác nhận? | Durable command/event record với identity | Backend transaction/log |
| 5 giá trị cảm biến cuối cùng để vẽ đồ thị? | Cửa sổ history 5 mẫu | Ring buffer/`scan` bounded |
| Tổng lượng hàng tồn hiện tại? | Snapshot tồn kho canonical | State store |
| Vì sao tồn kho giảm từ 100 xuống 92? | Movement log + actor/quantity/reason | Durable event history |
| Ghi log từng lần thao tác người dùng? | Từng event, không chỉ state mới nhất | Event capture + queue có policy |

**Quy tắc:** trước khi chọn primitive, hãy viết câu **“Nếu hai sự kiện xảy ra sát nhau, có được bỏ một sự kiện không?”**. Câu trả lời quyết định semantics của pipeline.

## 3. Anti-pattern điển hình: đồng nhất “giá trị mới nhất” với “mọi lần xử lý”

### 3.1. Sai: Signal quantity dùng thay lịch sử submit

```ts
import { effect, signal } from '@angular/core';

const requestedQuantity = signal(0);

// ANTI-PATTERN: coi mọi lần quantity đổi là một lệnh HTTP.
effect(() => {
  const qty = requestedQuantity();
  if (qty > 0) {
    // sendOrder(qty);  // Side effect nghiệp vụ đặt ở effect.
  }
});

// Hai click trong cùng turn:
requestedQuantity.set(1);
requestedQuantity.set(2);
```

Signal phản ánh **giá trị cuối** sau cập nhật, còn Angular `effect` chạy theo cơ chế scheduling/stabilization. Không có hợp đồng rằng effect sẽ chạy **một lần với 1, một lần với 2** khi cả hai lần set xảy ra trước một đợt effect. Các intermediate values có thể bị bỏ vì effect chỉ cần phản ứng với state đã ổn định.

Ngoài ra, `effect` có thể chạy lần đầu khi khởi tạo; dùng nó để phát đơn từ một state có giá trị sẵn có dễ tạo duplicate request không do click. Đặt **side effect nghiệp vụ theo event handler/command owner**, không tự suy ra từ state.

### 3.2. Sai: `toObservable(signal)` là “băng ghi âm từng set”

```ts
import { signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

// Chạy trong Angular injection context.
const currentValue = signal(0);
const values$ = toObservable(currentValue);

values$.subscribe(value => {
  // Không thể dùng callback này làm audit log đầy đủ
  // cho từng lần set/update.
});

currentValue.set(1);
currentValue.set(2);
currentValue.set(3);
```

`toObservable` sử dụng effect để công bố **các giá trị Signal đã ổn định**. Giá trị đầu tiên có thể phát đồng bộ nếu đã có sẵn; các giá trị tiếp theo phát theo lịch của Angular và có thể **coalesce** nhiều thay đổi đồng bộ. Cách này đúng khi đồng bộ *latest state* sang một Observable; **không** dùng để ghi đủ mọi event.

**Không suy quá mức:** nếu mỗi lần set ở các lượt event/đợt stabilization khác nhau, `toObservable` có thể phát cả ba giá trị. Điều không được bảo đảm là “một emission cho **mỗi** `set`” trong mọi timing/version/môi trường.

### 3.3. Sai: `computed` có thể được coi như bộ đếm sự kiện

```ts
const clicks = signal(0);
const label = computed(() => 'Tổng click: ' + clicks());

clicks.update(n => n + 1);
clicks.update(n => n + 1);
clicks.update(n => n + 1);

console.log(clicks()); // 3
```

Ở đây **trạng thái bộ đếm 3** có thể đúng nếu chỉ cần tổng số click đã được cập nhật đồng bộ. Nhưng từ một snapshot số `3` không thể biết **ba click xảy ra khi nào, do ai, payload là gì, server đã xử lý click nào**. Đừng nhầm “dùng Signal đếm click” với “Signal lưu đủ ba command”. Có thể giữ cả counter và event stream, mỗi cái có trách nhiệm riêng.

### 3.4. Sai: ghi state mới nhất rồi đọc khi xử lý queue

```ts
// Giả định có draft Signal và queue xử lý tuần tự:
const draft = signal({ productId: 'P-1', quantity: 1 });

// ANTI-PATTERN tư duy:
// queue$.pipe(concatMap(() => api.submit(draft())));
// Mỗi event chỉ giữ một tín hiệu "hãy submit", không mang payload.
```

Nếu click A xảy ra với quantity=1 nhưng lệnh A chỉ được xử lý sau khi draft đã đổi thành 2, việc đọc `draft()` ở **thời điểm xử lý** có thể khiến A gửi quantity=2. **Giải pháp:** chụp snapshot bất biến của dữ liệu nghiệp vụ ngay lúc **chấp nhận click**, đưa snapshot đó vào command payload.

## 4. Angular Signals, `computed`, `effect` và `toObservable` thực sự cam kết gì?

### 4.1. Signals là mô hình trạng thái và invalidation

Với `signal<T>`, mỗi lần `set/update` đưa ra một giá trị mới. Khi equality của Signal xác định “khác”, các reactive dependencies được thông báo dirty; Angular có thể ổn định nhiều writes trước khi effects/template xử lý. Signal **không tự tạo một notification object độc lập cho mọi write**.

```ts
const status = signal<'idle' | 'working' | 'done'>('idle');

status.set('working');
status.set('done');

// Trong lần đọc đồng bộ này:
console.log(status()); // 'done'
```

Nếu bạn cần **biết từng transition** `idle→working→done` cho audit, hãy phát hai event rõ nghĩa tại command boundary hoặc ghi event log riêng, thay vì hy vọng một observer của latest state tự nhận mọi bước.

### 4.2. Computed lazy/memoized càng không phải lịch sử

```ts
const number = signal(1);
let calculations = 0;

const double = computed(() => {
  calculations++;
  return number() * 2;
});

console.log(double()); // 2, calculations=1
number.set(2);
number.set(3);
console.log(double()); // 6; có thể chỉ tính lại một lần
```

Nếu không ai đọc `double()` giữa `set(2)` và `set(3)`, nó không cần tính kết quả trung gian **4**. Đây là tối ưu đúng của dẫn xuất state. Nếu consumer yêu cầu mỗi input 2,3 tương ứng một sự kiện xử lý, hãy bắt event trước khi state bị gộp.

### 4.3. `effect` dùng để đồng bộ side effect theo trạng thái, không phải audit

`effect` hữu ích cho đồng bộ với API không reactive, đo viewport, cập nhật canvas hoặc logging **snapshot trạng thái** có policy. Nhưng:

- Nó thường được Angular schedule theo vòng lifecycle/change detection, không có lời hứa chạy một lần trên mỗi write đồng bộ.
- Lần chạy đầu có thể xảy ra khi effect được thiết lập, không nhất thiết tương ứng với một lệnh người dùng mới.
- Dependencies được theo dõi động; một nhánh logic không đọc Signal có thể không trở thành dependency.
- Không dùng một effect ghi lại Signal để mô phỏng chuỗi sự kiện: dễ tạo vòng đồng bộ, stale computation hoặc multiple writers.

Với side effect phải thực hiện **đúng từng command** (đặc biệt mutation HTTP), nên đặt ở **command handler**, NgRx Effect từ action, hoặc event-processing service có ownership rõ.

### 4.4. So sánh cụ thể

| Primitive | Đặc tính quan sát | Có cam kết mọi intermediate event? |
| --- | --- | --- |
| `signal` | Giá trị hiện hành, equality/invalidation | **Không** |
| `computed` | Kết quả dẫn xuất lazy/memoized | **Không** |
| `effect` | Chạy theo dependency và lịch Angular | **Không** |
| `toObservable(signal)` | Observable các snapshots đã ổn định | **Không** |
| `Subject.next(event)` | Đẩy notification đến subscriber đang hoạt động | **Có với mỗi `next` ở subscriber hiện hành**, nhưng không durable |
| `ReplaySubject(N)` | Replay tối đa N notifications gần nhất | Chỉ lịch sử **trong buffer**, không toàn bộ |
| Durable event log | Lịch sử event đã commit theo storage policy | Có thể, tùy hợp đồng ghi/retention |

**Bẫy:** “Subject phát mỗi lần next” không có nghĩa hệ thống xử lý đủ nếu bạn dùng `switchMap`/`exhaustMap` để **cố tình hủy hoặc bỏ** inner work, hoặc nếu subscriber đã bị destroy. Cần xét **toàn pipeline**, không chỉ primitive đầu nguồn.

## 5. Subject, BehaviorSubject, ReplaySubject và `shareReplay`

### 5.1. `Subject`: event mới cho người đang lắng nghe

```ts
import { Subject } from 'rxjs';

interface Click {
  readonly button: 'save';
  readonly sequence: number;
}

const clicks$ = new Subject<Click>();
const observed: number[] = [];

clicks$.next({ button: 'save', sequence: 1 });
// Chưa có subscriber: event #1 không được giữ lại.

const subscription = clicks$.subscribe(
  event => observed.push(event.sequence)
);

clicks$.next({ button: 'save', sequence: 2 });
clicks$.next({ button: 'save', sequence: 3 });

console.log(observed); // [2, 3]
subscription.unsubscribe();
clicks$.next({ button: 'save', sequence: 4 });
console.log(observed); // [2, 3]
```

`Subject` là **hot event source** và không tự lưu notifications cho subscriber đến muộn. Nếu một service xử lý commands dùng Subject, cần khởi tạo subscription **trước khi** bất kỳ command nào được phát. Khi service destroy, commands sau đó không còn được xử lý qua subscriber đã đóng.

### 5.2. `BehaviorSubject` là state holder, không phải event history

```ts
import { BehaviorSubject } from 'rxjs';

const selectedTab$ = new BehaviorSubject<'home' | 'orders'>(
  'home'
);

selectedTab$.next('orders');
selectedTab$.next('home');

const lateValues: string[] = [];
const late = selectedTab$.subscribe(
  tab => lateValues.push(tab)
);

console.log(lateValues); // ['home'], chỉ current value.
late.unsubscribe();
```

Subscriber mới thấy **trạng thái mới nhất**. Nó không thể suy ra tab `orders` từng được chọn. Hơn nữa `BehaviorSubject.next(sameValue)` vẫn emit tại nguồn; nếu có `distinctUntilChanged` ở downstream, emission trùng sẽ bị bỏ. Dù chọn có phát từng event hay không, `BehaviorSubject` vẫn không thành **lịch sử bền vững**.

### 5.3. `ReplaySubject(bufferSize)` chỉ giữ một cửa sổ

```ts
import { ReplaySubject } from 'rxjs';

const recent$ = new ReplaySubject<string>(2);

recent$.next('event-A');
recent$.next('event-B');
recent$.next('event-C');

const received: string[] = [];
recent$.subscribe(value => received.push(value)).unsubscribe();

console.log(received); // ['event-B', 'event-C']
```

Replay hai phần tử **không đồng nghĩa đã xử lý event A** hoặc A tồn tại trong một bản ghi audit. `ReplaySubject` giữ buffer trong **bộ nhớ process hiện tại**; sau reload/crash, buffer mất nếu không có persistence riêng. Một số cấu hình dùng `windowTime` chỉ replay trong khoảng thời gian nhất định, không phải “mọi event từ đầu”.

### 5.4. `shareReplay(1)` là cache latest emission

```ts
import {
  Observable, shareReplay
} from 'rxjs';

declare const configFromServer$: Observable<{
  readonly theme: string;
}>;

const sharedConfig$ = configFromServer$.pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Ví dụ này giúp nhiều consumer dùng chung latest config khi source đang được share; **không** lưu mọi bản config đã từng có. Với `refCount:true`, subscription tới source có thể bị giải phóng khi không còn observers; replay cache cũng có lifecycle/reset semantics tùy nguồn/cấu hình. Không dùng `shareReplay(1)` làm queue giao dịch.

### 5.5. `scan` có thể tạo state từ events — nhưng phải chủ động giới hạn history

```ts
import { Subject, scan } from 'rxjs';

interface Movement {
  readonly delta: number;
}

const movements$ = new Subject<Movement>();
const balanceHistory: number[] = [];

const subscription = movements$.pipe(
  scan((balance, event) =>
    balance + event.delta, 100
  )
).subscribe(balance => balanceHistory.push(balance));

movements$.next({ delta: -10 });
movements$.next({ delta: +5 });

console.log(balanceHistory); // [90, 95]
subscription.unsubscribe();
```

`scan` tích lũy **state** từ từng event mà subscriber nhận. Nó không chứng minh events đã được lưu bền vững. Nếu sử dụng `scan((all, e) => [...all, e], [])` để chứa toàn bộ event history trong browser, memory tăng theo số sự kiện. Với UI chỉ cần N mục gần nhất, giới hạn buffer:

```ts
import { scan } from 'rxjs';

interface EventSummary {
  readonly id: string;
  readonly text: string;
}

const last20$ = events$.pipe(
  scan(
    (history, event: EventSummary) =>
      [...history, event].slice(-20),
    [] as ReadonlyArray<EventSummary>
  )
);
```

Ở đoạn này `events$` là một `Observable<EventSummary>` được cung cấp bởi event owner, không phải biến được tạo sẵn trong snippet. Buffer 20 mục **là history phục vụ UI**, không phải bằng chứng nghiệp vụ “đã xử lý tất cả events”. Các event cũ hơn bị loại khỏi UI theo chính sách hiển thị.

## 6. Operators có thể làm rơi event một cách hợp lệ hoặc gây lỗi nghiêm trọng

### 6.1. `distinctUntilChanged`: loại emission trùng theo equality

```ts
import {
  from, distinctUntilChanged, toArray
} from 'rxjs';

const observed: number[] = [];

from([5, 5, 6, 6, 5]).pipe(
  distinctUntilChanged(),
  toArray()
).subscribe(values => observed.push(...values));

console.log(observed); // [5, 6, 5]
```

Hữu ích khi state stream emit cùng giá trị nhiều lần và consumer không muốn tính lại. Nhưng **hai nút bấm Gửi** có cùng payload vẫn có thể là hai lần xử lý khác nhau. Nếu distinct theo `quantity`, sự kiện gửi lần thứ hai dễ bị bỏ. Hãy chỉ dedupe khi **business cho phép coi hai events tương đương** (ví dụ dedupe cùng message ID đã xử lý, không phải cùng quantity).

### 6.2. `debounceTime`: chỉ lấy event cuối sau khoảng yên

```ts
import {
  Subject, debounceTime
} from 'rxjs';

const typedText$ = new Subject<string>();

typedText$.pipe(
  debounceTime(250)
).subscribe(value => {
  // Tải kết quả tìm kiếm theo text đã ổn định.
});
```

Đây là lựa chọn tốt cho **search autocomplete latest query**, vì product thường **không cần GET cho mọi ký tự**. Nhưng đưa `debounceTime(250)` lên stream `submitOrder$` với hợp đồng “mỗi click phải được xem xét” sẽ **âm thầm bỏ lệnh** khi hai click quá gần nhau.

### 6.3. `throttleTime`, `auditTime`, `sampleTime` có chính sách chọn mẫu

| Operator | Hành vi khái quát | Dùng tốt cho | Không phù hợp nếu |
| --- | --- | --- | --- |
| `debounceTime(250)` | Chờ im lặng rồi lấy emission cuối | Tìm kiếm gõ phím | Mọi click thanh toán cần được xử lý |
| `throttleTime(250)` | Chỉ nhận theo cửa sổ giới hạn, cấu hình leading/trailing | Chống spam UI, pointer events | Cần đủ mọi command |
| `auditTime(250)` | Cuối cửa sổ phát giá trị gần nhất | Sampling UI/telemetry được phép mất mẫu | Cần audit từng event |
| `sampleTime(250)` | Lấy latest value theo nhịp timer khi có dữ liệu | Dashboard sampling | Cần giữ mọi transaction |
| `distinctUntilChanged` | Bỏ các giá trị liên tiếp được xem bằng nhau | State đã normalize | Hai events giống payload vẫn khác identity |

Chọn một trong các operators này có nghĩa bạn **định nghĩa chính sách loại bỏ/coalescing event**. Đừng đặt theo thói quen để “tối ưu” trước khi biết đó có phải luồng trạng thái hay luồng command.

### 6.4. `bufferTime` giữ một lô event, không được hiểu là “một event”

```ts
import {
  bufferTime, filter, mergeMap
} from 'rxjs';

const batches$ = events$.pipe(
  bufferTime(500),
  filter(batch => batch.length > 0)
);

// Giả định submitBatch nhận cả danh sách:
// batches$.pipe(concatMap(batch => api.submitBatch(batch)));
```

Ở đây mỗi batch chứa **tất cả events đã nhận trong cửa sổ 500 ms**, không chỉ latest event. Nhưng vẫn cần chính sách cho giới hạn kích thước batch, retry, duplicate IDs, HTTP status từng item và việc flush batch khi page đóng; một buffer trong RAM không tự bảo đảm gửi đủ sau crash.

### 6.5. `pairwise` không tạo ra lịch sử đã bị mất

```ts
import { pairwise, from } from 'rxjs';

from([1, 3]).pipe(
  pairwise()
).subscribe(([oldValue, newValue]) => {
  // Thấy cặp [1,3], không thể tự suy ra từng bước đi qua 2.
});
```

Nếu nguồn đã coalesce state 1 → 3, `pairwise` chỉ thấy [1,3]. Nó không thể tái tạo một event 2 đã không được phát. Đó là giới hạn thông tin, không phải thiếu một operator nào đó.

## 7. Higher-order mapping là **chính sách nghiệp vụ**, không chỉ là cú pháp RxJS

Giả sử các lệnh A, B, C xuất hiện khi tác vụ trước chưa hoàn thành. Bốn operators khác nhau trả lời bốn câu hỏi:

| Operator | A đang chạy, B tới | Giữ mọi command? | Ví dụ hợp đồng |
| --- | --- | --- | --- |
| `switchMap` | Hủy subscription A, bắt đầu B | **Không** cho inner result A | Tìm kiếm, latest-only preview |
| `concatMap` | Cho B chờ, chạy tuần tự | **Có khi queue không bị destroy/error và xử lý được** | Gửi từng thay đổi thứ tự quan trọng |
| `mergeMap` | Chạy A/B song song | **Có khi các inner không lỗi làm chết outer** | Tải tài nguyên theo ID độc lập |
| `exhaustMap` | Bị bỏ khi A còn active | **Không** | Chống double-click cho **một** submit đang chạy |

### 7.1. `switchMap` đúng với latest-wins

```ts
import {
  Subject, switchMap
} from 'rxjs';

const searchQueries$ = new Subject<string>();

const searchResults$ = searchQueries$.pipe(
  switchMap(query =>
    searchApi.getResults(query)
  )
);
```

`searchApi.getResults(query)` ở đây là adapter trả `Observable<SearchResult[]>`; snippet mô tả cơ chế, không khai báo backend. Query cũ bị hủy ở **subscription** khi query mới xuất hiện. Đúng nếu UI chỉ cần kết quả thuộc latest query.

**Không suy ra server đã ngừng việc:** unsubscribe HTTP không hoàn tác giao dịch server. Đối với GET cũ, chuyện đó chủ yếu ảnh hưởng tài nguyên; với POST tạo đơn, có thể khiến người dùng tưởng lệnh A đã bị hủy trong khi server đã xử lý A.

### 7.2. `concatMap` phù hợp khi phải xử lý theo thứ tự

```ts
import {
  Subject, concatMap
} from 'rxjs';

const submitCommands$ = new Subject<SubmitOrderCommand>();

const submitted$ = submitCommands$.pipe(
  concatMap(command =>
    orderApi.submit(command)
  )
);
```

Command A được subscribe trước; B chờ A hoàn thành rồi mới bắt đầu; C chờ tiếp. Nhưng **không tự có durability**: nếu component/store bị destroy khi B còn queue, B chưa chạy có thể mất. Nếu inner A error đi ra ngoài và làm terminate subscription, B/C cũng không được xử lý. Vì vậy cần **catchError bên trong mỗi inner** và policy lifecycle.

### 7.3. `mergeMap` là song song, không giữ thứ tự kết quả

```ts
import { mergeMap } from 'rxjs';

const loaded$ = ids$.pipe(
  mergeMap(id => getItem$(id), 4)
);
```

Snippet giả định `ids$:Observable<string>` và `getItem$(id):Observable<Item>`. Tham số `4` giới hạn tối đa bốn inner cùng lúc, nhưng **kết quả có thể về theo thứ tự khác input**. Với nghiệp vụ có dependencies giữa A/B, cần xác định có được song song không; dùng `mergeMap` chỉ vì nhanh có thể phá bất biến thứ tự.

### 7.4. `exhaustMap` cố tình bỏ events khi đang bận

```ts
import { exhaustMap } from 'rxjs';

const oneSubmit$ = submitButtonClicks$.pipe(
  exhaustMap(() => submitCurrentFormOnce$())
);
```

Đây là lựa chọn hợp lý nếu hợp đồng UX là **“khi submit đang chạy, bỏ mọi click khác”**. Nhưng nếu mỗi click tượng trưng một đơn độc lập, `exhaustMap` sẽ bỏ đơn B. Nếu form có thể đổi trong lúc A đang chạy, hãy quyết định B cần bị bỏ, xếp hàng hay thay thế — không tự áp một operator mà chưa định nghĩa.

### 7.5. Catch lỗi ở **inner** để không giết command stream

```ts
import { catchError, concatMap, map, of } from 'rxjs';

const outcomes$ = submitCommands$.pipe(
  concatMap(command =>
    orderApi.submit(command).pipe(
      map(receipt => ({
        kind: 'success' as const,
        command,
        receipt
      })),
      catchError(error => of({
        kind: 'failure' as const,
        command,
        error
      }))
    )
  )
);
```

Sau HTTP error của A, inner A phát một failure outcome rồi complete; `concatMap` tiếp tục command B. Nếu `catchError` ở ngoài `concatMap` trả một `of(failure)` rồi outer complete, B có thể bị bỏ. Đó là lỗi **event-processing lifecycle**, không chỉ UI error mapping.

## 8. Bài lab xuyên suốt: giữ latest draft nhưng xử lý từng yêu cầu

Giả sử một màn hình nội bộ cho phép nhân viên **gửi phiếu yêu cầu đặt hàng**. Chọn sản phẩm, nhập số lượng; mỗi lần bấm **Gửi phiếu** được coi là **một command riêng**. Đây là yêu cầu minh họa để phân biệt sự kiện, không có nghĩa hệ thống thanh toán thực phải chấp nhận double-click không giới hạn.

### 8.1. Hợp đồng của lab

| Mã | Given | When | Then |
| --- | --- | --- | --- |
| L1 | Draft quantity=1 | Click Gửi A | Command A có quantity=1 |
| L2 | A đang HTTP pending | Draft đổi thành 2, click Gửi B | Command B có quantity=2, không sửa A |
| L3 | A chưa hoàn tất | B tới | B xếp hàng, không được phát HTTP trước A |
| L4 | A success | A complete | HTTP B bắt đầu với payload đã chụp |
| L5 | A HTTP 500 | A failure được ghi | Queue vẫn xử lý B |
| L6 | Hai click cùng quantity | Bấm hai lần hợp lệ | Hai command khác ID, không `distinct` theo payload |
| L7 | Đang pending | UI đọc draft | Draft phản ánh thay đổi mới nhất, độc lập queue |
| L8 | Queue có 25 kết quả | Hiển thị recent | Chỉ 10 kết quả gần nhất; không gọi là audit log |
| L9 | Component bị destroy | HTTP pending | Client unsubscribe; pending commands trong RAM có thể mất |
| L10 | Response không hợp lệ | Server trả HTTP 200 sai schema | Failure của command đó, queue tiếp tục |

**Quy ước:** event command được xem là *accepted* khi handler xác thực draft và đưa vào hàng đợi trong Store còn sống. `pendingCount` là số command **chưa có kết quả** (bao gồm command đang HTTP và các command đang chờ). Bài này không cố mô phỏng một bộ queue bền vững sau crash.

### 8.2. Các tệp đề xuất

```text
src/app/order-request/
  order-request.model.ts
  order-request.api.ts
  order-request.store.ts
  order-request.component.ts
  order-request.store.spec.ts
  order-request.component.spec.ts
```

Không viết audit log bằng cách subscribe `draft Signal` rồi `JSON.stringify` mỗi lần render. Lịch sử event được giữ ở ranh giới **người dùng xác nhận command**, với thông tin identity riêng.

## 9. Domain model và HTTP adapter

### 9.1. Model: tách draft và accepted command

Tệp `order-request.model.ts`:

```ts
export interface OrderDraft {
  readonly productId: string;
  readonly quantity: number;
}

export interface SubmitOrderCommand {
  readonly commandId: number;
  readonly productId: string;
  readonly quantity: number;
  readonly acceptedAt: number;
}

export interface OrderReceipt {
  readonly receiptId: string;
  readonly commandId: number;
}

export type OrderOutcome =
  | {
      readonly kind: 'success';
      readonly command: SubmitOrderCommand;
      readonly receipt: OrderReceipt;
    }
  | {
      readonly kind: 'failure';
      readonly command: SubmitOrderCommand;
      readonly message: string;
    };

export interface QueueViewState {
  readonly pendingCount: number;
  readonly completedCount: number;
  readonly succeededCount: number;
  readonly failedCount: number;
  readonly recentOutcomes: ReadonlyArray<OrderOutcome>;
}

export const INITIAL_QUEUE_STATE: QueueViewState = {
  pendingCount: 0,
  completedCount: 0,
  succeededCount: 0,
  failedCount: 0,
  recentOutcomes: []
};

export function isValidDraft(draft: OrderDraft): boolean {
  return draft.productId.trim().length > 0 &&
    Number.isSafeInteger(draft.quantity) &&
    draft.quantity >= 1 &&
    draft.quantity <= 99;
}
```

Phân biệt:

- `OrderDraft`: state mới nhất, thay nhiều lần được; không cần emit một event cho từng phím gõ.
- `SubmitOrderCommand`: bản ghi **bất biến** chụp đúng một click được chấp nhận; có ID riêng và timestamp.
- `OrderOutcome`: kết quả xử lý một command; có thể success hoặc failure.
- `QueueViewState`: snapshot tiến độ và 10 outcomes gần đây, **không** là durable event log.

`commandId` trong lab chỉ là số monotonic **trong một Store instance** để kiểm thứ tự và mapping. **Không dùng nó làm idempotency key toàn hệ thống**: khi reload, worker mới hoặc nhiều thiết bị cùng hoạt động có thể trùng ID. Phần kiến trúc production sẽ dùng ID toàn cục do client/backend cấp theo hợp đồng.

### 9.2. HTTP adapter có runtime validation

Tệp `order-request.api.ts`:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, Observable } from 'rxjs';
import type {
  OrderReceipt, SubmitOrderCommand
} from './order-request.model';

function parseReceipt(
  payload: unknown,
  commandId: number
): OrderReceipt {
  if (
    payload === null ||
    typeof payload !== 'object' ||
    Array.isArray(payload)
  ) {
    throw new Error('Invalid receipt body');
  }

  const record = payload as Record<string, unknown>;

  const receiptId = record['receiptId'];
  const returnedCommandId = record['commandId'];

  if (
    typeof receiptId !== 'string' ||
    receiptId.trim().length === 0 ||
    returnedCommandId !== commandId
  ) {
    throw new Error('Receipt does not match command');
  }

  return {
    receiptId,
    commandId
  };
}

@Injectable({ providedIn: 'root' })
export class OrderRequestApi {
  private readonly http = inject(HttpClient);

  submit(
    command: SubmitOrderCommand
  ): Observable<OrderReceipt> {
    return this.http.post<unknown>(
      '/api/order-requests',
      {
        commandId: command.commandId,
        productId: command.productId,
        quantity: command.quantity
      }
    ).pipe(
      map(payload => parseReceipt(payload, command.commandId))
    );
  }
}
```

**Giới hạn của generic TypeScript:** `HttpClient.post<OrderReceipt>` không validate response JSON tại runtime. Adapter dùng `post<unknown>`, xác minh ID của response thuộc command đã gửi, và tạo một object `OrderReceipt` mới. Nếu backend trả HTTP 200 với receipt ID thuộc command khác, API sẽ error; service xử lý thất bại riêng lệnh đó mà không nhầm success.

### 9.3. Vì sao không dùng một `latestOrderResponse Signal` làm event log?

Nếu lệnh A, B đều hoàn tất, một Signal `latestReceipt` chỉ giữ **receipt gần nhất**. Nó có thể dùng cho UI “đơn vừa gửi”, nhưng **không** chứng minh A đã thành công, B đã thất bại hay thứ tự nào đã xử lý. `QueueViewState.recentOutcomes` giữ lịch sử 10 kết quả *cho giao diện*, còn backend cần lưu bản ghi đầy đủ nếu có yêu cầu audit.

## 10. Service Angular: Signal state và Subject command stream

Tệp `order-request.store.ts` — mã đầy đủ:

```ts
import {
  DestroyRef, Injectable, computed, inject, signal
} from '@angular/core';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  Subject, catchError, concatMap, map, of
} from 'rxjs';

import { OrderRequestApi } from './order-request.api';
import {
  INITIAL_QUEUE_STATE, isValidDraft
} from './order-request.model';
import type {
  OrderDraft, OrderOutcome, QueueViewState,
  SubmitOrderCommand
} from './order-request.model';

@Injectable()
export class OrderRequestStore {
  private readonly api = inject(OrderRequestApi);
  private readonly destroyRef = inject(DestroyRef);

  private readonly draftState = signal<OrderDraft>({
    productId: 'P-1',
    quantity: 1
  });
  readonly draft = this.draftState.asReadonly();

  private readonly queueState =
    signal<QueueViewState>(INITIAL_QUEUE_STATE);
  readonly queue = this.queueState.asReadonly();

  private readonly commands$ =
    new Subject<SubmitOrderCommand>();
  private nextCommandId = 0;

  readonly canSubmit = computed(() =>
    isValidDraft(this.draft())
  );
  readonly isBusy = computed(() =>
    this.queue().pendingCount > 0
  );
  readonly latestOutcome = computed(() => {
    const history = this.queue().recentOutcomes;
    return history.length ? history[history.length - 1] : null;
  });

  constructor() {
    // Subscription được thiết lập trước khi UI gọi submit().
    this.commands$.pipe(
      concatMap(command =>
        this.api.submit(command).pipe(
          map((receipt): OrderOutcome => ({
            kind: 'success',
            command,
            receipt
          })),
          // Catch lỗi mỗi HTTP inner để A failure không hủy B.
          catchError(() => of<OrderOutcome>({
            kind: 'failure',
            command,
            message: 'Không gửi được phiếu yêu cầu.'
          }))
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(outcome => {
      this.queueState.update(current => ({
        pendingCount: current.pendingCount - 1,
        completedCount: current.completedCount + 1,
        succeededCount: current.succeededCount +
          (outcome.kind === 'success' ? 1 : 0),
        failedCount: current.failedCount +
          (outcome.kind === 'failure' ? 1 : 0),
        recentOutcomes: [
          ...current.recentOutcomes,
          outcome
        ].slice(-10)
      }));
    });
  }

  setProductId(raw: string): void {
    const productId = raw.trim();
    this.draftState.update(previous =>
      previous.productId === productId
        ? previous
        : { ...previous, productId }
    );
  }

  setQuantity(quantity: number): void {
    this.draftState.update(previous =>
      previous.quantity === quantity
        ? previous
        : { ...previous, quantity }
    );
  }

  submit(): SubmitOrderCommand | null {
    const draft = this.draftState();
    if (!isValidDraft(draft)) return null;

    // Snapshot của intent tại THỜI ĐIỂM click, không đọc
    // draft() sau khi lệnh đã nằm trong queue.
    const command: SubmitOrderCommand = {
      commandId: ++this.nextCommandId,
      productId: draft.productId,
      quantity: draft.quantity,
      acceptedAt: Date.now()
    };

    // Đếm cả lệnh chờ, không chỉ HTTP đang active.
    this.queueState.update(current => ({
      ...current,
      pendingCount: current.pendingCount + 1
    }));

    this.commands$.next(command);
    return command;
  }
}
```

### 10.1. Phân tích dòng dữ liệu của Store

```text
Draft Signal product=P-1, quantity=1
      |
      v
Click Gửi -> submit() -> immutable command A (#1,qty=1)
      |                   |
      |                   +--> pendingCount++
      |                   +--> commands$.next(A)
      |
Change draft quantity=2
      |
      v
Click Gửi -> immutable command B (#2,qty=2)
                          |
                          +--> pendingCount++
                          +--> commands$.next(B)
                                |
                                v
                        concatMap queue
                          A POST first
                          B waits
                                |
                                v
                        success/failure outcome
                                |
                                v
                        QueueViewState Signal
                        pending--; recent append
```

`draft` phản ánh **mức hiện tại**, còn `commands$` phản ánh **các intent đã phát**. Không có code nào biến `draft()` thành command ở thời điểm HTTP được subscribe. A luôn mang quantity=1 ngay cả khi B đã cập nhật draft quantity=2 trước khi A hoàn thành.

### 10.2. Bất biến của `QueueViewState`

Khi Store còn sống, không có lỗi runtime phá pipeline và mỗi HTTP inner phát một receipt hoặc error:

```text
acceptedCount = nextCommandId
pendingCount  = acceptedCount - completedCount
completedCount = succeededCount + failedCount
pendingCount >= 0
recentOutcomes.length <= 10
```

Số `pendingCount` gồm cả **command đang xếp hàng** và command đang HTTP. Người dùng có thể gửi B khi A pending; hiển thị “Đang có 2 yêu cầu chưa có kết quả” là đúng, dù HttpClient mới phát POST cho A.

Không hiển thị `recentOutcomes.length` là “tổng số yêu cầu đã xử lý”: khi vượt 10, array này bị cắt. Sử dụng `completedCount` để hiển thị tổng **trong lifetime hiện tại**; để thống kê lịch sử toàn hệ thống cần backend.

### 10.3. Điểm còn thiếu nếu dùng cho tác vụ thật

Ví dụ **cố ý không có** persistent queue, dedupe click vô ý, timeout, retry tự động, giới hạn queue, global idempotency key và cơ chế xác minh trạng thái sau mất mạng. Đối với phiếu đặt hàng thực tế, phải định nghĩa policy:

`failedCount` trong Store của lab là số **lần xử lý ở client đã cho failure outcome**, không phải bằng chứng mọi business transaction tương ứng đã bị backend từ chối. Đặc biệt, HTTP status 0 có thể xảy ra sau khi server commit nhưng trước khi client nhận ACK. Với nghiệp vụ thật, cần một kết quả riêng như `unknown/needsReconciliation` và đối chiếu receipt server, không gắn nhãn “đơn chắc chắn thất bại” chỉ từ lỗi mạng.

- Có thực sự chấp nhận **hai click** tương đương thành **hai phiếu** không?
- Nếu user đóng tab trước khi POST B bắt đầu, có muốn B tồn tại sau reload không?
- Nếu network đứt sau khi server commit, client biết thành công hay thất bại?
- Nếu retry B, làm sao tránh server tạo thêm phiếu?

Khi những câu trả lời này quan trọng, **nâng cấp kiến trúc**, không chỉ thay `concatMap` bằng một operator khác.

## 11. Component: nút click là event, draft là state

Tệp `order-request.component.ts`:

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { OrderRequestStore } from './order-request.store';

@Component({
  selector: 'app-order-request',
  standalone: true,
  providers: [OrderRequestStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main>
      <h1>Gửi phiếu yêu cầu</h1>

      <label for="product">Sản phẩm</label>
      <input id="product"
             [value]="store.draft().productId"
             (input)="onProduct($event)" />

      <label for="quantity">Số lượng</label>
      <input id="quantity"
             type="number"
             min="1" max="99"
             [value]="store.draft().quantity"
             (input)="onQuantity($event)" />

      <p>
        Bản nháp mới nhất:
        {{ store.draft().productId }} × {{ store.draft().quantity }}
      </p>

      <button type="button"
              [disabled]="!store.canSubmit()"
              (click)="store.submit()">
        Gửi phiếu
      </button>

      <p role="status">
        Đang chờ kết quả: {{ store.queue().pendingCount }}
      </p>
      <p>Đã xử lý: {{ store.queue().completedCount }}</p>
      <p>Thành công: {{ store.queue().succeededCount }}</p>
      <p>Thất bại: {{ store.queue().failedCount }}</p>

      <h2>10 kết quả xử lý gần đây</h2>
      <ol>
        @for (
          outcome of store.queue().recentOutcomes;
          track outcome.command.commandId
        ) {
          <li>
            #{{ outcome.command.commandId }}:
            {{ outcome.command.quantity }}
            {{ outcome.kind === 'success' ? 'Đã nhận' : 'Lỗi' }}
          </li>
        }
      </ol>
    </main>
  `
})
export class OrderRequestComponent {
  readonly store = inject(OrderRequestStore);

  onProduct(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.store.setProductId(input.value);
  }

  onQuantity(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.store.setQuantity(Number(input.value));
  }
}
```

**Không disable Gửi chỉ vì `isBusy()` trong lab này**: L3 yêu cầu B được xếp hàng khi A đang pending. Nếu sản phẩm muốn **chống double-click** và chỉ chấp nhận một request tại một thời điểm, hãy đổi acceptance criteria, disable nút lúc pending hoặc dùng `exhaustMap`; không vừa tuyên bố “mọi click đều quan trọng” vừa âm thầm drop chúng.

Component chỉ đọc Signals để render, và gọi `store.submit()` trong handler click. Không có `effect(() => store.submit())` hoặc subscription tới draft để tự phát POST.

### 11.1. Provider scope và lifecycle

Store được provide trong component. Khi component destroy, `takeUntilDestroyed` unsubscribes từ stream; POST đang pending phía client có thể bị hủy subscription và **các command chưa subscribe HTTP có thể bị bỏ**. Với form yêu cầu đặt hàng có trách nhiệm bền vững, không nên để hàng đợi quan trọng chỉ ở lifetime component này. Cần một durable boundary ở backend hoặc service có chính sách owner/persistence rõ.

### 11.2. Vì sao không coi `recentOutcomes` là lịch sử giao dịch?

`recentOutcomes` chỉ có tối đa 10 bản ghi; nó mất khi component destroy/reload. Nó lưu outcome khi HTTP hoàn tất, **không lưu toàn bộ accepted events từ khi bắt đầu**. Hai command có thể được chấp nhận, nhưng nếu tab bị đóng trước khi B gửi, queue không có chứng nhận server đã nhận B. **Lịch sử hiệu lực** phải được xác nhận bởi hệ thống lưu trữ có durability, không phải một mảng trong Signal.

## 12. Integration tests: hai click phải tạo hai commands, không biến thành latest state

Test dùng `HttpTestingController` thay backend HTTP thật. Không cần `setTimeout`, không chờ mạng. Đặc biệt, phải **giữ POST A pending** trong lúc phát click B, để chứng minh B nằm trong queue và payload không bị đọc từ draft mới nhất.

### 12.1. Cấu hình TestBed

Tệp `order-request.store.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { OrderRequestStore } from './order-request.store';

describe('OrderRequestStore: event != current draft', () => {
  let store: OrderRequestStore;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        OrderRequestStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(OrderRequestStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  function expectPost() {
    return http.expectOne(request =>
      request.method === 'POST' &&
      request.url === '/api/order-requests'
    );
  }

  function expectNoPost(): void {
    http.expectNone(request =>
      request.method === 'POST' &&
      request.url === '/api/order-requests'
    );
  }

  // Các test dưới được đặt trong cùng describe này.
});
```

`provideHttpClient()` phải đứng **trước** `provideHttpClientTesting()`. `expectOne` phải match **đúng một POST**, giúp phát hiện duplicate request nếu có. `http.verify({ignoreCancelled:true})` không thay việc chủ động kiểm tra `request.cancelled` ở test lifecycle.

### 12.2. Hai accepted commands giữ đúng payload riêng

```ts
it('gửi A quantity=1 rồi B quantity=2: xử lý tuần tự', () => {
  store.setProductId('P-1');
  store.setQuantity(1);

  const commandA = store.submit()!;
  expect(commandA.quantity).toBe(1);
  expect(store.queue().pendingCount).toBe(1);
  const requestA = expectPost();

  expect(requestA.request.body).toEqual({
    commandId: commandA.commandId,
    productId: 'P-1',
    quantity: 1
  });

  // A vẫn pending; người dùng thay draft rồi submit tiếp.
  store.setQuantity(2);
  const commandB = store.submit()!;
  expect(commandB.quantity).toBe(2);
  expect(commandB.commandId).toBe(commandA.commandId + 1);
  expect(store.draft().quantity).toBe(2);
  expect(store.queue().pendingCount).toBe(2);

  // B chưa có HTTP: nằm trong concatMap queue.
  expectNoPost();

  requestA.flush({
    receiptId: 'R-A',
    commandId: commandA.commandId
  });

  expect(store.queue().pendingCount).toBe(1);
  expect(store.queue().completedCount).toBe(1);
  expect(store.queue().recentOutcomes[0].kind)
    .toBe('success');

  // Sau A complete, B mới được subscribe với payload B.
  const requestB = expectPost();
  expect(requestB.request.body).toEqual({
    commandId: commandB.commandId,
    productId: 'P-1',
    quantity: 2
  });

  requestB.flush({
    receiptId: 'R-B',
    commandId: commandB.commandId
  });

  expect(store.queue().pendingCount).toBe(0);
  expect(store.queue().completedCount).toBe(2);
  expect(store.queue().succeededCount).toBe(2);
  expect(store.queue().failedCount).toBe(0);
  expect(store.queue().recentOutcomes.map(
    outcome => outcome.command.quantity
  )).toEqual([1, 2]);
});
```

Test này bắt cả hai lỗi thường gặp: **B bị gộp mất khi draft đổi nhanh**, hoặc **A bị đọc lại từ draft và gửi quantity=2**. Nếu chỉ assert draft() cuối là 2, cả hai bugs sẽ đi qua.

### 12.3. Lệnh A lỗi nhưng B vẫn được xử lý

```ts
it('HTTP 500 của A không làm mất command B đã xếp hàng', () => {
  store.setQuantity(1);
  const commandA = store.submit()!;
  const requestA = expectPost();

  store.setQuantity(2);
  const commandB = store.submit()!;
  expectNoPost(); // B chưa bắt đầu.

  requestA.flush(
    { internal: 'Sensitive stack trace' },
    { status: 500, statusText: 'Server Error' }
  );

  expect(store.queue().failedCount).toBe(1);
  expect(store.queue().pendingCount).toBe(1);
  expect(store.queue().recentOutcomes[0].kind)
    .toBe('failure');

  const requestB = expectPost();
  expect(requestB.request.body.commandId)
    .toBe(commandB.commandId);
  expect(requestB.request.body.quantity).toBe(2);

  requestB.flush({
    receiptId: 'R-B',
    commandId: commandB.commandId
  });

  expect(store.queue().completedCount).toBe(2);
  expect(store.queue().failedCount).toBe(1);
  expect(store.queue().succeededCount).toBe(1);
  expect(store.queue().pendingCount).toBe(0);

  // Command A vẫn có identity trong outcome lỗi.
  expect(store.queue().recentOutcomes[0].command.commandId)
    .toBe(commandA.commandId);
});
```

Nếu `catchError` ở ngoài `concatMap`, sau A error subscription commands có thể kết thúc và B **không** được gửi. Test sẽ fail tại `expectPost()` cho B. Đây là ví dụ điển hình phải kiểm **cả state và HTTP side effect**, không chỉ message error.

### 12.4. Hai click cùng payload vẫn có hai identity

```ts
it('hai click cùng quantity vẫn là hai commands riêng', () => {
  store.setQuantity(3);

  const first = store.submit()!;
  const firstPost = expectPost();

  const second = store.submit()!;
  expect(second.commandId).not.toBe(first.commandId);
  expect(first.quantity).toBe(3);
  expect(second.quantity).toBe(3);
  expect(store.queue().pendingCount).toBe(2);
  expectNoPost();

  firstPost.flush({
    receiptId: 'R-1',
    commandId: first.commandId
  });

  const secondPost = expectPost();
  expect(secondPost.request.body.quantity).toBe(3);
  secondPost.flush({
    receiptId: 'R-2',
    commandId: second.commandId
  });

  expect(store.queue().completedCount).toBe(2);
});
```

Nếu product contract muốn chống double-click trong 500 ms, bài test phải đổi: lệnh thứ hai **không được accepted**. Ở lab hiện tại, hai click được accepted nên hai command IDs phải khác. **Không sử dụng equality của payload để tự suy ra idempotency.**

### 12.5. Input không hợp lệ không biến thành event

```ts
it('quantity ngoài phạm vi không tạo command hay POST', () => {
  store.setQuantity(0);
  expect(store.canSubmit()).toBeFalse();
  expect(store.submit()).toBeNull();
  expect(store.queue().pendingCount).toBe(0);

  store.setQuantity(100);
  expect(store.submit()).toBeNull();

  store.setQuantity(1.5);
  expect(store.submit()).toBeNull();

  store.setProductId('   ');
  store.setQuantity(2);
  expect(store.submit()).toBeNull();

  expectNoPost();
});
```

Validation diễn ra **trước** khi tăng ID/`pendingCount` và phát command. Một sự kiện click vật lý không nhất thiết là một command nghiệp vụ hợp lệ; **accepted event** có thể ít hơn raw clicks theo policy.

### 12.6. HTTP 200 nhưng receipt không đúng command

```ts
it('receipt sai commandId là failure, không chặn command kế', () => {
  const first = store.submit()!;
  const firstPost = expectPost();
  const second = store.submit()!;

  firstPost.flush({
    receiptId: 'R-WRONG',
    commandId: 999
  });

  expect(store.queue().failedCount).toBe(1);
  const secondPost = expectPost();
  secondPost.flush({
    receiptId: 'R-OK',
    commandId: second.commandId
  });

  expect(store.queue().completedCount).toBe(2);
  expect(store.queue().succeededCount).toBe(1);
  expect(store.queue().recentOutcomes[0].command.commandId)
    .toBe(first.commandId);
});
```

HTTP 200 ở transport không đủ để coi một event đã xử lý thành công. Receipt không khớp ID có thể là lỗi backend/correlation và cần được log ở tầng observability phù hợp, không tự ghép cho command hiện hành.

### 12.7. Hiển thị 10 outcomes gần nhất, vẫn giữ counters

```ts
it('recentOutcomes bounded 10 nhưng completedCount là 12', () => {
  for (let i = 1; i <= 12; i++) {
    const command = store.submit()!;
    expectPost().flush({
      receiptId: 'R-' + String(i),
      commandId: command.commandId
    });
  }

  expect(store.queue().completedCount).toBe(12);
  expect(store.queue().succeededCount).toBe(12);
  expect(store.queue().recentOutcomes.length).toBe(10);
  expect(store.queue().recentOutcomes[0].command.commandId)
    .toBe(3);
  expect(store.queue().recentOutcomes[9].command.commandId)
    .toBe(12);
});
```

Ở test này 12 HTTP hoàn tất liên tiếp nên không còn queue pending. UI recent list chỉ giữ event IDs 3..12; command #1/#2 **không còn trong UI**, nhưng counters vẫn phản ánh số đã xử lý trong instance. Điều đó minh họa **bounded projection ≠ đầy đủ lịch sử**.

## 13. Angular component tests: nút Gửi thật và lifecycle

Tệp `order-request.component.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { OrderRequestComponent } from './order-request.component';

describe('OrderRequestComponent UI', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [OrderRequestComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));

  function expectPost() {
    return http.expectOne(req =>
      req.method === 'POST' &&
      req.url === '/api/order-requests'
    );
  }

  it('click hai lần không đồng nhất với latest draft', () => {
    const fixture = TestBed.createComponent(OrderRequestComponent);
    fixture.detectChanges();
    const store = fixture.componentInstance.store;
    const quantityInput = fixture.nativeElement
      .querySelector('#quantity') as HTMLInputElement;
    const sendButton = fixture.nativeElement
      .querySelector('button') as HTMLButtonElement;

    expect(quantityInput.value).toBe('1');
    sendButton.click();
    const first = expectPost();
    expect(first.request.body.quantity).toBe(1);

    quantityInput.value = '2';
    quantityInput.dispatchEvent(new Event('input'));
    sendButton.click();

    expect(store.draft().quantity).toBe(2);
    expect(store.queue().pendingCount).toBe(2);
    http.expectNone(req =>
      req.method === 'POST' &&
      req.url === '/api/order-requests'
    );

    first.flush({
      receiptId: 'R-1',
      commandId: first.request.body.commandId
    });
    const second = expectPost();
    expect(second.request.body.quantity).toBe(2);
    second.flush({
      receiptId: 'R-2',
      commandId: second.request.body.commandId
    });

    fixture.detectChanges();
    expect(store.queue().pendingCount).toBe(0);
    expect(fixture.nativeElement.textContent)
      .toContain('Đã xử lý: 2');
    fixture.destroy();
  });

  it('destroy owner unsubscribe in-flight POST phía client', () => {
    const fixture = TestBed.createComponent(OrderRequestComponent);
    const store = fixture.componentInstance.store;

    store.submit();
    const pending = expectPost();
    expect(pending.cancelled).toBeFalse();

    fixture.destroy();
    expect(pending.cancelled).toBeTrue();
  });
});
```

Test destroy **không** kết luận server đã rollback POST. Hãy đọc nó như một cảnh báo thiết kế: nếu phiếu là giao dịch quan trọng, component-scoped queue có thể mất lệnh sau navigation, cần backend acknowledgement và durable queue/ownership khác.

### 13.1. Hành vi bất đồng bộ không cần UI update trên từng draft emission

Trong test, `store.draft().quantity` thay đổi ngay khi user nhập, nên template được đánh dấu cập nhật. Nhưng HTTP POST #2 vẫn chờ #1 theo `concatMap`. Đó là **hai lịch xử lý khác nhau**: một bên render snapshot, một bên thực thi chuỗi accepted commands. Không nên dùng `ChangeDetectorRef.detectChanges()` như cơ chế kích hoạt POST.

## 14. Marble tests: quan sát chính xác event nào được giữ hoặc bỏ

`TestScheduler` cho phép mô phỏng thời gian ảo, không cần chờ `setTimeout` thật. Với stream command, các assertions nên kiểm **notification output** và **subscription lifecycle**, không cần spy tên operator.

### 14.1. `concatMap` giữ A, B, C theo thứ tự dù đến gần nhau

Tệp `event-mapping.spec.ts`:

```ts
import { TestScheduler } from 'rxjs/testing';
import {
  concatMap, switchMap
} from 'rxjs';

describe('state latest versus every event', () => {
  it('concatMap xử lý đủ A, B, C theo thứ tự', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      // A tại frame 0, B tại 2, C tại 4.
      const commands = hot('a-b-c---|', {
        a: 'A', b: 'B', c: 'C'
      });

      // Mỗi request emit sau 2 frames, complete frame kế.
      const output = commands.pipe(
        concatMap(id => cold('--x|', { x: id }))
      );

      expectObservable(output).toBe('--a--b--c|', {
        a: 'A', b: 'B', c: 'C'
      });
    });
  });
});
```

Diễn giải thời gian:

```text
frame 0: A bắt đầu
frame 2: B tới (xếp hàng), A emit
frame 3: A complete, B bắt đầu
frame 4: C tới (xếp hàng)
frame 5: B emit
frame 6: B complete, C bắt đầu
frame 8: C emit
frame 9: C complete
```

Stream đầu vào có ba events, stream output có ba kết quả theo thứ tự. **Đây là test xử lý trong RAM khi subscriber sống**, không chứng minh persistence.

### 14.2. `switchMap` giữ latest result và hủy A/B

```ts
it('switchMap cố ý bỏ result A/B khi C đến', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const commands = hot('a-b-c---|', {
      a: 'A', b: 'B', c: 'C'
    });

    const requestA = cold('---x|', { x: 'A' });
    const requestB = cold('---x|', { x: 'B' });
    const requestC = cold('---x|', { x: 'C' });

    const output = commands.pipe(
      switchMap(id =>
        id === 'A' ? requestA :
        id === 'B' ? requestB : requestC
      )
    );

    expectObservable(output).toBe('-------c|', {
      c: 'C'
    });
    expectSubscriptions(requestA.subscriptions).toBe('^-!');
    expectSubscriptions(requestB.subscriptions).toBe('--^-!');
    expectSubscriptions(requestC.subscriptions).toBe('----^---!');
  });
});
```

A được subscribe ở frame 0, bị hủy frame 2; B subscribe frame 2, bị hủy frame 4; C subscribe frame 4 và emit frame 7. Nếu yêu cầu nghiệp vụ là “chỉ hiển thị kết quả tìm kiếm C”, test pass và đúng. Nếu A/B là **hai phiếu gửi**, test này là bằng chứng `switchMap` không đáp ứng contract “mọi phiếu phải được xử lý”.

### 14.3. Test event count không phải test current state

```ts
import { Subject } from 'rxjs';

it('Subject phát đủ ba sự kiện cho subscriber hiện hành', () => {
  const events$ = new Subject<number>();
  const received: number[] = [];
  const subscription = events$.subscribe(
    value => received.push(value)
  );

  events$.next(1);
  events$.next(2);
  events$.next(3);

  expect(received).toEqual([1, 2, 3]);
  subscription.unsubscribe();
});
```

Nếu chỉ có `signal(3)`, test không thể suy ra nó đến từ ba events 1,2,3. Khi test một flow yêu cầu đủ events, hãy kiểm chính **event IDs/payloads** thay vì chỉ state cuối.

### 14.4. Test unsubscribe và buffered commands

Một `concatMap` có thể xếp hàng trong bộ nhớ khi A còn pending. Nếu subscriber unsubscribe, các inner và queue chưa xử lý bị giải phóng:

```ts
import {
  Subject, concatMap, NEVER, finalize
} from 'rxjs';

it('unsubscribe khiến lệnh đã queue nhưng chưa chạy bị mất', () => {
  const commands$ = new Subject<number>();
  const started: number[] = [];
  let finalizeCount = 0;

  const subscription = commands$.pipe(
    concatMap(id => {
      started.push(id);
      return NEVER.pipe(
        finalize(() => finalizeCount++)
      );
    })
  ).subscribe();

  commands$.next(1);
  commands$.next(2);

  expect(started).toEqual([1]); // #2 đang queue.
  subscription.unsubscribe();

  expect(finalizeCount).toBe(1); // Inner #1 bị teardown.
  expect(started).toEqual([1]); // #2 chưa từng chạy.
});
```

Đây là một test có tính kiến trúc: `concatMap` **giữ thứ tự khi còn sống**, nhưng **không là durable queue**. Khi logout, component destroy hoặc app crash, cần xác định hậu quả. Không ghi “không bao giờ mất event” chỉ vì dùng `concatMap`.

### 14.5. Test đủ notification khác test effect concurrency

Marble test có thể chứng minh flattening ở RxJS; `HttpTestingController` mới chứng minh URL/method/body của lệnh thực. Với NgRx, reducer unit tests bảo vệ identity/immutable state acceptance; backend integration tests kiểm transaction/idempotency. **Không một tầng nào thay được tất cả tầng còn lại.**

## 15. NgRx Store: State là snapshot, Actions là event stream

### 15.1. Store không phải danh sách actions đã dispatch

NgRx Store giữ **trạng thái hiện hành của feature** được reducers cập nhật từ actions. `store.select` hoặc `store.selectSignal` đọc giá trị dẫn xuất từ state; chúng không phát lại **toàn bộ các actions** đã xảy ra.

```ts
import {
  createAction, createReducer, on, props
} from '@ngrx/store';

export const valueChanged = createAction(
  '[Editor] Value Changed',
  props<{ value: number }>()
);

interface EditorState {
  readonly value: number;
}

const initialEditorState: EditorState = { value: 0 };

export const editorReducer = createReducer(
  initialEditorState,
  on(valueChanged, (state, { value }) => ({
    ...state,
    value
  }))
);
```

Dispatch `valueChanged(1)`, `valueChanged(2)`, `valueChanged(3)` sẽ để state cuối có `value=3`. Một selector chỉ đọc `value` **không** chứa ba lần dispatch. NgRx reducers đã được gọi lần lượt với mỗi action theo quy trình Store, nhưng **trạng thái cuối chỉ là projection** nếu reducer không lưu history.

### 15.2. NgRx Actions và Effects dùng cho commands

Định nghĩa các actions mang **command payload được chụp tại click**, không chỉ mang một cờ “gửi dữ liệu hiện có”:

```ts
import { createAction, props } from '@ngrx/store';
import type {
  SubmitOrderCommand, OrderReceipt
} from './order-request.model';

export const orderSubmitRequested = createAction(
  '[Order Page] Submit Requested',
  props<{ command: SubmitOrderCommand }>()
);

export const orderSubmitSucceeded = createAction(
  '[Order API] Submit Succeeded',
  props<{
    command: SubmitOrderCommand;
    receipt: OrderReceipt;
  }>()
);

export const orderSubmitFailed = createAction(
  '[Order API] Submit Failed',
  props<{
    command: SubmitOrderCommand;
    message: string;
  }>()
);
```

Component/facade phải cấp **commandId** và chụp product/quantity ngay lúc intent được chấp nhận:

```ts
// Giả định là method của một command factory/facade.
submitDraft(draft: OrderDraft): void {
  if (!isValidDraft(draft)) return;

  const command: SubmitOrderCommand = {
    commandId: ++this.nextCommandId,
    productId: draft.productId,
    quantity: draft.quantity,
    acceptedAt: Date.now()
  };

  this.store.dispatch(orderSubmitRequested({ command }));
}
```

Snippet `submitDraft` minh họa method trong một class có `nextCommandId` và `store:Store` đã được khởi tạo. Không đặt nó là function tự do rồi dùng `this`. Những field này thuộc facade/command owner; reducer không tạo ID ngẫu nhiên hoặc thực hiện HTTP side effects.

### 15.3. NgRx Effects xử lý từng action bằng `concatMap`

Tệp `order-request.effects.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import {
  Actions, createEffect, ofType
} from '@ngrx/effects';
import {
  catchError, concatMap, map, of
} from 'rxjs';
import { OrderRequestApi } from './order-request.api';
import {
  orderSubmitRequested,
  orderSubmitSucceeded,
  orderSubmitFailed
} from './order-request.actions';

@Injectable()
export class OrderRequestEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(OrderRequestApi);

  readonly submit$ = createEffect(() =>
    this.actions$.pipe(
      ofType(orderSubmitRequested),
      concatMap(({ command }) =>
        this.api.submit(command).pipe(
          map(receipt =>
            orderSubmitSucceeded({ command, receipt })
          ),
          catchError(() =>
            of(orderSubmitFailed({
              command,
              message: 'Không gửi được phiếu yêu cầu.'
            }))
          )
        )
      )
    )
  );
}
```

**Khác với đọc latest Store state:** Effect không gọi `store.selectSignal(selectDraft)()` khi A cuối cùng bắt đầu HTTP. Nó dùng chính `command` trong action đã dispatch ở thời điểm click. Như vậy queue A/B vẫn giữ payload độc lập.

**Scope:** Effect phải được đăng ký trước khi những actions cần xử lý được dispatch. NgRx `Actions` là stream của actions đang diễn ra trong app; **không phải durable queue tự replay cho một Effect đăng ký muộn**. Nếu lazy feature chưa load, cần thiết kế command routing/ownership thay vì giả định Effect sẽ nhận mọi action lịch sử.

### 15.4. Reducer cập nhật projection, không thay thế event stream

Tệp `order-request.reducer.ts`:

```ts
import { createReducer, on } from '@ngrx/store';
import type {
  QueueViewState
} from './order-request.model';
import {
  INITIAL_QUEUE_STATE
} from './order-request.model';
import {
  orderSubmitRequested,
  orderSubmitSucceeded,
  orderSubmitFailed
} from './order-request.actions';

function includeOutcome(
  state: QueueViewState,
  outcome: QueueViewState['recentOutcomes'][number]
): QueueViewState {
  return {
    pendingCount: state.pendingCount - 1,
    completedCount: state.completedCount + 1,
    succeededCount: state.succeededCount +
      (outcome.kind === 'success' ? 1 : 0),
    failedCount: state.failedCount +
      (outcome.kind === 'failure' ? 1 : 0),
    recentOutcomes: [
      ...state.recentOutcomes, outcome
    ].slice(-10)
  };
}

export const orderRequestReducer = createReducer(
  INITIAL_QUEUE_STATE,

  on(orderSubmitRequested, state => ({
    ...state,
    pendingCount: state.pendingCount + 1
  })),

  on(orderSubmitSucceeded, (state, { command, receipt }) =>
    includeOutcome(state, {
      kind: 'success',
      command,
      receipt
    })
  ),

  on(orderSubmitFailed, (state, { command, message }) =>
    includeOutcome(state, {
      kind: 'failure',
      command,
      message
    })
  )
);
```

Đây là reducer **tối giản** để minh họa state projection. **Production cần guard duplicate outcome** theo commandId và context, tránh success/failure trùng làm `pendingCount` âm; cần xử lý logout/session invalidation và action từ nguồn khác. Một giải pháp là lưu `pendingById`/`processedIds` hoặc dùng server as source of truth khi cần audit.

### 15.5. Selector/current state không phải event replay

```ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import type {
  QueueViewState
} from './order-request.model';

export const selectOrderQueue =
  createFeatureSelector<QueueViewState>('orderQueue');

export const selectPendingCount = createSelector(
  selectOrderQueue,
  state => state.pendingCount
);
```

`store.selectSignal(selectPendingCount)` giúp Angular hiển thị số lệnh đang chờ. Dù giá trị chuyển 0→1→2→1→0, **không lấy selector emission làm bằng chứng từng action đã được xử lý**: có thể có memoization/equality, subscription late hoặc UI chỉ render giá trị cuối. Đếm đúng cần reducer/state machine chấp nhận từng action và test action processing; audit bền vững cần backend.

### 15.6. NgRx SignalStore cũng phải phân biệt input state và command

Một `rxMethod` có thể nhận event payload riêng cho mỗi command, nhưng nếu bạn chỉ truyền một Signal `draft` vào rồi xem mỗi emission là “submit”, bạn đang trộn state mới nhất với intent. Khi dùng `withMethods`/`patchState`:

```ts
// Minh họa ý tưởng trong withMethods:
function submitClick(): void {
  const draft = store.draft();
  const command = {
    commandId: nextCommandId++,
    productId: draft.productId,
    quantity: draft.quantity
  };
  submitMethod(command); // Event payload, không phải Signal.
}
```

Đoạn này là **pseudocode TypeScript trong scope withMethods** có `store`, `nextCommandId` và `submitMethod` đã được khai báo, không phải tệp chạy độc lập. Trong SignalStore thật, `submitMethod` có thể là `rxMethod<SubmitOrderCommand>` với `concatMap`; phải quy định xử lý lỗi/lifecycle như ví dụ Angular service.

## 16. Khi “xử lý đủ mọi event” là yêu cầu bền vững

### 16.1. Một Subject sống không tương đương durable delivery

Giả sử command B đang nằm trong queue `concatMap` khi người dùng đóng tab. Cả Subject, HTTP subscription và queue đều thuộc bộ nhớ của ứng dụng Angular. Khi tab bị hủy, không có gì bảo đảm B đã được gửi cho server.

```text
Client                       Server
  |                             |
  | click A -> HTTP POST A       |
  | --------------------------> |
  |                             | commit A
  | click B -> RAM queue         |
  |                             |
  | (tab closes)                |
  X                             |

A: có thể đã commit, cần truy vấn receipt/status.
B: chưa chắc đã tới server, không thể suy từ RAM sau reload.
```

Đó là lý do nghiệp vụ **audit, kế toán, thanh toán, duyệt yêu cầu** cần kiến trúc ghi nhận intent/transaction ở boundary có durability. Một frontend Subject là *transport trong tiến trình*, không phải nơi lưu trữ bảo đảm.

### 16.2. Phân biệt delivery semantics

| Chính sách | Ý nghĩa khái quát | Rủi ro cần xử lý |
| --- | --- | --- |
| **At-most-once attempt** | Không tự retry cùng event | Mất event khi network/owner chết |
| **At-least-once attempt** | Retry cho tới một tiêu chí dừng/xác nhận | Một event có thể tới server nhiều lần |
| **Effectively-once effect** | Có retry nhưng backend dedupe theo identity | Cần idempotency key, constraint, retention |
| **Exactly-once end-to-end** | Một tác động nghiệp vụ đúng một lần qua mọi failure | Không thể suy từ RxJS; cần giao thức/storage/transaction được chứng minh |

**Nguyên tắc:** “Subscriber được gọi đúng một lần” không đồng nghĩa “transaction được commit đúng một lần”. Network có thể đứt ở đoạn giữa commit và response, client không biết chắc kết quả.

### 16.3. Timeout/Cancel không xác nhận lệnh đã thất bại

```text
T0 client POST commandId=41
T1 server nhận và COMMIT phiếu
T2 response ACK bị mất
T3 client nhận network error/status 0
T4 user bấm Retry
```

Nếu T4 tạo một **business command mới**, server có thể tạo **phiếu thứ hai**. Nếu đó là retry cùng một intent, cần giữ **cùng idempotency identity**, hỏi trạng thái receipt hoặc gọi lại API idempotent theo contract. Từ lỗi mạng không được suy “server chắc chắn chưa làm”.

### 16.4. Idempotency key là identity của một intent, không phải equality payload

```ts
interface DurableSubmitIntent {
  readonly eventId: string;
  readonly productId: string;
  readonly quantity: number;
  readonly createdAt: string;
}

function buildIntent(
  productId: string,
  quantity: number
): DurableSubmitIntent {
  return {
    // Browser/platform cần hỗ trợ secure randomness.
    eventId: crypto.randomUUID(),
    productId,
    quantity,
    createdAt: new Date().toISOString()
  };
}
```

**Hai click hợp lệ có cùng quantity** phải có **hai event IDs khác nhau** nếu hợp đồng coi chúng là hai yêu cầu. **Retry cùng một command** phải dùng **cùng eventId/idempotency key**, không gọi `crypto.randomUUID()` lại trong mỗi HTTP attempt.

Backend phải enforce uniqueness theo phạm vi thích hợp (ví dụ tenant + eventId), lưu kết quả xử lý và trả lại receipt tương ứng khi nhận bản gửi lại. Client đặt header `Idempotency-Key` **không tự tạo idempotency** nếu backend không hỗ trợ. Nếu key tái sử dụng với payload khác, backend phải có chính sách từ chối hoặc so payload hash.

### 16.5. Transactional outbox/inbox và event sourcing

Đối với một hệ thống có yêu cầu không thất lạc:

```text
UI command
   |
   v
Backend validates auth + business invariants
   |
   v
DB transaction:
  - write business record
  - write outbox event with unique ID
   |
   v
Worker reads outbox -> publish (may retry)
   |
   v
Consumer inbox/dedup -> apply effect idempotently
   |
   v
Acknowledged processing / durable audit
```

**Transactional outbox** giúp lưu business change và event cần publish **trong cùng một transaction** (nếu database hỗ trợ). Consumer vẫn có thể nhận event nhiều lần nên cần **inbox/deduplication/idempotent handler**. Event sourcing, nếu được chọn, lưu event log làm nguồn sự thật và dựng projections từ log; đó là kiến trúc lớn hơn một app dùng Signals.

### 16.6. Replay event log không được tự động chạy lại external effects

Nếu replay 1.000 events để rebuild `balance` hoặc `inventory`, phép projection nên **deterministic và thuần**. Không chạy lại “gửi email” hoặc “tạo thanh toán” mỗi khi replay nếu không có dedupe/side-effect policy rõ. **Event replay** để dựng state khác **command execution** để tác động hệ thống ngoài.

### 16.7. Event envelope và quyền truy cập

Event cần metadata đủ để đối chiếu, nhưng không nên ghi dữ liệu nhạy cảm tùy tiện:

```ts
interface EventEnvelope<T> {
  readonly eventId: string;
  readonly eventType: string;
  readonly occurredAt: string;
  readonly context: {
    readonly tenantId: string;
    readonly actorId: string;
    readonly sessionEpoch: number;
  };
  readonly payload: T;
}
```

Khi user A logout rồi B login, event của A không được tùy tiện gửi dưới credential B. Queue cần **context ownership**, lifecycle, chính sách clear/partition và xác thực backend. Không lưu raw tokens/passwords trong event log hoặc console. Những yêu cầu retention/xóa dữ liệu cá nhân phải được thiết kế cùng backend, không giải quyết bằng một `ReplaySubject` lớn.

## 17. Backpressure: nếu mọi event đều phải xử lý, queue sẽ lớn tới đâu?

### 17.1. `concatMap` có thể tích lũy backlog

Nếu UI phát 100 commands/giây nhưng server xử lý 5 commands/giây, backlog tăng trung bình khoảng **95 commands/giây** trong thời gian tải ấy, nếu không có giới hạn hay backpressure. Một queue “giữ tất cả” trong RAM có thể làm cạn bộ nhớ; giữ đủ events không có nghĩa **cho phép vô hạn không kiểm soát**.

### 17.2. Những chính sách có thể chọn

| Chính sách | Cách làm | Đổi lại |
| --- | --- | --- |
| **Giới hạn accepted commands** | Disable submit hoặc trả validation khi queue đủ | Người dùng thấy giới hạn, không âm thầm mất accepted events |
| **Concurrency có giới hạn** | `mergeMap(project, N)` | Thứ tự completion khác input; cần correlation |
| **Batching có giới hạn** | Gom tối đa N events/đợt, gửi batch API | Backend phải trả kết quả theo từng ID |
| **Durable queue** | Ghi nhận intent bền vững rồi xử lý async | Phức tạp hơn, có retry/dedupe |
| **Sampling/drop** | Debounce/throttle/audit | Chỉ hợp lệ khi nghiệp vụ **cho phép** bỏ event |
| **Latest-wins** | `switchMap` | Bỏ/cancel công việc cũ; đúng cho search, sai cho audit |

### 17.3. Giới hạn queue phải là quyết định **trước** khi accepted

Nếu policy cho phép tối đa 20 pending commands, handler có thể:

```ts
submit(): SubmitOrderCommand | null {
  const draft = this.draftState();
  if (!isValidDraft(draft)) return null;
  if (this.queueState().pendingCount >= 20) return null;

  const command = this.createCommandSnapshot(draft);
  this.markPending(command);
  this.commands$.next(command);
  return command;
}
```

Đây là **pseudocode của biến thể Store**: các helpers `createCommandSnapshot`/`markPending` phải được triển khai theo kiểu bất biến trước khi dùng. **Không chắp thêm method này cùng tên `submit` vào class ở mục 10**. Điểm quan trọng là **từ chối rõ trước khi accepted**, thay vì nhận command rồi âm thầm mất nó vì queue đầy.

Khi có nhiều calls đồng thời ở nhiều tab/thiết bị, giới hạn client không thay được server rate limit, permission và resource quotas.

### 17.4. “Cần giữ đủ” không đồng nghĩa “phải chạy ngay”

Một durable backlog có thể được xử lý dần, báo `queued/processing/succeeded/failed` theo event ID. UI có thể chỉ hiển thị số lượng pending và trạng thái của vài lệnh gần đây, trong khi backend giữ lịch sử đầy đủ. **State projection gọn** và **event history đầy đủ** không mâu thuẫn; chúng phục vụ hai mục đích.

### 17.5. Retry và thứ tự khi A bị lỗi

Nếu B phụ thuộc A thành công, việc `catchError` rồi tiếp tục B có thể sai nghiệp vụ. Nếu A/B độc lập, tiếp tục B là hợp lý. Khi thiết kế queue, phải định nghĩa:

- Failure của A **chặn** B hay không?
- A được retry bao nhiêu lần? Có backoff và timeout không?
- Trong lúc A chờ retry, B có được chạy?
- Nếu A thành công ở backend nhưng client mất ACK, B có được chạy không?
- Có cần compensating action hay kiểm tra server state trước khi tiếp tục?

Ví dụ Store của lab chọn **B vẫn xử lý khi A lỗi**, vì các phiếu yêu cầu độc lập. Đừng áp chính sách này cho các transaction có dependency mà không có hợp đồng rõ.

## 18. Phân biệt “không xử lý event” do operator với “không nhìn thấy event” do subscription

### 18.1. Bốn điểm có thể mất dữ liệu

```text
Physical event
    |
    v
[1] UI validation / disabled control
    |
    v
Accepted command
    |
    v
[2] Event source has active subscriber?
    |
    v
[3] Operator policy: debounce/switch/exhaust/queue?
    |
    v
HTTP / business handler
    |
    v
[4] Durable acknowledgement from server?
```

1. Nếu UI bỏ click vì không hợp lệ hoặc nút disabled **theo contract**, đó không phải lỗi “rơi accepted command”.
2. Nếu `Subject.next` trước khi subscribe, event không được replay.
3. Nếu `switchMap` hủy A hoặc `exhaustMap` bỏ B, đó là semantics của operator; phải xem chúng có được business cho phép không.
4. Nếu server đã xử lý nhưng ACK bị mất, client **không biết kết quả** nếu không có query/idempotency contract.

### 18.2. `effect` và `toObservable` là cơ chế thấy state đã ổn định

Khi nhiều writes cùng một turn, sự thay đổi trung gian có thể không xuất hiện như notifications độc lập; đó không giống “Subject bị mất event” vì ban đầu **không hề có event stream được phát cho mỗi write**. Cần ghi event tại **nguồn command** nếu business cần nó.

### 18.3. Một error có thể kết thúc cả stream

`catchError`, `retry`, `EMPTY`, `NEVER`, `takeUntil`, `takeUntilDestroyed` và `finalize` đều có tác động tới lifecycle. Đừng kết luận “pipeline đang subscribe” chỉ vì service object còn tồn tại. Sau một unhandled error, outer stream có thể đã terminated; sự kiện mới không tới handler.

### 18.4. `finalize` không phải một business completion event

`finalize` chạy khi Observable complete, error **hoặc unsubscribe**. Nếu user chuyển màn hình làm HTTP unsubscribe, `finalize` vẫn chạy nhưng server có thể chưa xác nhận thao tác. **Không ghi `OrderSucceeded` trong `finalize`**. Success cần dựa trên **response/ack hợp lệ** hoặc reconciliation backend.

### 18.5. Observable complete không đồng nghĩa lệnh đã xử lý thành công

`EMPTY` complete mà không phát receipt; `NEVER` không emit/complete; HTTP error có error notification. Nếu hợp đồng command yêu cầu **một outcome cho mỗi accepted command**, inner cần convert các trường hợp này theo policy:

```ts
import {
  throwIfEmpty, timeout
} from 'rxjs';

const request$ = api.submit(command).pipe(
  throwIfEmpty(
    () => new Error('No receipt produced')
  ),
  timeout({ first: 10_000 })
);
```

Đoạn này là **biến thể khi sản phẩm đặt timeout 10 giây**. Khi user chủ động Cancel một inner, cần phân biệt cancellation khỏi lỗi “API complete không emit” và xác định có hay không command outcome `cancelled`. Đừng tự chọn 10 giây cho hệ thống thật nếu backend SLA khác, và đừng nhầm timeout phía client là xác nhận rollback server.

## 19. Bảng anti-pattern: những cách làm UI vẫn đúng nhưng nghiệp vụ mất event

| Mẫu sai | Vì sao sai | Sửa hoặc điều kiện được phép |
| --- | --- | --- |
| `effect(() => submit(draft()))` | Effect đồng bộ snapshot, không đại diện click; có lần chạy đầu | Submit tại click/command boundary |
| `toObservable(signal).subscribe(processEach)` | Writes đồng bộ có thể coalesce | Phát event payload riêng cho từng accepted intent |
| `computed(() => history.push(state()))` | Side effect trong computed; lazy/memoized, không chạy mỗi write | Dẫn xuất thuần; ghi history trong event owner |
| Dùng `BehaviorSubject` làm log mọi thay đổi | Subscriber muộn chỉ nhận latest | Durable log hoặc ReplaySubject nếu chỉ cần bounded memory |
| `ReplaySubject(1)` được gọi là audit | Chỉ replay một emission, mất khi reload | Backend audit store |
| `shareReplay(1)` được coi là queue | Cache latest, không lưu mọi event | Event source + queue có chính sách |
| `distinctUntilChanged` trên submit payload | Hai click giống nhau có thể bị gộp | Chỉ dedupe theo eventId hoặc business policy |
| `debounceTime` trên stream payment/approval | Event gần nhau bị bỏ | Debounce typing; giữ accepted commands |
| `throttleTime` không có acceptance criteria | Bỏ một số commands theo thời gian | Chỉ dùng nếu UI xác nhận policy bỏ |
| `switchMap` cho mutation phải thực hiện đủ | Unsubscribe A khi B tới | `concatMap`/`mergeMap` có identity và policy |
| `exhaustMap` cho mọi click độc lập | B bị bỏ khi A bận | Chỉ dùng khi cố ý chống double-click |
| `mergeMap` cho commands phải giữ thứ tự | B có thể xong trước A | `concatMap`, hoặc correlation + dependency policy |
| `concatMap` nhưng `catchError` ở outer | Error A làm queue không xử lý tiếp | Catch error ở từng inner |
| `concatMap` không giới hạn backlog | RAM tăng theo input rate | Quota/queue/batching/backpressure |
| `concatMap(() => api.submit(draft()))` | Đọc draft mới khi xử lý muộn | Capture immutable command tại click |
| Command chứa object mutable từ form | Payload đổi sau khi queue | Copy snapshot theo schema, readonly model |
| Two clicks → cùng commandId | Không thể correlation/dedupe đúng | Mỗi accepted intent có ID riêng |
| Retry → commandId/idempotency key mới | Có nguy cơ tạo tác dụng nghiệp vụ trùng | Retry cùng intent dùng same idempotency identity |
| Idempotency key chỉ ở frontend | Backend có thể vẫn tạo duplicate | Unique constraint/storage và receipt lookup backend |
| `Subject.next` trước subscribe | Hot event không được replay | Subscription trước event hoặc durable entrypoint |
| Component destroy trong lúc queue | Buffered B có thể mất | Owner/durability phù hợp |
| `finalize(() => markSuccess())` | Finalize chạy cả error/unsubscribe | Chỉ success sau ACK hợp lệ |
| HTTP status 0 = “server chưa làm” | ACK có thể mất sau commit | Reconciliation + idempotent retry |
| State count dùng làm audit | Count không có event IDs/payload/history | Append-only log riêng |
| UI recent 10 entries là “mọi giao dịch” | Chỉ projection bị truncate | Ghi nhãn recent; backend giữ full history |
| NgRx `selectSignal` được coi là Actions log | Selector chỉ chứa state hiện tại | Dùng Actions cho processing, server log cho audit |
| NgRx Effect đọc draft lúc xử lý queue | Payload A có thể thành draft B | Action mang snapshot ngay khi dispatch |
| Bỏ outcome lỗi làm command “không hoàn tất” | pendingCount không giảm, queue có thể kẹt | Failure outcome rõ + policy recovery |
| Replay events rồi gửi lại email/POST | Side effect bị lặp khi rebuild projection | Replay pure projections; dedupe effects |
| Tự coi UI disabled click là event đã accepted | Click bị từ chối không có command record | Định nghĩa acceptance và phản hồi người dùng |
| Không quản lý user/tenant context | Lệnh A có thể chạy với quyền B | Partition/epoch/backend auth, không chia sai queue |
| Test chỉ kiểm latest draft | Không biết A/B có thực sự được gửi | Assert command IDs, HTTP payload, count |
| Test chỉ kiểm thành công cuối | Không biết A bị drop/cancel | Test pending A và sự xuất hiện B |
| Test dùng thời gian thực | Flaky, khó bắt race | TestScheduler/HttpTestingController |

### 19.1. Quy trình chẩn đoán một lỗi “mất event”

Đi từ **nguồn phát** sang **kết quả bền vững**:

1. **Lệnh đã được chấp nhận chưa?** Form có hợp lệ? Nút có disabled? Có trả ID/ACK nhận intent?
2. **Snapshot được chụp ở đâu?** Trước khi đổi draft hay đọc lại khi HTTP thực chạy?
3. **Event source có subscriber?** Subject có phát trước khi pipeline được khởi tạo hoặc sau destroy không?
4. **Operators nào đang cố tình gộp/bỏ?** `distinct`, `debounce`, `throttle`, `audit`, `switchMap`, `exhaustMap`?
5. **Inner error có terminate outer không?** Sau HTTP 500, thử event B xem còn HTTP hay không.
6. **Queue có giới hạn và lifecycle?** Một event đã accepted có thể nằm RAM rồi mất khi route bị hủy?
7. **Có correlation ID?** Response này thuộc A hay B? Có dùng cùng key cho hai intents?
8. **Server đã commit chưa?** Nếu chỉ có network error, trạng thái có thể unknown.
9. **Retry có an toàn không?** Cùng idempotency key, backend có dedupe không?
10. **Bạn đang nhìn state hay event log?** Selector/computed có thể đúng latest nhưng không kể lịch sử.

### 19.2. Dùng số liệu vận hành để nhìn thấy backlog

Đối với một hệ thống xử lý events có trách nhiệm, những metrics hữu ích gồm:

```text
accepted_total
started_total
succeeded_total
failed_total
pending_count
oldest_pending_age_ms
queue_rejections_total
retry_attempts_total
duplicate_event_ids_total
dead_letter_total
```

Đừng chỉ vẽ `currentState()` rồi cho rằng không có lệnh nào bị rơi. Metrics nên đối chiếu theo **event IDs và các giai đoạn xử lý**. Cần bảo vệ thông tin người dùng trong logs và giới hạn retention.

### 19.3. Ma trận chọn primitive theo mục đích

| Nhu cầu | Signal/latest state | Event stream | Durable record |
| --- | --- | --- | --- |
| Render form draft | Chính | Phụ (input events) | Không cần mặc định |
| Search results theo query cuối | Chính | Query changes → `switchMap` | Không cần mỗi ký tự |
| Audit mọi lần chỉnh quyền | Projection hiện hành | Từng command/event | **Bắt buộc theo policy audit** |
| Gửi nhiều phiếu độc lập | Draft + pending projection | `concatMap`/bounded queue | Nên có nếu không được mất |
| Thay đổi trạng thái lệnh | Latest status theo ID | Outcome events | Server record/receipt |
| Telemetry pointer mỗi frame | Latest/sampled | `auditTime`/`throttleTime` | Chỉ khi yêu cầu full fidelity |
| Chuyển route | Current route | Router events | Không phải durable event history mặc định |
| Build lại state từ event sourcing | Projection từ log | Replay stream | Append-only event store |

**Một ứng dụng thường cần cả ba cột**, nhưng không nhất thiết cho mọi tính năng. Chỉ dùng primitive tối thiểu đáp ứng **hợp đồng**, không ép tất cả state thành event sourcing hoặc tất cả events thành Signal.

## 20. Bài tập thực hành

### Bài 1 — State hiện tại không xác định được lịch sử

Một Signal chứa `quantity=5`. Nêu ít nhất ba chuỗi thay đổi khác nhau dẫn đến trạng thái cuối này. Nếu cần audit từng thay đổi, phải lưu thông tin gì tại thời điểm nào? Giải thích vì sao `computed` không thể suy ra lịch sử.

### Bài 2 — Hai lần Gửi cùng payload

Người dùng bấm **Gửi phiếu** hai lần với `{productId:'P-1',quantity:2}`. Chính sách nghiệp vụ: **mỗi click hợp lệ là một phiếu độc lập**. Nếu code đặt `distinctUntilChanged((a,b)=>a.quantity===b.quantity)` trên submit stream, chuyện gì xảy ra? Viết cách phát commands và identity phù hợp.

### Bài 3 — `effect` có thể bỏ giá trị trung gian

```ts
const status = signal('idle');
effect(() => console.log(status()));

status.set('editing');
status.set('saving');
status.set('done');
```

Trong cùng một turn trước khi effect ổn định, có được bảo đảm console ghi cả `editing`, `saving`, `done` không? Nếu phải ghi đủ transitions, thiết kế lại đường phát. Lần chạy đầu của effect có ý nghĩa gì?

### Bài 4 — `toObservable` và lần nhập liên tiếp

Một Signal tìm kiếm đổi `'a'→'an'→'angular'` rất nhanh. Product chỉ cần GET cho query cuối. `toObservable` + `switchMap` có phù hợp không? Nếu thay bằng yêu cầu “lưu audit mọi lần sửa bộ lọc”, cách đó còn đủ không? Nêu test cần có.

### Bài 5 — Subject và subscriber đến muộn

`events$.next(A)` xảy ra trước khi subscribe, sau subscribe mới có `events$.next(B)`. Subscriber nhận gì nếu `events$` là `Subject`, `BehaviorSubject` hoặc `ReplaySubject(2)`? Giả định BehaviorSubject được khởi tạo với `'INIT'`, và các next diễn ra như trên.

### Bài 6 — Chọn flattening operator

Chọn `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` phù hợp cho:

1. Search query mới thay query cũ.
2. Hai yêu cầu xử lý **độc lập nhưng phải giữ thứ tự**.
3. Tải nhiều ảnh thumbnail độc lập, tối đa bốn GET cùng lúc.
4. Một nút Submit cố ý bỏ mọi click khi đang gửi.
5. Hai phiếu đặt hàng độc lập cùng payload nhưng đều được accepted.

Với mỗi lựa chọn, giải thích event nào có thể bị bỏ hoặc đổi thứ tự.

### Bài 7 — Capture payload đúng thời điểm

User click A khi draft quantity=1; A phải chờ vì queue đang bận. Trước khi A được xử lý, draft đổi thành 2. So sánh:

```ts
// A: chỉ queue signal rằng "có click":
clicks$.pipe(concatMap(() => api.submit(draft())));

// B: queue snapshot:
clicks$.pipe(concatMap(command => api.submit(command)));
```

Giải thích vì sao đoạn A có thể gửi sai quantity. Viết handler tạo `SubmitOrderCommand` bất biến tại click.

### Bài 8 — HTTP 500 ở event A

Command A và B đang queue. A HTTP 500. Nếu `catchError` đặt ngoài `concatMap`, B có thể gặp vấn đề gì? Viết phiên bản inner catch với success/failure outcome và nêu assertions trong HttpTestingController test.

### Bài 9 — `concatMap` không phải durable queue

A đang HTTP pending, B đã accepted nhưng chưa có HTTP. Tab bị đóng. Hãy dự đoán những điều client có thể/cannot chứng minh về A/B; thiết kế một phương án giảm rủi ro mất command nếu nghiệp vụ không cho phép mất.

### Bài 10 — Network failure sau server commit

Server commit A nhưng response bị mất, client nhận status 0. Người dùng bấm Retry. Vì sao không được tạo event ID mới nếu đó là **retry cùng intent**? Backend phải làm gì để xử lý retry an toàn? Phân biệt với user chủ ý bấm **Tạo phiếu mới** lần nữa.

### Bài 11 — `ReplaySubject` và history bounded

Một `ReplaySubject<string>(3)` nhận 5 events liên tiếp A, B, C, D, E. Subscriber đến muộn nhận gì? Nếu `scan` lưu 10.000 events trong một array trên client, rủi ro là gì? Đề xuất cách lưu history phù hợp cho UI gần đây và audit dài hạn.

### Bài 12 — Kiểm bằng virtual time

Sử dụng source marble `'a-b-c---|'` và mỗi inner là `cold('--x|')`. Dự đoán output của `concatMap`. Nếu thay bằng `switchMap` và inner `cold('---x|')`, event nào còn output? Viết ít nhất một assertion subscription teardown.

### Bài 13 — NgRx Store vs Actions

Một feature NgRx dispatch ba actions `valueChanged(1)`, `valueChanged(2)`, `valueChanged(3)`. Selector `selectValue` cuối cùng thấy gì? Nó có bảo đảm replay cả ba actions cho một component mới mount không? Nếu phải POST mỗi `orderSubmitRequested`, Effect nên lấy payload ở đâu?

### Bài 14 — Backpressure và giới hạn accepted commands

Hệ thống nhận 100 events/s nhưng chỉ xử lý 5 events/s, không có policy giới hạn. Sau 20 giây, nếu tốc độ ổn định, backlog lý tưởng tăng khoảng bao nhiêu events (bỏ qua trạng thái khởi đầu)? Vì sao `concatMap` tự nó không giải quyết? Nêu hai cách cải thiện mà không âm thầm mất accepted commands.

### Bài 15 — Thiết kế lại một tính năng lỗi

Ứng dụng có Signal `latestApprovalRequest`, một `effect` gọi HTTP mỗi khi Signal đổi, `switchMap` để “hủy yêu cầu cũ”, `shareReplay(1)` để “lưu lịch sử” và nút Retry tạo một object mới. Người dùng bấm duyệt A, B liên tiếp; server có thể đã xử lý A dù client hủy subscription.

Thiết kế lại theo bốn lớp: (1) current UI state; (2) command/event identity; (3) queue/retry/cancellation policy; (4) durable backend record. Viết ma trận tests gồm ít nhất tám hành vi và chỉ ra ba suy luận sai trong bản cũ.

## 21. Đáp án gợi ý và tự đối chiếu

### Bài 1 — Một state có thể đến từ nhiều lịch sử

Ba lịch sử cùng dẫn đến `quantity=5`:

```text
Lịch sử A: 1 -> 5
Lịch sử B: 1 -> 2 -> 3 -> 5
Lịch sử C: 9 -> 5
```

Nếu quantity là số lượng **hiện tại**, Signal 5 đủ để render. Nếu phải audit, cần ghi từng event tại thời điểm được chấp nhận, kèm event ID, thời điểm, actor/context, giá trị trước/sau hoặc delta theo contract. `computed` chỉ dẫn xuất từ dependencies được đọc, có caching và không lưu đường đi tới snapshot hiện tại.

### Bài 2 — Hai click giống payload là hai events nếu contract yêu cầu

`distinctUntilChanged` theo `quantity` sẽ bỏ click thứ hai vì payload bằng nhau dù nó có thể là một phiếu riêng. Thay vì distinct theo nội dung, tạo hai `SubmitOrderCommand` khác identity:

```ts
const a: SubmitOrderCommand = {
  commandId: 41,
  productId: 'P-1',
  quantity: 2,
  acceptedAt: 1000
};
const b: SubmitOrderCommand = {
  commandId: 42,
  productId: 'P-1',
  quantity: 2,
  acceptedAt: 1020
};

commands$.next(a);
commands$.next(b);
```

Đoạn minh họa giả định `commands$` đã có subscriber xử lý và các command models đã được khai báo. Backend ID/idempotency cho production phải có phạm vi toàn cục phù hợp. Nếu cần chống double-click, **thay đổi acceptance criteria trước**, không tự ngầm gộp hai commands chỉ bằng equality.

### Bài 3 — `effect` không bảo đảm từng transition

Không được bảo đảm ghi đủ `editing`, `saving` và `done` khi các `set` nằm trong cùng đợt trước stabilization. Effect thường phản ứng với state đã ổn định, có thể bỏ qua intermediate values. Lần chạy đầu của effect dùng snapshot hiện tại để thiết lập đồng bộ; **không tự đại diện một click mới**.

Để ghi đủ:

```ts
interface StatusChanged {
  readonly from: string;
  readonly to: string;
}

function transition(to: string): void {
  const from = status();
  if (from === to) return;

  status.set(to);
  statusEvents$.next({ from, to });
}

transition('editing');
transition('saving');
transition('done');
```

Ví dụ giả định `status:WritableSignal<string>` và `statusEvents$:Subject<StatusChanged>` đã được tạo. Nếu cần durable audit, subscriber phải đưa events tới backend/queue có ACK, không chỉ giữ Subject trong RAM.

### Bài 4 — State-driven search đúng, event-driven audit thì chưa đủ

Với search latest-only, dùng `toObservable(querySignal)` và `switchMap` là một lựa chọn phù hợp; có thể dùng debounce typing tại source. Product chỉ cần kết quả tương ứng query mới nhất và chấp nhận việc query trung gian không được GET.

Với audit “mọi lần sửa”, pipeline trên không đủ vì `toObservable` có thể coalesce writes và `switchMap` unsubscribe HTTP cũ. Phải capture mỗi change event tại nguồn FormControl/command, gắn identity và policy lưu trữ. Tests:

- Latest-only: GET A cancelled khi B tới, chỉ B được render.
- Audit: hai accepted changes có hai event IDs và cả hai được ghi/ack.
- Không đánh đồng số Signal emissions với số sự kiện người dùng đã tạo.

### Bài 5 — Subscriber đến muộn

Giả sử các thao tác:

```text
next(A)  // Trước subscribe
subscribe(...)
next(B)  // Sau subscribe
```

| Nguồn | Subscriber nhận |
| --- | --- |
| `Subject` | `[B]` |
| `BehaviorSubject('INIT')` | `[A, B]` (A là latest khi subscribe, B là update sau) |
| `ReplaySubject(2)` | `[A, B]` (A được replay từ buffer, B phát sau) |

`BehaviorSubject` **không** replay `INIT` trong ca này, vì `A` đã thay latest value trước khi subscribe. Nếu còn các events cũ C,D đã xuất hiện trước A, `ReplaySubject(2)` sẽ replay hai event cuối trong buffer tại thời điểm subscriber vào, còn `BehaviorSubject` chỉ latest A.

### Bài 6 — Chọn operator theo yêu cầu

1. Search latest query: `switchMap`, A có thể bị unsubscribe khi B tới — đúng nếu không cần kết quả A.
2. Hai xử lý độc lập **nhưng cần thứ tự**: `concatMap`, B chờ A; cần catch lỗi inner và owner sống.
3. Bốn thumbnails độc lập: `mergeMap(project, 4)`, giữ tối đa bốn GET song song; kết quả có thể về đảo thứ tự, cần gắn ID.
4. Submit chống double-click: `exhaustMap` hoặc disable UI khi pending; các click khác bị **bỏ theo policy**.
5. Hai phiếu độc lập đều accepted: `concatMap` nếu cần thứ tự hoặc `mergeMap` có correlation nếu được song song; **không** dùng `switchMap`/`exhaustMap` nếu contract đòi xử lý cả hai.

Không operator nào tự đảm bảo exactly-once server effect; đó là yêu cầu end-to-end khác.

### Bài 7 — Capture command tại thời điểm click

Đoạn A đọc `draft()` khi `concatMap` bắt đầu xử lý, có thể diễn ra sau click lâu; nếu draft đã thành quantity=2, A vô tình gửi 2. Đoạn B dùng immutable command được chụp tại click nên A giữ quantity=1.

```ts
function onSubmitClick(): void {
  const snapshot = draft();
  if (!isValidDraft(snapshot)) return;

  const command: SubmitOrderCommand = {
    commandId: ++nextId,
    productId: snapshot.productId,
    quantity: snapshot.quantity,
    acceptedAt: Date.now()
  };
  commands$.next(command);
}
```

Các tên `draft`, `nextId` và `commands$` được khai báo trong event owner/facade. Việc tạo command phải là thao tác đồng bộ tại click **trước khi** đưa vào queue. Không truyền reference object draft mutable để nơi khác có thể sửa các field sau đó; clone nested fields nếu payload có nested structures.

### Bài 8 — Catch HTTP lỗi trong từng inner

`catchError` ngoài `concatMap` có thể bắt lỗi A rồi trả một observable kết thúc khiến subscriber tới source commands không còn; B bị bỏ. Đặt trong:

```ts
const outcomes$ = commands$.pipe(
  concatMap(command =>
    api.submit(command).pipe(
      map(receipt => ({
        kind: 'success' as const,
        command,
        receipt
      })),
      catchError(() => of({
        kind: 'failure' as const,
        command,
        message: 'Không gửi được.'
      }))
    )
  )
);
```

HTTP integration test giữ POST A pending, queue B, `requestA.flush(...,{status:500})`, rồi `expectOne` bắt POST B và flush success. Assertions: A failure được lưu đúng ID, B nhận payload đã chụp, `pendingCount` giảm về 0, `completedCount===2`. Nếu chỉ kiểm error text sẽ bỏ sót pipeline đã chết.

### Bài 9 — Queue trong RAM không tồn tại sau tab đóng

Nếu A đang POST, server **có thể đã commit A** nhưng client chưa nhận receipt. B đang chờ chưa tạo HTTP nên **không thể kết luận B đã đến server**. Khi tab đóng, subscription bị teardown và queue local bị mất.

Nếu phải bảo đảm không mất command, hãy gửi command với ID toàn cục tới backend durable command endpoint/queue và chỉ xác nhận accepted sau ACK đã lưu; hoặc dùng cơ chế local persistence + sync/reconciliation được thiết kế cẩn thận. Cần xử lý duplicate, auth context và crash recovery. Một queue frontend còn sống qua vài route không phải bảo đảm qua reload/crash.

### Bài 10 — Retry cùng intent dùng cùng ID

Status 0 có thể xảy ra **sau** server commit. Tạo event ID mới rồi POST lại có thể khiến backend tạo phiếu thứ hai. Cần giữ cùng idempotency key cho retry của A, backend dedupe trong transaction/unique constraint và trả receipt đã commit nếu A đã thực hiện.

Nếu user **chủ động tạo phiếu mới lần nữa**, đó là intent mới và cần **ID khác**. Cùng payload không đồng nghĩa cùng intent; còn cùng intent retry không được biến thành intent khác chỉ vì response lần đầu bị mất.

### Bài 11 — Replay buffer và history

`ReplaySubject<string>(3)` đã nhận A, B, C, D, E; subscriber mới nhận **[C, D, E]**. Không có A/B vì buffer giữ tối đa 3.

`scan((all,e)=>[...all,e],[])` giữ 10.000 events làm RAM tăng và tạo array lớn liên tục. UI nên giữ N events gần đây bằng ring buffer/`slice(-N)` hoặc cursor pagination từ backend; audit dài hạn phải lưu server có retention, indexing và authorization phù hợp. Không dùng browser memory làm bằng chứng giao dịch.

### Bài 12 — Dự đoán marble

Với `commands = hot('a-b-c---|')` và mỗi inner `cold('--x|')`:

```ts
expectObservable(
  commands.pipe(
    concatMap(id => cold('--x|', { x: id }))
  )
).toBe('--a--b--c|', { a: 'A', b: 'B', c: 'C' });
```

Với `switchMap` và mỗi inner `cold('---x|')`, A bị hủy bởi B tại frame 2, B bị hủy bởi C tại frame 4; chỉ C phát tại frame 7:

```ts
expectObservable(switched$).toBe('-------c|', { c: 'C' });
expectSubscriptions(requestA.subscriptions).toBe('^-!');
expectSubscriptions(requestB.subscriptions).toBe('--^-!');
```

Các snippets giả định biến `commands`, `cold`, `switched$` và requests đã có trong callback `scheduler.run`. Xem mã chạy tự chứa ở mục 14. Một marble test kiểm subscription **khác** HTTP backend test; nên có cả hai tầng.

### Bài 13 — NgRx selector chỉ thấy state

Sau ba actions, `selectValue` đọc **3**. Component mới subscribe Store không được replay ba `valueChanged` như các events độc lập; nó nhìn snapshot hiện tại theo selector. Nếu mỗi `orderSubmitRequested` cần POST, Effect nên đọc `command` trong action đó, bao gồm ID và payload chụp tại click — không đọc latest draft từ Store vào lúc `concatMap` bắt đầu HTTP.

`Actions` stream hiện hành cũng không là durable history để lazy Effect đăng ký muộn replay mọi action cũ. Với dữ liệu quan trọng cần backend log.

### Bài 14 — Backlog tăng khoảng 1.900 events

Tốc độ nhận 100 events/s, xử lý 5 events/s, chênh lệch **95 events/s**. Sau 20 giây, backlog tăng lý tưởng **95 × 20 = 1.900 events**, nếu ban đầu không backlog, công suất không đổi và không bị drop. Đây là xấp xỉ hệ thống liên tục; events thực tế đến theo lô có thể làm count dao động.

`concatMap` giữ thứ tự nhưng không nâng công suất server hoặc giới hạn queue; queue có thể lớn dần. Cải thiện: (1) có quota **trước acceptance** và phản hồi UI rõ; (2) lưu command bền vững ở server để xử lý worker async; (3) batching có receipt từng ID; (4) nếu nghiệp vụ cho phép, bounded concurrency. Không thể vừa nói đã accepted mọi event vừa âm thầm bỏ event khi RAM đầy.

### Bài 15 — Thiết kế lại luồng duyệt quan trọng

**Lớp 1: Current UI state.** Signal/NgRx selector lưu bản nháp yêu cầu, trạng thái pending theo ID và kết quả hiển thị. UI có thể chỉ render snapshot mới nhất; điều đó không thay thế lịch sử.

**Lớp 2: Command/event identity.** Mỗi lần duyệt hợp lệ tạo một command `ApprovalRequested` riêng với `eventId`, target, actor, context, timestamp và payload snapshot. Hai clicks khác nhau có hai identity nếu business chấp nhận cả hai.

**Lớp 3: Queue/retry/cancellation.** Nếu mọi duyệt phải xử lý, dùng queue/`concatMap` hoặc bounded concurrency có correlation; inner catch error; không dùng `switchMap` tùy tiện để hủy A vì backend có thể đã commit. Retry cùng intent giữ idempotency key; định nghĩa policy khi user đóng tab hoặc đổi quyền.

**Lớp 4: Durable backend record.** Backend authorize, ghi log approval/receipt bền vững, enforce idempotency; sự kiện cần publish được lưu cùng business transaction qua outbox nếu cần. Client reconcile trạng thái unknown sau network failure.

Ma trận test gợi ý:

| Tầng | Hợp đồng phải kiểm |
| --- | --- |
| UI | Draft mới nhất hiển thị đúng |
| Event boundary | Click A và B có hai IDs độc lập khi accepted |
| Event boundary | Payload A không bị draft B ghi đè |
| Queue/HTTP | A pending thì B chờ theo order policy |
| Queue/HTTP | A lỗi không giết B nếu các lệnh độc lập |
| Queue/HTTP | Không drop A vì B mới tới |
| State | Pending/counts theo mỗi ID, không âm hoặc double-count |
| Validation | Click không hợp lệ không tạo command |
| Lifecycle | Navigation/destroy không bị nhầm là server rollback |
| Backend | Retry cùng eventId không commit đôi |
| Backend | Hai business intents khác ID được xử lý đúng policy |
| Auth | Logout/tenant switch không xử lý lệnh A dưới quyền B |

Ba suy luận sai trong bản cũ:

1. `Signal` mới nhất có thể phản ánh **mọi sự kiện đã xảy ra**.
2. `switchMap` unsubscribe POST nghĩa là server **chưa duyệt** A.
3. `shareReplay(1)` là **lịch sử giao dịch bền vững**.

Test nên khóa **các bảo đảm quan sát được** (số commands, identities, payload, status, cancellation policy, ACK), không khóa tên operator hoặc số lần internal Signal `set` nếu implementation khác vẫn đáp ứng contract.

## 22. Tổng kết: thiết kế đồng thời current state và lịch sử xử lý

### 22.1. Sơ đồ quyết định

```mermaid
flowchart TD
  Q[Giá trị mới xuất hiện] --> D{Mọi occurrence đều quan trọng?}
  D -- Không --> L[Latest state Signal / computed]
  L --> S[Stable snapshot / UI]
  L --> W[switchMap latest query nếu có HTTP]

  D -- Có --> V{Đã là command hợp lệ?}
  V -- Không --> N[Validate hoặc báo từ chối]
  V -- Có --> C[Capture immutable command + eventId]
  C --> X{Cho phép bỏ khi đang bận?}
  X -- Có theo policy --> E[exhaust / throttle / disable]
  X -- Không --> O{Cần thứ tự?}
  O -- Có --> CQ[concatMap / ordered queue]
  O -- Không --> MQ[mergeMap bounded concurrency]
  CQ --> A[Outcome/ack theo eventId]
  MQ --> A
  A --> P[Signal/NgRx current projection]
  A --> H{Cần durable history?}
  H -- Có --> B[Backend transaction + durable log]
  H -- Không --> R[Bounded recent UI history]
```

Lưu ý: nhánh **“cho phép bỏ”** phải nói đến **sự kiện chưa accepted** hoặc tác vụ mà business chủ động chấp nhận latest-only/drop. **Không** đánh dấu một command đã accepted là “sẽ xử lý đủ” rồi dùng `exhaustMap` âm thầm bỏ nó.

### 22.2. Phân biệt các chữ “mới nhất”

| “Mới nhất” của cái gì? | Ý nghĩa | Dùng để |
| --- | --- | --- |
| **Latest input** | Draft quantity hiện tại | Render form |
| **Latest request** | Query/request được người dùng muốn xem nhất | Latest-wins HTTP |
| **Latest outcome** | Receipt/error hoàn tất gần nhất | Banner UI |
| **Latest acknowledged event** | Sự kiện cuối cùng server đã xác nhận | Đồng bộ tiến độ |
| **Latest committed snapshot** | Projection từ các events đã commit | State canonical |

Chúng **có thể khác nhau ở cùng một thời điểm**. Ví dụ draft đang quantity=2, command A quantity=1 vẫn HTTP pending, command B quantity=2 đang queue, latest outcome vẫn thuộc command trước đó. Đừng dùng một Signal `latestValue` đại diện cả năm khái niệm.

### 22.3. Checklist trước khi merge một luồng reactive

| Câu hỏi | Tiêu chí hoàn thành |
| --- | --- |
| Đã phân loại state/event/command chưa? | Có hợp đồng thành văn |
| Có tình huống hai events liên tiếp không? | Biết rõ có được bỏ một event |
| Signal có bị dùng như event log không? | Không |
| `effect` có đang phát mutation business không? | Không tự suy từ snapshot |
| `toObservable` có bị coi là mỗi `set` một notification? | Không |
| `Subject` có subscriber khi event accepted không? | Có, hoặc có durable gateway |
| `BehaviorSubject` có bị dùng để replay toàn history? | Không |
| `ReplaySubject` buffer có giới hạn rõ không? | Có |
| `shareReplay(1)` có bị hiểu thành queue? | Không |
| `debounce/distinct/throttle/audit` có policy bỏ event? | Có nếu được dùng |
| Flattening operator có khớp business? | Latest/ordered/concurrent/drop rõ |
| Command chụp payload ở thời điểm click? | Có ID + immutable snapshot |
| Lỗi A có chặn B đúng policy? | Inner catch/test error→next |
| Queue có giới hạn RAM/backpressure? | Có policy accepted/rejected |
| HTTP cancellation có bị nhầm server rollback? | Không |
| Retry có giữ identity cùng intent? | Có nếu cần idempotency |
| Receipt có correlation ID đúng? | Có |
| Component/route destroy có mất queue không? | Đã xác định owner/durability |
| NgRx Store selector có bị xem như action history? | Không |
| NgRx Actions/Effects có được đăng ký đúng lifetime? | Có |
| User/tenant context có phân vùng event? | Có khi chứa dữ liệu riêng |
| Audit có backend record và retention? | Có khi business cần |
| Tests kiểm từng command/HTTP và order? | Có |
| Tests kiểm latest state nhưng không che event loss? | Có cả hai tầng |

### 22.4. Bốn câu hỏi tự kiểm cuối bài

Trước khi viết `signal`, `Subject` hoặc chọn operator, hãy tự hỏi:

1. **Tôi đang biểu diễn thứ đang có hay việc đã xảy ra?**
2. **Nếu A rồi B đến rất nhanh, B có được thay thế A không?**
3. **Một lần xử lý được xác nhận ở đâu và dựa trên identity nào?**
4. **Khi app đóng hoặc server commit nhưng response mất, tôi có biết command nào đã xử lý không?**

Nếu câu trả lời cho câu 2 là **không được bỏ A**, đừng dùng latest state hoặc `switchMap` như cơ chế xử lý A/B. Nếu câu 4 cần câu trả lời chắc chắn sau reload/crash, không đủ với `concatMap`/`ReplaySubject` trong browser: cần durable backend design.

### 22.5. Kết luận

**State mới nhất và lịch sử mọi sự kiện là hai loại thông tin khác nhau.** Signals, computed và Store selectors giúp render *hiện tại* hiệu quả; RxJS Subjects, NgRx Actions và command payloads biểu diễn *những intent đang xảy ra*; backend log/transaction ghi nhận *những gì được xử lý bền vững*. Không công cụ nào tự thay thế tất cả công cụ còn lại.

Một thiết kế phản ứng đáng tin cậy thường có **hai đường song song**: đường **current state** cập nhật UI và đường **event processing** chụp, tương quan, xếp hàng và xác nhận từng command theo đúng business contract. Khi hai đường được tách rõ, việc xử lý cancellation, race conditions, retries, NgRx state projections và các tình huống lỗi sẽ minh bạch và kiểm thử được.

## Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): writable Signals, `computed`, `effect`, dependency tracking và equality.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toObservable`, `toSignal`, stabilization và `takeUntilDestroyed`.
- [Angular — Component lifecycle](https://angular.dev/guide/components/lifecycle): component/injector ownership và destroy.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): HttpClient Observables, unsubscribe và HTTP semantics.
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing): `HttpTestingController`, `flush`, `error`, `TestRequest.cancelled`.
- [Angular — Testing components](https://angular.dev/guide/testing/components-basics): TestBed và fixture lifecycle.
- [RxJS — Observable](https://rxjs.dev/guide/observable): notification, subscribe, error và complete.
- [RxJS — Subject](https://rxjs.dev/guide/subject): hot notifications, multicast, BehaviorSubject và ReplaySubject.
- [RxJS — BehaviorSubject API](https://rxjs.dev/api/index/class/BehaviorSubject): current value semantics.
- [RxJS — ReplaySubject API](https://rxjs.dev/api/index/class/ReplaySubject): bounded replay buffer.
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay): chia sẻ subscription và replay latest emissions.
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap): xếp hàng inner Observables theo thứ tự.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-wins và unsubscribe inner.
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap): xử lý song song, giới hạn concurrency.
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap): bỏ event mới khi inner đang active.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): so equality liên tiếp.
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime): chờ giá trị đã ổn định của stream.
- [RxJS — bufferTime](https://rxjs.dev/api/operators/bufferTime): gom notifications theo cửa sổ thời gian.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): recovery ở inner và outer.
- [RxJS — scan](https://rxjs.dev/api/operators/scan): state projection từ event stream.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): virtual time và subscription assertions.
- [NgRx — Store](https://ngrx.io/guide/store): reducers, current state và selectors.
- [NgRx — Effects](https://ngrx.io/guide/effects): side effects theo Actions, concurrency và error recovery.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): memoization, state projection.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withMethods`, `patchState`.
- [NgRx — RxJS integration](https://ngrx.io/guide/signals/rxjs-integration): `rxMethod` và input semantics.
- [MDN — Crypto.randomUUID](https://developer.mozilla.org/en-US/docs/Web/API/Crypto/randomUUID): sinh UUID trong môi trường hỗ trợ.
- [MDN — HTTP status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status): phân loại HTTP errors.
- [TypeScript — Object types](https://www.typescriptlang.org/docs/handbook/2/objects.html): `readonly`, types và payload contracts.









