# `share` để chia sẻ một lần thực thi nguồn khi phù hợp

> **Chương:** Chia sẻ và cache  
> **Module:** ANGULAR_REACTIVE_PROGRAMMING — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong Angular, một Observable có thể được tiêu thụ ở nhiều nơi: template dùng `AsyncPipe`, component chuyển sang Signal bằng `toSignal`, một bảng thống kê đếm kết quả, trong khi một subscriber khác ghi log. Nếu Observable gốc **cold**, mỗi subscription có thể thực thi lại công việc tạo nguồn: phát lại timer, đăng ký một listener, mở kết nối hoặc gửi thêm HTTP. Kết quả là hai nơi đọc “cùng một dữ liệu” nhưng thực tế lại khởi chạy **hai lần tác vụ**.

Toán tử RxJS **`share()`** có thể giúp nhiều subscriber dùng chung **một subscription vào nguồn** trong khoảng thời gian họ cùng tham gia. Tuy nhiên, `share()` **không phải cache giá trị**, không replay thông báo cũ cho người đến muộn và không bảo đảm “chạy đúng một lần trên toàn ứng dụng”.

Chọn `share()` vì vậy là một quyết định về **thời điểm kết nối, thời điểm ngắt kết nối và ngữ nghĩa dữ liệu**, không chỉ là một mẹo tiết kiệm request.

Sau bài học, người học có thể:

1. Phân biệt nguồn cold/hot, unicast/multicast, nguồn chia sẻ và cache.
2. Giải thích cách `share()` tạo một subscription nguồn cho nhiều subscriber đang chồng lấp, và khi nào kết nối được reset.
3. Xác định chính xác trường hợp `share()` giúp tránh HTTP hoặc side effect lặp, và khi nào không giúp.
4. So sánh `share()`, `shareReplay()`, `Subject`, `BehaviorSubject`, Angular Signals và NgRx Store.
5. Thiết kế lifecycle cho Angular `AsyncPipe`/`toSignal`, tránh retry, reload và subscriber đến muộn gây hiển thị sai.
6. Kiểm thử số lần subscribe nguồn, các thông báo mà từng subscriber nhận và thời điểm teardown bằng `TestScheduler`.

## 1. Nguồn cold: một Observable không đồng nghĩa với một lần chạy

Observable mô tả **cách thực thi** khi được đăng ký. Với nguồn cold, mỗi subscriber thường có một lần thực thi độc lập:

~~~ts
import { defer, of, tap } from 'rxjs';

let starts = 0;

const source$ = defer(() => {
  starts++;
  console.log('Khởi chạy nguồn:', starts);
  return of('A', 'B');
});

source$.subscribe(value => console.log('Subscriber 1:', value));
source$.subscribe(value => console.log('Subscriber 2:', value));

// Khởi chạy nguồn: 1
// Subscriber 1: A
// Subscriber 1: B
// Khởi chạy nguồn: 2
// Subscriber 2: A
// Subscriber 2: B
~~~

Biến `source$` **chỉ được khai báo một lần**, nhưng `defer` chạy lại mỗi lần có subscriber. Với `HttpClient.get(...)`, đây là cơ chế quan trọng: Observable HTTP là cold và thông thường **mỗi lần subscribe gửi một request mới**.

~~~ts
import { HttpClient } from '@angular/common/http';

// Giả sử http là HttpClient được Angular inject.
const products$ = http.get<Product[]>('/api/products');

products$.subscribe(products => renderTable(products));
products$.subscribe(products => updateStatistics(products));

// Thông thường tạo 2 HTTP GET tới /api/products.
~~~

Đừng suy luận “cùng biến `products$`” thì “cùng request”. Nếu không có cơ chế chia sẻ hoặc chủ sở hữu subscription rõ ràng, **hai subscription độc lập là hai lần thực thi cold source**.

### 1.1. Hot source không tự động có replay

Một `Subject` có thể multicast đến nhiều subscriber: khi gọi `next`, các subscriber đang nghe cùng nhận sự kiện. Nhưng subscriber đến muộn **không nhận lại** các sự kiện đã phát trước đó.

~~~ts
import { Subject } from 'rxjs';

const events$ = new Subject<number>();

events$.subscribe(value => console.log('A:', value));
events$.next(1); // A: 1

events$.subscribe(value => console.log('B:', value));
events$.next(2); // A: 2, B: 2
~~~

Hot/cold nói về cách nguồn được tạo và chia sẻ việc sản xuất thông báo; **có cache/replay hay không** là thuộc tính khác. `share()` khiến những subscriber vào cùng shared Observable cùng nhận các giá trị mới từ một kết nối, nhưng bản thân nó không biến các giá trị trước đó thành dữ liệu có thể truy xuất lại.

### 1.2. Unicast, multicast và replay là ba câu hỏi khác nhau

| Câu hỏi | Trường hợp cold mặc định | Trường hợp dùng `share()` |
| --- | --- | --- |
| Khi nhiều subscriber cùng nghe, nguồn chạy bao nhiêu lần? | Thường một lần **mỗi subscriber** | Một lần cho **nhóm subscriber đang chia sẻ kết nối** |
| Subscriber đến sau có nhận giá trị cũ không? | Tùy loại nguồn; cold có thể phát lại từ đầu trong lần thực thi mới | **Không**, chỉ nhận thông báo mới của kết nối còn hoạt động |
| Khi subscriber cuối rời đi, nguồn có tiếp tục chạy không? | Mỗi subscription có lifecycle riêng | Mặc định ngắt kết nối nguồn khi số subscriber về 0 |
| Một subscriber đến sau khi HTTP complete có dùng kết quả cũ không? | Tạo subscription/request mới | Mặc định `share()` reset sau complete và có thể tạo request mới |

## 2. `share()` hoạt động như thế nào?

Chữ ký cơ bản:

~~~ts
import { share } from 'rxjs';

const shared$ = source$.pipe(share());
~~~

Khi subscriber đầu tiên đăng ký `shared$`, `share()` tạo một subscription đến `source$`. Các subscriber tiếp theo vào **cùng instance `shared$`** khi nguồn đang hoạt động được kết nối vào cùng kết quả multicast.

~~~mermaid
flowchart LR
    A["Subscriber A"] --> S["shared$ = source$.pipe(share())"]
    B["Subscriber B"] --> S
    C["Subscriber C"] --> S
    S -->|"1 subscription"| U["Cold source"]
    U -->|"next tới nhóm"| S
~~~

Về mặt mô hình, `share()` sử dụng một subject làm điểm phân phối thông báo. Trong RxJS 7, cấu hình mặc định tương ứng với connector tạo `Subject` mới và các cơ chế reset khi lỗi, khi complete hoặc khi không còn subscriber.

### 2.1. Một thử nghiệm có thời gian chồng lấp

~~~ts
import {
  defer, interval, share, take, tap
} from 'rxjs';

let connections = 0;

const shared$ = defer(() => {
  connections++;
  console.log('Kết nối nguồn:', connections);
  return interval(100);
}).pipe(
  take(3),
  share()
);

const first = shared$.subscribe(value => console.log('A:', value));
const second = shared$.subscribe(value => console.log('B:', value));

// Một kết nối nguồn.
// Khoảng 100 ms: A:0, B:0
// Khoảng 200 ms: A:1, B:1
// Khoảng 300 ms: A:2, B:2
// Nguồn complete; share dọn kết nối.
~~~

Hai lệnh `subscribe()` được thực hiện liên tiếp **trước khi interval phát giá trị đầu**, nên cả hai chia sẻ cùng một kết nối và cùng nhận 0, 1, 2.

Nếu subscriber B đến **sau** khi 0 đã được phát nhưng trước khi 1 được phát, B sẽ chỉ nhận 1, 2; `share()` không phát lại 0.

### 2.2. Vì sao nói “khi phù hợp”?

Việc chia sẻ đúng khi **nhiều consumer cần cùng một đợt xử lý nguồn**, chấp nhận cùng thời điểm kết nối/teardown và không đòi hỏi lịch sử phát.

Ví dụ phù hợp: hai widget đang hiển thị số liệu từ **cùng một stream sự kiện còn hoạt động**; hai subscriber cần cùng một HTTP request **đang chờ**; nhiều observer cần dùng chung việc lắng nghe một kết nối có chi phí cao.

Ngược lại, nếu mỗi consumer phải nhận một chuỗi độc lập, phải chạy tác vụ riêng, cần cache kết quả đã complete hoặc cần trạng thái hiện hành cho subscriber đến muộn, `share()` có thể không đúng hoặc không đủ.

## 3. Thời điểm subscription quyết định có chia sẻ được hay không

### 3.1. Hai subscription tuần tự không tạo một lần thực thi duy nhất

Với nguồn phát **đồng bộ**:

~~~ts
import { defer, of, share } from 'rxjs';

let executions = 0;

const shared$ = defer(() => {
  executions++;
  return of(1, 2, 3);
}).pipe(share());

shared$.subscribe(value => console.log('A', value));
shared$.subscribe(value => console.log('B', value));

console.log('Executions:', executions); // 2
~~~

Subscriber A đăng ký, nhận toàn bộ 1, 2, 3 rồi nguồn complete **ngay trong lần subscribe đó**. Theo cấu hình mặc định, `share()` reset sau complete. Khi B đăng ký, đã không còn kết nối để dùng chung và nguồn chạy lại.

