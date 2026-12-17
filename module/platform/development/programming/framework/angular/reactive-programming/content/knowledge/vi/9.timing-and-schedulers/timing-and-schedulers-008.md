# Xử lý nguồn đồng bộ phát lại và nguy cơ reentrancy

## 1. Khi subscribe cũng có thể là lúc dữ liệu được phát ngay

Trong Angular Reactive Programming, ta thường hình dung một Observable là luồng bất đồng bộ: đăng ký hôm nay, giá trị đến sau. Tuy nhiên, **Observable không bắt buộc phải phát bất đồng bộ**. Nhiều nguồn có thể gọi `next()` **ngay bên trong quá trình `subscribe()`**:

- `of(1, 2, 3)` có thể phát đủ các giá trị rồi `complete()` trước khi `subscribe()` trả về.
- `BehaviorSubject` phát giá trị hiện hành ngay cho subscriber mới khi Subject còn hoạt động.
- `ReplaySubject` phát lại các giá trị còn lưu trong bộ đệm cho subscriber đến muộn.
- Một Observable đã được `shareReplay` cache thành công có thể phát giá trị được lưu **đồng bộ** cho subscriber đến sau; lần đăng ký đầu vào HTTP gốc vẫn có thể là bất đồng bộ.
- Một Observable tự viết bằng `new Observable(subscriber => { subscriber.next(...); })` có thể phát ngay tại điểm đăng ký.

Phát đồng bộ vốn không sai. Vấn đề xuất hiện khi **callback đang nhận một giá trị lại thay đổi nguồn đó hoặc kích hoạt đăng ký/phát giá trị khác ngay trên cùng call stack**. Khi đó việc xử lý có thể bị gọi lồng nhau, tạo ra *reentrancy* (tái nhập), thứ tự quan sát bất ngờ hoặc vòng lặp cập nhật.

Trong chương **Thời gian và scheduler** của module **ANGULAR_REACTIVE_PROGRAMMING**, ta cần xác định rõ lúc nào một nguồn có thể phát, ai được phép gọi `next()`, scheduler thay đổi thứ tự xử lý ra sao, và cách thiết kế để Signals, RxJS hay NgRx có luồng trạng thái dễ kiểm thử.

**Mục tiêu sau bài học:**

1. Nhận diện phát đồng bộ, replay và reentrancy mà không đánh đồng chúng với lỗi mạng hay đa luồng.
2. Dự đoán thứ tự callback khi một subscriber gọi `Subject.next()` ngay lúc đang xử lý `next`.
3. Giải thích khác biệt giữa `queueScheduler`, `asapScheduler`, `asyncScheduler` và `animationFrameScheduler` trong phạm vi cần thiết.
4. Phân biệt `observeOn` (điều phối thông báo cho downstream) và `subscribeOn` (điều phối thời điểm đăng ký upstream).
5. Dùng hàng đợi xử lý tập trung hoặc reducer thuần túy để tránh chuỗi cập nhật lồng nhau, thay vì đặt `delay(0)` một cách tùy tiện.
6. Kết nối nguồn đồng bộ với Angular `toSignal()` an toàn và kiểm thử thứ tự sự kiện bằng RxJS.

## 2. Ba khái niệm cần phân biệt

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Phát đồng bộ** (*synchronous emission*) | `next()` xảy ra trước khi `subscribe()` trả về hay sau đó? | `of(1)`, `BehaviorSubject` phát giá trị ban đầu. |
| **Phát lại** (*replay*) | Subscriber đến muộn có nhận giá trị đã xảy ra trước đó không? | `ReplaySubject(2)`, `shareReplay({ bufferSize: 1 })` sau khi có cache. |
| **Reentrancy** (*tái nhập*) | Trong khi xử lý một thông báo, hệ thống có quay lại thực thi cùng tuyến xử lý trước khi lần đầu kết thúc không? | Subscriber của `Subject` gọi `subject.next()` ngay trong callback. |

Một nguồn có thể **đồng bộ nhưng không replay**: `of(1)` là Observable lạnh, mỗi lần đăng ký tạo một lượt phát mới; đó không phải lịch sử được giữ cho các subscriber khác. Ngược lại, nguồn lưu lịch sử bằng `ReplaySubject` vẫn có thể nhận các giá trị mới bất đồng bộ. Reentrancy cũng **không bắt buộc phải có ReplaySubject**: một `Subject` thường vẫn có thể bị gọi `next()` lồng nhau.

Điều cần quan sát là **call stack và quan hệ nhân quả**, không chỉ thời gian tính bằng mili giây.

### Ví dụ: `subscribe()` có thể gọi callback trước khi trả về

```ts
import { BehaviorSubject, ReplaySubject, of } from 'rxjs';

console.log('A: trước khi subscribe');
of(1, 2).subscribe(value => console.log('B:', value));
console.log('C: sau khi subscribe');

// A: trước khi subscribe
// B: 1
// B: 2
// C: sau khi subscribe

const current$ = new BehaviorSubject<number>(10);
console.log('D: bắt đầu');
current$.subscribe(value => console.log('E:', value));
console.log('F: kết thúc');

// D: bắt đầu
// E: 10
// F: kết thúc

const history$ = new ReplaySubject<string>(2);
history$.next('first');
history$.next('second');
console.log('G: trước khi subscribe vào lịch sử');
history$.subscribe(value => console.log('H:', value));
console.log('I: sau khi subscribe vào lịch sử');

// G: trước khi subscribe vào lịch sử
// H: first
// H: second
// I: sau khi subscribe vào lịch sử
```

