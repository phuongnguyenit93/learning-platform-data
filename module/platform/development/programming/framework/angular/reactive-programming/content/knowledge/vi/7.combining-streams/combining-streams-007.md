# `race` và lựa chọn nguồn thắng đầu tiên

> **Chương:** Kết hợp luồng  
> **Module:** ANGULAR_REACTIVE_PROGRAMMING — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong một ứng dụng Angular, có lúc nhiều nguồn có thể cung cấp **cùng một thông tin**, và ta muốn dùng nguồn nào phản hồi trước: hai máy chủ đọc dữ liệu, hai kênh nhận sự kiện, hoặc hai chiến lược lấy kết quả thay thế nhau. RxJS có toán tử **`race`** để tổ chức cuộc đua giữa các Observable.

Điểm cốt lõi: **`race` lựa chọn luồng phát giá trị `next` đầu tiên rồi tiếp tục theo luồng ấy; các luồng còn lại bị hủy đăng ký.** Kết quả không đơn giản là “lấy một giá trị nhanh nhất” hay “chọn HTTP thành công đầu tiên”. Lỗi, việc hoàn tất sớm, giá trị khởi tạo đồng bộ, thời điểm đăng ký và tác dụng phụ của mỗi nguồn đều ảnh hưởng đến thiết kế.

Sau bài học, người học có thể:

1. Giải thích cơ chế `race` / `raceWith`, thời điểm xác định nguồn thắng và các thông báo tiếp theo.
2. Phân biệt `race` với `merge`, `combineLatest`, `forkJoin`, `switchMap` và `take(1)`.
3. Phân tích ảnh hưởng của `startWith`, `BehaviorSubject`, cache và nguồn đồng bộ đến kết quả cuộc đua.
4. Xử lý trường hợp lỗi, hoàn tất trước giá trị, hủy nguồn thua và yêu cầu nghiệp vụ “nguồn **thành công** đầu tiên”.
5. Áp dụng vào Angular với `HttpClient`, Signals và viết kiểm thử thứ tự phát, hủy subscription và hành vi tải lại.

## 1. Mô hình tư duy: nhiều nguồn, một nguồn thắng

Hãy tưởng tượng ứng dụng đọc danh sách sản phẩm từ **hai máy chủ chỉ đọc** có dữ liệu tương đương. Máy chủ A trả phản hồi sau 700 ms, máy chủ B sau 250 ms. Nếu nghiệp vụ chấp nhận phản hồi từ bất cứ máy chủ nào đến trước, ta có thể đăng ký cả hai nguồn và chọn phản hồi đầu tiên.

~~~mermaid
flowchart LR
    S["Bắt đầu subscribe"] --> A["Nguồn A: phát ở 700 ms"]
    S --> B["Nguồn B: phát ở 250 ms"]
    A -. "Hủy khi B thắng" .-> X["Nguồn thua"]
    B --> W["Nguồn thắng: B"]
    W --> R["Subscriber nhận B"]
~~~

`race` không tạo ra hai nguồn mới từ một HTTP request; **người viết ứng dụng phải cung cấp các Observable ứng viên**. Với nguồn cold như `HttpClient.get(...)`, mỗi nguồn thường bắt đầu công việc khi được đăng ký. Với nguồn hot như `Subject`/WebSocket đang hoạt động, ứng dụng chỉ bắt đầu nghe tại thời điểm subscribe và có thể đã bỏ lỡ sự kiện trước đó.

### 1.1. Quy tắc quan trọng

Với các Observable thực sự phát `next`:

1. `race(a$, b$, ...)` đăng ký các nguồn ứng viên theo cơ chế của RxJS.
2. **Nguồn đầu tiên gửi giá trị `next`** được chọn; các subscription đối thủ bị hủy.
3. Mọi `next` **tiếp theo** của chính nguồn thắng tiếp tục đi đến subscriber.
4. Khi nguồn thắng `complete` hoặc `error`, kết quả cũng kết thúc theo nguồn ấy.

**Không đổi nguồn thắng giữa cuộc đua.** Nếu B thắng bằng một giá trị rồi dừng phát rất lâu, A không được “quay lại thay B” chỉ vì ở thời điểm sau A có dữ liệu mới.

**Lưu ý riêng về thông báo kết thúc:** trước khi nguồn nào phát `next`, một nguồn phát `error` hoặc `complete` có thể làm kết quả `race` kết thúc ngay, đồng thời dọn các subscription còn lại. Do vậy “nguồn `next` đầu tiên thắng” mô tả cách chọn winner có dữ liệu, nhưng **không bảo đảm luôn đợi được một giá trị**. Phần 4 sẽ phân tích lỗi và nguồn rỗng.

### 1.2. Ví dụ trực tiếp với hai timer

~~~ts
import { map, race, timer } from 'rxjs';

const serverA$ = timer(700).pipe(
  map(() => 'Kết quả từ A')
);

const serverB$ = timer(250).pipe(
  map(() => 'Kết quả từ B')
);

race(serverA$, serverB$).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Hoàn tất')
});

// Sau khoảng 250 ms:
// Kết quả từ B
// Hoàn tất
~~~

Các timer đều được tạo theo subscription. B phát trước A, nên B thắng. Vì mỗi `timer(...)` chỉ phát một giá trị rồi complete, subscriber thấy một giá trị và kết thúc. A bị hủy trước khi timer 700 ms của nó phát.

### 1.3. `race` không đồng nghĩa với chỉ lấy một giá trị

Một nguồn thắng có thể phát **nhiều** lần. Khi đó kết quả `race` tiếp tục phát toàn bộ thông báo của nguồn thắng:

~~~ts
import { map, race, take, timer } from 'rxjs';

const a$ = timer(400, 200).pipe(
  take(3),
  map(n => 'A:' + n)
);
const b$ = timer(150, 500).pipe(
  take(2),
  map(n => 'B:' + n)
);

race(a$, b$).subscribe(console.log);

// Khoảng 150 ms: B:0  (B thắng)
// Khoảng 650 ms: B:1  (vẫn B)
// A không được phát ra cho subscriber.
~~~

Nếu chỉ cần **một giá trị duy nhất** và muốn đóng subscription ngay sau đó, thêm `take(1)` **sau** `race`:

