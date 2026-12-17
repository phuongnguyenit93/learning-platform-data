# exhaustMap để bỏ qua kích hoạt mới khi công việc trước chưa xong

Trong Angular, người dùng có thể bấm nút **Gửi** nhiều lần trước khi yêu cầu HTTP trước đó hoàn tất. Với một số thao tác, ứng dụng chỉ muốn **xử lý lần kích hoạt đầu tiên trong lúc đang bận** và **bỏ qua các lần kích hoạt tiếp theo cho đến khi tác vụ hiện tại kết thúc**.

Toán tử **`exhaustMap`** của RxJS diễn đạt chính sách này: nhận sự kiện từ *luồng ngoài* (outer Observable), chuyển một sự kiện được chấp nhận thành *luồng công việc bên trong* (inner Observable), rồi **không bắt đầu công việc mới** trong lúc inner hiện tại còn hoạt động.

Bài học thuộc chương **Luồng bậc cao** của module `ANGULAR_REACTIVE_PROGRAMMING`. Mục tiêu là sử dụng đúng `exhaustMap` khi tổ chức sự kiện và trạng thái trong Angular với **Signals, RxJS, NgRx**, phân biệt việc bỏ qua kích hoạt với hủy yêu cầu cũ, kiểm soát vòng đời subscription và kiểm thử các chuyển đổi trạng thái bất đồng bộ.

## 1. Tình huống: nhấn Gửi liên tục khi HTTP chưa xong

Giả sử người dùng đang gửi một biểu mẫu:

- Tại `t0`, bấm **Gửi** lần A; yêu cầu A bắt đầu.
- Tại `t1`, bấm **Gửi** lần B nhưng A vẫn đang chạy.
- Tại `t2`, bấm **Gửi** lần C nhưng A vẫn đang chạy.
- Tại `t3`, A hoàn tất.
- Tại `t4`, bấm **Gửi** lần D.

Nếu chính sách là **bỏ qua các lần nhấn trong lúc đang gửi**, kết quả phải là:

```text
Thời gian        t0       t1       t2         t3          t4       t5
Click            A        B        C                      D
Yêu cầu A        [-----------------------------xong]
Yêu cầu D                                               [-------xong]
Được chấp nhận   A                                      D
Bị bỏ qua                 B        C
```

`exhaustMap` sẽ nhận A, **bỏ qua B và C**, rồi chỉ nhận D khi inner của A đã hoàn tất.

Điều này có hai hệ quả quan trọng:

1. **Không có hàng đợi.** B và C không được tự chạy sau A.
2. **Không hủy A chỉ vì có B hoặc C.** A vẫn được theo dõi cho đến khi complete, error hoặc subscription bị hủy bởi cơ chế khác.

Nếu nghiệp vụ yêu cầu **mọi lần nhấn đều phải được xử lý**, `exhaustMap` không phù hợp. Nếu chỉ quan tâm **lần nhập mới nhất**, `switchMap` thường phù hợp hơn.

## 2. Luồng bậc cao là gì và `exhaustMap` làm gì?

Một *higher-order Observable* là Observable có thể phát **các Observable khác**:

```ts
import { Observable, Subject, map, timer } from 'rxjs';

const clicks$ = new Subject<string>();

const tasks$: Observable<Observable<string>> = clicks$.pipe(
  map(label => timer(1000).pipe(map(() => 'Xong ' + label)))
);
```

Ở đây, mỗi click được biến thành một Observable mới; `tasks$` có kiểu luồng lồng nhau `Observable<Observable<string>>`. Muốn người đăng ký nhận trực tiếp `'Xong A'`, `'Xong B'`... thì phải **làm phẳng** (flatten) những inner Observable.

`exhaustMap(project)` thực hiện cả hai bước:

- **Map:** với outer emission được chấp nhận, gọi `project(value)` để tạo inner Observable.
- **Flatten theo chính sách “đang bận thì bỏ”:** chỉ subscribe **một inner** tại một thời điểm; trong khi inner đó chưa kết thúc, outer emission mới **không được gọi `project`**.

```ts
import { Subject, exhaustMap, map, timer } from 'rxjs';

const clicks$ = new Subject<string>();

clicks$.pipe(
  exhaustMap(label =>
    timer(1000).pipe(
      map(() => 'Hoàn tất: ' + label)
    )
  )
).subscribe(console.log);

clicks$.next('A');
clicks$.next('B');
clicks$.next('C');

// Khoảng 1 giây sau: "Hoàn tất: A".
// B và C bị bỏ qua vì inner của A chưa hoàn tất.
```

Trong đoạn trên, `timer(1000)` phát một giá trị rồi complete; vì thế khoảng thời gian bận có điểm kết thúc. Nếu thay bằng một Observable **không bao giờ complete**, những lần click sau có thể bị bỏ qua vô thời hạn.

Có thể hình dung như một máy trạng thái tối giản:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Busy: outer next → tạo và subscribe inner
    Busy --> Busy: outer next → bỏ qua
    Busy --> Idle: inner complete
    Busy --> Terminated: inner error chưa xử lý
    Idle --> Terminated: outer complete và không còn inner
    Busy --> Terminated: hủy subscription từ bên ngoài
```

Sơ đồ minh họa nhánh chủ động hoàn tất hoặc lỗi. Nếu outer `complete` **trong lúc inner còn hoạt động**, đầu ra của `exhaustMap` đợi inner kết thúc rồi mới `complete`; trường hợp này sẽ được phân tích riêng bên dưới.

## 3. Ví dụ điều khiển bằng tay để nhìn thấy lần nào bị bỏ qua

Dùng `Subject` tạo sự kiện và từng inner do bài kiểm thử điều khiển. Ví dụ không phụ thuộc đồng hồ nên có thể dự đoán chính xác:

```ts
import { Subject, exhaustMap } from 'rxjs';