Ở hai ví dụ Subject, callback chạy **ngay trong thao tác đăng ký** vì nguồn có giá trị sẵn. Không cần một microtask, timer hay HTTP response nào ở giữa.

**Hệ quả:** Đừng viết mã với giả định “sau khi gọi `subscribe()` tôi mới khởi tạo những biến mà callback sẽ đọc”. Khi nguồn có thể phát đồng bộ, callback đã chạy trước khi phần khởi tạo phía sau bắt đầu. Trong Angular, hãy chuẩn bị trạng thái, dependencies và chính sách xử lý trước khi kết nối với nguồn.

## 3. Reentrancy xuất hiện như thế nào?

`Subject` multicast các lần `next()` tới những subscriber hiện đang đăng ký. Nếu một subscriber gọi tiếp `subject.next()` trong khi Subject còn đang phân phối một giá trị trước, **một lượt phân phối mới được thực thi lồng bên trong lượt cũ**.

### Ví dụ tối giản: subscriber B thấy 2 trước 1

```ts
import { Subject } from 'rxjs';

const events$ = new Subject<number>();

events$.subscribe(value => {
  console.log('A:', value);

  if (value === 1) {
    // Ngay trong lúc đang phát 1, lại phát 2.
    events$.next(2);
  }
});

events$.subscribe(value => {
  console.log('B:', value);
});

events$.next(1);

// Thứ tự thực tế:
// A: 1
// A: 2
// B: 2
// B: 1
```

Diễn biến:

1. Lượt phát giá trị 1 bắt đầu; Subject gọi subscriber A.
2. A nhận 1 và gọi `events$.next(2)` **trước khi trả quyền điều khiển**.
3. Lượt phát giá trị 2 chạy lồng bên trong lượt phát 1: A nhận 2, rồi B nhận 2.
4. Lượt phát 2 kết thúc. Lượt phát 1 tiếp tục tại chỗ còn dở và cuối cùng B nhận 1.

Do đó B nhận **2 trước 1** dù lần gọi `events$.next(1)` diễn ra trước và thao tác phát 2 là hậu quả của việc xử lý 1. Đây không phải do RxJS xử lý song song trên nhiều thread, mà là do **lời gọi đồng bộ lồng nhau trên cùng call stack**.

```mermaid
sequenceDiagram
    participant P as Producer
    participant S as Subject
    participant A as Subscriber A
    participant B as Subscriber B
    P->>S: next(1)
    S->>A: next(1)
    A->>S: next(2) (tái nhập)
    S->>A: next(2)
    S->>B: next(2)
    S-->>A: kết thúc lượt next(2)
    S->>B: next(1) (tiếp tục lượt cũ)
```

Một lỗi tương tự xảy ra với phản hồi cập nhật state: một subscriber đang phát “trạng thái mới = 1” lại gửi command khiến trạng thái đổi thành 2, trong khi các subscriber khác **chưa nhận trạng thái 1**. Nếu logic phía sau trông đợi tất cả consumer quan sát các transition theo một thứ tự nhất quán, kết quả có thể khó dự đoán.

### Reentrancy không chỉ gây đảo thứ tự

| Biểu hiện | Nguyên nhân có thể xảy ra | Hậu quả |
| --- | --- | --- |
| Thứ tự giá trị khác nhau giữa các subscriber | Subscriber phát lại vào cùng Subject khi đang xử lý. | Consumer xây state khác nhau từ cùng một nhóm sự kiện. |
| Vòng lặp vô hạn | `next` dẫn đến `next` mà không có điều kiện dừng. | Tăng call stack hoặc hàng đợi không giới hạn, ứng dụng treo. |
| Khởi tạo không đúng thứ tự | Nguồn replay ngay trong `subscribe()` khi một số biến chưa sẵn sàng. | Trạng thái chưa hợp lệ hoặc lỗi truy cập dữ liệu. |
| Tác dụng phụ bị thực hiện lặp | Subscription mới nhận replay và tự kích hoạt lại command. | Gọi HTTP/điều hướng/thực thi lệnh nhiều lần. |
| UI có trạng thái trung gian khó hiểu | Nhiều cập nhật lồng nhau trước khi logic hiển thị hoàn tất. | Hiển thị/cảnh báo không khớp nghiệp vụ, khó truy vết. |

Nếu trong callback luôn gọi `next(value + 1)` mà không có điều kiện dừng, việc dùng `queueScheduler` có thể **tránh tăng call stack do gọi lồng nhau**, nhưng không làm biến mất vòng lặp logic: thay vì tràn stack, hàng đợi có thể chạy mãi. Vì vậy cần sửa **quan hệ nhân quả** trước khi chọn scheduler.

## 4. Nguồn phát lại và subscriber đến muộn: thêm một điểm tái nhập

`BehaviorSubject` và `ReplaySubject` thường được dùng trong service để nhiều Angular component cùng đọc dữ liệu. Chúng thuận tiện vì component được tạo sau vẫn có thể nhận giá trị hiện hành hoặc lịch sử. Nhưng chính tính năng đó khiến một `subscribe()` có thể mang theo tác dụng tức thì.

### Không coi replay là một command mới

Giả sử có một `ReplaySubject<OrderEvent>(1)` giữ sự kiện “đơn hàng đã tạo”. Một component mới mở trang đăng ký và trong callback lại gửi lệnh tạo đơn hàng, thì giá trị cũ được phát lại có thể kích hoạt một thao tác mới **dù người dùng không bấm nút**.