~~~ts
const firstValueOnly$ = race(a$, b$).pipe(take(1));
~~~

Khi đó nguồn thắng cũng bị hủy sau giá trị đầu tiên, thay vì tiếp tục phát các giá trị kế tiếp.

## 2. API của `race` và `raceWith`

Hai cách viết thường gặp với RxJS:

~~~ts
import { race, raceWith } from 'rxjs';

// Hàm tạo Observable từ các nguồn ứng viên.
const winner$ = race(primary$, secondary$);

// Operator khi đã có một nguồn làm điểm xuất phát.
const winnerFromPipe$ = primary$.pipe(
  raceWith(secondary$)
);
~~~

Hai đoạn đều mô tả cuộc đua giữa các nguồn; chúng **không** tạo quy tắc ưu tiên nghiệp vụ “primary luôn thắng nếu có dữ liệu”. Nếu `secondary$` phát giá trị trước, nó được chọn.

Với hai nguồn có giá trị phát tại các thời điểm khác nhau, kết quả phụ thuộc **thời điểm thông báo đến**. Khi các nguồn phát đồng bộ ngay trong `subscribe()`, thứ tự đăng ký có thể quyết định kết quả; không nên coi một cuộc đua giữa hai emission đồng thời là bộ phân xử công bằng hoặc dựa vào độ ưu tiên ngầm.

### 2.1. Minh họa bằng thời gian ảo

~~~text
Thời gian:  0  1  2  3  4  5  6  7
Nguồn A:   -  -  -  -  a  -  b  |
Nguồn B:   -  -  x  -  -  y  -  |
race:       -  -  x  -  -  y  -  |
                         A bị hủy ngay khi B phát x ở mốc 2
~~~

Nguồn A chưa phát giá trị khi B phát `x`. Sau đó `race` chỉ chuyển tiếp `x` và `y` của B, không phát `a` hoặc `b`. Việc A phát sớm hơn B trong một lần chạy khác sẽ dẫn đến kết quả ngược lại, nên không dựa trên một kết quả chạy thủ công để suy ra nguồn nào sẽ luôn thắng.

## 3. Khi nào `race` phù hợp với nghiệp vụ?

| Bài toán | Có nên dùng `race`? | Giải thích |
| --- | --- | --- |
| Hai **read replica** trả dữ liệu tương đương; cần phản hồi đầu tiên | **Có thể** | Mọi kết quả hợp lệ đều có thể được dùng; hủy yêu cầu client chậm hơn |
| Hai kênh cung cấp sự kiện tương đương; chỉ dùng kênh có tín hiệu đầu | **Có thể** | Người thắng phải đủ ổn định để theo dõi lâu dài |
| Nguồn cache đồng bộ và nguồn HTTP, muốn cache ngay **và** làm mới sau | **Không** | Cache thắng tức thì; HTTP có thể bị hủy hoặc chưa từng được subscribe |
| Nhiều request, cần **tất cả** kết quả | **Không** | `forkJoin` hoặc cách phối hợp khác phù hợp hơn |
| Cần cập nhật từ **mọi** nguồn, giữ thứ tự đến | **Không** | `merge` dùng để phát các giá trị của nhiều nguồn |
| Muốn tính ViewModel từ giá trị mới nhất của từng nguồn | **Không** | `combineLatest` mới duy trì bộ giá trị của các nguồn |
| Người dùng đổi từ khóa; chỉ request của từ khóa mới nhất còn ý nghĩa | **Thông thường không ở mức này** | `switchMap` chọn công việc mới nhất theo **sự kiện đầu vào**, không đua hai request ngang hàng |
| Hai request **ghi** vào hệ thống, chỉ “giữ kết quả cái nhanh hơn” | **Tránh** | Hủy subscription phía client không hoàn tác tác vụ đã đến server |

Một nguyên tắc thiết kế: trước khi dùng `race`, hãy xác định rõ **mọi ứng viên có thể thay thế cho nhau hay không**, và “phản hồi đầu tiên” là **giá trị đầu tiên**, **thành công đầu tiên**, hay chỉ là **tín hiệu đầu tiên**. Ba yêu cầu đó có thể cần ba pipeline khác nhau.

### 3.1. So sánh nhanh các toán tử kết hợp

~~~ts
import {
  combineLatest, forkJoin, merge, race, Observable
} from 'rxjs';

declare const a$: Observable<number>;
declare const b$: Observable<number>;

race(a$, b$);          // Chỉ tiếp tục với nguồn thắng đầu tiên.
merge(a$, b$);         // Phát mọi next của cả A và B theo thời điểm đến.
combineLatest([a$, b$]); // Sau khi cả hai có giá trị, phát bộ giá trị mới nhất.
forkJoin([a$, b$]);    // Chờ cả hai hoàn tất; lấy giá trị cuối của mỗi nguồn.
~~~

`forkJoin` có thể không phát kết quả nếu một nguồn hoàn tất mà chưa phát giá trị. `combineLatest` cũng phải chờ mỗi nguồn có ít nhất một giá trị trước khi phát bộ dữ liệu đầu tiên. `race` không chờ tất cả các nguồn như vậy.

**Phân biệt với `switchMap`:** `switchMap` xử lý thứ tự **các nhiệm vụ mới theo thời gian**: mỗi sự kiện đầu vào tạo inner mới và hủy inner cũ. `race` xử lý **nhiều nguồn cùng làm ứng viên** trong một cuộc đua. Có thể kết hợp hai toán tử khi tính năng vừa cần làm mới theo yêu cầu người dùng vừa cần hai nguồn ngang hàng cạnh tranh ở mỗi lần tải.

## 4. Những trường hợp làm thay đổi kết quả cuộc đua

### 4.1. Nguồn phát đồng bộ có thể thắng trước khi nguồn sau được đăng ký

~~~ts
import { defer, map, of, race, timer } from 'rxjs';

const cached$ = of('Dữ liệu cache');

const remote$ = defer(() => {
  console.log('Bắt đầu đăng ký remote');
  return timer(500).pipe(
    map(() => 'Dữ liệu HTTP giả lập')
  );
});

race(cached$, remote$).subscribe(console.log);
// Dữ liệu cache
// "Bắt đầu đăng ký remote" có thể không xuất hiện:
// nguồn đầu đã phát đồng bộ và hoàn tất trước khi đăng ký nguồn sau.
~~~

