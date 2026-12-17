# Hiểu trạng thái nguồn sau complete, error và khi không còn subscriber

Một Angular component hiển thị danh sách sản phẩm và một component khác hiển thị tổng số sản phẩm. Cả hai dùng chung một HTTP Observable để tránh tải lặp. Khi một component bị hủy, điều gì xảy ra với request? Khi HTTP **complete** rồi component mới subscribe, nó nhận dữ liệu cache hay tạo request mới? Nếu request **error**, lỗi có bị cache mãi khiến người dùng không thể thử lại? Với một WebSocket không bao giờ complete, ai đóng kết nối khi người xem cuối cùng rời trang?

Không thể trả lời chỉ bằng câu “đã dùng `shareReplay(1)`”. Cần phân biệt **trạng thái terminal của nguồn**, **trạng thái kết nối upstream**, **số subscription đang tiêu thụ** và **chính sách reset/cache** của operator chia sẻ.

Bài thuộc chương **Chia sẻ và cache** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong Angular với Signals, RxJS và NgRx, việc tổ chức luồng đồng bộ/bất đồng bộ, dọn subscription, hủy request lỗi thời và kiểm thử trạng thái đều phụ thuộc vào bốn yếu tố đó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `complete`, `error`, `unsubscribe` và tình trạng “không còn subscriber” đối với nguồn dùng chung.
2. Dự đoán điều gì xảy ra với **subscriber đang hoạt động** và **subscriber đến sau** của `Subject`, `BehaviorSubject`, `ReplaySubject`, `share` và `shareReplay`.
3. Hiểu `refCount: true`/`false` khi upstream vẫn còn sống, khi HTTP chưa trả dữ liệu và khi HTTP đã complete.
4. Giải thích vì sao `shareReplay` thường giữ cache sau complete nhưng reset sau lỗi chưa được bắt; phân biệt lỗi terminal với lỗi được chuyển thành **giá trị state**.
5. Dùng `share({ connector, resetOnError, resetOnComplete, resetOnRefCountZero })` khi cần điều khiển reset chi tiết.
6. Thiết kế việc làm mới và vô hiệu hóa cache theo yêu cầu nghiệp vụ, khóa dữ liệu và quyền truy cập.
7. Gắn chính sách chia sẻ với `AsyncPipe`, `toSignal`, Signals và NgRx mà không tạo thêm nguồn sự thật không cần thiết.
8. Kiểm thử số lần tạo nguồn, teardown, replay, reset sau complete/error và kết nối lại khi subscriber cuối rời đi.

## 2. Bốn khái niệm độc lập cần phân biệt

Hãy xem một nguồn như `HttpClient.get(...)` hoặc WebSocket rồi được bọc trong operator `share` hay `shareReplay`.

| Khái niệm | Câu hỏi nó trả lời | Điều **không** được suy ra |
| --- | --- | --- |
| **Source terminal** | Nguồn đã phát `complete` hay `error` chưa? | Không đồng nghĩa mọi lần subscribe sau đó đều tự chạy request mới. |
| **Upstream connection** | Operator chia sẻ có đang giữ subscription đến nguồn không? | Một consumer đóng không có nghĩa upstream lập tức đóng nếu còn consumer khác. |
| **Subscriber count** | Có bao nhiêu consumer còn giữ subscription vào kết quả chia sẻ? | Về 0 không tự làm một `Subject` complete/error. |
| **Replay/cache state** | Có giữ các giá trị trước đó để phát lại cho consumer đến sau không? | Cache tồn tại không đảm bảo dữ liệu còn tươi hoặc đúng người dùng hiện hành. |

Khi nói “nguồn hết rồi”, phải làm rõ **đã complete/error** hay **bị unsubscribe trước khi terminal**. Hai tình huống có thể tạo hành vi đăng ký lại hoàn toàn khác nhau.

### 2.1. Complete không phải unsubscribe

- `complete` là **notification terminal từ Observable**: kết thúc bình thường; một subscription đang hoạt động nhận callback `complete`.
- `error` là **notification terminal từ Observable**: kết thúc do lỗi, không thể tiếp tục phát `next` từ chính phiên Observable đã error.
- `unsubscribe` là **hành động đóng subscription của consumer**. Nó không tự tạo một notification `complete` hay `error` cho consumer đó.
- Khi consumer cuối unsubscribe, operator có thể **ngắt kết nối upstream** theo chính sách `refCount`. Đây không phải một lần complete của nguồn và cũng không luôn xóa cache.

```mermaid
flowchart TD
    A[Consumer A] --> S[Shared Observable]
    B[Consumer B] --> S
    S --> U[Upstream source]
    U -->|next| S
    U -->|complete| C[Terminal thành công]
    U -->|error| E[Terminal lỗi]
    A -->|unsubscribe| X[Chỉ A ngừng nghe]
    B -->|unsubscribe sau A| Z[Subscriber count = 0]
    Z --> P{Chính sách refCount/reset}
    P -->|Ngắt upstream| R[Teardown / có thể reset]
    P -->|Giữ kết nối| K[Upstream có thể tiếp tục]
    C --> L{Chính sách cache sau complete}
    E --> M{Chính sách reset sau error}
```

Đây là mô hình khái niệm, không phải sơ đồ bảo đảm mọi operator có hành vi giống nhau. `share`, `shareReplay` và các loại Subject khác nhau chính ở các nhánh chính sách.

## 3. Nguồn gốc: cold Observable và hot Subject

### 3.1. Cold Observable: mỗi subscription có thể tạo công việc riêng

`HttpClient.get<T>()` trong cách dùng thông thường trả một Observable **cold**: mỗi subscription có thể khởi động một HTTP request mới.

```ts
const products$ = http.get<readonly Product[]>('/api/products');

const a = products$.subscribe();
const b = products$.subscribe();

// Không có cơ chế share: thông thường là hai request HTTP.
a.unsubscribe();
b.unsubscribe();
```

`Product` là kiểu dữ liệu sản phẩm do ứng dụng định nghĩa; `http` là một `HttpClient` đã được inject. Việc lưu Observable vào cùng một biến **không tự biến nó thành request dùng chung**.

Nếu request trả một response rồi complete, subscription A và B mỗi người hoàn tất phiên của mình. Điều đó khác với “A và B cùng nhận một response từ một request”.

### 3.2. Subject: một nguồn phát, nhiều người nghe

`Subject` là nguồn có thể phát trực tiếp cho các subscriber đang hoạt động:

```ts
import { Subject } from 'rxjs';

const subject = new Subject<number>();

const a: number[] = [];
const b: number[] = [];

const subA = subject.subscribe(value => a.push(value));
const subB = subject.subscribe(value => b.push(value));

subject.next(10); // a = [10], b = [10].
subA.unsubscribe();

subject.next(20); // a = [10], b = [10, 20].
subB.unsubscribe();

// Không có subscriber không có nghĩa subject đã complete.
subject.next(30); // Không ai nhận, Subject vẫn có thể phát sau này.
```