const requests$ = new Subject<string>();
const firstJob$ = new Subject<string>();
const nextJob$ = new Subject<string>();

let acceptedCount = 0;

requests$.pipe(
  exhaustMap(label => {
    acceptedCount += 1;
    console.log('Bắt đầu:', label);

    return acceptedCount === 1 ? firstJob$ : nextJob$;
  })
).subscribe(value => console.log('Kết quả:', value));

requests$.next('A');      // Bắt đầu: A
requests$.next('B');      // Không có log: B bị bỏ qua.
firstJob$.next('A/1');   // Kết quả: A/1
requests$.next('C');      // C vẫn bị bỏ qua, vì firstJob$ chưa complete.
firstJob$.complete();    // A đã kết thúc.

requests$.next('D');      // Bắt đầu: D
nextJob$.next('D/1');    // Kết quả: D/1
nextJob$.complete();     // D đã kết thúc.

console.log(acceptedCount); // 2
```

**Điểm dễ nhầm:** `firstJob$.next('A/1')` **chưa** giải phóng trạng thái bận. Một inner có thể phát nhiều lần `next` mà vẫn hoạt động. `exhaustMap` chỉ nhận outer emission mới sau khi inner **complete** hoặc kết thúc theo cách khác; không phải sau khi inner phát giá trị đầu tiên.

Từ ví dụ, rút ra bảng:

| Outer emission | Inner đang hoạt động lúc đó? | `project` có được gọi? | Kết quả |
|---|---|---|---|
| `A` | Không | Có | Bắt đầu `firstJob$` |
| `B` | Có, inner A | Không | Bị bỏ qua |
| `C` | Có, inner A | Không | Bị bỏ qua |
| `D` | Không, A đã complete | Có | Bắt đầu `nextJob$` |

Khi nói “bỏ qua sự kiện” ở đây, ta có nghĩa **không tạo inner từ sự kiện ấy**. Nó không ngụ ý outer `Subject` không phát hoặc những subscriber khác của `Subject` cũng mất sự kiện.

## 4. So sánh bốn toán tử làm phẳng phổ biến

Bốn công cụ thường được đặt cạnh nhau là `mergeMap`, `concatMap`, `switchMap` và `exhaustMap`. Tất cả đều biến một outer emission thành inner Observable, nhưng khác chính sách khi outer phát thêm trong lúc inner trước chưa complete.

| Toán tử | Khi nhận A, rồi B, C lúc A chưa hoàn tất | Quy tắc chính | Thường phù hợp |
|---|---|---|---|
| `mergeMap` | Có thể bắt đầu cả A, B, C | Cho phép inner chạy đồng thời | Nhiều việc độc lập có thể chạy song song |
| `concatMap` | Chạy A; xếp B, C vào hàng đợi | Xử lý từng việc theo thứ tự | Mọi thao tác đều cần thực thi tuần tự |
| `switchMap` | Bỏ subscription A để chuyển sang B, rồi chuyển sang C | Ưu tiên inner mới nhất | Tra cứu/tìm kiếm thay đổi liên tục |
| **`exhaustMap`** | Chạy A; **bỏ qua B, C** | Ưu tiên inner đầu tiên đang hoạt động | Chặn kích hoạt lặp trong khi xử lý |

Quy ước câu hỏi khi chọn:

- **“Tất cả yêu cầu độc lập có thể cùng chạy?”** Cân nhắc `mergeMap`.
- **“Tất cả yêu cầu phải được thực hiện theo thứ tự?”** Cân nhắc `concatMap`.
- **“Yêu cầu mới làm yêu cầu cũ hết liên quan?”** Cân nhắc `switchMap`.
- **“Đang xử lý thì không nhận thêm yêu cầu?”** Cân nhắc `exhaustMap`.

Ví dụ nhìn bằng dòng thời gian, giả sử A kéo dài qua các lần phát B và C:

```text
Outer:       A-------B-------C----------------|
mergeMap:    A và B và C có thể đồng thời tồn tại
concatMap:   A → B → C (các tác vụ lần lượt)
switchMap:   A bị ngừng theo dõi → B bị ngừng theo dõi → C
exhaustMap:  A tiếp tục; B và C bị bỏ qua
```

Không toán tử nào tự quyết định thay ứng dụng rằng một lệnh đã gửi tới backend có được phép bỏ, lặp hoặc hủy hay không. Chính sách RxJS quản lý **subscription phía client**; tính đúng đắn của giao dịch phải dựa vào cơ chế nghiệp vụ có thẩm quyền.

### `exhaustMap` khác `throttleTime`

`throttleTime(1000)` giới hạn dựa trên một **khoảng thời gian**. Ngược lại, `exhaustMap` giới hạn dựa trên **vòng đời thực của inner**: inner complete sau 20 ms thì có thể nhận trigger tiếp theo ngay; inner kéo dài 15 giây thì bỏ các trigger mới trong 15 giây ấy.

Không có một khoảng thời gian cố định nào bảo đảm tương đương với việc biết HTTP thực sự hoàn tất.

## 5. Các biên của inner: `next`, `complete`, `error` và không bao giờ kết thúc

### 5.1. Inner có thể phát nhiều lần

Một inner mô tả upload có thể phát nhiều trạng thái tiến độ:

```ts
import { Subject, exhaustMap } from 'rxjs';

const uploadClicks$ = new Subject<void>();
const progress$ = new Subject<number>();

uploadClicks$.pipe(
  exhaustMap(() => progress$)
).subscribe(value => console.log('Tiến độ:', value));

uploadClicks$.next();
progress$.next(10);
progress$.next(60);