`of(...)` phát `next` và `complete` **ngay trong subscribe**. Khi nó đứng trước nguồn bất đồng bộ, kết quả cuộc đua đã được định đoạt tức thì; không có lý do để tiếp tục khởi chạy nguồn còn lại. Đối với HTTP cold, điều này có thể đồng nghĩa request phía sau **chưa từng được gửi**.

Nếu mục tiêu là **hiển thị cache rồi làm mới bằng server**, `race` sai ngữ nghĩa: cần luồng phát lần lượt cache và HTTP, ví dụ `concat(cache$, remote$)` trong trường hợp cache và remote đều là nguồn hợp lệ, hoặc quản lý cache/refresh bằng state riêng.

**Quy tắc:** hai nguồn chỉ thực sự đua tốc độ khi chưa nguồn nào phát giá trị trước lúc các ứng viên khác được đăng ký. Đừng cố “cân bằng” bằng `delay(0)` như một mẹo; hãy chọn kiến trúc đúng với mục đích cache hoặc ưu tiên.

### 4.2. `startWith` có thể làm một nguồn thắng bằng dữ liệu không có thật

~~~ts
import { race, startWith, timer, map } from 'rxjs';

const serverA$ = timer(300).pipe(
  map(() => 'Dữ liệu thật A'),
  startWith('loading') // Phát ngay khi subscribe.
);

const serverB$ = timer(100).pipe(
  map(() => 'Dữ liệu thật B')
);

race(serverA$, serverB$).subscribe(console.log);

// "loading" phát ngay, A trở thành nguồn thắng.
// Sau khoảng 300 ms: "Dữ liệu thật A".
// B bị hủy, dù B lẽ ra trả dữ liệu thật nhanh hơn A.
~~~

Ở đây `loading` chỉ là trạng thái hiển thị, **không phải kết quả** có thể dùng để phân xử. Đặt `startWith('loading')` **trong từng ứng viên** khiến ứng viên ấy thắng bằng thông báo đồng bộ.

Giải pháp: để cuộc đua chạy trên **nguồn dữ liệu thực**, rồi thêm `startWith({ status: 'loading' })` **sau `race`**, tại ranh giới chuyển kết quả thành state giao diện:

~~~ts
import { map, race, startWith } from 'rxjs';

const state$ = race(realA$, realB$).pipe(
  map(result => ({ status: 'success', result })),
  startWith({ status: 'loading', result: null })
);
~~~

Đoạn minh họa giả định `realA$` và `realB$` là hai Observable kết quả hợp lệ, không phát giá trị loading riêng. Seed ngoài cuộc đua không tham gia quyết định nguồn thắng.

Một bẫy tương tự xuất hiện với `BehaviorSubject` hoặc `shareReplay`: nếu mỗi ứng viên **phát lại state hiện tại** ngay khi subscribe, ứng viên đăng ký trước có thể thắng bằng giá trị cũ. Khi yêu cầu là phản hồi **mới**, phải đua các thông báo mới của tác vụ tương ứng, hoặc kiểm tra điều kiện hợp lệ của dữ liệu trước khi quyết định.

### 4.3. Lỗi xảy ra trước khi có kết quả hợp lệ

~~~ts
import { race, throwError, timer, map } from 'rxjs';

const failsImmediately$ = throwError(
  () => new Error('Nguồn A lỗi')
);
const slowSuccess$ = timer(200).pipe(
  map(() => 'Kết quả B')
);

race(failsImmediately$, slowSuccess$).subscribe({
  next: console.log,
  error: error => console.log('Lỗi:', error.message)
});
// Lỗi: Nguồn A lỗi
~~~

Lỗi từ một nguồn trước khi nguồn khác phát giá trị có thể **kết thúc toàn bộ `race`**, không có mặc định “bỏ nguồn lỗi rồi chờ nguồn khác”. Nếu nguồn được kỳ vọng có thể lỗi, cần xác định yêu cầu nghiệp vụ:

- **First response, lỗi cũng là kết quả cuối:** báo lỗi ngay có thể đúng.
- **First successful response:** lỗi của một ứng viên phải được quản lý để ứng viên khác còn cơ hội; thường cần cách phối hợp khác, xem mục 6.
- **Phải truy vết đầy đủ lỗi các ứng viên:** lưu thông tin lỗi ở biên phù hợp, đừng nuốt lỗi mà không có quy tắc.

Chỉ thêm `catchError(() => EMPTY)` vào từng ứng viên của `race` chưa chắc giải quyết được “first success”: một ứng viên lỗi rồi chuyển sang `EMPTY` có thể làm cả kết quả hoàn tất sớm **trước khi ứng viên khác phát dữ liệu**. Phải hiểu rõ sự khác nhau giữa *không phát next* và *hoàn tất Observable*.

### 4.4. Nguồn complete trước khi phát `next`

~~~ts
import { EMPTY, NEVER, race, timer } from 'rxjs';

// Nguồn rỗng hoàn tất ngay khi subscribe.
race(EMPTY, timer(100)).subscribe({
  next: value => console.log('next:', value),
  complete: () => console.log('complete')
});
// complete, không có giá trị next.

// NEVER không phát, không hoàn tất, không gây lỗi;
// nguồn timer vẫn có thể phát trước và trở thành nguồn thắng.
race(NEVER, timer(100)).subscribe(console.log);
// Khoảng 100 ms: 0
~~~

`EMPTY` có thông báo **hoàn tất** ngay, còn `NEVER` không gửi thông báo gì. Một ứng viên không có giá trị nhưng complete sớm có thể chấm dứt kết quả; vì vậy `race` không có nghĩa “bỏ qua mọi nguồn rỗng để chọn giá trị của nguồn còn lại”.

Với cuộc đua giữa hai Observable đều không phát và không complete, subscriber có thể chờ vô hạn. Nếu nghiệp vụ cần giới hạn thời gian, phải thiết kế timeout ở lớp phù hợp.

### 4.5. Tốc độ bằng nhau và thứ tự subscription