Từ ví dụ này rút ra hai quy tắc:

1. **Subject không tự complete khi không còn subscriber.** Chủ sở hữu nguồn phải quyết định khi nào `complete()` hoặc `error()`.
2. **Unsubscribe một consumer không ảnh hưởng trực tiếp tới consumer khác.** Nếu Subject được nuôi bằng một socket/timer riêng, việc subscriber về 0 không tự thu hồi socket/timer đó.

Vì vậy khi dùng Subject private trong Angular service, hãy phân biệt vòng đời **producer của Subject** với vòng đời **subscription của từng component**.

## 4. Subscriber đến sau nhận gì khi một Subject đã terminal?

Các loại Subject có hợp đồng replay khác nhau; không nên suy luận tất cả như `BehaviorSubject`.

| Loại nguồn | Khi nguồn đang hoạt động: subscriber mới | Sau `complete()`: subscriber mới | Sau `error(err)`: subscriber mới |
| --- | --- | --- | --- |
| `Subject<T>` | Chỉ sự kiện phát **sau** khi subscribe. | Nhận `complete` ngay; không có giá trị trước. | Nhận `error(err)` ngay. |
| `BehaviorSubject<T>` | Nhận giá trị hiện tại ngay, rồi các giá trị mới. | Nhận `complete` ngay; **không** tự replay giá trị cuối sau complete. | Nhận `error(err)` ngay, không replay giá trị trước. |
| `ReplaySubject<T>(1)` | Nhận tối đa một giá trị cũ còn trong buffer, rồi giá trị mới. | Replay giá trị còn trong buffer rồi `complete`. | Replay giá trị còn trong buffer rồi `error(err)`. |
| `AsyncSubject<T>` | Thường đợi nguồn complete mới phát giá trị cuối. | Nếu có giá trị cuối, replay giá trị đó rồi `complete`. | Nhận `error(err)`; không phát giá trị cuối thành công. |

`ReplaySubject` có buffer size và cửa sổ thời gian nên “còn trong buffer” phụ thuộc cấu hình. Trường hợp buffer rỗng vẫn nhận terminal notification tương ứng.

### 4.1. BehaviorSubject không replay sau complete

```ts
import { BehaviorSubject } from 'rxjs';

const state = new BehaviorSubject(0);

state.next(7);
state.complete();

const log: string[] = [];
state.subscribe({
  next: value => log.push(String(value)),
  complete: () => log.push('complete'),
});

console.log(log); // ['complete'], không có '7'.
```

`BehaviorSubject` rất phù hợp để cấp giá trị hiện tại **khi nó còn sống**, nhưng sau khi đã complete thì một subscriber đến sau không nhận lại state như trước. Cũng không thể gọi `next` để hồi sinh một phiên Subject đã terminal.

Nếu một HTTP cache cần replay giá trị **sau khi HTTP hoàn tất**, một `ReplaySubject(1)` hoặc `shareReplay` thường phù hợp hơn là mong `BehaviorSubject` đã complete tự hoạt động như cache.

### 4.2. ReplaySubject có thể replay rồi mới phát terminal

```ts
import { ReplaySubject } from 'rxjs';

const cached = new ReplaySubject<string>(1);
cached.next('snapshot-v1');
cached.complete();

const events: string[] = [];
cached.subscribe({
  next: value => events.push(value),
  complete: () => events.push('complete'),
});

console.log(events); // ['snapshot-v1', 'complete'].
```

Tương tự, khi `ReplaySubject` đã lưu một giá trị rồi nhận `error(err)`, late subscriber có thể nhận giá trị được replay **trước** khi nhận lỗi terminal. Điều này không có nghĩa kết nối upstream được khởi động lại: đó chỉ là notification từ Subject cũ.

## 5. `share()`: dùng chung kết nối đang hoạt động, mặc định reset sau terminal

`share()` biến nhiều subscription đồng thời trên cùng Observable chia sẻ **một subscription upstream**. Trong RxJS 7, cấu hình mặc định tương ứng với việc tạo `Subject` làm connector và reset khi lỗi, hoàn tất hoặc số subscriber về 0.

```ts
import { defer, of, share } from 'rxjs';

let requests = 0;

const source$ = defer(() => {
  requests++;
  return of('ready');
});

const shared$ = source$.pipe(share());

shared$.subscribe(); // Lần upstream #1: phát rồi complete.
shared$.subscribe(); // Lần upstream #2: reset sau complete.

console.log(requests); // 2.
```

Ví dụ dùng nguồn hoàn tất đồng bộ để minh họa dễ thấy. Nếu A và B subscribe **đồng thời khi upstream còn chạy**, cả hai dùng cùng kết nối. Nhưng khi nguồn đã complete và `share` reset, một subscriber đến **sau lần hoàn tất** sẽ tạo một upstream subscription mới.

### 5.1. Sau complete, error và khi subscriber về 0

Với cấu hình `share()` mặc định:

- **Complete:** tất cả consumer đang nghe nhận complete; kết nối được giải phóng. Subscriber mới sau đó có thể khiến một phiên upstream mới bắt đầu.
- **Error:** các consumer đang nghe nhận lỗi; mặc định operator reset và một subscriber sau đó có thể thử lại upstream.
- **Subscriber count = 0 trước terminal:** mặc định operator ngắt upstream và reset, nên người xem trở lại thường khởi động phiên mới.
- **Nguồn vẫn chạy và còn ít nhất một consumer:** việc một consumer khác unsubscribe không ngắt upstream.

Đây là hành vi phù hợp với nhiều nguồn event cần **chia sẻ khi có người nghe**, nhưng không phù hợp nếu mục tiêu là lưu một HTTP result đã complete để consumer đến sau nhận lại mà **không gọi request mới**.

### 5.2. `share` không tự cache giá trị

`share()` mặc định dùng `Subject` nên không replay emission đã xảy ra cho subscriber đến sau trong lúc upstream còn đang chạy. Ví dụ socket phát bản tin đầu lúc `t=0`; component B subscribe ở `t=3` thì B chỉ nhận các bản tin phát **từ sau `t=3`**, trừ khi upstream hay kiến trúc khác tự cung cấp snapshot.

Nếu muốn late subscriber nhận giá trị gần nhất, cần một cơ chế replay (`shareReplay` hoặc `share` với `ReplaySubject`) và phải định nghĩa rõ tuổi thọ của cache.

## 6. `shareReplay`: vừa chia sẻ vừa replay

`shareReplay({ bufferSize: 1, refCount: true })` thường dùng cho HTTP hoặc derived state cần phát lại giá trị gần nhất. Tuy nhiên, cần phân biệt ba tình trạng sau:

| Tình trạng của upstream | `shareReplay({ bufferSize: 1, refCount: true })` | `shareReplay({ bufferSize: 1, refCount: false })` |
| --- | --- | --- |
| **Đang chạy**, còn subscriber | Một upstream cho các consumer đồng thời; phát lại giá trị được cache. | Tương tự. |
| **Đang chạy**, subscriber cuối vừa rời | Unsubscribe upstream, reset bộ kết nối/cache của phiên đang chạy. | Vẫn giữ upstream subscription; nguồn có thể tiếp tục tạo sự kiện/tốn tài nguyên. |
| **Complete thành công** sau khi đã có giá trị | Giữ giá trị cuối và thông báo complete để subscriber đến sau nhận lại. | Cũng giữ cache thành công sau complete. |
| **Error chưa được bắt** | Mặc định reset sau lỗi; subscriber đến sau có thể tạo upstream mới. | Tương tự, mặc định reset sau lỗi. |
| **HTTP chưa trả response**, subscriber cuối rời | Request phía client thường bị hủy; subscriber sau tạo request mới. | Request có thể tiếp tục dù không có consumer, sau đó cache kết quả. |

Hai biến thể khác nhau chủ yếu ở **quyền giữ upstream khi mọi consumer đã rời đi trong lúc nguồn chưa terminal**.

Lưu ý: `shareReplay(1)` ở dạng tham số vị trí thường tương đương cấu hình không bật `refCount`; nếu muốn yêu cầu ngắt nguồn sống lâu khi không có consumer, nên viết dạng object `{ bufferSize: 1, refCount: true }` để hợp đồng rõ ràng.

### 6.1. Sau complete: HTTP cache được replay

```ts
import { defer, of, shareReplay } from 'rxjs';

let requests = 0;

const products$ = defer(() => {
  requests++;
  return of([{ id: 'p1', name: 'Sách' }]);
}).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

const first: string[] = [];
const second: string[] = [];

products$.subscribe(items => first.push(items[0].id));
products$.subscribe(items => second.push(items[0].id));

console.log(first);    // ['p1']
console.log(second);   // ['p1']
console.log(requests); // 1: HTTP giả lập chỉ chạy một lần.
```

Dù cả hai subscription đều complete (và sau đó số subscriber bằng 0), cache **đã hoàn tất thành công** vẫn được giữ trong `shareReplay`. Đây là khác biệt quan trọng với `share()` mặc định.

**Không kết luận:** “`refCount: true` nghĩa là cache luôn bị xóa khi số subscriber về 0.” Với `shareReplay`, cache hoàn tất thành công có thể tồn tại để phục vụ subscriber mới. `refCount` không tự biến một HTTP cache thành cache có TTL hoặc cơ chế refresh.

### 6.2. Sau error: subscriber sau có thể thử lại

```ts
import { defer, shareReplay, throwError } from 'rxjs';

let attempts = 0;

const data$ = defer(() => {
  attempts++;
  return throwError(() => new Error('network unavailable'));
}).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

data$.subscribe({ error: () => undefined });
data$.subscribe({ error: () => undefined });

console.log(attempts); // 2: lỗi terminal không bị giữ như cache thành công.
```

Trong RxJS 7, `shareReplay` reset connector sau lỗi nguồn chưa được phục hồi. Subscriber sau có thể kích hoạt upstream mới. Điều này có thể hữu ích khi mạng vừa phục hồi, nhưng cũng có thể gây **retry dồn dập** nếu nhiều consumer độc lập lần lượt subscribe trong lúc backend liên tục lỗi.

Nếu cần backoff/throttle/circuit-breaker, phải thêm một chính sách riêng; không dựa vào việc operator tự reset như một chiến lược retry hoàn chỉnh.

### 6.3. Khi không còn subscriber: cùng một source có thể tiếp tục hoặc dừng

```ts
import { Observable, shareReplay } from 'rxjs';

let starts = 0;
let teardowns = 0;

const source$ = new Observable<number>(subscriber => {
  starts++;
  subscriber.next(starts);

  // Nguồn dài hạn không tự complete.
  return () => { teardowns++; };
});

const shared$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

const valuesA: number[] = [];
const valuesB: number[] = [];

const a = shared$.subscribe(value => valuesA.push(value)); // [1]
const b = shared$.subscribe(value => valuesB.push(value)); // [1]

console.log(starts);    // 1: A và B chung một upstream.
a.unsubscribe();
console.log(teardowns); // 0: B vẫn đang nghe.

b.unsubscribe();
console.log(teardowns); // 1: refCount về 0, dọn upstream.

const c = shared$.subscribe(value => valuesB.push(value));
console.log(starts);    // 2: phiên upstream mới.
console.log(valuesB);   // [1, 2].
c.unsubscribe();
console.log(teardowns); // 2.
```

Nguồn minh họa ở đây không complete, nên khi subscriber cuối rời đi, `refCount: true` teardown và reset. Subscription tiếp theo khởi động phiên mới. Nếu dùng `refCount: false`, khi mọi consumer unsubscribe, upstream vẫn có thể tiếp tục sống; cần owner khác để quyết định lúc nào thật sự dừng.

### 6.4. Vì sao HTTP hữu hạn khác WebSocket vô hạn?

Một request HTTP thường **phát một response rồi complete**. Nếu nó được phép hoàn tất, `shareReplay` có một kết quả cuối để cache.

Một luồng WebSocket/timer thông thường có thể **không complete** trong suốt phiên. Nếu `refCount: false`, sau khi consumer cuối rời đi, nó vẫn có thể giữ socket hoặc timer, tiếp tục nhận dữ liệu vào buffer dù không ai nhìn thấy. Đây là nguồn tiêu thụ tài nguyên không mong muốn nếu service không có nhiệm vụ tiếp tục hoạt động.

Ngược lại, với `refCount: true`, ngắt kết nối khi không có người nghe thường hợp lý, nhưng nếu kết nối rất tốn chi phí và người dùng hay chuyển giữa màn hình, có thể cân nhắc **thời gian chờ ngắn trước khi đóng** bằng `share` với `resetOnRefCountZero` là notifier thay vì thay đổi `refCount` vô điều kiện.

## 7. Bảng tổng hợp: trạng thái nguồn và phản ứng với subscriber đến sau

| Nguồn/cấu hình | Sau success complete | Sau error chưa xử lý | Khi số subscriber về 0 trước terminal |
| --- | --- | --- | --- |
| `Subject` | Late subscriber nhận complete; nguồn cũ không khởi động lại. | Late subscriber nhận error cũ. | Subject vẫn tồn tại, không tự complete. |
| `BehaviorSubject` | Late subscriber chỉ nhận complete, không được cấp giá trị cuối. | Late subscriber nhận error. | State còn trong instance; nguồn không tự terminal. |
| `ReplaySubject(1)` | Replay buffer còn giữ rồi complete. | Replay buffer rồi error. | Buffer vẫn thuộc instance, không tự xóa do refCount. |
| `share()` mặc định | Reset; subscriber mới tạo upstream mới. | Reset; subscriber mới có thể thử lại. | Unsubscribe upstream và reset. |
| `shareReplay({ bufferSize: 1, refCount: true })` | Cache giá trị cuối và complete. | Reset; subscriber mới có thể thử lại. | Unsubscribe upstream và reset nếu nguồn đang chạy. |
| `shareReplay({ bufferSize: 1, refCount: false })` | Cache giá trị cuối và complete. | Reset; subscriber mới có thể thử lại. | Giữ upstream khi chưa terminal; có thể tiếp tục tốn tài nguyên. |