uploadClicks$.next(); // Bị bỏ qua: progress$ vẫn đang mở.
progress$.next(100);  // 100 không có nghĩa đã complete.
progress$.complete(); // Chỉ bây giờ inner mới hoàn tất.
```

Một trạng thái “100%” có thể là một giá trị nghiệp vụ hoặc hiển thị; `exhaustMap` **không suy ra inner đã complete** từ giá trị ấy. Với Angular `HttpClient` có `observe: 'events'`, luồng sự kiện có thể gồm `Sent`, `UploadProgress`, `Response`... nên phải xác định rõ điểm kết thúc của Observable.

### 5.2. Nếu inner error mà không xử lý

```ts
import { Subject, exhaustMap, throwError } from 'rxjs';

const clicks$ = new Subject<number>();

clicks$.pipe(
  exhaustMap(() => throwError(() => new Error('HTTP thất bại')))
).subscribe({
  next: value => console.log(value),
  error: error => console.log('Stream lỗi:', error.message)
});

clicks$.next(1); // Stream lỗi: HTTP thất bại
clicks$.next(2); // Không được xử lý: subscription toàn chuỗi đã lỗi.
```

Khi inner phát `error`, nếu không bắt lỗi, **output cũng error** và subscription kết thúc. Đây không phải trạng thái “quay về rảnh để chờ click tiếp theo”. Nếu UI cần cho người dùng thử lại sau lỗi, phải thiết kế xử lý lỗi bên trong inner.

### 5.3. `catchError` bên trong để những trigger sau vẫn hoạt động

```ts
import {
  Subject, catchError, exhaustMap, of, throwError
} from 'rxjs';

const requests$ = new Subject<number>();
const messages: string[] = [];

requests$.pipe(
  exhaustMap(id =>
    (id === 1
      ? throwError(() => new Error('Mất mạng'))
      : of('Thành công ' + id)
    ).pipe(
      catchError(() => of('Thất bại ' + id))
    )
  )
).subscribe(message => messages.push(message));

requests$.next(1);
requests$.next(2);

console.log(messages);
// ['Thất bại 1', 'Thành công 2']
```

Lần 1 được chuyển thành **giá trị thất bại** và inner hoàn tất; vì vậy lần 2 được nhận. Đặt `catchError` **bên trong** callback `exhaustMap` thường giúp duy trì subscription của các trigger. Nếu đặt một `catchError` ở cuối cả chuỗi và thay lỗi bằng `of(fallback)`, outer có thể bị kết thúc sau fallback, không còn nghe trigger mới.

Một số ứng dụng nên biểu diễn lỗi bằng union type như `{ kind: 'error'; message: string }` để tránh đánh đồng kết quả thất bại với dữ liệu nghiệp vụ thành công.

### 5.4. Inner không bao giờ complete

```ts
import { NEVER, Subject, exhaustMap } from 'rxjs';

const attempts$ = new Subject<number>();

attempts$.pipe(
  exhaustMap(() => NEVER)
).subscribe();

attempts$.next(1); // Bắt đầu inner NEVER.
attempts$.next(2); // Bỏ qua.
attempts$.next(3); // Bỏ qua mãi nếu không hủy subscription.
```

`exhaustMap` không có deadline tự động. Nếu inner là nguồn sống lâu (WebSocket, `interval`, `valueChanges` không complete) thì tất cả trigger sau có thể bị bỏ mãi. Cần quyết định inner phải kết thúc khi nào, chẳng hạn bằng điều kiện nghiệp vụ, `take(n)`, `takeUntil(notifier$)`, `timeout` hoặc vòng đời component.

Với `timeout`, cần phân biệt lỗi timeout và hành động retry; việc tự động gửi lại một command có tác dụng phụ phải được cân nhắc riêng.

## 6. Khi outer hoàn tất hoặc component bị hủy

`exhaustMap` theo dõi **hai vòng đời**: vòng đời outer và vòng đời inner hiện hoạt.

| Tình huống | Hành vi đầu ra |
|---|---|
| Outer vẫn mở, inner complete | Trở lại trạng thái rảnh, nhận outer emission mới |
| Outer complete khi không còn inner | Output complete |
| Outer complete trong lúc inner đang chạy | **Đợi inner đang chạy complete**, rồi output complete |
| Inner error chưa xử lý | Output error và subscription đóng |
| Có unsubscribe từ downstream | Subscription tới outer và inner đang hoạt động bị hủy |

Ví dụ outer complete trong lúc inner chưa xong:

```ts
import { Subject, exhaustMap } from 'rxjs';

const source$ = new Subject<string>();
const job$ = new Subject<number>();
let completed = false;

source$.pipe(
  exhaustMap(() => job$)
).subscribe({
  next: value => console.log('Kết quả:', value),
  complete: () => { completed = true; }
});

source$.next('A'); // Subscribe job$.
source$.complete();

console.log(completed); // false: chờ inner A.

job$.next(42);          // Kết quả: 42
job$.complete();