Nếu cả hai ứng viên đều phát đồng bộ khi đăng ký, nguồn được đăng ký trước có thể thắng vì callback của nó chạy trước. Nếu hai HTTP phản hồi trong thời gian gần nhau, thứ tự đến có thể khác giữa các lần chạy. Vì vậy:

- Không dùng `race` để triển khai yêu cầu **“ưu tiên A, chỉ dùng B khi A lỗi/chậm”** mà chưa có quy tắc thời gian cụ thể.
- Không viết test phụ thuộc may rủi vào hai timer cùng thời điểm. Trong test `TestScheduler`, đặt các emission ở **hai mốc khác nhau** nếu đang kiểm tra lựa chọn nguồn nhanh hơn.
- Nếu cần ưu tiên dựa trên độ mới dữ liệu, tính hợp lệ hoặc mức tin cậy, hãy **kiểm tra tiêu chí ấy** và tổ chức logic chọn kết quả thay vì coi “đến trước” là “tốt hơn”.

## 5. Teardown và hủy nguồn thua

Một tác dụng chính của `race` là **unsubscribe những ứng viên thua cuộc** sau khi nguồn thắng phát giá trị đầu tiên. Với Observable có teardown chuẩn, tài nguyên của nguồn thua được dọn dẹp.

~~~ts
import { defer, finalize, map, race, timer } from 'rxjs';

function simulatedRequest(name: string, ms: number) {
  return defer(() => {
    console.log(name, 'bắt đầu');

    return timer(ms).pipe(
      map(() => name + ' trả dữ liệu'),
      finalize(() => console.log(name, 'đã dọn dẹp'))
    );
  });
}

race(
  simulatedRequest('A', 600),
  simulatedRequest('B', 200)
).subscribe({
  next: value => console.log('Nhận:', value),
  complete: () => console.log('Đã hoàn tất')
});
~~~

Cả A và B được đăng ký trong điều kiện bình thường. B phát trước và được chuyển tiếp; A bị unsubscribe và thực hiện `finalize`. B cũng thực hiện `finalize` khi nó complete. **`finalize` chạy khi complete, error hoặc unsubscribe**, vì vậy chỉ nhìn log “đã dọn dẹp” không đủ để kết luận nguồn bị hủy do thua cuộc hay hoàn tất tự nhiên.

### 5.1. Hủy HTTP ở client khác với hủy xử lý phía server

Trong Angular, `HttpClient.get<T>()` trả Observable cold. Khi hai request GET được đăng ký, hai yêu cầu có thể chạy song song; unsubscribe đối thủ sau khi một response đến thường hủy request đang chờ **ở client**. Tuy nhiên:

- Server có thể đã nhận và xử lý yêu cầu, nên không thể suy ra mọi công việc ở server đã dừng.
- Nếu Observable bọc một Promise không có khả năng abort, unsubscribe có thể chỉ ngăn dữ liệu được chuyển cho observer, không dừng Promise.
- `race` chỉ phù hợp để chạy song song các tác vụ có thể chấp nhận việc **một tác vụ bị bỏ theo dõi**, đặc biệt là các thao tác đọc idempotent.

Chạy hai POST thanh toán rồi chỉ nhận phản hồi nhanh hơn là nguy hiểm: cả hai POST có thể tạo giao dịch trước khi một subscription bị hủy. Với thao tác ghi, thiết kế một yêu cầu có khóa idempotency và chính sách retry/đồng thời riêng.

### 5.2. Ai hủy cả cuộc đua khi component bị hủy?

`race` quản lý **nguồn thua trong nội bộ**, nhưng subscriber kết quả vẫn cần chủ sở hữu vòng đời. Trong Angular có ba cơ chế thường gặp:

- `AsyncPipe` trong template: tự subscribe/unsubscribe theo view.
- `toSignal(source$)` trong injection context: đăng ký nguồn và mặc định dọn subscription khi chủ sở hữu bị hủy.
- `takeUntilDestroyed(destroyRef)`: gắn `subscribe` thủ công với `DestroyRef`.

Nếu component bị hủy **trước khi có nguồn thắng**, việc unsubscribe kết quả phải hủy tất cả ứng viên đang hoạt động. Nếu đã có nguồn thắng, nó dọn subscription của nguồn thắng đang tiếp tục phát. Kiểm thử cần bao gồm cả hai trường hợp.

## 6. Ví dụ Angular: chọn máy chủ đọc phản hồi nhanh hơn

Một trang danh sách sản phẩm đọc dữ liệu từ hai replica. Cả hai endpoint trả dữ liệu có **cùng cấu trúc và được phép thay thế nhau**; điều này là giả định nghiệp vụ bắt buộc. Người dùng có nút tải lại và UI cần biết trạng thái `loading/success/error`.

Ví dụ dưới đây dùng `race` **chỉ cho hai HTTP Observable có dữ liệu**, sau đó mới biến kết quả thành state cho template. `switchMap` ngoài được dùng để hủy **lần tải trước** nếu người dùng bấm tải lại khi các request còn chạy.

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject, Injectable
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, map, Observable, of, race,
  startWith, Subject, switchMap
} from 'rxjs';

type Region = 'north' | 'south';

interface Product {
  id: number;
  name: string;
}

interface ReplicaResponse {
  region: Region;
  products: Product[];
}