Các nhận định về `share` và `shareReplay` ở bảng dựa trên ngữ nghĩa RxJS 7 thông dụng. Nếu ứng dụng dùng một version khác hoặc cấu hình `share({ ... })` tùy chỉnh, phải kiểm tra contract thực tế. Đặc biệt, **cấu hình reset** làm thay đổi hành vi sau complete, error hoặc refCount = 0.

## 8. Dùng `share` để điều khiển reset chi tiết

`shareReplay` có các tham số cho buffer, cửa sổ thời gian và `refCount`, nhưng không trực tiếp cung cấp cùng tập tuỳ chọn reset như `share`. Khi muốn kiểm soát *có xóa buffer khi complete hay không*, dùng `share` với `ReplaySubject` làm connector:

```ts
import { ReplaySubject, share } from 'rxjs';

const cachedUntilInvalidated$ = source$.pipe(
  share({
    connector: () => new ReplaySubject<Result>(1),
    resetOnError: true,
    resetOnComplete: false,
    resetOnRefCountZero: true,
  }),
);
```

`source$` và `Result` là nguồn và kiểu dữ liệu do feature cung cấp. Ý nghĩa:

- `connector` tạo `ReplaySubject(1)` để phát lại giá trị gần nhất.
- `resetOnError: true` bỏ phiên chia sẻ bị lỗi, cho phép subscriber tiếp theo tạo phiên mới.
- `resetOnComplete: false` giữ buffer sau complete.
- `resetOnRefCountZero: true` ngắt và reset **khi upstream vẫn còn hoạt động** và không còn consumer.

Cấu hình này tương đương về ý tưởng cache hoàn tất với `shareReplay({ bufferSize: 1, refCount: true })` nhưng cho phép thay đổi riêng từng chính sách:

```ts
const alwaysReloadAfterComplete$ = source$.pipe(
  share({
    connector: () => new ReplaySubject<Result>(1),
    resetOnError: true,
    resetOnComplete: true,  // Subscriber sau complete tạo phiên mới.
    resetOnRefCountZero: true,
  }),
);
```

Dùng `resetOnComplete: true` khi mỗi lượt xem mới phải lấy snapshot mới mà không cần cache đã complete. Nhưng cần nhớ khi hai người subscribe **trong lúc upstream còn chạy**, họ vẫn chia sẻ cùng kết nối.

### 8.1. Trì hoãn ngắt upstream sau khi người cuối rời đi

`resetOnRefCountZero` có thể nhận một hàm trả về Observable notifier, cho phép trì hoãn việc ngắt:

```ts
import { share, timer } from 'rxjs';

const streamWithGracePeriod$ = liveSource$.pipe(
  share({
    resetOnError: true,
    resetOnComplete: true,
    resetOnRefCountZero: () => timer(5000),
  }),
);
```

Ví dụ định nghĩa **khoảng chờ 5 giây**: nếu không có subscriber mới, kết nối có thể được ngắt/reset sau khoảng chờ. Nếu một subscriber quay lại trước khi notifier phát, việc reset đang chờ được hủy để tái sử dụng kết nối hiện có.

Đây là chiến lược hữu ích cho nguồn đắt đỏ như WebSocket khi người dùng mở/đóng component liên tục. Đổi lại, trong khoảng chờ, upstream vẫn có thể chạy dù không có consumer; phải đánh giá chi phí và chính sách nghiệp vụ.

## 9. Khi bắt lỗi rồi cache: error notification khác error state

Một lỗi HTTP có thể được xử lý theo hai hợp đồng rất khác nhau:

1. **Error là terminal notification**: Observable kết thúc bằng `error`, và `shareReplay` mặc định reset sau lỗi.
2. **Error là một giá trị state**: `catchError` chuyển lỗi thành `{ status: 'error' }` rồi Observable có thể hoàn tất thành công. Khi đó `shareReplay` có thể **cache chính error state này** sau complete.

### 9.1. Bắt lỗi *trước* `shareReplay` có thể giữ error state lâu dài

```ts
import { catchError, of, shareReplay } from 'rxjs';

type LoadState<T> =
  | { status: 'ready'; data: T }
  | { status: 'error'; message: string };

const requestState$ = api.loadOnce().pipe(
  map((data): LoadState<Data> => ({ status: 'ready', data })),
  catchError(() => of<LoadState<Data>>({
    status: 'error',
    message: 'Không tải được dữ liệu.',
  })),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`api.loadOnce()`, `Data` và import `map` được giả định thuộc feature hiện tại. Nếu request lỗi, `catchError` phát **một giá trị** rồi hoàn tất. `shareReplay` nhìn thấy lần complete bình thường và giữ error state trong buffer. Người xem mới có thể **chỉ thấy lỗi đã cache**, không có request mới.

Đây có thể là quyết định có chủ đích (ví dụ cần hiện lỗi tới mọi consumer cho tới khi người dùng bấm retry), nhưng không được tưởng rằng “`shareReplay` tự reset sau error nên error state này chắc chắn sẽ tự thử lại”.

### 9.2. Bắt lỗi *sau* `shareReplay`

```ts
const rawRequest$ = api.loadOnce().pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