console.log(completed); // true
```

Nếu outer complete mà inner **không bao giờ** kết thúc, output cũng có thể không hoàn tất. Trong Angular, dọn subscription khi component biến mất vẫn quan trọng; `exhaustMap` không tự biết vòng đời UI.

**Phân biệt complete và unsubscribe:** khi component bị destroy, downstream gọi unsubscribe, không phải “đợi inner xử lý xong rồi mới complete”. Với tác vụ cần tiếp tục độc lập với UI, hãy giao quyền sở hữu tác vụ cho service/store/effect phù hợp, chứ không buộc vòng đời tác vụ quan trọng vào component có thể bị hủy bất kỳ lúc nào.

## 7. Ví dụ Angular: chặn gửi trùng khi tạo đơn

Ví dụ sau dùng:

- `Subject` phát mỗi lần người dùng yêu cầu **Đặt hàng**.
- `exhaustMap` chỉ xử lý một yêu cầu HTTP tại một thời điểm, bỏ qua click khi còn đang gửi.
- `Signal` lưu trạng thái hiện tại `idle` / `submitting` / `success` / `error`.
- `takeUntilDestroyed` dọn subscription theo vòng đời component.

Giả định ứng dụng đã đăng ký `provideHttpClient()` và endpoint `POST /api/orders` nhận danh sách dòng hàng, trả về thông tin đơn. Đây là contract minh họa, cần đối chiếu với API thực tế.

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, exhaustMap, map, of, startWith
} from 'rxjs';

interface CartLine {
  productId: string;
  quantity: number;
}

interface OrderResult {
  id: string;
  status: 'PENDING' | 'CONFIRMED';
}

type SubmitState =
  | { kind: 'idle' }
  | { kind: 'submitting' }
  | { kind: 'success'; order: OrderResult }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-checkout',
  standalone: true,
  template: `
    <button
      type="button"
      (click)="submit()"
      [disabled]="state().kind === 'submitting' || state().kind === 'success'"
    >
      Đặt hàng
    </button>

    @if (state().kind === 'submitting') {
      <p>Đang gửi đơn hàng...</p>
    }
    @if (state().kind === 'success') {
      <p>Đã nhận xác nhận từ máy chủ.</p>
    }
    @if (state().kind === 'error') {
      <p>{{ errorMessage() }}</p>
    }
  `
})
export class CheckoutComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly submitRequests = new Subject<readonly CartLine[]>();

  readonly lines = signal<readonly CartLine[]>([
    { productId: 'P01', quantity: 2 }
  ]);

  readonly state = signal<SubmitState>({ kind: 'idle' });

  readonly errorMessage = () => {
    const current = this.state();
    return current.kind === 'error' ? current.message : '';
  };

  constructor() {
    this.submitRequests.pipe(
      exhaustMap(lines =>
        this.http.post<OrderResult>('/api/orders', { lines }).pipe(
          map(order => ({ kind: 'success', order } as const)),
          startWith({ kind: 'submitting' } as const),
          catchError(() =>
            of({
              kind: 'error',
              message: 'Không gửi được đơn. Hãy kiểm tra trạng thái trước khi thử lại.'
            } as const)
          )
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(nextState => this.state.set(nextState));
  }

  submit(): void {
    if (this.lines().length === 0) return;

    // Chụp payload tại thời điểm click, tránh giữ tham chiếu tới
    // các object có thể bị nơi khác sửa trong lúc chờ HTTP.
    const snapshot = this.lines().map(line => ({
      productId: line.productId,
      quantity: line.quantity
    }));

    this.submitRequests.next(snapshot);
  }
}
```

Hãy theo dõi đúng từng trách nhiệm:

1. `submit()` biến thao tác thành **sự kiện** và chụp dữ liệu gửi lên tại thời điểm thao tác.
2. `exhaustMap` quyết định **sự kiện nào tạo HTTP request**. Nếu request A chưa hoàn tất, B và C bị bỏ, không được xếp hàng.
3. `HttpClient.post` trả một Observable; mỗi lần `exhaustMap` chấp nhận một sự kiện, ứng dụng subscribe tới một request mới.
4. `startWith` phát `submitting` ngay lúc inner được subscribe để UI có trạng thái đang gửi.
5. Khi API trả response, `map` biến response thành `success`. `catchError` bên trong inner phát trạng thái lỗi và cho phép thao tác khác sau đó.
6. `state()` là **giá trị hiện tại**, phù hợp để template đọc. Nó không phải công cụ giữ mọi event hay quyết định thứ tự HTTP.
7. `takeUntilDestroyed` đóng subscription theo vòng đời component; nếu component bị hủy giữa request, phần việc nhận kết quả của component được dọn.

Cờ `disabled` cải thiện trải nghiệm và giảm các click không cần thiết. Nó **không phải bảo đảm nghiệp vụ duy nhất**: click có thể đến qua đường gọi khác, người dùng có thể mở nhiều tab, mất kết nối rồi thử lại, hoặc backend đã nhận request nhưng client chưa nhận response.

**Lưu ý quan trọng về đơn hàng:** `exhaustMap` chỉ ngăn nhiều request **đồng thời trong cùng subscription**. Sau khi inner complete, một click mới vẫn có thể bắt đầu lệnh mới. Mẫu template trên khóa nút sau thành công trong chính UI này, nhưng không bảo vệ giữa nhiều tab hoặc sau tải lại trang. Backend phải xác thực lệnh và nên có cơ chế **idempotency key** hoặc khóa nghiệp vụ tương đương nếu yêu cầu “không tạo trùng đơn” là bất biến quan trọng. Với lỗi mạng chưa biết kết quả, cần tra trạng thái giao dịch thay vì tự suy diễn thất bại.

### Vì sao không dùng Signal boolean để thay trực tiếp sự kiện?

`loading = signal(false)` hữu ích để hiển thị “đang tải”, nhưng **nó là trạng thái hiện tại**. Một loạt click có ý nghĩa là các **lần xảy ra**; event stream biểu diễn những lần đó và `exhaustMap` quyết định bỏ qua lần nào. Tách event khỏi state giúp thử nghiệm được các nhánh: click A, click B khi đang gửi, API hoàn tất, click C.

Trong UI đơn giản có thể kiểm tra `if (loading()) return;` trước khi gọi service. Nhưng khi nhiều sự kiện cần điều phối theo thời gian và tác vụ trả Observable, `exhaustMap` mô tả rõ chính sách ngay tại nơi tạo subscription.

## 8. Bài toán tìm kiếm: khi `exhaustMap` có thể làm sai dữ liệu hiển thị