type ReadState =
  | { kind: 'loading' }
  | { kind: 'success'; response: ReplicaResponse }
  | { kind: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class ReplicaApi {
  private readonly http = inject(HttpClient);

  fetch(region: Region): Observable<ReplicaResponse> {
    return this.http.get<Product[]>('/api/products', {
      params: { region }
    }).pipe(
      map(products => ({ region, products }))
    );
  }
}

@Component({
  selector: 'app-replica-viewer',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="reload()">Tải lại</button>

    @let view = state();
    @switch (view.kind) {
      @case ('loading') {
        <p>Đang tìm nguồn phản hồi trước...</p>
      }
      @case ('error') {
        <p role="alert">{{ view.message }}</p>
      }
      @case ('success') {
        <p>Nguồn trả kết quả: {{ view.response.region }}</p>
        @for (product of view.response.products; track product.id) {
          <p>{{ product.name }}</p>
        } @empty {
          <p>Nguồn đã trả kết quả, danh sách trống.</p>
        }
      }
    }
  `
})
export class ReplicaViewerComponent {
  private readonly api = inject(ReplicaApi);
  private readonly reloadClicks$ = new Subject<void>();

  readonly state = toSignal(
    this.reloadClicks$.pipe(
      startWith(undefined), // Khởi tạo một lần tải khi component bắt đầu.
      switchMap(() =>
        race(
          this.api.fetch('north'),
          this.api.fetch('south')
        ).pipe(
          map(response => ({
            kind: 'success',
            response
          } as ReadState)),
          // Seed nằm SAU race: không tham gia lựa chọn winner.
          startWith({ kind: 'loading' } as ReadState),
          catchError(() => of<ReadState>({
            kind: 'error',
            message: 'Không lấy được sản phẩm.'
          }))
        )
      )
    ),
    { requireSync: true }
  );

  reload(): void {
    this.reloadClicks$.next();
  }
}
~~~

Ứng dụng cần cấu hình `provideHttpClient()` và endpoint mẫu đáp ứng hợp đồng dữ liệu. `@let` / `@switch` là cú pháp template của Angular hiện đại. Trong ví dụ, `startWith(undefined)` phát **sự kiện kích hoạt lần tải đầu**; còn `startWith({ kind: 'loading' })` phát **state hiển thị**. Cả hai đều nằm ngoài các Observable đem đi đua, nên không làm nguồn thắng giả.

**Trình tự khi mở component:**

1. `toSignal` đăng ký pipeline trong injection context của component. `reloadClicks$.pipe(startWith(undefined))` phát trigger đầu tiên.
2. `switchMap` tạo một cuộc đua mới giữa hai GET. Inner `startWith(loading)` phát đồng bộ, bảo đảm `toSignal(requireSync: true)` có giá trị ngay.
3. Hai HTTP được đăng ký và chạy song song; GET nào phát `ReplicaResponse` trước thì thắng và GET còn lại bị unsubscribe.
4. `map` biến kết quả thật thành `success` và giữ cả tên nguồn để quan sát. Danh sách `[]` sau HTTP thành công vẫn là **success với dữ liệu rỗng**.
5. Nếu người dùng bấm **Tải lại**, `switchMap` ngoài hủy cuộc đua đang hoạt động và tạo cuộc đua mới. Nếu rời component, `toSignal` dọn subscription.

**Giới hạn cố ý của ví dụ:** nếu máy chủ North báo lỗi **trước** khi South trả dữ liệu, `race` có thể kết thúc bằng lỗi, dù South lẽ ra thành công sau đó. Ví dụ này thể hiện **first response / first emission**, phù hợp khi lỗi đầu tiên cũng cần được báo ngay. Nếu yêu cầu thực tế là **first successful response**, dùng mô hình ở mục 7.

### 6.1. Lựa chọn nhanh không đồng nghĩa với dữ liệu đúng hoặc mới nhất

Ứng dụng chỉ nên dùng kết quả từ replica phản hồi nhanh nhất khi cả hai đáp ứng cùng hợp đồng: quyền truy cập, định dạng, mức độ nhất quán và độ mới chấp nhận được. Nếu North trả bản dữ liệu cũ sau 80 ms còn South trả dữ liệu mới sau 120 ms, `race` vẫn chọn North. Nó không so sánh timestamp hay version.

Với nghiệp vụ yêu cầu độ mới nghiêm ngặt, có thể cần đọc từ nguồn có cam kết nhất quán, kiểm tra version/as-of, hoặc đối chiếu nhiều response. **Tốc độ là một tiêu chí kỹ thuật**, chỉ được dùng làm tiêu chí quyết định khi nó tương thích với yêu cầu dữ liệu.

## 7. Khi nghiệp vụ cần “nguồn thành công đầu tiên”

“Nguồn phản hồi đầu tiên” và “nguồn **thành công** đầu tiên” là hai hợp đồng khác nhau.

Giả sử North lỗi sau 100 ms; South trả danh sách hợp lệ sau 250 ms. `race(north$, south$)` có thể báo lỗi ở mốc 100 ms và không chờ South. Nhưng yêu cầu “miễn một trong hai replica hoạt động là được” đòi hỏi **bỏ qua lỗi của một ứng viên và tiếp tục chờ ứng viên còn lại**.

Một cách diễn đạt rõ ràng là **chạy song song bằng `merge`, tự xử lý lỗi từng nguồn, rồi lấy `next` hợp lệ đầu tiên qua `take(1)`**:

~~~ts
import {
  catchError, defaultIfEmpty, EMPTY, map,
  merge, take, timeout
} from 'rxjs';

type FirstSuccess =
  | { kind: 'success'; response: ReplicaResponse }
  | { kind: 'unavailable'; message: string };

// api là instance ReplicaApi đã có ở ví dụ Angular phía trên.
const north$ = api.fetch('north').pipe(
  timeout({ first: 2000 }),
  catchError(() => EMPTY)
);
const south$ = api.fetch('south').pipe(
  timeout({ first: 2000 }),
  catchError(() => EMPTY)
);

const firstSuccessful$ = merge(north$, south$).pipe(
  take(1), // Khi có một next hợp lệ, hủy đăng ký các nguồn còn lại.
  map(response => ({
    kind: 'success',
    response
  } as FirstSuccess)),
  defaultIfEmpty({
    kind: 'unavailable',
    message: 'Không nguồn nào trả dữ liệu thành công.'
  } as FirstSuccess)
);
~~~

**Giải thích các ranh giới:**

- `merge` đăng ký cả hai Observable, chuyển tiếp các giá trị có thật từ bất cứ nguồn nào phát trước.
- `catchError(() => EMPTY)` nằm **trong từng ứng viên**, biến lỗi của nguồn ấy thành việc kết thúc **nguồn đó**. Khác với `race`, `merge` không hoàn tất cho đến khi **tất cả** các nguồn của nó hoàn tất, nên lỗi được xử lý của North không làm mất cơ hội thành công của South.
- `take(1)` nhận giá trị thành công đầu tiên rồi unsubscribe cả merge, nhờ đó hủy GET còn chờ ở client.
- `defaultIfEmpty` chỉ tạo thông báo “không nguồn nào hoạt động” khi **cả hai đã hoàn tất mà không có kết quả**. Nó không phát trạng thái thất bại ngay khi bắt đầu.
- `timeout({ first: 2000 })` giới hạn thời gian chờ giá trị đầu cho **mỗi nguồn**, giúp tránh chờ vô hạn nếu một nguồn không bao giờ phát hoặc hoàn tất. Timeout cũng được bắt tại nhánh tương ứng.

Trong mẫu này, một HTTP trả mảng rỗng `[]` vẫn là **phản hồi thành công hợp lệ**, miễn hợp đồng nghiệp vụ cho phép danh sách rỗng. Nếu cần phân biệt dữ liệu có giá trị và phản hồi thiếu tính hợp lệ, thêm bước kiểm tra/`filter` theo quy tắc nghiệp vụ **trước `take(1)`**; đừng xem bất kỳ giá trị `next` nào cũng là thành công nếu còn có trạng thái “đang tải”, “không hợp lệ” hay “dữ liệu cũ”.

**Đánh đổi:** cách xử lý trên không giữ chi tiết lỗi của từng replica vì đã chuyển lỗi riêng thành `EMPTY`. Trong sản phẩm thật, có thể ghi nhận lỗi của từng nguồn cho hệ thống quan sát hoặc xây dựng một kiểu kết quả phân biệt thành công/thất bại để tổng hợp nguyên nhân. Không cần phát lỗi của một replica ra UI nếu replica còn lại đã hoàn thành hợp lệ.

### 7.1. So sánh các ý định gần giống

| Ý định nghiệp vụ | Phương án gợi ý | Điểm cần kiểm tra |
| --- | --- | --- |
| Phản hồi `next` đầu tiên, nguồn thắng tiếp tục phát | `race(a$, b$)` | Lỗi/complete sớm, hủy nguồn thua |
| Giá trị hợp lệ đầu tiên trong nhiều nguồn, sau đó dừng | `merge(...).pipe(filter(...), take(1))` | Từng nguồn có thể lỗi/rỗng; timeout và fallback |
| Một nguồn chính; chỉ thử nguồn dự phòng sau lỗi | `catchError(() => fallback$)` trên nguồn chính | Không chạy song song; ưu tiên có chủ đích |
| Một nguồn chính; chỉ dùng nguồn dự phòng sau quá thời gian | `timeout({ first, with: () => fallback$ })` | Ngưỡng chờ và ngữ nghĩa hủy nguồn chính |
| Hiển thị cache trước rồi thay bằng kết quả server | `concat(cache$, http$)` hoặc state cache/refresh | Nguồn cache có hoàn tất; tránh phát cache làm chặn HTTP |
| Cần dữ liệu mới nhất từ cả hai nguồn | `combineLatest([a$, b$])` | Chờ từng nguồn có giá trị; tính nhất quán |

Khi phương án có `filter(...), take(1)`, lưu ý nguồn kết thúc trước khi phát giá trị hợp lệ có thể khiến output rỗng; nếu cần trạng thái “không có kết quả”, dùng `defaultIfEmpty` hoặc quy tắc lỗi ở điểm tổng hợp. Nếu nguồn có thể treo, cần timeout/chính sách hủy ở đúng nơi.

### 7.2. RxJS `race` và `Promise.race`

`Promise.race([promiseA, promiseB])` settle theo Promise đầu tiên **fulfill hoặc reject**, sau đó Promise khác vẫn có thể tiếp tục thực thi vì Promise không có cơ chế unsubscribe mặc định. `race(a$, b$)` xử lý Observable nhiều thông báo, chọn nguồn theo `next` trước, và có khả năng **unsubscribe đối thủ**. Cả hai vẫn cần chính sách lỗi, nhưng không nên suy luận rằng chúng có cùng quy tắc lifecycle hoặc rằng unsubscribe luôn dừng được công việc phía server.

## 8. Kiểm thử nguồn thắng và việc hủy

Trong các bài kiểm thử liên quan `race`, chỉ kiểm tra giá trị cuối cùng là chưa đủ. Cần chứng minh:

1. **Nguồn nào phát trước** theo một lịch có thể tái hiện.
2. **Nguồn thua bị unsubscribe** đúng mốc, trước khi có giá trị của nó.
3. **Nguồn thắng tiếp tục phát** cho đến khi complete hoặc khi downstream hủy.
4. Lỗi/complete trước kết quả được xử lý theo yêu cầu nghiệp vụ.
5. Angular hủy HTTP của nguồn thua và hủy tất cả nguồn khi rời màn hình.

### 8.1. Marble test: nguồn nhanh thắng và nguồn chậm được hủy

RxJS `TestScheduler` mô phỏng thời gian ảo. Ở ví dụ dưới, A dự kiến phát tại mốc 4, B phát tại mốc 2:

~~~ts
import { race } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chọn B và hủy A ngay khi B phát trước', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const slow$ = cold('----a--b|', {
      a: 'A:1',
      b: 'A:2'
    });
    const fast$ = cold('--x--y-|', {
      x: 'B:1',
      y: 'B:2'
    });

    const result$ = race(slow$, fast$);

    expectObservable(result$).toBe('--x--y-|', {
      x: 'B:1',
      y: 'B:2'
    });

    // A được subscribe tại mốc 0, hủy ở mốc 2.
    expectSubscriptions(slow$.subscriptions).toBe('^-!');
    // B được giữ đến khi complete ở mốc 7.
    expectSubscriptions(fast$.subscriptions).toBe('^------!');
  });
});
~~~

Đây là phép kiểm chứng quan trọng: output có hai giá trị **B:1**, **B:2**, chứng tỏ `race` không chỉ lấy một emission. Subscription của A kết thúc ở mốc 2, trước `A:1` tại mốc 4.

Trong marble:

- `-` biểu diễn một frame thời gian ảo;
- `a/x` biểu diễn một giá trị `next`;
- `|` là `complete`; `#` là `error`;
- `^` là bắt đầu subscription; `!` là unsubscribe.

### 8.2. Marble test: lỗi trước giá trị không tự biến thành chiến thắng của nguồn còn lại

~~~ts
import { race } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('lỗi sớm khiến race kết thúc trước kết quả đến muộn', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const fails$ = cold('--#', undefined, 'A thất bại');
    const succeedsLater$ = cold('----b|', { b: 'B hợp lệ' });

    expectObservable(
      race(fails$, succeedsLater$)
    ).toBe('--#', undefined, 'A thất bại');
  });
});
~~~