const viewState$ = rawRequest$.pipe(
  map((data): LoadState<Data> => ({ status: 'ready', data })),
  catchError(() => of<LoadState<Data>>({
    status: 'error',
    message: 'Không tải được dữ liệu.',
  })),
);
```

Ở đây upstream `rawRequest$` thực sự nhận error terminal và theo mặc định reset; một subscriber **mới** sau lỗi có thể khiến `api.loadOnce()` chạy lại. Consumer hiện tại vẫn nhận error state qua `catchError` downstream. Tuy nhiên, việc đã xử lý lỗi không làm subscription đó tự sống lại: nếu pipeline downstream đã phát fallback rồi complete, **cùng một subscription** không tự thử lại; cần subscriber mới hoặc một trigger retry/refresh rõ ràng.

**Điểm quyết định:** Bạn muốn *đợi một hành động retry*, *tự thử lại có giới hạn* hay *cho mỗi người đăng ký mới thử lại*? Chính sách này phải được viết trong contract, không để vị trí `catchError` vô tình quyết định.

### 9.3. `retry` và cache

`retry({ count: 2, delay: 500 })` thường nên đặt tại tầng request trước khi chuyển thành error state, nếu nghiệp vụ cho phép thử lại. Khi request thành công sau retry, một cache có replay sẽ giữ kết quả cuối. Khi mọi lần thử đều thất bại, hãy quyết định error được đưa thành state, phát terminal hay ghi vào Store, rồi kiểm thử người dùng có thể khởi động một chiến dịch mới.

Không dùng retry tự động vô hạn với lỗi quyền truy cập, request không idempotent hoặc tình huống backend giới hạn lưu lượng.

## 10. `windowTime` không phải TTL tự động refetch

Một hiểu nhầm phổ biến là thêm `windowTime: 60_000` vào `shareReplay` rồi cho rằng “sau một phút sẽ có request mới”.

```ts
const cached$ = api.loadOnce().pipe(
  shareReplay({
    bufferSize: 1,
    windowTime: 60_000,
    refCount: true,
  }),
);
```

`windowTime` quy định **thời gian giữ emission trong replay buffer**, không phải đồng hồ tự tạo lại upstream. Sau khi HTTP complete, buffer có thể hết hạn nhưng connector vẫn đã complete và không tự khởi động request mới. Một subscriber đến quá muộn có thể nhận **complete mà không nhận giá trị nào** nếu buffer đã bị cắt bỏ.

Để có TTL dạng “sau một phút, lần subscribe tiếp theo phải refetch”, cần một chính sách **invalidate/recreate cache** riêng, hoặc cơ chế reset phù hợp. TTL của bộ nhớ và TTL của dữ liệu nghiệp vụ cũng có thể khác nhau: thông tin người dùng, quyền truy cập, tồn kho hay giá sản phẩm có quy tắc hết hạn riêng.

## 11. Angular service: làm mới rõ ràng, không phụ thuộc vào việc gỡ subscriber

Đối với giao diện cần cập nhật sau nút “Làm mới”, có thể xây một luồng state dài hạn do service sở hữu. Lệnh refresh làm phát **trigger** mới, `switchMap` hủy request chưa xong trước đó và bắt đầu request mới, còn `shareReplay` cho nhiều component chia sẻ kết quả.

### 11.1. API và trạng thái

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type Product = Readonly<{
  id: string;
  name: string;
  inStock: boolean;
}>;

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  loadAll(): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products');
  }
}
```

Ví dụ giả định ứng dụng cấu hình `provideHttpClient()`, API trả tập dữ liệu đúng schema và không lẫn phạm vi quyền truy cập giữa các người dùng. Trong môi trường thực tế, cần kiểm tra dữ liệu từ backend tại ranh giới tin cậy thay vì chỉ dựa vào kiểu generic của `HttpClient`.

### 11.2. Facade quản lý refresh và chia sẻ request

```ts
import { Injectable, inject } from '@angular/core';
import {
  BehaviorSubject,
  Observable,
  catchError,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';

export type CatalogState =
  | Readonly<{ status: 'loading' }>
  | Readonly<{ status: 'ready'; products: readonly Product[] }>
  | Readonly<{ status: 'error'; message: string }>;

@Injectable({ providedIn: 'root' })
export class CatalogFacade {
  private readonly api = inject(CatalogApi);

  // Giữ phiên bản refresh cuối cùng, kể cả khi chưa có consumer.
  private readonly refreshVersion = new BehaviorSubject(0);

  readonly state$: Observable<CatalogState> = this.refreshVersion.pipe(
    switchMap(() => this.api.loadAll().pipe(
      map((products): CatalogState => ({
        status: 'ready',
        products,
      })),
      catchError(() => of<CatalogState>({
        status: 'error',
        message: 'Không tải được danh sách.',
      })),
      startWith({ status: 'loading' } as CatalogState),
    )),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  refresh(): void {
    this.refreshVersion.next(this.refreshVersion.value + 1);
  }
}
```

Phân tích vòng đời của **luồng tổng**:

1. `refreshVersion` là `BehaviorSubject` private có giá trị khởi đầu `0`. Khi consumer đầu tiên subscribe vào `state$`, nó phát phiên bản hiện tại và bắt đầu một HTTP request.
2. Hai component subscribe **đồng thời** vào `state$` chia sẻ một subscription upstream nhờ `shareReplay`. Chúng có thể cùng nhận `loading` và `ready` của một lượt tải.
3. Khi bấm `refresh()` trong lúc còn consumer, `switchMap` hủy request đang chờ (nếu còn), phát `loading` rồi gọi API lần mới.
4. Lỗi HTTP được chuyển thành `CatalogState.error` ở **inner**. Nguồn `refreshVersion` vẫn sống để xử lý lần refresh sau.
5. Khi consumer cuối cùng rời đi, `refCount: true` ngắt upstream vì `refreshVersion` là nguồn sống lâu. Nếu sau đó có consumer mới, pipeline subscribe lại và tải **lượt mới**. Đây là chủ đích của mô hình “làm mới khi có người xem”, không phải cache thành công vĩnh viễn.

**So sánh với HTTP `loadOnce().pipe(shareReplay(...))`:** Trong facade này, Observable ngoài là `BehaviorSubject` **không complete**, dù từng request HTTP bên trong đã complete. Vì vậy khi subscriber về 0, `refCount: true` reset pipeline và lần đăng ký sau **khởi động lại**. Với một HTTP finite được shareReplay trực tiếp, cache sau complete có thể vẫn được giữ. Phân biệt này rất quan trọng khi quyết định chính sách cache.

### 11.3. Component dùng `AsyncPipe`

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-catalog',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <button (click)="facade.refresh()">Làm mới</button>

    @if (facade.state$ | async; as state) {
      @switch (state.status) {
        @case ('loading') {
          <p>Đang tải...</p>
        }
        @case ('error') {
          <p>{{ state.message }}</p>
        }
        @case ('ready') {
          @for (product of state.products; track product.id) {
            <p>{{ product.name }}</p>
          } @empty {
            <p>Danh sách trống.</p>
          }
        }
      }
    }
  `,
})
export class CatalogComponent {
  readonly facade = inject(CatalogFacade);
}
```

`AsyncPipe` subscribe vào `state$` khi view được tạo và unsubscribe khi view bị hủy. Nếu tất cả view rời đi, upstream của facade có thể được ngắt như đã phân tích. Nếu root service được dùng bởi một consumer lâu dài khác, component rời đi **không đồng nghĩa** subscriber count = 0.

Một form tìm kiếm chỉ lọc dữ liệu **đã tải** có thể dùng `combineLatest([state$, filters$])` và hàm projection thuần. Đổi filter cục bộ không nên vô tình tạo HTTP mới. Nếu bộ lọc làm thay đổi truy vấn server, nó phải trở thành input của chuỗi tải có khóa và chính sách `switchMap` riêng.

### 11.4. Vì sao không dùng `refCount: false` để ép cache lâu dài?

Đổi `refCount` thành `false` trong luồng tổng này có nghĩa service có thể tiếp tục giữ subscription tới `refreshVersion` **ngay cả khi mọi view đã rời đi**, sau khi đã được kết nối lần đầu. Với nguồn dài hạn và trigger refresh, điều này có thể giữ hoạt động hoặc tài nguyên không mong muốn.

Nếu nghiệp vụ cần cache dữ liệu bền vững giữa các màn hình, nên thiết kế **Store hoặc cache service có lifecycle, khóa và invalidation riêng**, thay vì chỉ tắt `refCount` trên mọi chuỗi sống dài.

## 12. Cache phải có khóa và chính sách làm mới