Giả sử người dùng gõ từ khóa `"a"` và API đang tải; sau đó gõ `"angular"`. Nếu dùng:

```ts
import { exhaustMap } from 'rxjs';

// queryChanges$: Observable<string> từ FormControl.valueChanges.
// searchApi.search(query): Observable<Product[]>.
const results$ = queryChanges$.pipe(
  exhaustMap(query => searchApi.search(query))
);
```

thì từ khóa `"angular"` đến khi yêu cầu `"a"` chưa xong sẽ **bị bỏ qua**. Khi yêu cầu `"a"` trả về, giao diện có thể đang chứa từ khóa mới nhưng vẫn hiển thị kết quả cho từ khóa cũ. Vì `exhaustMap` không ghi nhớ yêu cầu bị bỏ, nó cũng **không tự tải bù `"angular"`** sau khi yêu cầu `"a"` hoàn tất.

Nếu mục tiêu tìm kiếm là **lấy kết quả cho từ khóa mới nhất**, thường nên dùng:

```ts
import {
  debounceTime, distinctUntilChanged, map, switchMap
} from 'rxjs';

const results$ = queryChanges$.pipe(
  map(query => query.trim()),
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(query => searchApi.search(query))
);
```

`switchMap` hủy subscription của request cũ khi từ khóa mới đến nó, nhờ đó kết quả của request cũ không ghi đè dữ liệu mới **sau thời điểm chuyển**. Trong khoảng `debounceTime` trước khi từ khóa mới đi đến `switchMap`, request cũ vẫn có thể phát; nếu UI đòi hỏi kết quả khớp ngay với ký tự vừa gõ, cần chính sách hủy sớm hoặc kiểm tra khóa truy vấn trước khi hiển thị.

**Nguyên tắc chọn:** `exhaustMap` dành cho “đang bận thì bỏ yêu cầu mới”, `switchMap` dành cho “cái cũ hết liên quan khi có yêu cầu mới”. Hai ý nghĩa này khác nhau ngay cả khi cả hai giúp giảm số HTTP request đến UI.

## 9. NgRx Effect: bảo vệ một luồng submit

NgRx phù hợp khi lệnh gửi đơn và trạng thái kết quả cần dùng ở nhiều màn hình. Action diễn đạt **ý định**; Effect gọi HTTP; reducer cập nhật trạng thái ứng dụng. `exhaustMap` có thể được đặt ở Effect để chỉ chấp nhận một action submit trong lúc HTTP submit trước còn hoạt động.

Ví dụ dưới đây dùng `createAction` và `createEffect` của NgRx. Giả định `CheckoutEffects` được đăng ký qua `provideEffects(CheckoutEffects)` và ứng dụng có cấu hình HttpClient.

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import { Observable, catchError, exhaustMap, map, of } from 'rxjs';

interface CartLine {
  productId: string;
  quantity: number;
}

interface Order {
  id: string;
  status: 'PENDING' | 'CONFIRMED';
}

export const submitRequested = createAction(
  '[Checkout] Submit Requested',
  props<{ lines: readonly CartLine[] }>()
);

export const submitSucceeded = createAction(
  '[Checkout API] Submit Succeeded',
  props<{ order: Order }>()
);

export const submitFailed = createAction(
  '[Checkout API] Submit Failed',
  props<{ message: string }>()
);

@Injectable({ providedIn: 'root' })
export class CheckoutApi {
  private readonly http = inject(HttpClient);

  submit(lines: readonly CartLine[]): Observable<Order> {
    return this.http.post<Order>('/api/orders', { lines });
  }
}

@Injectable()
export class CheckoutEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CheckoutApi);

  readonly submit$ = createEffect(() =>
    this.actions$.pipe(
      ofType(submitRequested),
      exhaustMap(({ lines }) =>
        this.api.submit(lines).pipe(
          map(order => submitSucceeded({ order })),
          catchError(() =>
            of(submitFailed({ message: 'Không thể gửi đơn hàng' }))
          )
        )
      )
    )
  );
}
```

Thời gian chạy quan trọng hơn hình thức action:

- `submitRequested(A)` khiến Effect đăng ký inner HTTP A.
- `submitRequested(B)` trong lúc HTTP A đang chạy sẽ **không** gọi `api.submit(B)`.
- Khi HTTP A hoàn tất hoặc lỗi đã được chuyển thành action thất bại rồi inner hoàn tất, action submit mới có thể được nhận.
- `submitSucceeded` và `submitFailed` là **thông báo kết quả** cho reducer; action `submitRequested` không chứng minh server đã tạo đơn.

Một lưu ý về **phạm vi chặn trùng**: `exhaustMap` trong Effect chỉ chặn các trigger đi qua **một subscription của Effect**. Nó không tự đảm bảo chỉ có một Effect instance, một tab hoặc một client trên toàn hệ thống. Nếu nghiệp vụ yêu cầu đúng một đơn cho mỗi ý định, cần chuẩn hóa khóa yêu cầu và xử lý idempotency ở backend.

Ngoài ra, khi người dùng cần xử lý **mọi yêu cầu được gửi**, `exhaustMap` sẽ làm mất các action submit xen vào lúc bận. Có thể chọn `concatMap` để xếp hàng nếu đó thực sự là quy tắc nghiệp vụ; trong trường hợp khác, có thể dùng `mergeMap` với chiến lược chống xung đột phù hợp. Không gắn `exhaustMap` cho mọi action chỉ vì muốn “tránh gọi API nhiều”.

### Mối quan hệ với Signal và reducer

`store.selectSignal(selectSubmitState)` giúp component đọc **trạng thái submit hiện tại**. Reducer có thể chuyển trạng thái từ `idle` sang `submitting` khi xử lý `submitRequested`, và sang `success`/`error` với action phản hồi.

Tuy nhiên, **một action bị `exhaustMap` bỏ qua trong Effect vẫn có thể đi qua reducer** nếu reducer lắng nghe action ấy. Vì vậy không nên để mỗi `submitRequested` tùy ý ghi đè state làm giao diện hiểu rằng đã có request mới trong khi Effect thực tế đã bỏ qua nó. Cần thiết kế reducer theo trạng thái đang xử lý, hoặc phân biệt action thể hiện *yêu cầu từ UI* với action *công việc thực sự bắt đầu*, sao cho trạng thái phản ánh đúng những lệnh được chấp nhận. Đây là điểm ranh giới giữa **dòng action** và **vòng đời inner** rất đáng kiểm thử.

## 10. Một số bẫy kỹ thuật khi dùng `exhaustMap`

### 10.1. Inner hoàn tất ngay thì không có khoảng bận đáng kể

```ts
import { Subject, exhaustMap, of } from 'rxjs';