Nguồn A lỗi ở mốc 2; B dự kiến có dữ liệu ở mốc 4. Kết quả báo lỗi và không đợi B. Nếu nghiệp vụ yêu cầu **first success**, test này nên được thay bằng kỳ vọng “vẫn nhận B” cho pipeline ở mục 7, không đơn thuần sửa mong đợi của `race`.

### 8.3. Marble test: lỗi một replica không ngăn replica còn lại thành công

~~~ts
import {
  catchError, defaultIfEmpty, EMPTY, merge, take
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('lấy thành công đầu tiên dù replica khác lỗi sớm', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const north$ = cold('--#', undefined, 'North lỗi').pipe(
      catchError(() => EMPTY)
    );
    const south$ = cold('----b|', {
      b: 'South thành công'
    });

    const firstSuccessful$ = merge(north$, south$).pipe(
      take(1),
      defaultIfEmpty('Không có nguồn thành công')
    );

    // take(1) phát b rồi complete tại cùng mốc 4.
    expectObservable(firstSuccessful$).toBe('----(b|)', {
      b: 'South thành công'
    });
  });
});
~~~

Khi North lỗi và hoàn tất nhánh ở mốc 2, `merge` vẫn tiếp tục theo dõi South. Khi South phát `next` ở mốc 4, `take(1)` hoàn tất và hủy phần đang chờ. Mô hình này phản ánh yêu cầu “bỏ qua thất bại riêng lẻ, chấp nhận giá trị hợp lệ đầu tiên”.