Đây là lý do không thể tuyên bố `share()` “luôn chỉ thực thi nguồn một lần”. Nó chỉ kết nối những subscriber **thực sự dùng chung một lần thực thi đang hoạt động**.

### 3.2. HTTP: hai subscriber chồng lấp có thể dùng chung một request

~~~ts
import { share } from 'rxjs';

const sharedProducts$ = http.get<Product[]>('/api/products').pipe(
  share()
);

// Hai subscriber bắt đầu trong lúc HTTP chưa trả response:
const tableSubscription = sharedProducts$.subscribe(renderTable);
const statsSubscription = sharedProducts$.subscribe(updateStatistics);

// Khi response đến, cả hai nhận cùng kết quả của một request.
~~~

Nếu cả hai subscription được thiết lập **trước khi nguồn HTTP hoàn tất**, có thể chỉ có **một GET**. Sau khi request complete, subscriber đăng ký mới sẽ bắt đầu **một GET mới** do `share()` reset mặc định.

Lưu ý: trong test HTTP dùng Observable đồng bộ như `of(mockData)`, nếu mỗi subscriber đăng ký tuần tự, mô phỏng đó có thể cho hai lần thực thi — khác với HTTP thực sự bất đồng bộ đang chờ. Test muốn chứng minh in-flight sharing cần tạo **nguồn có độ trễ/kiểm soát thời gian**.

### 3.3. Subscriber đến giữa dòng không nhận lịch sử

Giả sử nguồn phát:

~~~text
Khung thời gian: 0  1  2  3  4  5  6  7  8  9
Nguồn:         -  -  a  -  -  b  -  -  c  |
Subscriber A:  ^--------------------------|
Subscriber B:           ^-----------------|
Nhận bởi A:    -  -  a  -  -  b  -  -  c  |
Nhận bởi B:    -  -  -  -  -  b  -  -  c  |
~~~

B đến sau thời điểm a nên không nhận a. Nếu một màn hình cần “giá trị hiện tại” ngay khi xuất hiện, hãy chọn cơ chế lưu state/replay phù hợp, không mong `share()` tự nhớ giá trị.

## 4. Reference counting và ba thời điểm reset

Trong RxJS 7, `share()` mặc định tương đương về ý tưởng với:

~~~ts
import { share, Subject } from 'rxjs';

const shared$ = source$.pipe(
  share({
    connector: () => new Subject(),
    resetOnError: true,
    resetOnComplete: true,
    resetOnRefCountZero: true
  })
);
~~~

Các lựa chọn trên trả lời ba câu hỏi riêng:

| Cấu hình | Giá trị mặc định | Hành vi |
| --- | --- | --- |
| `connector` | `() => new Subject()` | Đối tượng multicast phân phối thông báo, **không replay** giá trị đã phát |
| `resetOnError` | `true` | Sau lỗi, kết nối/subject được reset; subscriber mới có thể bắt đầu một lần chạy nguồn mới |
| `resetOnComplete` | `true` | Sau khi nguồn complete, reset; subscriber mới có thể subscribe nguồn lại |
| `resetOnRefCountZero` | `true` | Khi không còn subscriber, hủy subscription upstream và reset nếu kết nối còn hoạt động |

**RefCount** là số subscriber trực tiếp đang tham gia vào shared Observable. Tăng từ 0 lên 1 làm nguồn được kết nối; khi giảm về 0 trước lúc nguồn kết thúc, mặc định kết nối bị unsubscribe. Điều này chỉ dọn được tài nguyên nếu **nguồn tuân thủ teardown**: timer/interval có thể dừng, listener được remove, HTTP có thể abort phía client. Unsubscribe không nhất thiết hoàn tác xử lý đã xảy ra ở server.

### 4.1. Một subscriber rời đi không làm ngắt nguồn khi còn người khác

~~~ts
import { interval, share, take } from 'rxjs';

const sharedTicks$ = interval(100).pipe(
  take(10),
  share()
);

const a = sharedTicks$.subscribe(value => console.log('A', value));
const b = sharedTicks$.subscribe(value => console.log('B', value));

// Trong thực tế, hủy A khi còn B:
a.unsubscribe();

// Nếu B vẫn giữ subscription, kết nối nguồn còn hoạt động.
// Chỉ khi B cũng unsubscribe hoặc nguồn kết thúc thì kết nối mới dừng.
b.unsubscribe();
~~~

Đây là ví dụ lifecycle, không phải kịch bản dùng timer để quyết định chính xác có bao nhiêu tick. Việc `a.unsubscribe()` không có nghĩa các consumer còn lại mất dữ liệu. `share()` theo dõi **tổng số người tham gia kết nối** chứ không gắn tuổi thọ upstream với subscriber đầu tiên mãi mãi.

### 4.2. Subscriber cuối rời khi nguồn chưa complete

~~~ts
import { defer, finalize, interval, share } from 'rxjs';

let connections = 0;
const sharedLive$ = defer(() => {
  connections++;
  console.log('Mở kết nối', connections);

  return interval(100).pipe(
    finalize(() => console.log('Đóng kết nối', connections))
  );
}).pipe(share());

const first = sharedLive$.subscribe();
const second = sharedLive$.subscribe();

first.unsubscribe();  // Vẫn có second; upstream tiếp tục.
second.unsubscribe(); // RefCount về 0; upstream bị hủy.

// Một subscriber đến sau sẽ mở kết nối mới:
const third = sharedLive$.subscribe();
third.unsubscribe();
~~~

Với timer và subscription tương tự, có thể thấy nguồn được kết nối lần 1, ngắt khi nhóm đầu rời, sau đó kết nối lần 2. Vì `interval` là nguồn vô hạn, điều kiện “không còn subscriber” rất quan trọng để tránh tiêu thụ tài nguyên không cần thiết.

**Lưu ý:** `finalize` chạy khi complete, error **hoặc unsubscribe**. Không dùng nó làm bằng chứng HTTP thành công, hay để cập nhật state thành công chỉ vì subscription kết thúc.

### 4.3. Source complete và source error

~~~ts
import { defer, of, share, throwError } from 'rxjs';

let attempts = 0;
const source$ = defer(() => {
  attempts++;
  return attempts === 1
    ? throwError(() => new Error('Lỗi lần đầu'))
    : of('Thành công sau đó');
});

const shared$ = source$.pipe(share());

shared$.subscribe({ error: () => console.log('A nhận lỗi') });
shared$.subscribe(value => console.log('B nhận', value));
// A nhận lỗi
// B nhận "Thành công sau đó" vì share reset sau lỗi.
~~~

Subscriber B xuất hiện **sau khi lỗi lần đầu đã xảy ra**, nên `share()` mặc định có thể đăng ký lại nguồn. Đây **không phải retry nội bộ cho subscriber A**: subscriber A đã nhận lỗi và kết thúc. Chỉ một **subscription mới** kích hoạt lần chạy nguồn kế tiếp.

Với source đã complete, kết quả tương tự về reset: subscriber đến muộn có thể gây một lần chạy mới. Nếu chỉ muốn nhận lại kết quả đã hoàn tất, cần replay/cache chứ không phải `share()` mặc định.

### 4.4. Tùy chỉnh reset đòi hỏi lý do rõ ràng

`share` cho phép điều chỉnh một số cơ chế reset, chẳng hạn trì hoãn ngắt kết nối khi refCount về 0:

~~~ts
import { share, timer } from 'rxjs';

const keepAliveBriefly$ = expensiveLiveSource$.pipe(
  share({
    resetOnRefCountZero: () => timer(500)
  })
);
~~~

Mục đích: khi một view bị hủy và view khác đăng ký ngay sau đó, giữ kết nối thêm khoảng 500 ms để tránh đóng/mở liên tục. Nếu không có subscriber mới trong thời gian đó, kết nối được dọn. Cơ chế giữ nguồn chạy trong “khoảng trống” có thể tiêu tốn tài nguyên và **không tự replay sự kiện đã xảy ra** cho view mới.

Không đặt `resetOnRefCountZero: false` cho luồng vô hạn nếu không có kế hoạch đóng kết nối rõ ràng: nguồn có thể tiếp tục chạy ngay cả khi không còn người quan sát. Tương tự, không đặt `resetOnComplete: false` rồi giả định mọi subscriber muộn sẽ được nhận lại dữ liệu; với `Subject` thông thường, subscriber đến sau complete chỉ nhận thông báo complete, **không nhận lại giá trị cũ**.

## 5. `share()` và `shareReplay()`: chia sẻ khác cache

Hai mục tiêu thường bị gộp thành một:

- **Chia sẻ thực thi:** tránh nhiều subscription đồng thời tạo nhiều công việc nguồn.
- **Lưu và phát lại dữ liệu:** người đến muộn nhận giá trị gần đây nhất mà không bắt đầu nguồn mới.

`share()` chủ yếu giải quyết **mục tiêu thứ nhất**. `shareReplay(...)` có thể giải quyết **cả chia sẻ và replay**, nhưng cần xác định vòng đời cache và khả năng dữ liệu bị cũ.