const clicks$ = new Subject<number>();

clicks$.pipe(
  exhaustMap(value => of(value * 10))
).subscribe(console.log);

clicks$.next(1);
clicks$.next(2);
clicks$.next(3);

// 10
// 20
// 30
```

`of(...)` đồng bộ: mỗi inner phát và complete ngay trong lần xử lý outer. Khi outer phát lần kế tiếp, không còn inner đang chạy nên mọi trigger đều được chấp nhận. **`exhaustMap` không phải toán tử “chỉ nhận một click cho cả phiên”.** Nó chỉ bỏ trigger trong **thời gian inner đang hoạt động**.

Nếu muốn chặn toàn bộ các lần gửi sau khi thành công, cần thêm **trạng thái nghiệp vụ**, điều kiện nhận action hoặc chuyển trang phù hợp.

### 10.2. Không giữ trigger bị bỏ để chạy sau

```text
Outer:         A----B----C---------------D
Inner A:        [----------đang chạy-----]|
Inner D:                                      [-----]|
Được bắt đầu:  A                        D
Bị bỏ:             B----C
```

Khi A complete, `exhaustMap` trở về rảnh, nhưng **không nhớ B hay C** để khởi động lại. Nếu yêu cầu là “A xong rồi thực hiện lần bấm cuối cùng C”, cần một cơ chế **lưu yêu cầu đang chờ** được thiết kế riêng; `exhaustMap` đơn lẻ không hỗ trợ ngữ nghĩa đó.

### 10.3. `exhaustMap` không tự hủy Promise

`exhaustMap(() => from(makePromise()))` chỉ gọi `makePromise()` cho outer emission được chấp nhận, vì callback projection không được chạy cho các trigger bị bỏ. Nhưng khi Promise đã bắt đầu, unsubscribe khỏi `from(promise)` **không tự hủy công việc Promise**; nó chỉ ngừng gửi kết quả tới subscription đã đóng.

```ts
import { Subject, exhaustMap, from } from 'rxjs';

const requests$ = new Subject<void>();

requests$.pipe(
  exhaustMap(() => from(Promise.resolve('Đã xong')))
).subscribe(console.log);

// Các trigger rất sát nhau trước khi Promise resolve:
// chỉ trigger đầu tiên được tạo inner; sau khi inner hoàn tất,
// trigger mới sẽ được nhận.
```

Với Angular `HttpClient`, nên giữ Observable HTTP gốc khi cần tận dụng cơ chế teardown của HTTP; không chuyển sang Promise rồi trở lại Observable chỉ để dùng `exhaustMap`.

### 10.4. Trả về nguồn sống lâu sẽ “khóa” mọi trigger

```ts
import { interval, Subject, exhaustMap } from 'rxjs';

const clicks$ = new Subject<void>();

clicks$.pipe(
  exhaustMap(() => interval(1000))
).subscribe(console.log);
```

`interval` không tự complete. Sau click đầu tiên, toàn bộ click tiếp theo sẽ bị bỏ cho đến khi subscription bị hủy hoặc inner bị giới hạn. Nếu mục đích là một khoảng xử lý ba lần phát:

```ts
import { take } from 'rxjs';

const limited$ = clicks$.pipe(
  exhaustMap(() => interval(1000).pipe(take(3)))
);
```

Lúc này mỗi inner kết thúc sau ba tick, rồi `exhaustMap` sẵn sàng nhận click mới.

### 10.5. `finalize` khác trạng thái hoàn tất thành công

`finalize(callback)` chạy khi inner complete, error **hoặc bị unsubscribe**, không chỉ khi API thành công. Nếu cần luôn tắt spinner khi công việc thực sự kết thúc, có thể dùng `finalize` nhưng không tự suy diễn rằng mọi đường kết thúc đều có kết quả thành công.

Đối với command có tác dụng phụ, nếu component bị hủy và HTTP bị ngắt ở client, backend vẫn có thể đã thực hiện lệnh. Cần quan sát trạng thái có thẩm quyền hoặc dùng khóa idempotency khi thử lại.

### 10.6. Không biến lỗi HTTP thành trạng thái “không có dữ liệu” một cách tùy tiện

Trong pipeline hiển thị, `catchError(() => of([]))` đôi lúc là lựa chọn hợp lệ cho danh sách dự phòng. Nhưng trong quy trình đặt đơn, biến lỗi thành “đơn rỗng” có thể làm mất ngữ nghĩa thất bại. Nên phát trạng thái lỗi có kiểu, action thất bại hoặc hiển thị thông báo phù hợp.

## 11. Kiểm thử với các inner do test chủ động kết thúc

Đối với `exhaustMap`, kiểm thử quan trọng nhất là **quy tắc chấp nhận/bỏ qua outer emission**. Có thể dùng `Subject` để điều khiển thời điểm một inner hoàn tất, không cần đợi HTTP thật hay đồng hồ.

### 11.1. Bỏ trigger trong lúc inner A đang chạy

```ts
import { Subject, exhaustMap } from 'rxjs';