### 8.4. Kiểm thử HTTP trong Angular

Với `ReplicaViewerComponent` ở mục 6, có thể kiểm thử cả **hai request đều được gửi** và request chậm hơn bị unsubscribe:

~~~ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

it('chọn South và hủy HTTP North còn chờ', () => {
  TestBed.configureTestingModule({
    imports: [ReplicaViewerComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(ReplicaViewerComponent);
  fixture.detectChanges();

  const http = TestBed.inject(HttpTestingController);
  const north = http.expectOne(request =>
    request.url === '/api/products' &&
    request.params.get('region') === 'north'
  );
  const south = http.expectOne(request =>
    request.url === '/api/products' &&
    request.params.get('region') === 'south'
  );

  south.flush([{ id: 7, name: 'Angular' }]);

  expect(fixture.componentInstance.state()).toEqual({
    kind: 'success',
    response: {
      region: 'south',
      products: [{ id: 7, name: 'Angular' }]
    }
  });
  expect(north.cancelled).toBeTrue();

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
~~~

`south.flush(...)` kiểm soát phản hồi thành công; `north.cancelled` cho biết request còn chờ đã bị hủy ở client khi South thắng. Trong test khác, có thể gọi `north.flush(...)` trước để xác nhận North thắng và South bị hủy. Nên có thêm tình huống **destroy trước khi cả hai phản hồi** để xác minh cleanup theo vòng đời component.

Với yêu cầu “first success”, kiểm thử cần thêm: North báo lỗi trước, South thành công sau; cả hai đều lỗi hoặc timeout; một nguồn phát kết quả hợp lệ nhưng nguồn kia trả dữ liệu không hợp lệ; và việc kết thúc tất cả subscription sau khi nhận kết quả cần thiết.

### 8.5. Các quy tắc cần kiểm tra theo phạm vi

| Phạm vi | Điều cần chứng minh | Công cụ phù hợp |
| --- | --- | --- |
| RxJS operator | Nguồn thắng, thời điểm unsubscribe, kết quả sau thắng | `TestScheduler` với `expectObservable` và `expectSubscriptions` |
| API client | Request nào được bắt đầu, request nào bị cancel | Angular `HttpTestingController` |
| Component | Loading, success, error, reload, destroy | Angular `TestBed` và thời gian/HTTP giả |
| Nghiệp vụ | Có chấp nhận dữ liệu nhanh nhưng cũ không; lỗi từng nguồn ra sao | Unit test của logic chọn dữ liệu và integration test |
| Server | Hủy client có để lại side effect hoặc request tiếp tục không | Kiểm thử hợp đồng API và tính idempotent theo hệ thống thực tế |

## 9. Bài tập thực hành

### Bài 1 — Dự đoán nguồn thắng và số lần phát

Không chạy code ngay. Hãy xác định các thông báo của kết quả và thời điểm hủy của nguồn thua:

~~~ts
import { map, race, take, timer } from 'rxjs';

const a$ = timer(300, 200).pipe(
  take(3),
  map(value => 'A:' + value)
);
const b$ = timer(100, 400).pipe(
  take(2),
  map(value => 'B:' + value)
);

race(a$, b$).subscribe(console.log);
~~~

**Câu hỏi:** Nguồn nào thắng? Kết quả phát bao nhiêu giá trị? Nếu thêm `take(1)` sau `race` thì điều gì thay đổi?

### Bài 2 — Tìm lỗi trong chiến lược cache

~~~ts
import { of, race } from 'rxjs';

const cached$ = of([{ id: 1, name: 'Bản cũ' }]);
const fresh$ = api.fetchFreshProducts();

const screen$ = race(cached$, fresh$);
~~~

**Yêu cầu nghiệp vụ:** mở trang phải thấy dữ liệu cache **ngay** rồi cập nhật bằng dữ liệu server khi response có. Giải thích vì sao `race` có thể không thực hiện yêu cầu; đề xuất hướng phối hợp đúng.

### Bài 3 — Hành vi khi lỗi

Replica North báo lỗi sau 50 ms, South trả dữ liệu hợp lệ sau 200 ms. Nghiệp vụ yêu cầu trang **vẫn hiển thị dữ liệu nếu ít nhất một replica thành công**, ngược lại hiển thị lỗi chung nếu cả hai thất bại.

**Yêu cầu:** lựa chọn giữa `race` và `merge(...).pipe(take(1))`, nêu nơi đặt `catchError`, cách xử lý khi hai nguồn đều thất bại và lý do nên có timeout.

### Bài 4 — Phân tích initial value

~~~ts
const fast$ = api.getFromA().pipe(
  startWith({ status: 'loading' })
);
const slow$ = api.getFromB();

const result$ = race(fast$, slow$);
~~~

**Câu hỏi:** Nguồn nào có khả năng thắng ngay lúc đăng ký? Có phải nguồn ấy đã có dữ liệu API nhanh hơn? Cần chuyển `startWith` tới đâu nếu UI vẫn phải hiển thị loading?

### Bài 5 — Thiết kế và kiểm thử trong Angular

Trang dashboard có nút **Tải lại**, mỗi lần nhấn cần chạy đồng thời hai GET từ hai replica. Nguồn phản hồi nhanh hơn được chọn, nhưng khi người dùng nhấn Tải lại trước khi một lần tải xong, toàn bộ cuộc đua cũ phải bị hủy. Rời dashboard cũng cần cleanup.

**Yêu cầu:** phác thảo pipeline chứa `switchMap`, `race`, `startWith(loading)`, `catchError` và `toSignal` hoặc `AsyncPipe`. Nêu bốn ca kiểm thử và giải thích cấp nào chịu trách nhiệm hủy.

## 10. Đáp án tự đối chiếu

**Bài 1.** B phát `B:0` khoảng 100 ms nên thắng. Vì B có chu kỳ 400 ms và `take(2)`, nó phát tiếp `B:1` khoảng 500 ms rồi complete. A bị hủy ở khoảng 100 ms, không có giá trị A nào được chuyển tiếp. Nếu thêm `take(1)` sau `race`, downstream chỉ nhận `B:0` rồi complete, subscription của chính B cũng được hủy ngay sau giá trị đầu tiên.

**Bài 2.** `cached$` phát đồng bộ; nó thắng trước khi HTTP phát và có thể khiến HTTP bị hủy hoặc không được đăng ký. Cần **phát cả cache rồi dữ liệu mới** theo thứ tự, ví dụ `concat(cached$, fresh$)` khi `cached$` hoàn tất và HTTP trả dữ liệu, hoặc một luồng trạng thái cache/refresh rõ ràng. Đừng lấy tốc độ phát của cache làm tiêu chí “ai thắng”.

**Bài 3.** Nên dùng `merge` của hai nguồn, mỗi nguồn xử lý `catchError(() => EMPTY)` riêng, sau đó `take(1)` và `defaultIfEmpty({ status: 'error' })`. Nếu North lỗi, South còn cơ hội; nếu cả hai đều không cho giá trị hợp lệ thì trả lỗi chung. Timeout per-source ngăn trường hợp một nguồn treo vô hạn làm kết quả không complete. Nếu cần báo lỗi chi tiết, giữ thông tin lỗi trong state thay vì nuốt hoàn toàn.

**Bài 4.** Nguồn `fast$` phát object `{ status: 'loading' }` **ngay** khi subscribe, do đó có thể thắng bằng một thông báo giả chưa chứa dữ liệu API. Chuyển seed loading ra **sau** `race(api.getFromA(), api.getFromB())`, ở lớp chuyển kết quả thành state UI. Cuộc đua chỉ nên gồm các giá trị đủ điều kiện làm kết quả.

**Bài 5.** Một thiết kế phù hợp:

~~~ts
const state$ = reloadClicks$.pipe(
  startWith(undefined),
  switchMap(() => race(
    api.getFromA(),
    api.getFromB()
  ).pipe(
    map(data => ({ status: 'success', data })),
    startWith({ status: 'loading', data: null }),
    catchError(() => of({
      status: 'error',
      data: null
    }))
  ))
);
~~~

Trong pipeline này, `race` hủy đối thủ khi một nguồn thắng; `switchMap` hủy **cả cuộc đua trước** khi nút tải lại được nhấn; `toSignal` hoặc `AsyncPipe` gắn subscription kết quả với vòng đời component. Các kiểm thử nên bao gồm: GET nhanh thắng và GET chậm bị cancel; nhấn tải lại hủy hai GET cũ khi chưa có nguồn thắng; destroy dọn request đang chạy; HTTP lỗi trả state lỗi và lần tải lại tiếp theo vẫn được xử lý. Cần xác định riêng liệu lỗi sớm của một replica có được phép kết thúc cuộc đua hay phải chuyển sang chiến lược “first success”.

## 11. Checklist khi áp dụng `race`

| Câu hỏi trước khi viết code | Quyết định cần làm rõ |
| --- | --- |
| Các nguồn có cùng ý nghĩa và thay thế nhau được không? | Chỉ đua các nguồn có kết quả tương thích với nghiệp vụ |
| “Đầu tiên” là `next` đầu tiên hay thành công hợp lệ đầu tiên? | `race` hoặc `merge + catchError/filter + take(1)` |
| Nguồn nào phát đồng bộ hoặc replay giá trị cũ? | Không cho seed loading/cache giả tham gia phân xử |
| Có nguồn nào complete hoặc error trước giá trị không? | Kiểm thử kết thúc sớm và chính sách lỗi |
| Người thắng có cần tiếp tục phát nhiều giá trị? | Giữ `race` hoặc thêm `take(1)` nếu chỉ cần một giá trị |
| Có cần mọi nguồn hoạt động đồng thời không? | Tính chi phí request, giới hạn kết nối và side effect |
| Hủy subscription có dừng công việc thật không? | Kiểm tra teardown, abort client, hợp đồng phía server |
| Người dùng có thể tải lại hoặc rời component không? | `switchMap` cho lần tải mới; `toSignal/AsyncPipe/takeUntilDestroyed` cho vòng đời |
| Hai nguồn có đồng nhất độ mới và độ tin cậy không? | Xác định quy tắc version/freshness trước khi chọn nguồn nhanh nhất |
| Kiểm thử có tái hiện đúng thứ tự phát và hủy không? | Marble thời gian ảo + HTTP testing + ca lỗi và destroy |

**Ghi nhớ:** `race` chọn **nguồn** phát giá trị trước, không tự chọn dữ liệu “tốt nhất” và không tự biến lỗi của một nguồn thành thành công của nguồn khác. Hiểu rõ **thời điểm phát — nguồn thắng — unsubscribe nguồn thua — vòng đời subscriber** sẽ giúp dùng nó an toàn cùng RxJS, Angular Signals và các luồng nghiệp vụ trong NgRx.