Không nên dùng lịch sử replay làm nguồn lệnh “chỉ thực hiện một lần” trừ khi có một cơ chế xác nhận và chống xử lý trùng:

- **Dữ liệu/state** như cấu hình hiện hành, danh sách đã tải, kết quả đọc gần nhất: replay có thể phù hợp.
- **Ý định thực hiện hành động** như đặt hàng, gửi email, điều hướng một lần: cần mô hình command riêng và quy tắc thực thi, không mặc định replay.
- Với thao tác máy chủ có tác dụng phụ, hủy subscription hoặc thay scheduler **không thay thế** khóa chống gửi trùng hay xác nhận kết quả từ backend.

### `shareReplay` cũng có thể phát đồng bộ

`shareReplay({ bufferSize: 1, refCount: true })` thường được dùng để nhiều nơi chia sẻ cùng một Observable nguồn. Nếu kết quả được cache, một subscriber mới có thể nhận dữ liệu ngay trong lần `subscribe()`, nhất là sau khi một HTTP nguồn đã hoàn thành và giá trị còn trong cache.

```ts
import { ReplaySubject } from 'rxjs';

const cached$ = new ReplaySubject<string>(1);
cached$.next('READY');

let afterSubscribe = false;
cached$.subscribe(value => {
  console.log(value, afterSubscribe);
});
afterSubscribe = true;

// READY false
```

Ví dụ sử dụng `ReplaySubject(1)` để mô tả rõ cơ chế phát lại đồng bộ. Một cache `shareReplay` đã có dữ liệu có thể cho trải nghiệm tương tự, nhưng **không được mặc định rằng mọi lần subscribe vào mọi `shareReplay` đều phát đồng bộ**: cache có thể chưa được làm ấm, nguồn có thể chưa phát, đã lỗi hoặc có chính sách kết nối lại.

Điểm thiết kế quan trọng là khai báo **hợp đồng phát đồng bộ** ở nơi tiêu thụ, thay vì suy ra từ tên toán tử.

## 5. Scheduler điều chỉnh khi nào công việc được thực thi

RxJS `SchedulerLike` trừu tượng hóa cách lên lịch thực hiện công việc. Với bài toán reentrancy, scheduler giúp đặt **ranh giới phân phối thông báo** để tránh gọi callback lồng nhau không mong muốn hoặc để chuyển công việc sang một lượt thực thi khác.

| Scheduler | Đặc tính cần nhớ | Khi hữu ích | Giới hạn |
| --- | --- | --- | --- |
| `queueScheduler` | Xử lý công việc trong hàng đợi **đồng bộ**; tác vụ phát sinh khi đang flush sẽ được xếp hàng thay vì gọi lồng. | Tuần tự hóa thông báo trong cùng một chuỗi xử lý mà không nhất thiết trì hoãn sang lượt event loop mới. | Không tự ngắt vòng lặp logic; không tự chuyển thành bất đồng bộ. |
| `asapScheduler` | Hoãn công việc tới lượt sớm sau call stack hiện tại, thường theo cơ chế gần microtask. | Tách callback khỏi lời gọi `subscribe()`/`next()` đồng bộ; tạo ranh giới thực thi ngắn. | Có thể thay đổi thời điểm và trật tự quan sát; không thay thế điều phối nghiệp vụ. |
| `asyncScheduler` | Lên lịch bất đồng bộ kiểu timer/task. | Những công việc phải nhường lượt hiện tại hoặc cần khoảng trễ. | Không có bảo đảm thời gian chính xác tuyệt đối; ảnh hưởng độ trễ. |
| `animationFrameScheduler` | Đặt công việc theo nhịp khung hình của trình duyệt. | Gom một số cập nhật gắn với hiển thị/đồ họa. | Không phù hợp để khẳng định thứ tự commit giao dịch hoặc chạy trong môi trường không có animation frame. |

**Lưu ý về `queueScheduler`:** một công việc được schedule khi hàng đợi chưa chạy có thể thực thi **ngay trong lời gọi schedule**, trước khi lời gọi bên ngoài trả về. Chỉ những tác vụ được thêm khi scheduler đang flush mới được giữ lại và thực thi theo thứ tự hàng đợi. Vì thế `queueScheduler` không phải một mẹo “hoãn mọi callback sang microtask”.

### `observeOn` khác `subscribeOn`

Hai toán tử có tên gần nhau nhưng tác động vào **hai đầu khác nhau của chuỗi**:

- `observeOn(scheduler)` điều phối việc chuyển các thông báo `next/error/complete` **xuống downstream**. Nó không mặc nhiên hoãn việc khởi tạo nguồn hoặc những tác dụng phụ xảy ra khi đăng ký upstream.
- `subscribeOn(scheduler)` điều phối **thời điểm subscription được thiết lập với upstream**. Nó có thể dời việc khởi chạy một Observable lạnh sang thời điểm được lên lịch.

```ts
import { asapScheduler, defer, observeOn, of, subscribeOn } from 'rxjs';

const source$ = defer(() => {
  console.log('Tạo nguồn');
  return of(1);
});

console.log('Trước observeOn');
source$.pipe(
  observeOn(asapScheduler),
).subscribe(value => console.log('Nhận:', value));
console.log('Sau observeOn');

// "Tạo nguồn" xảy ra ngay trong subscribe().
// "Nhận: 1" được giao xuống downstream sau đoạn mã đồng bộ.

console.log('Trước subscribeOn');
source$.pipe(
  subscribeOn(asapScheduler),
).subscribe(value => console.log('Nhận:', value));
console.log('Sau subscribeOn');

// Lần đăng ký upstream này được lên lịch: "Tạo nguồn" của
// lần subscribe thứ hai cũng được hoãn, không chạy tức thì.
```