| Tiêu chí | `share()` mặc định | `shareReplay({ bufferSize: 1, refCount: true })` |
| --- | --- | --- |
| Nhiều subscriber cùng lúc | Dùng chung subscription nguồn | Dùng chung subscription nguồn |
| Subscriber đến sau khi một giá trị đã phát nhưng nguồn còn hoạt động | Không nhận giá trị cũ | Có thể nhận giá trị gần nhất được buffer |
| Subscriber đến sau nguồn HTTP đã complete | Thường khởi chạy nguồn lại | Thường nhận giá trị đã cache từ lần nguồn complete |
| Khi refCount về 0 **trước khi nguồn complete** | Mặc định ngắt upstream/reset | Với `refCount: true`, ngắt upstream/reset |
| Sau khi nguồn error | Mặc định reset để lần sau kết nối lại | `shareReplay` thông thường reset sau lỗi |
| Nguy cơ dữ liệu cũ | Không replay giá trị cũ nhưng có thể miss giá trị | Có replay; cần chính sách invalidation/refresh |
| Dùng cho nguồn live vô hạn | Phù hợp khi chỉ cần sự kiện tương lai | Cần cân nhắc bộ nhớ, replay và lifecycle |

### 5.1. Cache một kết quả HTTP đã complete

~~~ts
import { shareReplay } from 'rxjs';

const cachedProducts$ = http.get<Product[]>('/api/products').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true
  })
);

cachedProducts$.subscribe(renderTable);

// Sau khi HTTP complete, subscriber mới có thể nhận lại cùng kết quả.
cachedProducts$.subscribe(updateStatistics);
~~~

Sau khi nguồn HTTP hoàn tất thành công, `shareReplay` theo cấu hình thường dùng có thể giữ giá trị trong buffer và replay cho subscriber đến muộn, thay vì gửi GET mới. `refCount: true` **không có nghĩa** dữ liệu đã complete tự bị xóa khỏi buffer ngay khi mọi người unsubscribe; cách reset sau complete của `shareReplay` khác `share()` mặc định.

**Quan trọng:** cached Observable vẫn tồn tại nếu đối tượng sở hữu nó còn được giữ tham chiếu. Với service singleton, cache có thể sống trong suốt phiên ứng dụng, dẫn đến dữ liệu **cũ**. Cần có chiến lược làm mới, xóa cache hoặc gắn vòng đời cache với phạm vi nghiệp vụ, không chỉ thêm `shareReplay(1)` là xong.

### 5.2. Nguồn live vô hạn và rủi ro `refCount: false`

~~~ts
import { interval, shareReplay } from 'rxjs';

const risky$ = interval(100).pipe(
  shareReplay({ bufferSize: 1, refCount: false })
);
~~~

Với `refCount: false`, khi subscriber cuối unsubscribe, kết nối upstream có thể vẫn tiếp tục hoạt động, nhất là với nguồn vô hạn. Buffer chỉ giữ một giá trị nhưng timer/kết nối vẫn tiêu tốn tài nguyên. Đó không phải là “cache miễn phí”.

Nếu cần chia sẻ stream sự kiện chỉ trong lúc có người quan sát và không cần replay, `share()` thường rõ nghĩa hơn. Nếu cần state hiện hành khi subscriber mới xuất hiện, hãy chọn cách lưu/replay cùng quy tắc cleanup đã thiết kế.

### 5.3. `share()` không thay thế state owner

Một `BehaviorSubject` có **giá trị hiện tại**, một Signal có **giá trị được giữ trong bộ nhớ và đọc đồng bộ**, NgRx Store lưu state theo reducer/feature. `share()` **không sở hữu “giá trị hiện tại”**; nó chỉ phối hợp subscription vào nguồn.

Vì vậy, khi bài toán là “bất cứ component nào xuất hiện đều phải đọc được giỏ hàng hiện hành”, nên chọn một state owner thích hợp. Nếu bài toán là “hai component đang mở cùng lắng nghe một kết nối dữ liệu và không muốn mở hai kết nối”, `share()` có thể rất phù hợp.

## 6. Vị trí của `share()` trong pipeline quyết định side effect nào được chia sẻ

Toán tử đặt **trước `share()`** chạy theo từng sự kiện của **một kết nối nguồn**; toán tử đặt **sau `share()`** chạy riêng cho **mỗi subscriber**.

### 6.1. `tap` trước hay sau `share()`

~~~ts
import { interval, share, take, tap } from 'rxjs';

let upstreamCount = 0;
let downstreamCount = 0;

const shared$ = interval(100).pipe(
  take(2),
  tap(() => upstreamCount++),
  share(),
  tap(() => downstreamCount++)
);

const a = shared$.subscribe();
const b = shared$.subscribe();

// Sau 2 tick, nếu cả A và B đều còn đăng ký:
// upstreamCount === 2
// downstreamCount === 4
~~~

`tap` **trước** `share()` ghi nhận mỗi thông báo upstream một lần; `tap` **sau** `share()` chạy một lần cho **mỗi subscriber nhận thông báo**.

Với log, đây là vấn đề quan sát; với side effect nghiệp vụ, nó có thể là lỗi nghiêm trọng. Nếu một `tap` gọi API gửi email, việc đặt trước `share()` không bảo đảm “mỗi email chỉ gửi một lần”: nguồn vẫn có thể được kết nối lại sau complete, error, refCount về 0 hoặc ở instance khác. Tác vụ ghi cần quy tắc nghiệp vụ và idempotency riêng.

### 6.2. `share()` ở cấp HTTP hay ở cấp luồng tính toán?

~~~ts
import { map, share } from 'rxjs';

interface Product { id: number; name: string; price: number; }
interface ProductCard { id: number; title: string; }

const sharedHttp$ = http.get<Product[]>('/api/products').pipe(
  share()
);

const cards$ = sharedHttp$.pipe(
  map(products => products.map(p => ({
    id: p.id,
    title: p.name
  } satisfies ProductCard)))
);

const total$ = sharedHttp$.pipe(
  map(products => products.reduce((sum, p) => sum + p.price, 0))
);
~~~

Hai nhánh `cards$` và `total$` cùng tiêu thụ **một instance `sharedHttp$`**; nếu được đăng ký khi GET còn đang chạy, chúng chia sẻ HTTP. Nhưng mỗi nhánh vẫn có phép `map` riêng, và subscriber đến sau khi response complete có thể gửi GET mới.

Nếu muốn toàn bộ ViewModel có một chủ sở hữu và tránh trạng thái hai nhánh lệch thời điểm, có thể tính cả cards và total trong **một pipeline**:

~~~ts
const viewModel$ = http.get<Product[]>('/api/products').pipe(
  map(products => ({
    cards: products.map(p => ({ id: p.id, title: p.name })),
    total: products.reduce((sum, p) => sum + p.price, 0)
  })),
  share()
);
~~~

Tùy yêu cầu template, một subscription vào `viewModel$` có thể đơn giản và ổn định hơn hai subscription rời nhau. `share()` hữu ích nếu thực sự có nhiều người tiêu thụ **cùng pipeline được tạo**.

### 6.3. Chia sẻ sai phạm vi khi tạo Observable mới mỗi lần gọi hàm

~~~ts
import { share } from 'rxjs';

class ProductService {
  constructor(private readonly http: HttpClient) {}

  // Mỗi lần gọi lại tạo một instance shared Observable KHÁC.
  loadProducts() {
    return this.http.get<Product[]>('/api/products').pipe(share());
  }
}

const a$ = productService.loadProducts();
const b$ = productService.loadProducts();

// a$ và b$ khác instance; mỗi cái có nhóm share riêng.
~~~

Hai lần gọi `loadProducts()` không tự chia sẻ với nhau, dù mỗi kết quả đều có `share()`. Nếu muốn cả feature dùng một kết nối, phải **lưu và tái sử dụng chính shared Observable**:

~~~ts
class ProductService {
  constructor(private readonly http: HttpClient) {}

  readonly products$ = this.http.get<Product[]>('/api/products').pipe(
    share()
  );
}

// Các nơi khác nhau cùng dùng productService.products$.
~~~

Mẫu thứ hai chia sẻ đúng instance Observable, nhưng **vẫn không cache kết quả sau complete**. Không chọn `share()` chỉ vì service là singleton; hãy xem nhu cầu in-flight sharing hay cache của từng feature.

## 7. Angular: chia sẻ một pipeline tải lại cho nhiều consumer

Xét trang sản phẩm có một luồng điều khiển **Tải lại** và một HTTP GET. Hai phần giao diện cùng tiêu thụ danh sách sản phẩm: bảng và thống kê. Khi cả hai đang mở, việc tải lại phải **gửi một GET**, không phải hai GET riêng.

Điều kiện của ví dụ:

- Lần đầu có subscriber, trang tự tải dữ liệu.
- Mỗi lần người dùng nhấn **Tải lại**, request trước chưa xong bị hủy phía client và request mới được tạo.
- Mỗi lần tải có các trạng thái `loading/success/error`.
- Hai subscriber đang hoạt động nhận **cùng các sự kiện tiếp theo** của một pipeline.
- Nếu subscriber đến **sau khi success đã phát**, `share()` không tự phát lại success; đây là giới hạn cần ghi nhận.

### 7.1. Feature facade sở hữu một Observable duy nhất