Một HTTP response phụ thuộc vào người dùng, tenant, bộ lọc server hoặc `productId`. Một cache không có khóa có thể trả dữ liệu đúng kiểu nhưng **sai ngữ cảnh**.

### 12.1. Đặt `shareReplay` trong phương thức không tự tạo cache dùng chung

```ts
getById(id: string): Observable<Product> {
  return this.http.get<Product>('/api/products/' + id).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Nếu component A gọi `getById('p1')` và component B gọi `getById('p1')` **hai lần riêng biệt**, mỗi lần gọi method tạo **một Observable mới** với `shareReplay` riêng. Kết quả có thể là hai HTTP request.

Để thực sự cache theo key, service phải giữ **cùng Observable instance** cho cùng khóa, hoặc dùng Store/query cache chuyên dụng với chính sách invalidation. Ví dụ tối giản:

```ts
private readonly byId = new Map<string, Observable<Product>>();

getById(id: string): Observable<Product> {
  const existing = this.byId.get(id);
  if (existing) return existing;

  const request$ = this.http.get<Product>(
    '/api/products/' + encodeURIComponent(id),
  ).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  this.byId.set(id, request$);
  return request$;
}

invalidate(id: string): void {
  this.byId.delete(id);
}
```

Các method và `byId` này là thành viên của một service giả định đã inject `HttpClient`. Đây là **cache tối giản để giải thích danh tính Observable**, chưa phải cache production hoàn chỉnh. Khi `invalidate(id)`, các subscriber **đang giữ Observable cũ** vẫn dùng phiên cũ; những lần gọi `getById(id)` sau đó mới lấy instance mới. Service phải quản lý kích thước cache, lỗi, TTL, quyền truy cập và các request đang chạy theo yêu cầu nghiệp vụ.

### 12.2. Những trường hợp phải invalidate

- Người dùng đăng xuất, chuyển tài khoản hoặc tenant: không được phát lại dữ liệu cache thuộc tài khoản trước.
- Cập nhật sản phẩm thành công: cache của sản phẩm và các danh sách liên quan có thể cần làm mới.
- Quy tắc TTL, ETag, thay đổi phiên API hoặc chính sách dữ liệu đã hết hạn.
- Tham số lọc/sort/phân trang **do server xử lý** thay đổi: cần khóa mới hoặc làm mới đúng truy vấn.
- Có yêu cầu “refresh now” tường minh: cache không tự đoán người dùng muốn tải mới chỉ từ việc subscribe.

**Cache không thay thế authorization.** Backend vẫn phải kiểm tra quyền cho mọi request. Cache trên client cần được scope theo phiên/người dùng phù hợp để tránh lộ thông tin giữa các phiên đăng nhập trên cùng thiết bị.

## 13. Vòng đời với Signals và NgRx

### 13.1. `toSignal` trở thành một consumer thực sự

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context của một component:
readonly catalog = toSignal(this.facade.state$, {
  initialValue: { status: 'loading' } as CatalogState,
});
```

`toSignal` subscribe ngay khi được tạo và mặc định cleanup theo injection context. Vì vậy nếu nó được tạo trong root service, subscription có thể sống lâu theo root service; nếu được tạo trong component, subscription thường ngừng khi component đó bị hủy.

Không tạo `toSignal` mới trong `computed` hoặc event handler mỗi lần muốn đọc state: điều này có thể sinh nhiều subscription, làm thay đổi refCount và số request upstream. Với cùng source cold, nếu vừa dùng `AsyncPipe` vừa dùng `toSignal`, cần cân nhắc chia sẻ nguồn trước khi thêm nhiều consumer.

### 13.2. Signals không có notification terminal như Observable

Một `signal<LoadState<T>>` giữ giá trị đồng bộ; nó không có giao thức `complete`/`error`/`unsubscribe` như RxJS Observable. Nếu cần biểu diễn lỗi hay hoàn tất tải trong Signals, dùng **giá trị trạng thái** như `{ status: 'error' }` hoặc `{ status: 'ready' }`; không giả định “signal error” có ngữ nghĩa như Observable error.

```ts
private readonly stateInternal =
  signal<CatalogState>({ status: 'loading' });

readonly state = this.stateInternal.asReadonly();

// Khi có một kết quả API hợp lệ:
this.stateInternal.set({ status: 'ready', products });
```

Đoạn minh họa giả định nằm trong một lớp đã import `signal`, có `products` kiểu `readonly Product[]`. Chỉ producer được `set`/`update`; consumer dùng `state()` để đọc. `asReadonly()` không đóng băng sâu object được lưu, nên vẫn cần kỷ luật bất biến payload.

### 13.3. Với NgRx, Store là nguồn sự thật bền hơn vòng đời view

Một feature NgRx có thể lưu `status`, `entities`, `loadedAt` và `currentQueryKey`. Component đọc selector, dispatch action `loadRequested` hoặc `refreshRequested`; Effect điều phối HTTP và reducer cập nhật state. Khi component unsubscribe selector, **Store không vì vậy xóa state**, trừ khi application cố ý có action reset/unload feature.

Nếu Effect dùng `shareReplay` nội bộ, cần xác định có làm nhiều effect/subscriber cùng giữ upstream hay không, và khi action mới phải invalidate cache nào. Không nên vừa lưu cùng một list vào Store vừa tạo một `BehaviorSubject` khác với dữ liệu trùng lặp mà không có quyền sở hữu rõ ràng.

## 14. Kiểm thử: hành vi sau complete, error và refCount = 0

Các bài test nên đếm **lần subscribe thật vào upstream** và **lần teardown thật**, không chỉ so sánh giá trị output. Một luồng vẫn có thể trả đúng dữ liệu cuối nhưng khởi động quá nhiều request, hoặc còn giữ socket sau khi mọi component đã rời đi.

### 14.1. `share()` tạo phiên mới sau complete

```ts
import { defer, of, share } from 'rxjs';

describe('share reset after complete', () => {
  it('subscriber mới sau complete tạo upstream mới', () => {
    let subscriptions = 0;

    const data$ = defer(() => {
      subscriptions++;
      return of('ok');
    }).pipe(share());

    const a: string[] = [];
    const b: string[] = [];

    data$.subscribe(value => a.push(value));
    data$.subscribe(value => b.push(value));

    expect(a).toEqual(['ok']);
    expect(b).toEqual(['ok']);
    expect(subscriptions).toBe(2);
  });
});
```

### 14.2. `shareReplay` giữ giá trị sau complete

```ts
import { defer, of, shareReplay } from 'rxjs';

it('giữ cache sau khi HTTP giả lập complete', () => {
  let requests = 0;

  const data$ = defer(() => {
    requests++;
    return of({ value: 42 });
  }).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const first: number[] = [];
  const late: number[] = [];

  data$.subscribe(value => first.push(value.value));
  data$.subscribe(value => late.push(value.value));

  expect(first).toEqual([42]);
  expect(late).toEqual([42]);
  expect(requests).toBe(1);
});
```

### 14.3. `shareReplay` tạo phiên mới sau error chưa được bắt