Hai phần minh họa nên đọc theo từng subscription riêng. Thứ tự tương đối giữa những công việc đã lên lịch phụ thuộc scheduler và việc có thêm tác vụ khác; điều quan trọng là **điểm được hoãn**, không phải dùng vài dòng `console.log` để đo tốc độ chính xác.

## 6. Tuần tự hóa các thông báo có thể tái nhập bằng `queueScheduler`

Quay lại ví dụ A và B ở phần 3. Nếu muốn mọi subscriber nhận giá trị 1 xong rồi mới nhận giá trị 2, cần một **ranh giới điều phối chung**, đặt *trước* khi multicast tới các subscriber.

```ts
import { Subject, observeOn, queueScheduler, share } from 'rxjs';

const events$ = new Subject<number>();

const serialized$ = events$.pipe(
  observeOn(queueScheduler),
  share(),
);

serialized$.subscribe(value => {
  console.log('A:', value);
  if (value === 1) {
    events$.next(2);
  }
});

serialized$.subscribe(value => {
  console.log('B:', value);
});

events$.next(1);

// A: 1
// B: 1
// A: 2
// B: 2
```

Vì sao thứ tự đổi?

1. Lần `events$.next(1)` tạo một thông báo đi qua `observeOn(queueScheduler)`.
2. Scheduler bắt đầu flush thông báo 1; `share()` multicast 1 đến A và B trên **một** nhánh downstream.
3. Trong lúc A xử lý 1, A gọi `events$.next(2)`. Scheduler đang flush, nên thông báo 2 được **xếp hàng** thay vì phát lồng vào các subscriber ngay.
4. B nhận 1; lượt thông báo 1 kết thúc.
5. Scheduler lấy thông báo 2 trong hàng đợi, phát cho A rồi B.

```mermaid
flowchart LR
    P["events$: Subject"] --> Q["observeOn(queueScheduler)"]
    Q --> S["share(): một điểm multicast"]
    S --> A["Subscriber A"]
    S --> B["Subscriber B"]
    A -->|"next(2) khi nhận 1"| P
```

**Điều kiện quan trọng:** `observeOn(queueScheduler)` nằm trước `share()`, do đó hai subscriber cùng đi qua **một nhánh lên lịch**. Nếu viết `events$.pipe(observeOn(queueScheduler))` rồi để mỗi consumer đăng ký riêng mà không chia sẻ, từng subscription có thể có tuyến phân phối riêng; không nên tự suy ra mọi consumer đều thấy cùng thứ tự như trên.

Lời giải này chỉ giúp **tuần tự hóa việc nhận thông báo trong pipeline đang được kết nối**. Nó không kiểm soát mọi lời gọi trực tiếp khác tới `events$`, và không giải quyết yêu cầu “mỗi sự kiện chỉ được xử lý một lần” trên toàn ứng dụng. Với luồng dùng chung sống lâu, hãy xác định rõ ai sở hữu Subject, khi nào được subscribe và lúc nào cần dọn kết nối.

### Nếu vòng phản hồi không có điểm dừng?

```ts
// Minh họa lỗi ý tưởng; KHÔNG chạy biến thể không giới hạn.
const recursive$ = new Subject<number>();
recursive$.subscribe(value => {
  if (value < 3) {
    recursive$.next(value + 1);
  }
});
recursive$.next(1);
// Dừng ở 3 vì có điều kiện giới hạn.
```

Nếu bỏ điều kiện `value < 3`, logic tự kích hoạt không có điểm dừng. Dùng scheduler có thể thay đổi cách stack/hàng đợi bị sử dụng, nhưng **không biến quan hệ phản hồi vô hạn thành nghiệp vụ hợp lệ**. Giải pháp ưu tiên là làm rõ quy tắc chuyển trạng thái, điều kiện dừng và quyền phát sự kiện.

## 7. `asapScheduler`: tách callback khỏi call stack hiện tại

Khi một subscriber không nên được gọi **ngay trong lời gọi subscribe hoặc next hiện hành**, có thể chủ động đặt ranh giới bất đồng bộ cho việc phân phối thông báo:

```ts
import {
  BehaviorSubject,
  asapScheduler,
  observeOn,
} from 'rxjs';

const state$ = new BehaviorSubject<number>(7);

console.log('A: trước subscribe');
state$.pipe(
  observeOn(asapScheduler),
).subscribe(value => console.log('C: state =', value));
console.log('B: sau subscribe');

// A: trước subscribe
// B: sau subscribe
// C: state = 7 (được lên lịch sau call stack hiện tại)
```

Ở đây `BehaviorSubject` vẫn có giá trị 7 ngay khi đăng ký. `observeOn(asapScheduler)` chỉ thay đổi **thời điểm thông báo đến callback ở downstream**, không biến giá trị 7 thành “dữ liệu mới” và không làm thay đổi bản chất của Subject.

Các hệ quả khi đổi sang bất đồng bộ:

- Code nằm ngay sau `subscribe()` có thể chạy **trước** callback, khác với luồng ban đầu.
- Nếu consumer `unsubscribe()` trước lúc thông báo đã lên lịch được giao, consumer có thể không nhận thông báo ấy.
- Nhiều thao tác rất nhanh có thể tạo các thông báo đang chờ, nên cần cân nhắc `distinctUntilChanged`, `auditTime` hoặc các toán tử khác **theo đúng nghiệp vụ**, không thêm để che lỗi vòng phản hồi.
- Một chuỗi tự phát lại không giới hạn có thể tạo tình trạng làm bận hàng đợi công việc, dù không còn reentrancy đồng bộ.

Đừng dùng `asapScheduler` hay `asyncScheduler` như một cách sửa tạm mọi lỗi đồng bộ. Nếu callback đang tự thay đổi nguồn chỉ vì “nhận được trạng thái”, kiến trúc **một chiều: action → reducer → state → template** thường rõ ràng và an toàn hơn.

## 8. Thiết kế luồng một chiều trước khi thêm scheduler

Giả sử ứng dụng có bộ đếm:

```text
Người dùng nhấn nút
      |
      v
Action: { type: 'increment' }
      |
      v
Reducer thuần túy: count + 1
      |
      v
State: count
      |
      v
Angular template hiển thị
```

Một reducer **không** gọi `subject.next()` để phát lại action; nó chỉ tính toán state kế tiếp:

```ts
type CounterAction =
  | { type: 'increment' }
  | { type: 'reset' };

function counterReducer(
  count: number,
  action: CounterAction,
): number {
  switch (action.type) {
    case 'increment':
      return count + 1;
    case 'reset':
      return 0;
  }
}
```

Nhờ vậy các vòng phản hồi được đưa ra ngoài hàm chuyển trạng thái, nơi có thể xác định **điều kiện kích hoạt, số lần thực thi và vòng đời**. Nếu một bước nghiệp vụ thực sự cần phát action kế tiếp, hãy định nghĩa nó như một effect có điều kiện rõ và tránh tự kích hoạt vô hạn.

### Khi nào chỉ cần Angular Signals?

Nếu trạng thái thuần đồng bộ trong một component, không có luồng sự kiện phức tạp, có thể dùng:

```ts
import { computed, signal } from '@angular/core';

const count = signal(0);
const canReset = computed(() => count() !== 0);

function increment(): void {
  count.update(current => current + 1);
}
```

Không cần `Subject` hoặc scheduler chỉ để cập nhật một số đếm. `computed` là phép tính suy ra từ Signal, không nên thay bằng `effect` chỉ để đẩy giá trị quay lại một Signal khác, dễ tạo vòng phản hồi và thời điểm cập nhật khó hiểu.

Khi có nhiều sự kiện cần gom thành state, `Subject` + `scan` hoặc một Store/NgRx reducer có thể phù hợp. Điểm chung là **state là kết quả của event**, không phải state tự phát sinh lại event vô điều kiện.

## 9. Ví dụ Angular: action stream, queue và Signal hiển thị

Đoạn sau là một standalone component có bộ đếm để minh họa việc gom action theo thứ tự, dùng `observeOn(queueScheduler)` ở ranh giới của chuỗi sự kiện, sau đó tích lũy bằng `scan` và đưa kết quả sang `toSignal()`.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  observeOn,
  queueScheduler,
  scan,
  startWith,
} from 'rxjs';

type CounterAction =
  | { type: 'increment' }
  | { type: 'reset' };

function counterReducer(
  count: number,
  action: CounterAction,
): number {
  return action.type === 'increment' ? count + 1 : 0;
}