~~~ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import {
  catchError, map, of, share,
  startWith, Subject, switchMap
} from 'rxjs';

interface Product {
  id: number;
  name: string;
  price: number;
}

type LoadState =
  | { kind: 'loading' }
  | { kind: 'success'; products: Product[] }
  | { kind: 'error'; message: string };

@Injectable()
export class ProductsFacade {
  private readonly http = inject(HttpClient);
  private readonly refresh$ = new Subject<void>();

  readonly state$ = this.refresh$.pipe(
    startWith(undefined), // Tự tải khi kết nối nguồn được mở.
    switchMap(() =>
      this.http.get<Product[]>('/api/products').pipe(
        map((products): LoadState => ({
          kind: 'success', products
        })),
        startWith({ kind: 'loading' } as LoadState),
        catchError(() => of<LoadState>({
          kind: 'error',
          message: 'Không tải được sản phẩm.'
        }))
      )
    ),
    // Chia sẻ toàn bộ chuỗi refresh + HTTP + trạng thái.
    share()
  );

  reload(): void {
    this.refresh$.next();
  }
}
~~~

**Vì sao đặt `share()` ở cuối?** Subscriber của bảng và thống kê đều cần quan sát **cùng một lần kết nối với `refresh$`**, cùng một lần phát `startWith(undefined)` kích hoạt tải đầu và cùng một inner HTTP khi refresh.

Nếu mỗi consumer dựng lại một bản sao của `refresh$.pipe(startWith(...), switchMap(http...))` rồi `share()` riêng, các consumer có thể mỗi người một HTTP. Đây là lỗi **không tái sử dụng cùng instance Observable**.

### 7.2. Component dùng `AsyncPipe`

~~~ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';