```ts
import { defer, shareReplay, throwError } from 'rxjs';

it('reset sau error terminal để subscriber mới có thể thử lại', () => {
  let attempts = 0;

  const data$ = defer(() => {
    attempts++;
    return throwError(() => new Error('offline'));
  }).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const errors: string[] = [];
  data$.subscribe({ error: err => errors.push(err.message) });
  data$.subscribe({ error: err => errors.push(err.message) });

  expect(errors).toEqual(['offline', 'offline']);
  expect(attempts).toBe(2);
});
```

Để kiểm tra trường hợp lỗi **bị chuyển thành giá trị state trước khi shareReplay**, tạo nguồn `catchError(() => of({status:'error'}))` rồi kiểm tra subscription thứ hai **không** làm tăng `attempts` nữa. Hai trường hợp có ý nghĩa cache khác nhau dù đều hiển thị thông báo lỗi.

### 14.4. `refCount: true` ngắt upstream sau subscriber cuối

```ts
import { Observable, shareReplay } from 'rxjs';

it('dọn nguồn đang chạy sau khi subscriber cuối rời', () => {
  let subscriptions = 0;
  let teardowns = 0;

  const source$ = new Observable<number>(subscriber => {
    subscriptions++;
    subscriber.next(subscriptions);

    return () => { teardowns++; };
  }).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a: number[] = [];
  const b: number[] = [];

  const subA = source$.subscribe(value => a.push(value));
  const subB = source$.subscribe(value => b.push(value));

  expect(subscriptions).toBe(1);
  expect(a).toEqual([1]);
  expect(b).toEqual([1]);

  subA.unsubscribe();
  expect(teardowns).toBe(0);

  subB.unsubscribe();
  expect(teardowns).toBe(1);

  const c: number[] = [];
  const subC = source$.subscribe(value => c.push(value));
  expect(c).toEqual([2]);
  expect(subscriptions).toBe(2);

  subC.unsubscribe();
  expect(teardowns).toBe(2);
});
```

### 14.5. Angular HTTP: subscriber cuối rời trước response

Với `HttpTestingController`, có thể kiểm tra một request chia sẻ và thời điểm hủy:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient, HttpClient } from '@angular/common/http';
import {
  provideHttpClientTesting,
  HttpTestingController,
} from '@angular/common/http/testing';
import { shareReplay } from 'rxjs';