describe('exhaustMap', () => {
  it('bỏ B khi A chưa complete, rồi chấp nhận C', () => {
    const triggers$ = new Subject<string>();
    const workA$ = new Subject<string>();
    const workC$ = new Subject<string>();
    const started: string[] = [];
    const received: string[] = [];

    const jobs: Record<string, Subject<string>> = {
      A: workA$,
      C: workC$
    };

    const subscription = triggers$.pipe(
      exhaustMap(id => {
        started.push(id);
        return jobs[id];
      })
    ).subscribe(value => received.push(value));

    triggers$.next('A');
    triggers$.next('B');
    workA$.next('A/result');

    expect(started).toEqual(['A']);
    expect(received).toEqual(['A/result']);

    workA$.complete();

    triggers$.next('C');
    workC$.next('C/result');
    workC$.complete();

    expect(started).toEqual(['A', 'C']);
    expect(received).toEqual(['A/result', 'C/result']);

    subscription.unsubscribe();
  });
});
```

Nếu một lập trình viên thay `exhaustMap` bằng `mergeMap`, phép chiếu sẽ chạy cho B trong khi inner A đang hoạt động; bài kiểm thử phát hiện được chính sách khác với yêu cầu.

### 11.2. Outer complete nhưng vẫn đợi inner

```ts
import { Subject, exhaustMap } from 'rxjs';

it('đợi inner complete sau khi outer complete', () => {
  const outer$ = new Subject<void>();
  const inner$ = new Subject<number>();
  let outputCompleted = false;

  outer$.pipe(
    exhaustMap(() => inner$)
  ).subscribe({
    complete: () => { outputCompleted = true; }
  });

  outer$.next();
  outer$.complete();

  expect(outputCompleted).toBeFalse();

  inner$.complete();

  expect(outputCompleted).toBeTrue();
});
```

### 11.3. Lỗi một tác vụ không làm chết luồng trigger

```ts
import {
  Subject, catchError, exhaustMap, of, throwError
} from 'rxjs';

it('tiếp tục nhận trigger sau lỗi đã xử lý trong inner', () => {
  const triggers$ = new Subject<number>();
  const results: string[] = [];

  triggers$.pipe(
    exhaustMap(id =>
      (id === 1
        ? throwError(() => new Error('Lỗi'))
        : of('OK ' + id)
      ).pipe(
        catchError(() => of('FAIL ' + id))
      )
    )
  ).subscribe(value => results.push(value));

  triggers$.next(1);
  triggers$.next(2);

  expect(results).toEqual(['FAIL 1', 'OK 2']);
});
```

### 11.4. Kiểm thử trên Angular và NgRx

Ngoài logic RxJS thuần, những ca đáng kiểm tra trong ứng dụng gồm:

1. Bấm nút submit hai lần trong lúc HTTP chưa trả kết quả: service/API chỉ được gọi một lần.
2. HTTP thất bại: UI hiển thị lỗi và có thể thử lại; subscription tiếp tục lắng nghe.
3. HTTP thành công: Signal hoặc NgRx Store hiển thị dữ liệu **backend xác nhận**, không tự đánh dấu thành công chỉ vì click.
4. Bấm lần mới sau khi request hoàn tất: chính sách UI/nghiệp vụ cho phép hay chặn theo trạng thái đơn đã được quyết định rõ.
5. Component bị destroy giữa yêu cầu: subscription được dọn; không tiếp tục ghi state vào component đã mất.
6. Với NgRx Effect, action submit bị bỏ không được làm reducer hiển thị một yêu cầu mới “đang chạy” sai sự thật.
7. Trường hợp timeout, mất mạng và retry: không tạo đơn trùng khi backend đã xử lý request đầu.

Có thể dùng `HttpTestingController` để giữ yêu cầu đang chờ rồi chủ động gọi `flush(...)`, hoặc `TestScheduler`/marble tests để kiểm thử các luồng theo thời gian. Chọn kiểm thử khẳng định **chính sách chấp nhận trigger và trạng thái sau phản hồi**, thay vì chỉ kiểm tra một mảng có giá trị mong đợi.

## 12. Bài tập: chọn đúng chính sách concurrency

### Bài A — Dự đoán lần nào bắt đầu

Cho đoạn code sau:

```ts
import { Subject, exhaustMap } from 'rxjs';

const click$ = new Subject<string>();
const job$ = new Subject<number>();
const started: string[] = [];

click$.pipe(
  exhaustMap(label => {
    started.push(label);
    return job$;
  })
).subscribe();