@Component({
  selector: 'app-products-page',
  standalone: true,
  imports: [AsyncPipe],
  providers: [ProductsFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="facade.reload()">Tải lại</button>

    @if (facade.state$ | async; as view) {
      @switch (view.kind) {
        @case ('loading') {
          <p>Đang tải sản phẩm...</p>
        }
        @case ('error') {
          <p role="alert">{{ view.message }}</p>
        }
        @case ('success') {
          <p>Số sản phẩm: {{ view.products.length }}</p>
          @for (product of view.products; track product.id) {
            <p>{{ product.name }} — {{ product.price }}</p>
          } @empty {
            <p>Đã tải xong, danh sách trống.</p>
          }
        }
      }
    }
  `
})
export class ProductsPageComponent {
  readonly facade = inject(ProductsFacade);
}
~~~

Ở đây template chỉ có **một `AsyncPipe`** để đọc `state$` rồi dùng `view` trong mọi nhánh. Đây là cách đơn giản để tránh các subscription template không cần thiết, ngay cả khi stream đã được share.

Vì facade được khai báo trong `providers` của component, mỗi instance trang có một facade riêng. Nếu cần chia sẻ giữa nhiều component con, hãy đặt provider ở **component cha của cả nhóm** hoặc một service có scope phù hợp. Nếu chuyển sang `providedIn: 'root'`, các trang khác nhau cùng dùng một facade global; điều đó có thể sai nếu dữ liệu phụ thuộc tài khoản, route hoặc trạng thái theo trang.

**Giới hạn của `share()` ở ví dụ:** khi một component con bắt đầu subscribe vào `state$` **sau khi loading đã phát** nhưng trước HTTP response, nó không nhận loading; khi nó bắt đầu subscribe **sau success**, nó cũng không nhận success đã phát trước đó. Vì `refresh$` chưa complete, subscriber mới chỉ đợi **sự kiện refresh tiếp theo**. Với bài toán “mọi consumer đến muộn phải thấy state hiện tại”, thiết kế cần thay `share()` bằng cơ chế replay/state owner phù hợp, không chỉ thay đổi cách đặt `AsyncPipe`.

### 7.3. Nâng cấp khi phải hỗ trợ subscriber đến muộn

~~~ts
import { shareReplay } from 'rxjs';

// Ở cùng vị trí cuối của pipeline refresh -> switchMap HTTP:
const sharedState$ = refreshPipeline$.pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

`refreshPipeline$` trong đoạn này đại diện cho phần pipeline từ `refresh$` qua `switchMap` sang các state; bản thân nó chưa có chia sẻ. `shareReplay(1)` giữ giá trị gần nhất, nên component con đến muộn có thể nhận ngay `success` hoặc `loading` hiện hành của lần tải gần nhất.

Tuy nhiên, nếu mọi subscriber rời đi trước khi pipeline hoàn tất, `refCount: true` có thể hủy kết nối và lần subscriber tiếp theo sẽ khởi động lại pipeline. Nếu pipeline ngoài sống vô hạn vì `Subject` refresh không complete, cần xem rõ thời điểm refCount trở về 0; với `shareReplay`, buffer của phiên kết nối bị reset trong trường hợp ấy. Đừng hiểu buffer là kho dữ liệu bền vững thay thế backend/store.

### 7.4. Khi component sử dụng Angular Signal

~~~ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-products-signal-view',
  standalone: true,
  template: `
    @let view = state();
    @if (view.kind === 'loading') {
      <p>Đang tải...</p>
    } @else if (view.kind === 'success') {
      <p>Đã có {{ view.products.length }} sản phẩm.</p>
    } @else {
      <p role="alert">{{ view.message }}</p>
    }
  `
})
export class ProductsSignalViewComponent {
  private readonly facade = inject(ProductsFacade);

  readonly state = toSignal(this.facade.state$, {
    initialValue: { kind: 'loading' } as LoadState
  });
}
~~~

`toSignal` subscribe nguồn khi tạo Signal trong injection context, cập nhật Signal theo thông báo mới và mặc định tự dọn subscription theo vòng đời component. `initialValue` chỉ cho Signal có giá trị ban đầu; nó **không thêm một thông báo vào Observable** và **không tạo cache chung**.

Không dùng `toSignal(this.facade.state$, { requireSync: true })` chỉ vì `state$` có `startWith(loading)` ở nhánh inner: subscriber thứ hai đến khi shared source đã chạy có thể **không nhận thông báo đồng bộ**, bởi `share()` không replay. Khi không có bảo đảm mỗi subscription phát ngay, dùng `initialValue` hoặc một nguồn replay thích hợp.

Nếu vừa có `toSignal` vừa có `AsyncPipe` tiêu thụ **cùng instance `facade.state$`**, họ cùng tham gia nhóm `share()` khi subscription chồng lấp. Nhưng nếu tạo hai lần `toSignal(http.get(...))` với hai HTTP Observable khác nhau, hai HTTP vẫn có thể được gửi.

### 7.5. Phân biệt với NgRx Store

Trong NgRx, store là chủ sở hữu state; selector quan sát dữ liệu đã lưu. Nhiều component dùng cùng selector **không tự động tạo nhiều HTTP request** chỉ vì có nhiều subscription: I/O thường thuộc Effects được kích hoạt bởi actions, còn reducers/selectors là biến đổi thuần.

~~~ts
// Ví dụ khái niệm, giả định store và selector đã được khai báo.
const productList$ = store.select(selectProductList);
const productCount$ = store.select(selectProductCount);
~~~

Không cần thêm `share()` vào mọi selector chỉ để “tránh HTTP trùng”. Nếu hai component đều dispatch action `loadProducts` khi khởi tạo, có thể có hai yêu cầu tải; cần điều phối tại **action/effect/state loading policy** hoặc tổ chức chủ sở hữu dữ liệu, không mong `share(store.select(...))` khử hai action khác nhau.

## 8. Chia sẻ theo khóa: chỉ trùng request đang chạy, không cache vĩnh viễn

Có tính năng cần gọi `getById(id)` từ nhiều vị trí. Hai vị trí hỏi **cùng ID trong cùng thời điểm** nên chia sẻ một HTTP. Nhưng sau khi HTTP complete, lần hỏi mới phải được phép tải lại để tránh dữ liệu cũ.

Một cách tổ chức **in-flight deduplication** là giữ map các Observable **đang thực thi**, xóa entry khi upstream kết thúc hoặc bị hủy:

~~~ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import {
  finalize, Observable, share
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductLookupService {
  private readonly http = inject(HttpClient);
  private readonly inFlight = new Map<string, Observable<Product>>();

  getById(id: string): Observable<Product> {
    const existing = this.inFlight.get(id);
    if (existing) return existing;

    const request$ = this.http.get<Product>(
      '/api/products/' + encodeURIComponent(id)
    ).pipe(
      finalize(() => this.inFlight.delete(id)),
      share()
    );

    this.inFlight.set(id, request$);
    return request$;
  }
}
~~~

**Cách đọc đoạn code:**

1. Lần đầu `getById('42')` tạo shared Observable và lưu ở `inFlight`.
2. Lần thứ hai cùng ID trước khi request hoàn tất lấy lại **chính instance** đó, nên có thể dùng chung HTTP.
3. `finalize` ở **trước `share()`** chỉ gắn với subscription upstream được chia sẻ. Khi HTTP complete/error hoặc refCount về 0 làm upstream bị hủy, entry được xóa.
4. Lần gọi sau khi entry bị xóa tạo request mới, **không giữ cache thành công vĩnh viễn**.

Đây là ví dụ tối giản cho **GET bất đồng bộ**. Khi áp dụng thật, khóa map cần tính đến tenant, user, phiên xác thực, ngôn ngữ, tham số bộ lọc và quyền truy cập; chỉ dùng ID có thể làm hai ngữ cảnh không tương đương bị chia sẻ sai dữ liệu. Map không phải cache toàn hệ thống và không dedup request từ tab khác hoặc server khác.

**Giới hạn:** nếu người gọi nhận Observable nhưng không subscribe, entry vẫn nằm trong map vì `finalize` chỉ chạy khi nguồn được đăng ký rồi kết thúc/hủy. Với API phục vụ một nhóm subscriber có subscribe ngay, giả định này có thể phù hợp; nếu ứng dụng thường tạo Observable rồi không sử dụng, cần thiết kế cleanup/lazy cache riêng. Ngoài ra, với source phát đồng bộ và complete trước khi entry được lưu, có thể cần điều chỉnh mẫu; HTTP GET thực tế thường là bất đồng bộ.

## 9. Lỗi, retry và side effect: chia sẻ đúng một lần thực thi nào?

`share()` giúp chia sẻ **một subscription upstream đang hoạt động**. Nhưng vị trí `retry`, `catchError` và `tap` có thể thay đổi phạm vi mà subscriber đang cùng quan sát.

### 9.1. `retry` trước `share()`: một chính sách retry upstream cho nhóm

~~~ts
import { retry, share } from 'rxjs';

const sharedRequest$ = http.get<Product[]>('/api/products').pipe(
  retry({ count: 2 }),
  share()
);
~~~

Nếu A và B đăng ký chồng lấp, cả hai dùng một nguồn có cùng chính sách retry. Trường hợp GET bị lỗi lần đầu nhưng retry thành công, các subscriber còn ở lại nhận dữ liệu từ **lần request thành công**, thay vì mỗi người có một chuỗi retry riêng. `retry({ count: 2 })` có thể dẫn tới **tối đa ba subscription HTTP** trong cùng đợt kết nối shared, không phải bảo đảm “chỉ một HTTP dưới mọi tình huống”.

Đặt `retry` **sau `share()`** nghĩa là logic retry được khai báo trong nhánh quan sát của từng subscriber:

~~~ts
const branchRetry$ = http.get<Product[]>('/api/products').pipe(
  share(),
  retry({ count: 2 })
);
~~~

Khi shared nguồn lỗi, `share()` mặc định reset; từng subscriber downstream có thể tự đăng ký lại theo chính sách của mình. Thời điểm các nhánh đăng ký lại ảnh hưởng đến việc chúng có cùng tham gia **một kết nối mới** hay không. Không giả định rằng hai cấu trúc này có cùng số request hoặc cùng thời điểm lỗi được báo.

Đặc biệt, **không áp dụng retry tự động cho thao tác ghi không idempotent** chỉ vì đã thêm `share()`. Retry sau lỗi, subscriber đến sau khi complete hoặc việc tạo instance Observable mới đều có thể gửi lại POST; share không thay thế idempotency phía server.

### 9.2. `catchError` của từng consumer không biến nguồn lỗi thành dữ liệu chung

~~~ts
import { catchError, of } from 'rxjs';

const sharedData$ = api.loadProducts().pipe(share());

const table$ = sharedData$.pipe(
  catchError(() => of<Product[]>([]))
);

const counter$ = sharedData$.pipe(
  catchError(() => of<Product[]>([]))
);
~~~

Khi nguồn lỗi, mỗi consumer có thể tự chọn cách hiển thị fallback. Nhưng `[]` thường có nghĩa “danh sách đã tải và rỗng”, không phải “lỗi mạng”; nếu cần giao diện chính xác, nên dùng state phân biệt `loading/success/error` thay vì giả mảng rỗng.

Nếu muốn **mọi subscriber nhận cùng một state lỗi thống nhất**, hãy chuyển HTTP sang một kiểu state ở **trước `share()`**:

~~~ts
import { catchError, map, of, share, startWith } from 'rxjs';

type LoadState =
  | { status: 'loading' }
  | { status: 'success'; data: Product[] }
  | { status: 'error'; message: string };

const state$ = api.loadProducts().pipe(
  map((data): LoadState => ({ status: 'success', data })),
  catchError(() => of<LoadState>({
    status: 'error',
    message: 'Không tải được sản phẩm.'
  })),
  startWith({ status: 'loading' } as LoadState),
  share()
);
~~~

Đoạn trên phát loading một lần tại **đầu kết nối upstream**. Nếu B đăng ký sau A, B có thể **không nhận loading** do `share()` không replay. Nếu B bắt buộc có initial state, hãy giải quyết ở nơi sở hữu state hoặc dùng replay phù hợp; không dùng `startWith(loading)` trước `share()` rồi mặc định mọi subscriber đều nhận loading.

### 9.3. `share()` trên `Subject` không thay thế chính sách state

~~~ts
import { Subject, share } from 'rxjs';

const events$ = new Subject<string>();
const sharedEvents$ = events$.pipe(share());
~~~

`Subject` đã multicast các lần `next` từ một producer. Nếu chỉ chuyển tiếp sự kiện, thêm `share()` thường không giải quyết được vấn đề gì đáng kể. Tuy nhiên, nếu trước `share()` có một chuỗi operator tốn chi phí hoặc có `tap` cần chạy **một lần cho nhóm subscriber**, việc share **kết quả của pipeline ấy** có thể hữu ích:

~~~ts
import { map, share, tap } from 'rxjs';

const sharedDerived$ = events$.pipe(
  map(event => expensiveCalculation(event)),
  tap(value => instrumentation.record(value)),
  share()
);
~~~

Khi nhóm subscriber cùng tồn tại, việc tính toán và instrumentation **trước share** chỉ chạy một lần cho mỗi event đã được nhận upstream. Nhưng nếu subscription bị ngắt về 0, các sự kiện phát trong lúc không có người đăng ký sẽ không được giữ lại; `share()` không phải event queue.

### 9.4. Side effect ghi cần cơ chế chống trùng riêng

~~~ts
// Anti-pattern: coi share() là bảo đảm createOrder chỉ chạy một lần mãi mãi.
const createOrder$ = http.post<Order>('/api/orders', command).pipe(
  share()
);
~~~

Với hai subscriber **đồng thời khi HTTP chưa hoàn tất**, chúng có thể chia sẻ một POST. Nhưng subscriber mới đến **sau khi nguồn complete** làm kết nối reset, có thể tạo **POST lần nữa**. Hai service gọi hàm tạo Observable riêng cũng không chia sẻ được. Và timeout/retry có thể khiến request lặp.

Đối với tạo đơn, thanh toán hoặc thao tác ghi quan trọng, phải có **logical operation ID/idempotency key được server thực thi**, chính sách đồng thời rõ ràng và đối soát kết quả bất định. `share()` chỉ là công cụ tổ chức subscription ở client.

## 10. Kiểm thử bằng `TestScheduler`: giá trị và số subscription

Kiểm thử trọng tâm của `share()` không chỉ là “A và B nhận đúng giá trị”. Cần chứng minh **upstream được đăng ký bao nhiêu lần**, khi nào bị hủy, subscriber đến muộn bỏ lỡ giá trị nào, và khi nào kết nối mới được tạo.

### 10.1. Hai subscriber chồng lấp dùng chung nguồn

~~~ts
import { share } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chỉ tạo một subscription nguồn khi A và B cùng theo dõi', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--a--b--c|', {
      a: 'A',
      b: 'B',
      c: 'C'
    });

    const shared$ = source$.pipe(share());

    // Subscriber đầu tiên bắt đầu tại mốc 0.
    expectObservable(shared$).toBe('--a--b--c|', {
      a: 'A', b: 'B', c: 'C'
    });

    // Subscriber sau vào tại mốc 3, đã lỡ giá trị A ở mốc 2.
    expectObservable(shared$, '---^').toBe('-----b--c|', {
      b: 'B', c: 'C'
    });

    // Upstream chỉ có một subscription từ mốc 0 đến 9.
    expectSubscriptions(source$.subscriptions).toBe('^--------!');
  });
});
~~~

Ở mốc 2, nguồn phát `A` khi chỉ có subscriber đầu. Subscriber thứ hai vào mốc 3, nhận `B` ở mốc 5 và `C` ở mốc 8. Nếu bỏ `share()`, subscriber thứ hai sẽ nhận chuỗi cold của riêng nó theo lịch tính từ mốc 3 và nguồn sẽ có **hai subscription khác nhau**.

### 10.2. RefCount về 0 trước complete thì hủy upstream

~~~ts
import { share } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('hủy upstream khi subscriber cuối rời đi', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--a--b--c|', {
      a: 'A', b: 'B', c: 'C'
    });

    const shared$ = source$.pipe(share());

    // Unsubscribe tại mốc 4, trước giá trị B ở mốc 5.
    expectObservable(shared$, '^---!').toBe('--a-', {
      a: 'A'
    });

    expectSubscriptions(source$.subscriptions).toBe('^---!');
  });
});
~~~

Khi số subscriber trở về 0 tại mốc 4, subscription upstream dừng trước khi phát `B`. Trong test output, chỉ `A` được nhận. Nếu cần kiểm tra hai subscriber, hãy cho A rời trước, B rời sau, rồi assert upstream chỉ kết thúc vào mốc B rời.

### 10.3. Sau complete, `share()` tạo nguồn mới cho subscriber đến muộn

~~~ts
import { share } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('mỗi đợt subscriber sau complete tạo một lần chạy mới', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--x|', { x: 'data' });
    const shared$ = source$.pipe(share());

    expectObservable(shared$).toBe('--x|', { x: 'data' });

    // B xuất hiện tại mốc 5, sau khi A hoàn tất ở mốc 3.
    expectObservable(shared$, '-----^').toBe('-------x|', {
      x: 'data'
    });

    expectSubscriptions(source$.subscriptions).toBe([
      '^--!',
      '-----^--!'
    ]);
  });
});
~~~

Một test như vậy bác bỏ kỳ vọng sai “source có `share()` thì chỉ thực thi một lần dù subscriber đến khi nào”.

### 10.4. `shareReplay` có thể replay kết quả sau khi complete

~~~ts
import { shareReplay } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('shareReplay(1) trả lại kết quả cache cho subscriber muộn', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--x|', { x: 'data' });
    const cached$ = source$.pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );

    expectObservable(cached$).toBe('--x|', { x: 'data' });

    // Cache có x và nguồn đã complete; B nhận x/complete cùng mốc 5.
    expectObservable(cached$, '-----^').toBe('-----(x|)', {
      x: 'data'
    });

    expectSubscriptions(source$.subscriptions).toBe('^--!');
  });
});
~~~

So sánh với mục 10.3: cùng nguồn cold `--x|`, nhưng sau khi complete, `share()` tạo **lần chạy mới**, còn `shareReplay(1)` **phát lại giá trị đã lưu**. Đây là kiểm thử cho quyết định kiến trúc, không phải chỉ khác cú pháp operator.

## 11. Kiểm thử HTTP và cleanup trong Angular

Marble test xác nhận quy tắc RxJS; `HttpTestingController` giúp kiểm tra có **bao nhiêu HTTP request** được khởi tạo trong tích hợp Angular. Với `share()`, hai consumer đăng ký khi request còn chờ phải dùng chung một request; người đến sau khi request complete phải khởi tạo một request mới.

### 11.1. Hai subscriber đồng thời, một GET; subscriber muộn, GET mới

~~~ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { share } from 'rxjs';

interface Product {
  id: number;
  name: string;
}

it('share chỉ gom các subscription HTTP đang chồng lấp', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);
  const shared$ = http.get<Product[]>('/api/products').pipe(
    share()
  );

  const listA: Product[][] = [];
  const listB: Product[][] = [];
  const listC: Product[][] = [];

  // A và B subscribe trong khi chưa có response.
  const subA = shared$.subscribe(products => listA.push(products));
  const subB = shared$.subscribe(products => listB.push(products));

  // Chỉ có một GET đang chờ; expectOne sẽ thất bại nếu có hai.
  const first = httpMock.expectOne('/api/products');
  expect(first.request.method).toBe('GET');
  first.flush([{ id: 1, name: 'Angular' }]);

  expect(listA).toEqual([[{ id: 1, name: 'Angular' }]]);
  expect(listB).toEqual([[{ id: 1, name: 'Angular' }]]);

  // Sau complete, share() mặc định reset.
  const subC = shared$.subscribe(products => listC.push(products));
  const second = httpMock.expectOne('/api/products');
  second.flush([{ id: 2, name: 'RxJS' }]);

  expect(listC).toEqual([[{ id: 2, name: 'RxJS' }]]);

  subA.unsubscribe();
  subB.unsubscribe();
  subC.unsubscribe();
  httpMock.verify();
});
~~~

Test này đặt **một shared Observable instance** trước ba subscription. Nó kiểm tra cả hai mặt:

- A/B nhận cùng dữ liệu của một lần HTTP còn hoạt động;
- C vào sau complete **không nhận cache**, mà gây một request mới.

Nếu thay `share()` bằng `shareReplay({ bufferSize: 1, refCount: true })` trong trường hợp HTTP complete thành công, cần đổi kỳ vọng của C thành **nhận ngay kết quả cache** và không có GET thứ hai. Đó là hai hợp đồng khác nhau; chỉ chọn một sau khi xác định yêu cầu dữ liệu mới hay dữ liệu đã lưu.

### 11.2. Subscriber cuối rời thì request đang chờ bị hủy ở client

~~~ts
it('giữ GET khi còn subscriber và hủy khi refCount về 0', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);

  const shared$ = http.get<Product[]>('/api/products').pipe(
    share()
  );

  const subA = shared$.subscribe();
  const subB = shared$.subscribe();
  const request = httpMock.expectOne('/api/products');

  subA.unsubscribe();
  expect(request.cancelled).toBeFalse();

  subB.unsubscribe();
  expect(request.cancelled).toBeTrue();

  // Request đã bị hủy và không còn pending.
  httpMock.verify({ ignoreCancelled: true });
});
~~~

Khi A rời, B còn theo dõi nên GET vẫn đang được chờ. Khi B cũng rời, `share()` mặc định unsubscribe upstream. `request.cancelled` phản ánh **hành vi client của request thử nghiệm**; nó không chứng minh server đã ngừng xử lý tác vụ từng nhận.

### 11.3. Những ca Angular nên có thêm

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Hai `AsyncPipe` trong cùng view vào chung một `shared$` | Một upstream subscription khi họ chồng lấp |
| Một `toSignal` và một `AsyncPipe` dùng chung instance Observable | Không tạo hai HTTP đang chồng lấp |
| Một component con mở sau khi state success đã phát | `share()` **không replay** success; UI phải có state riêng hoặc replay |
| Component cuối bị destroy khi HTTP chờ | Upstream bị unsubscribe, HTTP client được hủy |
| Đổi route làm hai consumer thay nhau rất nhanh | Phân tích việc refCount về 0 khiến nguồn bị tạo lại |
| HTTP lỗi và có subscriber mới sau đó | `share()` reset theo mặc định, subscription mới có thể retry bằng kết nối mới |
| Tạo hai Observable khác nhau qua hai lời gọi hàm service | Hai nhóm share riêng, có thể hai HTTP |
| Cache phụ thuộc người dùng và đăng xuất | Không replay dữ liệu phiên cũ cho phiên mới |

Không nên chỉ assert việc template hiển thị đúng một lần. Ví dụ, hai HTTP đồng thời có thể cùng trả nội dung giống nhau khiến UI trông bình thường nhưng vẫn gây tốn tải và side effect quan sát. Test request count cần đặt tại **biên HTTP**.

## 12. Khi `share()` không phù hợp: chọn công cụ theo mục đích

### 12.1. Sự kiện DOM có nhiều consumer

~~~ts
import {
  filter, fromEvent, map, share
} from 'rxjs';

// Giả định buttonElement là một HTMLButtonElement đang tồn tại.
const confirmedClicks$ = fromEvent<MouseEvent>(
  buttonElement,
  'click'
).pipe(
  filter(event => !event.altKey),
  map(event => ({ time: event.timeStamp })),
  share()
);

const analyticsSub = confirmedClicks$.subscribe(event =>
  recordAnalytics(event)
);
const uiSub = confirmedClicks$.subscribe(event =>
  updateView(event)
);
~~~

Ở đây `fromEvent` đăng ký listener DOM khi có subscriber. `share()` có thể giúp nhiều consumer dùng chung một listener và phần xử lý **trước share**, thay vì mỗi consumer đăng ký listener riêng. Khi subscriber cuối unsubscribe, listener được dọn qua teardown của `fromEvent`.

Tuy nhiên, không tự hiểu rằng side effect nào cũng nên phát từ event này. Nếu `recordAnalytics` ở consumer A và `updateView` ở consumer B, cả hai vẫn chạy riêng theo mỗi sự kiện trong phạm vi của mình — đó có thể là **đúng**. Nếu một consumer unsubscribe, các hành động của consumer đó sẽ ngừng dù nguồn chung vẫn tiếp tục.

### 12.2. WebSocket hoặc nguồn live

Với nguồn mở kết nối có chi phí cao như WebSocket/SSE, mục tiêu có thể là “chỉ một kết nối trong khi có người quan sát”. `share()` có thể là một phần của giải pháp **nếu source thực sự có teardown đóng kết nối**. Nhưng cần xem:

- Người dùng đến muộn có cần bản snapshot state đầu tiên không?
- Ngắt kết nối khi view chuyển qua lại có làm mất sự kiện quan trọng không?
- Nguồn có cơ chế reconnect, authentication, heartbeat và chính sách lỗi phù hợp không?
- Nếu không subscriber nào đang nghe, dữ liệu bị mất có được backend đồng bộ lại không?

Khi người dùng cần lịch sử hoặc snapshot sau reconnect, chỉ `share()` không đủ. Có thể cần store, state snapshot, cursor/sequence number và logic resubscribe. `share()` không thay thế protocol truyền dữ liệu hay bảo đảm “không bỏ sót event”.

### 12.3. Phân tách state đồng bộ với stream bất đồng bộ

~~~ts
import { computed, signal } from '@angular/core';

const selectedCategory = signal<'all' | 'book'>('all');
const products = signal<Product[]>([]);

const visibleProducts = computed(() => {
  const category = selectedCategory();
  return category === 'all'
    ? products()
    : products().filter(product => product.name.includes('Book'));
});
~~~

Khi tất cả dữ liệu là state đồng bộ do component/feature sở hữu, không cần tạo Observable chỉ để gắn `share()`. Signal `computed` tự biểu diễn giá trị dẫn xuất theo dependency; không tạo HTTP hoặc subscription RxJS chỉ vì nó được đọc nhiều lần.

Nếu `products` thực chất là dữ liệu từ server **chưa tải xong**, đừng gán `[]` rồi đồng nhất với “tải thành công, không có sản phẩm” khi nghiệp vụ cần phân biệt. Cần mô hình state loading/success/error, bất kể dùng Signal, Observable hay NgRx.

### 12.4. Khi cần đợi đủ nhiều nguồn

`share()` không phải toán tử phối hợp dữ liệu. Nếu ViewModel phụ thuộc vào **giá trị hiện hành của nhiều nguồn**, dùng `combineLatest` hoặc cách thiết kế state phù hợp; nếu cần **kết quả cuối cùng sau khi tất cả hoàn tất**, cân nhắc `forkJoin`. `share()` có thể được đặt trên kết quả chung khi cần đa subscriber, nhưng không tự biến hai luồng thành một phép tính đúng nghiệp vụ.

Ví dụ:

~~~ts
import { combineLatest, map, share } from 'rxjs';

const vm$ = combineLatest([
  filterState$,
  productsState$
]).pipe(
  map(([filter, products]) => ({
    filter,
    visible: products.filter(p =>
      filter === 'all' || p.category === filter
    )
  })),
  share()
);
~~~

Đoạn này chỉ đúng khi **cả `filterState$` và `productsState$` đều đã có giá trị hợp lệ**. `share()` ở cuối chia sẻ phép tính và subscription đến hai nguồn giữa các consumer; nó không cung cấp initial value cho `combineLatest` và cũng không cache ViewModel cho người đến muộn.

## 13. Những lỗi thường gặp khi dùng `share()`

1. **Nghĩ `share()` là cache vĩnh viễn.** Sau complete, mặc định nguồn reset; subscriber muộn có thể gửi GET mới.
2. **Quên thời điểm chồng lấp của subscriber.** Với `of(...)` đồng bộ, hai subscriber tuần tự có thể tạo hai lần thực thi.
3. **Tạo shared Observable mới trong mỗi lời gọi service.** Các instance khác nhau không chia sẻ subscription với nhau.
4. **Tạo HTTP cold từ nhiều chỗ rồi chỉ share ở mỗi nhánh.** Không thể gộp các HTTP đã được tạo thành những pipeline riêng biệt.
5. **Mong subscriber đến muộn thấy state hiện hành.** `share()` không replay; cần cơ chế state hoặc replay.
6. **Dùng `startWith(loading)` trước share và nghĩ mọi consumer đều nhận loading.** Seed chỉ phát khi kết nối nguồn bắt đầu; subscriber muộn có thể bỏ lỡ.
7. **Dùng `toSignal(requireSync: true)` trên shared stream không replay.** Subscription thứ hai có thể không nhận giá trị đồng bộ, dù subscriber đầu đã nhận seed.
8. **Đặt `tap` sau share rồi tưởng side effect chạy một lần.** Nó chạy cho mỗi subscriber nhận thông báo.
9. **Dựa vào `share()` để chống trùng POST.** Sau complete, error, reconnect hoặc instance khác vẫn có thể phát sinh request ghi mới; cần idempotency backend.
10. **Tắt `resetOnRefCountZero` cho nguồn vô hạn.** Có nguy cơ giữ kết nối, timer và tài nguyên ngay cả khi không ai quan sát.
11. **Đổi sang `shareReplay` mà không xét độ mới dữ liệu.** Subscriber đến muộn nhận cache cũ trong khi nghiệp vụ cần tải mới.
12. **Dùng hai subscription riêng cho hai phần cùng một ViewModel đơn giản.** Một subscription vào ViewModel tổng hợp có thể dễ hiểu và ít lỗi hơn.
13. **Xóa cache hoặc thay shared observable sai scope.** Có thể khiến consumer cũ giữ nguồn cũ, consumer mới khởi chạy nguồn khác; cần owner/invalidation rõ ràng.
14. **Nhầm Observable reference với domain state.** `share()` chia sẻ công việc; Signal/Store mới là cơ chế sở hữu giá trị hiện hành nếu cần.
15. **Kiểm thử chỉ dựa vào UI.** Cần assert subscription upstream, số HTTP, teardown và trải nghiệm của subscriber muộn.

## 14. Bài tập thực hành

### 14.1. Bối cảnh: ba widget dùng chung một nguồn số liệu

Trang dashboard có ba widget cùng quan sát một stream chỉ số được tạo bằng:

~~~ts
import {
  defer, interval, share, take
} from 'rxjs';

let starts = 0;

const metrics$ = defer(() => {
  starts++;
  return interval(100).pipe(take(3));
}).pipe(share());
~~~

Giả định thời gian tuyệt đối tính từ lúc ứng dụng bắt đầu:

- Widget **A** subscribe tại 0 ms.
- Widget **B** subscribe tại 150 ms.
- Widget **C** subscribe tại 550 ms.
- A và B giữ subscription cho đến khi nguồn của đợt đầu complete; C giữ subscription đến khi đợt riêng của nó complete.
- `interval(100).pipe(take(3))` phát 0, 1, 2 sau mỗi 100 ms kể từ lúc **nguồn được kết nối**.

**Yêu cầu:**

1. A nhận những giá trị nào, tại các thời điểm nào?
2. B có nhận giá trị 0 đã phát ở 100 ms không?
3. C có nhận lại kết quả của A/B hay làm nguồn chạy lại?
4. Giá trị cuối cùng của `starts` là bao nhiêu?
5. Nếu C phải nhận ngay giá trị gần nhất đã biết, `share()` có đáp ứng không? Nêu cơ chế phù hợp hơn và rủi ro dữ liệu cũ.

### 14.2. Bài tập HTTP: đếm số GET

~~~ts
import { share } from 'rxjs';

class CatalogApi {
  constructor(private readonly http: HttpClient) {}

  getCatalog() {
    return this.http.get<Catalog>('/api/catalog').pipe(
      share()
    );
  }
}

const left$ = api.getCatalog();
const right$ = api.getCatalog();

left$.subscribe(renderLeft);
right$.subscribe(renderRight);
~~~

**Yêu cầu:** trong điều kiện cả hai HTTP đều chưa trả kết quả khi hai subscriber đăng ký, có bao nhiêu GET có thể được gửi? Vì sao `share()` ở đây chưa giải quyết việc chia sẻ giữa hai nhánh? Viết lại service để hai consumer có thể dùng chung một instance Observable.

Sau đó giải thích điều gì xảy ra nếu một consumer thứ ba đăng ký vào instance chung **sau khi HTTP đã complete**.

### 14.3. Bài tập state: subscriber xuất hiện muộn

Một component cha hiển thị thông tin tải tài liệu qua:

~~~ts
const state$ = http.get<Document[]>('/api/documents').pipe(
  map(data => ({ kind: 'success', data })),
  startWith({ kind: 'loading', data: null }),
  share()
);
~~~

Component A subscribe ngay, nhận loading. Component B chỉ được tạo khi người dùng mở tab **trong lúc GET đang chờ**. Component C được tạo sau khi response đã complete.

**Yêu cầu:**

1. B có chắc nhận loading không?
2. C có chắc nhận lại success của A không?
3. Nếu mọi component mới phải thấy state hiện tại ngay, chọn `shareReplay({ bufferSize: 1, refCount: true })` hay `share()`? Vì sao?
4. Nếu đây là dữ liệu phụ thuộc người dùng đăng nhập, cần xử lý gì khi logout/login bằng tài khoản khác?

### 14.4. Bài tập lifecycle: nguồn vô hạn

~~~ts
import { interval, share } from 'rxjs';

const events$ = interval(1000).pipe(share());

const subA = events$.subscribe();
const subB = events$.subscribe();

subA.unsubscribe();
// Sau bước này, upstream còn đang chạy không?

subB.unsubscribe();
// Sau bước này, upstream còn đang chạy không?
~~~

**Yêu cầu:** giải thích refCount ở mỗi bước. Điều gì thay đổi nếu dùng `share({ resetOnRefCountZero: false })`? Nêu một nguy cơ thực tế đối với WebSocket/interval.

### 14.5. Bài tập kiểm thử

Hãy đề xuất ít nhất năm phép kiểm thử cho một `ProductsFacade` dùng `share()`:

- Hai consumer đến khi HTTP chưa trả.
- Consumer thứ ba đến sau complete.
- Consumer đầu unsubscribe nhưng vẫn còn một người nghe.
- Consumer cuối unsubscribe khi HTTP chưa trả.
- HTTP error rồi consumer mới subscribe.
- Component có `toSignal` được hủy trong lúc đang tải.

Với mỗi test, chỉ rõ dùng **`TestScheduler`** hay **`HttpTestingController`** và giá trị mong đợi ở **subscription count / cancelled / output**.

### 14.6. Bài tập an toàn nghiệp vụ

Một người đề nghị thêm `share()` cho `http.post('/api/payments', command)` và gọi đó là “đảm bảo chỉ thanh toán một lần”. Hãy phản biện bằng tối thiểu ba tình huống mà thanh toán có thể bị gửi lặp dù đã dùng `share()`.

## 15. Gợi ý tự đối chiếu

### 15.1. Đáp án ba widget

| Widget | Thời điểm đăng ký | Dữ liệu nhận được |
| --- | --- | --- |
| A | 0 ms | 0 tại 100 ms, 1 tại 200 ms, 2 tại 300 ms |
| B | 150 ms | 1 tại 200 ms, 2 tại 300 ms |
| C | 550 ms | 0 tại 650 ms, 1 tại 750 ms, 2 tại 850 ms |

B không nhận 0 đã phát trước lúc đăng ký. Sau khi đợt A/B complete tại 300 ms, `share()` reset mặc định. C xuất hiện tại 550 ms nên tạo **đợt thực thi mới**; `starts === 2`.

Nếu C phải nhận giá trị gần nhất lúc đăng ký, `share()` không đủ. `shareReplay({ bufferSize: 1, refCount: true })` có thể phát lại giá trị cache sau khi nguồn hoàn tất, hoặc một state owner có chính sách cập nhật rõ ràng có thể giữ giá trị hiện hành. Nhưng nếu metric đã hết hiệu lực ở 550 ms, việc replay 2 có thể không phù hợp; cần quy tắc độ mới.

### 15.2. Đáp án HTTP

Hai lời gọi `getCatalog()` tạo **hai Observable instance khác nhau** với hai bộ trạng thái share riêng, nên có thể gửi **hai GET**. Để chia sẻ request giữa các consumer, có thể lưu Observable làm trường của service:

~~~ts
class CatalogApi {
  constructor(private readonly http: HttpClient) {}

  readonly catalog$ = this.http.get<Catalog>('/api/catalog').pipe(
    share()
  );
}

const left$ = api.catalog$;
const right$ = api.catalog$;
~~~

Khi đăng ký cùng lúc lúc HTTP chưa complete, hai nhánh có thể dùng chung một GET. Nhưng nếu người thứ ba subscribe vào cùng `catalog$` **sau khi nguồn đã complete**, `share()` mặc định reset nên một GET mới có thể bắt đầu.

Nếu nghiệp vụ muốn giữ catalog đã tải trong suốt phiên và chấp nhận cache, cân nhắc `shareReplay` cùng cơ chế refresh/invalidation. Không tự chuyển sang cache vô thời hạn nếu catalog có thể thay đổi.

### 15.3. Đáp án subscriber muộn

**B:** không chắc nhận loading; `startWith(loading)` nằm **trước** `share()` và đã phát đồng bộ lúc A bắt đầu kết nối. B vào sau chỉ nhận thông báo tương lai, thường là success khi GET hoàn thành.

**C:** với nguồn HTTP cold đã complete, `share()` reset và C có thể bắt đầu HTTP mới; không được replay success của A. Nếu muốn tất cả subscriber đến muộn nhận state hiện hành, `shareReplay({ bufferSize: 1, refCount: true })` thường phù hợp hơn; nó có thể replay loading/success đã phát cho người đến sau, theo lifecycle kết nối/cache.

**Tài khoản đổi:** xóa/thay cache theo user/tenant/session và quyền truy cập; không để kết quả riêng tư của phiên A được phát lại trong phiên B. Điều này cần owner và policy rõ ràng, không chỉ gọi `shareReplay`.

### 15.4. Đáp án refCount

Khi A và B đều đang subscribe, refCount là 2. A unsubscribe còn refCount 1, nên nguồn `interval` vẫn chạy và B tiếp tục nhận tick. Khi B unsubscribe, refCount về 0; `share()` mặc định hủy upstream.

Nếu cấu hình `resetOnRefCountZero: false`, kết nối có thể **tiếp tục chạy không có subscriber**, giữ timer/kết nối và tiêu thụ tài nguyên. Với WebSocket, có thể còn giữ connection, authentication session, heartbeat và chi phí server mặc dù không còn component nào cần dữ liệu. Phải có phương án teardown tường minh nếu cố ý chọn cấu hình đó.

### 15.5. Gợi ý kiểm thử

1. **Marble/TestScheduler — chồng lấp:** hai subscriber có lịch trùng nhau, assert `source$.subscriptions` chỉ có **một** subscription.
2. **HTTP Test Controller — GET đang chờ:** tạo hai subscriber vào một shared HTTP, `expectOne` phải thấy đúng một GET.
3. **Marble — sau complete:** subscriber mới tạo subscription upstream thứ hai với `share()` mặc định.
4. **Marble — subscriber muộn:** nguồn đã phát A trước khi B vào; B không được nhận A, chỉ nhận các giá trị sau.
5. **HTTP Test Controller — refCount:** A unsubscribe trước; `request.cancelled` vẫn false nếu B còn nghe. Sau B unsubscribe, `cancelled` true.
6. **Marble — lỗi rồi subscribe lại:** source error ở đợt đầu, subscriber mới tạo một lần subscription nguồn khác sau reset.
7. **Angular TestBed — destroy:** component giữ subscription qua `AsyncPipe`/`toSignal` bị destroy khi HTTP pending; kiểm tra request hủy ở client.
8. **HTTP Test Controller — cache khác chia sẻ:** dùng `shareReplay(1)` sau GET complete, subscriber muộn nhận cache và không có GET thứ hai; đồng thời có test invalidation theo nghiệp vụ.

### 15.6. Phản biện thanh toán

`share()` không bảo đảm thanh toán một lần vì ít nhất:

- Subscriber mới đến **sau khi POST complete** có thể gây POST lần nữa do reset.
- Hai lời gọi hàm tạo `http.post(...).pipe(share())` ở hai nơi tạo **hai instance** và có thể hai POST.
- Retry HTTP, interceptor, hai tab, tải lại trang hoặc client khác có thể gửi lại POST; share chỉ điều phối một nhóm subscription trong một instance frontend.
- Một request bị hủy ở client không chứng minh server chưa xử lý thanh toán.

Thanh toán an toàn cần định danh thao tác và **idempotency được server thực thi**, quản lý trạng thái chưa rõ kết quả, cùng chính sách ngăn submit đồng thời. `share()` vẫn có thể hữu ích để không nhân đôi **việc quan sát một request đang chạy**, nhưng không thể thay thế quy tắc giao dịch.

## 16. Checklist trước khi dùng `share()`

| Câu hỏi thiết kế | Điều cần làm rõ |
| --- | --- |
| Nguồn là cold hay hot? | Nhiều subscriber có thực sự khởi chạy công việc trùng nhau không? |
| Người dùng cần một producer hay nhiều producer độc lập? | Chỉ share khi mọi consumer có thể nhận chung kết quả của một đợt thực thi |
| Subscription của các consumer có chồng lấp không? | `share()` chỉ gộp kết nối khi có cơ hội chồng lấp |
| Observable được lưu và tái sử dụng không? | Không gọi hàm tạo `pipe(share())` mới cho từng consumer nếu muốn chia sẻ |
| Subscriber đến muộn cần giá trị cũ không? | Nếu có, dùng replay/state owner và có chính sách độ mới |
| Nguồn có complete hoặc error không? | Hiểu việc `share()` mặc định reset sau complete/error |
| Khi mọi subscriber rời, nguồn nên dừng không? | Mặc định refCount=0 sẽ unsubscribe; kiểm tra teardown |
| Đây là sự kiện live hay kết quả HTTP đơn lẻ? | Event live thường không cần replay; dữ liệu HTTP có thể cần cache |
| `tap`/`map` tốn chi phí nằm ở đâu? | Trước share chạy theo upstream chung; sau share chạy theo mỗi consumer |
| Có `retry` hay side effect ghi không? | Chia sẻ subscription không tương đương với idempotency hoặc exactly-once |
| Angular dùng `AsyncPipe` hay `toSignal`? | Bảo đảm vòng đời; không giả định `requireSync` nếu không replay |
| Scope service theo route, feature, tenant hay toàn app? | Tránh dùng nhầm cache hoặc dữ liệu giữa các phiên |
| Có yêu cầu refresh/invalidation không? | `share()` không cache; `shareReplay` phải có chính sách làm mới |
| Đã test count/cancel/late subscriber chưa? | Dùng `TestScheduler` và `HttpTestingController`, không chỉ xem template |

**Kết luận:** `share()` thích hợp khi nhiều consumer **cùng cần một lần thực thi nguồn đang hoạt động**. Nó giúp phối hợp subscription và dọn kết nối theo refCount, nhưng **không lưu kết quả đã phát**, không đảm bảo mọi subscriber muộn có state hiện tại và không thể bảo đảm tác vụ nghiệp vụ chỉ xảy ra một lần trên toàn hệ thống. Hãy chọn ranh giới chia sẻ theo owner và vòng đời feature; khi cần state/cache, dùng cơ chế replay hoặc store phù hợp, có kiểm soát độ mới và invalidation. Khi đó Angular Signals, RxJS và NgRx có thể phối hợp rõ ràng mà không tạo các HTTP hay side effect trùng ngoài dự định.