@Component({
  selector: 'app-scheduled-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Số lượng: {{ count() }}</p>
    <p>Gấp đôi: {{ doubled() }}</p>
    <button type="button" (click)="increment()">Tăng</button>
    <button type="button" (click)="reset()" [disabled]="count() === 0">
      Đặt lại
    </button>
  `,
})
export class ScheduledCounterComponent {
  private readonly actions = new Subject<CounterAction>();

  readonly count = toSignal(
    this.actions.pipe(
      observeOn(queueScheduler),
      scan(counterReducer, 0),
      startWith(0),
    ),
    { requireSync: true },
  );

  readonly doubled = computed(() => this.count() * 2);

  increment(): void {
    this.actions.next({ type: 'increment' });
  }

  reset(): void {
    this.actions.next({ type: 'reset' });
  }
}
```

Giải thích:

1. Component chỉ phát **action có chủ đích** từ handler. Reducer không phát action mới trong lúc tính state.
2. `observeOn(queueScheduler)` cho một ranh giới xử lý theo hàng đợi nếu chuỗi sau này xuất hiện kích hoạt lồng nhau. Với component đơn giản hiện tại, có thể bỏ toán tử này mà hành vi vẫn đúng.
3. `scan(counterReducer, 0)` tính state sau từng action.
4. `startWith(0)` nằm sau `scan` để phát trạng thái khởi tạo cho consumer. Vì phát đồng bộ, `toSignal(..., { requireSync: true })` có cơ sở nhận giá trị ngay trong lúc subscribe.
5. `doubled = computed(...)` chỉ suy ra từ state, không gửi action ngược vào nguồn.
6. `toSignal()` mặc định gắn subscription với vòng đời injection context của component; khi component hủy, subscription được dọn, không cần một `subscribe()` trôi nổi.

**Không sao chép máy móc `requireSync: true`:** nếu thay pipeline thành một HTTP Observable hoặc đặt `observeOn(asapScheduler)` **sau** `startWith` làm thông báo khởi tạo cũng bị hoãn, hợp đồng phát đồng bộ có thể không còn đúng. Khi không bảo đảm synchronous emission, dùng `initialValue` có ý nghĩa hoặc xử lý giá trị `undefined` trước emission đầu tiên.

### Trường hợp nhiều component cùng đọc state

Pipeline `scan` trên một `Subject` nóng có thể tạo accumulator **riêng theo từng subscription**, nhất là khi có consumer đăng ký muộn; mỗi consumer có thể bỏ lỡ các action đã phát trước đó. Nếu nhiều màn hình phải xem một state chung lâu sống, hãy đặt phần sở hữu và tích lũy trong service hoặc Store có vòng đời rõ ràng.

Nếu dùng `shareReplay` để chia sẻ state, quyết định cache, kết nối, `refCount` và hành vi khi không còn consumer. Một service giữ state bằng Signal hoặc NgRx Store thường rõ ràng hơn việc mong đợi một Subject nóng cùng nhiều pipeline `scan` tự đồng bộ state với nhau.

## 10. `toSignal()`, replay đồng bộ và vòng đời Angular

Angular `toSignal()` chuyển Observable thành Signal. Observable nguồn có thể phát **ngay trong lúc `toSignal()` thiết lập subscription**. Điều này có nghĩa trạng thái có thể thay đổi trước khi lời gọi `toSignal()` trả về.

### Khi nguồn được bảo đảm phát đồng bộ

```ts
import { BehaviorSubject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context của Angular:
const source$ = new BehaviorSubject<number>(5);

const current = toSignal(source$, {
  requireSync: true,
});

// current() có giá trị number, ban đầu là 5.
```

`BehaviorSubject` đang hoạt động có giá trị hiện hành ngay khi subscriber mới đăng ký. Trong trường hợp này `requireSync: true` phù hợp. Cần chú ý nếu thay `source$` bằng một chuỗi có `observeOn(asapScheduler)` đặt ở cuối, việc phát đến `toSignal` không còn đồng bộ, dù bản thân `BehaviorSubject` phát ngay cho upstream.

### Khi nguồn không có giá trị ngay

```ts
type DataState =
  | { kind: 'loading' }
  | { kind: 'ready'; data: string }
  | { kind: 'error'; message: string };

const state = toSignal(httpState$, {
  initialValue: { kind: 'loading' } as DataState,
});
```

Đây là minh họa trong component/service có injection context, nơi `httpState$` đã được tạo bằng HTTP + các toán tử xử lý trạng thái. Đừng dùng `requireSync` cho một nguồn chưa có hợp đồng phát đồng bộ. Nếu không truyền `initialValue`, giá trị Signal có thể là `undefined` trước emission đầu tiên; đó có thể là lựa chọn đúng nếu template xử lý rõ ràng.

### Không lấy scheduler để “sửa” một effect tự cập nhật state

Một hiệu ứng Angular (hoặc observer RxJS) đọc state rồi tự phát action để sửa lại state đang đọc có thể tạo chu trình khó kiểm soát. Giải pháp tốt hơn thường là:

- Đặt quy tắc hợp lệ ngay trong reducer hoặc ở điểm tiếp nhận action.
- Dùng `computed` cho dữ liệu suy ra đồng bộ.
- Gọi HTTP, ghi storage hoặc thao tác bên ngoài tại biên effect có hợp đồng rõ.
- Khi thực sự cần dời thời điểm xử lý, chọn scheduler và kiểm thử thứ tự mới thay vì dựa vào một dòng `delay(0)` để che triệu chứng.

Ngoài ra, scheduler của RxJS không tự bảo đảm mọi cơ chế change detection hay vòng đời Angular được thực hiện đúng nếu bạn cập nhật biến thường từ callback bên ngoài Angular. Dùng Signal, `async` pipe hoặc cơ chế cập nhật Angular tương ứng với kiến trúc ứng dụng.

## 11. Sai lầm thường gặp và cách nhận biết

### Sai lầm 1: “Observable luôn chạy bất đồng bộ”

`of`, `BehaviorSubject`, `ReplaySubject` và các nguồn tự viết có thể phát ngay. Nếu logic cần chạy **sau** `subscribe()`, phải thiết kế sự phụ thuộc đó rõ ràng hoặc chủ động đặt ranh giới scheduling.

### Sai lầm 2: “Đặt `observeOn(queueScheduler)` ở mỗi consumer sẽ tự bảo đảm toàn cục”

Mỗi consumer có thể tạo một tuyến phân phối riêng. Khi yêu cầu nhiều subscriber cùng thấy một thứ tự chung, cần một **điểm lên lịch và multicast chung**; hoặc tốt hơn là một nơi sở hữu duy nhất của state.

### Sai lầm 3: “`queueScheduler` biến mọi emission thành bất đồng bộ”

Không đúng. Khi hàng đợi chưa có công việc đang flush, scheduled action có thể chạy ngay. `queueScheduler` hữu ích để tránh một số callback lồng nhau trong lúc flush, nhưng không tương đương `asapScheduler`.

### Sai lầm 4: “Bỏ vòng đệ quy bằng scheduler là đã sửa xong logic”

Nếu một consumer nhận giá trị rồi phát lại mãi mãi, chuyển từ lồng stack sang hàng đợi vẫn có thể khiến luồng không dừng. Cần điều kiện chuyển trạng thái và kết thúc rõ ràng.

### Sai lầm 5: “`observeOn` làm nguồn HTTP được gửi muộn”

`observeOn` điều phối thông báo downstream; nó **không mặc định trì hoãn việc đăng ký upstream**. Nếu thực sự cần thay thời điểm subscribe đối với Observable lạnh, hiểu cách `subscribeOn` hoạt động và các hệ quả với vòng đời/hủy.

### Sai lầm 6: “Cache `shareReplay(1)` luôn phát ngay nên có thể dùng `requireSync`”

Chỉ khi cache đã có emission và nhánh downstream không làm mất tính đồng bộ. `shareReplay` chưa khởi tạo nguồn hoặc chưa nhận kết quả có thể **chưa phát gì** khi đăng ký. Đừng đặt hợp đồng `requireSync` dựa trên sự may mắn “cache thường đã nóng”.

### Sai lầm 7: “Replay một event đồng nghĩa nên thực thi lại lệnh”

Replay giúp consumer mới dựng lại dữ liệu, không phải quyền tự thực thi lại tác vụ có tác dụng phụ. Sự kiện tạo đơn hàng, thanh toán hoặc điều hướng cần quy tắc xử lý khác với state được phép phát lại.

### Sai lầm 8: “Dùng `setTimeout(..., 0)` là đủ để giải quyết thứ tự”

Timer thay đổi thời điểm xử lý nhưng không làm rõ ai sở hữu state, liệu giá trị cũ còn hợp lệ hay có vòng phản hồi hay không. Nếu cần hoãn, hãy chọn scheduler phù hợp và kiểm thử việc phát/hủy; nếu nguyên nhân là phụ thuộc vòng, sửa cấu trúc trước.

## 12. Kiểm thử reentrancy và scheduler theo thứ tự quan sát

Không cần đợi thời gian thực để chứng minh lỗi thứ tự đồng bộ. Một mảng ghi log và những lần `next()` trực tiếp đủ để tạo test ổn định.

### Test 1: tái hiện thứ tự đảo ở Subject thông thường

```ts
import { Subject } from 'rxjs';

describe('Subject reentrancy', () => {
  it('có thể gọi callback lồng nhau khi subscriber phát tiếp', () => {
    const subject = new Subject<number>();
    const events: string[] = [];

    subject.subscribe(value => {
      events.push('A' + value);
      if (value === 1) subject.next(2);
    });
    subject.subscribe(value => events.push('B' + value));

    subject.next(1);

    expect(events).toEqual(['A1', 'A2', 'B2', 'B1']);
  });
});
```

Test cố tình kiểm tra **hành vi có thể xảy ra**, không coi thứ tự đảo là mục tiêu thiết kế. Sau khi thấy đường đi tái nhập, có thể kiểm thử một biên lên lịch chung.

### Test 2: một hàng đợi chung giữ thứ tự phát

```ts
import {
  Subject,
  observeOn,
  queueScheduler,
  share,
} from 'rxjs';

describe('queueScheduler + multicast', () => {
  it('đợi xử lý xong giá trị 1 trước khi giao giá trị 2', () => {
    const subject = new Subject<number>();
    const events: string[] = [];
    const shared$ = subject.pipe(
      observeOn(queueScheduler),
      share(),
    );

    const first = shared$.subscribe(value => {
      events.push('A' + value);
      if (value === 1) subject.next(2);
    });
    const second = shared$.subscribe(value => {
      events.push('B' + value);
    });

    subject.next(1);

    expect(events).toEqual(['A1', 'B1', 'A2', 'B2']);
    first.unsubscribe();
    second.unsubscribe();
  });
});
```

Trong test này, `queueScheduler` không tạo chậm trễ bằng mili giây: cả hai lần phát vẫn có thể hoàn thành **trước khi `subject.next(1)` trả về**. Điều được xác minh là không còn **phát lồng xuống subscriber** khi một thông báo đang được phân phối qua hàng đợi chung.

### Test 3: kiểm chứng một thông báo được hoãn bằng scheduler ảo

```ts
import { observeOn, of } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('observeOn với scheduler ảo', () => {
  it('không giao thông báo trước khi scheduler được flush', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    const values: number[] = [];
    of(7).pipe(
      observeOn(scheduler, 1),
    ).subscribe(value => values.push(value));

    expect(values).toEqual([]);

    scheduler.flush();
    expect(values).toEqual([7]);
  });
});
```

Đây là test về **thời điểm giao thông báo**, không phải test vòng đời server. `observeOn(scheduler, 1)` yêu cầu scheduler ảo giao thông báo sau một đơn vị thời gian ảo; `flush()` chủ động xử lý các tác vụ đã lên lịch.

### Những ca biên nên bổ sung

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Nguồn `of`/`BehaviorSubject` phát ngay | Callback có thể chạy trước khi `subscribe()` trả về. |
| `ReplaySubject` đã lưu 2 giá trị | Subscriber đến muộn nhận replay ngay theo thứ tự lưu trữ còn hợp lệ. |
| `shareReplay` chưa có dữ liệu | Không giả định có emission đồng bộ đầu tiên. |
| Consumer A gọi `next(2)` khi xử lý 1 | Subject thông thường có thể cho B nhận 2 trước 1. |
| Dùng `observeOn(queueScheduler)` trước `share()` | A và B nhận 1 xong mới nhận 2 trong ví dụ được thiết kế. |
| Callback tự phát vô hạn | Nhận diện điều kiện vòng lặp, không cho rằng scheduler tự sửa nghiệp vụ. |
| `observeOn(asapScheduler)` | Callback downstream không chạy ngay bên trong lời gọi subscribe đồng bộ. |
| Hủy subscription trước khi công việc đã lên lịch chạy | Consumer không nhận thông báo đã bị hủy. |
| Angular component bị hủy | Subscription của `toSignal`/`async` pipe/`takeUntilDestroyed` được dọn. |
| HTTP đang chạy và chuyển truy vấn | `switchMap` hủy đăng ký request cũ, không để dữ liệu cũ cập nhật UI; đây là vấn đề khác với reentrancy. |

Khi kiểm thử Angular, có thể kết hợp `TestBed` với fake Observable kiểm soát thời điểm phát hoặc sử dụng `TestScheduler` cho toán tử RxJS. Tránh test dựa vào việc chờ một khoảng thời gian thật trong khi điều quan trọng là **thứ tự nhân quả**.

## 13. Bài tập thực hành: service sự kiện và màn hình Angular

**Bối cảnh:** Một service Angular phát sự kiện `counterChanged` cho nhiều component. Component A có quy tắc: khi nhận giá trị 1 thì phát tiếp giá trị 2 để mô phỏng bước chuyển tiếp. Component B ghi lại thứ tự giá trị đã nhận. Ngoài ra, một khu vực hiển thị trạng thái cuối cần đọc state khi được tạo muộn.

**Nhiệm vụ:**

1. Tạo `Subject<number>` và hai subscriber A/B như ví dụ phần 3. Ghi lại thứ tự các callback khi gọi `next(1)` và giải thích vì sao B có thể thấy 2 trước 1.
2. Thay đường phân phối thành một pipeline `observeOn(queueScheduler)` kết hợp `share()` **trước khi** đăng ký A/B. Xác minh thứ tự mới và giải thích việc xếp hàng khi scheduler đang flush.
3. Thử `observeOn(asapScheduler)` và dùng test với scheduler ảo hoặc một phương pháp kiểm soát microtask phù hợp để cho thấy callback được hoãn khỏi call stack ban đầu.
4. Chuyển quy tắc tăng bộ đếm sang một reducer thuần túy. Hãy chỉ ra kiến trúc nào dễ quản lý bất biến “state không âm” hơn và vì sao không cần callback tự phát lại vào cùng Subject.
5. Dùng `ReplaySubject(1)` hoặc một state service có giá trị hiện hành để màn hình mới được tạo nhận dữ liệu trước đó. Giải thích **khi nào replay là dữ liệu hữu ích** và khi nào không nên replay command có tác dụng phụ.
6. Kết nối state vào template Angular qua `toSignal()` hoặc `async` pipe. Nếu nguồn có `observeOn(asapScheduler)` và không còn bảo đảm phát đồng bộ, chọn cách khởi tạo phù hợp thay cho `requireSync: true`.
7. Viết test xác nhận unsubscribe khi component bị hủy và test không có vòng lặp vô hạn nếu callback phát một action mới.

**Gợi ý tự đối chiếu:** khi nhận một emission mới, hãy hỏi:

- Đây là **dữ liệu** hay một **lệnh cần thực hiện đúng một lần**?
- Callback có thể gọi ngược `next()` vào chính nguồn đang phát không?
- Các subscriber có cần quan sát cùng một thứ tự hay chỉ cần kết quả cuối?
- Tôi cần **queue đồng bộ**, hoãn sang lượt sau, hay sửa quan hệ phát sự kiện?
- Nếu tạo component muộn, replay có làm phát lại hành động ngoài ý muốn không?

## 14. Ghi nhớ

1. **Nguồn Observable có thể phát đồng bộ.** `of`, `BehaviorSubject` và `ReplaySubject` có thể gọi subscriber ngay trong lúc `subscribe()`; HTTP hay cache chưa sẵn sàng thì không có bảo đảm tương tự.
2. **Reentrancy là lời gọi lồng, không phải chạy song song.** Một subscriber phát tiếp vào cùng `Subject` có thể khiến subscriber khác thấy giá trị mới trước giá trị cũ.
3. **`queueScheduler` tuần tự hóa các công việc phát sinh khi đang flush nhưng vẫn là scheduler đồng bộ.** Nó không phải microtask và không tự sửa vòng phản hồi vô hạn.
4. **Đặt ranh giới điều phối chung khi cần thứ tự multicast.** `observeOn(queueScheduler)` trước `share()` giúp ví dụ nhiều subscriber có một hàng đợi thông báo thống nhất.
5. **`asapScheduler` tạo ranh giới bất đồng bộ ngắn; `asyncScheduler` dùng scheduling kiểu timer.** Chọn theo hợp đồng thời gian chứ không theo thói quen dùng `delay(0)`.
6. **`observeOn` và `subscribeOn` khác nhau.** Một toán tử lên lịch thông báo downstream, toán tử kia lên lịch thiết lập subscription upstream.
7. **Signals và reducer thuần túy giúp giữ luồng một chiều.** Ưu tiên action → state → template; hạn chế effect hoặc observer tự đẩy state quay ngược thành action không kiểm soát.
8. **`requireSync` chỉ hợp lệ khi nguồn bảo đảm phát đồng bộ.** Khi có scheduler hoãn thông báo hoặc HTTP bất đồng bộ, dùng `initialValue` đúng ngữ nghĩa hoặc xử lý `undefined`.
9. **Replay dữ liệu, thận trọng khi replay lệnh.** Cơ chế giữ lịch sử không thay thế quy tắc thực thi một lần, quản lý subscription hay xác nhận giao dịch máy chủ.
10. **Kiểm thử thứ tự bằng ghi log và scheduler ảo.** Kiểm tra cả reentrancy đồng bộ, hàng đợi, hủy subscription và thời điểm emission đầu tiên trước khi đưa luồng vào Angular UI.