describe('HTTP shareReplay refCount', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('chỉ hủy request khi không còn consumer trước complete', () => {
    const data$ = http.get('/api/products').pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    const a = data$.subscribe();
    const b = data$.subscribe();

    const request = httpMock.expectOne('/api/products');

    a.unsubscribe();
    expect(request.cancelled).toBeFalse();

    b.unsubscribe();
    expect(request.cancelled).toBeTrue();
  });

  it('subscriber sau complete nhận cache, không tạo HTTP mới', () => {
    const data$ = http.get<{ count: number }>('/api/count').pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    const first: number[] = [];
    data$.subscribe(value => first.push(value.count));

    httpMock.expectOne('/api/count').flush({ count: 3 });

    const late: number[] = [];
    data$.subscribe(value => late.push(value.count));

    httpMock.expectNone('/api/count');
    expect(first).toEqual([3]);
    expect(late).toEqual([3]);
  });
});
```

`HttpTestingController` kiểm tra subscription phía client, không chứng minh backend đã dừng xử lý sau khi client hủy. Với request đã complete, cache của `shareReplay` có thể tiếp tục tồn tại dù không có subscriber, nên test thứ hai không gửi thêm HTTP.

### 14.6. Ma trận test nên có

| Tình huống | Invariant cần kiểm chứng |
| --- | --- |
| Hai component cùng subscribe trước response | Cùng một request upstream. |
| Component A unsubscribe trong lúc B vẫn nghe | Upstream vẫn hoạt động; B nhận response. |
| B là subscriber cuối và request chưa complete | Với `refCount: true`, request được unsubscribe phía client. |
| B rời đi sau HTTP đã complete | Cache thành công có thể còn; subscriber mới nhận replay. |
| HTTP error chưa bắt | `shareReplay` reset; subscriber tiếp theo tạo lần thử mới. |
| Error được map thành state trước `shareReplay` | Cache có thể giữ `{status:'error'}` sau complete. |
| `share()` đã complete | Subscriber mới tạo upstream mới theo reset mặc định. |
| Nguồn vô hạn, mọi consumer rời | `refCount:true` teardown; `false` có thể giữ nguồn tiếp tục. |
| Một nguồn sống lâu phát rất nhiều item | Buffer size/windowTime giới hạn bộ nhớ phát lại theo thiết kế. |
| User/tenant đổi | Cache cũ được invalidate hoặc phân vùng theo khóa quyền truy cập. |
| Component chuyển `AsyncPipe` sang `toSignal` | Số subscription và vòng đời vẫn phù hợp, không tạo request thừa. |

## 15. Các lỗi thường gặp

| Ngộ nhận hoặc anti-pattern | Hậu quả | Hướng sửa |
| --- | --- | --- |
| “`unsubscribe` là `complete` của source.” | Kết luận sai về nguồn; subscriber khác có thể vẫn đang dùng. | Phân biệt notification terminal và thao tác consumer. |
| “Không còn subscriber thì `Subject` tự complete.” | Socket/timer do producer tạo có thể tiếp tục chạy. | Producer sở hữu teardown hoặc sử dụng refCount ở lớp chia sẻ. |
| “`BehaviorSubject` đã complete vẫn replay last value.” | Subscriber đến sau chỉ nhận complete. | Dùng `ReplaySubject`/`shareReplay` nếu cần replay terminal. |
| “`share()` và `shareReplay()` như nhau.” | Subscriber sau complete có thể gọi lại HTTP ngoài ý muốn. | Chọn operator theo replay/cache và reset contract. |
| “`shareReplay({refCount:true})` luôn xóa cache khi không ai nghe.” | Dữ liệu HTTP đã complete có thể còn cache. | Có invalidation hoặc reset chính xác; hiểu trạng thái upstream. |
| “`shareReplay` luôn cache error forever.” | Lẫn error notification với error state đã được catch và complete. | Kiểm tra vị trí `catchError` và reset semantics. |
| “`refCount:false` giúp mọi cache tốt hơn.” | Nguồn sống lâu vẫn chạy khi không còn consumer. | Xác định scope và chi phí nguồn; thường dùng true cho stream dài hạn. |
| “`windowTime` hết hạn sẽ refetch.” | Cache hết buffer nhưng nguồn completed không khởi tạo lại. | Dùng trigger refresh, TTL invalidate hoặc cache/query manager. |
| Đặt `shareReplay` bên trong method tạo Observable mới mỗi lần | Mỗi lời gọi method có cache riêng, vẫn gọi nhiều request. | Giữ Observable instance theo key hoặc query cache. |
| Cache dữ liệu giữa các user/tenant không có phân vùng | Sai ngữ cảnh và có nguy cơ lộ dữ liệu. | Cache key chứa scope, invalidate khi đổi phiên, backend xác thực. |
| Gọi `Subject.complete()` sau một lần HTTP error được catch | Đóng vĩnh viễn state source cần sống lâu. | Phát state `error` như giá trị và giữ source cho retry/refresh. |
| Lưu cả Store và Subject như hai nguồn sự thật | Dữ liệu bị lệch và khó đồng bộ/invalidate. | Store/Signal/service làm owner duy nhất, derived selectors. |
| Một consumer gọi `unsubscribe` và kỳ vọng socket chung đóng ngay | Đóng nguồn đang được consumer khác dùng hoặc ngược lại. | Owner và chính sách refCount/cleanup rõ ràng. |

## 16. Bài thực hành: chia sẻ dữ liệu tồn kho giữa các màn hình

Một ứng dụng Angular có hai màn hình **Danh sách** và **Thống kê** cùng đọc endpoint `GET /api/stock?branch=A`. Bên ngoài còn có luồng WebSocket cập nhật tồn kho liên tục. Người dùng có thể chuyển chi nhánh A sang B và rời một trong hai màn hình.

### Dữ kiện tình huống

| Mốc | Sự kiện |
| --- | --- |
| `t=0s` | Danh sách subscribe HTTP tồn kho chi nhánh A. |
| `t=0.2s` | Thống kê subscribe cùng dữ liệu A khi HTTP chưa trả. |
| `t=0.5s` | Danh sách rời đi, Thống kê vẫn đang nghe. |
| `t=1.0s` | HTTP A trả dữ liệu thành công và complete. |
| `t=2.0s` | Danh sách được mở lại, muốn đọc snapshot A hiện có. |
| `t=3.0s` | Backend báo lỗi mạng cho một request tải chi nhánh B mới. |
| `t=4.0s` | Người dùng chọn thử lại chi nhánh B. |
| `t=5.0s` | Cả hai màn hình đóng; WebSocket tồn kho đang hoạt động. |

Các mốc là giây tương đối để phân tích subscription và nguồn; request A và B **khác khóa**. Không ghép trạng thái A thành trạng thái của B.

**Yêu cầu:**

1. Chọn `share()` hay `shareReplay({ bufferSize: 1, refCount: true })` cho HTTP A nếu mục tiêu là **một request khi cả hai đang nghe** và **replay kết quả cho màn hình mở lại**.
2. Tại `t=0.5s`, request HTTP A có bị hủy không? Giải thích điều kiện “consumer cuối cùng”.
3. Sau khi HTTP A complete ở `t=1.0s`, subscriber mới tại `t=2.0s` nhận gì, và request mới có bắt buộc chạy không? So sánh với `share()` mặc định.
4. Với HTTP B lỗi ở `t=3.0s`, phân biệt lỗi terminal chưa catch và lỗi đã chuyển thành `{status:'error'}` **trước shareReplay**. Thiết kế cách retry ở `t=4.0s`.
5. Khi mọi màn hình rời đi ở `t=5.0s`, mô tả hành vi của WebSocket nếu dùng `shareReplay` với `refCount:true` và `refCount:false`.
6. Đề xuất cache key gồm chi nhánh và phạm vi tài khoản; xác định khi nào invalidate dữ liệu A sau khi tồn kho thay đổi.
7. Viết ít nhất bốn test kiểm tra số request, late replay sau complete, lỗi và reset, cùng teardown khi subscriber cuối rời đi.

### Gợi ý tự đối chiếu

- Với một **cùng Observable instance** được `shareReplay({ bufferSize: 1, refCount: true })`, Danh sách và Thống kê đồng thời dùng **một upstream HTTP A**. Danh sách rời ở `t=0.5s` nhưng Thống kê còn nghe, nên HTTP không bị hủy chỉ vì Danh sách rời.
- HTTP A complete ở `t=1.0s`; cache thành công của `shareReplay` có thể được phát lại ở `t=2.0s` mà không thêm request. Nếu dùng `share()` mặc định, subscriber mới sau complete sẽ tạo phiên upstream mới.
- Nếu HTTP B **error terminal** đi vào `shareReplay`, operator mặc định reset sau lỗi; một subscription mới có thể thử lại. Nếu đã `catchError` thành **error state** rồi complete **trước** `shareReplay`, error state có thể được cache; nút Retry phải invalidate hoặc kích hoạt phiên tải mới rõ ràng.
- Với WebSocket đang mở, `refCount:true` ngắt upstream khi không còn subscriber; `false` có thể giữ kết nối dù không ai nghe. Dù chọn cách nào, dữ liệu của tài khoản A không được replay sang tài khoản B.
- Các kết quả đang cache thuộc branch A và branch B không được nhập chung thành một state thiếu khóa. Khi người dùng chuyển chi nhánh, cần invalidation hoặc query cache gắn đúng khóa.

## 17. Checklist review chia sẻ và cache

- [ ] Đã phân biệt complete, error, unsubscribe, số subscriber và kết nối upstream.
- [ ] Đã xác định cold/hot source, số request thực tế và khả năng replay.
- [ ] Đã kiểm tra trạng thái của late subscriber sau complete và error, không chỉ khi source đang chạy.
- [ ] `share` hay `shareReplay` được chọn theo yêu cầu cache hoàn tất và vòng đời kết nối.
- [ ] `refCount: true/false` được chọn có chủ đích cho HTTP hữu hạn hoặc nguồn dài hạn.
- [ ] Lỗi terminal và giá trị `{status:'error'}` được phân biệt; chính sách retry được định nghĩa rõ.
- [ ] Cache sau complete có cơ chế invalidation/TTL thực sự, không nhầm `windowTime` với refetch.
- [ ] Cùng khóa dùng cùng Observable instance hoặc Store/query cache; không cache riêng mỗi lần gọi hàm.
- [ ] Cache theo user/tenant/query key, không phát lại dữ liệu sai ngữ cảnh hoặc quyền.
- [ ] `AsyncPipe`, `toSignal`, NgRx selector/Effect có owner subscription rõ ràng.
- [ ] Nguồn sống lâu có teardown, memory budget và điều kiện disconnect hợp lý.
- [ ] Test có đếm subscription upstream, late replay, error reset và teardown khi consumer cuối rời.

**Ghi nhớ:** `complete` và `error` là hai trạng thái terminal của **một phiên nguồn**; `unsubscribe` và subscriber count = 0 là câu chuyện của **consumer và kết nối dùng chung**. `share` mặc định tái tạo phiên sau terminal, còn `shareReplay` có thể giữ cache sau complete và reset sau error. `refCount` điều khiển kết nối khi không còn người nghe **trước khi nguồn kết thúc**, không thay thế chiến lược refresh, TTL, phân vùng cache hay kiểm soát quyền truy cập. Thiết kế rõ các điều kiện này giúp Angular Signals, RxJS và NgRx chia sẻ dữ liệu đúng, không gọi HTTP thừa và không để tài nguyên sống ngoài vòng đời mong muốn.