click$.next('A');
click$.next('B');
job$.next(1);
click$.next('C');
job$.complete();
click$.next('D');
```

Hãy dự đoán `started`. Lưu ý cùng một `job$` đã complete sẽ có tác động gì nếu được trả về khi D được chấp nhận?

<details>
<summary>Đáp án bài A</summary>

`started` là `['A', 'D']`. B và C bị bỏ vì inner của A chưa complete. `job$.next(1)` không giải phóng trạng thái bận.

Khi D được chấp nhận, callback vẫn chạy và ghi `'D'` vào `started`, nhưng nó trả lại `job$` **đã complete**, nên inner D hoàn tất ngay và không có giá trị. Ứng dụng thật nên tạo một **Observable mới có vòng đời phù hợp** cho mỗi yêu cầu được chấp nhận (ví dụ `HttpClient.post(...)`), không tái sử dụng một Subject đã kết thúc chỉ vì tên biến là “job”.

</details>

### Bài B — So sánh bốn nhu cầu

Chọn một trong `mergeMap`, `concatMap`, `switchMap`, `exhaustMap` cho mỗi tình huống:

1. Người dùng nhập liên tục; chỉ kết quả tìm kiếm mới nhất có ý nghĩa.
2. Người dùng có thể gửi nhiều sự kiện ghi log độc lập, chấp nhận xử lý song song.
3. Có danh sách tác vụ bắt buộc thực thi hết theo thứ tự.
4. Người dùng bấm “Tải báo cáo” nhiều lần; trong lúc báo cáo đang tạo, không cần chạy thêm.

<details>
<summary>Đáp án bài B</summary>

1. **`switchMap`** — ưu tiên truy vấn mới nhất.
2. **`mergeMap`** — các tác vụ độc lập có thể song song; vẫn phải đặt giới hạn concurrency nếu cần.
3. **`concatMap`** — xếp hàng và xử lý lần lượt.
4. **`exhaustMap`** — đang chạy thì bỏ những yêu cầu mới.

</details>

### Bài C — Vì sao spinner vẫn chạy mãi?

Một màn hình có:

```ts
clicks$.pipe(
  exhaustMap(() => interval(1000))
).subscribe(value => console.log(value));
```

Sau click đầu, mọi click sau đều bị bỏ. Hãy chỉ ra nguyên nhân và cách sửa nếu mỗi lần click chỉ cần ba tick.

<details>
<summary>Đáp án bài C</summary>

`interval` không tự complete nên inner đầu tiên kéo dài vô hạn. Dùng `interval(1000).pipe(take(3))` bên trong `exhaustMap` để inner complete sau ba lần phát; khi đó trigger sau khi complete mới được nhận.

Nếu yêu cầu dừng theo một sự kiện Hủy độc lập, có thể dùng `takeUntil(cancel$)`. Trong Angular, subscription ở component còn cần được dọn theo destroy.

</details>

### Bài D — NgRx Effect và trạng thái lệch nhau

Một reducer đặt `loading = true` mỗi khi nhận `submitRequested`. Effect xử lý action này bằng `exhaustMap`. Khi request A đang chạy, action B được dispatch và reducer lại đặt `loading = true`, dù Effect bỏ qua B.

1. Vì sao sự lệch này có thể gây nhầm lẫn khi theo dõi trạng thái?
2. Có những hướng nào để trạng thái phản ánh đúng request đang thực thi?
3. Vì sao chỉ thêm `exhaustMap` vẫn chưa đủ để tránh tạo đơn trùng sau khi request A đã hoàn tất?

<details>
<summary>Gợi ý bài D</summary>

1. Reducer nhận **mọi action được dispatch**; `exhaustMap` chỉ bỏ việc tạo inner trong **Effect**. Vì vậy bản ghi “có yêu cầu mới đang chạy” có thể không tương ứng HTTP thực tế.
2. Có thể để reducer chỉ chuyển trạng thái khi chưa bận, hoặc dùng action `submitStarted` thể hiện một request đã được Effect chấp nhận; đồng bộ `requestId` và trạng thái rõ ràng. Cần tránh tạo chu trình action hoặc cập nhật trạng thái mơ hồ.
3. Sau khi A complete, `exhaustMap` sẵn sàng nhận click mới. Cần thêm quy tắc UI/nghiệp vụ, kiểm tra trạng thái đơn và cơ chế idempotency phía server để xử lý yêu cầu trùng qua nhiều thời điểm/client.

</details>

## 13. Checklist trước khi dùng `exhaustMap`

- [ ] Yêu cầu thật sự là **bỏ trigger mới khi đang bận**, chứ không phải xử lý mọi trigger hoặc chỉ giữ trigger mới nhất?
- [ ] Mỗi inner có điểm `complete` rõ ràng không? Có nguy cơ sử dụng nguồn vô hạn?
- [ ] Có hiểu rằng `next` đầu tiên của inner **không** làm `exhaustMap` trở về rảnh?
- [ ] Có cần cho phép trigger mới sau khi inner lỗi? `catchError` đã đặt bên trong đúng nơi chưa?
- [ ] Khi inner được chấp nhận, payload có phải snapshot phù hợp với ý định người dùng lúc đó không?
- [ ] UI có thể đã thay đổi trong lúc inner chạy; các trigger bị bỏ có cần được phản hồi hoặc thông báo cho người dùng không?
- [ ] Subscription được quản lý bằng `takeUntilDestroyed`, `AsyncPipe`, `toSignal` hoặc owner phù hợp chưa?
- [ ] Nếu outer complete trong lúc inner đang chạy, thiết kế có chấp nhận việc output đợi inner hoàn tất không?
- [ ] Đã phân biệt hủy subscription với hủy thật HTTP/Promise và tác động phía backend chưa?
- [ ] Với giao dịch quan trọng, có chính sách retry, xác nhận trạng thái và idempotency không?
- [ ] Với NgRx, reducer có thể nhận action bị Effect bỏ qua; trạng thái được cập nhật đúng theo request **thực sự chấp nhận** chưa?
- [ ] Đã kiểm thử hai click gần nhau, click sau complete, lỗi, inner không complete và destroy chưa?

**Ghi nhớ:** `exhaustMap` ưu tiên **inner hiện tại**. Khi inner còn hoạt động, nó **bỏ qua outer emission mới**, không xếp hàng và không hủy công việc trước. Khi inner kết thúc bình thường, trigger **mới phát sau đó** mới có cơ hội bắt đầu. Kết hợp với Signals để hiển thị trạng thái hiện tại, NgRx để điều phối action/state ở phạm vi lớn và cơ chế hủy subscription phù hợp để Angular xử lý đúng các tác vụ bất đồng bộ.
